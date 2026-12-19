"""Camada L5: regras determinísticas conservadoras com portões de amostra, IC e efeito."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import Field

from cs2_agent.diagnostic_schema import (
    DEFAULT_RULESET_VERSION,
    DiagnosticFinding,
    EvidenceItem,
    RateSummary,
    RuleEvaluation,
    SeverityLevel,
)
from cs2_agent.observations import ObservationBundle, summarize_rate
from cs2_agent.schema import StrictModel


class RuleParams(StrictModel):
    """Parâmetros calibráveis de uma regra determinística conservadora."""

    min_samples: int = Field(ge=1)
    reference_rate: float = Field(ge=0.0, le=1.0)
    min_effect_size: float = Field(ge=0.0, le=1.0)
    trainability: float = Field(gt=0.0, le=1.0)
    medium_severity_effect: float = Field(ge=0.0, le=1.0)
    high_severity_effect: float = Field(ge=0.0, le=1.0)
    default_wp_swing_lost: float = Field(ge=0.0, le=1.0)


class RulesetConfig(StrictModel):
    """Configuração versionada das camadas L2–L6."""

    ruleset_version: str = Field(default=DEFAULT_RULESET_VERSION, min_length=1)
    wp_decided_low: float = Field(default=0.05, ge=0.0, le=0.5)
    wp_decided_high: float = Field(default=0.95, ge=0.5, le=1.0)
    trade_window_seconds: float = Field(default=5.0, gt=0.0)
    cs_speed_limit_ratio: float = Field(default=0.34, gt=0.0, le=1.0)
    cs_subtick_tolerance: float = Field(default=0.03, ge=0.0, le=0.2)
    team_flash_min_seconds: float = Field(default=1.0, gt=0.0)
    early_eco_death_seconds: float = Field(default=25.0, gt=0.0)
    ci_z: float = Field(default=1.96, gt=0.0)
    prior_strength: float = Field(default=10.0, gt=0.0)
    max_evidence_per_finding: int = Field(default=10, ge=1)
    max_priorities: int = Field(default=3, ge=1, le=3)

    counter_strafe: RuleParams = Field(
        default_factory=lambda: RuleParams(
            min_samples=20,
            reference_rate=0.22,
            min_effect_size=0.10,
            trainability=0.95,
            medium_severity_effect=0.16,
            high_severity_effect=0.25,
            default_wp_swing_lost=0.06,
        )
    )
    trading: RuleParams = Field(
        default_factory=lambda: RuleParams(
            min_samples=8,
            reference_rate=0.55,
            min_effect_size=0.12,
            trainability=0.80,
            medium_severity_effect=0.18,
            high_severity_effect=0.26,
            default_wp_swing_lost=0.16,
        )
    )
    opening_duels: RuleParams = Field(
        default_factory=lambda: RuleParams(
            min_samples=6,
            reference_rate=0.50,
            min_effect_size=0.15,
            trainability=0.75,
            medium_severity_effect=0.22,
            high_severity_effect=0.30,
            default_wp_swing_lost=0.20,
        )
    )
    utility_flash: RuleParams = Field(
        default_factory=lambda: RuleParams(
            min_samples=6,
            reference_rate=0.12,
            min_effect_size=0.10,
            trainability=0.90,
            medium_severity_effect=0.18,
            high_severity_effect=0.28,
            default_wp_swing_lost=0.08,
        )
    )
    economy_discipline: RuleParams = Field(
        default_factory=lambda: RuleParams(
            min_samples=5,
            reference_rate=0.25,
            min_effect_size=0.15,
            trainability=0.85,
            medium_severity_effect=0.22,
            high_severity_effect=0.32,
            default_wp_swing_lost=0.10,
        )
    )


@dataclass(frozen=True)
class _RuleCandidate:
    rule_id: str
    title: str
    fundamental: str
    metric_name: str
    params: RuleParams
    hits: int
    eligible: int
    evidence: list[EvidenceItem]
    summary_template: str


def _compute_severity(effect_size: float, params: RuleParams) -> SeverityLevel:
    if effect_size >= params.high_severity_effect:
        return "high"
    if effect_size >= params.medium_severity_effect:
        return "medium"
    return "low"


def _compute_confidence(metric: RateSummary, params: RuleParams) -> float:
    margin = max(0.0, metric.ci_low - params.reference_rate)
    margin_score = min(1.0, margin / max(params.min_effect_size, 0.05))
    sample_score = min(1.0, metric.eligible / (params.min_samples * 3.0))
    return round(min(0.99, 0.55 + 0.25 * margin_score + 0.19 * sample_score), 4)


def _evaluate_candidate(
    candidate: _RuleCandidate,
    *,
    rounds_valid: int,
    config: RulesetConfig,
) -> tuple[DiagnosticFinding | None, RuleEvaluation]:
    params = candidate.params
    metric = summarize_rate(
        candidate.hits,
        candidate.eligible,
        prior_mean=params.reference_rate,
        prior_strength=config.prior_strength,
        z=config.ci_z,
    )
    threshold_rate = round(min(1.0, params.reference_rate + params.min_effect_size), 4)
    effect_size = round(metric.shrunk_rate - params.reference_rate, 4)

    # Portão 1: amostra mínima
    if metric.eligible < params.min_samples:
        evaluation = RuleEvaluation(
            rule_id=candidate.rule_id,
            fundamental=candidate.fundamental,
            status="insufficient_data",
            min_samples=params.min_samples,
            metric_name=candidate.metric_name,
            metric=metric,
            reference_rate=params.reference_rate,
            threshold_rate=threshold_rate,
            reason=f"Amostra insuficiente ({metric.eligible}/{params.min_samples} elegíveis).",
        )
        return None, evaluation

    # Portão 2: intervalo de confiança estritamente acima da referência
    if metric.ci_low <= params.reference_rate:
        evaluation = RuleEvaluation(
            rule_id=candidate.rule_id,
            fundamental=candidate.fundamental,
            status="ok",
            min_samples=params.min_samples,
            metric_name=candidate.metric_name,
            metric=metric,
            reference_rate=params.reference_rate,
            threshold_rate=threshold_rate,
            reason=(
                f"Limite inferior do IC ({metric.ci_low:.1%}) dentro da referência ({params.reference_rate:.1%})."
            ),
        )
        return None, evaluation

    # Portão 3: tamanho de efeito relevante
    if effect_size < params.min_effect_size:
        evaluation = RuleEvaluation(
            rule_id=candidate.rule_id,
            fundamental=candidate.fundamental,
            status="ok",
            min_samples=params.min_samples,
            metric_name=candidate.metric_name,
            metric=metric,
            reference_rate=params.reference_rate,
            threshold_rate=threshold_rate,
            reason=(
                f"Efeito observado ({effect_size:+.1%}) abaixo do mínimo relevante ({params.min_effect_size:.1%})."
            ),
        )
        return None, evaluation

    # Portão 4: evidência obrigatória
    if not candidate.evidence:
        evaluation = RuleEvaluation(
            rule_id=candidate.rule_id,
            fundamental=candidate.fundamental,
            status="ok",
            min_samples=params.min_samples,
            metric_name=candidate.metric_name,
            metric=metric,
            reference_rate=params.reference_rate,
            threshold_rate=threshold_rate,
            reason="Sem evidências pontuais elegíveis para auditoria.",
        )
        return None, evaluation

    sorted_evidence = sorted(
        candidate.evidence,
        key=lambda ev: (
            -(abs(ev.wp_swing) if ev.wp_swing is not None else 0.0),
            ev.round,
            ev.tick,
        ),
    )[: config.max_evidence_per_finding]

    negative_swings = [
        abs(ev.wp_swing)
        for ev in candidate.evidence
        if ev.wp_swing is not None and ev.wp_swing < 0.0
    ]
    mean_wp_lost = (
        round(sum(negative_swings) / len(negative_swings), 4)
        if negative_swings
        else params.default_wp_swing_lost
    )

    severity = _compute_severity(effect_size, params)
    confidence = _compute_confidence(metric, params)
    freq_per_round = metric.hits / max(rounds_valid, 1)
    impact_score = round(mean_wp_lost * freq_per_round * confidence * params.trainability, 4)

    summary = candidate.summary_template.format(
        hits=metric.hits,
        eligible=metric.eligible,
        raw_pct=metric.raw_rate * 100.0,
        shrunk_pct=metric.shrunk_rate * 100.0,
        ref_pct=params.reference_rate * 100.0,
    )

    finding = DiagnosticFinding(
        rule_id=candidate.rule_id,
        title=candidate.title,
        fundamental=candidate.fundamental,
        severity=severity,
        confidence=confidence,
        impact_score=impact_score,
        mean_wp_swing_lost=mean_wp_lost,
        metric_name=candidate.metric_name,
        metric=metric,
        reference_rate=params.reference_rate,
        summary=summary,
        evidence=sorted_evidence,
    )
    evaluation = RuleEvaluation(
        rule_id=candidate.rule_id,
        fundamental=candidate.fundamental,
        status="triggered",
        min_samples=params.min_samples,
        metric_name=candidate.metric_name,
        metric=metric,
        reference_rate=params.reference_rate,
        threshold_rate=threshold_rate,
        reason=(
            f"Disparou: taxa encolhida {metric.shrunk_rate:.1%} (IC95% [{metric.ci_low:.1%}, {metric.ci_high:.1%}]) "
            f"> referência {params.reference_rate:.1%}."
        ),
    )
    return finding, evaluation


def evaluate_rules(
    bundle: ObservationBundle,
    config: RulesetConfig,
) -> tuple[list[DiagnosticFinding], list[RuleEvaluation]]:
    """Executa todas as regras conservadoras (L5) sobre o ObservationBundle (L3/L4)."""
    # 1. RULE-MOV-001: tiros em movimento com rifle
    elig_shots = [s for s in bundle.movement_shots if s.eligible]
    err_shots = [s for s in elig_shots if s.is_moving_error]
    mov_evidence = [
        EvidenceItem(
            round=s.round,
            tick=s.tick,
            context=f"{s.wpn}: spd_min={s.spd_min:.1f}/{s.spd_max_wpn:.0f} u/s ({s.speed_ratio:.0%})",
            wp_swing=s.wp_swing,
        )
        for s in err_shots
    ]

    # 2. RULE-TRD-001: mortes sem troca
    elig_trades = [d for d in bundle.death_trades if d.eligible]
    untraded = [d for d in elig_trades if not d.traded]
    trade_evidence = [
        EvidenceItem(
            round=d.round,
            tick=d.tick,
            context=f"Morte sem troca em {d.zone or 'zona desconhecida'}",
            wp_swing=d.wp_swing,
        )
        for d in untraded
    ]

    # 3. RULE-OPN-001: derrotas em duelos de abertura
    elig_open = [o for o in bundle.opening_duels if o.eligible]
    lost_open = [o for o in elig_open if not o.won]
    open_evidence = [
        EvidenceItem(
            round=o.round,
            tick=o.tick,
            context=f"Perdeu abertura ({o.round_type}) em {o.zone or 'zona desconhecida'}",
            wp_swing=o.wp_swing,
        )
        for o in lost_open
    ]

    # 4. RULE-UTL-001: team flashes excessivas
    elig_flashes = [f for f in bundle.flashes if f.eligible]
    bad_flashes = [f for f in elig_flashes if f.is_team_flash]
    flash_evidence = [
        EvidenceItem(
            round=f.round,
            tick=f.tick,
            context=f"Team flash: aliado cego por {f.team_blind_s:.2f}s (inimigos {f.enemies_blind_s:.2f}s)",
            wp_swing=None,
        )
        for f in bad_flashes
    ]

    # 5. RULE-ECO-001: mortes precoces sem impacto em eco/force
    elig_eco = [e for e in bundle.eco_rounds if e.eligible]
    bad_eco = [e for e in elig_eco if e.early_dry_death]
    eco_evidence = [
        EvidenceItem(
            round=e.round,
            tick=e.tick,
            context=f"Morte precoce sem troca/impacto em {e.focus_round_type} vs {e.opp_round_type} ({e.zone or 'mapa'})",
            wp_swing=e.wp_swing,
        )
        for e in bad_eco
    ]

    candidates = [
        _RuleCandidate(
            rule_id="RULE-MOV-001",
            title="Disciplina de counter-strafe em tiros de rifle",
            fundamental="counter_strafe",
            metric_name="moving_rifle_shot_rate",
            params=config.counter_strafe,
            hits=len(err_shots),
            eligible=len(elig_shots),
            evidence=mov_evidence,
            summary_template=(
                "{hits} de {eligible} tiros elegíveis de rifle ({raw_pct:.1f}%; ajustado {shrunk_pct:.1f}%) "
                "ocorreram acima do limite de velocidade do counter-strafe (referência: {ref_pct:.1f}%)."
            ),
        ),
        _RuleCandidate(
            rule_id="RULE-TRD-001",
            title="Mortes isoladas sem possibilidade de troca",
            fundamental="trading",
            metric_name="untraded_death_rate",
            params=config.trading,
            hits=len(untraded),
            eligible=len(elig_trades),
            evidence=trade_evidence,
            summary_template=(
                "{hits} de {eligible} mortes elegíveis ({raw_pct:.1f}%; ajustado {shrunk_pct:.1f}%) "
                "não tiveram troca de abate dentro da janela do time (referência: {ref_pct:.1f}%)."
            ),
        ),
        _RuleCandidate(
            rule_id="RULE-OPN-001",
            title="Desvantagem em duelos de abertura",
            fundamental="opening_duels",
            metric_name="opening_duel_loss_rate",
            params=config.opening_duels,
            hits=len(lost_open),
            eligible=len(elig_open),
            evidence=open_evidence,
            summary_template=(
                "Perdeu {hits} de {eligible} duelos de abertura elegíveis ({raw_pct:.1f}%; ajustado {shrunk_pct:.1f}%) "
                "(referência: {ref_pct:.1f}%)."
            ),
        ),
        _RuleCandidate(
            rule_id="RULE-UTL-001",
            title="Flashes cegando aliados com frequência",
            fundamental="utility_flash",
            metric_name="team_flash_rate",
            params=config.utility_flash,
            hits=len(bad_flashes),
            eligible=len(elig_flashes),
            evidence=flash_evidence,
            summary_template=(
                "{hits} de {eligible} flashes elegíveis ({raw_pct:.1f}%; ajustado {shrunk_pct:.1f}%) "
                "cegaram aliados significativamente (referência: {ref_pct:.1f}%)."
            ),
        ),
        _RuleCandidate(
            rule_id="RULE-ECO-001",
            title="Mortes precoces sem impacto em rounds eco/force",
            fundamental="economy_discipline",
            metric_name="early_eco_death_rate",
            params=config.economy_discipline,
            hits=len(bad_eco),
            eligible=len(elig_eco),
            evidence=eco_evidence,
            summary_template=(
                "Morreu precocemente sem impacto em {hits} de {eligible} rounds eco/force contra compra completa "
                "({raw_pct:.1f}%; ajustado {shrunk_pct:.1f}%, referência: {ref_pct:.1f}%)."
            ),
        ),
    ]

    findings: list[DiagnosticFinding] = []
    evaluations: list[RuleEvaluation] = []
    for cand in candidates:
        finding, evaluation = _evaluate_candidate(
            cand,
            rounds_valid=bundle.aggregations.rounds_valid,
            config=config,
        )
        evaluations.append(evaluation)
        if finding is not None:
            findings.append(finding)

    return findings, evaluations
