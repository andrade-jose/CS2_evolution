"""Camada L1: normalização determinística de eventos e ticks para o contrato JSON."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Literal

from cs2_agent.schema import (
    BombInfo,
    EngagementEvent,
    KillEvent,
    MatchMeta,
    MatchPayload,
    ParserInfo,
    PlayerInfo,
    RoundInfo,
    SCHEMA_VERSION,
    ShotEvent,
    Side,
    SourceType,
    TeamIntMap,
    UtilityEvent,
    Vec3,
)
from cs2_agent.weapons import (
    SCOPED_WEAPONS,
    compute_horizontal_speed,
    compute_min_speed_window,
    get_weapon_max_speed,
    is_firearm,
    normalize_weapon_name,
)

# Prioridade explícita intra-tick: garante player_hurt estritamente antes de player_death.
EVENT_PRIORITY: dict[str, int] = {
    "round_announce_match_start": 0,
    "begin_new_match": 0,
    "round_start": 1,
    "round_freeze_end": 2,
    "weapon_fire": 3,
    "player_blind": 4,
    "player_hurt": 5,
    "player_death": 6,
    "bomb_planted": 7,
    "flashbang_detonate": 8,
    "smokegrenade_detonate": 8,
    "hegrenade_detonate": 8,
    "inferno_startburn": 8,
    "round_end": 9,
    "round_officially_ended": 10,
    "player_disconnect": 11,
}

_ROUND_END_REASONS: dict[int, str] = {
    1: "target_bombed",
    2: "vip_escaped",
    3: "vip_assassinated",
    4: "terrorists_escaped",
    5: "cts_prevented_escape",
    6: "escaping_terrorists_neutralized",
    7: "bomb_defused",
    8: "cts_win",
    9: "terrorists_win",
    10: "round_draw",
    11: "all_hostages_rescued",
    12: "target_saved",
    13: "hostages_not_rescued",
    14: "terrorists_not_escaped",
    15: "vip_not_escaped",
    16: "game_commencing",
    17: "terrorists_surrender",
    18: "cts_surrender",
    19: "terrorists_planted",
    20: "cts_reached_hostage",
}

_UTILITY_EVENT_MAP: dict[str, str] = {
    "flashbang_detonate": "flash",
    "smokegrenade_detonate": "smoke",
    "hegrenade_detonate": "he",
    "inferno_startburn": "molotov",
}

_GRENADE_FIRE_COMPAT: dict[str, set[str]] = {
    "flash": {"flashbang"},
    "smoke": {"smokegrenade"},
    "he": {"hegrenade"},
    "molotov": {"molotov", "incgrenade"},
}


@dataclass(frozen=True)
class CanonicalEvent:
    """Evento bruto normalizado para ordenação determinística na camada L1."""

    name: str
    tick: int
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class RawDemoData:
    """Entrada bruta desacoplada do parser para permitir testes determinísticos."""

    demo_sha256: str
    parser_version: str
    game_build: int
    source: SourceType
    map_name: str
    tickrate: int
    focus_steamid: str
    events: list[CanonicalEvent]
    tick_states: list[dict[str, Any]] = field(default_factory=list)
    parser_name: str = "demoparser2"


def sort_tick_events(events: list[CanonicalEvent]) -> list[CanonicalEvent]:
    """Ordena eventos por tick e prioridade canônica, preservando ordem estável."""
    indexed = list(enumerate(events))
    indexed.sort(key=lambda pair: (pair[1].tick, EVENT_PRIORITY.get(pair[1].name, 99), pair[0]))
    return [pair[1] for pair in indexed]


def normalize_steamid(raw_sid: Any, *, name: str | None = None, is_bot: bool = False) -> tuple[str | None, bool]:
    """Normaliza um SteamID; retorna (sid, bot_flag)."""
    if is_bot:
        bot_label = (name or "bot").strip() or "bot"
        return f"bot:{bot_label}", True

    if raw_sid is None:
        if name:
            return f"bot:{name.strip()}", True
        return None, False

    if isinstance(raw_sid, float):
        if math.isnan(raw_sid) or raw_sid <= 0:
            return (f"bot:{name.strip()}", True) if name else (None, False)
        sid_str = str(int(raw_sid))
    elif isinstance(raw_sid, int):
        if raw_sid <= 0:
            return (f"bot:{name.strip()}", True) if name else (None, False)
        sid_str = str(raw_sid)
    else:
        sid_str = str(raw_sid).strip()
        if sid_str.endswith(".0") and sid_str[:-2].isdigit():
            sid_str = sid_str[:-2]
        if not sid_str or sid_str == "0" or sid_str.lower() in {"nan", "none", "bot"}:
            return (f"bot:{name.strip()}", True) if name else (None, False)

    # SteamIDs de bots no CS2 às vezes vêm como números muito pequenos (< 100000)
    if sid_str.isdigit() and len(sid_str) < 10 and name:
        return f"bot:{name.strip()}", True

    return sid_str, False


def _to_side(raw_team: Any) -> Side | None:
    if raw_team is None:
        return None
    if isinstance(raw_team, float) and math.isnan(raw_team):
        return None
    if isinstance(raw_team, (int, float)):
        val = int(raw_team)
        if val == 3:
            return "CT"
        if val == 2:
            return "T"
        return None
    text = str(raw_team).strip().upper()
    if text in {"CT", "3", "COUNTERTERRORIST", "COUNTER-TERRORIST"}:
        return "CT"
    if text in {"T", "2", "TERRORIST", "TERRORISTS"}:
        return "T"
    return None


def _opposite_side(side: Side) -> Side:
    return "T" if side == "CT" else "CT"


def _to_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, float) and math.isnan(value):
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(int(value))
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "sim"}:
        return True
    if text in {"0", "false", "no", "nao", "não", ""}:
        return False
    return default


def _is_player_connected(value: Any, *, default: bool = True) -> bool:
    """Interpreta is_connected: booleano Python ou enum PlayerConnectedState do Source 2 (0=conectado)."""
    if value is None:
        return default
    if isinstance(value, bool) or type(value).__name__ in {"bool", "bool_"}:
        return bool(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return default
        return int(value) == 0
    if isinstance(value, int) or hasattr(value, "__index__"):
        try:
            return int(value) == 0
        except (TypeError, ValueError):
            return default
    text = str(value).strip().lower()
    if not text or text == "nan":
        return default
    if text in {"true", "yes", "sim", "connected", "playerconnected"}:
        return True
    if text in {"false", "no", "nao", "não", "disconnected", "playerdisconnected"}:
        return False
    if text.isdigit():
        return int(text) == 0
    return default


def _to_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, float) and math.isnan(value):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _finite_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return num


def _state_horizontal_speed(
    state: dict[str, Any] | None,
    prev_state: dict[str, Any] | None,
    tickrate: int,
) -> float | None:
    """Obtém velocidade horizontal 2D de um snapshot de tick, evitando tratar NaN como 0."""
    if not state:
        return None
    vx = _finite_float(state.get("velocity_X"))
    vy = _finite_float(state.get("velocity_Y"))
    if vx is not None and vy is not None:
        return compute_horizontal_speed(vx, vy)

    scalar_vel = _finite_float(state.get("velocity"))
    if scalar_vel is not None:
        return abs(scalar_vel)

    if prev_state:
        t_curr = _to_int(state.get("tick"), -1)
        t_prev = _to_int(prev_state.get("tick"), -1)
        delta_tick = t_curr - t_prev
        if delta_tick > 0:
            x1 = _finite_float(state.get("X"))
            y1 = _finite_float(state.get("Y"))
            x0 = _finite_float(prev_state.get("X"))
            y0 = _finite_float(prev_state.get("Y"))
            if x1 is not None and y1 is not None and x0 is not None and y0 is not None:
                return compute_horizontal_speed(
                    (x1 - x0) * tickrate / delta_tick,
                    (y1 - y0) * tickrate / delta_tick,
                )
    return None


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return num


def _to_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, float) and math.isnan(value):
        return default
    return str(value).strip()


def _extract_vec3(row: dict[str, Any], prefix: str = "") -> Vec3 | None:
    x_key = f"{prefix}X"
    y_key = f"{prefix}Y"
    z_key = f"{prefix}Z"
    if x_key in row and y_key in row and z_key in row:
        x, y, z = row[x_key], row[y_key], row[z_key]
        if x is not None and y is not None and z is not None:
            fx, fy, fz = _to_float(x), _to_float(y), _to_float(z)
            return (round(fx, 2), round(fy, 2), round(fz, 2))
    return None


def _normalize_reason(raw_reason: Any) -> str:
    if raw_reason is None:
        return "unknown"
    if isinstance(raw_reason, (int, float)) and not (
        isinstance(raw_reason, float) and math.isnan(raw_reason)
    ):
        return _ROUND_END_REASONS.get(int(raw_reason), f"reason_{int(raw_reason)}")
    text = str(raw_reason).strip().lower().replace(" ", "_")
    if text.isdigit():
        code = int(text)
        return _ROUND_END_REASONS.get(code, f"reason_{code}")
    return text or "unknown"


def _normalize_site(raw_site: Any) -> Literal["A", "B"] | None:
    if raw_site is None:
        return None
    if isinstance(raw_site, float) and math.isnan(raw_site):
        return None
    text = re.sub(r"[\s_-]+", " ", str(raw_site).strip().lower())
    if text in {"a", "bombsitea", "bombsite a", "site a", "a site"}:
        return "A"
    if text in {"b", "bombsiteb", "bombsite b", "site b", "b site"}:
        return "B"
    return None


def _parse_site_id(raw_site: Any) -> int | None:
    if raw_site is None or isinstance(raw_site, bool) or type(raw_site).__name__ in {"bool", "bool_"}:
        return None
    if isinstance(raw_site, float):
        if math.isnan(raw_site) or math.isinf(raw_site):
            return None
        return int(raw_site)
    if isinstance(raw_site, int) or hasattr(raw_site, "__index__"):
        try:
            return int(raw_site)
        except (TypeError, ValueError):
            return None
    text = str(raw_site).strip()
    if text.isdigit():
        return int(text)
    return None


def is_enemy_in_fov(
    observer_pos: Vec3 | None,
    pitch: float | None,
    yaw: float | None,
    enemy_positions: list[Vec3],
    *,
    fov_deg: float = 90.0,
) -> bool:
    """Verifica se algum inimigo está dentro do cone angular de visão (FOV) do observador."""
    if observer_pos is None or yaw is None or not enemy_positions:
        return False

    pitch_val = 0.0 if pitch is None else float(pitch)
    yaw_rad = math.radians(float(yaw))
    pitch_rad = math.radians(pitch_val)

    # Sistema de coordenadas Source 2: yaw=0 -> +X, pitch positivo olha para baixo (-Z).
    cos_pitch = math.cos(pitch_rad)
    fwd_x = cos_pitch * math.cos(yaw_rad)
    fwd_y = cos_pitch * math.sin(yaw_rad)
    fwd_z = -math.sin(pitch_rad)

    cos_half_fov = math.cos(math.radians(fov_deg / 2.0))

    ox, oy, oz = observer_pos
    for ex, ey, ez in enemy_positions:
        dx = ex - ox
        dy = ey - oy
        dz = ez - oz
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        if dist < 1e-6:
            return True
        dot = (dx * fwd_x + dy * fwd_y + dz * fwd_z) / dist
        if dot >= cos_half_fov:
            return True
    return False


def _infer_side_for_round(round_n: int, start_side: Side) -> Side:
    """Fallback para lado do jogador foco quando desconectado, cobrindo MR12 e OT MR3."""
    if round_n <= 12:
        return start_side
    if round_n <= 24:
        return _opposite_side(start_side)
    # Overtime MR3 no CS2: 1º half do OT mantém o lado do 2º half (oposto ao start_side)
    # e alterna a cada 3 rounds.
    ot_half_index = (round_n - 25) // 3
    return _opposite_side(start_side) if ot_half_index % 2 == 0 else start_side


def _find_match_start_tick(sorted_events: list[CanonicalEvent]) -> int:
    """Identifica o tick real de início da partida, descartando warmup e knife round."""
    # Verifica se há round_end válido após cada marcador de início de partida.
    round_end_ticks = [
        ev.tick
        for ev in sorted_events
        if ev.name == "round_end" and not _to_bool(ev.data.get("is_warmup_period"), False)
    ]
    max_round_end_tick = max(round_end_ticks, default=-1)

    announce_ticks = [
        ev.tick
        for ev in sorted_events
        if ev.name in {"round_announce_match_start", "begin_new_match"}
        and not _to_bool(ev.data.get("is_warmup_period"), False)
        and (max_round_end_tick < 0 or ev.tick <= max_round_end_tick)
    ]
    if announce_ticks:
        return announce_ticks[-1]

    # Fallback para demos sem announce: se total_rounds_played voltar a 0 após rounds anteriores,
    # considera o último reset (descartando knife round prévio).
    last_reset_tick = 0
    saw_positive_rounds = False
    for ev in sorted_events:
        if _to_bool(ev.data.get("is_warmup_period"), False):
            continue
        if ev.name == "round_start":
            trp = ev.data.get("total_rounds_played")
            if trp is not None:
                trp_int = _to_int(trp, 0)
                if trp_int > 0:
                    saw_positive_rounds = True
                elif trp_int == 0 and saw_positive_rounds:
                    last_reset_tick = ev.tick
    return last_reset_tick


def _index_tick_states(
    tick_states: list[dict[str, Any]],
) -> tuple[dict[int, dict[str, dict[str, Any]]], dict[str, dict[str, Any]]]:
    """Indexa estados por (tick -> steamid -> state) e registra metadados por jogador."""
    by_tick: dict[int, dict[str, dict[str, Any]]] = {}
    player_names: dict[str, dict[str, Any]] = {}

    for raw in tick_states:
        tick = _to_int(raw.get("tick"), -1)
        if tick < 0:
            continue
        name = _to_str(raw.get("name"))
        is_bot = _to_bool(raw.get("is_bot"), False)
        sid, bot_flag = normalize_steamid(raw.get("steamid"), name=name, is_bot=is_bot)
        if sid is None:
            continue

        state = dict(raw)
        state["sid"] = sid
        state["bot"] = bot_flag
        state["name"] = name or player_names.get(sid, {}).get("name", sid)
        by_tick.setdefault(tick, {})[sid] = state

        info = player_names.setdefault(sid, {"name": state["name"], "bot": bot_flag})
        if name:
            info["name"] = name
        info["bot"] = info["bot"] or bot_flag

    return by_tick, player_names


def _extract_raw_rounds(
    events: list[CanonicalEvent],
    match_start_tick: int,
) -> list[dict[str, Any]]:
    """Agrupa round_start / round_freeze_end / round_end em rounds completos pós-warmup."""
    candidate_rounds: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for ev in events:
        if _to_bool(ev.data.get("is_warmup_period"), False):
            continue

        if ev.name == "round_start":
            # Se houver um round anterior aberto sem round_end, descartamos o incompleto.
            current = {
                "start": ev.tick,
                "freeze_end": None,
                "end": None,
                "winner": None,
                "reason": "unknown",
            }
        elif ev.name == "round_freeze_end":
            if current is None:
                current = {
                    "start": ev.tick,
                    "freeze_end": ev.tick,
                    "end": None,
                    "winner": None,
                    "reason": "unknown",
                }
            elif current["freeze_end"] is None:
                current["freeze_end"] = ev.tick
        elif ev.name == "round_end":
            if current is None:
                continue
            winner = _to_side(ev.data.get("winner"))
            if winner is None:
                # Round empate / restart / faca cancelada
                current = None
                continue
            current["end"] = ev.tick
            if current["freeze_end"] is None:
                current["freeze_end"] = current["start"]
            if current["freeze_end"] > current["end"]:
                current["freeze_end"] = current["end"]
            current["winner"] = winner
            current["reason"] = _normalize_reason(ev.data.get("reason"))
            candidate_rounds.append(current)
            current = None

    if match_start_tick > 0:
        rounds = [rnd for rnd in candidate_rounds if rnd["end"] > match_start_tick]
    else:
        rounds = candidate_rounds

    # Garante monotonicidade start >= prev_end caso algum evento tenha coincidido no tick.
    for idx in range(1, len(rounds)):
        if rounds[idx]["start"] < rounds[idx - 1]["end"]:
            rounds[idx]["start"] = rounds[idx - 1]["end"]
            if rounds[idx]["freeze_end"] < rounds[idx]["start"]:
                rounds[idx]["freeze_end"] = rounds[idx]["start"]

    return rounds


def _resolve_event_actor(
    ev_data: dict[str, Any],
    sid_key: str,
    name_key: str,
    bot_key: str | None = None,
) -> tuple[str | None, bool]:
    raw_sid = ev_data.get(sid_key)
    raw_name = _to_str(ev_data.get(name_key)) or None
    raw_bot = _to_bool(ev_data.get(bot_key), False) if bot_key else False
    return normalize_steamid(raw_sid, name=raw_name, is_bot=raw_bot)


def _find_round_for_tick(
    tick: int,
    rounds_meta: list[dict[str, Any]],
    *,
    include_post_round_until_next_start: bool = False,
) -> int | None:
    for idx, rnd in enumerate(rounds_meta):
        start_bound = rnd["freeze_end"]
        if include_post_round_until_next_start:
            end_bound = rounds_meta[idx + 1]["start"] if idx + 1 < len(rounds_meta) else float("inf")
            if start_bound <= tick < end_bound:
                return rnd["n"]
        else:
            if start_bound <= tick <= rnd["end"]:
                return rnd["n"]
    return None


def _build_players(
    rounds_meta: list[dict[str, Any]],
    by_tick: dict[int, dict[str, dict[str, Any]]],
    tick_player_meta: dict[str, dict[str, Any]],
    events: list[CanonicalEvent],
    focus_sid: str,
) -> list[PlayerInfo]:
    """Constrói a lista determinística de jogadores com start_side e flag bot."""
    player_start_side: dict[str, Side] = {}
    player_name: dict[str, str] = {sid: meta["name"] for sid, meta in tick_player_meta.items()}
    player_bot: dict[str, bool] = {sid: bool(meta["bot"]) for sid, meta in tick_player_meta.items()}

    # 1. Descobrir start_side pelos snapshots dos rounds em ordem
    for rnd in rounds_meta:
        freeze_tick = rnd["freeze_end"]
        snapshot = by_tick.get(freeze_tick, {})
        for sid, state in snapshot.items():
            side = _to_side(state.get("team_num"))
            if side is not None and sid not in player_start_side:
                player_start_side[sid] = side if rnd["n"] <= 12 else _infer_initial_from_round(rnd["n"], side)

    # 2. Complementar com jogadores presentes em kills caso falte snapshot de freeze_end
    for ev in events:
        if ev.name != "player_death":
            continue
        for sid_k, name_k, team_k in (
            ("user_steamid", "user_name", "user_team_num"),
            ("attacker_steamid", "attacker_name", "attacker_team_num"),
        ):
            sid, is_bot = _resolve_event_actor(ev.data, sid_k, name_k)
            if sid is None:
                continue
            player_bot[sid] = player_bot.get(sid, False) or is_bot
            if ev.data.get(name_k):
                player_name.setdefault(sid, _to_str(ev.data.get(name_k), sid))
            if sid not in player_start_side:
                side = _to_side(ev.data.get(team_k))
                if side is not None:
                    player_start_side[sid] = side

    # Garantir presença do focus_steamid caso tenha estado registrado em snapshots
    if focus_sid not in player_start_side and focus_sid in tick_player_meta:
        for tick in sorted(by_tick):
            st = by_tick[tick].get(focus_sid)
            if st is not None:
                side = _to_side(st.get("team_num"))
                if side is not None:
                    player_start_side[focus_sid] = side
                    break

    players: list[PlayerInfo] = []
    for sid, start_side in player_start_side.items():
        players.append(
            PlayerInfo(
                sid=sid,
                name=player_name.get(sid, sid),
                start_side=start_side,
                bot=player_bot.get(sid, False),
            )
        )

    players.sort(key=lambda p: (0 if p.start_side == "CT" else 1, p.sid))
    return players


def _infer_initial_from_round(round_n: int, observed_side: Side) -> Side:
    """Infere o start_side caso o jogador tenha entrado apenas em um round posterior."""
    if round_n <= 12:
        return observed_side
    if round_n <= 24:
        return _opposite_side(observed_side)
    ot_half_index = (round_n - 25) // 3
    return _opposite_side(observed_side) if ot_half_index % 2 == 0 else observed_side


def _player_side_at_tick(
    sid: str,
    tick: int,
    by_tick: dict[int, dict[str, dict[str, Any]]],
    fallback_side: Side | None = None,
) -> Side | None:
    st = by_tick.get(tick, {}).get(sid)
    if st is not None:
        side = _to_side(st.get("team_num"))
        if side is not None:
            return side
    return fallback_side


def _extract_state_pos_and_zone(
    sid: str | None,
    tick: int,
    by_tick: dict[int, dict[str, dict[str, Any]]],
    ev_data: dict[str, Any],
    ev_prefix: str,
) -> tuple[Vec3 | None, str]:
    pos = _extract_vec3(ev_data, prefix=ev_prefix)
    zone = _to_str(ev_data.get(f"{ev_prefix}last_place_name"))
    if sid is not None:
        st = by_tick.get(tick, {}).get(sid)
        if st is not None:
            if pos is None:
                pos = _extract_vec3(st)
            if not zone:
                zone = _to_str(st.get("last_place_name"))
    return pos, zone


def normalize_demo(raw: RawDemoData) -> MatchPayload:
    """Executa a camada L1 pura sobre RawDemoData e retorna MatchPayload validado."""
    focus_sid, _ = normalize_steamid(raw.focus_steamid)
    if focus_sid is None:
        raise ValueError("focus_steamid inválido ou vazio")

    sorted_events = sort_tick_events(raw.events)
    by_tick, tick_player_meta = _index_tick_states(raw.tick_states)
    match_start_tick = _find_match_start_tick(sorted_events)

    raw_rounds = _extract_raw_rounds(sorted_events, match_start_tick)
    rounds_meta: list[dict[str, Any]] = []
    for idx, rnd in enumerate(raw_rounds, start=1):
        rnd_copy = dict(rnd)
        rnd_copy["n"] = idx
        rounds_meta.append(rnd_copy)

    players = _build_players(rounds_meta, by_tick, tick_player_meta, sorted_events, focus_sid)
    player_start_sides = {p.sid: p.start_side for p in players}
    focus_start_side: Side = player_start_sides.get(focus_sid, "CT")

    # Mapear desconexões do jogador foco por round
    focus_disconnect_ticks = [
        ev.tick
        for ev in sorted_events
        if ev.name == "player_disconnect"
        and _resolve_event_actor(ev.data, "user_steamid", "user_name")[0] == focus_sid
    ]

    # Mapear entity IDs numéricos de bombsite (ex.: 337 -> "A", 336 -> "B") via last_place_name
    bomb_site_id_map: dict[int, Literal["A", "B"]] = {}
    for ev in sorted_events:
        if ev.name != "bomb_planted":
            continue
        site_id = _parse_site_id(ev.data.get("site"))
        if site_id is None:
            continue
        planter_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
        planter_place = (
            by_tick.get(ev.tick, {}).get(planter_sid, {}).get("last_place_name")
            if planter_sid
            else None
        )
        resolved = _normalize_site(ev.data.get("user_last_place_name")) or _normalize_site(
            planter_place
        )
        if resolved is not None and site_id not in bomb_site_id_map:
            bomb_site_id_map[site_id] = resolved

    # Construir RoundInfo
    rounds_out: list[RoundInfo] = []
    round_by_n: dict[int, dict[str, Any]] = {}
    for rnd in rounds_meta:
        n = rnd["n"]
        freeze_end = rnd["freeze_end"]
        end_tick = rnd["end"]
        freeze_states = by_tick.get(freeze_end, {})

        # Economia dos times e lado do jogador foco em freeze_end
        eq_ct = 0
        eq_t = 0
        for st in freeze_states.values():
            side = _to_side(st.get("team_num"))
            equip = _to_int(st.get("current_equip_value"), 0)
            if side == "CT":
                eq_ct += equip
            elif side == "T":
                eq_t += equip

        focus_state = freeze_states.get(focus_sid)
        focus_side: Side | None = (
            _to_side(focus_state.get("team_num")) if focus_state is not None else None
        )
        focus_connected_at_freeze = (
            focus_state is not None
            and _is_player_connected(focus_state.get("is_connected"), default=True)
            and focus_side is not None
        )
        if focus_side is None:
            # Tenta qualquer tick do próprio round antes do fallback matemático
            for t in range(freeze_end, end_tick + 1):
                st_round = by_tick.get(t, {}).get(focus_sid)
                if st_round is not None:
                    focus_side = _to_side(st_round.get("team_num"))
                    if focus_side is not None:
                        break
        if focus_side is None:
            focus_side = _infer_side_for_round(n, focus_start_side)

        disconnected_during_round = any(
            freeze_end <= dt <= end_tick for dt in focus_disconnect_ticks
        )
        focus_disconnected = (not focus_connected_at_freeze) or disconnected_during_round

        # Bomba plantada no round
        plant_tick: int | None = None
        plant_site: Literal["A", "B"] | None = None
        for ev in sorted_events:
            if ev.name == "bomb_planted" and freeze_end <= ev.tick <= end_tick:
                plant_tick = ev.tick
                planter_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
                planter_place = (
                    by_tick.get(ev.tick, {}).get(planter_sid, {}).get("last_place_name")
                    if planter_sid
                    else None
                )
                site_id = _parse_site_id(ev.data.get("site"))
                plant_site = (
                    _normalize_site(ev.data.get("site"))
                    or _normalize_site(ev.data.get("user_last_place_name"))
                    or _normalize_site(planter_place)
                    or (bomb_site_id_map.get(site_id) if site_id is not None else None)
                )
                break

        rnd["focus_side"] = focus_side
        round_by_n[n] = rnd

        rounds_out.append(
            RoundInfo(
                n=n,
                start=rnd["start"],
                freeze_end=freeze_end,
                end=end_tick,
                winner=rnd["winner"],
                reason=rnd["reason"],
                eq=TeamIntMap(CT=eq_ct, T=eq_t),
                bomb=BombInfo(plant_tick=plant_tick, site=plant_site),
                focus_side=focus_side,
                focus_disconnected=focus_disconnected,
            )
        )

    # Indexar eventos relevantes por round e por tick
    hurt_events_by_tick: dict[int, list[CanonicalEvent]] = {}
    for ev in sorted_events:
        if ev.name == "player_hurt":
            hurt_events_by_tick.setdefault(ev.tick, []).append(ev)

    # 1) Kills: intervalo [freeze_end, next_round.start) para reconciliação exata com placar do jogo
    raw_kills_by_round: dict[int, list[CanonicalEvent]] = {}
    for ev in sorted_events:
        if ev.name != "player_death":
            continue
        rnd_n = _find_round_for_tick(
            ev.tick, rounds_meta, include_post_round_until_next_start=True
        )
        if rnd_n is not None:
            raw_kills_by_round.setdefault(rnd_n, []).append(ev)

    kills_out: list[KillEvent] = []
    for rnd in rounds_meta:
        rnd_n = rnd["n"]
        rnd_kills = raw_kills_by_round.get(rnd_n, [])[:10]
        if not rnd_kills:
            continue

        # Descobre contagem inicial de vivos em freeze_end (fallback para 5 por lado)
        freeze_states = by_tick.get(rnd["freeze_end"], {})
        ct_from_snap = sum(
            1
            for st in freeze_states.values()
            if _to_side(st.get("team_num")) == "CT" and _to_bool(st.get("is_alive"), True)
        )
        t_from_snap = sum(
            1
            for st in freeze_states.values()
            if _to_side(st.get("team_num")) == "T" and _to_bool(st.get("is_alive"), True)
        )

        # Quantas mortes ocorrem por lado neste round
        ct_deaths = 0
        t_deaths = 0
        resolved_kills: list[tuple[CanonicalEvent, str | None, str, Side]] = []
        for kev in rnd_kills:
            vic_sid, _ = _resolve_event_actor(kev.data, "user_steamid", "user_name")
            if vic_sid is None:
                continue
            att_sid, _ = _resolve_event_actor(kev.data, "attacker_steamid", "attacker_name")
            vic_side = _to_side(kev.data.get("user_team_num")) or _player_side_at_tick(
                vic_sid,
                kev.tick,
                by_tick,
                fallback_side=_infer_side_for_round(
                    rnd_n, player_start_sides.get(vic_sid, "T")
                ),
            )
            if vic_side == "CT":
                ct_deaths += 1
            else:
                t_deaths += 1
            resolved_kills.append((kev, att_sid, vic_sid, vic_side or "T"))

        ct_alive = min(5, max(ct_from_snap if ct_from_snap > 0 else 5, ct_deaths))
        t_alive = min(5, max(t_from_snap if t_from_snap > 0 else 5, t_deaths))

        for kev, att_sid, vic_sid, vic_side in resolved_kills:
            # Garante ao menos 1 vivo antes da morte
            if ct_alive + t_alive < 1:
                if vic_side == "CT":
                    ct_alive = 1
                else:
                    t_alive = 1

            alive_before = TeamIntMap(CT=ct_alive, T=t_alive)

            ast_raw_sid, _ = _resolve_event_actor(
                kev.data, "assister_steamid", "assister_name"
            )
            is_flash_assist = _to_bool(kev.data.get("assistedflash"), False)
            ast_sid = None if is_flash_assist else ast_raw_sid
            flash_ast_sid = ast_raw_sid if is_flash_assist else None

            if att_sid == vic_sid:
                att_sid_out: str | None = None
            else:
                att_sid_out = att_sid

            att_pos, att_zone = _extract_state_pos_and_zone(
                att_sid_out, kev.tick, by_tick, kev.data, "attacker_"
            )
            vic_pos, vic_zone = _extract_state_pos_and_zone(
                vic_sid, kev.tick, by_tick, kev.data, "user_"
            )
            if vic_pos is None:
                vic_pos = (0.0, 0.0, 0.0)

            kills_out.append(
                KillEvent(
                    t=kev.tick,
                    r=rnd_n,
                    att=att_sid_out,
                    vic=vic_sid,
                    ast=ast_sid,
                    flash_ast=flash_ast_sid,
                    wpn=normalize_weapon_name(_to_str(kev.data.get("weapon"))),
                    hs=_to_bool(kev.data.get("headshot"), False),
                    pen=_to_int(kev.data.get("penetrated"), 0),
                    smoke=_to_bool(kev.data.get("thrusmoke"), False),
                    att_blind=_to_bool(kev.data.get("attackerblind"), False),
                    alive=alive_before,
                    att_pos=att_pos,
                    vic_pos=vic_pos,
                    att_zone=att_zone if att_sid_out is not None else None,
                    vic_zone=vic_zone,
                )
            )

            if vic_side == "CT":
                ct_alive = max(0, ct_alive - 1)
            else:
                t_alive = max(0, t_alive - 1)

    # 2) Shots (somente jogador foco, dentro de [freeze_end, end], somente armas de fogo)
    shots_out: list[ShotEvent] = []
    for ev in sorted_events:
        if ev.name != "weapon_fire":
            continue
        shooter_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
        if shooter_sid != focus_sid:
            continue
        rnd_n = _find_round_for_tick(
            ev.tick, rounds_meta, include_post_round_until_next_start=False
        )
        if rnd_n is None:
            continue

        wpn = normalize_weapon_name(_to_str(ev.data.get("weapon")))
        if not is_firearm(wpn):
            continue

        tick_t = ev.tick
        state_t = by_tick.get(tick_t, {}).get(focus_sid, {})
        state_prev = by_tick.get(tick_t - 1, {}).get(focus_sid)
        state_prev2 = by_tick.get(tick_t - 2, {}).get(focus_sid)

        spd_t = _state_horizontal_speed(state_t, state_prev, raw.tickrate)
        if spd_t is None:
            ev_vx = _finite_float(ev.data.get("user_velocity_X"))
            ev_vy = _finite_float(ev.data.get("user_velocity_Y"))
            if ev_vx is not None and ev_vy is not None:
                spd_t = compute_horizontal_speed(ev_vx, ev_vy)
            else:
                spd_t = 0.0

        spd_prev = _state_horizontal_speed(state_prev, state_prev2, raw.tickrate)
        spd_min = compute_min_speed_window(spd_prev, spd_t)

        raw_scoped = _to_bool(state_t.get("is_scoped", ev.data.get("user_is_scoped")), False)
        scoped = raw_scoped and (wpn in SCOPED_WEAPONS)
        spd_max_wpn = get_weapon_max_speed(wpn, scoped=scoped)

        duck = _to_bool(state_t.get("ducking", ev.data.get("user_ducking")), False)
        air = _to_bool(state_t.get("is_airborne", ev.data.get("user_is_airborne")), False)

        focus_side_rnd: Side = round_by_n[rnd_n]["focus_side"]
        enemy_side = _opposite_side(focus_side_rnd)

        obs_pos = _extract_vec3(state_t) or _extract_vec3(ev.data, prefix="user_")
        pitch = (
            _to_float(state_t.get("pitch"), 0.0)
            if "pitch" in state_t
            else (_to_float(ev.data.get("user_pitch"), 0.0) if "user_pitch" in ev.data else None)
        )
        yaw = (
            _to_float(state_t.get("yaw"), 0.0)
            if "yaw" in state_t
            else (_to_float(ev.data.get("user_yaw"), 0.0) if "user_yaw" in ev.data else None)
        )
        enemy_positions: list[Vec3] = []
        for sid, st in by_tick.get(tick_t, {}).items():
            if sid == focus_sid:
                continue
            if _to_side(st.get("team_num")) == enemy_side and _to_bool(st.get("is_alive"), True):
                epos = _extract_vec3(st)
                if epos is not None:
                    enemy_positions.append(epos)

        fov_deg = 40.0 if scoped else 90.0
        enemy_in_fov = is_enemy_in_fov(obs_pos, pitch, yaw, enemy_positions, fov_deg=fov_deg)

        hit = False
        for hev in hurt_events_by_tick.get(tick_t, []):
            att_h, _ = _resolve_event_actor(hev.data, "attacker_steamid", "attacker_name")
            vic_h, _ = _resolve_event_actor(hev.data, "user_steamid", "user_name")
            if att_h == focus_sid and vic_h is not None and vic_h != focus_sid:
                vic_h_side = _to_side(hev.data.get("user_team_num")) or _player_side_at_tick(
                    vic_h, tick_t, by_tick
                )
                if vic_h_side is None or vic_h_side == enemy_side:
                    hit = True
                    break

        shots_out.append(
            ShotEvent(
                t=tick_t,
                r=rnd_n,
                wpn=wpn,
                spd_min=spd_min,
                spd_max_wpn=spd_max_wpn,
                duck=duck,
                air=air,
                scoped=scoped,
                enemy_in_fov=enemy_in_fov,
                hit=hit,
            )
        )

    # 3) Engagements (somente jogador foco em [freeze_end, end])
    engagements_out = _extract_engagements(
        sorted_events=sorted_events,
        rounds_meta=rounds_meta,
        round_by_n=round_by_n,
        by_tick=by_tick,
        focus_sid=focus_sid,
        tickrate=raw.tickrate,
    )

    # 4) Utility ([freeze_end, end])
    utility_out = _extract_utility(
        sorted_events=sorted_events,
        rounds_meta=rounds_meta,
        by_tick=by_tick,
        player_start_sides=player_start_sides,
        tickrate=raw.tickrate,
    )

    return MatchPayload(
        schema_version=SCHEMA_VERSION,
        meta=MatchMeta(
            demo_sha256=raw.demo_sha256,
            parser=ParserInfo(name=raw.parser_name, version=raw.parser_version),
            game_build=max(0, int(raw.game_build)),
            source=raw.source,
            map=raw.map_name,
            tickrate=max(1, int(raw.tickrate)),
            focus_steamid=focus_sid,
            rounds_total=len(rounds_out),
        ),
        players=players,
        rounds=rounds_out,
        kills=kills_out,
        engagements=engagements_out,
        shots=shots_out,
        utility=utility_out,
    )


def _extract_engagements(
    *,
    sorted_events: list[CanonicalEvent],
    rounds_meta: list[dict[str, Any]],
    round_by_n: dict[int, dict[str, Any]],
    by_tick: dict[int, dict[str, dict[str, Any]]],
    focus_sid: str,
    tickrate: int,
) -> list[EngagementEvent]:
    gap_ticks = 5 * tickrate
    lookback_ticks = 3 * tickrate

    # Agrupa interações foco <-> oponente por (round, opp)
    interactions: dict[tuple[int, str], list[tuple[int, str, str, str]]] = {}
    for ev in sorted_events:
        if ev.name not in {"player_hurt", "player_death"}:
            continue
        rnd_n = _find_round_for_tick(
            ev.tick, rounds_meta, include_post_round_until_next_start=False
        )
        if rnd_n is None:
            continue

        att_sid, _ = _resolve_event_actor(ev.data, "attacker_steamid", "attacker_name")
        vic_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
        if att_sid is None or vic_sid is None or att_sid == vic_sid:
            continue

        focus_side: Side = round_by_n[rnd_n]["focus_side"]
        enemy_side = _opposite_side(focus_side)

        if att_sid == focus_sid:
            opp_sid = vic_sid
            opp_side = _to_side(ev.data.get("user_team_num")) or _player_side_at_tick(
                opp_sid, ev.tick, by_tick
            )
            actor = "focus"
        elif vic_sid == focus_sid:
            opp_sid = att_sid
            opp_side = _to_side(ev.data.get("attacker_team_num")) or _player_side_at_tick(
                opp_sid, ev.tick, by_tick
            )
            actor = "opp"
        else:
            continue

        # Ignora fogo amigo
        if opp_side is not None and opp_side != enemy_side:
            continue

        interactions.setdefault((rnd_n, opp_sid), []).append((ev.tick, ev.name, actor, opp_sid))

    sorted_ticks_available = sorted(by_tick)
    engagements: list[EngagementEvent] = []

    for (rnd_n, opp_sid), seq in interactions.items():
        rnd = round_by_n[rnd_n]
        groups: list[list[tuple[int, str, str, str]]] = []
        curr_group: list[tuple[int, str, str, str]] = []

        for item in seq:
            tick, ev_name, actor, _ = item
            if curr_group and (tick - curr_group[-1][0] > gap_ticks):
                groups.append(curr_group)
                curr_group = []
            curr_group.append(item)
            if ev_name == "player_death":
                groups.append(curr_group)
                curr_group = []
        if curr_group:
            groups.append(curr_group)

        for grp in groups:
            first_dmg_t = grp[0][0]
            first_dmg_by = "focus" if grp[0][2] == "focus" else "opp"

            outcome = "disengage"
            for _, ev_name, actor, _ in grp:
                if ev_name == "player_death":
                    outcome = "win" if actor == "focus" else "loss"
                    break

            focus_st = by_tick.get(first_dmg_t, {}).get(focus_sid, {})
            zone = _to_str(focus_st.get("last_place_name"))

            # Busca first_visible_t na janela [max(freeze_end, first_dmg_t - lookback_ticks), first_dmg_t]
            min_vis_tick = max(rnd["freeze_end"], first_dmg_t - lookback_ticks)
            first_visible_t: int | None = None
            for t in sorted_ticks_available:
                if t < min_vis_tick:
                    continue
                if t > first_dmg_t:
                    break
                tick_map = by_tick[t]
                f_st = tick_map.get(focus_sid)
                o_st = tick_map.get(opp_sid)
                if f_st is None or o_st is None:
                    continue
                f_pos = _extract_vec3(f_st)
                o_pos = _extract_vec3(o_st)
                if f_pos is None or o_pos is None:
                    continue
                if "yaw" not in f_st:
                    continue
                is_scoped = _to_bool(f_st.get("is_scoped"), False)
                fov = 40.0 if is_scoped else 90.0
                if is_enemy_in_fov(
                    f_pos,
                    _to_float(f_st.get("pitch"), 0.0),
                    _to_float(f_st.get("yaw"), 0.0),
                    [o_pos],
                    fov_deg=fov,
                ):
                    first_visible_t = t
                    break

            engagements.append(
                EngagementEvent(
                    r=rnd_n,
                    opp=opp_sid,
                    first_visible_t=first_visible_t,
                    first_dmg_t=first_dmg_t,
                    first_dmg_by=first_dmg_by,
                    outcome=outcome,
                    zone=zone,
                )
            )

    engagements.sort(key=lambda e: (e.r, e.first_dmg_t, e.opp))
    return engagements


def _extract_utility(
    *,
    sorted_events: list[CanonicalEvent],
    rounds_meta: list[dict[str, Any]],
    by_tick: dict[int, dict[str, dict[str, Any]]],
    player_start_sides: dict[str, Side],
    tickrate: int,
) -> list[UtilityEvent]:
    throw_window = 5 * tickrate
    molotov_window = 8 * tickrate

    # Coletar arremessos (weapon_fire de granadas), cegueiras e danos por utilitária
    grenade_fires: list[tuple[int, int, str, str]] = []
    blind_events: list[tuple[int, str, str, float]] = []
    util_hurts: list[tuple[int, str, str, str, int]] = []

    for idx, ev in enumerate(sorted_events):
        rnd_n = _find_round_for_tick(
            ev.tick, rounds_meta, include_post_round_until_next_start=False
        )
        if rnd_n is None:
            continue
        if ev.name == "weapon_fire":
            by_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
            wpn = normalize_weapon_name(_to_str(ev.data.get("weapon")))
            if by_sid and wpn in {"flashbang", "smokegrenade", "hegrenade", "molotov", "incgrenade"}:
                grenade_fires.append((idx, ev.tick, by_sid, wpn))
        elif ev.name == "player_blind":
            att_sid, _ = _resolve_event_actor(ev.data, "attacker_steamid", "attacker_name")
            vic_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
            dur = _to_float(ev.data.get("blind_duration"), 0.0)
            if att_sid and vic_sid and dur > 0.0:
                blind_events.append((ev.tick, att_sid, vic_sid, dur))
        elif ev.name == "player_hurt":
            att_sid, _ = _resolve_event_actor(ev.data, "attacker_steamid", "attacker_name")
            vic_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
            wpn = normalize_weapon_name(_to_str(ev.data.get("weapon")))
            dmg = _to_int(ev.data.get("dmg_health"), 0)
            if att_sid and vic_sid and dmg > 0 and wpn in {"hegrenade", "molotov", "incgrenade"}:
                util_hurts.append((ev.tick, att_sid, vic_sid, wpn, dmg))

    used_fire_indices: set[int] = set()
    used_hurt_indices: set[int] = set()
    used_blind_indices: set[int] = set()
    utilities: list[UtilityEvent] = []

    for ev in sorted_events:
        util_type = _UTILITY_EVENT_MAP.get(ev.name)
        if util_type is None:
            continue
        rnd_n = _find_round_for_tick(
            ev.tick, rounds_meta, include_post_round_until_next_start=False
        )
        if rnd_n is None:
            continue
        by_sid, _ = _resolve_event_actor(ev.data, "user_steamid", "user_name")
        if by_sid is None:
            continue

        det_t = ev.tick
        det_pos = _extract_vec3(ev.data) or (
            round(_to_float(ev.data.get("x")), 2),
            round(_to_float(ev.data.get("y")), 2),
            round(_to_float(ev.data.get("z")), 2),
        )

        # Associar tick de arremesso t
        throw_t = det_t
        compat_wpns = _GRENADE_FIRE_COMPAT[util_type]
        for f_idx, f_tick, f_sid, f_wpn in reversed(grenade_fires):
            if f_idx in used_fire_indices:
                continue
            if f_sid == by_sid and f_wpn in compat_wpns and (det_t - throw_window) <= f_tick <= det_t:
                throw_t = f_tick
                used_fire_indices.add(f_idx)
                break

        by_side = _to_side(ev.data.get("user_team_num")) or _player_side_at_tick(
            by_sid, det_t, by_tick, fallback_side=player_start_sides.get(by_sid)
        )

        enemies_blind_s = 0.0
        team_blind_s = 0.0
        dmg = 0

        if util_type == "flash":
            for b_idx, (b_tick, b_att, b_vic, dur) in enumerate(blind_events):
                if b_idx in used_blind_indices:
                    continue
                if b_att == by_sid and (det_t - 2) <= b_tick <= (det_t + 4):
                    used_blind_indices.add(b_idx)
                    if b_vic == by_sid:
                        continue
                    vic_side = _player_side_at_tick(
                        b_vic, b_tick, by_tick, fallback_side=player_start_sides.get(b_vic)
                    )
                    if by_side is not None and vic_side == by_side:
                        team_blind_s += dur
                    else:
                        enemies_blind_s += dur
        elif util_type == "he":
            for h_idx, (h_tick, h_att, h_vic, h_wpn, h_dmg) in enumerate(util_hurts):
                if h_idx in used_hurt_indices:
                    continue
                if h_att == by_sid and h_wpn == "hegrenade" and (det_t - 2) <= h_tick <= (det_t + 4):
                    used_hurt_indices.add(h_idx)
                    if h_vic != by_sid:
                        dmg += h_dmg
        elif util_type == "molotov":
            for h_idx, (h_tick, h_att, h_vic, h_wpn, h_dmg) in enumerate(util_hurts):
                if h_idx in used_hurt_indices:
                    continue
                if (
                    h_att == by_sid
                    and h_wpn in {"molotov", "incgrenade"}
                    and det_t <= h_tick <= (det_t + molotov_window)
                ):
                    used_hurt_indices.add(h_idx)
                    if h_vic != by_sid:
                        dmg += h_dmg

        utilities.append(
            UtilityEvent(
                t=throw_t,
                r=rnd_n,
                by=by_sid,
                type=util_type,
                det_t=det_t,
                det_pos=det_pos,
                enemies_blind_s=round(enemies_blind_s, 2),
                team_blind_s=round(team_blind_s, 2),
                dmg=dmg,
            )
        )

    utilities.sort(key=lambda u: (u.r, u.t, u.det_t, u.by, u.type))
    return utilities
