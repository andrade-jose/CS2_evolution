"""Sinais diretos extraídos de .dem: utilitárias perdidas na morte e mortes durante recarga."""

from __future__ import annotations

import math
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
from cs2_agent.schema import SourceType, StrictModel
from cs2_agent.weapons import is_firearm, normalize_weapon_name

DEMO_SIGNALS_SCHEMA_VERSION = "1.0.0"

UtilityKind = Literal["flash", "smoke", "molotov", "he"]
SignalStatus = Literal["notable", "ok", "insufficient_data"]

_SIGNAL_EVENTS: tuple[str, ...] = (
    "round_announce_match_start",
    "begin_new_match",
    "round_start",
    "round_freeze_end",
    "round_end",
    "player_death",
    "weapon_reload",
    "weapon_fire",
    "item_equip",
    "player_disconnect",
)

_COMBAT_UTILITY_ALIASES: dict[str, UtilityKind] = {
    "flashbang": "flash",
    "weapon_flashbang": "flash",
    "smoke grenade": "smoke",
    "smokegrenade": "smoke",
    "weapon_smokegrenade": "smoke",
    "molotov": "molotov",
    "weapon_molotov": "molotov",
    "incendiary grenade": "molotov",
    "incgrenade": "molotov",
    "weapon_incgrenade": "molotov",
    "high explosive grenade": "he",
    "hegrenade": "he",
    "weapon_hegrenade": "he",
}

_STATUS_LABELS: dict[SignalStatus, str] = {
    "notable": "NOTÁVEL",
    "ok": "OK",
    "insufficient_data": "AMOSTRA INSUFICIENTE",
}


def normalize_combat_utility(item_name: str) -> UtilityKind | None:
    """Normaliza nome de item do inventário para tipo de utilitária de combate (ignora decoy/C4/armas)."""
    cleaned = item_name.strip().lower()
    if not cleaned:
        return None
    return _COMBAT_UTILITY_ALIASES.get(cleaned)


class DemoSignalsConfig(StrictModel):
    """Parâmetros conservadores de amostra mínima e limiares para sinais da demo."""

    min_deaths_for_utility: int = Field(default=8, ge=1)
    utility_death_rate_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    min_utility_deaths_for_notable: int = Field(default=4, ge=1)
    reload_window_s: float = Field(default=2.2, gt=0.0)
    min_reloads_for_signal: int = Field(default=5, ge=1)
    min_reload_deaths_for_notable: int = Field(default=2, ge=1)
    reload_death_rate_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    max_evidence: int = Field(default=5, ge=1)


class RawDeathSignal(StrictModel):
    """Morte do jogador foco capturada da .dem com inventário imediatamente antes da morte."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    zone: str = ""
    active_weapon: str = ""
    inventory_items: list[str] = Field(default_factory=list)
    is_post_round: bool = False
    round_valid: bool = True


class RawReloadEvent(StrictModel):
    """Início de recarga (weapon_reload) do jogador foco."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    is_post_round: bool = False
    round_valid: bool = True


class RawInterruptEvent(StrictModel):
    """Ação subsequente do jogador foco indicando conclusão/cancelamento de recarga."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    kind: Literal["fire", "equip"]
    item: str = ""


class RawDemoSignals(StrictModel):
    """Entrada bruta desacoplada da demo para análise determinística de sinais."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    tickrate: int = Field(gt=0)
    focus_steamid: str = Field(min_length=1)
    rounds_valid: int = Field(ge=0)
    deaths: list[RawDeathSignal] = Field(default_factory=list)
    reloads: list[RawReloadEvent] = Field(default_factory=list)
    interrupts: list[RawInterruptEvent] = Field(default_factory=list)

    @field_validator("demo_sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        text = value.strip().lower()
        if len(text) != 64 or any(c not in "0123456789abcdef" for c in text):
            raise ValueError("demo_sha256 deve conter 64 caracteres hexadecimais minúsculos")
        return text


class DemoSignalsMeta(StrictModel):
    """Metadados de rastreabilidade dos sinais diretos da demo."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    tickrate: int = Field(gt=0)
    focus_steamid: str = Field(min_length=1)
    rounds_valid: int = Field(ge=0)


class UtilityLostCounts(StrictModel):
    """Contagem acumulada por tipo de utilitária perdida ao morrer."""

    flash: int = Field(default=0, ge=0)
    smoke: int = Field(default=0, ge=0)
    molotov: int = Field(default=0, ge=0)
    he: int = Field(default=0, ge=0)


class UtilityLostEvent(StrictModel):
    """Ocorrência individual de morte com utilitárias de combate no inventário."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    zone: str
    utilities: list[UtilityKind] = Field(min_length=1)
    total_lost: int = Field(ge=1)


class UtilityLostOnDeathSummary(StrictModel):
    """Consolidado determinístico e conservador de utilitárias perdidas na morte."""

    status: SignalStatus
    eligible_deaths: int = Field(ge=0)
    deaths_with_utility: int = Field(ge=0)
    death_with_utility_rate: float = Field(ge=0.0, le=1.0)
    total_utilities_lost: int = Field(ge=0)
    avg_utilities_when_lost: float = Field(ge=0.0)
    by_type: UtilityLostCounts
    min_samples: int = Field(ge=1)
    threshold_rate: float = Field(ge=0.0, le=1.0)
    summary: str = Field(min_length=1)
    events: list[UtilityLostEvent]
    evidence: list[EvidenceItem]


class ReloadDeathEvent(StrictModel):
    """Ocorrência de morte dentro da janela de vulnerabilidade após weapon_reload."""

    round: int = Field(ge=1)
    reload_tick: int = Field(ge=0)
    death_tick: int = Field(ge=0)
    delta_s: float = Field(ge=0.0)
    weapon: str
    zone: str


class ReloadDeathsSummary(StrictModel):
    """Consolidado determinístico e conservador de mortes durante recarga."""

    status: SignalStatus
    window_s: float = Field(gt=0.0)
    eligible_reloads: int = Field(ge=0)
    deaths_during_reload: int = Field(ge=0)
    reload_death_rate: float = Field(ge=0.0, le=1.0)
    min_samples: int = Field(ge=1)
    threshold_rate: float = Field(ge=0.0, le=1.0)
    summary: str = Field(min_length=1)
    events: list[ReloadDeathEvent]
    evidence: list[EvidenceItem]


class DemoSignalsReport(StrictModel):
    """Contrato JSON estrito dos sinais diretos extraídos da demo."""

    demo_signals_schema_version: Literal["1.0.0"] = DEMO_SIGNALS_SCHEMA_VERSION
    meta: DemoSignalsMeta
    utility_lost_on_death: UtilityLostOnDeathSummary
    deaths_during_reload: ReloadDeathsSummary
    insufficient_data_notes: list[str]


def _extract_inventory_list(raw_inv: Any) -> list[str]:
    if raw_inv is None:
        return []
    if isinstance(raw_inv, float) and math.isnan(raw_inv):
        return []
    if isinstance(raw_inv, (str, bytes)):
        return [raw_inv] if isinstance(raw_inv, str) and raw_inv.strip() else []
    if hasattr(raw_inv, "__iter__"):
        out: list[str] = []
        for item in raw_inv:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
        return out
    return []


def analyze_demo_signals(
    raw: RawDemoSignals,
    *,
    config: DemoSignalsConfig | None = None,
) -> DemoSignalsReport:
    """Analisa deterministicamente utilitárias perdidas na morte e mortes durante recarga."""
    cfg = config or DemoSignalsConfig()
    insufficient_notes: list[str] = []

    eligible_deaths = sorted(
        (d for d in raw.deaths if d.round_valid and (not d.is_post_round)),
        key=lambda d: (d.round, d.tick),
    )

    # 1. Utilitárias perdidas na morte
    util_events: list[UtilityLostEvent] = []
    counts = {"flash": 0, "smoke": 0, "molotov": 0, "he": 0}
    total_utilities_lost = 0

    for death in eligible_deaths:
        normalized_utils: list[UtilityKind] = []
        for item_name in death.inventory_items:
            kind = normalize_combat_utility(item_name)
            if kind is not None:
                normalized_utils.append(kind)
        if not normalized_utils:
            continue

        normalized_utils.sort()
        for kind in normalized_utils:
            counts[kind] += 1
        total_lost = len(normalized_utils)
        total_utilities_lost += total_lost
        util_events.append(
            UtilityLostEvent(
                round=death.round,
                tick=death.tick,
                zone=death.zone.strip() or "-",
                utilities=normalized_utils,
                total_lost=total_lost,
            )
        )

    eligible_death_count = len(eligible_deaths)
    deaths_with_utility = len(util_events)
    death_with_utility_rate = (
        round(deaths_with_utility / eligible_death_count, 4)
        if eligible_death_count > 0
        else 0.0
    )
    avg_when_lost = (
        round(total_utilities_lost / deaths_with_utility, 2)
        if deaths_with_utility > 0
        else 0.0
    )

    if eligible_death_count < cfg.min_deaths_for_utility:
        util_status: SignalStatus = "insufficient_data"
        insufficient_notes.append(
            f"Utilitárias na morte: amostra ({eligible_death_count} mortes elegíveis) "
            f"abaixo do mínimo conservador ({cfg.min_deaths_for_utility})."
        )
    elif (
        deaths_with_utility >= cfg.min_utility_deaths_for_notable
        and death_with_utility_rate >= cfg.utility_death_rate_threshold
    ):
        util_status = "notable"
    else:
        util_status = "ok"

    evidence_ranked = sorted(
        util_events,
        key=lambda ev: (-ev.total_lost, ev.round, ev.tick),
    )[: cfg.max_evidence]
    util_evidence = [
        EvidenceItem(
            round=ev.round,
            tick=ev.tick,
            context=(
                f"Morte em {ev.zone} com {ev.total_lost} utilitária(s) no inventário "
                f"({', '.join(ev.utilities)})"
            ),
            wp_swing=None,
        )
        for ev in evidence_ranked
    ]

    util_summary_text = (
        f"{deaths_with_utility}/{eligible_death_count} mortes elegíveis com granadas no inventário "
        f"({death_with_utility_rate:.1%}; {total_utilities_lost} utilitária(s) perdida(s): "
        f"flash={counts['flash']}, smoke={counts['smoke']}, molotov={counts['molotov']}, he={counts['he']})."
    )

    # 2. Mortes durante recarga
    window_ticks = max(1, int(round(cfg.reload_window_s * raw.tickrate)))
    eligible_reloads = sorted(
        (r for r in raw.reloads if r.round_valid and (not r.is_post_round)),
        key=lambda r: (r.round, r.tick),
    )

    reloads_by_round: dict[int, list[RawReloadEvent]] = {}
    for rel in eligible_reloads:
        reloads_by_round.setdefault(rel.round, []).append(rel)

    interrupts_by_round: dict[int, list[RawInterruptEvent]] = {}
    for intr in sorted(raw.interrupts, key=lambda item: (item.round, item.tick)):
        interrupts_by_round.setdefault(intr.round, []).append(intr)

    reload_death_events: list[ReloadDeathEvent] = []
    for death in eligible_deaths:
        rnd_reloads = reloads_by_round.get(death.round, [])
        if not rnd_reloads:
            continue

        candidate_reload: RawReloadEvent | None = None
        for rel in rnd_reloads:
            delta_ticks = death.tick - rel.tick
            if 0 <= delta_ticks <= window_ticks:
                candidate_reload = rel
        if candidate_reload is None:
            continue

        # Se houve disparo de arma de fogo ou troca de item após iniciar reload e antes da morte,
        # o jogador já recuperou controle ou cancelou a recarga.
        rnd_interrupts = interrupts_by_round.get(death.round, [])
        interrupted = any(
            candidate_reload.tick < intr.tick < death.tick
            for intr in rnd_interrupts
        )
        if interrupted:
            continue

        delta_s = round((death.tick - candidate_reload.tick) / raw.tickrate, 2)
        reload_death_events.append(
            ReloadDeathEvent(
                round=death.round,
                reload_tick=candidate_reload.tick,
                death_tick=death.tick,
                delta_s=delta_s,
                weapon=death.active_weapon.strip() or "-",
                zone=death.zone.strip() or "-",
            )
        )

    reload_death_events.sort(key=lambda ev: (ev.round, ev.death_tick, ev.reload_tick))
    eligible_reload_count = len(eligible_reloads)
    deaths_during_reload_count = len(reload_death_events)
    reload_death_rate = (
        round(deaths_during_reload_count / eligible_reload_count, 4)
        if eligible_reload_count > 0
        else 0.0
    )

    if eligible_reload_count < cfg.min_reloads_for_signal:
        reload_status: SignalStatus = "insufficient_data"
        insufficient_notes.append(
            f"Mortes durante recarga: amostra ({eligible_reload_count} recarga(s) elegível(is)) "
            f"abaixo do mínimo conservador ({cfg.min_reloads_for_signal})."
        )
    elif (
        deaths_during_reload_count >= cfg.min_reload_deaths_for_notable
        and reload_death_rate >= cfg.reload_death_rate_threshold
    ):
        reload_status = "notable"
    else:
        reload_status = "ok"

    reload_evidence = [
        EvidenceItem(
            round=ev.round,
            tick=ev.death_tick,
            context=(
                f"Morte {ev.delta_s:.2f}s após iniciar recarga (reload@{ev.reload_tick}, "
                f"arma={ev.weapon}, local={ev.zone})"
            ),
            wp_swing=None,
        )
        for ev in reload_death_events[: cfg.max_evidence]
    ]

    reload_summary_text = (
        f"{deaths_during_reload_count}/{eligible_reload_count} recarga(s) seguida(s) de morte "
        f"na janela de {cfg.reload_window_s:.1f}s ({reload_death_rate:.1%})."
    )

    return DemoSignalsReport(
        demo_signals_schema_version=DEMO_SIGNALS_SCHEMA_VERSION,
        meta=DemoSignalsMeta(
            demo_sha256=raw.demo_sha256,
            map=raw.map,
            source=raw.source,
            tickrate=raw.tickrate,
            focus_steamid=raw.focus_steamid,
            rounds_valid=raw.rounds_valid,
        ),
        utility_lost_on_death=UtilityLostOnDeathSummary(
            status=util_status,
            eligible_deaths=eligible_death_count,
            deaths_with_utility=deaths_with_utility,
            death_with_utility_rate=death_with_utility_rate,
            total_utilities_lost=total_utilities_lost,
            avg_utilities_when_lost=avg_when_lost,
            by_type=UtilityLostCounts(**counts),
            min_samples=cfg.min_deaths_for_utility,
            threshold_rate=cfg.utility_death_rate_threshold,
            summary=util_summary_text,
            events=util_events,
            evidence=util_evidence,
        ),
        deaths_during_reload=ReloadDeathsSummary(
            status=reload_status,
            window_s=cfg.reload_window_s,
            eligible_reloads=eligible_reload_count,
            deaths_during_reload=deaths_during_reload_count,
            reload_death_rate=reload_death_rate,
            min_samples=cfg.min_reloads_for_signal,
            threshold_rate=cfg.reload_death_rate_threshold,
            summary=reload_summary_text,
            events=reload_death_events,
            evidence=reload_evidence,
        ),
        insufficient_data_notes=insufficient_notes,
    )


def _parse_signal_events(parser: Any, available_events: set[str]) -> list[CanonicalEvent]:
    target_names = [
        name
        for name in _SIGNAL_EVENTS
        if (not available_events) or (name in available_events) or (name in _SYNTHETIC_EVENT_NAMES)
    ]

    raw_pairs: list[tuple[str, list[dict[str, Any]]]] = []
    parsed_in_single_pass = False
    for extra_kwargs in ({"other": ["is_warmup_period", "total_rounds_played"]}, {}):
        try:
            pairs = parser.parse_events(target_names, **extra_kwargs)
            raw_pairs = [(name, _to_records(df)) for name, df in pairs]
            parsed_in_single_pass = True
            break
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException:
            continue

    if not parsed_in_single_pass:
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


def extract_raw_demo_signals(
    demo_path: str | Path,
    *,
    focus_steamid: str,
) -> RawDemoSignals:
    """Extrai diretamente de um .dem os eventos e ticks mínimos de inventário/recarga do foco."""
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

    sorted_events = _parse_signal_events(parser, available_events)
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

    focus_death_events: list[CanonicalEvent] = []
    focus_reload_events: list[CanonicalEvent] = []
    focus_interrupt_raw: list[RawInterruptEvent] = []
    focus_disconnect_ticks: list[int] = []

    for ev in sorted_events:
        if ev.name == "player_death":
            vic_name = _clean_record_str(ev.data.get("user_name"))
            vic_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=vic_name or None)
            if vic_sid == focus_sid:
                focus_death_events.append(ev)
        elif ev.name == "weapon_reload":
            u_name = _clean_record_str(ev.data.get("user_name"))
            u_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=u_name or None)
            if u_sid == focus_sid:
                focus_reload_events.append(ev)
        elif ev.name == "weapon_fire":
            u_name = _clean_record_str(ev.data.get("user_name"))
            u_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=u_name or None)
            if u_sid != focus_sid:
                continue
            wpn = normalize_weapon_name(_clean_record_str(ev.data.get("weapon")))
            if not is_firearm(wpn):
                continue
            rnd_n = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
            if rnd_n is not None:
                focus_interrupt_raw.append(
                    RawInterruptEvent(round=rnd_n, tick=ev.tick, kind="fire", item=wpn)
                )
        elif ev.name == "item_equip":
            u_name = _clean_record_str(ev.data.get("user_name"))
            u_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=u_name or None)
            if u_sid != focus_sid:
                continue
            rnd_n = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
            if rnd_n is not None:
                focus_interrupt_raw.append(
                    RawInterruptEvent(
                        round=rnd_n,
                        tick=ev.tick,
                        kind="equip",
                        item=_clean_record_str(ev.data.get("item")),
                    )
                )
        elif ev.name == "player_disconnect":
            u_name = _clean_record_str(ev.data.get("user_name"))
            u_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=u_name or None)
            if u_sid == focus_sid:
                focus_disconnect_ticks.append(ev.tick)

    needed_ticks: set[int] = {int(r["freeze_end"]) for r in rounds_meta}
    for ev in focus_death_events:
        needed_ticks.add(max(0, ev.tick - 1))
        needed_ticks.add(ev.tick)

    tick_rows = _parse_ticks_resilient(
        parser,
        sorted(needed_ticks),
        base_props=["inventory", "active_weapon_name", "last_place_name", "is_connected", "team_num"],
    )
    focus_state_by_tick: dict[int, dict[str, Any]] = {}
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
        if r_sid == focus_sid:
            focus_state_by_tick[t_int] = row

    round_valid_map: dict[int, bool] = {}
    for rnd in rounds_meta:
        n = int(rnd["n"])
        fe = int(rnd["freeze_end"])
        end_tick = int(rnd["end"])
        st = focus_state_by_tick.get(fe)
        connected_at_fe = (
            st is not None
            and _is_player_connected(st.get("is_connected"), default=True)
            and _to_side(st.get("team_num")) is not None
        )
        disconnected_during = any(fe <= dt <= end_tick for dt in focus_disconnect_ticks)
        round_valid_map[n] = connected_at_fe and (not disconnected_during)

    rounds_valid_count = sum(1 for v in round_valid_map.values() if v)

    deaths_out: list[RawDeathSignal] = []
    for ev in focus_death_events:
        rnd_n = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
        if rnd_n is None:
            continue
        rnd_info = round_by_n[rnd_n]
        prev_tick = max(0, ev.tick - 1)
        st_prev = focus_state_by_tick.get(prev_tick, {})
        st_curr = focus_state_by_tick.get(ev.tick, {})

        # Em CS2/Source 2, inventory é esvaziado exatamente em death_tick; t-1 preserva os itens carregados.
        inv_items = _extract_inventory_list(st_prev.get("inventory"))
        if not inv_items:
            inv_items = _extract_inventory_list(st_curr.get("inventory"))

        active_wpn = (
            _clean_record_str(st_prev.get("active_weapon_name"))
            or _clean_record_str(st_curr.get("active_weapon_name"))
        )
        zone = (
            _clean_record_str(ev.data.get("user_last_place_name"))
            or _clean_record_str(st_prev.get("last_place_name"))
            or _clean_record_str(st_curr.get("last_place_name"))
        )

        deaths_out.append(
            RawDeathSignal(
                round=rnd_n,
                tick=ev.tick,
                zone=zone,
                active_weapon=active_wpn,
                inventory_items=inv_items,
                is_post_round=ev.tick > int(rnd_info["end"]),
                round_valid=round_valid_map.get(rnd_n, True),
            )
        )

    reloads_out: list[RawReloadEvent] = []
    for ev in focus_reload_events:
        rnd_n = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
        if rnd_n is None:
            continue
        rnd_info = round_by_n[rnd_n]
        reloads_out.append(
            RawReloadEvent(
                round=rnd_n,
                tick=ev.tick,
                is_post_round=ev.tick > int(rnd_info["end"]),
                round_valid=round_valid_map.get(rnd_n, True),
            )
        )

    return RawDemoSignals(
        demo_sha256=demo_sha256,
        map=map_name,
        source=source,
        tickrate=tickrate,
        focus_steamid=focus_sid,
        rounds_valid=rounds_valid_count,
        deaths=deaths_out,
        reloads=reloads_out,
        interrupts=focus_interrupt_raw,
    )


def analyze_demo_signals_from_file(
    demo_path: str | Path,
    focus_steamid: str,
    *,
    config: DemoSignalsConfig | None = None,
) -> DemoSignalsReport:
    """Extrai os sinais diretos da .dem e retorna o DemoSignalsReport validado."""
    raw = extract_raw_demo_signals(demo_path, focus_steamid=focus_steamid)
    return analyze_demo_signals(raw, config=config)


def format_demo_signals(report: DemoSignalsReport) -> str:
    """Formata o DemoSignalsReport para exibição clara no terminal."""
    u = report.utility_lost_on_death
    r = report.deaths_during_reload
    u_lbl = _STATUS_LABELS[u.status]
    r_lbl = _STATUS_LABELS[r.status]

    lines: list[str] = [
        "=== Sinais Diretos da Demo (Utilitárias na Morte e Recarga) ===",
        f"Utilitárias perdidas na morte [{u_lbl}]: {u.summary}",
    ]
    if u.deaths_with_utility > 0:
        lines.append(f"  Média quando morre com granadas: {u.avg_utilities_when_lost:.2f} por morte")
    if u.evidence:
        lines.append("  Evidências (top mortes com inventário carregado):")
        for ev in u.evidence:
            lines.append(f"    - R{ev.round} @ tick {ev.tick}: {ev.context}")

    lines.append(f"Mortes durante recarga [{r_lbl}]: {r.summary}")
    if r.evidence:
        lines.append("  Evidências:")
        for ev in r.evidence:
            lines.append(f"    - R{ev.round} @ tick {ev.tick}: {ev.context}")

    if report.insufficient_data_notes:
        lines.append("Notas de Amostra (Sinais da Demo):")
        for note in report.insufficient_data_notes:
            lines.append(f"  - {note}")

    return "\n".join(lines)


def export_demo_signals_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de DemoSignalsReport."""
    return DemoSignalsReport.model_json_schema()
