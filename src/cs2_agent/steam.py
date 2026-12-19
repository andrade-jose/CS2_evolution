"""Enriquecimento complementar opcional e offline-first via Steam Web API."""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Literal, Mapping

from pydantic import Field

from cs2_agent.normalizer import normalize_steamid
from cs2_agent.schema import StrictModel

STEAM_SCHEMA_VERSION = "1.0.0"
STEAM_API_KEY_ENV = "STEAM_API_KEY"
CS2_APP_ID = 730
DEFAULT_STEAM_TIMEOUT_S = 5.0

SteamStatus = Literal["ok", "partial", "missing_key", "private_profile", "unavailable"]

_STATUS_LABELS: dict[SteamStatus, str] = {
    "ok": "OK",
    "partial": "PARCIAL",
    "missing_key": "SEM CHAVE",
    "private_profile": "PERFIL PRIVADO",
    "unavailable": "INDISPONÍVEL",
}


class SteamPlayerContext(StrictModel):
    """Contrato estrito e determinístico do contexto público opcional da conta Steam."""

    steam_schema_version: Literal["1.0.0"] = STEAM_SCHEMA_VERSION
    steamid: str = Field(min_length=1)
    persona_name: str | None = None
    avatar_full: str | None = None
    profile_url: str | None = None
    visibility_state: int | None = None
    playtime_forever_hours: float | None = Field(default=None, ge=0.0)
    playtime_2weeks_hours: float | None = Field(default=None, ge=0.0)
    vac_banned: bool | None = None
    game_bans: int | None = Field(default=None, ge=0)
    days_since_last_ban: int | None = Field(default=None, ge=0)
    status: SteamStatus
    note: str = Field(min_length=1)


def resolve_steam_api_key(
    api_key: str | None = None,
    *,
    env: Mapping[str, str] | None = None,
) -> str | None:
    """Resolve a chave opcional da Steam Web API via argumento explícito ou STEAM_API_KEY."""
    if api_key is not None and api_key.strip():
        return api_key.strip()
    source_env = os.environ if env is None else env
    env_val = (source_env.get(STEAM_API_KEY_ENV) or "").strip()
    return env_val or None


def _default_fetch_json(url: str, timeout_s: float) -> Any:
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "cs2-agent/0.1"},
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        raw_text = resp.read().decode(charset, errors="replace")
        return json.loads(raw_text)


def _clean_opt_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def _clean_opt_int(value: Any, *, min_val: int | None = None) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = int(value)
    except (TypeError, ValueError):
        return None
    if min_val is not None and num < min_val:
        return None
    return num


def _minutes_to_hours(value: Any) -> float | None:
    minutes = _clean_opt_int(value, min_val=0)
    if minutes is None:
        return None
    return round(minutes / 60.0, 1)


def _classify_fetch_error(exc: Exception) -> tuple[str, bool]:
    """Classifica erro externo sem expor URL nem chave da API; retorna (motivo, auth_rejected)."""
    if isinstance(exc, urllib.error.HTTPError):
        code = getattr(exc, "code", None)
        if code in (401, 403):
            return (f"HTTP {code} (chave rejeitada ou acesso negado)", True)
        if code == 429:
            return ("HTTP 429 (limite de requisições da Steam Web API)", False)
        return (f"HTTP {code}", False)
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return ("timeout na consulta", False)
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return ("timeout na consulta", False)
        return ("erro de rede ao contatar a Steam Web API", False)
    if isinstance(exc, (json.JSONDecodeError, TypeError, ValueError)):
        return ("resposta inválida da Steam Web API", False)
    return ("indisponibilidade temporária da Steam Web API", False)


def _safe_call_endpoint(
    fetch_fn: Callable[[str, float], Any],
    base_url: str,
    params: dict[str, Any],
    timeout_s: float,
) -> tuple[Any | None, str | None, bool]:
    query = urllib.parse.urlencode(params)
    url = f"{base_url}?{query}"
    try:
        payload = fetch_fn(url, timeout_s)
        return payload, None, False
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as exc:
        err_msg, auth_rejected = _classify_fetch_error(exc)
        return None, err_msg, auth_rejected


def fetch_steam_player_context(
    steamid: str,
    *,
    api_key: str | None = None,
    env: Mapping[str, str] | None = None,
    timeout_s: float = DEFAULT_STEAM_TIMEOUT_S,
    fetch_json: Callable[[str, float], Any] | None = None,
) -> SteamPlayerContext:
    """Consulta opcionalmente a Steam Web API com degradação graciosa offline-first."""
    norm_sid, is_bot = normalize_steamid(steamid)
    if norm_sid is None or is_bot or (not norm_sid.isdigit()) or len(norm_sid) < 15:
        return SteamPlayerContext(
            steamid=str(steamid or "").strip() or "unknown",
            status="unavailable",
            note="SteamID64 inválido ou conta de bot; consulta na Steam Web API ignorada.",
        )

    resolved_key = resolve_steam_api_key(api_key, env=env)
    if resolved_key is None:
        return SteamPlayerContext(
            steamid=norm_sid,
            status="missing_key",
            note=(
                "Chave da Steam Web API não configurada (--steam-api-key ou STEAM_API_KEY); "
                "diagnóstico local executado normalmente em modo offline-first."
            ),
        )

    fetcher = _default_fetch_json if fetch_json is None else fetch_json

    # 1. Resumo do perfil público (GetPlayerSummaries)
    summary_payload, summary_err, summary_auth_err = _safe_call_endpoint(
        fetcher,
        "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v0002/",
        {"key": resolved_key, "steamids": norm_sid},
        timeout_s,
    )
    if summary_auth_err:
        return SteamPlayerContext(
            steamid=norm_sid,
            status="unavailable",
            note=f"Consulta Steam indisponível ({summary_err}).",
        )

    persona_name: str | None = None
    avatar_full: str | None = None
    profile_url: str | None = None
    visibility_state: int | None = None
    summary_ok = False
    player_found_in_summary = False

    if isinstance(summary_payload, dict):
        players = summary_payload.get("response", {}).get("players")
        if isinstance(players, list):
            summary_ok = True
            matched = next(
                (p for p in players if isinstance(p, dict) and str(p.get("steamid", "")) == norm_sid),
                players[0] if players and isinstance(players[0], dict) else None,
            )
            if isinstance(matched, dict):
                player_found_in_summary = True
                persona_name = _clean_opt_str(matched.get("personaname"))
                avatar_full = _clean_opt_str(matched.get("avatarfull"))
                profile_url = _clean_opt_str(matched.get("profileurl"))
                visibility_state = _clean_opt_int(matched.get("communityvisibilitystate"), min_val=0)
    elif summary_err is None and summary_payload is not None:
        summary_err = "resposta inválida da Steam Web API"

    # 2. Horas de CS2 (IPlayerService/GetOwnedGames para appid=730)
    games_payload, games_err, games_auth_err = _safe_call_endpoint(
        fetcher,
        "https://api.steampowered.com/IPlayerService/GetOwnedGames/v0001/",
        {
            "key": resolved_key,
            "steamid": norm_sid,
            "include_played_free_games": 1,
            "include_appinfo": 0,
            "appids_filter[0]": CS2_APP_ID,
        },
        timeout_s,
    )

    playtime_forever_hours: float | None = None
    playtime_2weeks_hours: float | None = None
    games_ok = False
    if isinstance(games_payload, dict):
        resp_obj = games_payload.get("response")
        if isinstance(resp_obj, dict):
            games_ok = True
            games_list = resp_obj.get("games")
            if isinstance(games_list, list):
                cs2_row = next(
                    (g for g in games_list if isinstance(g, dict) and _clean_opt_int(g.get("appid")) == CS2_APP_ID),
                    None,
                )
                if isinstance(cs2_row, dict):
                    playtime_forever_hours = _minutes_to_hours(cs2_row.get("playtime_forever"))
                    playtime_2weeks_hours = _minutes_to_hours(cs2_row.get("playtime_2weeks"))
    elif games_err is None and games_payload is not None:
        games_err = "resposta inválida da Steam Web API"

    # 3. Banimentos públicos (ISteamUser/GetPlayerBans)
    bans_payload, bans_err, bans_auth_err = _safe_call_endpoint(
        fetcher,
        "https://api.steampowered.com/ISteamUser/GetPlayerBans/v1/",
        {"key": resolved_key, "steamids": norm_sid},
        timeout_s,
    )

    vac_banned: bool | None = None
    game_bans: int | None = None
    days_since_last_ban: int | None = None
    bans_ok = False
    player_found_in_bans = False

    if isinstance(bans_payload, dict):
        b_players = bans_payload.get("players")
        if isinstance(b_players, list):
            bans_ok = True
            b_row = next(
                (p for p in b_players if isinstance(p, dict) and str(p.get("SteamId", "")) == norm_sid),
                b_players[0] if b_players and isinstance(b_players[0], dict) else None,
            )
            if isinstance(b_row, dict):
                player_found_in_bans = True
                raw_vac = b_row.get("VACBanned")
                if isinstance(raw_vac, bool):
                    vac_banned = raw_vac
                game_bans = _clean_opt_int(b_row.get("NumberOfGameBans"), min_val=0)
                days_since_last_ban = _clean_opt_int(b_row.get("DaysSinceLastBan"), min_val=0)
    elif bans_err is None and bans_payload is not None:
        bans_err = "resposta inválida da Steam Web API"

    if (not summary_ok and not games_ok and not bans_ok) or (
        summary_ok and bans_ok and (not player_found_in_summary) and (not player_found_in_bans)
    ):
        err_parts = [e for e in (summary_err, games_err, bans_err) if e]
        detail = "; ".join(dict.fromkeys(err_parts)) if err_parts else "perfil não encontrado na Steam"
        return SteamPlayerContext(
            steamid=norm_sid,
            status="unavailable",
            note=f"Não foi possível consultar a Steam Web API ({detail}).",
        )

    is_private = visibility_state is not None and visibility_state != 3
    missing_reasons: list[str] = []
    if summary_err:
        missing_reasons.append(f"perfil: {summary_err}")
    elif not player_found_in_summary:
        missing_reasons.append("perfil público ausente")

    if games_err or games_auth_err:
        missing_reasons.append(f"horas CS2: {games_err or 'acesso negado'}")
    elif playtime_forever_hours is None:
        missing_reasons.append("detalhes/horas de jogos privados ou ocultos na Steam")

    if bans_err or bans_auth_err:
        missing_reasons.append(f"banimentos: {bans_err or 'acesso negado'}")

    if is_private and playtime_forever_hours is None:
        status: SteamStatus = "private_profile"
        note = (
            "Perfil Steam privado ou restrito (visibility_state != 3); "
            "horas de jogo ocultas e metadados parciais preservados quando disponíveis."
        )
    elif (
        player_found_in_summary
        and player_found_in_bans
        and playtime_forever_hours is not None
        and (not summary_err)
        and (not games_err)
        and (not bans_err)
    ):
        status = "ok"
        note = "Contexto Steam completo obtido via Steam Web API."
    else:
        status = "partial"
        note = "Contexto Steam parcial (" + "; ".join(missing_reasons or ["dados incompletos"]) + ")."

    # Salvaguarda absoluta para nunca vazar a chave em note
    if resolved_key and resolved_key in note:
        note = note.replace(resolved_key, "***")

    return SteamPlayerContext(
        steamid=norm_sid,
        persona_name=persona_name,
        avatar_full=avatar_full,
        profile_url=profile_url,
        visibility_state=visibility_state,
        playtime_forever_hours=playtime_forever_hours,
        playtime_2weeks_hours=playtime_2weeks_hours,
        vac_banned=vac_banned,
        game_bans=game_bans,
        days_since_last_ban=days_since_last_ban,
        status=status,
        note=note,
    )


def format_steam_context(ctx: SteamPlayerContext) -> str:
    """Formata o SteamPlayerContext em texto legível para o terminal."""
    lbl = _STATUS_LABELS[ctx.status]
    vis_map = {1: "Privado (1)", 2: "Somente amigos (2)", 3: "Público (3)"}
    vis_txt = vis_map.get(ctx.visibility_state, str(ctx.visibility_state)) if ctx.visibility_state is not None else "-"
    name_txt = ctx.persona_name or "-"

    if ctx.playtime_forever_hours is not None:
        h2w = f" | últimas 2 sem.: {ctx.playtime_2weeks_hours:.1f}h" if ctx.playtime_2weeks_hours is not None else ""
        hours_txt = f"{ctx.playtime_forever_hours:.1f}h totais{h2w}"
    else:
        hours_txt = "oculto/indisponível"

    if ctx.vac_banned is not None or ctx.game_bans is not None:
        vac_txt = "Sim" if ctx.vac_banned else ("Não" if ctx.vac_banned is False else "-")
        gb_txt = str(ctx.game_bans) if ctx.game_bans is not None else "-"
        days_txt = (
            f" (último há {ctx.days_since_last_ban} dia(s))"
            if ctx.days_since_last_ban is not None and (ctx.vac_banned or (ctx.game_bans or 0) > 0)
            else ""
        )
        bans_txt = f"VAC={vac_txt} | Game Bans={gb_txt}{days_txt}"
    else:
        bans_txt = "indisponível"

    lines: list[str] = [
        "=== Contexto Steam (Opcional) ===",
        f"Status: [{lbl}] | SteamID64: {ctx.steamid} | Apelido Steam: {name_txt} | Visibilidade: {vis_txt}",
        f"Horas no CS2 (appid 730): {hours_txt}",
        f"Banimentos públicos: {bans_txt}",
    ]
    if ctx.profile_url:
        lines.append(f"Perfil: {ctx.profile_url}")
    lines.append(f"Nota: {ctx.note}")
    return "\n".join(lines)


def export_steam_context_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de SteamPlayerContext."""
    return SteamPlayerContext.model_json_schema()
