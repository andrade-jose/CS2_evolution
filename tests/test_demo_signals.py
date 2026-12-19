import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli, demo_signals
from cs2_agent.demo_signals import (
    DEMO_SIGNALS_SCHEMA_VERSION,
    DemoSignalsReport,
    RawDeathSignal,
    RawDemoSignals,
    RawInterruptEvent,
    RawReloadEvent,
    analyze_demo_signals,
    export_demo_signals_json_schema,
    extract_raw_demo_signals,
    format_demo_signals,
    normalize_combat_utility,
)
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.engine import diagnose_match
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION

FOCUS_SID = "76561198000000001"
ENEMY_SID = "76561198000000002"
SHA_TEST = "f" * 64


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
                "map": "de_nuke",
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
    deaths: list[RawDeathSignal] | None = None,
    reloads: list[RawReloadEvent] | None = None,
    interrupts: list[RawInterruptEvent] | None = None,
    rounds_valid: int = 20,
) -> RawDemoSignals:
    return RawDemoSignals(
        demo_sha256=SHA_TEST,
        map="de_nuke",
        source="valve",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        rounds_valid=rounds_valid,
        deaths=deaths or [],
        reloads=reloads or [],
        interrupts=interrupts or [],
    )


def test_demo_signals_schema_strict_and_bundle_backward_compat() -> None:
    schema_obj = export_demo_signals_json_schema()
    assert schema_obj["additionalProperties"] is False
    for def_schema in schema_obj.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False

    report = analyze_demo_signals(_make_raw())
    assert report.demo_signals_schema_version == DEMO_SIGNALS_SCHEMA_VERSION

    raw_dict = report.model_dump()
    raw_dict["extra_field"] = True
    with pytest.raises(ValidationError):
        DemoSignalsReport.model_validate(raw_dict)

    payload = _make_payload()
    diag = diagnose_match(payload)
    rec = build_recommendations(diag)
    legacy_bundle = {
        "bundle_schema_version": "1.0.0",
        "diagnostic": diag.model_dump(),
        "recommendations": rec.model_dump(),
    }
    parsed_legacy = DiagnoseBundle.model_validate(legacy_bundle)
    assert parsed_legacy.demo_signals is None

    bundle_with_signals = DiagnoseBundle(diagnostic=diag, recommendations=rec, demo_signals=report)
    reloaded = DiagnoseBundle.model_validate_json(bundle_with_signals.model_dump_json())
    assert reloaded.demo_signals == report


def test_utility_lost_on_death_normalization_thresholds_and_low_sample() -> None:
    assert normalize_combat_utility("Flashbang") == "flash"
    assert normalize_combat_utility("Smoke Grenade") == "smoke"
    assert normalize_combat_utility("High Explosive Grenade") == "he"
    assert normalize_combat_utility("Molotov") == "molotov"
    assert normalize_combat_utility("Incendiary Grenade") == "molotov"
    assert normalize_combat_utility("Decoy Grenade") is None
    assert normalize_combat_utility("C4 Explosive") is None
    assert normalize_combat_utility("AK-47") is None

    # 1. Amostra baixa (< 8 mortes) -> insufficient_data sem falso positivo
    low_raw = _make_raw(
        deaths=[
            RawDeathSignal(
                round=n,
                tick=1000 + n * 100,
                zone="Outside",
                inventory_items=["Flashbang", "Smoke Grenade"],
            )
            for n in range(1, 5)
        ]
    )
    low_rep = analyze_demo_signals(low_raw)
    assert low_rep.utility_lost_on_death.status == "insufficient_data"
    assert low_rep.utility_lost_on_death.eligible_deaths == 4
    assert low_rep.utility_lost_on_death.deaths_with_utility == 4
    assert any("Utilitárias na morte" in note for note in low_rep.insufficient_data_notes)

    # 2. Amostra suficiente (>= 8 mortes) com taxa >= 45%, ignorando Decoy/pós-round/round inválido
    deaths = [
        # Ignorada: pós-round
        RawDeathSignal(
            round=1,
            tick=4000,
            zone="Lobby",
            inventory_items=["Flashbang", "Flashbang"],
            is_post_round=True,
        ),
        # Ignorada: round inválido
        RawDeathSignal(
            round=2,
            tick=8000,
            zone="Lobby",
            inventory_items=["Smoke Grenade"],
            round_valid=False,
        ),
        # Elegível com 3 utilitárias (inclui 2 flashes e 1 HE; ignora Decoy e Zeus)
        RawDeathSignal(
            round=3,
            tick=12000,
            zone="BombsiteB",
            inventory_items=[
                "AK-47",
                "Flashbang",
                "Flashbang",
                "High Explosive Grenade",
                "Decoy Grenade",
                "Zeus x27",
            ],
        ),
        # Elegível com 2 utilitárias
        RawDeathSignal(
            round=4,
            tick=16000,
            zone="Outside",
            inventory_items=["Smoke Grenade", "Incendiary Grenade"],
        ),
        # Elegível com 1 utilitária
        RawDeathSignal(
            round=5,
            tick=20000,
            zone="Tunnels",
            inventory_items=["Molotov"],
        ),
        # Elegível com 1 utilitária
        RawDeathSignal(
            round=6,
            tick=24000,
            zone="Tunnels",
            inventory_items=["Flashbang"],
        ),
    ]
    # Mais 4 mortes limpas (apenas arma + Decoy) -> total = 8 elegíveis, 4 com util (50%)
    for n in range(7, 11):
        deaths.append(
            RawDeathSignal(
                round=n,
                tick=n * 4000,
                zone="Ramp",
                inventory_items=["AK-47", "Decoy Grenade"],
            )
        )

    notable_rep = analyze_demo_signals(_make_raw(deaths=deaths))
    u = notable_rep.utility_lost_on_death
    assert u.status == "notable"
    assert u.eligible_deaths == 8
    assert u.deaths_with_utility == 4
    assert u.death_with_utility_rate == 0.5
    assert u.total_utilities_lost == 7
    assert u.by_type.flash == 3
    assert u.by_type.smoke == 1
    assert u.by_type.molotov == 2
    assert u.by_type.he == 1
    # Top evidência ordenada por (-total_lost, round, tick): R3 (3 utils), R4 (2 utils) primeiro
    assert [(ev.round, ev.tick) for ev in u.evidence[:2]] == [(3, 12000), (4, 16000)]

    # 3. Amostra suficiente mas taxa abaixo do limiar -> ok
    ok_deaths = [
        RawDeathSignal(round=1, tick=1000, zone="A", inventory_items=["Flashbang"]),
        RawDeathSignal(round=2, tick=5000, zone="A", inventory_items=["Smoke Grenade"]),
    ] + [
        RawDeathSignal(round=n, tick=n * 4000, zone="A", inventory_items=["AK-47"])
        for n in range(3, 11)
    ]
    ok_rep = analyze_demo_signals(_make_raw(deaths=ok_deaths))
    assert ok_rep.utility_lost_on_death.status == "ok"


def test_deaths_during_reload_window_interrupts_and_conservatism() -> None:
    # 64 tickrate => janela padrão 2.2s = 141 ticks
    reloads = [
        # R1: reload@1000, death@1064 (1.0s) SEM interrupção -> CONTA
        RawReloadEvent(round=1, tick=1000),
        # R2: reload@5000, fire@5040, death@5080 (1.25s) COM tiro intermediário -> NÃO conta
        RawReloadEvent(round=2, tick=5000),
        # R3: reload@9000, equip@9030, death@9070 (1.09s) COM troca de item -> NÃO conta
        RawReloadEvent(round=3, tick=9000),
        # R4: reload@13000, death@13300 (4.69s) FORA da janela -> NÃO conta
        RawReloadEvent(round=4, tick=13000),
        # R5: reload@17000, death@17096 (1.5s) SEM interrupção -> CONTA
        RawReloadEvent(round=5, tick=17000),
        # R6: pós-round ignorado
        RawReloadEvent(round=6, tick=25000, is_post_round=True),
    ]
    deaths = [
        RawDeathSignal(round=1, tick=1064, zone="Outside", active_weapon="USP-S"),
        RawDeathSignal(round=2, tick=5080, zone="Lobby", active_weapon="AK-47"),
        RawDeathSignal(round=3, tick=9070, zone="Ramp", active_weapon="Desert Eagle"),
        RawDeathSignal(round=4, tick=13300, zone="Mini", active_weapon="M4A4"),
        RawDeathSignal(round=5, tick=17096, zone="BombsiteB", active_weapon="P90"),
        RawDeathSignal(round=6, tick=25050, zone="Tunnels", active_weapon="AK-47", is_post_round=True),
    ]
    interrupts = [
        RawInterruptEvent(round=2, tick=5040, kind="fire", item="ak47"),
        RawInterruptEvent(round=3, tick=9030, kind="equip", item="deagle"),
    ]

    rep = analyze_demo_signals(
        _make_raw(deaths=deaths, reloads=reloads, interrupts=interrupts)
    )
    r = rep.deaths_during_reload
    assert r.status == "notable"  # 2/5 = 40% >= 15% e min_reloads=5
    assert r.eligible_reloads == 5
    assert r.deaths_during_reload == 2
    assert r.reload_death_rate == 0.4
    assert [(ev.round, ev.reload_tick, ev.death_tick) for ev in r.events] == [
        (1, 1000, 1064),
        (5, 17000, 17096),
    ]
    assert r.events[0].delta_s == 1.0
    assert r.events[1].delta_s == 1.5

    # Baixa amostra (< 5 recargas) -> insufficient_data
    low_rep = analyze_demo_signals(
        _make_raw(deaths=deaths[:2], reloads=reloads[:2])
    )
    assert low_rep.deaths_during_reload.status == "insufficient_data"
    assert any("Mortes durante recarga" in note for note in low_rep.insufficient_data_notes)

    # 1 morte isolada em 6 recargas (< min_reload_deaths_for_notable=2) -> ok conservador
    single_raw = _make_raw(
        deaths=[deaths[0]] + [RawDeathSignal(round=n, tick=n * 4000, zone="A") for n in range(2, 7)],
        reloads=[RawReloadEvent(round=n, tick=n * 4000 - 500) for n in range(2, 7)] + [reloads[0]],
    )
    single_rep = analyze_demo_signals(single_raw)
    assert single_rep.deaths_during_reload.deaths_during_reload == 1
    assert single_rep.deaths_during_reload.status == "ok"


def test_demo_signals_determinism_with_shuffled_inputs() -> None:
    deaths_ordered = [
        RawDeathSignal(round=1, tick=1064, zone="A", inventory_items=["Flashbang", "Smoke Grenade"]),
        RawDeathSignal(round=2, tick=5000, zone="B", inventory_items=["Molotov"]),
    ]
    reloads_ordered = [
        RawReloadEvent(round=1, tick=1000),
        RawReloadEvent(round=2, tick=4500),
    ]

    rep_a = analyze_demo_signals(_make_raw(deaths=deaths_ordered, reloads=reloads_ordered))
    rep_b = analyze_demo_signals(
        _make_raw(deaths=list(reversed(deaths_ordered)), reloads=list(reversed(reloads_ordered)))
    )
    assert rep_a.model_dump_json() == rep_b.model_dump_json()


def test_extract_raw_demo_signals_reads_inventory_at_prev_tick_when_death_tick_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_dem = tmp_path / "inv_prev.dem"
    fake_dem.write_bytes(b"DEMO_BYTES")

    class _FakeParser:
        def __init__(self, _path: str) -> None:
            pass

        def parse_header(self) -> dict:
            return {"map_name": "de_nuke", "tickrate": 64, "server_name": "Valve"}

        def list_game_events(self) -> list[str]:
            return ["round_freeze_end", "player_death", "weapon_reload", "weapon_fire", "item_equip"]

        def parse_events(self, names: list[str], **_kwargs) -> list[tuple[str, list[dict]]]:
            return [
                ("round_start", [{"tick": 100}]),
                ("round_freeze_end", [{"tick": 200}]),
                ("round_end", [{"tick": 1200, "winner": 3, "reason": 8}]),
                ("weapon_reload", [{"tick": 550, "user_steamid": FOCUS_SID, "user_name": "Focus"}]),
                ("player_death", [{"tick": 600, "user_steamid": FOCUS_SID, "user_name": "Focus"}]),
            ]

    def _fake_ticks(_parser, ticks: list[int], *, base_props=None) -> list[dict]:
        rows = []
        for t in ticks:
            if t == 200:
                rows.append(
                    {
                        "tick": 200,
                        "steamid": FOCUS_SID,
                        "name": "Focus",
                        "team_num": 3,
                        "is_connected": 0,
                        "inventory": ["USP-S"],
                        "active_weapon_name": "USP-S",
                        "last_place_name": "Lobby",
                    }
                )
            elif t == 599:
                rows.append(
                    {
                        "tick": 599,
                        "steamid": FOCUS_SID,
                        "name": "Focus",
                        "team_num": 3,
                        "is_connected": 0,
                        "inventory": ["AK-47", "Flashbang", "Smoke Grenade"],
                        "active_weapon_name": "AK-47",
                        "last_place_name": "Outside",
                    }
                )
            elif t == 600:
                # Source 2 limpa inventory exatamente no death_tick
                rows.append(
                    {
                        "tick": 600,
                        "steamid": FOCUS_SID,
                        "name": "Focus",
                        "team_num": 3,
                        "is_connected": 0,
                        "inventory": [],
                        "active_weapon_name": None,
                        "last_place_name": "Outside",
                    }
                )
        return rows

    monkeypatch.setattr(demo_signals, "_import_demoparser2", lambda: _FakeParser)
    monkeypatch.setattr(demo_signals, "_parse_ticks_resilient", _fake_ticks)

    raw = extract_raw_demo_signals(fake_dem, focus_steamid=FOCUS_SID)
    assert raw.rounds_valid == 1
    assert len(raw.deaths) == 1
    assert raw.deaths[0].inventory_items == ["AK-47", "Flashbang", "Smoke Grenade"]
    assert raw.deaths[0].active_weapon == "AK-47"
    assert raw.deaths[0].zone == "Outside"

    report = analyze_demo_signals(raw)
    assert report.utility_lost_on_death.deaths_with_utility == 1
    assert report.utility_lost_on_death.total_utilities_lost == 2
    assert report.deaths_during_reload.deaths_during_reload == 1


def test_cli_signals_diagnose_integration_and_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    payload = _make_payload()
    fake_dem = tmp_path / "match.dem"
    fake_dem.write_bytes(b"FAKE_DEM")

    sample_signals = analyze_demo_signals(
        _make_raw(
            deaths=[
                RawDeathSignal(
                    round=n,
                    tick=600 + (n - 1) * 5000,
                    zone="BombsiteB",
                    active_weapon="AK-47",
                    inventory_items=["Flashbang", "Smoke Grenade"],
                )
                for n in range(1, 9)
            ],
            reloads=[
                RawReloadEvent(round=n, tick=550 + (n - 1) * 5000)
                for n in range(1, 6)
            ],
        )
    )

    monkeypatch.setattr(cli, "parse_demo", lambda _path, focus_steamid: payload)
    monkeypatch.setattr(cli, "analyze_demo_signals_from_file", lambda _path, _sid: sample_signals)

    # 1. Subcomando signals --json
    rc_sig = cli.main(["signals", str(fake_dem), "--focus-steamid", FOCUS_SID, "--json"])
    assert rc_sig == 0
    parsed_sig = DemoSignalsReport.model_validate_json(capsys.readouterr().out)
    assert parsed_sig.utility_lost_on_death.status == "notable"
    assert parsed_sig.deaths_during_reload.status == "notable"

    # 2. diagnose em .dem exibe seção de Sinais Diretos da Demo no terminal
    rc_diag = cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "--no-recommendations"])
    assert rc_diag == 0
    out_diag = capsys.readouterr().out
    assert "=== Sinais Diretos da Demo (Utilitárias na Morte e Recarga) ===" in out_diag
    assert "Média quando morre com granadas:" in out_diag

    # 3. --no-context suprime a seção textual
    rc_no_ctx = cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "--no-context", "--no-recommendations"])
    assert rc_no_ctx == 0
    assert "=== Sinais Diretos da Demo" not in capsys.readouterr().out

    # 4. -o diag.json mantém DiagnosticReport (1.0.0) puro e --with-recommendations inclui demo_signals
    diag_file = tmp_path / "diag.json"
    assert cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "-o", str(diag_file)]) == 0
    _ = capsys.readouterr()
    diag_raw = json.loads(diag_file.read_text(encoding="utf-8"))
    assert "demo_signals" not in diag_raw
    DiagnosticReport.model_validate(diag_raw)

    bundle_file = tmp_path / "bundle.json"
    assert (
        cli.main(
            ["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "--with-recommendations", "-o", str(bundle_file)]
        )
        == 0
    )
    _ = capsys.readouterr()
    bundle = DiagnoseBundle.model_validate_json(bundle_file.read_text(encoding="utf-8"))
    assert bundle.demo_signals is not None
    assert bundle.demo_signals.utility_lost_on_death.deaths_with_utility == 8

    # 5. schema --target signals
    assert cli.main(["schema", "--target", "signals"]) == 0
    sig_schema = json.loads(capsys.readouterr().out)
    assert sig_schema["title"] == "DemoSignalsReport"
    assert sig_schema["additionalProperties"] is False

    # Formatação textual explícita
    text = format_demo_signals(sample_signals)
    assert "Utilitárias perdidas na morte [NOTÁVEL]" in text
    assert "Mortes durante recarga [NOTÁVEL]" in text
