"""
Backtesting Module
==================
Simulates a trading strategy on historical trade setups to produce a
statistically meaningful performance report before live deployment.

Architecture
------------
- BacktestSetup  : Input record describing a historical trade opportunity.
- BacktestResult : Outcome of a single simulated trade.
- BacktestReport : Aggregate statistics of a full strategy test run.
- Backtester     : Orchestrates the simulation loop.

How It Works
------------
1. User defines a list of BacktestSetup records (from historical data).
2. Backtester applies the checklist rules to each setup.
3. Valid setups are "traded" using simulated entry/exit prices.
4. Results are fed into the StatisticalEngine for validation.
5. A BacktestReport is returned — if strategy is valid, trader may deploy.

Guard Against Curve-Fitting
---------------------------
The system requires an out-of-sample test (IS/OOS split = 70/30 by default).
A strategy that passes in-sample but fails OOS is flagged as over-fitted.
"""

from __future__ import annotations

import statistics
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Sequence

from data.models import (
    Trade, TradeDirection, TradeResult, TradeStrategy,
    EmotionalState,
)
from modules.metrics.statistical_engine import StatisticalEngine, ValidationReport

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEFAULT_RISK_PCT    = 0.01   # 1% risk per simulated trade
IN_SAMPLE_RATIO     = 0.70   # 70% IS / 30% OOS split
SLIPPAGE_PCT        = 0.0005 # 0.05% slippage per trade
COMMISSION_PCT      = 0.0004 # 0.04% commission per trade


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass
class BacktestSetup:
    """
    Describes a single historical trade opportunity for backtesting.
    Mirrors the data a trader would annotate on a chart.
    """
    date:          datetime
    asset:         str
    direction:     TradeDirection
    strategy:      TradeStrategy
    entry_price:   float
    stop_price:    float          # defines 1R of risk
    target_price:  float          # where the position would exit
    tendencia:     bool = True
    zona_valida:   bool = True
    confirmacao:   bool = True

    @property
    def risk_reward_ratio(self) -> float:
        risk   = abs(self.entry_price - self.stop_price)
        reward = abs(self.target_price - self.entry_price)
        return round(reward / risk, 2) if risk > 0 else 0.0

    @property
    def hit_target(self) -> bool:
        """True if the trade direction matches the price movement to target."""
        if self.direction == TradeDirection.LONG:
            return self.target_price > self.entry_price
        return self.target_price < self.entry_price


@dataclass
class BacktestResult:
    """Outcome of a single simulated trade in backtest."""
    setup:      BacktestSetup
    trade:      Trade
    is_sample:  bool       # True = in-sample, False = out-of-sample


@dataclass
class BacktestReport:
    """Aggregate performance report for a full backtest run."""
    strategy_name:      str
    asset:              str
    total_setups:       int
    executed_trades:    int
    skipped_setups:     int          # failed checklist
    is_validation:      ValidationReport
    oos_validation:     Optional[ValidationReport]
    is_overfit_risk:    bool
    net_pnl_pct:        float
    commission_cost_pct: float
    messages:           List[str] = field(default_factory=list)

    def display(self) -> str:
        lines = [
            "=" * 62,
            f"  BACKTEST: {self.strategy_name} | {self.asset}",
            "=" * 62,
            f"  Setups analisados    : {self.total_setups}",
            f"  Trades executados    : {self.executed_trades}",
            f"  Setups ignorados     : {self.skipped_setups} (checklist falhou)",
            f"  PnL líquido          : {self.net_pnl_pct:+.2f}%",
            f"  Custo de comissão    : {self.commission_cost_pct:.2f}%",
            "-" * 62,
            "  [IN-SAMPLE]",
        ]
        if self.is_validation:
            lines.append(self.is_validation.display())
        if self.oos_validation:
            lines += ["-" * 62, "  [OUT-OF-SAMPLE]"]
            lines.append(self.oos_validation.display())
        lines += [
            "-" * 62,
            f"  Risco de Overfitting : {'ALTO ⚠' if self.is_overfit_risk else 'Baixo ✔'}",
            "-" * 62,
        ]
        for m in self.messages:
            lines.append(f"  {m}")
        lines.append("=" * 62)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Backtester Engine
# ---------------------------------------------------------------------------

class Backtester:
    """
    Simulates a strategy on a list of BacktestSetup records.

    Usage
    -----
        bt = Backtester()
        report = bt.run(
            setups        = historical_setups,
            strategy_name = "Pullback EMA 21",
            asset         = "BTCUSDT",
            win_probability = 0.55,  # used when target/stop are hit randomly
        )
        print(report.display())
    """

    def run(
        self,
        setups:           Sequence[BacktestSetup],
        strategy_name:    str,
        asset:            str,
        win_probability:  float = 0.50,    # for simulation when outcome unknown
        risk_pct:         float = DEFAULT_RISK_PCT,
        is_ratio:         float = IN_SAMPLE_RATIO,
    ) -> BacktestReport:
        """
        Full backtest run with IS/OOS split and overfitting detection.
        """
        if not setups:
            return BacktestReport(
                strategy_name=strategy_name,
                asset=asset,
                total_setups=0,
                executed_trades=0,
                skipped_setups=0,
                is_validation=None,
                oos_validation=None,
                is_overfit_risk=False,
                net_pnl_pct=0.0,
                commission_cost_pct=0.0,
                messages=["Nenhum setup fornecido para backtest."],
            )

        # Chronological order
        ordered = sorted(setups, key=lambda s: s.date)
        split_idx = int(len(ordered) * is_ratio)
        in_sample  = ordered[:split_idx]
        oos_sample = ordered[split_idx:]

        # Execute simulation for each partition
        is_results  = self._simulate(in_sample,  risk_pct, win_probability)
        oos_results = self._simulate(oos_sample, risk_pct, win_probability)

        all_results = is_results + oos_results
        all_trades  = [r.trade for r in all_results]

        executed  = len(all_results)
        skipped   = len(ordered) - executed
        total_pnl = sum(t.pnl for t in all_trades)
        total_commission = executed * (COMMISSION_PCT + SLIPPAGE_PCT)
        net_pnl   = total_pnl - total_commission

        is_trades   = [r.trade for r in is_results]
        oos_trades  = [r.trade for r in oos_results]

        is_val  = StatisticalEngine.validarEstrategia(is_trades)  if is_trades  else None
        oos_val = StatisticalEngine.validarEstrategia(oos_trades) if oos_trades else None

        # Overfitting heuristic: valid IS but invalid OOS, or expectancy drops > 50%
        overfit = False
        messages = []
        if is_val and oos_val:
            if is_val.valid and not oos_val.valid:
                overfit = True
                messages.append(
                    "ALERTA: Estratégia passa no in-sample mas falha no out-of-sample. "
                    "Provável overfitting. NÃO opere com esta versão."
                )
            elif is_val.expectancy > 0 and oos_val.expectancy < is_val.expectancy * 0.5:
                overfit = True
                messages.append(
                    f"ALERTA: Expectativa cai de {is_val.expectancy:+.3f}R (IS) "
                    f"para {oos_val.expectancy:+.3f}R (OOS) — degradação excessiva."
                )
            else:
                messages.append("Estratégia mostra consistência IS/OOS — baixo risco de overfitting.")

        if net_pnl > 0:
            messages.append(
                f"Estratégia lucrativa após custos: {net_pnl*100:+.2f}% líquido."
            )
        else:
            messages.append(
                f"Estratégia não lucrativa após custos: {net_pnl*100:+.2f}%. "
                "Revise R:R, winrate ou reduza frequência."
            )

        return BacktestReport(
            strategy_name=strategy_name,
            asset=asset,
            total_setups=len(ordered),
            executed_trades=executed,
            skipped_setups=skipped,
            is_validation=is_val,
            oos_validation=oos_val,
            is_overfit_risk=overfit,
            net_pnl_pct=round(net_pnl * 100, 4),
            commission_cost_pct=round(total_commission * 100, 4),
            messages=messages,
        )

    # ------------------------------------------------------------------
    # Internal simulation
    # ------------------------------------------------------------------

    def _simulate(
        self,
        setups:          Sequence[BacktestSetup],
        risk_pct:        float,
        win_probability: float,
    ) -> List[BacktestResult]:
        """
        Apply checklist filter and simulate trade outcome for each setup.
        Outcome is determined by win_probability (Monte Carlo style).
        """
        import random
        results: List[BacktestResult] = []

        for setup in setups:
            # Checklist filter
            if not (setup.tendencia and setup.zona_valida
                    and setup.confirmacao and setup.risk_reward_ratio >= 2.0):
                continue

            # Simulate outcome
            won = random.random() < win_probability
            if won:
                pnl    = risk_pct * setup.risk_reward_ratio
                result = TradeResult.WIN
                exit_p = setup.target_price
            else:
                pnl    = -risk_pct
                result = TradeResult.LOSS
                exit_p = setup.stop_price

            # Apply slippage
            pnl -= SLIPPAGE_PCT

            trade = Trade(
                id=str(uuid.uuid4())[:8].upper(),
                date=setup.date,
                asset=setup.asset,
                direction=setup.direction,
                strategy=setup.strategy,
                entry_price=setup.entry_price,
                exit_price=exit_p,
                size=1.0,
                result=result,
                pnl=pnl,
                emotion=EmotionalState.CONTROLADO,
                followed_plan=True,
                notes="[BACKTEST]",
                setup_score=80 if setup.tendencia and setup.zona_valida and setup.confirmacao else 50,
            )
            results.append(BacktestResult(setup=setup, trade=trade, is_sample=True))

        return results
