"""Camada de Leitura Contextual: assimetria por lado, economia/pós-pistol e hotspots."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from cs2_agent.context import MatchContext, build_match_context
from cs2_agent.diagnostic_schema import DiagnosticReport, EvidenceItem, RoundType
from cs2_agent.observations import (
    DeathTradeObs,
    ObservationBundle,
    extract_observations,
)
from cs2_agent.schema import MatchPayload, Side, SourceType, StrictModel

INSIGHTS_SCHEMA_VERSION = "1.0.0"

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
_POST_PISTOL_OUTCOME_LABELS: dict[str, str] = {
    "converted": "convertido",
    "failed_conversion": "falha na conversão",
    "force_upset": "force vencido",
    "expected_loss": "derrota esperada",
}
_UNKNOWN_ZONES: frozenset[str] = frozenset({"", "unknown", "none", "n/a", "-"})
_HIGHLIGHT_CATEGORY_PRIORITY: dict[str, int] = {
    "side_asymmetry": 0,
    "post_pistol": 1,
    "economy": 2,
    "zone_hotspot": 3,
}


class InsightsConfig(StrictModel):
    """Parâmetros conservadores da camada de leitura contextual."""

    min_rounds_per_side: int = Field(default=6, ge=1)
    side_wr_asymmetry_threshold: float = Field(default=0.20, ge=0.0, le=1.0)
    side_kd_asymmetry_threshold: float = Field(default=0.45, ge=0.0)
    min_economy_rounds: int = Field(default=3, ge=1)
    min_zone_samples: int = Field(default=3, ge=1)
    max_hotspots: int = Field(default=5, ge=1)
    max_highlights: int = Field(default=5, ge=1)
    max_evidence_per_hotspot: int = Field(default=5, ge=1)


class InsightsMeta(StrictModel):
    """Metadados de rastreabilidade da leitura contextual."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    focus_steamid: str = Field(min_length=1)
    ruleset_version: str = Field(min_length=1)


class SideMetrics(StrictModel):
    """Métricas consolidadas do jogador foco em um lado (CT ou T)."""

    side: Side
    rounds_valid: int = Field(ge=0)
    rounds_won: int = Field(ge=0)
    rounds_lost: int = Field(ge=0)
    win_rate: float = Field(ge=0.0, le=1.0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)
    kd_ratio: float = Field(ge=0.0)
    opening_kills: int = Field(ge=0)
    opening_deaths: int = Field(ge=0)
    opening_diff: int


class SideAsymmetrySummary(StrictModel):
    """Comparação contextual entre os lados CT e T com portão de amostra mínima."""

    ct: SideMetrics
    t: SideMetrics
    sufficient_sample: bool
    min_rounds_per_side: int = Field(ge=1)
    delta_win_rate: float
    delta_kd: float
    stronger_side: Side | None = None
    notable_asymmetry: bool
    note: str = Field(min_length=1)


class EconomyBandInsight(StrictModel):
    """Leitura contextual por faixa econômica."""

    bucket: RoundType
    rounds: int = Field(ge=0)
    wins: int = Field(ge=0)
    losses: int = Field(ge=0)
    win_rate: float = Field(ge=0.0, le=1.0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)
    kd_ratio: float = Field(ge=0.0)
    sufficient_sample: bool


PostPistolOutcome = Literal[
    "converted",
    "failed_conversion",
    "force_upset",
    "expected_loss",
]


class PostPistolRoundItem(StrictModel):
    """Desfecho contextual de um par pistol -> round seguinte (R1->R2 ou R13->R14)."""

    pistol_round: Literal[1, 13]
    followup_round: Literal[2, 14]
    focus_side: Side
    pistol_won: bool
    followup_won: bool
    followup_round_type: RoundType
    outcome_label: PostPistolOutcome


class PostPistolConversionSummary(StrictModel):
    """Consolidado da conversão pós-pistol nos rounds 2 e 14."""

    eligible_pairs: int = Field(ge=0)
    pistol_wins: int = Field(ge=0)
    conversions: int = Field(ge=0)
    conversion_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    pistol_losses: int = Field(ge=0)
    upsets: int = Field(ge=0)
    details: list[PostPistolRoundItem]
    note: str = Field(min_length=1)


class EconomyProfileSummary(StrictModel):
    """Perfil econômico combinado com conversão pós-pistol."""

    bands: list[EconomyBandInsight]
    post_pistol_conversion: PostPistolConversionSummary


class ZoneHotspot(StrictModel):
    """Concentração recorrente de eventos/falhas em zona de mapa ou bombsite."""

    kind: Literal["place", "site"]
    name: str = Field(min_length=1)
    occurrences: int = Field(ge=1)
    share_of_total: float = Field(ge=0.0, le=1.0)
    deaths: int = Field(ge=0)
    untraded_deaths: int = Field(ge=0)
    opening_losses: int = Field(ge=0)
    site_plants: int = Field(ge=0)
    site_focus_wins: int = Field(ge=0)
    site_focus_losses: int = Field(ge=0)
    evidence: list[EvidenceItem] = Field(min_length=1)


class ContextualHighlight(StrictModel):
    """Destaque contextual aprovado por filtros conservadores de amostra."""

    category: Literal["side_asymmetry", "economy", "post_pistol", "zone_hotspot"]
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    sample_size: int = Field(ge=1)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ContextualInsightsReport(StrictModel):
    """Contrato JSON estrito da camada de leitura contextual."""

    insights_schema_version: Literal["1.0.0"] = INSIGHTS_SCHEMA_VERSION
    meta: InsightsMeta
    side_asymmetry: SideAsymmetrySummary
    economy_profile: EconomyProfileSummary
    zone_hotspots: list[ZoneHotspot]
    highlights: list[ContextualHighlight]
    insufficient_data_notes: list[str]


def _compute_kd(kills: int, deaths: int) -> float:
    if deaths <= 0:
        return float(kills) if kills > 0 else 0.0
    return round(kills / deaths, 2)


def _build_side_metrics(side: Side, report: DiagnosticReport) -> SideMetrics:
    s = report.aggregations.by_side[side]
    losses = max(0, s.rounds_played - s.rounds_won)
    win_rate = round(s.rounds_won / s.rounds_played, 4) if s.rounds_played > 0 else 0.0
    return SideMetrics(
        side=side,
        rounds_valid=s.rounds_valid,
        rounds_won=s.rounds_won,
        rounds_lost=losses,
        win_rate=win_rate,
        kills=s.kills,
        deaths=s.deaths,
        kd_ratio=_compute_kd(s.kills, s.deaths),
        opening_kills=s.opening_kills,
        opening_deaths=s.opening_deaths,
        opening_diff=s.opening_kills - s.opening_deaths,
    )


def _build_side_asymmetry(
    report: DiagnosticReport,
    cfg: InsightsConfig,
    insufficient_notes: list[str],
) -> SideAsymmetrySummary:
    ct = _build_side_metrics("CT", report)
    t = _build_side_metrics("T", report)
    sufficient = (
        ct.rounds_valid >= cfg.min_rounds_per_side
        and t.rounds_valid >= cfg.min_rounds_per_side
    )
    delta_wr = round(ct.win_rate - t.win_rate, 4)
    delta_kd = round(ct.kd_ratio - t.kd_ratio, 2)

    if not sufficient:
        insufficient_notes.append(
            f"Assimetria CT vs T omitida dos destaques: amostra por lado ({ct.rounds_valid} CT, "
            f"{t.rounds_valid} T) abaixo do mínimo de {cfg.min_rounds_per_side} rounds válidos por lado."
        )
        return SideAsymmetrySummary(
            ct=ct,
            t=t,
            sufficient_sample=False,
            min_rounds_per_side=cfg.min_rounds_per_side,
            delta_win_rate=delta_wr,
            delta_kd=delta_kd,
            stronger_side=None,
            notable_asymmetry=False,
            note=(
                f"Amostra insuficiente para comparar CT vs T com segurança "
                f"({ct.rounds_valid} CT / {t.rounds_valid} T; mínimo {cfg.min_rounds_per_side} por lado)."
            ),
        )

    notable = (
        abs(delta_wr) >= cfg.side_wr_asymmetry_threshold
        or abs(delta_kd) >= cfg.side_kd_asymmetry_threshold
    )
    stronger: Side | None = None
    if notable:
        if delta_wr > 0 or (delta_wr == 0 and delta_kd > 0):
            stronger = "CT"
        elif delta_wr < 0 or (delta_wr == 0 and delta_kd < 0):
            stronger = "T"

    if notable and stronger is not None:
        weaker: Side = "T" if stronger == "CT" else "CT"
        stronger_m = ct if stronger == "CT" else t
        weaker_m = t if stronger == "CT" else ct
        note = (
            f"Assimetria relevante a favor do lado {stronger} "
            f"({stronger_m.win_rate:.0%} WR / {stronger_m.kd_ratio:.2f} K/D vs "
            f"{weaker_m.win_rate:.0%} WR / {weaker_m.kd_ratio:.2f} K/D no lado {weaker})."
        )
    else:
        note = (
            f"Desempenho equilibrado entre lados "
            f"(CT {ct.win_rate:.0%} WR / {ct.kd_ratio:.2f} K/D vs "
            f"T {t.win_rate:.0%} WR / {t.kd_ratio:.2f} K/D)."
        )

    return SideAsymmetrySummary(
        ct=ct,
        t=t,
        sufficient_sample=True,
        min_rounds_per_side=cfg.min_rounds_per_side,
        delta_win_rate=delta_wr,
        delta_kd=delta_kd,
        stronger_side=stronger,
        notable_asymmetry=notable,
        note=note,
    )


def _build_economy_profile(
    ctx: MatchContext,
    report: DiagnosticReport,
    cfg: InsightsConfig,
    insufficient_notes: list[str],
) -> EconomyProfileSummary:
    by_bucket = {item.bucket: item for item in report.aggregations.by_economy}
    bands: list[EconomyBandInsight] = []
    for bucket in _ECONOMY_BUCKET_ORDER:
        item = by_bucket.get(bucket)
        if item is None:
            continue
        losses = max(0, item.rounds - item.wins)
        win_rate = round(item.wins / item.rounds, 4) if item.rounds > 0 else 0.0
        bands.append(
            EconomyBandInsight(
                bucket=bucket,
                rounds=item.rounds,
                wins=item.wins,
                losses=losses,
                win_rate=win_rate,
                kills=item.kills,
                deaths=item.deaths,
                kd_ratio=_compute_kd(item.kills, item.deaths),
                sufficient_sample=item.rounds >= cfg.min_economy_rounds,
            )
        )

    details: list[PostPistolRoundItem] = []
    pistol_wins = 0
    conversions = 0
    pistol_losses = 0
    upsets = 0

    for pistol_r, followup_r in ((1, 2), (13, 14)):
        r_pistol = ctx.rounds.get(pistol_r)
        r_followup = ctx.rounds.get(followup_r)
        if r_pistol is None or r_followup is None:
            continue
        if (not r_pistol.is_valid) or (not r_followup.is_valid):
            continue
        if r_pistol.focus_side != r_followup.focus_side:
            continue

        p_won = r_pistol.focus_won
        f_won = r_followup.focus_won
        if p_won and f_won:
            label: PostPistolOutcome = "converted"
            pistol_wins += 1
            conversions += 1
        elif p_won and not f_won:
            label = "failed_conversion"
            pistol_wins += 1
        elif (not p_won) and f_won:
            label = "force_upset"
            pistol_losses += 1
            upsets += 1
        else:
            label = "expected_loss"
            pistol_losses += 1

        details.append(
            PostPistolRoundItem(
                pistol_round=pistol_r,  # type: ignore[arg-type]
                followup_round=followup_r,  # type: ignore[arg-type]
                focus_side=r_followup.focus_side,
                pistol_won=p_won,
                followup_won=f_won,
                followup_round_type=r_followup.focus_round_type,
                outcome_label=label,
            )
        )

    eligible_pairs = len(details)
    conversion_rate = round(conversions / pistol_wins, 4) if pistol_wins > 0 else None

    if eligible_pairs == 0:
        note = "Nenhum par pós-pistol válido (R1->R2 ou R13->R14) disponível na partida."
        insufficient_notes.append(note)
    elif pistol_wins > 0 and upsets > 0:
        note = (
            f"Conversão pós-pistol: {conversions}/{pistol_wins} após vitória ({conversion_rate:.0%}); "
            f"{upsets}/{pistol_losses} resposta(s) após derrota no pistol."
        )
    elif pistol_wins > 0:
        note = f"Conversão pós-pistol: {conversions}/{pistol_wins} após vitória ({conversion_rate:.0%})."
    else:
        note = (
            f"Nenhum pistol vencido ({eligible_pairs} pares avaliados); "
            f"{upsets}/{pistol_losses} resposta(s) vencendo o round seguinte."
        )

    return EconomyProfileSummary(
        bands=bands,
        post_pistol_conversion=PostPistolConversionSummary(
            eligible_pairs=eligible_pairs,
            pistol_wins=pistol_wins,
            conversions=conversions,
            conversion_rate=conversion_rate,
            pistol_losses=pistol_losses,
            upsets=upsets,
            details=details,
            note=note,
        ),
    )


def _build_zone_hotspots(
    payload: MatchPayload,
    ctx: MatchContext,
    obs: ObservationBundle,
    cfg: InsightsConfig,
    insufficient_notes: list[str],
) -> list[ZoneHotspot]:
    focus_sid = payload.meta.focus_steamid
    trade_by_death: dict[tuple[int, int], DeathTradeObs] = {
        (d.round, d.tick): d for d in obs.death_trades
    }
    opening_loss_keys: set[tuple[int, int]] = {
        (o.round, o.tick) for o in obs.opening_duels if o.eligible and (not o.won)
    }

    place_acc: dict[str, dict[str, Any]] = {}
    total_valid_named_deaths = 0
    unknown_place_deaths = 0

    for kctx in ctx.kills:
        if kctx.is_post_round or (not kctx.round_ctx.is_valid):
            continue
        kill = kctx.kill
        if kill.vic != focus_sid:
            continue

        zone = (kill.vic_zone or "").strip()
        if zone.lower() in _UNKNOWN_ZONES:
            unknown_place_deaths += 1
            continue

        total_valid_named_deaths += 1
        bucket = place_acc.setdefault(
            zone,
            {
                "deaths": 0,
                "untraded": 0,
                "opening_losses": 0,
                "events": [],
            },
        )
        bucket["deaths"] += 1

        trade_obs = trade_by_death.get((kill.r, kill.t))
        is_untraded = bool(trade_obs is not None and trade_obs.eligible and (not trade_obs.traded))
        is_opening_loss = (kill.r, kill.t) in opening_loss_keys
        if is_untraded:
            bucket["untraded"] += 1
        if is_opening_loss:
            bucket["opening_losses"] += 1

        tags: list[str] = []
        if is_opening_loss:
            tags.append("abertura perdida")
        if is_untraded:
            tags.append("sem troca")
        tag_suffix = f" [{', '.join(tags)}]" if tags else ""
        priority_rank = 0 if (is_opening_loss or is_untraded) else 1

        bucket["events"].append(
            (
                priority_rank,
                kill.r,
                kill.t,
                EvidenceItem(
                    round=kill.r,
                    tick=kill.t,
                    context=(
                        f"Morte em {zone} ({kctx.round_ctx.focus_side}, "
                        f"arma={kill.wpn}){tag_suffix}"
                    ),
                    wp_swing=kctx.wp_swing,
                ),
            )
        )

    place_hotspots: list[ZoneHotspot] = []
    for zone, data in place_acc.items():
        deaths = data["deaths"]
        if deaths < cfg.min_zone_samples:
            continue
        events_sorted = sorted(data["events"], key=lambda item: (item[0], item[1], item[2]))
        evidence = [item[3] for item in events_sorted[: cfg.max_evidence_per_hotspot]]
        share = round(deaths / total_valid_named_deaths, 4) if total_valid_named_deaths > 0 else 0.0
        place_hotspots.append(
            ZoneHotspot(
                kind="place",
                name=zone,
                occurrences=deaths,
                share_of_total=share,
                deaths=deaths,
                untraded_deaths=data["untraded"],
                opening_losses=data["opening_losses"],
                site_plants=0,
                site_focus_wins=0,
                site_focus_losses=0,
                evidence=evidence,
            )
        )

    site_acc: dict[str, dict[str, Any]] = {}
    total_valid_plants = 0
    for rnd_n in sorted(ctx.rounds):
        rnd_ctx = ctx.rounds[rnd_n]
        if not rnd_ctx.is_valid:
            continue
        bomb = rnd_ctx.round_info.bomb
        if bomb.plant_tick is None or bomb.site not in ("A", "B"):
            continue
        total_valid_plants += 1
        site_name = bomb.site
        bucket = site_acc.setdefault(
            site_name,
            {
                "plants": 0,
                "wins": 0,
                "losses": 0,
                "evidence": [],
            },
        )
        bucket["plants"] += 1
        if rnd_ctx.focus_won:
            bucket["wins"] += 1
            outcome_txt = "vitória"
        else:
            bucket["losses"] += 1
            outcome_txt = "derrota"
        bucket["evidence"].append(
            EvidenceItem(
                round=rnd_n,
                tick=bomb.plant_tick,
                context=f"Plant no site {site_name} ({rnd_ctx.focus_side}: {outcome_txt})",
                wp_swing=None,
            )
        )

    site_hotspots: list[ZoneHotspot] = []
    for site_name, data in site_acc.items():
        plants = data["plants"]
        if plants < cfg.min_zone_samples:
            continue
        share = round(plants / total_valid_plants, 4) if total_valid_plants > 0 else 0.0
        site_hotspots.append(
            ZoneHotspot(
                kind="site",
                name=site_name,
                occurrences=plants,
                share_of_total=share,
                deaths=0,
                untraded_deaths=0,
                opening_losses=0,
                site_plants=plants,
                site_focus_wins=data["wins"],
                site_focus_losses=data["losses"],
                evidence=data["evidence"][: cfg.max_evidence_per_hotspot],
            )
        )

    if not place_hotspots:
        extra_unknown = (
            f" ({unknown_place_deaths} morte(s) sem zona identificada ignorada(s))"
            if unknown_place_deaths > 0
            else ""
        )
        insufficient_notes.append(
            f"Nenhuma região (place) atingiu o mínimo de {cfg.min_zone_samples} ocorrências válidas{extra_unknown}."
        )
    if not site_hotspots:
        insufficient_notes.append(
            f"Nenhum bombsite (A/B) atingiu o mínimo de {cfg.min_zone_samples} plants válidos na partida."
        )

    combined = place_hotspots + site_hotspots
    combined.sort(key=lambda h: (-h.occurrences, -h.untraded_deaths, h.kind, h.name))
    return combined[: cfg.max_hotspots]


def _build_highlights(
    ctx: MatchContext,
    side_asymmetry: SideAsymmetrySummary,
    economy_profile: EconomyProfileSummary,
    zone_hotspots: list[ZoneHotspot],
    cfg: InsightsConfig,
) -> list[ContextualHighlight]:
    highlights: list[ContextualHighlight] = []

    if side_asymmetry.notable_asymmetry and side_asymmetry.stronger_side is not None:
        sample_sides = side_asymmetry.ct.rounds_valid + side_asymmetry.t.rounds_valid
        highlights.append(
            ContextualHighlight(
                category="side_asymmetry",
                title=f"Desempenho superior no lado {side_asymmetry.stronger_side}",
                summary=side_asymmetry.note,
                sample_size=max(1, sample_sides),
                evidence=[],
            )
        )

    pp = economy_profile.post_pistol_conversion
    if pp.eligible_pairs > 0:
        pp_evidence = [
            EvidenceItem(
                round=item.followup_round,
                tick=ctx.rounds[item.followup_round].round_info.freeze_end,
                context=(
                    f"R{item.pistol_round}->R{item.followup_round} ({item.focus_side}, "
                    f"{_ECONOMY_LABELS.get(item.followup_round_type, item.followup_round_type)}): "
                    f"{_POST_PISTOL_OUTCOME_LABELS[item.outcome_label]}"
                ),
                wp_swing=None,
            )
            for item in pp.details
        ]
        failed_conversions = pp.pistol_wins - pp.conversions
        if failed_conversions > 0:
            highlights.append(
                ContextualHighlight(
                    category="post_pistol",
                    title="Falha na conversão pós-pistol",
                    summary=pp.note,
                    sample_size=pp.eligible_pairs,
                    evidence=pp_evidence,
                )
            )
        elif pp.upsets > 0:
            highlights.append(
                ContextualHighlight(
                    category="post_pistol",
                    title="Boa resposta econômica pós-pistol perdido",
                    summary=pp.note,
                    sample_size=pp.eligible_pairs,
                    evidence=pp_evidence,
                )
            )
        elif pp.pistol_wins >= 2 and pp.conversions == pp.pistol_wins:
            highlights.append(
                ContextualHighlight(
                    category="post_pistol",
                    title="Conversão perfeita nos rounds pós-pistol",
                    summary=pp.note,
                    sample_size=pp.eligible_pairs,
                    evidence=pp_evidence,
                )
            )

    for band in economy_profile.bands:
        if not band.sufficient_sample:
            continue
        label = _ECONOMY_LABELS[band.bucket]
        if band.bucket in ("full_buy", "force", "eco") and band.win_rate <= 0.30:
            highlights.append(
                ContextualHighlight(
                    category="economy",
                    title=f"Baixo aproveitamento em {label}",
                    summary=(
                        f"Em {band.rounds} rounds de {label}, a equipe venceu {band.wins} "
                        f"({band.win_rate:.0%} WR) e o jogador foco teve {band.kd_ratio:.2f} K/D."
                    ),
                    sample_size=band.rounds,
                    evidence=[],
                )
            )
        elif band.bucket == "force" and band.win_rate >= 0.75:
            highlights.append(
                ContextualHighlight(
                    category="economy",
                    title="Alta conversão em rounds Force",
                    summary=(
                        f"Em {band.rounds} rounds de Force, a equipe converteu {band.wins} "
                        f"({band.win_rate:.0%} WR, {band.kd_ratio:.2f} K/D)."
                    ),
                    sample_size=band.rounds,
                    evidence=[],
                )
            )

    for hotspot in zone_hotspots:
        if hotspot.kind == "place":
            details_parts = [f"{hotspot.deaths} mortes ({hotspot.share_of_total:.0%} das mortes válidas)"]
            if hotspot.untraded_deaths > 0:
                details_parts.append(f"{hotspot.untraded_deaths} sem troca")
            if hotspot.opening_losses > 0:
                details_parts.append(f"{hotspot.opening_losses} aberturas perdidas")
            highlights.append(
                ContextualHighlight(
                    category="zone_hotspot",
                    title=f"Concentração de mortes em {hotspot.name}",
                    summary=f"Região {hotspot.name}: {', '.join(details_parts)}.",
                    sample_size=hotspot.occurrences,
                    evidence=hotspot.evidence[:3],
                )
            )
        else:
            if hotspot.site_focus_losses > hotspot.site_focus_wins or hotspot.share_of_total >= 0.65:
                highlights.append(
                    ContextualHighlight(
                        category="zone_hotspot",
                        title=f"Foco recorrente no Bombsite {hotspot.name}",
                        summary=(
                            f"Site {hotspot.name} recebeu {hotspot.site_plants} plants válidos "
                            f"({hotspot.share_of_total:.0%}): {hotspot.site_focus_wins}V-"
                            f"{hotspot.site_focus_losses}D para o lado do foco."
                        ),
                        sample_size=hotspot.occurrences,
                        evidence=hotspot.evidence[:3],
                    )
                )

    highlights.sort(
        key=lambda h: (
            _HIGHLIGHT_CATEGORY_PRIORITY.get(h.category, 99),
            -h.sample_size,
            h.title,
        )
    )
    return highlights[: cfg.max_highlights]


def build_contextual_insights(
    payload: MatchPayload,
    report: DiagnosticReport,
    *,
    config: InsightsConfig | None = None,
) -> ContextualInsightsReport:
    """Executa a análise contextual pura e determinística sobre MatchPayload + DiagnosticReport."""
    cfg = config or InsightsConfig()
    ctx = build_match_context(payload)
    obs = extract_observations(payload, ctx)
    insufficient_notes: list[str] = []

    side_asymmetry = _build_side_asymmetry(report, cfg, insufficient_notes)
    economy_profile = _build_economy_profile(ctx, report, cfg, insufficient_notes)
    zone_hotspots = _build_zone_hotspots(payload, ctx, obs, cfg, insufficient_notes)
    highlights = _build_highlights(
        ctx=ctx,
        side_asymmetry=side_asymmetry,
        economy_profile=economy_profile,
        zone_hotspots=zone_hotspots,
        cfg=cfg,
    )

    return ContextualInsightsReport(
        insights_schema_version=INSIGHTS_SCHEMA_VERSION,
        meta=InsightsMeta(
            demo_sha256=report.meta.demo_sha256,
            map=report.meta.map,
            source=report.meta.source,
            focus_steamid=report.meta.focus_steamid,
            ruleset_version=report.meta.ruleset_version,
        ),
        side_asymmetry=side_asymmetry,
        economy_profile=economy_profile,
        zone_hotspots=zone_hotspots,
        highlights=highlights,
        insufficient_data_notes=insufficient_notes,
    )


def format_contextual_insights(insights: ContextualInsightsReport) -> str:
    """Formata o ContextualInsightsReport em texto legível para o terminal."""
    sa = insights.side_asymmetry
    ct = sa.ct
    t = sa.t
    lines: list[str] = [
        "=== Leitura Contextual (Lado, Economia e Regiões) ===",
        (
            f"Lado (CT vs T): CT {ct.rounds_won}V-{ct.rounds_lost}D "
            f"({ct.win_rate:.1%} WR | {ct.kd_ratio:.2f} K/D | OpDiff {ct.opening_diff:+d}) "
            f"vs T {t.rounds_won}V-{t.rounds_lost}D "
            f"({t.win_rate:.1%} WR | {t.kd_ratio:.2f} K/D | OpDiff {t.opening_diff:+d})"
        ),
        f"  Síntese lado: {sa.note}",
    ]

    pp = insights.economy_profile.post_pistol_conversion
    lines.append(f"Pós-Pistol (R2 / R14): {pp.note}")
    if pp.details:
        for item in pp.details:
            p_res = "V" if item.pistol_won else "D"
            f_res = "V" if item.followup_won else "D"
            econ_lbl = _ECONOMY_LABELS.get(item.followup_round_type, item.followup_round_type)
            out_lbl = _POST_PISTOL_OUTCOME_LABELS[item.outcome_label]
            lines.append(
                f"  - R{item.pistol_round} ({p_res}) -> R{item.followup_round} ({f_res}) "
                f"[{item.focus_side} | {econ_lbl}]: {out_lbl}"
            )

    eligible_bands = [b for b in insights.economy_profile.bands if b.sufficient_sample]
    if eligible_bands:
        band_parts = [
            f"{_ECONOMY_LABELS[b.bucket]} {b.wins}/{b.rounds} ({b.win_rate:.0%}, K/D {b.kd_ratio:.2f})"
            for b in eligible_bands
        ]
        lines.append("Faixas Econômicas Elegíveis: " + " | ".join(band_parts))

    lines.append("")
    lines.append("Regiões e Bombsites (amostra mínima aplicada):")
    if not insights.zone_hotspots:
        lines.append("  Nenhuma região ou bombsite atingiu o mínimo amostral configurado.")
    else:
        for hotspot in insights.zone_hotspots:
            ev_refs = ", ".join(f"R{e.round}@{e.tick}" for e in hotspot.evidence[:3])
            if hotspot.kind == "place":
                lines.append(
                    f"  - [Zona] {hotspot.name}: {hotspot.deaths} mortes ({hotspot.share_of_total:.1%}) | "
                    f"sem troca={hotspot.untraded_deaths} | abert. perdidas={hotspot.opening_losses} "
                    f"[{ev_refs}]"
                )
            else:
                lines.append(
                    f"  - [Site {hotspot.name}] {hotspot.site_plants} plants ({hotspot.share_of_total:.1%}) | "
                    f"placar foco={hotspot.site_focus_wins}V-{hotspot.site_focus_losses}D "
                    f"[{ev_refs}]"
                )

    lines.append("")
    lines.append("Destaques Contextuais:")
    if not insights.highlights:
        lines.append("  Nenhum destaque contextual acima dos limiares conservadores.")
    else:
        for h in insights.highlights:
            ev_suffix = (
                f" ({', '.join(f'R{e.round}@{e.tick}' for e in h.evidence[:3])})"
                if h.evidence
                else ""
            )
            lines.append(f"  - [{h.category}] {h.title}: {h.summary}{ev_suffix}")

    if insights.insufficient_data_notes:
        lines.append("")
        lines.append("Notas de Amostra Contextual:")
        for note in insights.insufficient_data_notes:
            lines.append(f"  - {note}")

    return "\n".join(lines)


def export_insights_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de ContextualInsightsReport."""
    return ContextualInsightsReport.model_json_schema()
