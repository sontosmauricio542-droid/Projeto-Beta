"""
System Configuration
====================
Central configuration for the Trading Trainer Platform.
All tunable parameters live here — no magic numbers scattered in modules.
"""

# ---------------------------------------------------------------------------
# Risk Parameters
# ---------------------------------------------------------------------------

RISK = {
    "daily_loss_limit_pct":       0.03,    # 3% max daily loss
    "max_sequential_losses":      3,        # lock after N consecutive losses
    "max_risk_per_trade_pct":     0.01,    # 1% risk per trade (1R)
    "discipline_penalty_rule":    5.0,     # points lost per hard rule violation
    "discipline_penalty_plan":    2.0,     # points lost for not following plan
}

# ---------------------------------------------------------------------------
# Execution Parameters
# ---------------------------------------------------------------------------

EXECUTION = {
    "max_trades_per_day":         10,
    "min_minutes_between_trades": 5,
    "revenge_cooloff_minutes":    30,
    "min_risk_reward_ratio":      2.0,
}

# ---------------------------------------------------------------------------
# Lock Parameters
# ---------------------------------------------------------------------------

LOCK = {
    "cooloff_hours":              24,      # hours before unlock attempt allowed
    "min_discipline_to_unlock":   70.0,   # score floor for unlock
    "min_review_length_chars":    50,     # minimum review notes length
}

# ---------------------------------------------------------------------------
# Statistical Validation
# ---------------------------------------------------------------------------

STATISTICS = {
    "min_trades_for_validation":  100,
    "min_expectancy":             0.0,
    "min_profit_factor":          1.0,
    "min_winrate_warning":        0.35,
    "in_sample_ratio":            0.70,
}

# ---------------------------------------------------------------------------
# Progression Targets
# ---------------------------------------------------------------------------

PROGRESSION = {
    "iniciante": {
        "min_trades":     30,
        "min_winrate":    0.40,
        "min_discipline": 85.0,
        "max_drawdown":   0.15,
    },
    "intermediario": {
        "min_trades":     60,
        "min_winrate":    0.50,
        "min_discipline": 88.0,
        "max_drawdown":   0.10,
    },
    "avancado": {
        "min_trades":     100,
        "min_winrate":    0.55,
        "min_discipline": 92.0,
        "max_drawdown":   0.08,
    },
}

# ---------------------------------------------------------------------------
# XP Rewards / Penalties
# ---------------------------------------------------------------------------

XP = {
    "trade_seguiu_plano":  10,
    "trade_executado":      5,
    "semana_sem_violacao": 20,
    "nivel_promovido":     50,
    "lock_penalidade":    -20,
    "emocao_impulsiva":    -5,
}

# ---------------------------------------------------------------------------
# Backtesting
# ---------------------------------------------------------------------------

BACKTEST = {
    "default_risk_pct":    0.01,
    "slippage_pct":        0.0005,
    "commission_pct":      0.0004,
    "in_sample_ratio":     0.70,
}
