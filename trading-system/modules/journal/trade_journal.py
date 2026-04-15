"""
Trading Journal Module
======================
Structured, persistent record of every trade, session and emotional state.
The journal is the trader's most important accountability tool.

Data Model (JSON-serialisable)
------------------------------
{
    "id":           "A1B2C3D4",
    "data":         "2024-01-15 09:32",
    "ativo":        "BTCUSDT",
    "direcao":      "Long",
    "estrategia":   "Pullback",
    "entrada":      65000.0,
    "saida":        66500.0,
    "tamanho":      0.01,
    "resultado":    "Win",
    "pnl_pct":      0.023,
    "emocao":       "Controlado",
    "seguiu_plano": true,
    "notas":        "Setup de pullback na EMA 21 H4. Confirmação com engolfo.",
    "score_setup":  82,
    "lies_detectadas": [],
    "licoes":       ""
}

Key features
------------
- Automatic lie detection (followed_plan=True but poor score/emotional state)
- Weekly review generator
- Export to JSON / CSV
"""

from __future__ import annotations

import json
import csv
import io
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from data.models import (
    Trade, DailySession, TraderProfile, TradeResult, EmotionalState,
)

# ---------------------------------------------------------------------------
# Lie / self-deception detector thresholds
# ---------------------------------------------------------------------------

LIE_SCORE_THRESHOLD  = 40     # score < 40 but followed_plan = True → suspicious
LIE_EMOTION_STATES   = {EmotionalState.IMPULSIVO, EmotionalState.GANANCIOSO,
                         EmotionalState.FRUSTRADO}


class JournalEntry:
    """Enriched trade record with introspective fields."""

    def __init__(self, trade: Trade, session_date: datetime):
        self.trade         = trade
        self.session_date  = session_date
        self.lies_detected: List[str] = self._detect_inconsistencies()
        self.licoes:        str       = ""   # populated during review

    def _detect_inconsistencies(self) -> List[str]:
        """
        Flags entries where the trader's self-reporting is likely inconsistent
        with their behaviour.  Promotes radical honesty.
        """
        flags = []
        t = self.trade

        if t.followed_plan and t.setup_score < LIE_SCORE_THRESHOLD:
            flags.append(
                f"Score do setup ({t.setup_score}/100) é muito baixo para um trade "
                "que 'seguiu o plano'. Revise sua honestidade."
            )

        if t.followed_plan and t.emotion in LIE_EMOTION_STATES:
            flags.append(
                f"Estado emocional '{t.emotion.value}' registrado, mas 'seguiu_plano = True'. "
                "Um trader com esse estado raramente opera disciplinado."
            )

        if t.result == TradeResult.WIN and not t.followed_plan:
            flags.append(
                "Ganhou sem seguir o plano — cuidado! Isso reforça comportamento aleatório. "
                "Uma vitória fora do plano é mais perigosa que uma perda dentro dele."
            )

        return flags

    def to_dict(self) -> Dict[str, Any]:
        entry = self.trade.to_dict()
        entry["lies_detectadas"] = self.lies_detected
        entry["licoes"]          = self.licoes
        entry["sessao_data"]     = self.session_date.strftime("%Y-%m-%d")
        return entry

    def add_lesson(self, lesson: str) -> None:
        self.licoes = lesson.strip()


class TradingJournal:
    """
    Full trading journal with query, review and export capabilities.

    Usage
    -----
        journal = TradingJournal()

        # After trade execution:
        journal.register(trade, session)

        # After end of day:
        review = journal.daily_review(session.date)

        # Weekly report:
        report = journal.weekly_report(week_start)

        # Export:
        json_str = journal.export_json()
        csv_str  = journal.export_csv()
    """

    def __init__(self):
        self.entries: List[JournalEntry] = []

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------

    def register(self, trade: Trade, session: DailySession) -> JournalEntry:
        entry = JournalEntry(trade=trade, session_date=session.date)
        self.entries.append(entry)

        if entry.lies_detected:
            print("\n  [DIÁRIO] ⚠ Inconsistências detectadas no trade {}:".format(trade.id))
            for lie in entry.lies_detected:
                print(f"    → {lie}")

        return entry

    # ------------------------------------------------------------------
    # Review helpers
    # ------------------------------------------------------------------

    def daily_review(self, date: datetime) -> Dict[str, Any]:
        """Generate a structured end-of-day review report."""
        day_entries = [
            e for e in self.entries
            if e.session_date.date() == date.date()
        ]
        trades  = [e.trade for e in day_entries]
        total_pnl = sum(t.pnl for t in trades)
        wins      = sum(1 for t in trades if t.result == TradeResult.WIN)
        losses    = sum(1 for t in trades if t.result == TradeResult.LOSS)
        plan_rate = (
            round(sum(1 for t in trades if t.followed_plan) / len(trades) * 100, 1)
            if trades else 0
        )
        total_lies = sum(len(e.lies_detected) for e in day_entries)
        avg_score  = (
            round(sum(t.setup_score for t in trades) / len(trades), 1)
            if trades else 0
        )

        return {
            "data":                date.strftime("%Y-%m-%d"),
            "total_trades":        len(trades),
            "wins":                wins,
            "losses":              losses,
            "pnl_total_pct":       round(total_pnl * 100, 4),
            "aderencia_ao_plano":  f"{plan_rate}%",
            "avg_score_setup":     avg_score,
            "inconsistencias":     total_lies,
            "trades":              [e.to_dict() for e in day_entries],
        }

    def weekly_report(self, week_start: datetime) -> Dict[str, Any]:
        """Aggregate journal for a 7-day window."""
        week_end = week_start + timedelta(days=7)
        week_entries = [
            e for e in self.entries
            if week_start.date() <= e.session_date.date() < week_end.date()
        ]
        trades = [e.trade for e in week_entries]
        total_lies = sum(len(e.lies_detected) for e in week_entries)
        best_trade = max(trades, key=lambda t: t.pnl, default=None)
        worst_trade = min(trades, key=lambda t: t.pnl, default=None)

        return {
            "semana_inicio":        week_start.strftime("%Y-%m-%d"),
            "semana_fim":           (week_end - timedelta(days=1)).strftime("%Y-%m-%d"),
            "total_trades":         len(trades),
            "pnl_semana_pct":       round(sum(t.pnl for t in trades) * 100, 4),
            "inconsistencias":      total_lies,
            "melhor_trade":         best_trade.to_dict() if best_trade else None,
            "pior_trade":           worst_trade.to_dict() if worst_trade else None,
            "emocoes_registradas":  [t.emotion.value for t in trades],
            "estrategias_usadas":   list({t.strategy.value for t in trades}),
            "dias_ativos":          len({e.session_date.date() for e in week_entries}),
        }

    def get_lessons(self) -> List[str]:
        """Return all non-empty lesson strings for study module ingestion."""
        return [e.licoes for e in self.entries if e.licoes]

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def export_json(self, indent: int = 2) -> str:
        """Export full journal as JSON string."""
        return json.dumps(
            [e.to_dict() for e in self.entries],
            indent=indent,
            ensure_ascii=False,
            default=str,
        )

    def export_csv(self) -> str:
        """Export flat trade data as CSV string."""
        if not self.entries:
            return ""
        buffer = io.StringIO()
        first  = self.entries[0].to_dict()
        # Flatten: remove nested lists
        flat_keys = [k for k, v in first.items() if not isinstance(v, list)]
        writer = csv.DictWriter(buffer, fieldnames=flat_keys)
        writer.writeheader()
        for e in self.entries:
            row = {k: v for k, v in e.to_dict().items() if k in flat_keys}
            writer.writerow(row)
        return buffer.getvalue()

    def all_trades(self) -> List[Trade]:
        return [e.trade for e in self.entries]
