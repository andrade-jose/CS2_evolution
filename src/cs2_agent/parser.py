"""Camada L0: ingestão local de arquivos .dem com demoparser2 e checagem de integridade."""

from __future__ import annotations

import hashlib
import math
from importlib import metadata
from pathlib import Path
from typing import Any

from cs2_agent.normalizer import (
    CanonicalEvent,
    RawDemoData,
    _extract_raw_rounds,
    _find_match_start_tick,
    _infer_initial_from_round,
    _is_player_connected,
    _to_side,
    normalize_demo,
    normalize_steamid,
    sort_tick_events,
)
from cs2_agent.players import PlayerRosterEntry, sort_player_roster
from cs2_agent.schema import MatchPayload, Side, SourceType

_CORE_EVENT_NAMES: tuple[str, ...] = (
    "round_announce_match_start",
    "begin_new_match",
    "round_start",
    "round_freeze_end",
    "round_end",
    "round_officially_ended",
    "player_death",
    "player_hurt",
    "weapon_fire",
    "bomb_planted",
    "flashbang_detonate",
    "smokegrenade_detonate",
    "hegrenade_detonate",
    "inferno_startburn",
    "player_blind",
    "player_disconnect",
)

_SYNTHETIC_EVENT_NAMES: frozenset[str] = frozenset({"round_start", "round_end"})

_TICK_PROPS: list[str] = [
    "X",
    "Y",
    "Z",
    "velocity_X",
    "velocity_Y",
    "pitch",
    "yaw",
    "team_num",
    "is_alive",
    "is_connected",
    "is_bot",
    "is_scoped",
    "ducking",
    "is_airborne",
    "current_equip_value",
    "last_place_name",
    "is_warmup_period",
]

_OPTIONAL_TICK_PROPS: tuple[str, ...] = (
    "is_bot",
    "is_connected",
    "is_warmup_period",
    "ducking",
    "is_airborne",
    "is_scoped",
    "last_place_name",
    "current_equip_value",
)


class IntegrityError(ValueError):
    """Erro de integridade da demo (arquivo ausente, vazio, truncado ou sem rounds)."""


def compute_sha256(demo_path: Path) -> str:
    """Calcula o hash SHA-256 (hexadecimal minúsculo) do arquivo .dem."""
    digest = hashlib.sha256()
    with demo_path.open("rb") as fh:
        while chunk := fh.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def get_demoparser2_version() -> str:
    """Obtém a versão instalada do pacote demoparser2."""
    try:
        return metadata.version("demoparser2")
    except metadata.PackageNotFoundError:
        return "unknown"


def detect_source(header: dict[str, Any]) -> SourceType:
    """Infere a origem da demo (valve, faceit ou other) a partir do cabeçalho."""
    server_name = str(header.get("server_name", "")).lower()
    demo_file_stamp = str(header.get("demo_file_stamp", "")).lower()
    combined = f"{server_name} {demo_file_stamp}"
    if "faceit" in combined:
        return "faceit"
    if "valve" in combined or "cs:go" in combined or "counter-strike" in combined:
        return "valve"
    return "other"


def extract_game_build(header: dict[str, Any]) -> int:
    """Extrai um número inteiro de build/protocolo a partir do cabeçalho da demo."""
    for key in ("build_number", "game_build", "network_protocol", "patch_version", "client_version"):
        val = header.get(key)
        if val is not None:
            try:
                parsed = int(val)
                if parsed >= 0:
                    return parsed
            except (TypeError, ValueError):
                continue
    return 0


def extract_tickrate(header: dict[str, Any]) -> int:
    """Extrai o tickrate da demo (padrão 64 no CS2)."""
    for key in ("tickrate", "tick_rate"):
        val = header.get(key)
        if val is not None:
            try:
                parsed = int(round(float(val)))
                if parsed > 0:
                    return parsed
            except (TypeError, ValueError):
                continue

    playback_ticks = header.get("playback_ticks")
    playback_time = header.get("playback_time")
    try:
        if playback_ticks and playback_time and float(playback_time) > 0:
            rate = int(round(float(playback_ticks) / float(playback_time)))
            if rate in (64, 128):
                return rate
    except (TypeError, ValueError):
        pass

    return 64


def _to_records(table: Any) -> list[dict[str, Any]]:
    """Converte DataFrame/lista retornado pelo demoparser2 em lista de dicts Python."""
    if table is None:
        return []
    if isinstance(table, list):
        return [dict(row) for row in table]
    to_dict = getattr(table, "to_dict", None)
    if callable(to_dict):
        return list(to_dict(orient="records"))
    return []


def _import_demoparser2() -> Any:
    try:
        from demoparser2 import DemoParser  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Biblioteca 'demoparser2' não encontrada. Instale as dependências com: pip install -e ."
        ) from exc
    return DemoParser


def _parse_event_resilient(parser: Any, event_name: str) -> list[dict[str, Any]]:
    """Extrai um evento anexando contexto quando suportado pelo parser."""
    attempts: list[dict[str, Any]] = []
    if event_name == "bomb_planted":
        attempts.append(
            {
                "player": ["last_place_name"],
                "other": ["is_warmup_period", "total_rounds_played"],
            }
        )
    attempts.append({"other": ["is_warmup_period", "total_rounds_played"]})
    attempts.append({})

    for kwargs in attempts:
        try:
            df = parser.parse_event(event_name, **kwargs)
            return _to_records(df)
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException:
            continue
    return []


def _parse_ticks_resilient(
    parser: Any,
    ticks: list[int],
    *,
    base_props: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Extrai propriedades de tick para o conjunto mínimo necessário de ticks."""
    if not ticks:
        return []
    props = list(_TICK_PROPS if base_props is None else base_props)
    while props:
        try:
            df = parser.parse_ticks(props, ticks=ticks)
            return _to_records(df)
        except Exception:
            # Remove a próxima propriedade opcional caso o patch tenha renomeado algum campo
            removed = False
            for opt in _OPTIONAL_TICK_PROPS:
                if opt in props:
                    props.remove(opt)
                    removed = True
                    break
            if not removed:
                raise
    return []


def _collect_wanted_ticks(
    events: list[CanonicalEvent],
    focus_sid: str,
    tickrate: int,
) -> list[int]:
    """Determina apenas os ticks necessários para L1, evitando parsear todos os frames."""
    wanted: set[int] = set()
    lookback_step = max(1, tickrate // 16)
    lookback_window = 3 * tickrate

    for ev in events:
        if ev.name in {"round_start", "round_freeze_end", "round_end"}:
            wanted.add(ev.tick)
        elif ev.name == "player_death":
            wanted.add(ev.tick)
        elif ev.name in {
            "bomb_planted",
            "player_blind",
            "flashbang_detonate",
            "hegrenade_detonate",
            "inferno_startburn",
        }:
            wanted.add(ev.tick)
        elif ev.name == "weapon_fire":
            shooter_sid, _ = normalize_steamid(
                ev.data.get("user_steamid"),
                name=str(ev.data.get("user_name", "")) or None,
            )
            if shooter_sid == focus_sid:
                wanted.add(ev.tick)
                if ev.tick > 0:
                    wanted.add(ev.tick - 1)
                if ev.tick > 1:
                    wanted.add(ev.tick - 2)
        elif ev.name == "player_hurt":
            att_sid, _ = normalize_steamid(
                ev.data.get("attacker_steamid"),
                name=str(ev.data.get("attacker_name", "")) or None,
            )
            vic_sid, _ = normalize_steamid(
                ev.data.get("user_steamid"),
                name=str(ev.data.get("user_name", "")) or None,
            )
            if att_sid == focus_sid or vic_sid == focus_sid:
                wanted.add(ev.tick)
                start_t = max(0, ev.tick - lookback_window)
                for t in range(start_t, ev.tick + 1, lookback_step):
                    wanted.add(t)

    return sorted(wanted)


_PLAYER_SCAN_EVENT_NAMES: tuple[str, ...] = (
    "round_announce_match_start",
    "begin_new_match",
    "round_start",
    "round_freeze_end",
    "round_end",
    "player_death",
)


def _clean_record_str(value: Any) -> str:
    """Converte campo textual de DataFrame ignorando None e float('nan')."""
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    return str(value).strip()


def extract_players_from_demo(demo_path: str | Path) -> list[PlayerRosterEntry]:
    """Extrai jogadores de uma .dem com SteamID64, nick, lado inicial, K/D/A e rounds."""
    path = Path(demo_path)
    if not path.is_file() or path.stat().st_size == 0:
        raise IntegrityError(f"Arquivo .dem ausente ou vazio: {path}")

    DemoParser = _import_demoparser2()
    try:
        parser = DemoParser(str(path))
        available_events = set(parser.list_game_events() or [])
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:
        raise IntegrityError(f"Falha ao ler cabeçalho/eventos da demo '{path}': {exc}") from exc

    canonical_events: list[CanonicalEvent] = []
    for event_name in _PLAYER_SCAN_EVENT_NAMES:
        if (
            available_events
            and event_name not in available_events
            and event_name not in _SYNTHETIC_EVENT_NAMES
        ):
            continue
        for row in _parse_event_resilient(parser, event_name):
            tick = row.get("tick")
            if tick is None:
                continue
            try:
                tick_int = int(tick)
            except (TypeError, ValueError):
                continue
            if tick_int < 0:
                continue
            canonical_events.append(CanonicalEvent(name=event_name, tick=tick_int, data=row))

    sorted_events = sort_tick_events(canonical_events)
    match_start_tick = _find_match_start_tick(sorted_events)
    raw_rounds = _extract_raw_rounds(sorted_events, match_start_tick)

    roster_acc: dict[str, dict[str, Any]] = {}

    def _ensure_entry(sid: str, name: str, is_bot: bool) -> dict[str, Any]:
        entry = roster_acc.get(sid)
        if entry is None:
            entry = {
                "name": name or sid,
                "bot": is_bot,
                "start_side": None,
                "k": 0,
                "d": 0,
                "a": 0,
                "rounds": 0,
            }
            roster_acc[sid] = entry
        else:
            if name and entry["name"] == sid:
                entry["name"] = name
            elif name:
                entry["name"] = name
            entry["bot"] = bool(entry["bot"] or is_bot)
        return entry

    def _accumulate_death_row(ev_data: dict[str, Any]) -> None:
        vic_name = _clean_record_str(ev_data.get("user_name"))
        vic_sid, vic_bot = normalize_steamid(ev_data.get("user_steamid"), name=vic_name or None)
        if vic_sid:
            v_entry = _ensure_entry(vic_sid, vic_name, vic_bot)
            v_entry["d"] += 1
            if v_entry["start_side"] is None:
                v_entry["start_side"] = _to_side(ev_data.get("user_team_num"))

        att_name = _clean_record_str(ev_data.get("attacker_name"))
        att_sid, att_bot = normalize_steamid(ev_data.get("attacker_steamid"), name=att_name or None)
        if att_sid:
            a_entry = _ensure_entry(att_sid, att_name, att_bot)
            if att_sid != vic_sid:
                a_entry["k"] += 1
            if a_entry["start_side"] is None:
                a_entry["start_side"] = _to_side(ev_data.get("attacker_team_num"))

        ast_name = _clean_record_str(ev_data.get("assister_name"))
        ast_sid, ast_bot = normalize_steamid(ev_data.get("assister_steamid"), name=ast_name or None)
        if ast_sid and ast_sid not in {att_sid, vic_sid}:
            _ensure_entry(ast_sid, ast_name, ast_bot)["a"] += 1

    if raw_rounds:
        freeze_ticks = sorted({int(r["freeze_end"]) for r in raw_rounds})
        tick_rows = _parse_ticks_resilient(
            parser,
            freeze_ticks,
            base_props=["team_num", "is_connected", "is_bot"],
        )
        by_tick: dict[int, list[dict[str, Any]]] = {}
        for row in tick_rows:
            t = row.get("tick")
            if t is None:
                continue
            try:
                t_int = int(t)
            except (TypeError, ValueError):
                continue
            by_tick.setdefault(t_int, []).append(row)

        for rnd_idx, rnd in enumerate(raw_rounds, start=1):
            seen_in_round: set[str] = set()
            for row in by_tick.get(int(rnd["freeze_end"]), []):
                raw_name = _clean_record_str(row.get("name"))
                raw_bot_val = row.get("is_bot")
                bot_hint = (
                    bool(raw_bot_val)
                    if raw_bot_val is not None and not (isinstance(raw_bot_val, float) and math.isnan(raw_bot_val))
                    else False
                )
                sid, is_bot = normalize_steamid(
                    row.get("steamid"),
                    name=raw_name or None,
                    is_bot=bot_hint,
                )
                if not sid:
                    continue
                entry = _ensure_entry(sid, raw_name, is_bot)
                side: Side | None = _to_side(row.get("team_num"))
                if side is not None and entry["start_side"] is None:
                    entry["start_side"] = (
                        side if rnd_idx <= 12 else _infer_initial_from_round(rnd_idx, side)
                    )
                connected = _is_player_connected(row.get("is_connected"), default=True)
                if connected and side is not None and sid not in seen_in_round:
                    entry["rounds"] += 1
                    seen_in_round.add(sid)

        first_freeze = int(raw_rounds[0]["freeze_end"])
        for ev in sorted_events:
            if ev.name == "player_death" and ev.tick >= first_freeze:
                _accumulate_death_row(ev.data)
    else:
        for ev in sorted_events:
            if ev.name == "player_death":
                _accumulate_death_row(ev.data)

        if not roster_acc:
            ticks = _parse_ticks_resilient(
                parser,
                [1, 64, 512],
                base_props=["team_num", "is_connected", "is_bot"],
            )
            for row in ticks:
                name = _clean_record_str(row.get("name"))
                sid, is_bot = normalize_steamid(row.get("steamid"), name=name or None)
                if sid:
                    entry = _ensure_entry(sid, name, is_bot)
                    if entry["start_side"] is None:
                        entry["start_side"] = _to_side(row.get("team_num"))

    entries = [
        PlayerRosterEntry(
            steamid64=sid,
            name=info["name"],
            start_side=info["start_side"],
            bot=info["bot"],
            kills=info["k"],
            deaths=info["d"],
            assists=info["a"],
            rounds_participated=info["rounds"],
            is_focus=False,
        )
        for sid, info in roster_acc.items()
    ]
    return sort_player_roster(entries)


def list_demo_players(demo_path: str | Path) -> list[dict[str, Any]]:
    """Lista jogadores encontrados na demo para auxiliar na seleção do foco."""
    entries = extract_players_from_demo(demo_path)
    return [
        {
            "sid": entry.steamid64,
            "name": entry.name,
            "bot": entry.bot,
            "start_side": entry.start_side,
            "kills": entry.kills,
            "deaths": entry.deaths,
            "assists": entry.assists,
            "rounds_participated": entry.rounds_participated,
        }
        for entry in entries
    ]


def load_raw_demo(demo_path: str | Path, *, focus_steamid: str) -> RawDemoData:
    """Executa a camada L0: valida integridade básica e extrai eventos/ticks via demoparser2."""
    path = Path(demo_path)
    if not path.exists() or not path.is_file():
        raise IntegrityError(f"Arquivo .dem não encontrado: {path}")
    if path.stat().st_size == 0:
        raise IntegrityError(f"Arquivo .dem vazio (0 bytes): {path}")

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
    game_build = extract_game_build(header)
    source = detect_source(header)

    canonical_events: list[CanonicalEvent] = []
    for event_name in _CORE_EVENT_NAMES:
        if (
            available_events
            and event_name not in available_events
            and event_name not in _SYNTHETIC_EVENT_NAMES
        ):
            continue
        records = _parse_event_resilient(parser, event_name)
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
            canonical_events.append(CanonicalEvent(name=event_name, tick=tick_int, data=row))

    if not canonical_events:
        raise IntegrityError(f"Nenhum evento válido extraído da demo (possivelmente truncada): {path}")

    wanted_ticks = _collect_wanted_ticks(canonical_events, focus_sid, tickrate)
    tick_states = _parse_ticks_resilient(parser, wanted_ticks)

    return RawDemoData(
        demo_sha256=demo_sha256,
        parser_version=get_demoparser2_version(),
        game_build=game_build,
        source=source,
        map_name=map_name,
        tickrate=tickrate,
        focus_steamid=focus_sid,
        events=canonical_events,
        tick_states=tick_states,
    )


def parse_demo(demo_path: str | Path, focus_steamid: str) -> MatchPayload:
    """Executa L0 (ingestão) + L1 (normalização) e retorna o contrato MatchPayload validado."""
    raw = load_raw_demo(demo_path, focus_steamid=focus_steamid)
    payload = normalize_demo(raw)
    if payload.meta.rounds_total == 0:
        raise IntegrityError(
            f"Demo '{demo_path}' não contém rounds válidos após descarte de warmup/knife (possivelmente truncada)."
        )
    return payload
