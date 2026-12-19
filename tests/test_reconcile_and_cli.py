import json
from pathlib import Path

from cs2_agent import cli
from cs2_agent.normalizer import CanonicalEvent, RawDemoData, normalize_demo
from cs2_agent.reconcile import build_reconciliation, format_reconciliation_table

FOCUS_SID = "76561198000000001"
ENEMY_SID = "76561198000000002"
MATE_SID = "76561198000000003"
SHA_ONE = "1" * 64


def _sample_raw_demo() -> RawDemoData:
    events = [
        CanonicalEvent(name="round_start", tick=100, data={}),
        CanonicalEvent(name="round_freeze_end", tick=200, data={}),
        CanonicalEvent(
            name="player_death",
            tick=400,
            data={
                "attacker_steamid": FOCUS_SID,
                "user_steamid": ENEMY_SID,
                "assister_steamid": MATE_SID,
                "weapon": "ak47",
                "headshot": True,
            },
        ),
        CanonicalEvent(name="round_end", tick=600, data={"winner": 3, "reason": 8}),
        CanonicalEvent(name="round_start", tick=700, data={}),
        CanonicalEvent(name="round_freeze_end", tick=800, data={}),
        CanonicalEvent(
            name="player_death",
            tick=1000,
            data={
                "attacker_steamid": ENEMY_SID,
                "user_steamid": FOCUS_SID,
                "weapon": "glock",
                "headshot": False,
            },
        ),
        CanonicalEvent(name="round_end", tick=1200, data={"winner": 2, "reason": 9}),
    ]
    tick_states = [
        {"tick": 200, "steamid": FOCUS_SID, "name": "Focus", "team_num": 3, "X": 0, "Y": 0, "Z": 0, "current_equip_value": 4000},
        {"tick": 200, "steamid": MATE_SID, "name": "Mate", "team_num": 3, "X": 1, "Y": 0, "Z": 0, "current_equip_value": 3500},
        {"tick": 200, "steamid": ENEMY_SID, "name": "Enemy", "team_num": 2, "X": 100, "Y": 0, "Z": 0, "current_equip_value": 4100},
        {"tick": 800, "steamid": FOCUS_SID, "name": "Focus", "team_num": 3, "X": 0, "Y": 0, "Z": 0, "current_equip_value": 2000},
        {"tick": 800, "steamid": ENEMY_SID, "name": "Enemy", "team_num": 2, "X": 100, "Y": 0, "Z": 0, "current_equip_value": 3900},
    ]
    return RawDemoData(
        demo_sha256=SHA_ONE,
        parser_version="0.42.2",
        game_build=14030,
        source="valve",
        map_name="de_dust2",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )


def test_reconciliation_kda_and_scoreboard() -> None:
    payload = normalize_demo(_sample_raw_demo())
    report = build_reconciliation(payload)

    assert report.ct_score == 1
    assert report.t_score == 1
    assert len(report.rounds) == 2

    by_sid = {row.sid: row for row in report.players}
    assert by_sid[FOCUS_SID].kills == 1
    assert by_sid[FOCUS_SID].deaths == 1
    assert by_sid[FOCUS_SID].hs_pct == 100.0
    assert by_sid[MATE_SID].assists == 1

    text = format_reconciliation_table(report)
    assert "CT 1 x 1 T" in text
    assert "de_dust2" in text


def test_cli_schema_validate_reconcile_and_parse(tmp_path: Path, monkeypatch, capsys) -> None:
    schema_path = tmp_path / "schema.json"
    assert cli.main(["schema", "-o", str(schema_path)]) == 0
    schema_data = json.loads(schema_path.read_text(encoding="utf-8"))
    assert schema_data["additionalProperties"] is False

    payload = normalize_demo(_sample_raw_demo())
    demo_fake = tmp_path / "fake.dem"
    demo_fake.write_bytes(b"DEMO_PLACEHOLDER")
    out_json = tmp_path / "match.json"

    monkeypatch.setattr(cli, "parse_demo", lambda path, focus_steamid: payload)

    rc = cli.main(["parse", str(demo_fake), "--focus-steamid", FOCUS_SID, "-o", str(out_json), "--reconcile"])
    assert rc == 0
    captured = capsys.readouterr()
    assert "Placar Final: CT 1 x 1 T" in captured.out
    assert out_json.exists()

    rc_val = cli.main(["validate", str(out_json)])
    assert rc_val == 0
    captured_val = capsys.readouterr()
    assert "schema_version=1.0.0" in captured_val.out

    rc_rec = cli.main(["reconcile", str(out_json)])
    assert rc_rec == 0
    captured_rec = capsys.readouterr()
    assert "K / D / A por Jogador" in captured_rec.out
