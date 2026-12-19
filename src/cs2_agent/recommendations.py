"""Associação determinística de conteúdos curados às prioridades do diagnóstico."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from cs2_agent.catalog import (
    CatalogEntry,
    CatalogSide,
    ContentKind,
    CuratedCatalog,
    SkillLevel,
    load_catalog,
)
from cs2_agent.combat_signals import CombatSignalsReport
from cs2_agent.demo_signals import DemoSignalsReport
from cs2_agent.diagnostic_schema import (
    DiagnosticReport,
    EvidenceItem,
    SeverityLevel,
)
from cs2_agent.economy_signals import EconomySignalsReport
from cs2_agent.insights import ContextualInsightsReport
from cs2_agent.schema import StrictModel
from cs2_agent.steam import SteamPlayerContext

RECOMMENDATION_SCHEMA_VERSION = "1.0.0"
BUNDLE_SCHEMA_VERSION = "1.0.0"

RecommendationStatus = Literal["recommendations_ready", "no_bottlenecks", "insufficient_data"]

_KIND_PRIORITY: dict[ContentKind, int] = {
    "video": 0,
    "drill": 1,
    "guide": 2,
}


class RecommendedItem(StrictModel):
    """Conteúdo recomendado ligado a uma prioridade de diagnóstico."""

    entry_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    source: str = Field(min_length=1)
    kind: ContentKind
    url: str | None = None
    timestamped_url: str | None = None
    start_sec: int | None = Field(default=None, ge=0)
    end_sec: int | None = Field(default=None, ge=0)
    map: str = Field(min_length=1)
    side: CatalogSide
    level: SkillLevel
    practical_focus: str = Field(min_length=1)
    when_to_apply: str = Field(min_length=1)
    match_reason: str = Field(min_length=1)


class PriorityRecommendationGroup(StrictModel):
    """Recomendações agrupadas para uma prioridade do DiagnosticReport."""

    rank: int = Field(ge=1, le=3)
    rule_id: str = Field(min_length=1)
    fundamental: str = Field(min_length=1)
    title: str = Field(min_length=1)
    severity: SeverityLevel
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_sample: list[EvidenceItem] = Field(min_length=1)
    items: list[RecommendedItem]


class RecommendationReport(StrictModel):
    """Payload tipado de recomendações curadas vinculadas a um diagnóstico."""

    recommendation_schema_version: Literal["1.0.0"] = RECOMMENDATION_SCHEMA_VERSION
    catalog_version: str = Field(min_length=1)
    map: str = Field(min_length=1)
    focus_steamid: str = Field(min_length=1)
    ruleset_version: str = Field(min_length=1)
    status: RecommendationStatus
    guidance_note: str = Field(min_length=1)
    groups: list[PriorityRecommendationGroup]


class DiagnoseBundle(StrictModel):
    """Pacote combinado preservando DiagnosticReport (1.0.0), recomendações, contexto e sinais da demo."""

    bundle_schema_version: Literal["1.0.0"] = BUNDLE_SCHEMA_VERSION
    diagnostic: DiagnosticReport
    recommendations: RecommendationReport
    insights: ContextualInsightsReport | None = None
    demo_signals: DemoSignalsReport | None = None
    combat_signals: CombatSignalsReport | None = None
    economy_signals: EconomySignalsReport | None = None
    steam_context: SteamPlayerContext | None = None


def _format_timestamp_span(start_sec: int | None, end_sec: int | None) -> str:
    if start_sec is None:
        return ""
    s_min, s_rem = divmod(start_sec, 60)
    if end_sec is None:
        return f"{s_min:02d}:{s_rem:02d}"
    e_min, e_rem = divmod(end_sec, 60)
    return f"{s_min:02d}:{s_rem:02d}-{e_min:02d}:{e_rem:02d}"


def build_recommendations(
    report: DiagnosticReport,
    *,
    catalog: CuratedCatalog | None = None,
    max_items_per_priority: int = 2,
) -> RecommendationReport:
    """Associa deterministicamente entradas do catálogo às prioridades do diagnóstico."""
    active_catalog = catalog if catalog is not None else load_catalog()
    limit = max(0, int(max_items_per_priority))

    if not report.priorities:
        all_insufficient = bool(report.evaluations) and all(
            ev.status == "insufficient_data" for ev in report.evaluations
        )
        if all_insufficient:
            status: RecommendationStatus = "insufficient_data"
            note = (
                "Amostra insuficiente nesta partida para recomendar correções específicas; "
                "colete mais rounds ou partidas válidas antes de definir prioridades de estudo."
            )
        else:
            status = "no_bottlenecks"
            note = (
                "Nenhum gargalo conservador foi disparado nesta partida; nenhuma recomendação "
                "corretiva necessária no momento."
            )
        return RecommendationReport(
            recommendation_schema_version=RECOMMENDATION_SCHEMA_VERSION,
            catalog_version=active_catalog.catalog_version,
            map=report.meta.map,
            focus_steamid=report.meta.focus_steamid,
            ruleset_version=report.meta.ruleset_version,
            status=status,
            guidance_note=note,
            groups=[],
        )

    map_lower = report.meta.map.strip().lower()
    map_compatible = [
        entry
        for entry in active_catalog.entries
        if entry.map == map_lower or entry.map == "all"
    ]

    groups: list[PriorityRecommendationGroup] = []
    for prio in sorted(report.priorities, key=lambda p: p.rank):
        exact_rule = [e for e in map_compatible if prio.rule_id in e.rule_ids]
        if exact_rule:
            candidates = exact_rule
            scope_label = f"Regra exata {prio.rule_id}"
        else:
            by_fund = [e for e in map_compatible if e.fundamental == prio.fundamental]
            if by_fund:
                candidates = by_fund
                scope_label = f"Fundamento {prio.fundamental}"
            else:
                candidates = [e for e in map_compatible if "*" in e.rule_ids]
                scope_label = "Fallback genérico de revisão"

        ordered = sorted(
            candidates,
            key=lambda e: (
                0 if e.map == map_lower else 1,
                _KIND_PRIORITY[e.kind],
                -e.priority_weight,
                e.id,
            ),
        )[:limit]

        items: list[RecommendedItem] = []
        for entry in ordered:
            map_tag = f"específico para {map_lower}" if entry.map == map_lower else "geral (all)"
            items.append(
                RecommendedItem(
                    entry_id=entry.id,
                    title=entry.title,
                    source=entry.source,
                    kind=entry.kind,
                    url=entry.url,
                    timestamped_url=entry.build_timestamped_url(),
                    start_sec=entry.start_sec,
                    end_sec=entry.end_sec,
                    map=entry.map,
                    side=entry.side,
                    level=entry.level,
                    practical_focus=entry.practical_focus,
                    when_to_apply=entry.when_to_apply,
                    match_reason=f"{scope_label}; conteúdo {map_tag}.",
                )
            )

        groups.append(
            PriorityRecommendationGroup(
                rank=prio.rank,
                rule_id=prio.rule_id,
                fundamental=prio.fundamental,
                title=prio.title,
                severity=prio.severity,
                confidence=prio.confidence,
                evidence_sample=prio.evidence_sample,
                items=items,
            )
        )

    return RecommendationReport(
        recommendation_schema_version=RECOMMENDATION_SCHEMA_VERSION,
        catalog_version=active_catalog.catalog_version,
        map=report.meta.map,
        focus_steamid=report.meta.focus_steamid,
        ruleset_version=report.meta.ruleset_version,
        status="recommendations_ready",
        guidance_note=(
            f"Recomendações vinculadas a {len(groups)} prioridade(s) confirmada(s) "
            f"(catálogo v{active_catalog.catalog_version})."
        ),
        groups=groups,
    )


_SEVERITY_LABELS: dict[str, str] = {
    "low": "BAIXA",
    "medium": "MÉDIA",
    "high": "ALTA",
}


def format_recommendations(
    rec_report: RecommendationReport,
    *,
    include_header: bool = True,
) -> str:
    """Formata o RecommendationReport em texto legível para terminal."""
    lines: list[str] = [
        f"=== Recomendações de Estudo e Treino (Catálogo v{rec_report.catalog_version}) ===",
    ]
    if include_header:
        lines.append(
            f"Mapa: {rec_report.map} | Jogador foco: {rec_report.focus_steamid} | Ruleset: {rec_report.ruleset_version}"
        )
    lines.append(f"Status: {rec_report.guidance_note}")
    if not rec_report.groups:
        return "\n".join(lines)

    for group in rec_report.groups:
        ev_refs = ", ".join(f"R{e.round}@{e.tick}" for e in group.evidence_sample)
        sev_label = _SEVERITY_LABELS.get(group.severity, group.severity.upper())
        lines.append("")
        lines.append(
            f"#{group.rank} {group.rule_id} [{sev_label}] — {group.title} (evidências: {ev_refs})"
        )
        if not group.items:
            lines.append("  Nenhum item compatível encontrado no catálogo.")
            continue
        for item in group.items:
            span = _format_timestamp_span(item.start_sec, item.end_sec)
            span_part = f" @ {span}" if span else ""
            lines.append(
                f"  - [{item.kind.upper()} | {item.level} | map={item.map}] {item.title} ({item.source}{span_part})"
            )
            lines.append(f"    Critério: {item.match_reason}")
            if item.timestamped_url:
                lines.append(f"    Link: {item.timestamped_url}")
            lines.append(f"    Foco prático: {item.practical_focus}")
            lines.append(f"    Quando aplicar: {item.when_to_apply}")

    return "\n".join(lines)


def export_recommendation_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito de RecommendationReport."""
    return RecommendationReport.model_json_schema()


def export_bundle_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito de DiagnoseBundle."""
    return DiagnoseBundle.model_json_schema()
