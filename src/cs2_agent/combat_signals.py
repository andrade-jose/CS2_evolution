"""Análise determinística e conservadora de dano e combate (ADR, hitgroup e distância)."""

from __future__ import annotations

import math
import statistics
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator

from cs2_agent.diagnostic_schema import EvidenceItem
from cs2_agent.normalizer import (
    CanonicalEvent,
    _extract_raw_rounds,
    _find_match_start_tick,
    _find_round_for_tick,
    _is_player_connected,
    _to_side,
    normalize_steamid,
    sort_tick_events,
)
from cs2_agent.parser import (
    IntegrityError,
    _SYNTHETIC_EVENT_NAMES,
    _clean_record_str,
    _import_demoparser2,
    _parse_event_resilient,
    _parse_ticks_resilient,
    _to_records,
    compute_sha256,
    detect_source,
    extract_tickrate,
)
from cs2_agent.schema import Side, SourceType, StrictModel
from cs2_agent.weapons import normalize_weapon_name

COMBAT_SIGNALS_SCHEMA_VERSION = "1.0.0"

_HAMMER_UNIT_TO_METERS = 0.0254

HitgroupCategory = Literal["head", "chest", "stomach", "arms", "legs", "other"]
DistanceBucket = Literal["close", "medium", "long"]
CombatSignalStatus = Literal["notable", "ok", "insufficient_data"]

_HITGROUP_ORDER: tuple[HitgroupCategory, ...] = (
    "head",
    "chest",
    "stomach",
    "arms",
    "legs",
    "other",
)
_HITGROUP_LABELS: dict[HitgroupCategory, str] = {
    "head": "Cabeça",
    "chest": "Peito",
    "stomach": "Estômago",
    "arms": "Braços",
    "legs": "Pernas",
    "other": "Outros/Util",
}

_DISTANCE_BUCKET_ORDER: tuple[DistanceBucket, ...] = ("close", "medium", "long")
_DISTANCE_LABELS: dict[DistanceBucket, str] = {
    "close": "Curta (<10m)",
    "medium": "Média (10-25m)",
    "long": "Longa (>25m)",
}

_STATUS_LABELS: dict[CombatSignalStatus, str] = {
    "notable": "NOTÁVEL",
    "ok": "OK",
    "insufficient_data": "AMOSTRA INSUFICIENTE",
}

_COMBAT_EVENTS: tuple[str, ...] = (
    "round_announce_match_start",
    "begin_new_match",
    "round_start",
    "round_freeze_end",
    "round_end",
    "player_hurt",
    "bullet_damage",
    "player_disconnect",
)


def normalize_hitgroup(raw_hitgroup: Any) -> HitgroupCategory:
    """Normaliza hitgroup do Source 2 para categorias canônicas determinísticas."""
    if raw_hitgroup is None or (isinstance(raw_hitgroup, float) and math.isnan(raw_hitgroup)):
        return "other"
    text = str(raw_hitgroup).strip().lower()
    if text in {"head", "neck", "1"}:
        return "head"
    if text in {"chest", "2"}:
        return "chest"
    if text in {"stomach", "3"}:
        return "stomach"
    if text in {"left_arm", "right_arm", "arms", "arm", "4", "5"}:
        return "arms"
    if text in {"left_leg", "right_leg", "legs", "leg", "6", "7"}:
        return "legs"
    return "other"


def classify_distance_m(dist_m: float) -> DistanceBucket:
    """Classifica distância em metros para faixas táticas do CS2."""
    if dist_m < 10.0:
        return "close"
    if dist_m <= 25.0:
        return "medium"
    return "long"


class CombatSignalsConfig(StrictModel):
    """Parâmetros conservadores de amostra mínima e limiares de combate."""

    min_rounds_for_adr: int = Field(default=8, ge=1)
    min_hits_for_hitgroup: int = Field(default=15, ge=1)
    min_hits_per_distance_bucket: int = Field(default=8, ge=1)
    low_head_hit_rate_threshold: float = Field(default=0.10, ge=0.0, le=1.0)
    high_leg_hit_rate_threshold: float = Field(default=0.22, ge=0.0, le=1.0)
    max_evidence: int = Field(default=5, ge=1)


class RawDamageEvent(StrictModel):
    """Evento individual bruto de dano causado ou sofrido pelo jogador foco."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    direction: Literal["dealt", "taken"]
    opponent_steamid: str = ""
    weapon: str = ""
    hitgroup: str = "generic"
    dmg_health_raw: int = Field(ge=0)
    dmg_health_effective: int = Field(ge=0)
    dmg_armor: int = Field(default=0, ge=0)
    distance_m: float | None = Field(default=None, ge=0.0)
    is_kill_hit: bool = False
    is_team_damage: bool = False
    is_post_round: bool = False
    round_valid: bool = True


class RawCombatSignals(StrictModel):
    """Entrada bruta desacoplada para análise determinística de dano e combate."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    tickrate: int = Field(gt=0)
    focus_steamid: str = Field(min_length=1)
    rounds_valid: int = Field(ge=0)
    events: list[RawDamageEvent] = Field(default_factory=list)

    @field_validator("demo_sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        text = value.strip().lower()
        if len(text) != 64 or any(c not in "0123456789abcdef" for c in text):
            raise ValueError("demo_sha256 deve conter 64 caracteres hexadecimais minúsculos")
        return text


class CombatSignalsMeta(StrictModel):
    """Metadados de rastreabilidade dos sinais de dano e combate."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    tickrate: int = Field(gt=0)
    focus_steamid: str = Field(min_length=1)
    rounds_valid: int = Field(ge=0)


class AdrSummary(StrictModel):
    """Consolidado de ADR efetivo e balanço de dano nos rounds válidos."""

    status: CombatSignalStatus
    rounds_valid: int = Field(ge=0)
    min_rounds: int = Field(ge=1)
    damage_dealt_effective: int = Field(ge=0)
    damage_dealt_raw: int = Field(ge=0)
    armor_damage_dealt: int = Field(ge=0)
    adr: float = Field(ge=0.0)
    damage_taken_effective: int = Field(ge=0)
    armor_damage_taken: int = Field(ge=0)
    adr_taken: float = Field(ge=0.0)
    damage_diff_per_round: float
    team_damage_dealt: int = Field(ge=0)
    hits_dealt: int = Field(ge=0)
    hits_taken: int = Field(ge=0)
    summary: str = Field(min_length=1)
    top_rounds_evidence: list[EvidenceItem]


class HitgroupBucketSummary(StrictModel):
    """Distribuição de acertos e dano por região corporal."""

    hitgroup: HitgroupCategory
    hits: int = Field(ge=0)
    hit_share: float = Field(ge=0.0, le=1.0)
    directed_hit_share: float | None = Field(default=None, ge=0.0, le=1.0)
    damage_effective: int = Field(ge=0)
    damage_share: float = Field(ge=0.0, le=1.0)
    avg_damage_per_hit: float = Field(ge=0.0)
    kill_hits: int = Field(ge=0)


class HitgroupDistributionSummary(StrictModel):
    """Consolidado de distribuição de acertos por hitgroup com portão conservador."""

    status: CombatSignalStatus
    total_hits: int = Field(ge=0)
    directed_hits: int = Field(ge=0)
    min_hits: int = Field(ge=1)
    head_hit_rate: float = Field(ge=0.0, le=1.0)
    legs_hit_rate: float = Field(ge=0.0, le=1.0)
    buckets: list[HitgroupBucketSummary]
    summary: str = Field(min_length=1)
    evidence: list[EvidenceItem]


class DistanceBucketSummary(StrictModel):
    """Desempenho de dano e precisão por faixa de distância."""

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


class DistanceProfileSummary(StrictModel):
    """Consolidado de dano por faixa de distância (bullet_damage)."""

    status: CombatSignalStatus
    hits_with_distance: int = Field(ge=0)
    min_hits_per_bucket: int = Field(ge=1)
    median_distance_m: float | None = Field(default=None, ge=0.0)
    buckets: list[DistanceBucketSummary]
    summary: str = Field(min_length=1)
    evidence: list[EvidenceItem]


class CombatSignalsReport(StrictModel):
    """Contrato JSON estrito da camada de dano e combate."""

    combat_signals_schema_version: Literal["1.0.0"] = COMBAT_SIGNALS_SCHEMA_VERSION
    meta: CombatSignalsMeta
    adr_summary: AdrSummary
    hitgroup_distribution: HitgroupDistributionSummary
    distance_profile: DistanceProfileSummary
    insufficient_data_notes: list[str]


def analyze_combat_signals(
    raw: RawCombatSignals,
    *,
    config: CombatSignalsConfig | None = None,
) -> CombatSignalsReport:
    """Executa análise pura e determinística de ADR, hitgroups e faixas de distância."""
    cfg = config or CombatSignalsConfig()
    insufficient_notes: list[str] = []

    valid_events = sorted(
        (ev for ev in raw.events if ev.round_valid and (not ev.is_post_round)),
        key=lambda ev: (
            ev.round,
            ev.tick,
            ev.direction,
            ev.opponent_steamid,
            ev.weapon,
            ev.hitgroup,
            ev.dmg_health_effective,
        ),
    )

    dealt_enemy: list[RawDamageEvent] = []
    taken_enemy: list[RawDamageEvent] = []
    team_damage_dealt = 0

    for ev in valid_events:
        if ev.direction == "dealt":
            if ev.is_team_damage:
                team_damage_dealt += ev.dmg_health_effective
            else:
                dealt_enemy.append(ev)
        else:
            if not ev.is_team_damage:
                taken_enemy.append(ev)

    # 1. ADR e volume de dano
    dmg_eff_dealt = sum(ev.dmg_health_effective for ev in dealt_enemy)
    dmg_raw_dealt = sum(ev.dmg_health_raw for ev in dealt_enemy)
    armor_dealt = sum(ev.dmg_armor for ev in dealt_enemy)

    dmg_eff_taken = sum(ev.dmg_health_effective for ev in taken_enemy)
    armor_taken = sum(ev.dmg_armor for ev in taken_enemy)

    if raw.rounds_valid > 0:
        adr = round(dmg_eff_dealt / raw.rounds_valid, 2)
        adr_taken = round(dmg_eff_taken / raw.rounds_valid, 2)
    else:
        adr = 0.0
        adr_taken = 0.0
    damage_diff = round(adr - adr_taken, 2)

    if raw.rounds_valid < cfg.min_rounds_for_adr:
        adr_status: CombatSignalStatus = "insufficient_data"
        insufficient_notes.append(
            f"ADR: amostra de {raw.rounds_valid} round(s) válido(s) abaixo do mínimo "
            f"conservador ({cfg.min_rounds_for_adr})."
        )
    else:
        adr_status = "ok"

    per_round_dmg: dict[int, dict[str, Any]] = {}
    for ev in dealt_enemy:
        row = per_round_dmg.setdefault(
            ev.round,
            {"dmg": 0, "hits": 0, "kills": 0, "first_tick": ev.tick},
        )
        row["dmg"] += ev.dmg_health_effective
        row["hits"] += 1
        if ev.is_kill_hit:
            row["kills"] += 1
        row["first_tick"] = min(row["first_tick"], ev.tick)

    top_rounds = sorted(
        per_round_dmg.items(),
        key=lambda item: (-item[1]["dmg"], item[0], item[1]["first_tick"]),
    )[: cfg.max_evidence]
    top_rounds_evidence = [
        EvidenceItem(
            round=rnd_n,
            tick=info["first_tick"],
            context=(
                f"Dano efetivo no round: {info['dmg']} ({info['hits']} hit(s), "
                f"{info['kills']} abate(s))"
            ),
            wp_swing=None,
        )
        for rnd_n, info in top_rounds
    ]

    adr_summary_text = (
        f"ADR {adr:.1f} ({dmg_eff_dealt} dano efetivo em {raw.rounds_valid} round(s) válido(s)) | "
        f"sofrido {adr_taken:.1f} ({dmg_eff_taken}) | saldo {damage_diff:+.1f}/round."
    )

    # 2. Distribuição por hitgroup
    hg_acc: dict[HitgroupCategory, dict[str, int]] = {
        cat: {"hits": 0, "dmg": 0, "kills": 0} for cat in _HITGROUP_ORDER
    }
    for ev in dealt_enemy:
        cat = normalize_hitgroup(ev.hitgroup)
        hg_acc[cat]["hits"] += 1
        hg_acc[cat]["dmg"] += ev.dmg_health_effective
        if ev.is_kill_hit:
            hg_acc[cat]["kills"] += 1

    total_hits = len(dealt_enemy)
    directed_hits = sum(hg_acc[cat]["hits"] for cat in _HITGROUP_ORDER if cat != "other")
    head_hit_rate = round(hg_acc["head"]["hits"] / directed_hits, 4) if directed_hits > 0 else 0.0
    legs_hit_rate = round(hg_acc["legs"]["hits"] / directed_hits, 4) if directed_hits > 0 else 0.0

    buckets_hg: list[HitgroupBucketSummary] = []
    for cat in _HITGROUP_ORDER:
        row = hg_acc[cat]
        hits_c = row["hits"]
        dmg_c = row["dmg"]
        directed_share = (
            round(hits_c / directed_hits, 4)
            if (cat != "other" and directed_hits > 0)
            else (0.0 if cat != "other" else None)
        )
        buckets_hg.append(
            HitgroupBucketSummary(
                hitgroup=cat,
                hits=hits_c,
                hit_share=round(hits_c / total_hits, 4) if total_hits > 0 else 0.0,
                directed_hit_share=directed_share,
                damage_effective=dmg_c,
                damage_share=round(dmg_c / dmg_eff_dealt, 4) if dmg_eff_dealt > 0 else 0.0,
                avg_damage_per_hit=round(dmg_c / hits_c, 1) if hits_c > 0 else 0.0,
                kill_hits=row["kills"],
            )
        )

    if directed_hits < cfg.min_hits_for_hitgroup:
        hg_status: CombatSignalStatus = "insufficient_data"
        insufficient_notes.append(
            f"Distribuição de hitgroup: {directed_hits} acerto(s) direcionado(s) abaixo do mínimo "
            f"conservador ({cfg.min_hits_for_hitgroup})."
        )
    elif (
        head_hit_rate < cfg.low_head_hit_rate_threshold
        or legs_hit_rate >= cfg.high_leg_hit_rate_threshold
    ):
        hg_status = "notable"
    else:
        hg_status = "ok"

    if hg_status == "notable" and legs_hit_rate >= cfg.high_leg_hit_rate_threshold:
        hg_candidates = [ev for ev in dealt_enemy if normalize_hitgroup(ev.hitgroup) == "legs"]
    elif hg_status == "notable" and head_hit_rate < cfg.low_head_hit_rate_threshold:
        hg_candidates = [
            ev
            for ev in dealt_enemy
            if normalize_hitgroup(ev.hitgroup) in {"chest", "stomach", "arms", "legs"}
        ]
    else:
        hg_candidates = [ev for ev in dealt_enemy if normalize_hitgroup(ev.hitgroup) != "other"]

    hg_candidates_sorted = sorted(
        hg_candidates,
        key=lambda ev: (-ev.dmg_health_effective, ev.round, ev.tick),
    )[: cfg.max_evidence]
    hg_evidence = [
        EvidenceItem(
            round=ev.round,
            tick=ev.tick,
            context=(
                f"{ev.weapon or 'arma'} em {_HITGROUP_LABELS[normalize_hitgroup(ev.hitgroup)]}: "
                f"{ev.dmg_health_effective} dano efetivo"
                + (" (abate)" if ev.is_kill_hit else "")
            ),
            wp_swing=None,
        )
        for ev in hg_candidates_sorted
    ]

    chest_stomach_rate = (
        (hg_acc["chest"]["hits"] + hg_acc["stomach"]["hits"]) / directed_hits
        if directed_hits > 0
        else 0.0
    )
    hg_summary_text = (
        f"{directed_hits} acerto(s) direcionado(s) ({total_hits} totais): "
        f"cabeça={head_hit_rate:.1%}, tronco={chest_stomach_rate:.1%}, pernas={legs_hit_rate:.1%}."
    )

    # 3. Perfil por faixa de distância
    dist_events = [ev for ev in dealt_enemy if ev.distance_m is not None]
    hits_with_distance = len(dist_events)
    total_dist_dmg = sum(ev.dmg_health_effective for ev in dist_events)
    median_dist = (
        round(float(statistics.median(ev.distance_m for ev in dist_events if ev.distance_m is not None)), 1)
        if dist_events
        else None
    )

    dist_acc: dict[DistanceBucket, dict[str, int]] = {
        b: {"hits": 0, "dmg": 0, "head": 0, "directed": 0, "kills": 0}
        for b in _DISTANCE_BUCKET_ORDER
    }
    for ev in dist_events:
        assert ev.distance_m is not None
        bucket = classify_distance_m(ev.distance_m)
        row = dist_acc[bucket]
        row["hits"] += 1
        row["dmg"] += ev.dmg_health_effective
        cat = normalize_hitgroup(ev.hitgroup)
        if cat != "other":
            row["directed"] += 1
            if cat == "head":
                row["head"] += 1
        if ev.is_kill_hit:
            row["kills"] += 1

    dist_buckets: list[DistanceBucketSummary] = []
    any_dist_sufficient = False
    for bucket in _DISTANCE_BUCKET_ORDER:
        row = dist_acc[bucket]
        hits_b = row["hits"]
        dmg_b = row["dmg"]
        suff = hits_b >= cfg.min_hits_per_distance_bucket
        if suff:
            any_dist_sufficient = True
        dist_buckets.append(
            DistanceBucketSummary(
                bucket=bucket,
                label=_DISTANCE_LABELS[bucket],
                hits=hits_b,
                hit_share=round(hits_b / hits_with_distance, 4) if hits_with_distance > 0 else 0.0,
                damage_effective=dmg_b,
                damage_share=round(dmg_b / total_dist_dmg, 4) if total_dist_dmg > 0 else 0.0,
                avg_damage_per_hit=round(dmg_b / hits_b, 1) if hits_b > 0 else 0.0,
                head_hit_rate=round(row["head"] / row["directed"], 4) if row["directed"] > 0 else 0.0,
                kill_hits=row["kills"],
                sufficient_sample=suff,
            )
        )

    if not any_dist_sufficient:
        dist_status: CombatSignalStatus = "insufficient_data"
        insufficient_notes.append(
            f"Dano por distância: nenhuma faixa atingiu o mínimo conservador de "
            f"{cfg.min_hits_per_distance_bucket} acerto(s) com distância registrada."
        )
    else:
        dist_status = "ok"

    dist_evidence_sorted = sorted(
        dist_events,
        key=lambda ev: (-ev.dmg_health_effective, ev.round, ev.tick),
    )[: cfg.max_evidence]
    dist_evidence = [
        EvidenceItem(
            round=ev.round,
            tick=ev.tick,
            context=(
                f"{ev.weapon or 'arma'} a {ev.distance_m:.1f}m "
                f"({_DISTANCE_LABELS[classify_distance_m(ev.distance_m)]}): "
                f"{ev.dmg_health_effective} dano efetivo"
            ),
            wp_swing=None,
        )
        for ev in dist_evidence_sorted
        if ev.distance_m is not None
    ]

    if hits_with_distance > 0 and median_dist is not None:
        dist_summary_text = (
            f"{hits_with_distance} acerto(s) com distância (mediana {median_dist:.1f}m): "
            + ", ".join(f"{b.label}={b.hits} ({b.hit_share:.0%})" for b in dist_buckets)
            + "."
        )
    else:
        dist_summary_text = "Nenhum acerto de bala com telemetria de distância disponível."

    return CombatSignalsReport(
        combat_signals_schema_version=COMBAT_SIGNALS_SCHEMA_VERSION,
        meta=CombatSignalsMeta(
            demo_sha256=raw.demo_sha256,
            map=raw.map,
            source=raw.source,
            tickrate=raw.tickrate,
            focus_steamid=raw.focus_steamid,
            rounds_valid=raw.rounds_valid,
        ),
        adr_summary=AdrSummary(
            status=adr_status,
            rounds_valid=raw.rounds_valid,
            min_rounds=cfg.min_rounds_for_adr,
            damage_dealt_effective=dmg_eff_dealt,
            damage_dealt_raw=dmg_raw_dealt,
            armor_damage_dealt=armor_dealt,
            adr=adr,
            damage_taken_effective=dmg_eff_taken,
            armor_damage_taken=armor_taken,
            adr_taken=adr_taken,
            damage_diff_per_round=damage_diff,
            team_damage_dealt=team_damage_dealt,
            hits_dealt=len(dealt_enemy),
            hits_taken=len(taken_enemy),
            summary=adr_summary_text,
            top_rounds_evidence=top_rounds_evidence,
        ),
        hitgroup_distribution=HitgroupDistributionSummary(
            status=hg_status,
            total_hits=total_hits,
            directed_hits=directed_hits,
            min_hits=cfg.min_hits_for_hitgroup,
            head_hit_rate=head_hit_rate,
            legs_hit_rate=legs_hit_rate,
            buckets=buckets_hg,
            summary=hg_summary_text,
            evidence=hg_evidence,
        ),
        distance_profile=DistanceProfileSummary(
            status=dist_status,
            hits_with_distance=hits_with_distance,
            min_hits_per_bucket=cfg.min_hits_per_distance_bucket,
            median_distance_m=median_dist,
            buckets=dist_buckets,
            summary=dist_summary_text,
            evidence=dist_evidence,
        ),
        insufficient_data_notes=insufficient_notes,
    )


def _safe_nonneg_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, float) and math.isnan(value):
        return default
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _safe_opt_nonneg_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num) or num < 0.0:
        return None
    return num


def _parse_combat_events(parser: Any, available_events: set[str]) -> list[CanonicalEvent]:
    target_names = [
        name
        for name in _COMBAT_EVENTS
        if (not available_events) or (name in available_events) or (name in _SYNTHETIC_EVENT_NAMES)
    ]

    raw_pairs: list[tuple[str, list[dict[str, Any]]]] = []
    parsed_single = False
    for extra_kwargs in ({"other": ["is_warmup_period", "total_rounds_played"]}, {}):
        try:
            pairs = parser.parse_events(target_names, **extra_kwargs)
            raw_pairs = [(name, _to_records(df)) for name, df in pairs]
            parsed_single = True
            break
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException:
            continue

    if not parsed_single:
        raw_pairs = [(name, _parse_event_resilient(parser, name)) for name in target_names]

    canonical: list[CanonicalEvent] = []
    for name, records in raw_pairs:
        for row in records:
            tick = row.get("tick")
            if tick is None:
                continue
            try:
                tick_int = int(tick)
            except (TypeError, ValueError):
                continue
            if tick_int < 0:
                continue
            canonical.append(CanonicalEvent(name=name, tick=tick_int, data=row))
    return sort_tick_events(canonical)


def extract_raw_combat_signals(
    demo_path: str | Path,
    *,
    focus_steamid: str,
) -> RawCombatSignals:
    """Extrai diretamente de uma .dem os eventos de dano, hitgroup e distância de bala."""
    path = Path(demo_path)
    if not path.is_file() or path.stat().st_size == 0:
        raise IntegrityError(f"Arquivo .dem ausente ou vazio: {path}")

    focus_sid, _ = normalize_steamid(focus_steamid)
    if focus_sid is None:
        raise ValueError("focus_steamid inválido ou vazio")

    demo_sha256 = compute_sha256(path)
    DemoParser = _import_demoparser2()
    try:
        parser = DemoParser(str(path))
        header = dict(parser.parse_header() or {})
        available_events = set(parser.list_game_events() or [])
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:
        raise IntegrityError(f"Falha ao ler cabeçalho/eventos da demo '{path}': {exc}") from exc

    map_name = str(header.get("map_name") or "").strip()
    if not map_name:
        raise IntegrityError(f"Demo sem map_name no cabeçalho (possivelmente truncada): {path}")

    tickrate = extract_tickrate(header)
    source = detect_source(header)

    sorted_events = _parse_combat_events(parser, available_events)
    match_start_tick = _find_match_start_tick(sorted_events)
    raw_rounds = _extract_raw_rounds(sorted_events, match_start_tick)
    if not raw_rounds:
        raise IntegrityError(
            f"Demo '{demo_path}' não contém rounds válidos após descarte de warmup/knife."
        )

    rounds_meta: list[dict[str, Any]] = []
    round_by_n: dict[int, dict[str, Any]] = {}
    for idx, rnd in enumerate(raw_rounds, start=1):
        rc = dict(rnd)
        rc["n"] = idx
        rounds_meta.append(rc)
        round_by_n[idx] = rc

    focus_disconnect_ticks: list[int] = []
    for ev in sorted_events:
        if ev.name == "player_disconnect":
            u_name = _clean_record_str(ev.data.get("user_name"))
            u_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=u_name or None)
            if u_sid == focus_sid:
                focus_disconnect_ticks.append(ev.tick)

    freeze_ticks = sorted({int(r["freeze_end"]) for r in rounds_meta})
    tick_rows = _parse_ticks_resilient(
        parser,
        freeze_ticks,
        base_props=["team_num", "is_connected"],
    )
    side_by_tick_sid: dict[tuple[int, str], Side] = {}
    focus_fe_state: dict[int, dict[str, Any]] = {}
    for row in tick_rows:
        t_val = row.get("tick")
        if t_val is None:
            continue
        try:
            t_int = int(t_val)
        except (TypeError, ValueError):
            continue
        r_name = _clean_record_str(row.get("name"))
        r_sid, _ = normalize_steamid(row.get("steamid"), name=r_name or None)
        if not r_sid:
            continue
        sd = _to_side(row.get("team_num"))
        if sd is not None:
            side_by_tick_sid[(t_int, r_sid)] = sd
        if r_sid == focus_sid:
            focus_fe_state[t_int] = row

    round_valid_map: dict[int, bool] = {}
    for rnd in rounds_meta:
        n = int(rnd["n"])
        fe = int(rnd["freeze_end"])
        end_tick = int(rnd["end"])
        st = focus_fe_state.get(fe)
        connected = (
            st is not None
            and _is_player_connected(st.get("is_connected"), default=True)
            and _to_side(st.get("team_num")) is not None
        )
        disconnected_during = any(fe <= dt <= end_tick for dt in focus_disconnect_ticks)
        round_valid_map[n] = connected and (not disconnected_during)

    rounds_valid_count = sum(1 for v in round_valid_map.values() if v)

    # Indexar distâncias de bullet_damage por (tick, attacker_sid, victim_sid) em ordem cronológica.
    bd_dist_queue: dict[tuple[int, str, str], list[float]] = {}
    for ev in sorted_events:
        if ev.name != "bullet_damage":
            continue
        att_name = _clean_record_str(ev.data.get("attacker_name"))
        att_sid, _ = normalize_steamid(ev.data.get("attacker_steamid"), name=att_name or None)
        vic_name = _clean_record_str(ev.data.get("victim_name"))
        vic_sid, _ = normalize_steamid(ev.data.get("victim_steamid"), name=vic_name or None)
        if not att_sid or not vic_sid:
            continue
        if att_sid != focus_sid and vic_sid != focus_sid:
            continue
        dist_units = _safe_opt_nonneg_float(ev.data.get("distance"))
        if dist_units is not None:
            dist_m = round(dist_units * _HAMMER_UNIT_TO_METERS, 2)
            bd_dist_queue.setdefault((ev.tick, att_sid, vic_sid), []).append(dist_m)

    # Rastrear HP restante de todas as vítimas no round para evitar inflação de overkill no ADR.
    hp_by_round_victim: dict[tuple[int, str], int] = {}
    events_out: list[RawDamageEvent] = []

    for ev in sorted_events:
        if ev.name != "player_hurt":
            continue
        rnd_n = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
        if rnd_n is None:
            continue

        vic_name = _clean_record_str(ev.data.get("user_name"))
        vic_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=vic_name or None)
        if not vic_sid:
            continue

        att_name = _clean_record_str(ev.data.get("attacker_name"))
        att_sid, _ = normalize_steamid(ev.data.get("attacker_steamid"), name=att_name or None)

        dmg_raw = _safe_nonneg_int(ev.data.get("dmg_health"), 0)
        dmg_armor = _safe_nonneg_int(ev.data.get("dmg_armor"), 0)

        prev_hp = hp_by_round_victim.get((rnd_n, vic_sid), 100)
        raw_hp_after = ev.data.get("health")
        if raw_hp_after is None or (isinstance(raw_hp_after, float) and math.isnan(raw_hp_after)):
            hp_after = max(0, prev_hp - dmg_raw)
        else:
            hp_after = _safe_nonneg_int(raw_hp_after, 0)

        if hp_after == 0:
            dmg_eff = min(dmg_raw, prev_hp)
        else:
            dmg_eff = min(dmg_raw, max(0, prev_hp - hp_after))
        hp_by_round_victim[(rnd_n, vic_sid)] = hp_after

        if att_sid is None or att_sid == vic_sid:
            continue
        if att_sid != focus_sid and vic_sid != focus_sid:
            continue

        rnd_info = round_by_n[rnd_n]
        fe_tick = int(rnd_info["freeze_end"])
        is_post = ev.tick > int(rnd_info["end"])
        is_valid = round_valid_map.get(rnd_n, True)

        att_side = side_by_tick_sid.get((fe_tick, att_sid))
        vic_side = side_by_tick_sid.get((fe_tick, vic_sid))
        is_team = bool(att_side is not None and vic_side is not None and att_side == vic_side)

        direction: Literal["dealt", "taken"] = "dealt" if att_sid == focus_sid else "taken"
        opp_sid = vic_sid if direction == "dealt" else att_sid

        dist_list = bd_dist_queue.get((ev.tick, att_sid, vic_sid))
        dist_m = dist_list.pop(0) if dist_list else None

        wpn_norm = normalize_weapon_name(_clean_record_str(ev.data.get("weapon")))
        hg_raw = _clean_record_str(ev.data.get("hitgroup")) or "generic"

        events_out.append(
            RawDamageEvent(
                round=rnd_n,
                tick=ev.tick,
                direction=direction,
                opponent_steamid=opp_sid,
                weapon=wpn_norm,
                hitgroup=hg_raw,
                dmg_health_raw=dmg_raw,
                dmg_health_effective=dmg_eff,
                dmg_armor=dmg_armor,
                distance_m=dist_m,
                is_kill_hit=(hp_after == 0),
                is_team_damage=is_team,
                is_post_round=is_post,
                round_valid=is_valid,
            )
        )

    return RawCombatSignals(
        demo_sha256=demo_sha256,
        map=map_name,
        source=source,
        tickrate=tickrate,
        focus_steamid=focus_sid,
        rounds_valid=rounds_valid_count,
        events=events_out,
    )


def analyze_combat_signals_from_file(
    demo_path: str | Path,
    focus_steamid: str,
    *,
    config: CombatSignalsConfig | None = None,
) -> CombatSignalsReport:
    """Extrai dados de player_hurt/bullet_damage da .dem e retorna CombatSignalsReport validado."""
    raw = extract_raw_combat_signals(demo_path, focus_steamid=focus_steamid)
    return analyze_combat_signals(raw, config=config)


def format_combat_signals(report: CombatSignalsReport) -> str:
    """Formata o CombatSignalsReport em texto legível e alinhado para o terminal."""
    a = report.adr_summary
    h = report.hitgroup_distribution
    d = report.distance_profile

    lines: list[str] = [
        "=== Dano e Combate (ADR, Hitgroups e Distância) ===",
        f"ADR e Balanço [{_STATUS_LABELS[a.status]}]: {a.summary}",
        (
            f"  Armadura destruída: causada={a.armor_damage_dealt} | sofrida={a.armor_damage_taken}"
            + (f" | fogo amigo causado={a.team_damage_dealt}" if a.team_damage_dealt > 0 else "")
        ),
    ]
    if a.top_rounds_evidence:
        ev_refs = ", ".join(f"R{e.round}@{e.tick}" for e in a.top_rounds_evidence[:3])
        lines.append(f"  Rounds de maior impacto ({ev_refs}):")
        for ev in a.top_rounds_evidence[:3]:
            lines.append(f"    - R{ev.round} @ tick {ev.tick}: {ev.context}")

    hg_header = (
        f"{'Região':<13} {'Hits':>5} {'%Dir':>7} {'Dano':>6} {'%Dano':>7} {'Méd':>5} {'Abates':>6}"
    )
    lines.extend(
        [
            "",
            f"Hitgroups [{_STATUS_LABELS[h.status]}]: {h.summary}",
            hg_header,
            "-" * len(hg_header),
        ]
    )
    for b in h.buckets:
        dir_pct = f"{b.directed_hit_share:.1%}" if b.directed_hit_share is not None else "-"
        lines.append(
            f"{_HITGROUP_LABELS[b.hitgroup]:<13} {b.hits:>5} {dir_pct:>7} "
            f"{b.damage_effective:>6} {b.damage_share:>7.1%} {b.avg_damage_per_hit:>5.1f} {b.kill_hits:>6}"
        )

    dist_header = (
        f"{'Faixa':<16} {'Hits':>5} {'%Hits':>7} {'Dano':>6} {'Méd':>5} {'HS%':>6} {'Amostra':<12}"
    )
    lines.extend(
        [
            "",
            f"Distância [{_STATUS_LABELS[d.status]}]: {d.summary}",
            dist_header,
            "-" * len(dist_header),
        ]
    )
    for b in d.buckets:
        suff_lbl = "suficiente" if b.sufficient_sample else "baixa"
        lines.append(
            f"{b.label:<16} {b.hits:>5} {b.hit_share:>7.1%} "
            f"{b.damage_effective:>6} {b.avg_damage_per_hit:>5.1f} {b.head_hit_rate:>6.1%} {suff_lbl:<12}"
        )

    if report.insufficient_data_notes:
        lines.append("")
        lines.append("Notas de Amostra (Combate):")
        for note in report.insufficient_data_notes:
            lines.append(f"  - {note}")

    return "\n".join(lines)


def export_combat_signals_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de CombatSignalsReport."""
    return CombatSignalsReport.model_json_schema()
