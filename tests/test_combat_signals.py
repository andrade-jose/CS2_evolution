import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli, combat_signals
from cs2_agent.combat_signals import (
    COMBAT_SIGNALS_SCHEMA_VERSION,
    CombatSignalsConfig,
    CombatSignalsReport,
    RawCombatSignals,
    RawDamageEvent,
    analyze_combat_signals,
    classify_distance_m,
    export_combat_signals_json_schema,
    extract_raw_combat_signals,
    format_combat_signals,
    normalize_hitgroup,
)
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.engine import diagnose_match
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION

FOCUS_SID = "76561198000000001"
ENEMY_SID = "76561198000000002"
MATE_SID = "76561198000000003"
SHA_TEST = "9" * 64


def _make_payload(*, rounds_n: int = 4) -> MatchPayload:
    rounds = []
    for n in range(1, rounds_n + 1):
        base = (n - 1) * 5000 + 100
        rounds.append(
            {
                "n": n,
                "start": base,
                "freeze_end": base + 500,
                "end": base + 3500,
                "winner": "CT",
                "reason": "t_killed",
                "eq": {"CT": 20000, "T": 20000},
                "bomb": {"plant_tick": None, "site": None},
                "focus_side": "CT",
                "focus_disconnected": False,
            }
        )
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
                "rounds_total": rounds_n,
            },
            "players": [
                {"sid": FOCUS_SID, "name": "Focus", "start_side": "CT", "bot": False},
                {"sid": ENEMY_SID, "name": "Enemy", "start_side": "T", "bot": False},
            ],
            "rounds": rounds,
            "kills": [],
            "engagements": [],
            "shots": [],
            "utility": [],
        }
    )


def _make_raw(
    *,
    events: list[RawDamageEvent] | None = None,
    rounds_valid: int = 10,
) -> RawCombatSignals:
    return RawCombatSignals(
        demo_sha256=SHA_TEST,
        map="de_cache",
        source="valve",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        rounds_valid=rounds_valid,
        events=events or [],
    )


def test_combat_signals_schema_strict_and_bundle_backward_compat() -> None:
    schema_obj = export_combat_signals_json_schema()
    assert schema_obj["additionalProperties"] is False
    for def_schema in schema_obj.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False

    rep = analyze_combat_signals(_make_raw())
    assert rep.combat_signals_schema_version == COMBAT_SIGNALS_SCHEMA_VERSION

    dumped = rep.model_dump()
    dumped["extra_prop"] = 1
    with pytest.raises(ValidationError):
        CombatSignalsReport.model_validate(dumped)

    payload = _make_payload()
    diag = diagnose_match(payload)
    rec = build_recommendations(diag)
    legacy_bundle = {
        "bundle_schema_version": "1.0.0",
        "diagnostic": diag.model_dump(),
        "recommendations": rec.model_dump(),
    }
    parsed_legacy = DiagnoseBundle.model_validate(legacy_bundle)
    assert parsed_legacy.combat_signals is None

    new_bundle = DiagnoseBundle(diagnostic=diag, recommendations=rec, combat_signals=rep)
    reloaded = DiagnoseBundle.model_validate_json(new_bundle.model_dump_json())
    assert reloaded.combat_signals == rep


def test_adr_team_damage_filtering_and_low_sample() -> None:
    assert normalize_hitgroup("neck") == "head"
    assert normalize_hitgroup("left_leg") == "legs"
    assert normalize_hitgroup("right_arm") == "arms"
    assert normalize_hitgroup("generic") == "other"
    assert classify_distance_m(9.9) == "close"
    assert classify_distance_m(10.0) == "medium"
    assert classify_distance_m(25.1) == "long"

    events = [
        # Dano efetivo vs raw (overkill 400 -> efetivo 100)
        RawDamageEvent(
            round=1,
            tick=1000,
            direction="dealt",
            opponent_steamid=ENEMY_SID,
            weapon="awp",
            hitgroup="chest",
            dmg_health_raw=400,
            dmg_health_effective=100,
            dmg_armor=5,
            distance_m=18.0,
            is_kill_hit=True,
        ),
        # Dano recebido
        RawDamageEvent(
            round=2,
            tick=5000,
            direction="taken",
            opponent_steamid=ENEMY_SID,
            weapon="ak47",
            hitgroup="stomach",
            dmg_health_raw=35,
            dmg_health_effective=35,
            dmg_armor=4,
            distance_m=14.0,
        ),
        # Fogo amigo -> contabilizado separado, fora do ADR inimigo
        RawDamageEvent(
            round=3,
            tick=9000,
            direction="dealt",
            opponent_steamid=MATE_SID,
            weapon="hegrenade",
            hitgroup="generic",
            dmg_health_raw=20,
            dmg_health_effective=20,
            is_team_damage=True,
        ),
        # Pós-round e round inválido -> ignorados
        RawDamageEvent(
            round=4,
            tick=14000,
            direction="dealt",
            opponent_steamid=ENEMY_SID,
            weapon="ak47",
            hitgroup="head",
            dmg_health_raw=100,
            dmg_health_effective=100,
            is_post_round=True,
        ),
        RawDamageEvent(
            round=5,
            tick=18000,
            direction="dealt",
            opponent_steamid=ENEMY_SID,
            weapon="ak47",
            hitgroup="head",
            dmg_health_raw=100,
            dmg_health_effective=100,
            round_valid=False,
        ),
    ]

    rep = analyze_combat_signals(_make_raw(events=events, rounds_valid=10))
    a = rep.adr_summary
    assert a.status == "ok"
    assert a.damage_dealt_raw == 400
    assert a.damage_dealt_effective == 100
    assert a.adr == 10.0
    assert a.damage_taken_effective == 35
    assert a.adr_taken == 3.5
    assert a.damage_diff_per_round == 6.5
    assert a.team_damage_dealt == 20
    assert a.hits_dealt == 1
    assert a.hits_taken == 1

    # Amostra baixa (< 8 rounds) -> insufficient_data
    low_rep = analyze_combat_signals(_make_raw(events=events[:2], rounds_valid=4))
    assert low_rep.adr_summary.status == "insufficient_data"
    assert any("ADR:" in note for note in low_rep.insufficient_data_notes)


def test_hitgroup_and_distance_gates_detect_notable_and_suppress_low_sample() -> None:
    # 16 hits direcionados: 1 head (6.25% < 10%), 5 legs (31.25% >= 22%), 6 chest, 4 stomach
    # + 2 generic (other -> fora de directed_hits)
    events: list[RawDamageEvent] = []
    # 10 hits curtos (<10m) e 8 hits médios (10-25m)
    for i in range(18):
        if i == 0:
            hg = "head"
        elif 1 <= i <= 5:
            hg = "left_leg" if i % 2 == 0 else "right_leg"
        elif 6 <= i <= 11:
            hg = "chest"
        elif 12 <= i <= 15:
            hg = "stomach"
        else:
            hg = "generic"

        dist = 7.5 if i < 10 else 18.0
        events.append(
            RawDamageEvent(
                round=(i // 2) + 1,
                tick=1000 + i * 50,
                direction="dealt",
                opponent_steamid=ENEMY_SID,
                weapon="ak47" if hg != "generic" else "hegrenade",
                hitgroup=hg,
                dmg_health_raw=30,
                dmg_health_effective=30,
                distance_m=dist if hg != "generic" else None,
            )
        )

    rep = analyze_combat_signals(_make_raw(events=events, rounds_valid=10))
    hg = rep.hitgroup_distribution
    assert hg.status == "notable"
    assert hg.total_hits == 18
    assert hg.directed_hits == 16
    assert hg.head_hit_rate == round(1 / 16, 4)
    assert hg.legs_hit_rate == round(5 / 16, 4)
    assert [b.hitgroup for b in hg.buckets] == ["head", "chest", "stomach", "arms", "legs", "other"]

    dp = rep.distance_profile
    assert dp.status == "ok"
    assert dp.hits_with_distance == 16
    assert dp.median_distance_m == 7.5
    by_b = {b.bucket: b for b in dp.buckets}
    assert by_b["close"].hits == 10 and by_b["close"].sufficient_sample is True
    assert by_b["medium"].hits == 6 and by_b["medium"].sufficient_sample is False
    assert by_b["long"].hits == 0 and by_b["long"].sufficient_sample is False

    # Baixa amostra (<15 hits direcionados e <8 em qualquer distância) -> ambos insufficient_data
    low_rep = analyze_combat_signals(_make_raw(events=events[:5], rounds_valid=10))
    assert low_rep.hitgroup_distribution.status == "insufficient_data"
    assert low_rep.distance_profile.status == "insufficient_data"
    assert any("hitgroup" in n for n in low_rep.insufficient_data_notes)
    assert any("distância" in n for n in low_rep.insufficient_data_notes)


def test_combat_signals_determinism_with_shuffled_events() -> None:
    events = [
        RawDamageEvent(
            round=1,
            tick=1000,
            direction="dealt",
            opponent_steamid=ENEMY_SID,
            weapon="ak47",
            hitgroup="head",
            dmg_health_raw=108,
            dmg_health_effective=100,
            distance_m=15.5,
            is_kill_hit=True,
        ),
        RawDamageEvent(
            round=2,
            tick=6000,
            direction="taken",
            opponent_steamid=ENEMY_SID,
            weapon="m4a1",
            hitgroup="chest",
            dmg_health_raw=26,
            dmg_health_effective=26,
            distance_m=12.0,
        ),
        RawDamageEvent(
            round=3,
            tick=11000,
            direction="dealt",
            opponent_steamid=ENEMY_SID,
            weapon="ak47",
            hitgroup="stomach",
            dmg_health_raw=34,
            dmg_health_effective=34,
            distance_m=28.0,
        ),
    ]
    r1 = analyze_combat_signals(_make_raw(events=events, rounds_valid=10))
    r2 = analyze_combat_signals(_make_raw(events=list(reversed(events)), rounds_valid=10))
    assert r1.model_dump_json() == r2.model_dump_json()


def test_extract_raw_combat_signals_caps_overkill_and_excludes_team_damage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_dem = tmp_path / "combat.dem"
    fake_dem.write_bytes(b"DEMO_BYTES")

    class _FakeParser:
        def __init__(self, _path: str) -> None:
            pass

        def parse_header(self) -> dict:
            return {"map_name": "de_cache", "tickrate": 64, "server_name": "Valve"}

        def list_game_events(self) -> list[str]:
            return ["round_freeze_end", "player_hurt", "bullet_damage"]

        def parse_events(self, _names: list[str], **_kwargs) -> list[tuple[str, list[dict]]]:
            return [
                ("round_start", [{"tick": 100}]),
                ("round_freeze_end", [{"tick": 200}]),
                ("round_end", [{"tick": 1500, "winner": 3, "reason": 8}]),
                (
                    "player_hurt",
                    [
                        # Aliado tira 65 HP do inimigo antes (de 100 -> 35)
                        {
                            "tick": 500,
                            "attacker_steamid": MATE_SID,
                            "attacker_name": "Mate",
                            "user_steamid": ENEMY_SID,
                            "user_name": "Enemy",
                            "weapon": "m4a1",
                            "hitgroup": "chest",
                            "dmg_health": 65,
                            "dmg_armor": 5,
                            "health": 35,
                        },
                        # Foco dá headshot de AWP com overkill raw=440 -> efetivo=35!
                        {
                            "tick": 600,
                            "attacker_steamid": FOCUS_SID,
                            "attacker_name": "Focus",
                            "user_steamid": ENEMY_SID,
                            "user_name": "Enemy",
                            "weapon": "awp",
                            "hitgroup": "head",
                            "dmg_health": 440,
                            "dmg_armor": 0,
                            "health": 0,
                        },
                        # Fogo amigo do foco em MATE_SID -> marcado is_team_damage=True
                        {
                            "tick": 700,
                            "attacker_steamid": FOCUS_SID,
                            "attacker_name": "Focus",
                            "user_steamid": MATE_SID,
                            "user_name": "Mate",
                            "weapon": "hegrenade",
                            "hitgroup": "generic",
                            "dmg_health": 18,
                            "dmg_armor": 0,
                            "health": 82,
                        },
                    ],
                ),
                (
                    "bullet_damage",
                    [
                        {
                            "tick": 600,
                            "attacker_steamid": FOCUS_SID,
                            "attacker_name": "Focus",
                            "victim_steamid": ENEMY_SID,
                            "victim_name": "Enemy",
                            "distance": 1000.0,  # 25.4m -> long
                        }
                    ],
                ),
            ]

    def _fake_ticks(_parser, ticks: list[int], *, base_props=None) -> list[dict]:
        return [
            {"tick": 200, "steamid": FOCUS_SID, "name": "Focus", "team_num": 3, "is_connected": 0},
            {"tick": 200, "steamid": MATE_SID, "name": "Mate", "team_num": 3, "is_connected": 0},
            {"tick": 200, "steamid": ENEMY_SID, "name": "Enemy", "team_num": 2, "is_connected": 0},
        ]

    monkeypatch.setattr(combat_signals, "_import_demoparser2", lambda: _FakeParser)
    monkeypatch.setattr(combat_signals, "_parse_ticks_resilient", _fake_ticks)

    raw = extract_raw_combat_signals(fake_dem, focus_steamid=FOCUS_SID)
    assert raw.rounds_valid == 1
    assert len(raw.events) == 2  # o dano do aliado no inimigo não envolve foco

    enemy_hit = next(e for e in raw.events if not e.is_team_damage)
    assert enemy_hit.dmg_health_raw == 440
    assert enemy_hit.dmg_health_effective == 35
    assert enemy_hit.distance_m == 25.4
    assert enemy_hit.is_kill_hit is True

    rep = analyze_combat_signals(raw, config=CombatSignalsConfig(min_rounds_for_adr=1))
    assert rep.adr_summary.damage_dealt_effective == 35
    assert rep.adr_summary.team_damage_dealt == 18


def test_cli_combat_diagnose_integration_and_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    payload = _make_payload()
    fake_dem = tmp_path / "match.dem"
    fake_dem.write_bytes(b"FAKE_DEM")

    sample_events = [
        RawDamageEvent(
            round=n,
            tick=600 + (n - 1) * 5000,
            direction="dealt",
            opponent_steamid=ENEMY_SID,
            weapon="ak47",
            hitgroup="head" if n <= 2 else "chest",
            dmg_health_raw=30,
            dmg_health_effective=30,
            distance_m=15.0,
        )
        for n in range(1, 16)
    ]
    sample_combat = analyze_combat_signals(_make_raw(events=sample_events, rounds_valid=15))

    monkeypatch.setattr(cli, "parse_demo", lambda _path, focus_steamid: payload)
    monkeypatch.setattr(cli, "analyze_combat_signals_from_file", lambda _path, _sid: sample_combat)

    # 1. Subcomando combat --json
    assert cli.main(["combat", str(fake_dem), "--focus-steamid", FOCUS_SID, "--json"]) == 0
    parsed = CombatSignalsReport.model_validate_json(capsys.readouterr().out)
    assert parsed.adr_summary.damage_dealt_effective == 450
    assert parsed.adr_summary.adr == 30.0

    # 2. diagnose em .dem exibe seção de Dano e Combate
    assert cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "--no-recommendations"]) == 0
    out_diag = capsys.readouterr().out
    assert "=== Dano e Combate (ADR, Hitgroups e Distância) ===" in out_diag

    # 3. --no-context suprime a seção textual
    assert (
        cli.main(
            ["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "--no-context", "--no-recommendations"]
        )
        == 0
    )
    assert "=== Dano e Combate" not in capsys.readouterr().out

    # 4. -o diag.json mantém DiagnosticReport (1.0.0) puro e --with-recommendations inclui combat_signals
    diag_file = tmp_path / "diag.json"
    assert cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "-o", str(diag_file)]) == 0
    _ = capsys.readouterr()
    diag_raw = json.loads(diag_file.read_text(encoding="utf-8"))
    assert "combat_signals" not in diag_raw
    DiagnosticReport.model_validate(diag_raw)

    bundle_file = tmp_path / "bundle.json"
    assert (
        cli.main(
            [
                "diagnose",
                str(fake_dem),
                "--focus-steamid",
                FOCUS_SID,
                "--with-recommendations",
                "-o",
                str(bundle_file),
            ]
        )
        == 0
    )
    _ = capsys.readouterr()
    bundle = DiagnoseBundle.model_validate_json(bundle_file.read_text(encoding="utf-8"))
    assert bundle.combat_signals is not None
    assert bundle.combat_signals.adr_summary.adr == 30.0

    # 5. schema --target combat
    assert cli.main(["schema", "--target", "combat"]) == 0
    combat_schema = json.loads(capsys.readouterr().out)
    assert combat_schema["title"] == "CombatSignalsReport"
    assert combat_schema["additionalProperties"] is False

    text = format_combat_signals(sample_combat)
    assert "=== Dano e Combate (ADR, Hitgroups e Distância) ===" in text
    assert "Média (10-25m)" in text
