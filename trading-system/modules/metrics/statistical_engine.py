"""
Statistical Validation Engine
==============================
Provides the mathematical backbone of the platform.  Every strategy must
pass statistical validation before it is considered "real" and the trader
is allowed to size up.

Core Functions
--------------
    calcularWinrate(trades)       → float (0–1)
    calcularExpectativa(trades)   → float  (expected R per trade)
    calcularDrawdown(trades)      → dict   {max_dd, avg_dd, current_dd}
    calcularSharpe(trades)        → float
    calcularProfitFactor(trades)  → float
    validarEstrategia(trades)     → bool + ValidationReport

Strategy Validation Rule
------------------------
    IF (len(trades) >= 100 AND expectativa > 0)
        → estrategia VÁLIDA (trader pode aumentar sizing)
    ELSE
        → estrategia BLOQUEADA (apenas tamanho mínimo permitido)
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import List, Sequence, Dict, Any

from data.models import Trade, TradeResult

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MIN_TRADES_FOR_VALIDATION = 100     # sample size required
MIN_EXPECTANCY            = 0.0     # must be positive (> 0 R per trade)
MIN_PROFIT_FACTOR         = 1.0     # gross_profit / gross_loss
MIN_WINRATE_DISPLAY       = 0.35    # below this → system warns about strategy


# ---------------------------------------------------------------------------
# Result Objects
# ---------------------------------------------------------------------------

@dataclass
class DrawdownResult:
    max_drawdown_pct:     float   # peak-to-trough in account %
    avg_drawdown_pct:     float
    current_drawdown_pct: float
    max_drawdown_streak:  int     # consecutive losses at worst DD


@dataclass
class ValidationReport:
    valid:              bool
    trades_count:       int
    winrate:            float
    expectancy:         float
    profit_factor:      float
    max_drawdown_pct:   float
    sharpe:             float
    messages:           List[str] = field(default_factory=list)
    strategy_grade:     str = "N/A"   # A, B, C, D, F

    def display(self) -> str:
        lines = [
            "=" * 58,
            "  RELATÓRIO DE VALIDAÇÃO ESTATÍSTICA",
            "=" * 58,
            f"  Trades na amostra   : {self.trades_count} "
            f"({'✔' if self.trades_count >= MIN_TRADES_FOR_VALIDATION else '✘ min 100'})",
            f"  Winrate             : {self.winrate*100:.1f}%",
            f"  Expectativa (R/trade): {self.expectancy:+.3f}R",
            f"  Profit Factor       : {self.profit_factor:.2f}",
            f"  Max Drawdown        : {self.max_drawdown_pct*100:.2f}%",
            f"  Sharpe Ratio        : {self.sharpe:.2f}",
            f"  Grau da Estratégia  : {self.strategy_grade}",
            "-" * 58,
        ]
        for msg in self.messages:
            lines.append(f"  {msg}")
        lines.append("-" * 58)
        lines.append(
            "  STATUS: ESTRATÉGIA VÁLIDA ✔" if self.valid
            else "  STATUS: ESTRATÉGIA NÃO VALIDADA ✘ — continue coletando dados"
        )
        lines.append("=" * 58)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class StatisticalEngine:
    """
    Pure-function statistical calculator.  All methods are static and
    work on any sequence of Trade objects.
    """

    # ------------------------------------------------------------------
    # Primary metrics
    # ------------------------------------------------------------------

    @staticmethod
    def calcularWinrate(trades: Sequence[Trade]) -> float:
        """
        calcularWinrate(trades) → float
        Fraction of winning trades (breakeven excluded from numerator).
        """
        if not trades:
            return 0.0
        wins = sum(1 for t in trades if t.result == TradeResult.WIN)
        return wins / len(trades)

    @staticmethod
    def calcularExpectativa(trades: Sequence[Trade]) -> float:
        """
        calcularExpectativa(trades) → float
        Mathematical expectancy expressed in R multiples.

        Formula:
            E = (winrate × avg_win_R) − (lossrate × avg_loss_R)

        A positive expectancy means the strategy makes money over time.
        """
        if not trades:
            return 0.0

        wins   = [t.pnl for t in trades if t.result == TradeResult.WIN]
        losses = [abs(t.pnl) for t in trades if t.result == TradeResult.LOSS]

        avg_win  = statistics.mean(wins)   if wins   else 0.0
        avg_loss = statistics.mean(losses) if losses else 0.0

        winrate  = len(wins)   / len(trades)
        lossrate = len(losses) / len(trades)

        return round((winrate * avg_win) - (lossrate * avg_loss), 6)

    @staticmethod
    def calcularDrawdown(trades: Sequence[Trade]) -> DrawdownResult:
        """
        calcularDrawdown(trades) → DrawdownResult
        Computes running peak-to-trough drawdown from PnL sequence.
        """
        if not trades:
            return DrawdownResult(0, 0, 0, 0)

        equity       = 1.0
        peak         = 1.0
        drawdowns    = []
        streak       = 0
        max_streak   = 0
        current_streak = 0

        for t in trades:
            equity *= (1 + t.pnl)
            if equity > peak:
                peak = equity
                streak = 0
            dd = (peak - equity) / peak
            drawdowns.append(dd)

            if t.result == TradeResult.LOSS:
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 0

        max_dd  = max(drawdowns)
        avg_dd  = statistics.mean(drawdowns)
        curr_dd = drawdowns[-1]

        return DrawdownResult(
            max_drawdown_pct=round(max_dd,  4),
            avg_drawdown_pct=round(avg_dd,  4),
            current_drawdown_pct=round(curr_dd, 4),
            max_drawdown_streak=max_streak,
        )

    @staticmethod
    def calcularProfitFactor(trades: Sequence[Trade]) -> float:
        """
        Gross profit / gross loss.
        > 1.0 is profitable; < 1.0 is losing money.
        """
        gross_profit = sum(t.pnl for t in trades if t.pnl > 0)
        gross_loss   = sum(abs(t.pnl) for t in trades if t.pnl < 0)
        if gross_loss == 0:
            return float("inf")
        return round(gross_profit / gross_loss, 4)

    @staticmethod
    def calcularSharpe(trades: Sequence[Trade], risk_free: float = 0.0) -> float:
        """
        Simplified Sharpe Ratio using trade PnL as returns.
        Higher is better; > 1.0 is considered acceptable.
        """
        if len(trades) < 2:
            return 0.0
        returns = [t.pnl for t in trades]
        avg_ret = statistics.mean(returns) - risk_free
        std_ret = statistics.stdev(returns)
        if std_ret == 0:
            return 0.0
        return round(avg_ret / std_ret, 4)

    # ------------------------------------------------------------------
    # Strategy validation
    # ------------------------------------------------------------------

    @staticmethod
    def validarEstrategia(trades: Sequence[Trade]) -> ValidationReport:
        """
        validarEstrategia(trades) → ValidationReport

        Core validation gate:
            IF (len(trades) >= 100 AND expectativa > 0) → VÁLIDA
            ELSE                                         → BLOQUEADA
        """
        engine   = StatisticalEngine()
        messages = []

        winrate      = engine.calcularWinrate(trades)
        expectancy   = engine.calcularExpectativa(trades)
        pf           = engine.calcularProfitFactor(trades)
        dd           = engine.calcularDrawdown(trades)
        sharpe       = engine.calcularSharpe(trades)
        count        = len(trades)

        # --- Validation criteria
        has_sample   = count >= MIN_TRADES_FOR_VALIDATION
        has_edge     = expectancy > MIN_EXPECTANCY
        valid        = has_sample and has_edge

        # --- Grading
        grade = StatisticalEngine._grade(winrate, expectancy, pf, sharpe)

        # --- Diagnostic messages
        if not has_sample:
            messages.append(
                f"Amostra insuficiente: {count}/{MIN_TRADES_FOR_VALIDATION} trades. "
                f"Faltam {MIN_TRADES_FOR_VALIDATION - count} trades para validação."
            )
        else:
            messages.append(f"Amostra válida: {count} trades registrados.")

        if not has_edge:
            messages.append(
                f"Expectativa negativa ou zero ({expectancy:+.3f}R). "
                "A estratégia está destruindo capital. Revise o setup."
            )
        else:
            messages.append(
                f"Edge confirmado: expectativa de {expectancy:+.3f}R por trade."
            )

        if winrate < MIN_WINRATE_DISPLAY:
            messages.append(
                f"Winrate baixo ({winrate*100:.1f}%). "
                "Certifique-se de que o R:R compensa a taxa de acerto."
            )

        if dd.max_drawdown_pct > 0.15:
            messages.append(
                f"Drawdown máximo elevado ({dd.max_drawdown_pct*100:.1f}%). "
                "Revise o sizing e stop-loss."
            )

        if pf > 1.5:
            messages.append(f"Profit Factor robusto: {pf:.2f}.")
        elif pf > 1.0:
            messages.append(f"Profit Factor marginal: {pf:.2f}. Melhore o R:R ou winrate.")

        return ValidationReport(
            valid=valid,
            trades_count=count,
            winrate=winrate,
            expectancy=expectancy,
            profit_factor=pf,
            max_drawdown_pct=dd.max_drawdown_pct,
            sharpe=sharpe,
            messages=messages,
            strategy_grade=grade,
        )

    # ------------------------------------------------------------------
    # Weekly / periodic reports
    # ------------------------------------------------------------------

    @staticmethod
    def weekly_summary(trades: Sequence[Trade]) -> Dict[str, Any]:
        """Quick summary dict for dashboard consumption."""
        engine = StatisticalEngine()
        dd     = engine.calcularDrawdown(trades)
        return {
            "total_trades":   len(trades),
            "winrate_pct":    round(engine.calcularWinrate(trades) * 100, 2),
            "expectancy_R":   round(engine.calcularExpectativa(trades), 4),
            "profit_factor":  engine.calcularProfitFactor(trades),
            "max_dd_pct":     round(dd.max_drawdown_pct * 100, 2),
            "sharpe":         engine.calcularSharpe(trades),
            "total_pnl_pct":  round(sum(t.pnl for t in trades) * 100, 4),
            "wins":           sum(1 for t in trades if t.result == TradeResult.WIN),
            "losses":         sum(1 for t in trades if t.result == TradeResult.LOSS),
            "breakevens":     sum(1 for t in trades if t.result == TradeResult.BE),
            "followed_plan":  sum(1 for t in trades if t.followed_plan),
            "plan_adherence": (
                round(sum(1 for t in trades if t.followed_plan) / len(trades) * 100, 1)
                if trades else 0
            ),
        }

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    @staticmethod
    def _grade(
        winrate: float, expectancy: float, pf: float, sharpe: float
    ) -> str:
        score = 0
        if winrate   >= 0.55: score += 25
        elif winrate >= 0.45: score += 15
        elif winrate >= 0.35: score += 5

        if expectancy >= 0.05: score += 25
        elif expectancy > 0:   score += 15

        if pf >= 2.0: score += 25
        elif pf >= 1.5: score += 15
        elif pf >= 1.0: score += 5

        if sharpe >= 1.5: score += 25
        elif sharpe >= 1.0: score += 15
        elif sharpe >= 0.5: score += 5

        if score >= 85: return "A"
        if score >= 65: return "B"
        if score >= 45: return "C"
        if score >= 25: return "D"
        return "F"
