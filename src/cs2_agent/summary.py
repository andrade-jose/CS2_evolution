"""Resumo determinístico multi-partida a partir de DiagnosticReport ou DiagnoseBundle."""

from __future__ import annotations

import glob
import json
from pathlib import Path
from typing import Any, Literal, Sequence

from pydantic import Field

from cs2_agent.combat_signals import (
    CombatSignalsReport,
    DistanceBucket,
    _DISTANCE_BUCKET_ORDER,
    _DISTANCE_LABELS,
)
from cs2_agent.demo_signals import DemoSignalsReport, UtilityLostCounts
from cs2_agent.diagnostic_schema import DiagnosticReport, RoundType
from cs2_agent.economy_signals import EconomySignalsReport
from cs2_agent.insights import ContextualInsightsReport
from cs2_agent.recommendations import DiagnoseBundle
from cs2_agent.schema import Side, SourceType, StrictModel
from cs2_agent.steam import SteamPlayerContext, SteamStatus

SUMMARY_SCHEMA_VERSION = "1.0.0"

AuxiliarySignalStatus = Literal["notable", "ok", "insufficient_data"]

_ECONOMY_BUCKET_ORDER: tuple[RoundType, ...] = (
    "pistol",
    "eco",
    "force",
    "full_buy",
    "anti_eco",
)
_ECONOMY_LABELS: dict[RoundType, str] = {
    "pistol": "Pistol",
    "eco": "Eco",
    "force": "Force",
    "full_buy": "Full Buy",
    "anti_eco": "Anti-Eco",
}
_AUX_STATUS_LABELS: dict[AuxiliarySignalStatus, str] = {
    "notable": "NOTÁVEL",
    "ok": "OK",
    "insufficient_data": "AMOSTRA INSUFICIENTE",
}
_STEAM_STATUS_PRIORITY: dict[SteamStatus, int] = {
    "ok": 0,
    "partial": 1,
    "private_profile": 2,
    "missing_key": 3,
    "unavailable": 4,
}
_STEAM_STATUS_LABELS: dict[SteamStatus, str] = {
    "ok": "OK",
    "partial": "PARCIAL",
    "missing_key": "SEM CHAVE",
    "private_profile": "PRIVADO",
    "unavailable": "INDISPONÍVEL",
}

_MIN_SIDE_ROUNDS_MULTI = 10
_SIDE_WR_ASYMMETRY_MULTI = 0.15
_SIDE_KD_ASYMMETRY_MULTI = 0.40
_MIN_ECON_BAND_ROUNDS_MULTI = 5
_MIN_HOTSPOT_OCCURRENCES_MULTI = 3
_MAX_RECURRING_HOTSPOTS_MULTI = 5

_MIN_UTILITY_DEATHS_MULTI = 10
_UTILITY_RATE_THRESHOLD_MULTI = 0.45
_MIN_UTILITY_NOTABLE_DEATHS_MULTI = 5
_MIN_RELOADS_MULTI = 8
_RELOAD_RATE_THRESHOLD_MULTI = 0.15
_MIN_RELOAD_NOTABLE_DEATHS_MULTI = 2

_MIN_ADR_ROUNDS_MULTI = 10
_MIN_DIRECTED_HITS_MULTI = 25
_LOW_HEAD_RATE_MULTI = 0.10
_HIGH_LEGS_RATE_MULTI = 0.22
_MIN_DISTANCE_BUCKET_HITS_MULTI = 10

_MIN_NON_PISTOL_ROUNDS_MULTI = 10
_MISALIGNED_RATE_MULTI = 0.15
_MIN_MISALIGNED_NOTABLE_MULTI = 3
_MIN_CT_KIT_ROUNDS_MULTI = 8
_LOW_KIT_RATE_MULTI = 0.25
_MIN_CRITICAL_NO_KIT_NOTABLE_MULTI = 2


class MatchDigestItem(StrictModel):
    """Resumo compacto de uma partida consolidada."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    focus_steamid: str = Field(min_length=1)
    ruleset_version: str = Field(min_length=1)
    rounds_total: int = Field(ge=0)
    rounds_valid: int = Field(ge=0)
    rounds_won: int = Field(ge=0)
    rounds_lost: int = Field(ge=0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)
    assists: int = Field(ge=0)
    triggered_rules: list[str]


class RuleTrendSummary(StrictModel):
    """Tendência agregada de uma regra através de múltiplas partidas."""

    rule_id: str = Field(min_length=1)
    fundamental: str = Field(min_length=1)
    matches_evaluated: int = Field(ge=0)
    matches_sufficient: int = Field(ge=0)
    matches_triggered: int = Field(ge=0)
    matches_ok: int = Field(ge=0)
    matches_insufficient: int = Field(ge=0)
    trigger_frequency: float = Field(ge=0.0, le=1.0)
    total_hits: int = Field(ge=0)
    total_eligible: int = Field(ge=0)
    pooled_raw_rate: float = Field(ge=0.0, le=1.0)
    mean_raw_rate: float = Field(ge=0.0, le=1.0)
    mean_shrunk_rate: float = Field(ge=0.0, le=1.0)
    mean_impact_score: float = Field(ge=0.0)
    mean_confidence: float = Field(ge=0.0, le=1.0)
    is_recurrent: bool
    maps_triggered: list[str]


class RecurrentBottleneck(StrictModel):
    """Gargalo confirmado repetidamente em múltiplas partidas."""

    rank: int = Field(ge=1)
    rule_id: str = Field(min_length=1)
    fundamental: str = Field(min_length=1)
    title: str = Field(min_length=1)
    matches_triggered: int = Field(ge=1)
    matches_evaluated: int = Field(ge=1)
    trigger_frequency: float = Field(ge=0.0, le=1.0)
    pooled_raw_rate: float = Field(ge=0.0, le=1.0)
    mean_impact_score: float = Field(ge=0.0)
    mean_confidence: float = Field(ge=0.0, le=1.0)
    recurrence_score: float = Field(ge=0.0)
    maps_triggered: list[str]


class MultiMatchTotals(StrictModel):
    """Totais acumulados do jogador foco nas partidas consolidadas."""

    matches_total: int = Field(ge=1)
    rounds_total: int = Field(ge=0)
    rounds_valid: int = Field(ge=0)
    rounds_excluded: int = Field(ge=0)
    rounds_won: int = Field(ge=0)
    rounds_lost: int = Field(ge=0)
    win_rate: float = Field(ge=0.0, le=1.0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)
    assists: int = Field(ge=0)
    kd_ratio: float = Field(ge=0.0)
    opening_kills: int = Field(ge=0)
    opening_deaths: int = Field(ge=0)


class MultiMatchSummaryMeta(StrictModel):
    """Metadados do consolidado multi-partida."""

    focus_steamids: list[str] = Field(min_length=1)
    maps: list[str] = Field(min_length=1)
    ruleset_versions: list[str] = Field(min_length=1)
    recurrence_min_matches: int = Field(ge=1)
    duplicates_skipped: int = Field(ge=0)


class MultiMatchEconomyBand(StrictModel):
    """Faixa econômica agregada a partir da camada contextual de múltiplas partidas."""

    bucket: RoundType
    rounds: int = Field(ge=0)
    wins: int = Field(ge=0)
    losses: int = Field(ge=0)
    win_rate: float = Field(ge=0.0, le=1.0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)
    kd_ratio: float = Field(ge=0.0)
    sufficient_sample: bool


class MultiMatchZoneHotspot(StrictModel):
    """Região ou bombsite com recorrência de eventos em múltiplas partidas."""

    kind: Literal["place", "site"]
    map: str = Field(min_length=1)
    name: str = Field(min_length=1)
    matches_present: int = Field(ge=1)
    total_occurrences: int = Field(ge=1)
    deaths: int = Field(ge=0)
    untraded_deaths: int = Field(ge=0)
    opening_losses: int = Field(ge=0)
    site_plants: int = Field(ge=0)
    site_focus_wins: int = Field(ge=0)
    site_focus_losses: int = Field(ge=0)


class MultiMatchInsightsSummary(StrictModel):
    """Consolidação determinística da camada ContextualInsightsReport."""

    matches_with_data: int = Field(ge=1)
    side_status: AuxiliarySignalStatus
    min_rounds_per_side: int = Field(ge=1)
    ct_rounds_valid: int = Field(ge=0)
    ct_win_rate: float = Field(ge=0.0, le=1.0)
    ct_kd: float = Field(ge=0.0)
    ct_opening_diff: int
    t_rounds_valid: int = Field(ge=0)
    t_win_rate: float = Field(ge=0.0, le=1.0)
    t_kd: float = Field(ge=0.0)
    t_opening_diff: int
    delta_win_rate: float
    delta_kd: float
    stronger_side: Side | None = None
    post_pistol_eligible_pairs: int = Field(ge=0)
    post_pistol_wins: int = Field(ge=0)
    post_pistol_conversions: int = Field(ge=0)
    post_pistol_conversion_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    post_pistol_losses: int = Field(ge=0)
    post_pistol_upsets: int = Field(ge=0)
    economy_bands: list[MultiMatchEconomyBand]
    recurring_hotspots: list[MultiMatchZoneHotspot]


class MultiMatchDemoSignalsSummary(StrictModel):
    """Consolidação determinística dos sinais diretos de utilitária na morte e recarga."""

    matches_with_data: int = Field(ge=1)
    utility_status: AuxiliarySignalStatus
    min_eligible_deaths: int = Field(ge=1)
    pooled_eligible_deaths: int = Field(ge=0)
    pooled_deaths_with_utility: int = Field(ge=0)
    pooled_death_with_utility_rate: float = Field(ge=0.0, le=1.0)
    total_utilities_lost: int = Field(ge=0)
    by_type: UtilityLostCounts
    reload_status: AuxiliarySignalStatus
    min_eligible_reloads: int = Field(ge=1)
    pooled_eligible_reloads: int = Field(ge=0)
    pooled_deaths_during_reload: int = Field(ge=0)
    pooled_reload_death_rate: float = Field(ge=0.0, le=1.0)


class MultiMatchDistanceBucket(StrictModel):
    """Faixa tática de distância consolidada em múltiplas partidas."""

    bucket: DistanceBucket
    label: str = Field(min_length=1)
    hits: int = Field(ge=0)
    hit_share: float = Field(ge=0.0, le=1.0)
    damage_effective: int = Field(ge=0)
    damage_share: float = Field(ge=0.0, le=1.0)
    avg_damage_per_hit: float = Field(ge=0.0)
    head_hit_rate: float = Field(ge=0.0, le=1.0)
    kill_hits: int = Field(ge=0)
    sufficient_sample: bool


class MultiMatchCombatSignalsSummary(StrictModel):
    """Consolidação determinística de ADR efetivo, hitgroups e distância."""

    matches_with_data: int = Field(ge=1)
    adr_status: AuxiliarySignalStatus
    min_rounds_for_adr: int = Field(ge=1)
    pooled_rounds_valid: int = Field(ge=0)
    pooled_damage_dealt_effective: int = Field(ge=0)
    pooled_damage_taken_effective: int = Field(ge=0)
    pooled_adr: float = Field(ge=0.0)
    pooled_adr_taken: float = Field(ge=0.0)
    pooled_damage_diff_per_round: float
    total_team_damage_dealt: int = Field(ge=0)
    hitgroup_status: AuxiliarySignalStatus
    min_directed_hits: int = Field(ge=1)
    pooled_directed_hits: int = Field(ge=0)
    pooled_head_hit_rate: float = Field(ge=0.0, le=1.0)
    pooled_legs_hit_rate: float = Field(ge=0.0, le=1.0)
    distance_status: AuxiliarySignalStatus
    min_hits_per_distance_bucket: int = Field(ge=1)
    pooled_hits_with_distance: int = Field(ge=0)
    distance_buckets: list[MultiMatchDistanceBucket]


class MultiMatchEconomySignalsSummary(StrictModel):
    """Consolidação determinística de economia individual e disciplina de kit CT."""

    matches_with_data: int = Field(ge=1)
    economy_status: AuxiliarySignalStatus
    min_non_pistol_rounds: int = Field(ge=1)
    pooled_eligible_rounds: int = Field(ge=0)
    pooled_misaligned_rounds: int = Field(ge=0)
    pooled_misaligned_rate: float = Field(ge=0.0, le=1.0)
    solo_force_total: int = Field(ge=0)
    underbuy_with_cash_total: int = Field(ge=0)
    unspent_half_end_total: int = Field(ge=0)
    weighted_avg_balance: float = Field(ge=0.0)
    weighted_avg_spent: float = Field(ge=0.0)
    weighted_avg_equip: float = Field(ge=0.0)
    max_consecutive_losses: int = Field(ge=0)
    kit_status: AuxiliarySignalStatus
    min_ct_kit_rounds: int = Field(ge=1)
    pooled_ct_rounds_valid: int = Field(ge=0)
    pooled_ct_kit_eligible_rounds: int = Field(ge=0)
    pooled_focus_kit_rounds: int = Field(ge=0)
    pooled_focus_kit_rate: float = Field(ge=0.0, le=1.0)
    pooled_zero_team_kit_rounds: int = Field(ge=0)
    pooled_critical_no_kit_rounds: int = Field(ge=0)
    pooled_focus_defuse_attempts: int = Field(ge=0)
    pooled_focus_defuse_without_kit: int = Field(ge=0)
    pooled_team_defuse_without_kit: int = Field(ge=0)


class AuxiliaryMultiMatchSummary(StrictModel):
    """Consolidação opcional das camadas auxiliares presentes nos DiagnoseBundle."""

    insights: MultiMatchInsightsSummary | None = None
    demo_signals: MultiMatchDemoSignalsSummary | None = None
    combat_signals: MultiMatchCombatSignalsSummary | None = None
    economy_signals: MultiMatchEconomySignalsSummary | None = None
    steam_profiles: list[SteamPlayerContext] = Field(default_factory=list)
    insufficient_data_notes: list[str] = Field(default_factory=list)


class MultiMatchSummary(StrictModel):
    """Contrato estrito do resumo multi-partida."""

    summary_schema_version: Literal["1.0.0"] = SUMMARY_SCHEMA_VERSION
    meta: MultiMatchSummaryMeta
    totals: MultiMatchTotals
    matches: list[MatchDigestItem] = Field(min_length=1)
    rule_trends: list[RuleTrendSummary]
    recurrent_bottlenecks: list[RecurrentBottleneck]
    auxiliary_signals: AuxiliaryMultiMatchSummary | None = None
    status_note: str = Field(min_length=1)


_KNOWN_SCHEMA_LABELS: tuple[tuple[str, str], ...] = (
    ("bundle_schema_version", "DiagnoseBundle"),
    ("diagnostic_schema_version", "DiagnosticReport"),
    ("recommendation_schema_version", "RecommendationReport"),
    ("schema_version", "MatchPayload"),
    ("summary_schema_version", "MultiMatchSummary"),
    ("insights_schema_version", "ContextualInsightsReport"),
    ("demo_signals_schema_version", "DemoSignalsReport"),
    ("combat_signals_schema_version", "CombatSignalsReport"),
    ("economy_signals_schema_version", "EconomySignalsReport"),
    ("steam_schema_version", "SteamPlayerContext"),
    ("catalog_schema_version", "CuratedCatalog"),
)


def _read_json_file(path: Path) -> Any:
    """Lê JSON aceitando UTF-8 com ou sem BOM."""
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido em '{path}': {exc.msg} (linha {exc.lineno}).") from exc


def _detect_json_kind(raw_obj: Any) -> str:
    if not isinstance(raw_obj, dict):
        return "JSON não-objeto"
    for field_name, label in _KNOWN_SCHEMA_LABELS:
        if field_name in raw_obj:
            return label
    return "JSON desconhecido"


def _is_diagnostic_or_bundle_dict(raw_obj: Any) -> bool:
    return isinstance(raw_obj, dict) and (
        "diagnostic_schema_version" in raw_obj or "bundle_schema_version" in raw_obj
    )


def _bundle_guidance_hint() -> str:
    return (
        "Use 'cs2-agent recommend <entrada> --bundle -o <bundle.json>' ou "
        "'cs2-agent diagnose <entrada> --with-recommendations -o <bundle.json>' "
        "(ou '--bundle') para gerar arquivos consolidáveis pelo 'summary'."
    )


def load_summary_input(path: str | Path) -> DiagnosticReport | DiagnoseBundle:
    """Carrega um DiagnosticReport ou DiagnoseBundle preservando camadas auxiliares."""
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(f"Arquivo de diagnóstico não encontrado: {target}")

    raw_obj = _read_json_file(target)
    if isinstance(raw_obj, dict) and "bundle_schema_version" in raw_obj:
        return DiagnoseBundle.model_validate(raw_obj)
    if isinstance(raw_obj, dict) and "diagnostic_schema_version" in raw_obj:
        return DiagnosticReport.model_validate(raw_obj)
    kind = _detect_json_kind(raw_obj)
    if kind == "RecommendationReport":
        raise ValueError(
            f"Arquivo '{target}' contém um RecommendationReport (apenas recomendações), "
            f"não um DiagnosticReport ou DiagnoseBundle. {_bundle_guidance_hint()}"
        )
    raise ValueError(
        f"Arquivo '{target}' ({kind}) não é um DiagnosticReport ou DiagnoseBundle válido. "
        f"{_bundle_guidance_hint()}"
    )


def load_diagnostic_report(path: str | Path) -> DiagnosticReport:
    """Carrega um DiagnosticReport a partir de um JSON de DiagnosticReport ou DiagnoseBundle."""
    loaded = load_summary_input(path)
    return loaded.diagnostic if isinstance(loaded, DiagnoseBundle) else loaded


def _expand_input_paths(inputs: Sequence[str | Path]) -> list[Path]:
    """Expande arquivos, diretórios e padrões glob em ordem determinística sem duplicar paths."""
    if not inputs:
        raise ValueError("Informe ao menos um arquivo .json, diretório ou padrão glob.")

    candidate_paths: list[Path] = []
    seen_paths: set[Path] = set()
    ignored_counts: dict[str, int] = {}

    def _inspect_and_collect(candidate: Path) -> None:
        if not candidate.is_file() or candidate.suffix.lower() != ".json":
            return
        resolved = candidate.resolve()
        if resolved in seen_paths:
            return
        try:
            raw_obj = _read_json_file(candidate)
        except ValueError:
            ignored_counts["JSON inválido"] = ignored_counts.get("JSON inválido", 0) + 1
            return
        if not _is_diagnostic_or_bundle_dict(raw_obj):
            kind = _detect_json_kind(raw_obj)
            ignored_counts[kind] = ignored_counts.get(kind, 0) + 1
            return
        seen_paths.add(resolved)
        candidate_paths.append(candidate)

    for raw_item in inputs:
        text = str(raw_item)
        has_glob = any(ch in text for ch in ("*", "?", "["))
        if has_glob:
            for candidate in sorted(Path(p) for p in glob.glob(text, recursive=True)):
                _inspect_and_collect(candidate)
            continue

        path = Path(text)
        if path.is_dir():
            for candidate in sorted(path.glob("*.json")):
                _inspect_and_collect(candidate)
            continue

        if not path.is_file():
            raise FileNotFoundError(f"Entrada não encontrada: {path}")
        resolved = path.resolve()
        if resolved not in seen_paths:
            seen_paths.add(resolved)
            candidate_paths.append(path)

    if not candidate_paths:
        if ignored_counts:
            summary_ignored = ", ".join(
                f"{count}x {kind}" for kind, count in sorted(ignored_counts.items())
            )
            hint = (
                f" {_bundle_guidance_hint()}"
                if "RecommendationReport" in ignored_counts or "MatchPayload" in ignored_counts
                else ""
            )
            raise ValueError(
                "Nenhum arquivo DiagnosticReport ou DiagnoseBundle encontrado nas entradas "
                f"(arquivos .json ignorados: {summary_ignored}).{hint}"
            )
        raise ValueError("Nenhum arquivo DiagnosticReport ou DiagnoseBundle encontrado nas entradas.")

    return candidate_paths


def load_summary_inputs(inputs: Sequence[str | Path]) -> list[DiagnosticReport | DiagnoseBundle]:
    """Resolve entradas para uma lista ordenada preservando DiagnoseBundle completo."""
    return [load_summary_input(p) for p in _expand_input_paths(inputs)]


def load_diagnostic_reports(inputs: Sequence[str | Path]) -> list[DiagnosticReport]:
    """Resolve arquivos, diretórios e padrões glob para uma lista ordenada de DiagnosticReport."""
    return [load_diagnostic_report(p) for p in _expand_input_paths(inputs)]


def _unpack_summary_item(
    item: DiagnosticReport | DiagnoseBundle,
) -> tuple[DiagnosticReport, DiagnoseBundle | None]:
    if isinstance(item, DiagnoseBundle):
        return item.diagnostic, item
    return item, None


def _auxiliary_richness_key(bundle: DiagnoseBundle | None) -> tuple[int, int, int, int, int, int, int]:
    """Chave de ordenação (menor = mais rico) para preferir bundles completos na deduplicação."""
    if bundle is None:
        return (0, 99, 1, 1, 1, 1, 1)
    aux_flags = (
        bundle.insights is not None,
        bundle.demo_signals is not None,
        bundle.combat_signals is not None,
        bundle.economy_signals is not None,
        bundle.steam_context is not None,
    )
    layer_count = sum(1 for present in aux_flags if present)
    steam_rank = (
        _STEAM_STATUS_PRIORITY[bundle.steam_context.status]
        if bundle.steam_context is not None
        else 99
    )
    return (
        -layer_count,
        steam_rank,
        0 if bundle.insights is not None else 1,
        0 if bundle.demo_signals is not None else 1,
        0 if bundle.combat_signals is not None else 1,
        0 if bundle.economy_signals is not None else 1,
        0 if bundle.steam_context is not None else 1,
    )


def _compute_kd(kills: int, deaths: int) -> float:
    if deaths <= 0:
        return float(kills) if kills > 0 else 0.0
    return round(kills / deaths, 2)


def _aggregate_insights(
    items: list[ContextualInsightsReport],
    notes: list[str],
) -> MultiMatchInsightsSummary:
    ct_valid = sum(i.side_asymmetry.ct.rounds_valid for i in items)
    ct_won = sum(i.side_asymmetry.ct.rounds_won for i in items)
    ct_lost = sum(i.side_asymmetry.ct.rounds_lost for i in items)
    ct_kills = sum(i.side_asymmetry.ct.kills for i in items)
    ct_deaths = sum(i.side_asymmetry.ct.deaths for i in items)
    ct_op_diff = sum(i.side_asymmetry.ct.opening_diff for i in items)

    t_valid = sum(i.side_asymmetry.t.rounds_valid for i in items)
    t_won = sum(i.side_asymmetry.t.rounds_won for i in items)
    t_lost = sum(i.side_asymmetry.t.rounds_lost for i in items)
    t_kills = sum(i.side_asymmetry.t.kills for i in items)
    t_deaths = sum(i.side_asymmetry.t.deaths for i in items)
    t_op_diff = sum(i.side_asymmetry.t.opening_diff for i in items)

    ct_played = ct_won + ct_lost
    t_played = t_won + t_lost
    ct_wr = round(ct_won / ct_played, 4) if ct_played > 0 else 0.0
    t_wr = round(t_won / t_played, 4) if t_played > 0 else 0.0
    ct_kd = _compute_kd(ct_kills, ct_deaths)
    t_kd = _compute_kd(t_kills, t_deaths)
    delta_wr = round(ct_wr - t_wr, 4)
    delta_kd = round(ct_kd - t_kd, 2)

    if ct_valid < _MIN_SIDE_ROUNDS_MULTI or t_valid < _MIN_SIDE_ROUNDS_MULTI:
        side_status: AuxiliarySignalStatus = "insufficient_data"
        stronger_side: Side | None = None
        notes.append(
            f"Contexto CT/T: amostra agregada insuficiente (CT {ct_valid}, T {t_valid}; "
            f"mínimo {_MIN_SIDE_ROUNDS_MULTI} rounds válidos por lado)."
        )
    elif (
        abs(delta_wr) >= _SIDE_WR_ASYMMETRY_MULTI
        or abs(delta_kd) >= _SIDE_KD_ASYMMETRY_MULTI
    ):
        side_status = "notable"
        stronger_side = (
            "CT" if (delta_wr > 0 or (delta_wr == 0 and delta_kd > 0)) else "T"
        )
    else:
        side_status = "ok"
        stronger_side = None

    pp_pairs = sum(i.economy_profile.post_pistol_conversion.eligible_pairs for i in items)
    pp_wins = sum(i.economy_profile.post_pistol_conversion.pistol_wins for i in items)
    pp_conv = sum(i.economy_profile.post_pistol_conversion.conversions for i in items)
    pp_losses = sum(i.economy_profile.post_pistol_conversion.pistol_losses for i in items)
    pp_upsets = sum(i.economy_profile.post_pistol_conversion.upsets for i in items)
    pp_conv_rate = round(pp_conv / pp_wins, 4) if pp_wins > 0 else None

    band_acc: dict[RoundType, dict[str, int]] = {
        b: {"rounds": 0, "wins": 0, "losses": 0, "kills": 0, "deaths": 0}
        for b in _ECONOMY_BUCKET_ORDER
    }
    for ins in items:
        for b in ins.economy_profile.bands:
            acc = band_acc[b.bucket]
            acc["rounds"] += b.rounds
            acc["wins"] += b.wins
            acc["losses"] += b.losses
            acc["kills"] += b.kills
            acc["deaths"] += b.deaths

    economy_bands: list[MultiMatchEconomyBand] = []
    for bucket in _ECONOMY_BUCKET_ORDER:
        acc = band_acc[bucket]
        if acc["rounds"] <= 0:
            continue
        economy_bands.append(
            MultiMatchEconomyBand(
                bucket=bucket,
                rounds=acc["rounds"],
                wins=acc["wins"],
                losses=acc["losses"],
                win_rate=round(acc["wins"] / acc["rounds"], 4),
                kills=acc["kills"],
                deaths=acc["deaths"],
                kd_ratio=_compute_kd(acc["kills"], acc["deaths"]),
                sufficient_sample=acc["rounds"] >= _MIN_ECON_BAND_ROUNDS_MULTI,
            )
        )

    hotspot_acc: dict[tuple[Literal["place", "site"], str, str], dict[str, Any]] = {}
    for match_idx, ins in enumerate(items):
        map_name = ins.meta.map
        for h in ins.zone_hotspots:
            hkey = (h.kind, map_name, h.name)
            entry = hotspot_acc.setdefault(
                hkey,
                {
                    "matches": set(),
                    "occurrences": 0,
                    "deaths": 0,
                    "untraded_deaths": 0,
                    "opening_losses": 0,
                    "site_plants": 0,
                    "site_focus_wins": 0,
                    "site_focus_losses": 0,
                },
            )
            entry["matches"].add(match_idx)
            entry["occurrences"] += h.occurrences
            entry["deaths"] += h.deaths
            entry["untraded_deaths"] += h.untraded_deaths
            entry["opening_losses"] += h.opening_losses
            entry["site_plants"] += h.site_plants
            entry["site_focus_wins"] += h.site_focus_wins
            entry["site_focus_losses"] += h.site_focus_losses

    recurring_hotspots: list[MultiMatchZoneHotspot] = []
    for (kind, map_name, name), entry in hotspot_acc.items():
        if entry["occurrences"] < _MIN_HOTSPOT_OCCURRENCES_MULTI:
            continue
        recurring_hotspots.append(
            MultiMatchZoneHotspot(
                kind=kind,
                map=map_name,
                name=name,
                matches_present=len(entry["matches"]),
                total_occurrences=entry["occurrences"],
                deaths=entry["deaths"],
                untraded_deaths=entry["untraded_deaths"],
                opening_losses=entry["opening_losses"],
                site_plants=entry["site_plants"],
                site_focus_wins=entry["site_focus_wins"],
                site_focus_losses=entry["site_focus_losses"],
            )
        )
    recurring_hotspots.sort(
        key=lambda h: (-h.matches_present, -h.total_occurrences, h.kind, h.map, h.name)
    )

    return MultiMatchInsightsSummary(
        matches_with_data=len(items),
        side_status=side_status,
        min_rounds_per_side=_MIN_SIDE_ROUNDS_MULTI,
        ct_rounds_valid=ct_valid,
        ct_win_rate=ct_wr,
        ct_kd=ct_kd,
        ct_opening_diff=ct_op_diff,
        t_rounds_valid=t_valid,
        t_win_rate=t_wr,
        t_kd=t_kd,
        t_opening_diff=t_op_diff,
        delta_win_rate=delta_wr,
        delta_kd=delta_kd,
        stronger_side=stronger_side,
        post_pistol_eligible_pairs=pp_pairs,
        post_pistol_wins=pp_wins,
        post_pistol_conversions=pp_conv,
        post_pistol_conversion_rate=pp_conv_rate,
        post_pistol_losses=pp_losses,
        post_pistol_upsets=pp_upsets,
        economy_bands=economy_bands,
        recurring_hotspots=recurring_hotspots[:_MAX_RECURRING_HOTSPOTS_MULTI],
    )


def _aggregate_demo_signals(
    items: list[DemoSignalsReport],
    notes: list[str],
) -> MultiMatchDemoSignalsSummary:
    eligible_deaths = sum(d.utility_lost_on_death.eligible_deaths for d in items)
    deaths_with_util = sum(d.utility_lost_on_death.deaths_with_utility for d in items)
    total_util_lost = sum(d.utility_lost_on_death.total_utilities_lost for d in items)
    by_type = UtilityLostCounts(
        flash=sum(d.utility_lost_on_death.by_type.flash for d in items),
        smoke=sum(d.utility_lost_on_death.by_type.smoke for d in items),
        molotov=sum(d.utility_lost_on_death.by_type.molotov for d in items),
        he=sum(d.utility_lost_on_death.by_type.he for d in items),
    )
    util_rate = round(deaths_with_util / eligible_deaths, 4) if eligible_deaths > 0 else 0.0

    if eligible_deaths < _MIN_UTILITY_DEATHS_MULTI:
        utility_status: AuxiliarySignalStatus = "insufficient_data"
        notes.append(
            f"Sinais da demo (utilitárias na morte): amostra agregada insuficiente "
            f"({eligible_deaths}/{_MIN_UTILITY_DEATHS_MULTI} mortes elegíveis)."
        )
    elif (
        deaths_with_util >= _MIN_UTILITY_NOTABLE_DEATHS_MULTI
        and util_rate >= _UTILITY_RATE_THRESHOLD_MULTI
    ):
        utility_status = "notable"
    else:
        utility_status = "ok"

    eligible_reloads = sum(d.deaths_during_reload.eligible_reloads for d in items)
    reload_deaths = sum(d.deaths_during_reload.deaths_during_reload for d in items)
    reload_rate = round(reload_deaths / eligible_reloads, 4) if eligible_reloads > 0 else 0.0

    if eligible_reloads < _MIN_RELOADS_MULTI:
        reload_status: AuxiliarySignalStatus = "insufficient_data"
        notes.append(
            f"Sinais da demo (mortes durante recarga): amostra agregada insuficiente "
            f"({eligible_reloads}/{_MIN_RELOADS_MULTI} recargas elegíveis)."
        )
    elif (
        reload_deaths >= _MIN_RELOAD_NOTABLE_DEATHS_MULTI
        and reload_rate >= _RELOAD_RATE_THRESHOLD_MULTI
    ):
        reload_status = "notable"
    else:
        reload_status = "ok"

    return MultiMatchDemoSignalsSummary(
        matches_with_data=len(items),
        utility_status=utility_status,
        min_eligible_deaths=_MIN_UTILITY_DEATHS_MULTI,
        pooled_eligible_deaths=eligible_deaths,
        pooled_deaths_with_utility=deaths_with_util,
        pooled_death_with_utility_rate=util_rate,
        total_utilities_lost=total_util_lost,
        by_type=by_type,
        reload_status=reload_status,
        min_eligible_reloads=_MIN_RELOADS_MULTI,
        pooled_eligible_reloads=eligible_reloads,
        pooled_deaths_during_reload=reload_deaths,
        pooled_reload_death_rate=reload_rate,
    )


def _aggregate_combat_signals(
    items: list[CombatSignalsReport],
    notes: list[str],
) -> MultiMatchCombatSignalsSummary:
    rounds_valid = sum(c.adr_summary.rounds_valid for c in items)
    dealt = sum(c.adr_summary.damage_dealt_effective for c in items)
    taken = sum(c.adr_summary.damage_taken_effective for c in items)
    team_dmg = sum(c.adr_summary.team_damage_dealt for c in items)

    adr = round(dealt / rounds_valid, 1) if rounds_valid > 0 else 0.0
    adr_taken = round(taken / rounds_valid, 1) if rounds_valid > 0 else 0.0
    dmg_diff = round((dealt - taken) / rounds_valid, 1) if rounds_valid > 0 else 0.0

    if rounds_valid < _MIN_ADR_ROUNDS_MULTI:
        adr_status: AuxiliarySignalStatus = "insufficient_data"
        notes.append(
            f"Combate (ADR efetivo): amostra agregada insuficiente "
            f"({rounds_valid}/{_MIN_ADR_ROUNDS_MULTI} rounds válidos)."
        )
    else:
        adr_status = "ok"

    directed_hits = sum(c.hitgroup_distribution.directed_hits for c in items)
    head_hits = 0
    legs_hits = 0
    for c in items:
        for hb in c.hitgroup_distribution.buckets:
            if hb.hitgroup == "head":
                head_hits += hb.hits
            elif hb.hitgroup == "legs":
                legs_hits += hb.hits

    head_rate = round(head_hits / directed_hits, 4) if directed_hits > 0 else 0.0
    legs_rate = round(legs_hits / directed_hits, 4) if directed_hits > 0 else 0.0

    if directed_hits < _MIN_DIRECTED_HITS_MULTI:
        hitgroup_status: AuxiliarySignalStatus = "insufficient_data"
        notes.append(
            f"Combate (hitgroups): amostra agregada insuficiente "
            f"({directed_hits}/{_MIN_DIRECTED_HITS_MULTI} acertos direcionados)."
        )
    elif head_rate < _LOW_HEAD_RATE_MULTI or legs_rate >= _HIGH_LEGS_RATE_MULTI:
        hitgroup_status = "notable"
    else:
        hitgroup_status = "ok"

    hits_with_distance = sum(c.distance_profile.hits_with_distance for c in items)
    dist_acc: dict[DistanceBucket, dict[str, int]] = {
        b: {"hits": 0, "damage": 0, "kill_hits": 0, "head_hits": 0}
        for b in _DISTANCE_BUCKET_ORDER
    }
    for c in items:
        for db in c.distance_profile.buckets:
            acc = dist_acc[db.bucket]
            acc["hits"] += db.hits
            acc["damage"] += db.damage_effective
            acc["kill_hits"] += db.kill_hits
            acc["head_hits"] += round(db.head_hit_rate * db.hits)

    total_dist_hits = sum(acc["hits"] for acc in dist_acc.values())
    total_dist_dmg = sum(acc["damage"] for acc in dist_acc.values())

    distance_buckets: list[MultiMatchDistanceBucket] = []
    for bucket in _DISTANCE_BUCKET_ORDER:
        acc = dist_acc[bucket]
        b_hits = acc["hits"]
        b_dmg = acc["damage"]
        distance_buckets.append(
            MultiMatchDistanceBucket(
                bucket=bucket,
                label=_DISTANCE_LABELS[bucket],
                hits=b_hits,
                hit_share=round(b_hits / total_dist_hits, 4) if total_dist_hits > 0 else 0.0,
                damage_effective=b_dmg,
                damage_share=round(b_dmg / total_dist_dmg, 4) if total_dist_dmg > 0 else 0.0,
                avg_damage_per_hit=round(b_dmg / b_hits, 1) if b_hits > 0 else 0.0,
                head_hit_rate=round(acc["head_hits"] / b_hits, 4) if b_hits > 0 else 0.0,
                kill_hits=acc["kill_hits"],
                sufficient_sample=b_hits >= _MIN_DISTANCE_BUCKET_HITS_MULTI,
            )
        )

    if any(b.sufficient_sample for b in distance_buckets):
        distance_status: AuxiliarySignalStatus = "ok"
    else:
        distance_status = "insufficient_data"
        notes.append(
            f"Combate (distância): nenhuma faixa atingiu {_MIN_DISTANCE_BUCKET_HITS_MULTI} "
            f"acertos agregados (total {hits_with_distance})."
        )

    return MultiMatchCombatSignalsSummary(
        matches_with_data=len(items),
        adr_status=adr_status,
        min_rounds_for_adr=_MIN_ADR_ROUNDS_MULTI,
        pooled_rounds_valid=rounds_valid,
        pooled_damage_dealt_effective=dealt,
        pooled_damage_taken_effective=taken,
        pooled_adr=adr,
        pooled_adr_taken=adr_taken,
        pooled_damage_diff_per_round=dmg_diff,
        total_team_damage_dealt=team_dmg,
        hitgroup_status=hitgroup_status,
        min_directed_hits=_MIN_DIRECTED_HITS_MULTI,
        pooled_directed_hits=directed_hits,
        pooled_head_hit_rate=head_rate,
        pooled_legs_hit_rate=legs_rate,
        distance_status=distance_status,
        min_hits_per_distance_bucket=_MIN_DISTANCE_BUCKET_HITS_MULTI,
        pooled_hits_with_distance=hits_with_distance,
        distance_buckets=distance_buckets,
    )


def _aggregate_economy_signals(
    items: list[EconomySignalsReport],
    notes: list[str],
) -> MultiMatchEconomySignalsSummary:
    eligible_rounds = sum(e.individual_economy.eligible_rounds for e in items)
    misaligned = sum(e.individual_economy.misaligned_rounds for e in items)
    solo_force = sum(e.individual_economy.solo_force_count for e in items)
    underbuy = sum(e.individual_economy.underbuy_with_cash_count for e in items)
    unspent_half = sum(e.individual_economy.unspent_half_end_count for e in items)
    max_losses = max(e.individual_economy.max_consecutive_losses for e in items)

    if eligible_rounds > 0:
        w_bal = round(
            sum(
                e.individual_economy.avg_balance_after_buy * e.individual_economy.eligible_rounds
                for e in items
            )
            / eligible_rounds,
            1,
        )
        w_spent = round(
            sum(
                e.individual_economy.avg_spent_per_round * e.individual_economy.eligible_rounds
                for e in items
            )
            / eligible_rounds,
            1,
        )
        w_equip = round(
            sum(
                e.individual_economy.avg_equip_value * e.individual_economy.eligible_rounds
                for e in items
            )
            / eligible_rounds,
            1,
        )
        mis_rate = round(misaligned / eligible_rounds, 4)
    else:
        w_bal = 0.0
        w_spent = 0.0
        w_equip = 0.0
        mis_rate = 0.0

    if eligible_rounds < _MIN_NON_PISTOL_ROUNDS_MULTI:
        economy_status: AuxiliarySignalStatus = "insufficient_data"
        notes.append(
            f"Economia individual: amostra agregada insuficiente "
            f"({eligible_rounds}/{_MIN_NON_PISTOL_ROUNDS_MULTI} rounds não-pistol)."
        )
    elif (
        misaligned >= _MIN_MISALIGNED_NOTABLE_MULTI
        and mis_rate >= _MISALIGNED_RATE_MULTI
    ):
        economy_status = "notable"
    else:
        economy_status = "ok"

    ct_valid = sum(e.defuse_kit_discipline.ct_rounds_valid for e in items)
    ct_kit_eligible = sum(e.defuse_kit_discipline.ct_kit_eligible_rounds for e in items)
    focus_kit_rounds = sum(e.defuse_kit_discipline.focus_kit_rounds for e in items)
    zero_team_kits = sum(e.defuse_kit_discipline.zero_team_kit_buy_rounds for e in items)
    critical_no_kit = sum(len(e.defuse_kit_discipline.critical_rounds) for e in items)
    focus_def_att = sum(e.defuse_kit_discipline.focus_defuse_attempts for e in items)
    focus_def_nokit = sum(e.defuse_kit_discipline.focus_defuse_without_kit for e in items)
    team_def_nokit = sum(e.defuse_kit_discipline.team_defuse_attempts_without_kit for e in items)

    kit_rate = round(focus_kit_rounds / ct_kit_eligible, 4) if ct_kit_eligible > 0 else 0.0

    if ct_kit_eligible < _MIN_CT_KIT_ROUNDS_MULTI:
        kit_status: AuxiliarySignalStatus = "insufficient_data"
        notes.append(
            f"Gestão de kit CT: amostra agregada insuficiente "
            f"({ct_kit_eligible}/{_MIN_CT_KIT_ROUNDS_MULTI} rounds CT elegíveis)."
        )
    elif (
        focus_def_nokit >= 1
        or zero_team_kits >= 2
        or (kit_rate < _LOW_KIT_RATE_MULTI and critical_no_kit >= _MIN_CRITICAL_NO_KIT_NOTABLE_MULTI)
    ):
        kit_status = "notable"
    else:
        kit_status = "ok"

    return MultiMatchEconomySignalsSummary(
        matches_with_data=len(items),
        economy_status=economy_status,
        min_non_pistol_rounds=_MIN_NON_PISTOL_ROUNDS_MULTI,
        pooled_eligible_rounds=eligible_rounds,
        pooled_misaligned_rounds=misaligned,
        pooled_misaligned_rate=mis_rate,
        solo_force_total=solo_force,
        underbuy_with_cash_total=underbuy,
        unspent_half_end_total=unspent_half,
        weighted_avg_balance=w_bal,
        weighted_avg_spent=w_spent,
        weighted_avg_equip=w_equip,
        max_consecutive_losses=max_losses,
        kit_status=kit_status,
        min_ct_kit_rounds=_MIN_CT_KIT_ROUNDS_MULTI,
        pooled_ct_rounds_valid=ct_valid,
        pooled_ct_kit_eligible_rounds=ct_kit_eligible,
        pooled_focus_kit_rounds=focus_kit_rounds,
        pooled_focus_kit_rate=kit_rate,
        pooled_zero_team_kit_rounds=zero_team_kits,
        pooled_critical_no_kit_rounds=critical_no_kit,
        pooled_focus_defuse_attempts=focus_def_att,
        pooled_focus_defuse_without_kit=focus_def_nokit,
        pooled_team_defuse_without_kit=team_def_nokit,
    )


def _deduplicate_steam_profiles(items: list[SteamPlayerContext]) -> list[SteamPlayerContext]:
    grouped: dict[str, list[SteamPlayerContext]] = {}
    for ctx in items:
        grouped.setdefault(ctx.steamid, []).append(ctx)

    best_profiles: list[SteamPlayerContext] = []
    for steamid in sorted(grouped):
        candidates = sorted(
            grouped[steamid],
            key=lambda c: (
                _STEAM_STATUS_PRIORITY[c.status],
                c.playtime_forever_hours is None,
                c.persona_name is None,
                -(c.playtime_forever_hours or 0.0),
                c.note,
            ),
        )
        best_profiles.append(candidates[0])
    return best_profiles


def _aggregate_auxiliary_signals(
    bundles: Sequence[DiagnoseBundle | None],
) -> AuxiliaryMultiMatchSummary | None:
    insights_items: list[ContextualInsightsReport] = []
    demo_items: list[DemoSignalsReport] = []
    combat_items: list[CombatSignalsReport] = []
    economy_items: list[EconomySignalsReport] = []
    steam_items: list[SteamPlayerContext] = []

    for b in bundles:
        if b is None:
            continue
        if b.insights is not None:
            insights_items.append(b.insights)
        if b.demo_signals is not None:
            demo_items.append(b.demo_signals)
        if b.combat_signals is not None:
            combat_items.append(b.combat_signals)
        if b.economy_signals is not None:
            economy_items.append(b.economy_signals)
        if b.steam_context is not None:
            steam_items.append(b.steam_context)

    if not any((insights_items, demo_items, combat_items, economy_items, steam_items)):
        return None

    notes: list[str] = []
    insights_summary = _aggregate_insights(insights_items, notes) if insights_items else None
    demo_summary = _aggregate_demo_signals(demo_items, notes) if demo_items else None
    combat_summary = _aggregate_combat_signals(combat_items, notes) if combat_items else None
    economy_summary = _aggregate_economy_signals(economy_items, notes) if economy_items else None
    steam_profiles = _deduplicate_steam_profiles(steam_items) if steam_items else []

    return AuxiliaryMultiMatchSummary(
        insights=insights_summary,
        demo_signals=demo_summary,
        combat_signals=combat_summary,
        economy_signals=economy_summary,
        steam_profiles=steam_profiles,
        insufficient_data_notes=notes,
    )


def summarize_diagnostics(
    reports: Sequence[DiagnosticReport | DiagnoseBundle],
    *,
    recurrence_min_matches: int = 2,
    deduplicate: bool = True,
    focus_steamid: str | None = None,
) -> MultiMatchSummary:
    """Consolida múltiplos DiagnosticReport ou DiagnoseBundle de forma determinística."""
    if recurrence_min_matches < 1:
        raise ValueError("recurrence_min_matches deve ser >= 1")

    unpacked = [_unpack_summary_item(item) for item in reports]
    if focus_steamid is not None:
        target_sid = focus_steamid.strip()
        unpacked = [
            (r, b) for r, b in unpacked if r.meta.focus_steamid == target_sid
        ]

    if not unpacked:
        raise ValueError("Nenhuma partida de diagnóstico restante após os filtros informados.")

    canonical_sorted = sorted(
        unpacked,
        key=lambda pair: (
            pair[0].meta.demo_sha256,
            pair[0].meta.focus_steamid,
            pair[0].meta.map,
            pair[0].meta.ruleset_version,
            pair[0].meta.source,
            _auxiliary_richness_key(pair[1]),
            pair[1].model_dump_json() if pair[1] is not None else pair[0].model_dump_json(),
        ),
    )

    selected: list[DiagnosticReport] = []
    selected_bundles: list[DiagnoseBundle | None] = []
    duplicates_skipped = 0
    seen_keys: set[tuple[str, str]] = set()

    for rep, bundle in canonical_sorted:
        key = (rep.meta.demo_sha256, rep.meta.focus_steamid)
        if deduplicate and key in seen_keys:
            duplicates_skipped += 1
            continue
        seen_keys.add(key)
        selected.append(rep)
        selected_bundles.append(bundle)

    rounds_total = 0
    rounds_valid = 0
    rounds_excluded = 0
    rounds_won = 0
    rounds_lost = 0
    kills = 0
    deaths = 0
    assists = 0
    opening_kills = 0
    opening_deaths = 0

    matches_digest: list[MatchDigestItem] = []
    rule_buckets: dict[str, dict[str, Any]] = {}

    for rep in selected:
        agg = rep.aggregations
        ct = agg.by_side["CT"]
        tr = agg.by_side["T"]

        m_played = ct.rounds_played + tr.rounds_played
        m_won = ct.rounds_won + tr.rounds_won
        m_lost = max(0, m_played - m_won)
        m_kills = ct.kills + tr.kills
        m_deaths = ct.deaths + tr.deaths
        m_assists = ct.assists + tr.assists
        m_opk = ct.opening_kills + tr.opening_kills
        m_opd = ct.opening_deaths + tr.opening_deaths

        rounds_total += agg.rounds_total
        rounds_valid += agg.rounds_valid
        rounds_excluded += agg.rounds_excluded
        rounds_won += m_won
        rounds_lost += m_lost
        kills += m_kills
        deaths += m_deaths
        assists += m_assists
        opening_kills += m_opk
        opening_deaths += m_opd

        findings_by_rule = {f.rule_id: f for f in rep.findings}
        triggered_sorted = sorted(findings_by_rule)

        matches_digest.append(
            MatchDigestItem(
                demo_sha256=rep.meta.demo_sha256,
                map=rep.meta.map,
                source=rep.meta.source,
                focus_steamid=rep.meta.focus_steamid,
                ruleset_version=rep.meta.ruleset_version,
                rounds_total=agg.rounds_total,
                rounds_valid=agg.rounds_valid,
                rounds_won=m_won,
                rounds_lost=m_lost,
                kills=m_kills,
                deaths=m_deaths,
                assists=m_assists,
                triggered_rules=triggered_sorted,
            )
        )

        for ev in rep.evaluations:
            bucket = rule_buckets.setdefault(
                ev.rule_id,
                {
                    "fundamental": ev.fundamental,
                    "title": ev.fundamental,
                    "matches_evaluated": 0,
                    "matches_sufficient": 0,
                    "matches_triggered": 0,
                    "matches_ok": 0,
                    "matches_insufficient": 0,
                    "total_hits": 0,
                    "total_eligible": 0,
                    "raw_rates": [],
                    "shrunk_rates": [],
                    "impacts": [],
                    "confidences": [],
                    "maps_triggered": set(),
                },
            )
            bucket["matches_evaluated"] += 1
            if ev.status == "insufficient_data":
                bucket["matches_insufficient"] += 1
            else:
                bucket["matches_sufficient"] += 1
                bucket["total_hits"] += ev.metric.hits
                bucket["total_eligible"] += ev.metric.eligible
                bucket["raw_rates"].append(ev.metric.raw_rate)
                bucket["shrunk_rates"].append(ev.metric.shrunk_rate)

            if ev.status == "triggered":
                bucket["matches_triggered"] += 1
                bucket["maps_triggered"].add(rep.meta.map)
                finding = findings_by_rule.get(ev.rule_id)
                if finding is not None:
                    bucket["title"] = finding.title
                    bucket["impacts"].append(finding.impact_score)
                    bucket["confidences"].append(finding.confidence)
            elif ev.status == "ok":
                bucket["matches_ok"] += 1

    rule_trends: list[RuleTrendSummary] = []
    recurrent_candidates: list[dict[str, Any]] = []

    for rule_id, b in rule_buckets.items():
        evaluated = b["matches_evaluated"]
        sufficient = b["matches_sufficient"]
        triggered = b["matches_triggered"]
        freq = round(triggered / evaluated, 4) if evaluated > 0 else 0.0
        pooled_rate = (
            round(b["total_hits"] / b["total_eligible"], 4)
            if b["total_eligible"] > 0
            else 0.0
        )
        mean_raw = (
            round(sum(b["raw_rates"]) / sufficient, 4) if sufficient > 0 else 0.0
        )
        mean_shrunk = (
            round(sum(b["shrunk_rates"]) / sufficient, 4) if sufficient > 0 else 0.0
        )
        mean_impact = (
            round(sum(b["impacts"]) / len(b["impacts"]), 4) if b["impacts"] else 0.0
        )
        mean_conf = (
            round(sum(b["confidences"]) / len(b["confidences"]), 4)
            if b["confidences"]
            else 0.0
        )
        is_recurrent = triggered >= recurrence_min_matches
        maps_triggered = sorted(b["maps_triggered"])

        trend = RuleTrendSummary(
            rule_id=rule_id,
            fundamental=b["fundamental"],
            matches_evaluated=evaluated,
            matches_sufficient=sufficient,
            matches_triggered=triggered,
            matches_ok=b["matches_ok"],
            matches_insufficient=b["matches_insufficient"],
            trigger_frequency=freq,
            total_hits=b["total_hits"],
            total_eligible=b["total_eligible"],
            pooled_raw_rate=pooled_rate,
            mean_raw_rate=mean_raw,
            mean_shrunk_rate=mean_shrunk,
            mean_impact_score=mean_impact,
            mean_confidence=mean_conf,
            is_recurrent=is_recurrent,
            maps_triggered=maps_triggered,
        )
        rule_trends.append(trend)

        if is_recurrent:
            recurrence_score = round(freq * mean_impact * mean_conf, 4)
            recurrent_candidates.append(
                {
                    "trend": trend,
                    "title": b["title"],
                    "recurrence_score": recurrence_score,
                }
            )

    rule_trends.sort(
        key=lambda t: (-t.matches_triggered, -t.trigger_frequency, -t.mean_impact_score, t.rule_id)
    )
    recurrent_candidates.sort(
        key=lambda c: (
            -c["trend"].matches_triggered,
            -c["recurrence_score"],
            -c["trend"].mean_impact_score,
            c["trend"].rule_id,
        )
    )

    recurrent_bottlenecks: list[RecurrentBottleneck] = []
    for idx, item in enumerate(recurrent_candidates, start=1):
        t: RuleTrendSummary = item["trend"]
        recurrent_bottlenecks.append(
            RecurrentBottleneck(
                rank=idx,
                rule_id=t.rule_id,
                fundamental=t.fundamental,
                title=item["title"],
                matches_triggered=t.matches_triggered,
                matches_evaluated=t.matches_evaluated,
                trigger_frequency=t.trigger_frequency,
                pooled_raw_rate=t.pooled_raw_rate,
                mean_impact_score=t.mean_impact_score,
                mean_confidence=t.mean_confidence,
                recurrence_score=item["recurrence_score"],
                maps_triggered=t.maps_triggered,
            )
        )

    matches_count = len(selected)
    total_played_sum = rounds_won + rounds_lost
    win_rate = round(rounds_won / total_played_sum, 4) if total_played_sum > 0 else 0.0
    kd_ratio = round(kills / deaths, 2) if deaths > 0 else float(kills)

    focus_steamids = sorted({r.meta.focus_steamid for r in selected})
    maps = sorted({r.meta.map for r in selected})
    ruleset_versions = sorted({r.meta.ruleset_version for r in selected})

    if recurrent_bottlenecks:
        status_note = (
            f"{len(recurrent_bottlenecks)} gargalo(s) recorrente(s) identificado(s) "
            f"(>= {recurrence_min_matches} partidas) em {matches_count} partida(s) consolidada(s)."
        )
    else:
        status_note = (
            f"Nenhum gargalo recorrente (>= {recurrence_min_matches} partidas) detectado "
            f"nas {matches_count} partida(s) consolidada(s)."
        )
    if len(focus_steamids) > 1:
        status_note += (
            f" Aviso: {len(focus_steamids)} focus_steamid distintos consolidados; "
            "use --focus-steamid para isolar um único jogador."
        )

    auxiliary_signals = _aggregate_auxiliary_signals(selected_bundles)

    return MultiMatchSummary(
        summary_schema_version=SUMMARY_SCHEMA_VERSION,
        meta=MultiMatchSummaryMeta(
            focus_steamids=focus_steamids,
            maps=maps,
            ruleset_versions=ruleset_versions,
            recurrence_min_matches=recurrence_min_matches,
            duplicates_skipped=duplicates_skipped,
        ),
        totals=MultiMatchTotals(
            matches_total=matches_count,
            rounds_total=rounds_total,
            rounds_valid=rounds_valid,
            rounds_excluded=rounds_excluded,
            rounds_won=rounds_won,
            rounds_lost=rounds_lost,
            win_rate=win_rate,
            kills=kills,
            deaths=deaths,
            assists=assists,
            kd_ratio=kd_ratio,
            opening_kills=opening_kills,
            opening_deaths=opening_deaths,
        ),
        matches=matches_digest,
        rule_trends=rule_trends,
        recurrent_bottlenecks=recurrent_bottlenecks,
        auxiliary_signals=auxiliary_signals,
        status_note=status_note,
    )


def _format_auxiliary_summary_lines(aux: AuxiliaryMultiMatchSummary) -> list[str]:
    lines: list[str] = ["", "=== Consolidação de Sinais Auxiliares ==="]

    if aux.insights is not None:
        ins = aux.insights
        side_lbl = _AUX_STATUS_LABELS[ins.side_status]
        stronger = f" | Lado mais forte: {ins.stronger_side}" if ins.stronger_side else ""
        lines.append(
            f"- Contexto ({ins.matches_with_data} partida(s)) [{side_lbl}]: "
            f"CT {ins.ct_rounds_valid} rds (WR {ins.ct_win_rate:.1%}, KD {ins.ct_kd:.2f}, OD {ins.ct_opening_diff:+d}) | "
            f"T {ins.t_rounds_valid} rds (WR {ins.t_win_rate:.1%}, KD {ins.t_kd:.2f}, OD {ins.t_opening_diff:+d}){stronger}"
        )
        if ins.post_pistol_eligible_pairs > 0:
            conv_str = (
                f"{ins.post_pistol_conversions}/{ins.post_pistol_wins} ({ins.post_pistol_conversion_rate:.1%})"
                if ins.post_pistol_conversion_rate is not None
                else "N/A (0 pistois vencidos)"
            )
            lines.append(
                f"  Pós-Pistol (R2/R14): {ins.post_pistol_eligible_pairs} par(es) | "
                f"Conversão: {conv_str} | Upsets após derrota: {ins.post_pistol_upsets}/{ins.post_pistol_losses}"
            )
        if ins.economy_bands:
            band_parts = [
                f"{_ECONOMY_LABELS[b.bucket]} {b.rounds}rds WR {b.win_rate:.0%} KD {b.kd_ratio:.2f}"
                + ("" if b.sufficient_sample else " [baixa]")
                for b in ins.economy_bands
            ]
            lines.append("  Faixas econômicas: " + " | ".join(band_parts))
        if ins.recurring_hotspots:
            hs_parts = [
                f"{h.map}:{h.name} ({h.kind}, {h.total_occurrences}x em {h.matches_present}p)"
                for h in ins.recurring_hotspots
            ]
            lines.append("  Hotspots recorrentes: " + "; ".join(hs_parts))

    if aux.demo_signals is not None:
        ds = aux.demo_signals
        u_lbl = _AUX_STATUS_LABELS[ds.utility_status]
        r_lbl = _AUX_STATUS_LABELS[ds.reload_status]
        lines.append(
            f"- Sinais da Demo ({ds.matches_with_data} partida(s)): "
            f"Utilitárias na morte [{u_lbl}] {ds.pooled_deaths_with_utility}/{ds.pooled_eligible_deaths} "
            f"({ds.pooled_death_with_utility_rate:.1%}, {ds.total_utilities_lost} perdidas: "
            f"F={ds.by_type.flash} S={ds.by_type.smoke} M={ds.by_type.molotov} HE={ds.by_type.he}) | "
            f"Recarga [{r_lbl}] {ds.pooled_deaths_during_reload}/{ds.pooled_eligible_reloads} "
            f"({ds.pooled_reload_death_rate:.1%})"
        )

    if aux.combat_signals is not None:
        cs = aux.combat_signals
        adr_lbl = _AUX_STATUS_LABELS[cs.adr_status]
        hg_lbl = _AUX_STATUS_LABELS[cs.hitgroup_status]
        dist_lbl = _AUX_STATUS_LABELS[cs.distance_status]
        lines.append(
            f"- Combate ({cs.matches_with_data} partida(s)): "
            f"ADR [{adr_lbl}] {cs.pooled_adr:.1f} causado vs {cs.pooled_adr_taken:.1f} sofrido "
            f"(saldo {cs.pooled_damage_diff_per_round:+.1f}/rd em {cs.pooled_rounds_valid} rds, "
            f"fogo amigo {cs.total_team_damage_dealt}) | "
            f"Hitgroups [{hg_lbl}] Head {cs.pooled_head_hit_rate:.1%} / Pernas {cs.pooled_legs_hit_rate:.1%} "
            f"({cs.pooled_directed_hits} hits)"
        )
        if cs.distance_buckets:
            dist_parts = [
                f"{b.label}: {b.hits}hits/{b.hit_share:.0%} (HS {b.head_hit_rate:.0%}"
                + ("" if b.sufficient_sample else ", baixa")
                + ")"
                for b in cs.distance_buckets
            ]
            lines.append(f"  Distância [{dist_lbl}] ({cs.pooled_hits_with_distance} hits): " + " | ".join(dist_parts))

    if aux.economy_signals is not None:
        es = aux.economy_signals
        ec_lbl = _AUX_STATUS_LABELS[es.economy_status]
        kit_lbl = _AUX_STATUS_LABELS[es.kit_status]
        lines.append(
            f"- Economia & Kit CT ({es.matches_with_data} partida(s)): "
            f"Desalinhamentos [{ec_lbl}] {es.pooled_misaligned_rounds}/{es.pooled_eligible_rounds} "
            f"({es.pooled_misaligned_rate:.1%}; solo_force={es.solo_force_total}, "
            f"underbuy={es.underbuy_with_cash_total}, unspent_half={es.unspent_half_end_total}) | "
            f"Média caixa/gasto/equip: ${es.weighted_avg_balance:.0f}/${es.weighted_avg_spent:.0f}/${es.weighted_avg_equip:.0f}"
        )
        lines.append(
            f"  Kit CT [{kit_lbl}]: posse {es.pooled_focus_kit_rounds}/{es.pooled_ct_kit_eligible_rounds} "
            f"({es.pooled_focus_kit_rate:.1%}) | Rounds sem kit no time: {es.pooled_zero_team_kit_rounds} | "
            f"Defuses s/ kit (foco/time): {es.pooled_focus_defuse_without_kit}/{es.pooled_team_defuse_without_kit}"
        )

    if aux.steam_profiles:
        steam_parts: list[str] = []
        for sp in aux.steam_profiles:
            name_txt = sp.persona_name or sp.steamid
            hrs_txt = (
                f"{sp.playtime_forever_hours:.1f}h"
                if sp.playtime_forever_hours is not None
                else "horas N/D"
            )
            st_lbl = _STEAM_STATUS_LABELS[sp.status]
            steam_parts.append(f"{name_txt} ({sp.steamid}) [{st_lbl}, {hrs_txt}]")
        lines.append("- Perfis Steam: " + "; ".join(steam_parts))

    if aux.insufficient_data_notes:
        lines.append("- Notas de amostra auxiliar:")
        for note in aux.insufficient_data_notes:
            lines.append(f"  * {note}")

    return lines


def format_multi_match_summary(summary: MultiMatchSummary) -> str:
    """Formata o MultiMatchSummary em saída tabular alinhada para terminal."""
    t = summary.totals
    m = summary.meta
    focus_label = ", ".join(m.focus_steamids)
    maps_label = ", ".join(m.maps)

    lines: list[str] = [
        f"Resumo Multi-Partida CS2 | Partidas: {t.matches_total} | Mapas: {maps_label} | Duplicatas ignoradas: {m.duplicates_skipped}",
        f"Jogador(es) foco: {focus_label} | Ruleset: {', '.join(m.ruleset_versions)}",
        (
            f"Totais: Rounds válidos {t.rounds_valid}/{t.rounds_total} | "
            f"Placar {t.rounds_won}V-{t.rounds_lost}D ({t.win_rate:.1%}) | "
            f"K/D/A {t.kills}/{t.deaths}/{t.assists} (KD {t.kd_ratio:.2f}) | "
            f"Aberturas {t.opening_kills}K/{t.opening_deaths}D"
        ),
        f"Status: {summary.status_note}",
        "",
        "=== Gargalos Recorrentes ===",
    ]

    if not summary.recurrent_bottlenecks:
        lines.append("Nenhum gargalo recorrente confirmado para o critério mínimo.")
    else:
        rec_header = (
            f"{'#':<3} {'Regra':<13} {'Partidas':>8} {'Freq':>6} {'TaxaAgr':>8} "
            f"{'ImpMéd':>7} {'ConfMéd':>7} {'Mapas'}"
        )
        lines.append(rec_header)
        lines.append("-" * len(rec_header))
        for rb in summary.recurrent_bottlenecks:
            parts_str = f"{rb.matches_triggered}/{rb.matches_evaluated}"
            lines.append(
                f"{rb.rank:<3} {rb.rule_id:<13} {parts_str:>8} {rb.trigger_frequency:>5.0%} "
                f"{rb.pooled_raw_rate:>7.1%} {rb.mean_impact_score:>7.4f} {rb.mean_confidence:>7.2f} "
                f"{', '.join(rb.maps_triggered)}"
            )

    trend_header = (
        f"{'Regra':<13} {'Fundamento':<19} {'Disp':>5} {'Ok':>4} {'Insuf':>5} "
        f"{'Freq':>6} {'Amostra':>10} {'TaxaAgr':>8} {'TaxaMéd':>8} {'Rec'}"
    )
    lines.extend(["", "=== Frequência e Taxas por Regra ===", trend_header, "-" * len(trend_header)])
    for tr in summary.rule_trends:
        sample_str = f"{tr.total_hits}/{tr.total_eligible}"
        rec_str = "Sim" if tr.is_recurrent else "Não"
        lines.append(
            f"{tr.rule_id:<13} {tr.fundamental:<19} {tr.matches_triggered:>5} {tr.matches_ok:>4} "
            f"{tr.matches_insufficient:>5} {tr.trigger_frequency:>5.0%} {sample_str:>10} "
            f"{tr.pooled_raw_rate:>7.1%} {tr.mean_raw_rate:>7.1%} {rec_str}"
        )

    match_header = (
        f"{'Mapa':<12} {'Jogador':<19} {'Vál/Tot':>7} {'Placar':>8} {'K/D/A':>11} {'Gargalos Disparados'}"
    )
    lines.extend(["", "=== Partidas Consolidadas ===", match_header, "-" * len(match_header)])
    for item in summary.matches:
        val_tot = f"{item.rounds_valid}/{item.rounds_total}"
        score = f"{item.rounds_won}V-{item.rounds_lost}D"
        kda = f"{item.kills}/{item.deaths}/{item.assists}"
        trig = ", ".join(item.triggered_rules) if item.triggered_rules else "-"
        lines.append(
            f"{item.map:<12} {item.focus_steamid:<19} {val_tot:>7} {score:>8} {kda:>11} {trig}"
        )

    if summary.auxiliary_signals is not None:
        lines.extend(_format_auxiliary_summary_lines(summary.auxiliary_signals))

    return "\n".join(lines)


def export_summary_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de MultiMatchSummary."""
    return MultiMatchSummary.model_json_schema()
