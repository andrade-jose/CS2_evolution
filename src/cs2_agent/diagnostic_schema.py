"""Contrato JSON estrito de saída do motor de diagnóstico (Camadas L2–L6)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from cs2_agent.schema import Side, SourceType, StrictModel

DIAGNOSTIC_SCHEMA_VERSION = "1.0.0"
DEFAULT_RULESET_VERSION = "0.1.0"

RoundType = Literal["pistol", "eco", "force", "full_buy", "anti_eco"]
SeverityLevel = Literal["low", "medium", "high"]
RuleStatus = Literal["triggered", "ok", "insufficient_data"]


class EvidenceItem(StrictModel):
    """Referência pontual de replay para auditoria humana do diagnóstico."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    context: str = Field(min_length=1)
    wp_swing: float | None = None


class RateSummary(StrictModel):
    """Proporção observada com encolhimento Beta-Binomial e intervalo de Wilson."""

    hits: int = Field(ge=0)
    eligible: int = Field(ge=0)
    raw_rate: float = Field(ge=0.0, le=1.0)
    shrunk_rate: float = Field(ge=0.0, le=1.0)
    ci_low: float = Field(ge=0.0, le=1.0)
    ci_high: float = Field(ge=0.0, le=1.0)


class SideSummary(StrictModel):
    """Resumo contextual do jogador foco por lado (CT ou T)."""

    rounds_played: int = Field(ge=0)
    rounds_valid: int = Field(ge=0)
    rounds_won: int = Field(ge=0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)
    assists: int = Field(ge=0)
    opening_kills: int = Field(ge=0)
    opening_deaths: int = Field(ge=0)


class EconomyBucketSummary(StrictModel):
    """Resumo contextual do jogador foco por faixa econômica do round."""

    bucket: RoundType
    rounds: int = Field(ge=0)
    wins: int = Field(ge=0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)


class MatchAggregationSummary(StrictModel):
    """Agregações contextuais L4 utilizadas pelas regras determinísticas."""

    rounds_total: int = Field(ge=0)
    rounds_valid: int = Field(ge=0)
    rounds_excluded: int = Field(ge=0)
    by_side: dict[Side, SideSummary]
    by_economy: list[EconomyBucketSummary]
    eligible_shots_cs: int = Field(ge=0)
    eligible_trade_deaths: int = Field(ge=0)
    eligible_opening_duels: int = Field(ge=0)
    eligible_flashes: int = Field(ge=0)
    eligible_eco_force_rounds: int = Field(ge=0)


class RuleEvaluation(StrictModel):
    """Auditoria da avaliação de cada regra determinística do ruleset."""

    rule_id: str = Field(min_length=1)
    fundamental: str = Field(min_length=1)
    status: RuleStatus
    min_samples: int = Field(ge=1)
    metric_name: str = Field(min_length=1)
    metric: RateSummary
    reference_rate: float = Field(ge=0.0, le=1.0)
    threshold_rate: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1)


class DiagnosticFinding(StrictModel):
    """Achado determinístico aprovado por todos os portões conservadores."""

    rule_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    fundamental: str = Field(min_length=1)
    severity: SeverityLevel
    confidence: float = Field(ge=0.0, le=1.0)
    impact_score: float = Field(ge=0.0)
    mean_wp_swing_lost: float = Field(ge=0.0)
    metric_name: str = Field(min_length=1)
    metric: RateSummary
    reference_rate: float = Field(ge=0.0, le=1.0)
    summary: str = Field(min_length=1)
    evidence: list[EvidenceItem] = Field(min_length=1)


class TrainingPriority(StrictModel):
    """Foco acionável de treino ranqueado pela camada L6."""

    rank: int = Field(ge=1, le=3)
    rule_id: str = Field(min_length=1)
    fundamental: str = Field(min_length=1)
    title: str = Field(min_length=1)
    severity: SeverityLevel
    confidence: float = Field(ge=0.0, le=1.0)
    impact_score: float = Field(ge=0.0)
    recommended_focus: str = Field(min_length=1)
    evidence_sample: list[EvidenceItem] = Field(min_length=1)


class DiagnosticMeta(StrictModel):
    """Metadados de rastreabilidade do diagnóstico gerado."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    focus_steamid: str = Field(min_length=1)
    input_schema_version: str = Field(min_length=1)
    ruleset_version: str = Field(min_length=1)


class DiagnosticReport(StrictModel):
    """Payload final tipado e estrito gerado pelas camadas L2–L6."""

    diagnostic_schema_version: Literal["1.0.0"] = DIAGNOSTIC_SCHEMA_VERSION
    meta: DiagnosticMeta
    aggregations: MatchAggregationSummary
    findings: list[DiagnosticFinding]
    priorities: list[TrainingPriority] = Field(max_length=3)
    insufficient_data_rules: list[str]
    evaluations: list[RuleEvaluation]
    status_note: str = Field(min_length=1)


def export_diagnostic_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de DiagnosticReport."""
    return DiagnosticReport.model_json_schema()
