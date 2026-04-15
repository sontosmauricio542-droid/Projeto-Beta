"""
Daily Routine Engine
====================
Orchestrates the full daily trading workflow as a structured, sequential
pipeline. Forces the trader through mandatory steps — skipping any step
blocks access to the next.

Daily Flow
----------
    startDay()
      ↓
    analiseMercado()        [mandatory: market bias + trade plan]
      ↓
    checklistPrétrade()     [per trade: all gates must pass]
      ↓
    validarTrade()          [risk + overtrading check]
      ↓
    executarTrade()         [execution engine]
      ↓
    registrarDiario()       [journal + emotion log]
      ↓
    atualizarMetricas()     [statistical engine update]
      ↓
    endDay()                [EOD review + lock assessment]

State Machine
-------------
    BEFORE_MARKET → ANALYSIS → TRADING → REVIEW → CLOSED
    Any risk violation → LOCKED (requires explicit unlock)
"""

from __future__ import annotations

import logging
from datetime import datetime
from enum import Enum, auto
from typing import Optional, List

from data.models import (
    TraderProfile, DailySession, EmotionalState,
    TradeDirection, TradeStrategy, SystemStatus,
)
from modules.risk.risk_engine import RiskEngine
from modules.lock.lock_system import LockSystem
from modules.execution.trade_executor import TradeExecutor, ExecutionReport
from modules.journal.trade_journal import TradingJournal
from modules.metrics.statistical_engine import StatisticalEngine
from modules.study.progression_system import ProgressionSystem

logger = logging.getLogger(__name__)


class DayPhase(Enum):
    BEFORE_MARKET = auto()
    ANALYSIS      = auto()
    TRADING       = auto()
    REVIEW        = auto()
    CLOSED        = auto()
    LOCKED        = auto()


class DailyRoutineEngine:
    """
    Enforces the daily trading protocol.

    Calling methods out of sequence raises a RuntimeError, ensuring
    the trader cannot skip preparation steps.

    Usage
    -----
        engine = DailyRoutineEngine(profile, risk_engine, lock_system,
                                    executor, journal, stats, progression)

        session = engine.startDay()
        engine.analiseMercado(bias="Altista", plano="Aguardar pullback EMA21")
        report  = engine.executarTrade(...)
        engine.registrarDiario(trade, emotion=EmotionalState.CONTROLADO)
        engine.atualizarMetricas()
        engine.endDay(review_notes="Operação dentro do plano...")
    """

    def __init__(
        self,
        profile:      TraderProfile,
        risk_engine:  RiskEngine,
        lock_system:  LockSystem,
        executor:     TradeExecutor,
        journal:      TradingJournal,
        stats:        StatisticalEngine,
        progression:  ProgressionSystem,
    ):
        self.profile     = profile
        self.risk_engine = risk_engine
        self.lock_system = lock_system
        self.executor    = executor
        self.journal     = journal
        self.stats       = stats
        self.progression = progression

        self.session:   Optional[DailySession] = None
        self.phase:     DayPhase = DayPhase.BEFORE_MARKET
        self._report_log: List[str] = []

    # ------------------------------------------------------------------
    # Pipeline steps
    # ------------------------------------------------------------------

    def startDay(self) -> DailySession:
        """
        startDay() — initialises a new trading session.
        Must be called before any other daily operation.
        """
        self._assert_phase(DayPhase.BEFORE_MARKET)

        now = datetime.now()
        self.session = DailySession(date=now)

        # Check if system is already locked from prior session
        if self.profile.status == SystemStatus.LOCKED:
            self.phase = DayPhase.LOCKED
            self._log(
                "[START DAY] Sistema TRAVADO desde sessão anterior. "
                "Complete a revisão obrigatória antes de operar."
            )
            return self.session

        self.phase = DayPhase.ANALYSIS
        self.profile.weeks_active += 0  # incremented per week by progression module
        self._log(f"[START DAY] Sessão iniciada em {now.strftime('%Y-%m-%d %H:%M')}")
        self._log(f"Capital: R${self.profile.capital_atual:,.2f} | "
                  f"Nível: {self.profile.level.value} | "
                  f"Disciplina: {self.profile.discipline_score:.1f}%")
        return self.session

    def analiseMercado(
        self,
        bias:          str,
        plano:         str,
        ativos_watch:  Optional[List[str]] = None,
    ) -> None:
        """
        analiseMercado() — mandatory market analysis and trade plan.
        Trader must define directional bias and plan before seeing charts.
        """
        self._assert_phase(DayPhase.ANALYSIS)

        if len(plano.strip()) < 20:
            raise ValueError(
                "Plano do dia muito vago. Descreva com detalhes: "
                "qual ativo, qual nível, qual tipo de setup você espera."
            )

        self.session.market_analysis = bias
        self.session.daily_plan      = plano
        self._log(f"[ANÁLISE] Bias: {bias}")
        self._log(f"[PLANO] {plano}")
        if ativos_watch:
            self._log(f"[WATCHLIST] {', '.join(ativos_watch)}")

        self.phase = DayPhase.TRADING
        self._log("[TRADING] Fase de trading liberada. Aguarde setups válidos.")

    def executarTrade(
        self,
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
        notes:          str = "",
        followed_plan:  bool = True,
        volume_ok:      bool = True,
        contexto_macro: bool = True,
    ) -> ExecutionReport:
        """
        executarTrade() — attempts to execute a single trade.
        Runs full validation pipeline; returns ExecutionReport.
        """
        if self.phase == DayPhase.LOCKED:
            return ExecutionReport(
                permitted=False,
                trade=None,
                messages=["[BLOQUEADO] Sistema travado. Desbloqueie antes de operar."],
            )

        self._assert_phase(DayPhase.TRADING)

        report = self.executor.attempt_trade(
            profile=self.profile,
            session=self.session,
            asset=asset,
            direction=direction,
            strategy=strategy,
            entry_price=entry_price,
            exit_price=exit_price,
            size=size,
            emotion=emotion,
            tendencia=tendencia,
            zona_valida=zona_valida,
            confirmacao=confirmacao,
            risco_pct=risco_pct,
            risco_retorno=risco_retorno,
            notes=notes,
            followed_plan=followed_plan,
            volume_ok=volume_ok,
            contexto_macro=contexto_macro,
        )

        for msg in report.messages:
            self._log(msg)

        if self.profile.status == SystemStatus.LOCKED:
            self.phase = DayPhase.LOCKED
            self._log("[SISTEMA] Conta travada durante sessão — operações encerradas.")

        # Award XP for trade attempt (successful or not — discipline is rewarded)
        if report.trade:
            self.progression.award_xp(self.profile, report.trade)

        return report

    def registrarDiario(
        self,
        emotion: EmotionalState,
        notes:   str = "",
    ) -> None:
        """
        registrarDiario() — logs the emotional state after a trade.
        Called after each trade to maintain a real-time emotion log.
        """
        self.session.emotion_log.append(emotion)
        if notes:
            self._log(f"[DIÁRIO] {notes}")

        if self.session.trades:
            last_trade = self.session.trades[-1]
            entry = self.journal.register(last_trade, self.session)
            if entry.lies_detected:
                for lie in entry.lies_detected:
                    self._log(f"[INCONSISTÊNCIA DETECTADA] {lie}")

    def atualizarMetricas(self) -> None:
        """
        atualizarMetricas() — recalculates all performance metrics.
        Should be called at least once per session (ideally after each trade).
        """
        all_trades = self.journal.all_trades()
        if not all_trades:
            self._log("[MÉTRICAS] Nenhum trade registrado ainda.")
            return

        summary = self.stats.weekly_summary(all_trades)
        self.profile.winrate     = summary["winrate_pct"] / 100
        self.profile.expectancy  = summary["expectancy_R"]

        self._log(
            f"[MÉTRICAS] Winrate: {summary['winrate_pct']}% | "
            f"Expectativa: {summary['expectancy_R']:+.3f}R | "
            f"PnL: {summary['total_pnl_pct']:+.2f}%"
        )

    def endDay(self, review_notes: str = "") -> dict:
        """
        endDay() — closes the trading session and generates EOD report.
        Performs daily review: discipline assessment + lock check.
        """
        if self.phase not in {DayPhase.TRADING, DayPhase.LOCKED, DayPhase.REVIEW}:
            raise RuntimeError(
                "endDay() chamado em fase incorreta. Complete as etapas anteriores."
            )

        self.phase = DayPhase.REVIEW
        eod = self.journal.daily_review(self.session.date)

        self._log("=" * 55)
        self._log("  REVISÃO FIM DE DIA")
        self._log("=" * 55)
        self._log(f"  Trades: {eod['total_trades']} | W:{eod['wins']} L:{eod['losses']}")
        self._log(f"  PnL: {eod['pnl_total_pct']:+.4f}%")
        self._log(f"  Aderência ao plano: {eod['aderencia_ao_plano']}")
        self._log(f"  Score médio de setup: {eod['avg_score_setup']}/100")
        self._log(f"  Inconsistências detectadas: {eod['inconsistencias']}")

        if review_notes:
            self._log(f"[REVISÃO] {review_notes}")

        # Check if lock should persist or can be lifted
        if self.profile.status == SystemStatus.LOCKED and review_notes:
            ok, msg = self.lock_system.attempt_unlock(self.profile, review_notes)
            self._log(f"[DESBLOQUEIO] {msg}")

        self.phase = DayPhase.CLOSED
        self._log("  Sessão encerrada.")

        eod["log_sessao"]   = list(self._report_log)
        eod["capital_atual"] = round(self.profile.capital_atual, 2)
        return eod

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def get_session_log(self) -> List[str]:
        return list(self._report_log)

    def _log(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        entry = f"[{ts}] {msg}"
        self._report_log.append(entry)
        logger.info(msg)

    def _assert_phase(self, expected: DayPhase) -> None:
        if self.phase != expected:
            raise RuntimeError(
                f"Operação inválida na fase '{self.phase.name}'. "
                f"Fase esperada: '{expected.name}'. "
                "Siga o fluxo obrigatório da rotina diária."
            )
