"""
Performance Dashboard
=====================
Text-based dashboard that renders the trader's complete performance profile
in a clean, terminal-compatible format.

Panels
------
    ┌─ PERFIL DO TRADER ──────────────────────┐
    │ Nome / Nível / Status / XP              │
    └─────────────────────────────────────────┘

    ┌─ MÉTRICAS PRINCIPAIS ───────────────────┐
    │ Winrate | Expectativa | Profit Factor   │
    │ Drawdown | Sharpe | Capital             │
    └─────────────────────────────────────────┘

    ┌─ RISCO E DISCIPLINA ────────────────────┐
    │ Score Disciplina | Status Lock          │
    │ Perdas Consecutivas | Trades Hoje       │
    └─────────────────────────────────────────┘

    ┌─ EVOLUÇÃO SEMANAL ──────────────────────┐
    │ Sparkline de PnL semanal                │
    └─────────────────────────────────────────┘
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Dict, Any, Sequence

from data.models import Trade, TraderProfile, DailySession, SystemStatus, TraderLevel
from modules.metrics.statistical_engine import StatisticalEngine


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------

def _bar(value: float, max_value: float, width: int = 20, fill: str = "█") -> str:
    """Render a simple ASCII progress bar."""
    ratio  = min(value / max_value, 1.0) if max_value > 0 else 0.0
    filled = int(ratio * width)
    empty  = width - filled
    return f"[{fill * filled}{'░' * empty}] {value:.1f}/{max_value:.0f}"


def _sparkline(values: Sequence[float]) -> str:
    """Generate a Unicode sparkline from a list of floats."""
    if not values:
        return "—"
    chars = " ▁▂▃▄▅▆▇█"
    mn, mx = min(values), max(values)
    rng = mx - mn or 1
    return "".join(
        chars[int((v - mn) / rng * (len(chars) - 1))]
        for v in values
    )


def _status_badge(profile: TraderProfile) -> str:
    badges = {
        SystemStatus.ACTIVE: "[  ATIVO  ]",
        SystemStatus.LOCKED: "[ TRAVADO ]",
        SystemStatus.REVIEW: "[REVISÃO  ]",
    }
    return badges.get(profile.status, "[DESCONHECIDO]")


def _level_bar(profile: TraderProfile) -> str:
    from modules.study.progression_system import LEVEL_CONFIGS, TraderLevel
    order = [TraderLevel.INICIANTE, TraderLevel.INTERMEDIARIO, TraderLevel.AVANCADO]
    filled = sum(1 for l in order if order.index(l) <= order.index(profile.level))
    blocks = ["[■]" if i < filled else "[ ]" for i in range(3)]
    labels = ["  Inic.  ", " Interm. ", "  Avançd."]
    line1  = " → ".join(blocks)
    line2  = "  ".join(labels)
    return f"{line1}\n{line2}"


# ---------------------------------------------------------------------------
# Dashboard Class
# ---------------------------------------------------------------------------

class PerformanceDashboard:
    """
    Renders a complete performance dashboard to stdout.

    Usage
    -----
        dash = PerformanceDashboard()
        dash.render(profile, all_trades, session, weekly_pnl_history)
    """

    WIDTH = 60

    def render(
        self,
        profile:             TraderProfile,
        all_trades:          Sequence[Trade],
        session:             Optional[DailySession] = None,
        weekly_pnl_history:  Optional[List[float]] = None,
    ) -> str:
        sections = [
            self._header(),
            self._profile_panel(profile),
            self._metrics_panel(profile, all_trades),
            self._risk_panel(profile, session),
            self._evolution_panel(weekly_pnl_history or []),
            self._validation_panel(all_trades),
            self._footer(),
        ]
        output = "\n".join(sections)
        print(output)
        return output

    # ------------------------------------------------------------------
    # Panels
    # ------------------------------------------------------------------

    def _header(self) -> str:
        now  = datetime.now().strftime("%Y-%m-%d %H:%M")
        line = "=" * self.WIDTH
        return (
            f"\n{line}\n"
            f"{'TRADING TRAINER PLATFORM':^{self.WIDTH}}\n"
            f"{'Sistema Profissional de Treinamento':^{self.WIDTH}}\n"
            f"{now:^{self.WIDTH}}\n"
            f"{line}"
        )

    def _profile_panel(self, profile: TraderProfile) -> str:
        badge = _status_badge(profile)
        lvl   = _level_bar(profile)
        return (
            f"\n{'— PERFIL DO TRADER ':—<{self.WIDTH}}\n"
            f"  Nome    : {profile.name}\n"
            f"  Nível   : {profile.level.value}\n"
            f"  Status  : {badge}\n"
            f"  XP      : {profile.level_xp:.0f} pontos\n"
            f"\n  Progressão:\n  {lvl}\n"
            f"{'—' * self.WIDTH}"
        )

    def _metrics_panel(self, profile: TraderProfile, trades: Sequence[Trade]) -> str:
        if not trades:
            return (
                f"\n{'— MÉTRICAS PRINCIPAIS ':—<{self.WIDTH}}\n"
                f"  Nenhum trade registrado ainda.\n"
                f"{'—' * self.WIDTH}"
            )

        engine    = StatisticalEngine()
        winrate   = engine.calcularWinrate(trades)
        expectancy = engine.calcularExpectativa(trades)
        pf        = engine.calcularProfitFactor(trades)
        dd        = engine.calcularDrawdown(trades)
        sharpe    = engine.calcularSharpe(trades)
        total_pnl = sum(t.pnl for t in trades)
        capital   = profile.capital_atual
        wins      = sum(1 for t in trades if t.result.value == "Win")
        losses    = sum(1 for t in trades if t.result.value == "Loss")

        pnl_sign  = "+" if total_pnl >= 0 else ""

        return (
            f"\n{'— MÉTRICAS PRINCIPAIS ':—<{self.WIDTH}}\n"
            f"  Total Trades  : {len(trades)} (W:{wins} | L:{losses})\n"
            f"  Winrate       : {winrate*100:.1f}%  "
            f"{'✔' if winrate >= 0.50 else '⚠'}\n"
            f"  Expectativa   : {expectancy:+.4f}R/trade  "
            f"{'✔' if expectancy > 0 else '✘'}\n"
            f"  Profit Factor : {pf:.2f}  "
            f"{'✔' if pf >= 1.5 else ('~' if pf >= 1.0 else '✘')}\n"
            f"  Sharpe Ratio  : {sharpe:.2f}\n"
            f"  Max Drawdown  : {dd.max_drawdown_pct*100:.2f}%\n"
            f"  PnL Total     : {pnl_sign}{total_pnl*100:.2f}%\n"
            f"  Capital Atual : R${capital:,.2f}\n"
            f"{'—' * self.WIDTH}"
        )

    def _risk_panel(
        self,
        profile: TraderProfile,
        session: Optional[DailySession],
    ) -> str:
        disc_bar = _bar(profile.discipline_score, 100, width=25)
        lock_msg = (
            f"Motivo: {profile.lock_reason.value}" if profile.lock_reason else "Nenhum"
        )
        trades_today = len(session.trades) if session else 0
        pnl_today    = session.pnl_total if session else 0.0

        return (
            f"\n{'— RISCO E DISCIPLINA ':—<{self.WIDTH}}\n"
            f"  Disciplina    : {disc_bar}\n"
            f"  Status Lock   : {_status_badge(profile)}\n"
            f"  Motivo        : {lock_msg}\n"
            f"  Perdas Consec.: {profile.consecutive_losses}\n"
            f"  Trades Hoje   : {trades_today}/10\n"
            f"  PnL Hoje      : {pnl_today*100:+.2f}%\n"
            f"{'—' * self.WIDTH}"
        )

    def _evolution_panel(self, weekly_pnl: List[float]) -> str:
        spark = _sparkline(weekly_pnl)
        weeks = len(weekly_pnl)
        trend = ""
        if len(weekly_pnl) >= 2:
            delta = weekly_pnl[-1] - weekly_pnl[0]
            trend = f"(tendência: {'+' if delta >= 0 else ''}{delta*100:.2f}%)"

        return (
            f"\n{'— EVOLUÇÃO SEMANAL ':—<{self.WIDTH}}\n"
            f"  Semanas ativas: {weeks}\n"
            f"  Sparkline PnL : {spark} {trend}\n"
            f"  Detalhes:\n"
            + "\n".join(
                f"  Semana {i+1:02d}: {v*100:+.2f}%"
                for i, v in enumerate(weekly_pnl)
            )
            + f"\n{'—' * self.WIDTH}"
        )

    def _validation_panel(self, trades: Sequence[Trade]) -> str:
        from modules.metrics.statistical_engine import MIN_TRADES_FOR_VALIDATION
        count   = len(trades)
        missing = max(0, MIN_TRADES_FOR_VALIDATION - count)
        bar     = _bar(count, MIN_TRADES_FOR_VALIDATION, width=25)

        if count >= MIN_TRADES_FOR_VALIDATION:
            report = StatisticalEngine.validarEstrategia(trades)
            status = f"{'VÁLIDA ✔' if report.valid else 'INVÁLIDA ✘'}  |  Grau: {report.strategy_grade}"
        else:
            status = f"Coletando dados... faltam {missing} trades"

        return (
            f"\n{'— VALIDAÇÃO DE ESTRATÉGIA ':—<{self.WIDTH}}\n"
            f"  Amostra : {bar}\n"
            f"  Status  : {status}\n"
            f"{'—' * self.WIDTH}"
        )

    def _footer(self) -> str:
        quote = '"Consistência supera talento que ignora disciplina."'
        sep   = "=" * self.WIDTH
        return f"\n{sep}\n{quote:^{self.WIDTH}}\n{sep}\n"
