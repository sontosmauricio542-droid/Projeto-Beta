"""
Risk Control Engine
===================
Automated risk management enforcing hard limits that cannot be overridden
by the trader. Mirrors the rules used by professional prop-trading firms.

Hard Rules
----------
1. Daily loss limit  : IF loss_diario >= 3%  → bloquearOperacoes()
2. Sequential losses : IF perdas_seq   >= 3  → bloquearOperacoes()
3. Max position size : Enforced per trade before execution

Discipline Impact
-----------------
Every rule violation reduces the discipline_score permanently (until review).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional, TYPE_CHECKING

from data.models import (
    TraderProfile, DailySession, Trade, LockReason,
    SystemStatus, TradeResult,
)

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Configuration constants – change these to tune the system
# ---------------------------------------------------------------------------

DAILY_LOSS_LIMIT_PCT      = 0.03   # 3 % of account equity
MAX_SEQUENTIAL_LOSSES     = 3
MAX_RISK_PER_TRADE_PCT    = 0.01   # 1 % risk per trade (R)
DISCIPLINE_PENALTY_RULE   = 5.0    # points deducted per hard-rule violation
DISCIPLINE_PENALTY_PLAN   = 2.0    # points deducted for not following the plan


@dataclass
class RiskReport:
    """Output produced after every risk evaluation."""
    approved:             bool
    lock_triggered:       bool
    lock_reason:          Optional[LockReason]
    daily_loss_pct:       float
    consecutive_losses:   int
    risk_per_trade_pct:   float
    messages:             List[str] = field(default_factory=list)


class RiskEngine:
    """
    Stateless evaluator – receives the current profile + session and returns
    a RiskReport. It also mutates the profile/session when a lock is triggered.

    Usage
    -----
        engine = RiskEngine()
        report = engine.evaluate_before_trade(profile, session, proposed_risk_pct)
        if not report.approved:
            # show report.messages to the trader
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def evaluate_before_trade(
        self,
        profile: TraderProfile,
        session: DailySession,
        proposed_risk_pct: float = MAX_RISK_PER_TRADE_PCT,
    ) -> RiskReport:
        """
        Full risk check called before ANY trade is allowed.
        Returns a RiskReport; if report.lock_triggered is True the system
        is locked and profile.status is already updated.
        """
        messages: List[str] = []

        # 0. Already locked?
        if profile.status == SystemStatus.LOCKED:
            return RiskReport(
                approved=False,
                lock_triggered=True,
                lock_reason=profile.lock_reason,
                daily_loss_pct=self._daily_loss(session, profile),
                consecutive_losses=profile.consecutive_losses,
                risk_per_trade_pct=proposed_risk_pct,
                messages=["[BLOQUEADO] Sistema já travado. Realize a revisão obrigatória."],
            )

        lock_reason: Optional[LockReason] = None

        # 1. Check daily loss limit
        daily_loss_pct = self._daily_loss(session, profile)
        if daily_loss_pct >= DAILY_LOSS_LIMIT_PCT:
            lock_reason = LockReason.DAILY_LOSS_LIMIT
            messages.append(
                f"[RISCO] Perda diária de {daily_loss_pct*100:.2f}% atingiu o "
                f"limite de {DAILY_LOSS_LIMIT_PCT*100:.0f}%."
            )

        # 2. Check sequential losses
        if not lock_reason and profile.consecutive_losses >= MAX_SEQUENTIAL_LOSSES:
            lock_reason = LockReason.SEQUENTIAL_LOSSES
            messages.append(
                f"[RISCO] {profile.consecutive_losses} perdas consecutivas. "
                "Pausa obrigatória ativada."
            )

        # 3. Check single-trade risk
        if not lock_reason and proposed_risk_pct > MAX_RISK_PER_TRADE_PCT:
            messages.append(
                f"[AVISO] Risco proposto ({proposed_risk_pct*100:.2f}%) excede "
                f"o limite de {MAX_RISK_PER_TRADE_PCT*100:.1f}% por trade. "
                "Reduza o tamanho da posição."
            )
            # Not a hard lock – just a warning; trade can proceed with correction
            return RiskReport(
                approved=False,
                lock_triggered=False,
                lock_reason=None,
                daily_loss_pct=daily_loss_pct,
                consecutive_losses=profile.consecutive_losses,
                risk_per_trade_pct=proposed_risk_pct,
                messages=messages,
            )

        # 4. Trigger lock if any hard rule fired
        if lock_reason:
            self._lock_system(profile, session, lock_reason)
            messages.append("[SISTEMA] Operações BLOQUEADAS. Acesse o módulo de revisão.")
            return RiskReport(
                approved=False,
                lock_triggered=True,
                lock_reason=lock_reason,
                daily_loss_pct=daily_loss_pct,
                consecutive_losses=profile.consecutive_losses,
                risk_per_trade_pct=proposed_risk_pct,
                messages=messages,
            )

        # 5. All clear
        messages.append(
            f"[OK] Risco aprovado. Perda diária: {daily_loss_pct*100:.2f}% | "
            f"Perdas consecutivas: {profile.consecutive_losses}"
        )
        return RiskReport(
            approved=True,
            lock_triggered=False,
            lock_reason=None,
            daily_loss_pct=daily_loss_pct,
            consecutive_losses=profile.consecutive_losses,
            risk_per_trade_pct=proposed_risk_pct,
            messages=messages,
        )

    def register_trade_result(
        self,
        profile: TraderProfile,
        session: DailySession,
        trade: Trade,
    ) -> None:
        """
        Update risk counters after a trade closes.
        Called by the execution module after every closed position.
        """
        session.pnl_total += trade.pnl

        profile.total_trades += 1

        if trade.result == TradeResult.WIN:
            profile.total_wins += 1
            profile.consecutive_losses = 0          # reset streak
        elif trade.result == TradeResult.LOSS:
            profile.total_losses += 1
            profile.consecutive_losses += 1
            # Update max drawdown
            if session.pnl_total < -profile.max_drawdown:
                profile.max_drawdown = abs(session.pnl_total)

        if not trade.followed_plan:
            self._penalise_discipline(profile, DISCIPLINE_PENALTY_PLAN)
            logger.warning(
                "Trader deviou do plano em trade %s — penalidade de disciplina aplicada.",
                trade.id,
            )

        logger.info(
            "Trade %s registrado. PnL diário: %.2f%% | Perdas consecutivas: %d",
            trade.id,
            session.pnl_total * 100,
            profile.consecutive_losses,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _daily_loss(session: DailySession, profile: TraderProfile) -> float:
        """Returns the current daily loss as a positive fraction (0.03 = 3%)."""
        if session.pnl_total >= 0:
            return 0.0
        return abs(session.pnl_total) / (profile.capital_atual or 1)

    @staticmethod
    def _lock_system(
        profile: TraderProfile,
        session: DailySession,
        reason: LockReason,
    ) -> None:
        profile.status       = SystemStatus.LOCKED
        profile.lock_reason  = reason
        profile.pending_review = True
        session.locked       = True
        session.lock_reason  = reason
        RiskEngine._penalise_discipline(profile, DISCIPLINE_PENALTY_RULE)
        logger.critical("SISTEMA TRAVADO — motivo: %s", reason.value)

    @staticmethod
    def _penalise_discipline(profile: TraderProfile, points: float) -> None:
        profile.discipline_score = max(0.0, profile.discipline_score - points)
