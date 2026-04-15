"""
4-Week User Simulation
======================
Simulates a realistic trader journey over 4 weeks, including:
- Real mistakes (overtrading, ignoring checklist, revenge trades)
- Losses, locks, and forced reviews
- Gradual improvement through discipline
- Level progression by week 4

This file serves as both a demonstration and a system integration test.

Week Structure
--------------
Week 1 — Iniciante clássico: erros básicos, primeiro lock por perda diária
Week 2 — Correção parcial: melhora disciplina, ainda comete overtrading
Week 3 — Consistência emergente: segue o plano, win streak, desbloqueio rápido
Week 4 — Execução profissional: disciplina alta, validação estatística próxima

Run
---
    python simulation/four_week_simulation.py
"""

from __future__ import annotations

import sys
import os
import logging

# Allow running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import datetime, timedelta
from typing import List

from data.models import (
    TraderProfile, TraderLevel, EmotionalState, SystemStatus,
    TradeDirection, TradeStrategy, DailySession,
)
from modules.risk.risk_engine import RiskEngine
from modules.lock.lock_system import LockSystem
from modules.execution.checklist import ChecklistEngine
from modules.execution.anti_overtrading import AntiOvertradingEngine
from modules.execution.trade_executor import TradeExecutor
from modules.journal.trade_journal import TradingJournal
from modules.metrics.statistical_engine import StatisticalEngine
from modules.study.progression_system import ProgressionSystem
from logic.daily_routine import DailyRoutineEngine, DayPhase
from dashboard.performance_dashboard import PerformanceDashboard

logging.basicConfig(level=logging.WARNING)  # suppress verbose logs during sim

# ---------------------------------------------------------------------------
# Simulation helpers
# ---------------------------------------------------------------------------

def make_engine(profile: TraderProfile):
    risk_engine = RiskEngine()
    lock_system = LockSystem()
    checklist   = ChecklistEngine()
    ot_engine   = AntiOvertradingEngine()
    executor    = TradeExecutor(risk_engine, lock_system, checklist, ot_engine)
    journal     = TradingJournal()
    stats       = StatisticalEngine()
    progression = ProgressionSystem()
    routine     = DailyRoutineEngine(
        profile, risk_engine, lock_system, executor, journal, stats, progression
    )
    return routine, journal, stats, progression, lock_system


def print_section(title: str) -> None:
    print("\n" + "=" * 65)
    print(f"  {title}")
    print("=" * 65)


def quick_trade(
    routine: DailyRoutineEngine,
    asset="BTCUSDT",
    direction=TradeDirection.LONG,
    strategy=TradeStrategy.PULLBACK,
    entry=65_000.0,
    exit_p=66_500.0,
    emotion=EmotionalState.CONTROLADO,
    tendencia=True,
    zona=True,
    confirm=True,
    risco=0.01,
    rr=3.0,
    notes="",
    followed=True,
):
    """Shorthand for executing a trade in the simulation."""
    report = routine.executarTrade(
        asset=asset,
        direction=direction,
        strategy=strategy,
        entry_price=entry,
        exit_price=exit_p,
        emotion=emotion,
        tendencia=tendencia,
        zona_valida=zona,
        confirmacao=confirm,
        risco_pct=risco,
        risco_retorno=rr,
        size=0.01,
        notes=notes,
        followed_plan=followed,
    )
    routine.registrarDiario(emotion, notes)
    return report


# ---------------------------------------------------------------------------
# 4-Week Simulation
# ---------------------------------------------------------------------------

def simulate() -> None:
    """Full 4-week trader simulation with realistic behaviour patterns."""

    profile = TraderProfile(
        name="João Silva",
        capital_inicial=10_000.0,
        capital_atual=10_000.0,
    )

    routine, journal, stats, progression, lock_system = make_engine(profile)
    weekly_pnl: List[float] = []
    dash = PerformanceDashboard()

    # ===================================================================
    # WEEK 1 — Classic beginner: emotional, undisciplined, first lock
    # ===================================================================
    print_section("SEMANA 1 — INICIANTE: Erros clássicos e primeiro travamento")

    w1_pnl = 0.0

    # Day 1 — Impulsive start, trades without full checklist
    routine.profile = profile
    session = routine.startDay()
    routine.analiseMercado(
        bias="Alta",
        plano="BTC acima da EMA200 no diário. Procurar pullback na H1."
    )
    print("\n  [DIA 1] Três trades impulsivos sem seguir checklist completo...")

    # Trade 1: Valid setup - WIN
    r = quick_trade(routine, exit_p=66_200.0, notes="Pullback EMA21 confirmado")
    print(f"  Trade 1: {'WIN' if r.permitted and r.trade and r.trade.pnl > 0 else 'BLOCKED/LOSS'}")

    # Trade 2: Revenge after small loss — emotional state flagged
    r = quick_trade(
        routine, exit_p=64_000.0,
        emotion=EmotionalState.IMPULSIVO,
        followed=False,
        notes="Entrei rápido sem confirmar",
    )
    print(f"  Trade 2: {'BLOCKED (emocao)' if not r.permitted else 'LOSS — deveria ter sido bloqueado'}")

    # Trade 3: Without trend confirmation
    r = quick_trade(
        routine, tendencia=False, rr=1.5,
        notes="Operei contra a tendência por impaciência",
        followed=False,
    )
    print(f"  Trade 3: {'BLOCKED (checklist)' if not r.permitted else 'Executado'}")

    eod = routine.endDay("Errei muito hoje. Operei com emoção.")
    w1_pnl += eod["pnl_total_pct"]
    print(f"  EOD Dia 1 — PnL: {eod['pnl_total_pct']:+.4f}% | "
          f"Disciplina: {profile.discipline_score:.1f}%")

    # Day 2 — Overtrading + hit daily loss limit → LOCK
    routine = DailyRoutineEngine(
        profile, RiskEngine(), lock_system, routine.executor,
        journal, stats, progression
    )
    session = routine.startDay()

    if profile.status != SystemStatus.LOCKED:
        routine.analiseMercado(
            bias="Lateral",
            plano="Mercado sem tendência clara. Aguardar breakout do range."
        )
        print("\n  [DIA 2] Overtrading: trader ignora o plano e abre trade atrás de trade...")

        # Simulate heavy losses to trigger daily loss limit
        for i in range(5):
            r = quick_trade(
                routine,
                exit_p=64_000.0,  # all losses
                emotion=EmotionalState.FRUSTRADO,
                followed=False,
                notes=f"Revenge trade #{i+1}",
            )
            status = "BLOQUEADO" if not r.permitted else f"LOSS #{i+1}"
            print(f"  Trade {i+1}: {status}")
            if profile.status == SystemStatus.LOCKED:
                print("  *** SISTEMA TRAVADO POR LIMITE DE PERDA DIÁRIA ***")
                break

        eod = routine.endDay(
            "Perdi o controle. Operai 5 vezes contra meu plano. Preciso parar."
        )
    else:
        print("\n  [DIA 2] Sistema já travado — operações bloqueadas automaticamente.")
        eod = {"pnl_total_pct": 0.0}

    w1_pnl += eod["pnl_total_pct"]
    weekly_pnl.append(w1_pnl / 100)  # convert to fraction

    print(f"\n  FIM SEMANA 1 | PnL: {w1_pnl:+.2f}% | Status: {profile.status.value}")
    print(f"  Disciplina: {profile.discipline_score:.1f}% | XP: {profile.level_xp:.0f}")

    # ===================================================================
    # WEEK 2 — Partial correction: review done, partial discipline
    # ===================================================================
    print_section("SEMANA 2 — CORREÇÃO PARCIAL: Revisão feita, disciplina ainda frágil")

    # Force unlock for simulation (simulating 24h cooling + review)
    profile.status = SystemStatus.ACTIVE
    profile.lock_reason = None
    profile.pending_review = False
    profile.consecutive_losses = 0
    profile.discipline_score = min(100, profile.discipline_score + 10)
    print("  [DESBLOQUEIO] Revisão de 24h completada. Sistema reativado.")

    w2_pnl = 0.0
    for day_num in range(3, 6):
        # Create fresh routine per day
        routine_d = DailyRoutineEngine(
            profile, RiskEngine(), LockSystem(), routine.executor,
            journal, stats, progression
        )
        session = routine_d.startDay()
        if profile.status == SystemStatus.LOCKED:
            print(f"  [DIA {day_num}] Sistema travado — pulando...")
            continue

        routine_d.analiseMercado(
            bias="Alta",
            plano=f"Dia {day_num}: BTC em tendência. Opero somente pullbacks na H4 com confirmação."
        )

        # 2 trades per day: one good, one slightly off
        r1 = quick_trade(
            routine_d, exit_p=66_800.0, rr=3.0,
            notes="Setup limpo, aguardei confirmação"
        )
        r2 = quick_trade(
            routine_d, exit_p=64_500.0, emotion=EmotionalState.ANSIOSO,
            rr=2.0, followed=True, notes="Entrei mas estava ansioso"
        )

        eod = routine_d.endDay(
            f"Dia {day_num}: Melhorei a seleção de setups. Ainda ansioso em algumas entradas."
        )
        w2_pnl += eod["pnl_total_pct"]
        routine_d.atualizarMetricas()
        print(f"  Dia {day_num}: PnL {eod['pnl_total_pct']:+.4f}% | "
              f"Trades: {eod['total_trades']} | Disciplina: {profile.discipline_score:.1f}%")

    weekly_pnl.append(w2_pnl / 100)
    print(f"\n  FIM SEMANA 2 | PnL: {w2_pnl:+.2f}% | Disciplina: {profile.discipline_score:.1f}%")

    # ===================================================================
    # WEEK 3 — Emerging consistency: follows plan, growing discipline
    # ===================================================================
    print_section("SEMANA 3 — CONSISTÊNCIA EMERGENTE: Disciplina acima de 85%")

    progression.award_clean_week(profile)   # bonus for improving
    w3_pnl = 0.0

    for day_num in range(6, 11):
        routine_d = DailyRoutineEngine(
            profile, RiskEngine(), LockSystem(), routine.executor,
            journal, stats, progression
        )
        session = routine_d.startDay()
        routine_d.analiseMercado(
            bias="Alta com consolidação",
            plano=f"Dia {day_num}: Aguardar toque na EMA21 H4 + engolfo de alta. "
                  "Somente 2 trades máximos. Stop 1% abaixo da mínima do engolfo."
        )

        # Disciplined trades with proper checklist
        r1 = quick_trade(
            routine_d,
            exit_p=67_200.0 if day_num % 2 == 0 else 64_200.0,
            emotion=EmotionalState.CONTROLADO,
            rr=3.5,
            notes="Setup excelente. Aguardei pacientemente."
        )
        progression.award_xp(profile, r1.trade) if r1.trade else None

        eod = routine_d.endDay(
            f"Dia {day_num}: Operação dentro do plano. Sou paciente e disciplinado."
        )
        w3_pnl += eod["pnl_total_pct"]
        routine_d.atualizarMetricas()
        print(f"  Dia {day_num}: PnL {eod['pnl_total_pct']:+.4f}% | "
              f"Aderência ao plano: {eod['aderencia_ao_plano']}")

    weekly_pnl.append(w3_pnl / 100)
    progression.award_clean_week(profile)
    print(f"\n  FIM SEMANA 3 | PnL: {w3_pnl:+.2f}% | XP: {profile.level_xp:.0f} | "
          f"Disciplina: {profile.discipline_score:.1f}%")

    # ===================================================================
    # WEEK 4 — Professional execution + progression evaluation
    # ===================================================================
    print_section("SEMANA 4 — EXECUÇÃO PROFISSIONAL: Avaliação de promoção de nível")

    w4_pnl = 0.0

    for day_num in range(11, 16):
        routine_d = DailyRoutineEngine(
            profile, RiskEngine(), LockSystem(), routine.executor,
            journal, stats, progression
        )
        session = routine_d.startDay()
        routine_d.analiseMercado(
            bias="Alta estrutural",
            plano=f"Dia {day_num}: Foco em price action de alta qualidade. "
                  "Só entro se score do setup >= 80. Meta: 2 trades no máximo."
        )

        # High quality trades
        r = quick_trade(
            routine_d,
            exit_p=68_500.0,
            emotion=EmotionalState.CONTROLADO,
            rr=4.0,
            tendencia=True, zona=True, confirm=True,
            notes="Setup de alta qualidade. Aguardei a confirmação H4 completa.",
        )
        if r.trade:
            progression.award_xp(profile, r.trade)

        eod = routine_d.endDay(
            f"Dia {day_num}: Execução limpa. Sigo o plano sem desvios. "
            "Risco controlado. Emocional estável. Aprendi com os erros da semana 1."
        )
        w4_pnl += eod["pnl_total_pct"]
        routine_d.atualizarMetricas()
        print(f"  Dia {day_num}: PnL {eod['pnl_total_pct']:+.4f}% | "
              f"Score médio setup: {eod['avg_score_setup']}/100")

    weekly_pnl.append(w4_pnl / 100)
    progression.award_clean_week(profile)
    print(f"\n  FIM SEMANA 4 | PnL: {w4_pnl:+.2f}%")

    # ===================================================================
    # FINAL: Progression evaluation + Full Dashboard
    # ===================================================================
    print_section("AVALIAÇÃO FINAL: Promoção de Nível e Dashboard Completo")

    all_trades    = journal.all_trades()
    dd_result     = StatisticalEngine.calcularDrawdown(all_trades)
    validation    = StatisticalEngine.validarEstrategia(all_trades)
    promo_report  = progression.evaluate_promotion(
        profile,
        all_trades,
        dd_result.max_drawdown_pct,
        strategy_validated=validation.valid,
    )

    print(f"\n  {'─'*55}")
    for msg in promo_report.messages:
        print(f"  {msg}")
    print(f"  {'─'*55}")
    print(validation.display())

    print("\n\n")
    session_final = DailySession(date=datetime.now(), trades=all_trades)
    dash.render(
        profile=profile,
        all_trades=all_trades,
        session=session_final,
        weekly_pnl_history=weekly_pnl,
    )

    # Final journal export preview
    print("\n  [DIÁRIO] Últimas 3 entradas do diário (JSON):")
    import json
    last_entries = [e.to_dict() for e in journal.entries[-3:]]
    print(json.dumps(last_entries, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    simulate()
