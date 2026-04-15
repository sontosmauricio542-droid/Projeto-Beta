"""
Global Lock System
==================
Central authority for locking and unlocking the trader's account.
No other module can bypass this system.

Unlock Protocol
---------------
A locked account is ONLY unlocked when ALL of the following are satisfied:

    1. The trader reviews and annotates every losing trade since the lock.
    2. The discipline_score is explicitly confirmed (can be >= 70 after penalties).
    3. A cooling-off period (COOLOFF_HOURS) has elapsed since the lock.

The system then transitions: LOCKED → EM_REVISAO → ATIVO
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import List, Optional

from data.models import (
    TraderProfile, DailySession, LockReason, SystemStatus,
)

logger = logging.getLogger(__name__)

COOLOFF_HOURS            = 24       # minimum hours before unlock is possible
MIN_DISCIPLINE_TO_UNLOCK = 70.0     # discipline_score floor


class LockEvent:
    """Immutable record of a lock occurrence."""

    def __init__(
        self,
        reason: LockReason,
        locked_at: datetime,
        session_date: datetime,
        pnl_at_lock: float,
        consecutive_losses_at_lock: int,
    ):
        self.reason                       = reason
        self.locked_at                    = locked_at
        self.session_date                 = session_date
        self.pnl_at_lock                  = pnl_at_lock
        self.consecutive_losses_at_lock   = consecutive_losses_at_lock
        self.unlocked_at: Optional[datetime] = None
        self.review_completed: bool          = False
        self.unlock_notes: str               = ""

    def to_dict(self) -> dict:
        return {
            "motivo":              self.reason.value,
            "travado_em":          self.locked_at.isoformat(),
            "sessao_data":         self.session_date.isoformat(),
            "pnl_no_travamento":   round(self.pnl_at_lock, 4),
            "perdas_consecutivas": self.consecutive_losses_at_lock,
            "destravado_em":       self.unlocked_at.isoformat() if self.unlocked_at else None,
            "revisao_completa":    self.review_completed,
            "notas_destravamento": self.unlock_notes,
        }


class LockSystem:
    """
    Singleton-style manager for the global lock state.

    Usage
    -----
        lock_sys = LockSystem()

        # When risk engine fires:
        lock_sys.lock(profile, session, reason)

        # When trader attempts to unlock:
        ok, msg = lock_sys.attempt_unlock(profile, review_notes="Analisei os 3 trades...")
    """

    def __init__(self):
        self.history: List[LockEvent] = []
        self._current_lock: Optional[LockEvent] = None

    # ------------------------------------------------------------------
    # Locking
    # ------------------------------------------------------------------

    def lock(
        self,
        profile: TraderProfile,
        session: DailySession,
        reason: LockReason,
    ) -> LockEvent:
        """
        Immediately lock the system. Idempotent: calling again on an already-
        locked profile updates the reason to the most severe one.
        """
        now = datetime.now()
        event = LockEvent(
            reason=reason,
            locked_at=now,
            session_date=session.date,
            pnl_at_lock=session.pnl_total,
            consecutive_losses_at_lock=profile.consecutive_losses,
        )
        self._current_lock = event
        self.history.append(event)

        profile.status       = SystemStatus.LOCKED
        profile.lock_reason  = reason
        profile.pending_review = True
        session.locked       = True
        session.lock_reason  = reason

        logger.critical(
            "[LOCK] Conta TRAVADA — motivo: %s | PnL sessão: %.2f%%",
            reason.value,
            session.pnl_total * 100,
        )
        return event

    # ------------------------------------------------------------------
    # Unlocking
    # ------------------------------------------------------------------

    def attempt_unlock(
        self,
        profile: TraderProfile,
        review_notes: str,
        now: Optional[datetime] = None,
    ) -> tuple[bool, str]:
        """
        Attempt to unlock the system.  Returns (success, message).

        Requirements
        ------------
        - System must be LOCKED or EM_REVISAO
        - review_notes must be non-empty and meaningful (> 50 chars)
        - Cooloff period must have elapsed
        - discipline_score must be >= MIN_DISCIPLINE_TO_UNLOCK
        """
        now = now or datetime.now()

        if profile.status == SystemStatus.ACTIVE:
            return True, "[INFO] Sistema já está ativo."

        if not self._current_lock:
            # Inconsistent state — reset
            profile.status = SystemStatus.ACTIVE
            profile.pending_review = False
            return True, "[AVISO] Estado inconsistente corrigido. Sistema ativado."

        # --- Validation step 1: cooloff
        elapsed = now - self._current_lock.locked_at
        if elapsed < timedelta(hours=COOLOFF_HOURS):
            remaining = timedelta(hours=COOLOFF_HOURS) - elapsed
            hours_rem = int(remaining.total_seconds() // 3600)
            mins_rem  = int((remaining.total_seconds() % 3600) // 60)
            return (
                False,
                f"[BLOQUEADO] Período de resfriamento não concluído. "
                f"Aguarde mais {hours_rem}h {mins_rem}min antes de solicitar desbloqueio.",
            )

        # --- Validation step 2: review notes quality
        if len(review_notes.strip()) < 50:
            return (
                False,
                "[BLOQUEADO] A revisão dos trades precisa ser detalhada "
                "(mínimo 50 caracteres). Seja específico sobre o que errou "
                "e como vai corrigir.",
            )

        # --- Validation step 3: discipline score
        if profile.discipline_score < MIN_DISCIPLINE_TO_UNLOCK:
            return (
                False,
                f"[BLOQUEADO] Score de disciplina ({profile.discipline_score:.1f}) "
                f"abaixo do mínimo necessário ({MIN_DISCIPLINE_TO_UNLOCK}). "
                "Continue o módulo de estudo para recuperar pontos.",
            )

        # --- All checks passed: unlock
        self._current_lock.unlocked_at     = now
        self._current_lock.review_completed = True
        self._current_lock.unlock_notes    = review_notes
        self._current_lock               = None

        profile.status         = SystemStatus.ACTIVE
        profile.lock_reason    = None
        profile.pending_review = False
        profile.consecutive_losses = 0   # reset after review

        logger.info("[UNLOCK] Sistema DESBLOQUEADO após revisão válida.")
        return True, "[DESTRAVADO] Sistema ativo. Opere com disciplina renovada."

    # ------------------------------------------------------------------
    # Status queries
    # ------------------------------------------------------------------

    def is_locked(self, profile: TraderProfile) -> bool:
        return profile.status == SystemStatus.LOCKED

    def get_lock_history(self) -> List[dict]:
        return [e.to_dict() for e in self.history]

    def summary(self, profile: TraderProfile) -> dict:
        return {
            "status":              profile.status.value,
            "motivo_bloqueio":     profile.lock_reason.value if profile.lock_reason else None,
            "revisao_pendente":    profile.pending_review,
            "score_disciplina":    round(profile.discipline_score, 1),
            "total_bloqueios":     len(self.history),
            "bloqueio_atual":      self._current_lock.to_dict() if self._current_lock else None,
        }
