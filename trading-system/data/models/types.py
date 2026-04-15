"""
Core data types and enumerations for the Trading Trainer Platform.
All modules depend on these definitions for type safety and consistency.
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class TraderLevel(Enum):
    INICIANTE    = "Iniciante"
    INTERMEDIARIO = "Intermediário"
    AVANCADO     = "Avançado"


class EmotionalState(Enum):
    CONTROLADO  = "Controlado"
    ANSIOSO     = "Ansioso"
    IMPULSIVO   = "Impulsivo"
    FRUSTRADO   = "Frustrado"
    GANANCIOSO  = "Ganancioso"


class TradeDirection(Enum):
    LONG  = "Long"
    SHORT = "Short"


class TradeResult(Enum):
    WIN  = "Win"
    LOSS = "Loss"
    BE   = "Breakeven"


class LockReason(Enum):
    DAILY_LOSS_LIMIT      = "Limite de perda diária atingido"
    SEQUENTIAL_LOSSES     = "3 perdas sequenciais"
    OVERTRADING           = "Overtrading: limite de trades/dia excedido"
    EMOTIONAL_STATE       = "Estado emocional impulsivo detectado"
    CHECKLIST_FAILED      = "Checklist pré-trade reprovado"
    MANUAL_LOCK           = "Travamento manual pelo sistema"
    STRATEGY_INVALIDATED  = "Estratégia ainda não validada estatisticamente"


class SystemStatus(Enum):
    ACTIVE  = "ATIVO"
    LOCKED  = "TRAVADO"
    REVIEW  = "EM_REVISAO"


class TradeStrategy(Enum):
    BREAKOUT       = "Breakout"
    PULLBACK       = "Pullback"
    REVERSAO       = "Reversão"
    SCALP          = "Scalp"
    SWING          = "Swing"
    PRICE_ACTION   = "Price Action"


# ---------------------------------------------------------------------------
# Core Data Models
# ---------------------------------------------------------------------------

@dataclass
class Trade:
    """Represents a single executed trade."""
    id:              str
    date:            datetime
    asset:           str
    direction:       TradeDirection
    strategy:        TradeStrategy
    entry_price:     float
    exit_price:      float
    size:            float               # contracts / lots / units
    result:          TradeResult
    pnl:             float               # realised P&L in %
    emotion:         EmotionalState
    followed_plan:   bool
    notes:           str = ""
    setup_score:     int = 0             # 0-100 quality score given by checklist

    def to_dict(self) -> dict:
        return {
            "id":            self.id,
            "data":          self.date.strftime("%Y-%m-%d %H:%M"),
            "ativo":         self.asset,
            "direcao":       self.direction.value,
            "estrategia":    self.strategy.value,
            "entrada":       self.entry_price,
            "saida":         self.exit_price,
            "tamanho":       self.size,
            "resultado":     self.result.value,
            "pnl_pct":       round(self.pnl, 4),
            "emocao":        self.emotion.value,
            "seguiu_plano":  self.followed_plan,
            "notas":         self.notes,
            "score_setup":   self.setup_score,
        }


@dataclass
class DailySession:
    """Aggregates all data for a single trading day."""
    date:              datetime
    trades:            list = field(default_factory=list)   # List[Trade]
    pnl_total:         float = 0.0
    locked:            bool = False
    lock_reason:       Optional[LockReason] = None
    emotion_log:       list = field(default_factory=list)   # List[EmotionalState]
    market_analysis:   str = ""
    daily_plan:        str = ""


@dataclass
class TraderProfile:
    """Persistent state of the trader user."""
    name:                str
    level:               TraderLevel = TraderLevel.INICIANTE
    status:              SystemStatus = SystemStatus.ACTIVE
    capital_inicial:     float = 10_000.0
    capital_atual:       float = 10_000.0
    total_trades:        int = 0
    total_wins:          int = 0
    total_losses:        int = 0
    max_drawdown:        float = 0.0
    consecutive_losses:  int = 0
    winrate:             float = 0.0
    expectancy:          float = 0.0
    discipline_score:    float = 100.0   # 0-100%
    lock_reason:         Optional[LockReason] = None
    pending_review:      bool = False
    weeks_active:        int = 0
    level_xp:            float = 0.0     # XP points towards next level
