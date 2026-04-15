"""
Progression System & Study Module
==================================
Manages trader level, XP, unlocks and structured learning curriculum.

Progression Logic
-----------------
    IF (winrate >= meta_nivel AND disciplina >= 90%)
        → desbloquear próximo nível

Levels & Targets
----------------
    Iniciante     : winrate >= 40% | 30 trades minimum
    Intermediário : winrate >= 50% | 60 trades minimum | max_dd <= 10%
    Avançado      : winrate >= 55% | 100 trades minimum | max_dd <= 8%
                    AND estratégia validada estatisticamente

XP System
---------
    +10 XP  → trade executado com seguiu_plano=True
    +5  XP  → trade executado (any)
    +20 XP  → semana sem nenhuma violação de risco
    +50 XP  → nível promovido
    -20 XP  → conta travada por violação
    -5  XP  → trade com estado emocional impulsivo
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

from data.models import (
    TraderProfile, TraderLevel, SystemStatus, Trade, TradeResult,
    EmotionalState,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Level Configuration
# ---------------------------------------------------------------------------

@dataclass
class LevelConfig:
    level:              TraderLevel
    min_trades:         int
    min_winrate:        float
    min_discipline:     float
    max_drawdown:       float
    requires_validation: bool     # statistical validation required
    description:        str
    curriculum:         List[str] = field(default_factory=list)


LEVEL_CONFIGS: Dict[TraderLevel, LevelConfig] = {
    TraderLevel.INICIANTE: LevelConfig(
        level=TraderLevel.INICIANTE,
        min_trades=30,
        min_winrate=0.40,
        min_discipline=85.0,
        max_drawdown=0.15,
        requires_validation=False,
        description="Fase de aprendizado de fundamentos",
        curriculum=[
            "1. Price Action: suporte, resistência e zonas de liquidez",
            "2. Gestão de risco: o que é 1R e por que importa mais que winrate",
            "3. Psicologia do trader: o inimigo mora dentro de você",
            "4. Backtesting manual: como anotar e validar setups",
            "5. Diário de trading: por que autoconhecimento é vantagem competitiva",
            "6. Timeframes: hierarquia de tendência e confluência",
            "7. Tipos de setup: Breakout, Pullback, Reversão",
        ],
    ),
    TraderLevel.INTERMEDIARIO: LevelConfig(
        level=TraderLevel.INTERMEDIARIO,
        min_trades=60,
        min_winrate=0.50,
        min_discipline=88.0,
        max_drawdown=0.10,
        requires_validation=False,
        description="Refinamento de estratégia e consistência",
        curriculum=[
            "1. Gerenciamento de posição: escalonamento de entradas e saídas",
            "2. Correlação de ativos e impacto macro",
            "3. Análise de sessões: Londres, Nova York, Ásia",
            "4. Order Flow básico: delta, imbalance e POC",
            "5. Estatística aplicada: expectativa, profit factor, Sharpe",
            "6. Desenvolvimento de playbook pessoal de setups",
            "7. Revisão de diário: como extrair padrões comportamentais",
        ],
    ),
    TraderLevel.AVANCADO: LevelConfig(
        level=TraderLevel.AVANCADO,
        min_trades=100,
        min_winrate=0.55,
        min_discipline=92.0,
        max_drawdown=0.08,
        requires_validation=True,
        description="Operação profissional com edge estatisticamente validado",
        curriculum=[
            "1. Market Microstructure: como market makers posicionam liquidez",
            "2. Desenvolvimento de sistema quantitativo próprio",
            "3. Monte Carlo simulation: testando robustez do sistema",
            "4. Kelly Criterion e sizing ótimo",
            "5. Gestão de portfólio multi-estratégia",
            "6. Psicologia avançada: flow state e performance de elite",
            "7. Preparação para prop firm challenge",
        ],
    ),
}

XP_TABLE = {
    "trade_seguiu_plano":   10,
    "trade_executado":       5,
    "semana_sem_violacao":  20,
    "nivel_promovido":      50,
    "lock_penalidade":     -20,
    "emocao_impulsiva":     -5,
}


# ---------------------------------------------------------------------------
# Result Objects
# ---------------------------------------------------------------------------

@dataclass
class ProgressionReport:
    current_level:     TraderLevel
    next_level:        Optional[TraderLevel]
    promoted:          bool
    xp_gained:         float
    xp_total:          float
    discipline_score:  float
    missing_criteria:  List[str]
    messages:          List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Progression Engine
# ---------------------------------------------------------------------------

class ProgressionSystem:
    """
    Evaluates whether the trader is ready for level promotion and manages XP.

    Usage
    -----
        prog = ProgressionSystem()

        # After each trade:
        prog.award_xp(profile, trade)

        # End of week evaluation:
        report = prog.evaluate_promotion(profile, all_trades, max_drawdown)
        if report.promoted:
            print(report.messages)
    """

    # ------------------------------------------------------------------
    # XP Management
    # ------------------------------------------------------------------

    def award_xp(self, profile: TraderProfile, trade: Trade) -> float:
        """Award XP for a completed trade. Returns XP awarded."""
        xp = XP_TABLE["trade_executado"]
        if trade.followed_plan:
            xp += XP_TABLE["trade_seguiu_plano"] - XP_TABLE["trade_executado"]
        if trade.emotion in {EmotionalState.IMPULSIVO, EmotionalState.GANANCIOSO,
                              EmotionalState.FRUSTRADO}:
            xp += XP_TABLE["emocao_impulsiva"]
        profile.level_xp = max(0, profile.level_xp + xp)
        return xp

    def penalise_lock(self, profile: TraderProfile) -> None:
        """Apply XP penalty for a rule violation lock."""
        profile.level_xp = max(0, profile.level_xp + XP_TABLE["lock_penalidade"])
        logger.warning(
            "XP penalizado em %d por travamento. Total: %.0f",
            abs(XP_TABLE["lock_penalidade"]),
            profile.level_xp,
        )

    def award_clean_week(self, profile: TraderProfile) -> None:
        """Award bonus XP for a week without any rule violations."""
        profile.level_xp += XP_TABLE["semana_sem_violacao"]
        logger.info(
            "Bônus de semana limpa: +%d XP. Total: %.0f",
            XP_TABLE["semana_sem_violacao"],
            profile.level_xp,
        )

    # ------------------------------------------------------------------
    # Promotion Evaluation
    # ------------------------------------------------------------------

    def evaluate_promotion(
        self,
        profile:      TraderProfile,
        trades:       List[Trade],
        max_drawdown: float,
        strategy_validated: bool = False,
    ) -> ProgressionReport:
        """
        Check if the trader meets promotion criteria for the next level.
        Updates profile.level if promoted.
        """
        current_cfg = LEVEL_CONFIGS[profile.level]
        next_level  = self._next_level(profile.level)

        if next_level is None:
            return ProgressionReport(
                current_level=profile.level,
                next_level=None,
                promoted=False,
                xp_gained=0,
                xp_total=profile.level_xp,
                discipline_score=profile.discipline_score,
                missing_criteria=[],
                messages=["Nível máximo atingido. Foco em consistência e sizing."],
            )

        next_cfg = LEVEL_CONFIGS[next_level]
        missing  = []

        # Criterion 1: trade count
        if len(trades) < next_cfg.min_trades:
            missing.append(
                f"Trades insuficientes: {len(trades)}/{next_cfg.min_trades}"
            )

        # Criterion 2: winrate
        wins     = sum(1 for t in trades if t.result == TradeResult.WIN)
        winrate  = wins / len(trades) if trades else 0.0
        if winrate < next_cfg.min_winrate:
            missing.append(
                f"Winrate abaixo da meta: {winrate*100:.1f}% < {next_cfg.min_winrate*100:.0f}%"
            )

        # Criterion 3: discipline score
        if profile.discipline_score < next_cfg.min_discipline:
            missing.append(
                f"Disciplina insuficiente: {profile.discipline_score:.1f}% "
                f"< {next_cfg.min_discipline:.0f}%"
            )

        # Criterion 4: max drawdown
        if max_drawdown > next_cfg.max_drawdown:
            missing.append(
                f"Drawdown máximo excedido: {max_drawdown*100:.1f}% "
                f"> {next_cfg.max_drawdown*100:.0f}%"
            )

        # Criterion 5: statistical validation
        if next_cfg.requires_validation and not strategy_validated:
            missing.append(
                "Estratégia não validada estatisticamente (100+ trades com expectativa > 0)"
            )

        promoted = len(missing) == 0
        messages = []

        if promoted:
            profile.level    = next_level
            profile.level_xp += XP_TABLE["nivel_promovido"]
            messages.append(
                f"PARABÉNS! Nível promovido: {current_cfg.level.value} → {next_level.value}"
            )
            messages.append(
                f"Novo currículo desbloqueado ({next_level.value}):"
            )
            messages += next_cfg.curriculum
            logger.info("Trader promovido para %s", next_level.value)
        else:
            messages.append(
                f"Ainda em {profile.level.value}. Critérios não atendidos:"
            )
            messages += [f"  ✘ {m}" for m in missing]

        return ProgressionReport(
            current_level=profile.level,
            next_level=next_level if not promoted else self._next_level(next_level),
            promoted=promoted,
            xp_gained=XP_TABLE["nivel_promovido"] if promoted else 0,
            xp_total=profile.level_xp,
            discipline_score=profile.discipline_score,
            missing_criteria=missing,
            messages=messages,
        )

    # ------------------------------------------------------------------
    # Curriculum
    # ------------------------------------------------------------------

    def get_curriculum(self, profile: TraderProfile) -> List[str]:
        """Return the study curriculum for the trader's current level."""
        return LEVEL_CONFIGS[profile.level].curriculum

    def get_level_description(self, profile: TraderProfile) -> str:
        return LEVEL_CONFIGS[profile.level].description

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    @staticmethod
    def _next_level(current: TraderLevel) -> Optional[TraderLevel]:
        order = [TraderLevel.INICIANTE, TraderLevel.INTERMEDIARIO, TraderLevel.AVANCADO]
        idx   = order.index(current)
        return order[idx + 1] if idx + 1 < len(order) else None
