import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli, parser
from cs2_agent.players import (
    ALIASES_ENV_VAR,
    PlayerResolutionError,
    PlayerRosterEntry,
    extract_players_from_payload,
    format_players_table,
    load_player_aliases,
    resolve_player,
)
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION

SID_FOCUS = "76561199661191029"
SID_ANA = "76561198000000010"
SID_ANASTASIA = "76561198000000011"
SID_OTHER = "76561198000000012"
SID_BOT = "bot:Pedro"
SID_ABSENT = "76561199999999999"
SHA_TEST = "e" * 64


def _make_payload() -> MatchPayload:
    rounds = []
    for n in range(1, 5):
        base = (n - 1) * 5000 + 100
        rounds.append(
            {
                "n": n,
                "start": base,
                "freeze_end": base + 500,
                "end": base + 3500,
                "winner": "CT" if n % 2 == 1 else "T",
                "reason": "t_killed" if n % 2 == 1 else "ct_killed",
                "eq": {"CT": 20000, "T": 20000},
                "bomb": {"plant_tick": None, "site": None},
                "focus_side": "CT",
                "focus_disconnected": n == 4,
            }
        )

    kills = [
        {
            "t": 700,
            "r": 1,
            "att": SID_FOCUS,
            "vic": SID_ANA,
            "ast": SID_OTHER,
            "flash_ast": None,
            "wpn": "ak47",
            "hs": True,
            "pen": 0,
            "smoke": False,
            "att_blind": False,
            "alive": {"CT": 5, "T": 4},
            "att_pos": [0.0, 0.0, 0.0],
            "vic_pos": [100.0, 0.0, 0.0],
            "att_zone": "Mid",
            "vic_zone": "A",
        },
        {
            "t": 5700,
            "r": 2,
            "att": SID_ANASTASIA,
            "vic": SID_FOCUS,
            "ast": None,
            "flash_ast": SID_ANA,
            "wpn": "m4a1",
            "hs": False,
            "pen": 0,
            "smoke": False,
            "att_blind": False,
            "alive": {"CT": 4, "T": 5},
            "att_pos": [100.0, 0.0, 0.0],
            "vic_pos": [0.0, 0.0, 0.0],
            "att_zone": "B",
            "vic_zone": "Mid",
        },
    ]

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
                "focus_steamid": SID_FOCUS,
                "rounds_total": 4,
            },
            "players": [
                {"sid": SID_FOCUS, "name": "mono_kawai", "start_side": "CT", "bot": False},
                {"sid": SID_OTHER, "name": "LastPanda", "start_side": "CT", "bot": False},
                {"sid": SID_ANA, "name": "Ana", "start_side": "T", "bot": False},
                {"sid": SID_ANASTASIA, "name": "Anastasia", "start_side": "T", "bot": False},
                {"sid": SID_BOT, "name": "Pedro", "start_side": "T", "bot": True},
            ],
            "rounds": rounds,
            "kills": kills,
            "engagements": [],
            "shots": [],
            "utility": [],
        }
    )


def test_extract_players_from_payload_stats_strict_and_deterministic() -> None:
    with pytest.raises(ValidationError):
        PlayerRosterEntry(steamid64=SID_FOCUS, name="mono_kawai", campo_extra=1)  # type: ignore[call-arg]

    payload = _make_payload()
    roster1 = extract_players_from_payload(payload)
    roster2 = extract_players_from_payload(payload)
    assert [r.model_dump() for r in roster1] == [r.model_dump() for r in roster2]
    assert len(roster1) == 5

    by_sid = {r.steamid64: r for r in roster1}
    assert by_sid[SID_FOCUS].kills == 1
    assert by_sid[SID_FOCUS].deaths == 1
    assert by_sid[SID_FOCUS].rounds_participated == 3  # Round 4 desconectado -> 3 válidos
    assert by_sid[SID_FOCUS].is_focus is True

    assert by_sid[SID_OTHER].assists == 1
    assert by_sid[SID_ANA].deaths == 1
    assert by_sid[SID_ANA].assists == 1
    assert by_sid[SID_ANASTASIA].kills == 1
    assert by_sid[SID_BOT].bot is True

    table = format_players_table(roster1)
    assert "mono_kawai" in table
    assert SID_FOCUS in table
    assert "[FOCO]" in table
    assert "[BOT]" in table


def test_resolve_player_exact_partial_and_direct_steamid() -> None:
    roster = extract_players_from_payload(_make_payload())

    # Match exato priorizado sobre substring ("Ana" não colide com "Anastasia")
    chosen_exact = resolve_player(roster, query="ana", is_interactive=False)
    assert chosen_exact.steamid64 == SID_ANA

    # Match parcial único (substring case-insensitive)
    chosen_partial = resolve_player(roster, query="KAWAI", is_interactive=False)
    assert chosen_partial.steamid64 == SID_FOCUS

    # Match direto por steamid64 em --player e --focus-steamid
    chosen_sid = resolve_player(roster, query=SID_ANASTASIA, is_interactive=False)
    assert chosen_sid.steamid64 == SID_ANASTASIA
    chosen_focus = resolve_player(roster, focus_steamid=SID_OTHER, is_interactive=False)
    assert chosen_focus.steamid64 == SID_OTHER


def test_resolve_player_ambiguity_interactive_and_non_interactive() -> None:
    roster = [
        PlayerRosterEntry(steamid64=SID_ANA, name="PandaOne", start_side="CT"),
        PlayerRosterEntry(steamid64=SID_ANASTASIA, name="PandaTwo", start_side="T"),
        PlayerRosterEntry(steamid64=SID_OTHER, name="OtherGuy", start_side="CT"),
    ]

    # Não-interativo com múltiplos matches -> PlayerResolutionError listando candidatos
    with pytest.raises(PlayerResolutionError) as exc_info:
        resolve_player(roster, query="panda", is_interactive=False)
    msg = str(exc_info.value)
    assert "Múltiplos jogadores" in msg
    assert "PandaOne" in msg and SID_ANA in msg
    assert "PandaTwo" in msg and SID_ANASTASIA in msg

    # Interativo com múltiplos matches -> aceita retry inválido e depois escolha válida
    out = io.StringIO()
    answers = iter(["99", "2"])
    chosen = resolve_player(
        roster,
        query="panda",
        is_interactive=True,
        input_fn=lambda _prompt: next(answers),
        output_stream=out,
    )
    assert chosen.steamid64 == SID_ANASTASIA
    rendered_menu = out.getvalue()
    assert "1 " in rendered_menu and "2 " in rendered_menu
    assert "Opção inválida" in rendered_menu

    # --select-player interativo lista todos ordenados (CT: OtherGuy, PandaOne; T: PandaTwo)
    out_all = io.StringIO()
    chosen_all = resolve_player(
        roster,
        select_interactive=True,
        is_interactive=True,
        input_fn=lambda _prompt: "1",
        output_stream=out_all,
    )
    assert chosen_all.steamid64 == SID_OTHER

    # Cancelamento com 'q'
    with pytest.raises(PlayerResolutionError, match="cancelada"):
        resolve_player(
            roster,
            select_interactive=True,
            is_interactive=True,
            input_fn=lambda _prompt: "q",
            output_stream=io.StringIO(),
        )

    # --select-player em modo não-interativo falha com lista
    with pytest.raises(PlayerResolutionError) as non_int_exc:
        resolve_player(roster, select_interactive=True, is_interactive=False)
    assert SID_OTHER in str(non_int_exc.value)


def test_resolve_player_missing_id_nick_and_conflict() -> None:
    roster = extract_players_from_payload(_make_payload())

    # SteamID64 inexistente via --focus-steamid
    with pytest.raises(PlayerResolutionError) as exc_sid:
        resolve_player(roster, focus_steamid=SID_ABSENT, is_interactive=False)
    assert SID_ABSENT in str(exc_sid.value)
    assert "mono_kawai" in str(exc_sid.value)

    # SteamID64 inexistente via --player
    with pytest.raises(PlayerResolutionError) as exc_qsid:
        resolve_player(roster, query=SID_ABSENT, is_interactive=False)
    assert "não encontrado" in str(exc_qsid.value)
    assert SID_FOCUS in str(exc_qsid.value)

    # Nick inexistente
    with pytest.raises(PlayerResolutionError) as exc_nick:
        resolve_player(roster, query="InexistenteXYZ", is_interactive=False)
    assert "Nenhum jogador encontrado" in str(exc_nick.value)
    assert "LastPanda" in str(exc_nick.value)

    # Conflito explícito entre --focus-steamid e --player
    with pytest.raises(PlayerResolutionError, match="Conflito"):
        resolve_player(
            roster,
            query="Ana",
            focus_steamid=SID_FOCUS,
            is_interactive=False,
        )


def test_player_aliases_file_and_env(tmp_path: Path) -> None:
    roster = extract_players_from_payload(_make_payload())
    aliases_file = tmp_path / "aliases.json"
    aliases_file.write_text(
        json.dumps(
            {
                "eu": SID_FOCUS,
                "fantasma": SID_ABSENT,
            }
        ),
        encoding="utf-8",
    )

    loaded_from_env = load_player_aliases(env={ALIASES_ENV_VAR: str(aliases_file)})
    chosen = resolve_player(
        roster,
        query="EU",
        aliases=loaded_from_env,
        is_interactive=False,
    )
    assert chosen.steamid64 == SID_FOCUS

    with pytest.raises(PlayerResolutionError, match="não foi encontrado nesta demo"):
        resolve_player(
            roster,
            query="fantasma",
            aliases=loaded_from_env,
            is_interactive=False,
        )

    bad_file = tmp_path / "bad.json"
    bad_file.write_text('["not", "a", "dict"]', encoding="utf-8")
    with pytest.raises(ValueError, match="objeto JSON"):
        load_player_aliases(bad_file)

    with pytest.raises(ValueError, match="não encontrado"):
        load_player_aliases(tmp_path / "missing.json")


def test_cli_players_diagnose_and_parse_resolution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    payload = _make_payload()
    payload_path = tmp_path / "match.json"
    payload_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")

    # 1. Subcomando players em JSON e tabela
    rc_players = cli.main(["players", str(payload_path)])
    assert rc_players == 0
    out_players = capsys.readouterr().out
    assert "mono_kawai" in out_players
    assert SID_FOCUS in out_players

    rc_players_json = cli.main(["players", str(payload_path), "--json"])
    assert rc_players_json == 0
    parsed_roster = json.loads(capsys.readouterr().out)
    assert len(parsed_roster) == 5
    assert any(item["steamid64"] == SID_FOCUS and item["is_focus"] for item in parsed_roster)

    # 2. diagnose em MatchPayload .json com --player apontando para o próprio foco
    rc_diag_ok = cli.main(
        ["diagnose", str(payload_path), "--player", "kawai", "--no-context", "--no-recommendations"]
    )
    assert rc_diag_ok == 0
    assert SID_FOCUS in capsys.readouterr().out

    # 3. diagnose em MatchPayload .json com --player apontando para OUTRO jogador -> erro claro (não analisa jogador errado)
    rc_diag_mismatch = cli.main(["diagnose", str(payload_path), "--player", "Ana"])
    assert rc_diag_mismatch == 1
    err_mismatch = capsys.readouterr().err
    assert SID_FOCUS in err_mismatch
    assert "Ana" in err_mismatch

    # 4. diagnose/parse em .dem com --player e --aliases resolvendo nick -> steamid64 antes do parse_demo
    fake_dem = tmp_path / "sample.dem"
    fake_dem.write_bytes(b"FAKE_DEM")
    roster = extract_players_from_payload(payload)
    called_focus_sids: list[str] = []

    monkeypatch.setattr(cli, "extract_players_from_demo", lambda _path: roster)

    def _fake_parse_demo(_path: Path, focus_steamid: str) -> MatchPayload:
        called_focus_sids.append(focus_steamid)
        return payload

    monkeypatch.setattr(cli, "parse_demo", _fake_parse_demo)

    rc_dem_nick = cli.main(
        ["diagnose", str(fake_dem), "--player", "kawai", "--no-context", "--no-recommendations"]
    )
    assert rc_dem_nick == 0
    assert called_focus_sids == [SID_FOCUS]
    _ = capsys.readouterr()

    # Alias local resolvido no subcomando parse
    aliases_path = tmp_path / "my_aliases.json"
    aliases_path.write_text(json.dumps({"meu_nick": SID_FOCUS}), encoding="utf-8")
    out_parsed = tmp_path / "parsed.json"
    rc_parse_alias = cli.main(
        [
            "parse",
            str(fake_dem),
            "--player",
            "meu_nick",
            "--aliases",
            str(aliases_path),
            "-o",
            str(out_parsed),
        ]
    )
    assert rc_parse_alias == 0
    assert called_focus_sids == [SID_FOCUS, SID_FOCUS]
    assert out_parsed.is_file()

    # SteamID64 ausente na demo em parse retorna erro 1 listando jogadores da demo
    rc_absent = cli.main(["parse", str(fake_dem), "--focus-steamid", SID_ABSENT])
    assert rc_absent == 1
    err_absent = capsys.readouterr().err
    assert "não encontrado na demo" in err_absent
    assert "mono_kawai" in err_absent


def test_extract_players_from_demo_ignores_pandas_nan_actor_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_dem = tmp_path / "nan_demo.dem"
    fake_dem.write_bytes(b"DEMO")

    class _FakeParser:
        def __init__(self, _path: str) -> None:
            pass

        def list_game_events(self) -> list[str]:
            return ["round_freeze_end", "player_death"]

    def _fake_parse_event(_parser: object, event_name: str) -> list[dict]:
        if event_name == "round_start":
            return [{"tick": 100}]
        if event_name == "round_freeze_end":
            return [{"tick": 200}]
        if event_name == "round_end":
            return [{"tick": 500, "winner": 3, "reason": 8}]
        if event_name == "player_death":
            return [
                {
                    "tick": 300,
                    "user_steamid": SID_ANA,
                    "user_name": "Ana",
                    "attacker_steamid": float("nan"),
                    "attacker_name": float("nan"),
                    "assister_steamid": float("nan"),
                    "assister_name": float("nan"),
                }
            ]
        return []

    def _fake_parse_ticks(_parser: object, ticks: list[int], *, base_props: list[str] | None = None) -> list[dict]:
        return [
            {
                "tick": 200,
                "steamid": SID_FOCUS,
                "name": "mono_kawai",
                "team_num": 3,
                "is_connected": 0,
                "is_bot": False,
            },
            {
                "tick": 200,
                "steamid": SID_ANA,
                "name": "Ana",
                "team_num": 2,
                "is_connected": 0,
                "is_bot": False,
            },
        ]

    monkeypatch.setattr(parser, "_import_demoparser2", lambda: _FakeParser)
    monkeypatch.setattr(parser, "_parse_event_resilient", _fake_parse_event)
    monkeypatch.setattr(parser, "_parse_ticks_resilient", _fake_parse_ticks)

    roster = parser.extract_players_from_demo(fake_dem)
    assert [p.steamid64 for p in roster] == [SID_FOCUS, SID_ANA]
    assert all(not p.bot for p in roster)

