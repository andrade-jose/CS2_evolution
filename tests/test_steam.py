import json
import urllib.error
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.engine import diagnose_match
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION
from cs2_agent.steam import (
    STEAM_API_KEY_ENV,
    STEAM_SCHEMA_VERSION,
    SteamPlayerContext,
    export_steam_context_json_schema,
    fetch_steam_player_context,
    format_steam_context,
    resolve_steam_api_key,
)

FOCUS_SID = "76561199661191029"
ENEMY_SID = "76561198000000002"
SHA_TEST = "7" * 64
SECRET_KEY = "SUPER_SECRET_TEST_KEY_999"


def _make_payload() -> MatchPayload:
    return MatchPayload.model_validate(
        {
            "schema_version": SCHEMA_VERSION,
            "meta": {
                "demo_sha256": SHA_TEST,
                "parser": {"name": "demoparser2", "version": "0.42.2"},
                "game_build": 14201,
                "source": "valve",
                "map": "de_cache",
                "tickrate": 64,
                "focus_steamid": FOCUS_SID,
                "rounds_total": 1,
            },
            "players": [
                {"sid": FOCUS_SID, "name": "mono_kawai", "start_side": "CT", "bot": False},
                {"sid": ENEMY_SID, "name": "Enemy", "start_side": "T", "bot": False},
            ],
            "rounds": [
                {
                    "n": 1,
                    "start": 100,
                    "freeze_end": 500,
                    "end": 3000,
                    "winner": "CT",
                    "reason": "t_killed",
                    "eq": {"CT": 2000, "T": 2000},
                    "bomb": {"plant_tick": None, "site": None},
                    "focus_side": "CT",
                    "focus_disconnected": False,
                }
            ],
            "kills": [],
            "engagements": [],
            "shots": [],
            "utility": [],
        }
    )


def _mock_steam_fetcher_factory(
    *,
    visibility: int = 3,
    playtime_forever_min: int | None = 12345,
    playtime_2weeks_min: int | None = 900,
    vac_banned: bool = False,
    game_bans: int = 0,
    days_since_last_ban: int = 0,
):
    def _fetch(url: str, _timeout: float):
        if "GetPlayerSummaries" in url:
            return {
                "response": {
                    "players": [
                        {
                            "steamid": FOCUS_SID,
                            "personaname": "mono_kawai",
                            "avatarfull": "https://avatars.steamstatic.com/test_full.jpg",
                            "profileurl": f"https://steamcommunity.com/profiles/{FOCUS_SID}/",
                            "communityvisibilitystate": visibility,
                        }
                    ]
                }
            }
        if "GetOwnedGames" in url:
            if playtime_forever_min is None:
                return {"response": {}}
            game = {"appid": 730, "playtime_forever": playtime_forever_min}
            if playtime_2weeks_min is not None:
                game["playtime_2weeks"] = playtime_2weeks_min
            return {"response": {"game_count": 1, "games": [game]}}
        if "GetPlayerBans" in url:
            return {
                "players": [
                    {
                        "SteamId": FOCUS_SID,
                        "VACBanned": vac_banned,
                        "NumberOfGameBans": game_bans,
                        "DaysSinceLastBan": days_since_last_ban,
                    }
                ]
            }
        raise AssertionError(f"URL inesperada: {url}")

    return _fetch


def test_steam_schema_strict_and_bundle_backward_compat() -> None:
    schema_obj = export_steam_context_json_schema()
    assert schema_obj["additionalProperties"] is False
    for def_schema in schema_obj.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False

    ctx = fetch_steam_player_context(FOCUS_SID, env={})
    assert ctx.steam_schema_version == STEAM_SCHEMA_VERSION
    assert ctx.status == "missing_key"

    raw_dict = ctx.model_dump()
    raw_dict["extra_prop"] = 123
    with pytest.raises(ValidationError):
        SteamPlayerContext.model_validate(raw_dict)

    payload = _make_payload()
    diag = diagnose_match(payload)
    rec = build_recommendations(diag)
    legacy_bundle = {
        "bundle_schema_version": "1.0.0",
        "diagnostic": diag.model_dump(),
        "recommendations": rec.model_dump(),
    }
    parsed_legacy = DiagnoseBundle.model_validate(legacy_bundle)
    assert parsed_legacy.steam_context is None

    new_bundle = DiagnoseBundle(diagnostic=diag, recommendations=rec, steam_context=ctx)
    reloaded = DiagnoseBundle.model_validate_json(new_bundle.model_dump_json())
    assert reloaded.steam_context == ctx


def test_steam_fetch_ok_private_partial_and_determinism() -> None:
    # 1. Fluxo completo ok (12345 min = 205.8h, 900 min = 15.0h)
    fetcher_ok = _mock_steam_fetcher_factory()
    ctx1 = fetch_steam_player_context(FOCUS_SID, api_key=SECRET_KEY, fetch_json=fetcher_ok)
    ctx2 = fetch_steam_player_context(FOCUS_SID, api_key=SECRET_KEY, fetch_json=fetcher_ok)
    assert ctx1.model_dump_json() == ctx2.model_dump_json()
    assert ctx1.status == "ok"
    assert ctx1.persona_name == "mono_kawai"
    assert ctx1.visibility_state == 3
    assert ctx1.playtime_forever_hours == round(12345 / 60.0, 1)
    assert ctx1.playtime_2weeks_hours == 15.0
    assert ctx1.vac_banned is False
    assert ctx1.game_bans == 0
    assert SECRET_KEY not in ctx1.model_dump_json()

    # 2. Perfil privado (visibility=1 e horas ausentes)
    ctx_priv = fetch_steam_player_context(
        FOCUS_SID,
        api_key=SECRET_KEY,
        fetch_json=_mock_steam_fetcher_factory(visibility=1, playtime_forever_min=None),
    )
    assert ctx_priv.status == "private_profile"
    assert ctx_priv.persona_name == "mono_kawai"
    assert ctx_priv.playtime_forever_hours is None

    # 3. Perfil público mas horas de jogos ocultas -> partial
    ctx_partial = fetch_steam_player_context(
        FOCUS_SID,
        api_key=SECRET_KEY,
        fetch_json=_mock_steam_fetcher_factory(visibility=3, playtime_forever_min=None),
    )
    assert ctx_partial.status == "partial"
    assert ctx_partial.persona_name == "mono_kawai"
    assert ctx_partial.vac_banned is False
    assert "privados ou ocultos" in ctx_partial.note


def test_steam_missing_key_network_failures_and_key_redaction() -> None:
    # 1. Sem chave: zero chamadas à rede
    called = False

    def _never_call(_url: str, _timeout: float):
        nonlocal called
        called = True
        return {}

    assert resolve_steam_api_key(None, env={}) is None
    assert resolve_steam_api_key("explicit", env={STEAM_API_KEY_ENV: "from_env"}) == "explicit"
    assert resolve_steam_api_key(None, env={STEAM_API_KEY_ENV: "from_env"}) == "from_env"

    ctx_missing = fetch_steam_player_context(FOCUS_SID, env={}, fetch_json=_never_call)
    assert called is False
    assert ctx_missing.status == "missing_key"

    # 2. Timeout / erro de rede em todos os endpoints -> unavailable e SEM vazar SECRET_KEY
    def _timeout_fetch(_url: str, _timeout: float):
        raise TimeoutError(f"failed url with key={SECRET_KEY}")

    ctx_timeout = fetch_steam_player_context(
        FOCUS_SID,
        api_key=SECRET_KEY,
        fetch_json=_timeout_fetch,
    )
    assert ctx_timeout.status == "unavailable"
    assert "timeout" in ctx_timeout.note.lower()
    assert SECRET_KEY not in ctx_timeout.model_dump_json()

    # 3. HTTP 403 -> unavailable imediato sem vazar chave
    def _http_403_fetch(url: str, _timeout: float):
        raise urllib.error.HTTPError(url, 403, f"Forbidden key={SECRET_KEY}", None, None)

    ctx_403 = fetch_steam_player_context(
        FOCUS_SID,
        api_key=SECRET_KEY,
        fetch_json=_http_403_fetch,
    )
    assert ctx_403.status == "unavailable"
    assert "403" in ctx_403.note
    assert SECRET_KEY not in ctx_403.model_dump_json()

    # 4. Conta bot -> unavailable sem chamar rede
    ctx_bot = fetch_steam_player_context("bot:Pedro", api_key=SECRET_KEY, fetch_json=_never_call)
    assert ctx_bot.status == "unavailable"
    assert called is False


def test_cli_steam_diagnose_integration_and_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv(STEAM_API_KEY_ENV, raising=False)
    payload = _make_payload()
    payload_path = tmp_path / "match.json"
    payload_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")

    # 1. Subcomando steam sem chave -> exit 0 gracioso com status="missing_key"
    assert cli.main(["steam", str(payload_path), "--json"]) == 0
    ctx_no_key = SteamPlayerContext.model_validate_json(capsys.readouterr().out)
    assert ctx_no_key.status == "missing_key"
    assert ctx_no_key.steamid == FOCUS_SID

    # 2. Com fetch_steam_player_context mockado:
    mocked_ctx = fetch_steam_player_context(
        FOCUS_SID,
        api_key=SECRET_KEY,
        fetch_json=_mock_steam_fetcher_factory(),
    )
    steam_calls: list[str] = []

    def _fake_fetch(sid: str, *, api_key: str | None = None):
        steam_calls.append(sid)
        return mocked_ctx

    monkeypatch.setattr(cli, "fetch_steam_player_context", _fake_fetch)

    assert cli.main(["steam", FOCUS_SID]) == 0
    out_steam = capsys.readouterr().out
    assert "=== Contexto Steam (Opcional) ===" in out_steam
    assert "205.8h totais" in out_steam
    assert steam_calls == [FOCUS_SID]

    # 3. diagnose com --steam-api-key inclui seção Steam e mantém DiagnosticReport (1.0.0) puro em -o
    diag_file = tmp_path / "diag.json"
    assert (
        cli.main(
            [
                "diagnose",
                str(payload_path),
                "--steam-api-key",
                SECRET_KEY,
                "--no-recommendations",
                "-o",
                str(diag_file),
            ]
        )
        == 0
    )
    out_diag = capsys.readouterr().out
    assert "=== Contexto Steam (Opcional) ===" in out_diag
    diag_raw = json.loads(diag_file.read_text(encoding="utf-8"))
    assert "steam_context" not in diag_raw
    DiagnosticReport.model_validate(diag_raw)

    # 4. --with-recommendations -o bundle.json inclui steam_context
    bundle_file = tmp_path / "bundle.json"
    assert (
        cli.main(
            [
                "diagnose",
                str(payload_path),
                "--steam-api-key",
                SECRET_KEY,
                "--with-recommendations",
                "-o",
                str(bundle_file),
            ]
        )
        == 0
    )
    _ = capsys.readouterr()
    bundle = DiagnoseBundle.model_validate_json(bundle_file.read_text(encoding="utf-8"))
    assert bundle.steam_context is not None
    assert bundle.steam_context.status == "ok"

    # 5. --no-steam suprime consulta mesmo com STEAM_API_KEY na env
    monkeypatch.setenv(STEAM_API_KEY_ENV, SECRET_KEY)
    calls_before = len(steam_calls)
    assert (
        cli.main(
            ["diagnose", str(payload_path), "--no-steam", "--no-recommendations"]
        )
        == 0
    )
    out_no_steam = capsys.readouterr().out
    assert "=== Contexto Steam (Opcional) ===" not in out_no_steam
    assert len(steam_calls) == calls_before

    # 6. schema --target steam
    assert cli.main(["schema", "--target", "steam"]) == 0
    steam_schema = json.loads(capsys.readouterr().out)
    assert steam_schema["title"] == "SteamPlayerContext"
    assert steam_schema["additionalProperties"] is False

    formatted = format_steam_context(mocked_ctx)
    assert "mono_kawai" in formatted
    assert SECRET_KEY not in formatted
