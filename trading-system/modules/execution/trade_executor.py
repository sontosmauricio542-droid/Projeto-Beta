"""
Trade Execution Module
======================
Orchestrates the full lifecycle of a trade attempt:

    permitirTrade() or bloquearTrade()

Steps
-----
1. Check system lock status
2. Run anti-overtrading check
3. Run pre-trade checklist
4. Run risk engine pre-check
5. If ALL pass → permitirTrade()
6. Record result via risk_engine.register_trade_result()
7. Re-evaluate risk after close (may trigger new lock)
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Optional

from data.models import (
    Trade, DailySession, TraderProfile,
    EmotionalState, TradeDirection, TradeResult, TradeStrategy,
    SystemStatus,
)
from modules.risk.risk_engine import RiskEngine
from modules.lock.lock_system import LockSystem
from modules.execution.checklist import ChecklistEngine
from modules.execution.anti_overtrading import AntiOvertradingEngine

logger = logging.getLogger(__name__)


class ExecutionReport:
    """Complete result of a trade execution attempt."""

    def __init__(self, permitted: bool, trade: Optional[Trade], messages: list):
        self.permitted = permitted
        self.trade     = trade
        self.messages  = messages

    def display(self) -> str:
        lines = ["=" * 52]
        lines.append("  EXECUÇÃO DE TRADE")
        lines.append("=" * 52)
        for m in self.messages:
            lines.append(f"  {m}")
        lines.append("-" * 52)
        if self.permitted and self.trade:
            lines.append(f"  TRADE EXECUTADO: {self.trade.id}")
            lines.append(f"  Resultado: {self.trade.result.value} | PnL: {self.trade.pnl*100:.2f}%")
        else:
            lines.append("  TRADE BLOQUEADO")
        lines.append("=" * 52)
        return "\n".join(lines)


class TradeExecutor:
    """
    Central trade lifecycle manager.

    Usage
    -----
        executor = TradeExecutor(risk_engine, lock_system)

        report = executor.attempt_trade(
            profile       = profile,
            session       = session,
            asset         = "BTCUSDT",
            direction     = TradeDirection.LONG,
            strategy      = TradeStrategy.PULLBACK,
            entry_price   = 65_000.0,
            exit_price    = 66_500.0,  # simulated exit
            size          = 0.01,
            emotion       = EmotionalState.CONTROLADO,
            tendencia     = True,
            zona_valida   = True,
            confirmacao   = True,
            risco_pct     = 0.01,
            risco_retorno = 3.0,
            notes         = "Setup de pullback na EMA 21 com confirmação H4",
        )
    """

    def __init__(
        self,
        risk_engine:    RiskEngine,
        lock_system:    LockSystem,
        checklist:      Optional[ChecklistEngine] = None,
        ot_engine:      Optional[AntiOvertradingEngine] = None,
    ):
        self.risk_engine = risk_engine
        self.lock_system = lock_system
        self.checklist   = checklist or ChecklistEngine()
        self.ot_engine   = ot_engine or AntiOvertradingEngine()

    def attempt_trade(
        self,
        profile:        TraderProfile,
        session:        DailySession,
        asset:          str,
        direction:      TradeDirection,
        strategy:       TradeStrategy,
        entry_price:    float,
        exit_price:     float,
        size:           float,
        emotion:        EmotionalState,
        tendencia:      bool,
        zona_valida:    bool,
        confirmacao:    bool,
        risco_pct:      float,
        risco_retorno:  float,
        volume_ok:      bool = True,
        contexto_macro: bool = True,
        notes:          str = "",
        followed_plan:  bool = True,
    ) -> ExecutionReport:
        messages = []

        # ----------------------------------------------------------------
        # Stage 1 — System lock gate
        # ----------------------------------------------------------------
        if self.lock_system.is_locked(profile):
            return ExecutionReport(
                permitted=False,
                trade=None,
                messages=[
                    "[BLOQUEADO] Sistema travado. Realize a revisão antes de operar.",
                    f"Motivo: {profile.lock_reason.value if profile.lock_reason else 'desconhecido'}",
                ],
            )

        # ----------------------------------------------------------------
        # Stage 2 — Anti-overtrading gate
        # ----------------------------------------------------------------
        last_trade_time = (
            session.trades[-1].date if session.trades else None
        )
        ot_report = self.ot_engine.check(
            profile, session, emotion, last_trade_time
        )
        if ot_report.blocked:
            messages += ["[OVERTRADING]"] + ot_report.block_reasons
            return ExecutionReport(permitted=False, trade=None, messages=messages)
        messages += ot_report.warnings

        # ----------------------------------------------------------------
        # Stage 3 — Pre-trade checklist gate
        # ----------------------------------------------------------------
        cl_result = self.checklist.validate(
            profile=profile,
            tendencia=tendencia,
            zona_valida=zona_valida,
            confirmacao=confirmacao,
            emocao=emotion,
            risco_pct=risco_pct,
            risco_retorno=risco_retorno,
            volume_ok=volume_ok,
            contexto_macro=contexto_macro,
        )
        messages.append(cl_result.display())
        if not cl_result.approved:
            return ExecutionReport(permitted=False, trade=None, messages=messages)

        # ----------------------------------------------------------------
        # Stage 4 — Risk engine pre-check
        # ----------------------------------------------------------------
        risk_report = self.risk_engine.evaluate_before_trade(
            profile, session, risco_pct
        )
        messages += risk_report.messages
        if not risk_report.approved:
            if risk_report.lock_triggered:
                self.lock_system.lock(
                    profile, session,
                    risk_report.lock_reason,  # type: ignore
                )
            return ExecutionReport(permitted=False, trade=None, messages=messages)

        # ----------------------------------------------------------------
        # Stage 5 — Execute & compute result
        # ----------------------------------------------------------------
        pnl = self._calculate_pnl(direction, entry_price, exit_price, size, risco_pct)
        result = (
            TradeResult.WIN  if pnl > 0.001 else
            TradeResult.LOSS if pnl < -0.001 else
            TradeResult.BE
        )

        trade = Trade(
            id=str(uuid.uuid4())[:8].upper(),
            date=datetime.now(),
            asset=asset,
            direction=direction,
            strategy=strategy,
            entry_price=entry_price,
            exit_price=exit_price,
            size=size,
            result=result,
            pnl=pnl,
            emotion=emotion,
            followed_plan=followed_plan,
            notes=notes,
            setup_score=cl_result.score,
        )

        # ----------------------------------------------------------------
        # Stage 6 — Register result
        # ----------------------------------------------------------------
        session.trades.append(trade)
        session.emotion_log.append(emotion)
        self.risk_engine.register_trade_result(profile, session, trade)

        # Update capital
        profile.capital_atual += profile.capital_atual * pnl

        messages.append(
            f"[TRADE {trade.id}] {result.value} | "
            f"PnL: {pnl*100:+.2f}% | Score setup: {cl_result.score}/100"
        )
        logger.info("Trade %s executado: %s %.2f%%", trade.id, result.value, pnl * 100)

        # ----------------------------------------------------------------
        # Stage 7 — Post-trade risk re-evaluation
        # ----------------------------------------------------------------
        post_risk = self.risk_engine.evaluate_before_trade(profile, session, 0)
        if post_risk.lock_triggered:
            self.lock_system.lock(
                profile, session,
                post_risk.lock_reason,  # type: ignore
            )
            messages.append(
                f"[RISCO PÓS-TRADE] Sistema travado após execução — "
                f"{post_risk.lock_reason.value if post_risk.lock_reason else ''}"
            )

        return ExecutionReport(permitted=True, trade=trade, messages=messages)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _calculate_pnl(
        direction:   TradeDirection,
        entry:       float,
        exit_price:  float,
        size:        float,
        risco_pct:   float,
    ) -> float:
        """
        Simplified PnL as fraction of account equity.
        Win/loss magnitude is proportional to the R multiple achieved.
        """
        if direction == TradeDirection.LONG:
            price_change = (exit_price - entry) / entry
        else:
            price_change = (entry - exit_price) / entry

        # Scale to account risk: 1R = risco_pct of equity
        # price_change relative to position sizing implies R multiple
        r_multiple = price_change / risco_pct if risco_pct > 0 else 0
        return r_multiple * risco_pct
