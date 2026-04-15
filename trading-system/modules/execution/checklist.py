"""
Pre-Trade Checklist Engine
==========================
Every single trade MUST pass this checklist before execution is allowed.
The checklist is the last line of defence against impulsive, low-quality trades.

Decision Logic
--------------
permitirTrade() only if ALL of the following return True:
    ✔ tendencia_confirmada
    ✔ zona_valida
    ✔ confirmacao_tecnica
    ✔ emocao_controlada
    ✔ risco_definido
    ✔ relacao_rr_adequada   (Risk:Reward >= minimum)

If any condition is False → bloquearTrade() with detailed reason list.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from data.models import EmotionalState, TraderProfile, SystemStatus, LockReason

# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------

MIN_RISK_REWARD_RATIO = 2.0     # Minimum R:R before trade is considered valid
ALLOWED_EMOTIONS = {EmotionalState.CONTROLADO}


# ---------------------------------------------------------------------------
# Result Object
# ---------------------------------------------------------------------------

@dataclass
class ChecklistResult:
    """
    Complete result of a pre-trade checklist evaluation.
    A trade is ONLY permitted when `approved` is True.
    """
    approved:              bool
    score:                 int              # 0-100 quality score
    passed_items:          List[str] = field(default_factory=list)
    failed_items:          List[str] = field(default_factory=list)
    warnings:              List[str] = field(default_factory=list)
    block_reason_summary:  str = ""

    def display(self) -> str:
        lines = [
            "=" * 52,
            f"  CHECKLIST PRÉ-TRADE  |  Score: {self.score}/100",
            "=" * 52,
        ]
        for item in self.passed_items:
            lines.append(f"  [✔] {item}")
        for item in self.failed_items:
            lines.append(f"  [✘] {item}")
        for w in self.warnings:
            lines.append(f"  [!] {w}")
        lines.append("-" * 52)
        if self.approved:
            lines.append("  DECISÃO: TRADE PERMITIDO")
        else:
            lines.append(f"  DECISÃO: TRADE BLOQUEADO — {self.block_reason_summary}")
        lines.append("=" * 52)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Checklist Engine
# ---------------------------------------------------------------------------

class ChecklistEngine:
    """
    Evaluates a proposed trade against a set of market and emotional criteria.

    Usage
    -----
        engine = ChecklistEngine()
        result = engine.validate(
            profile          = profile,
            tendencia        = True,
            zona_valida      = True,
            confirmacao      = True,
            emocao           = EmotionalState.CONTROLADO,
            risco_pct        = 0.01,
            risco_retorno    = 2.5,
        )
        if result.approved:
            # proceed with trade
    """

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    def validate(
        self,
        profile:          TraderProfile,
        tendencia:        bool,
        zona_valida:      bool,
        confirmacao:      bool,
        emocao:           EmotionalState,
        risco_pct:        float,
        risco_retorno:    float,
        volume_ok:        bool = True,
        contexto_macro:   bool = True,
    ) -> ChecklistResult:
        """
        Run every checklist gate and return a ChecklistResult.

        Parameters
        ----------
        tendencia        : Market trend aligned with setup direction
        zona_valida      : Entry is within a valid S/R zone or POI
        confirmacao      : Candlestick / price-action confirmation present
        emocao           : Trader's current emotional state
        risco_pct        : Proposed risk as fraction of equity
        risco_retorno    : Risk:Reward ratio of the proposed trade
        volume_ok        : Volume supports the move
        contexto_macro   : No major news / macro event about to print
        """

        # First gate: system must be active
        if profile.status == SystemStatus.LOCKED:
            return ChecklistResult(
                approved=False,
                score=0,
                failed_items=["Sistema TRAVADO — desbloqueie antes de operar"],
                block_reason_summary="Sistema em estado TRAVADO",
            )

        passed:   List[str] = []
        failed:   List[str] = []
        warnings: List[str] = []

        # --- Gate 1: Trend
        if tendencia:
            passed.append("Tendência confirmada e alinhada com o setup")
        else:
            failed.append("Tendência não confirmada — operar contra a direção é de alto risco")

        # --- Gate 2: Valid Zone / POI
        if zona_valida:
            passed.append("Zona de entrada válida (S/R, OB, FVG, confluência)")
        else:
            failed.append("Zona de entrada inválida — preço não está em região de interesse")

        # --- Gate 3: Technical Confirmation
        if confirmacao:
            passed.append("Confirmação técnica presente (candle, padrão, momentum)")
        else:
            failed.append("Sem confirmação técnica — aguarde o padrão se completar")

        # --- Gate 4: Emotional State
        if emocao in ALLOWED_EMOTIONS:
            passed.append(f"Estado emocional: {emocao.value}")
        else:
            failed.append(
                f"Estado emocional inadequado: {emocao.value} — "
                "opera apenas quando CONTROLADO"
            )

        # --- Gate 5: Risk per Trade
        from modules.risk.risk_engine import MAX_RISK_PER_TRADE_PCT
        if risco_pct <= MAX_RISK_PER_TRADE_PCT:
            passed.append(f"Risco por trade dentro do limite ({risco_pct*100:.2f}%)")
        else:
            failed.append(
                f"Risco por trade excessivo ({risco_pct*100:.2f}% > "
                f"{MAX_RISK_PER_TRADE_PCT*100:.1f}%)"
            )

        # --- Gate 6: Risk:Reward
        if risco_retorno >= MIN_RISK_REWARD_RATIO:
            passed.append(f"R:R adequado ({risco_retorno:.1f}:1 ≥ {MIN_RISK_REWARD_RATIO:.0f}:1)")
        else:
            failed.append(
                f"R:R insuficiente ({risco_retorno:.1f}:1 < "
                f"{MIN_RISK_REWARD_RATIO:.0f}:1) — não vale o risco"
            )

        # --- Gate 7: Volume (soft warning if missing, not a hard block)
        if volume_ok:
            passed.append("Volume suporta o movimento")
        else:
            warnings.append("Volume fraco — opere com tamanho reduzido ou aguarde")

        # --- Gate 8: Macro Context
        if contexto_macro:
            passed.append("Sem eventos macro relevantes na janela de trade")
        else:
            warnings.append("Evento macro próximo — considere reduzir risco ou aguardar")

        # --- Score: hard gates are 0 or 1, each worth points
        hard_gates   = [tendencia, zona_valida, confirmacao,
                        emocao in ALLOWED_EMOTIONS,
                        risco_pct <= MAX_RISK_PER_TRADE_PCT,
                        risco_retorno >= MIN_RISK_REWARD_RATIO]
        soft_gates   = [volume_ok, contexto_macro]
        hard_score   = (sum(hard_gates) / len(hard_gates)) * 80
        soft_score   = (sum(soft_gates) / len(soft_gates)) * 20
        score        = int(hard_score + soft_score)

        approved = len(failed) == 0

        block_summary = ""
        if not approved:
            block_summary = f"{len(failed)} condição(ões) reprovada(s): " + \
                            "; ".join(f[:30] + "..." if len(f) > 30 else f for f in failed)

        return ChecklistResult(
            approved=approved,
            score=score,
            passed_items=passed,
            failed_items=failed,
            warnings=warnings,
            block_reason_summary=block_summary,
        )
