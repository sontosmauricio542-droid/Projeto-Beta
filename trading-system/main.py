"""
Trading Trainer Platform — Main Entry Point
============================================
Professional-grade trader training system simulating a prop-firm environment.

Usage
-----
    # Run the 4-week simulation (full system demo)
    python main.py simulate

    # Launch interactive trading session
    python main.py session --name "João Silva"

    # Run backtesting on a strategy
    python main.py backtest

    # Show architecture overview
    python main.py info
"""

from __future__ import annotations

import sys
import os

# Ensure the trading-system directory is on the path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)


def cmd_simulate():
    """Run the complete 4-week trader simulation."""
    from simulation.four_week_simulation import simulate
    simulate()


def cmd_session(trader_name: str = "Trader"):
    """Launch an interactive single-day trading session demo."""
    from datetime import datetime
    from data.models import (
        TraderProfile, EmotionalState, TradeDirection, TradeStrategy,
    )
    from modules.risk.risk_engine import RiskEngine
    from modules.lock.lock_system import LockSystem
    from modules.execution.checklist import ChecklistEngine
    from modules.execution.anti_overtrading import AntiOvertradingEngine
    from modules.execution.trade_executor import TradeExecutor
    from modules.journal.trade_journal import TradingJournal
    from modules.metrics.statistical_engine import StatisticalEngine
    from modules.study.progression_system import ProgressionSystem
    from logic.daily_routine import DailyRoutineEngine
    from dashboard.performance_dashboard import PerformanceDashboard

    profile = TraderProfile(name=trader_name)

    risk_engine = RiskEngine()
    lock_system = LockSystem()
    executor    = TradeExecutor(
        risk_engine, lock_system, ChecklistEngine(), AntiOvertradingEngine()
    )
    journal     = TradingJournal()
    stats       = StatisticalEngine()
    progression = ProgressionSystem()
    routine     = DailyRoutineEngine(
        profile, risk_engine, lock_system, executor, journal, stats, progression
    )
    dash        = PerformanceDashboard()

    print("\n" + "=" * 62)
    print(f"  SESSÃO DE TRADING — {trader_name}")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 62)

    # Demo session
    session = routine.startDay()
    routine.analiseMercado(
        bias="Alta — BTC acima da EMA200 semanal",
        plano="Aguardar pullback na H4 para a EMA21. Entro apenas com engolfo "
              "de alta confirmado. Stop abaixo da mínima do pullback. "
              "Alvo: próxima resistência. Máximo 2 trades.",
        ativos_watch=["BTCUSDT", "ETHUSDT"],
    )

    print("\n  Executando trade exemplar...")
    report = routine.executarTrade(
        asset="BTCUSDT",
        direction=TradeDirection.LONG,
        strategy=TradeStrategy.PULLBACK,
        entry_price=65_000.0,
        exit_price=67_200.0,
        size=0.01,
        emotion=EmotionalState.CONTROLADO,
        tendencia=True,
        zona_valida=True,
        confirmacao=True,
        risco_pct=0.01,
        risco_retorno=3.3,
        notes="Pullback EMA21 H4 confirmado com engolfo de alta e volume acima da média.",
        followed_plan=True,
    )
    routine.registrarDiario(EmotionalState.CONTROLADO, "Trade dentro do plano.")
    routine.atualizarMetricas()

    eod = routine.endDay(
        "Ótima sessão. Aguardei o setup ideal, operei com disciplina, "
        "respeito ao risco e não cedi à pressão de overtrade."
    )

    dash.render(
        profile=profile,
        all_trades=journal.all_trades(),
        session=session,
        weekly_pnl_history=[eod["pnl_total_pct"] / 100],
    )


def cmd_backtest():
    """Demo backtest using generated setups."""
    from datetime import datetime, timedelta
    import random
    from data.models import TradeDirection, TradeStrategy
    from modules.backtesting.backtester import Backtester, BacktestSetup

    random.seed(42)
    setups = []
    base_date = datetime(2024, 1, 1)

    for i in range(150):
        direction = random.choice([TradeDirection.LONG, TradeDirection.SHORT])
        entry     = random.uniform(60_000, 70_000)
        stop      = entry * (0.99 if direction == TradeDirection.LONG else 1.01)
        target    = entry * (1.03 if direction == TradeDirection.LONG else 0.97)

        setups.append(BacktestSetup(
            date=base_date + timedelta(days=i),
            asset="BTCUSDT",
            direction=direction,
            strategy=TradeStrategy.PULLBACK,
            entry_price=entry,
            stop_price=stop,
            target_price=target,
            tendencia=random.random() > 0.2,
            zona_valida=random.random() > 0.25,
            confirmacao=random.random() > 0.3,
        ))

    bt = Backtester()
    report = bt.run(
        setups=setups,
        strategy_name="Pullback EMA 21",
        asset="BTCUSDT",
        win_probability=0.54,
    )
    print(report.display())


def cmd_info():
    """Print the system architecture overview."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║         TRADING TRAINER PLATFORM — ARQUITETURA              ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  /trading-system                                             ║
║  ├── /config            → Parâmetros centrais do sistema     ║
║  ├── /data                                                   ║
║  │   └── /models        → Types, Trade, DailySession, Profile║
║  ├── /modules                                                ║
║  │   ├── /risk          → RiskEngine (loss, sequential lock) ║
║  │   ├── /lock          → LockSystem (global lock/unlock)    ║
║  │   ├── /execution     → Checklist + AntiOvertrading +      ║
║  │   │                    TradeExecutor                      ║
║  │   ├── /journal       → TradingJournal + lie detector      ║
║  │   ├── /metrics       → StatisticalEngine (validation)     ║
║  │   ├── /backtesting   → Backtester (IS/OOS + overfitting)  ║
║  │   └── /study         → ProgressionSystem + XP + Curriculum║
║  ├── /logic             → DailyRoutineEngine (pipeline)      ║
║  ├── /dashboard         → PerformanceDashboard (terminal UI) ║
║  ├── /simulation        → 4-week realistic simulation        ║
║  └── main.py            → Entry point (CLI)                  ║
║                                                              ║
╠══════════════════════════════════════════════════════════════╣
║  Comandos:                                                   ║
║    python main.py simulate   → Simulação de 4 semanas        ║
║    python main.py session    → Sessão interativa demo        ║
║    python main.py backtest   → Backtest de estratégia        ║
║    python main.py info       → Esta tela                     ║
╚══════════════════════════════════════════════════════════════╝
    """)


# ---------------------------------------------------------------------------
# CLI dispatch
# ---------------------------------------------------------------------------

COMMANDS = {
    "simulate": cmd_simulate,
    "session":  cmd_session,
    "backtest": cmd_backtest,
    "info":     cmd_info,
}

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "info"
    name = sys.argv[2] if len(sys.argv) > 2 else "Trader"

    if cmd not in COMMANDS:
        print(f"Comando desconhecido: '{cmd}'")
        print(f"Disponíveis: {', '.join(COMMANDS)}")
        sys.exit(1)

    if cmd == "session":
        cmd_session(name)
    else:
        COMMANDS[cmd]()
