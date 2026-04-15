"""
Anti-Overtrading Engine
=======================
Detects and blocks excessive trading behaviour before it destroys a trader's
account. Overtrading is one of the top-3 causes of trader failure.

Rules Enforced
--------------
1. MAX_TRADES_PER_DAY   : Hard cap on daily trade count.
2. EMOTIONAL_BLOCK      : Impulsive/greedy emotional state prevents trading.
3. REVENGE_TRADE_DETECT : Rapid fire after a loss → cooling period required.
4. TIME_BETWEEN_TRADES  : Minimum minutes between two consecutive trades.

All violations are logged and reduce discipline_score.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import List, Optional

from data.models import (
    DailySession, TraderProfile, EmotionalState,
    SystemStatus, LockReason,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MAX_TRADES_PER_DAY        = 10
MIN_MINUTES_BETWEEN_TRADES = 5     # at minimum 5 minutes between entries
REVENGE_COOLOFF_MINUTES   = 30     # forced pause after a loss
IMPULSIVE_STATES = {
    EmotionalState.IMPULSIVO,
    EmotionalState.FRUSTRADO,
    EmotionalState.GANANCIOSO,
}
DISCIPLINE_PENALTY = 5.0


# ---------------------------------------------------------------------------
# Result object
# ---------------------------------------------------------------------------

@dataclass
class OvertradingReport:
    blocked:        bool
    block_reasons:  List[str] = field(default_factory=list)
    warnings:       List[str] = field(default_factory=list)
    trades_today:   int = 0
    max_trades:     int = MAX_TRADES_PER_DAY

    def display(self) -> str:
        lines = [
            f"  Trades hoje: {self.trades_today}/{self.max_trades}",
        ]
        for r in self.block_reasons:
            lines.append(f"  [BLOQUEADO] {r}")
        for w in self.warnings:
            lines.append(f"  [AVISO] {w}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class AntiOvertradingEngine:
    """
    Evaluates whether the trader is allowed to place another trade today.

    State is maintained via DailySession; this engine is stateless across
    sessions (resets each day automatically).

    Usage
    -----
        engine = AntiOvertradingEngine()
        report = engine.check(profile, session, current_emotion, last_trade_time)
        if report.blocked:
            # display report.block_reasons and halt execution
    """

    def check(
        self,
        profile:          TraderProfile,
        session:          DailySession,
        current_emotion:  EmotionalState,
        last_trade_time:  Optional[datetime] = None,
        now:              Optional[datetime] = None,
    ) -> OvertradingReport:
        """
        Full overtrading check. Returns OvertradingReport.
        Locks the system if violations are hard blocks.
        """
        now = now or datetime.now()
        trades_today = len(session.trades)
        block_reasons: List[str] = []
        warnings:      List[str] = []

        # 1. Hard cap on trade count
        if trades_today >= MAX_TRADES_PER_DAY:
            block_reasons.append(
                f"Limite de {MAX_TRADES_PER_DAY} trades/dia atingido "
                f"({trades_today} trades realizados). Pare por hoje."
            )

        # 2. Impulsive emotional state
        if current_emotion in IMPULSIVE_STATES:
            block_reasons.append(
                f"Estado emocional '{current_emotion.value}' detectado. "
                "Operar neste estado destrói contas. Pausa obrigatória."
            )
            self._penalise(profile)

        # 3. Revenge trading detector
        if last_trade_time is not None:
            elapsed_since_last = (now - last_trade_time).total_seconds() / 60
            # Was the last trade a loss? Check session.trades[-1]
            if session.trades:
                from data.models import TradeResult
                last = session.trades[-1]
                if last.result == TradeResult.LOSS:
                    if elapsed_since_last < REVENGE_COOLOFF_MINUTES:
                        remaining = int(REVENGE_COOLOFF_MINUTES - elapsed_since_last)
                        block_reasons.append(
                            f"Cooling-off pós-perda ativo — aguarde {remaining} min. "
                            "Operar agora é revenge trading."
                        )

            # Minimum time between any two trades
            if elapsed_since_last < MIN_MINUTES_BETWEEN_TRADES:
                block_reasons.append(
                    f"Mínimo de {MIN_MINUTES_BETWEEN_TRADES} min entre trades "
                    f"({elapsed_since_last:.1f} min passados). Aguarde."
                )

        # 4. Soft warnings
        if trades_today >= MAX_TRADES_PER_DAY * 0.7:
            warnings.append(
                f"Aproximando-se do limite diário ({trades_today}/{MAX_TRADES_PER_DAY} trades). "
                "Seja seletivo nos próximos setups."
            )

        if current_emotion == EmotionalState.ANSIOSO:
            warnings.append(
                "Estado ansioso detectado — reduza o tamanho das posições em 50% "
                "e aumente os critérios do checklist."
            )

        blocked = len(block_reasons) > 0

        # If blocked → lock system
        if blocked and profile.status != SystemStatus.LOCKED:
            if trades_today >= MAX_TRADES_PER_DAY:
                profile.status = SystemStatus.LOCKED
                profile.lock_reason = LockReason.OVERTRADING
                session.locked = True
                session.lock_reason = LockReason.OVERTRADING
                logger.warning("[OVERTRADING] Conta travada por overtrading.")
            elif current_emotion in IMPULSIVE_STATES:
                profile.status = SystemStatus.LOCKED
                profile.lock_reason = LockReason.EMOTIONAL_STATE
                session.locked = True
                session.lock_reason = LockReason.EMOTIONAL_STATE
                logger.warning("[EMOCAO] Conta travada por estado emocional impulsivo.")

        return OvertradingReport(
            blocked=blocked,
            block_reasons=block_reasons,
            warnings=warnings,
            trades_today=trades_today,
            max_trades=MAX_TRADES_PER_DAY,
        )

    @staticmethod
    def _penalise(profile: TraderProfile) -> None:
        profile.discipline_score = max(0.0, profile.discipline_score - DISCIPLINE_PENALTY)
        logger.warning(
            "Score de disciplina reduzido para %.1f por estado emocional impulsivo.",
            profile.discipline_score,
        )
