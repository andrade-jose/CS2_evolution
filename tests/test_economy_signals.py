import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli, economy_signals
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.economy_signals import (
    ECONOMY_SIGNALS_SCHEMA_VERSION,
    EconomySignalsReport,
    RawDefuseAttempt,
    RawEconomySignals,
    RawRoundEconomy,
    analyze_economy_signals,
    compute_loss_bonus,
    export_economy_signals_json_schema,
    extract_raw_economy_signals,
    format_economy_signals,
)
from cs2_agent.engine import diagnose_match
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION

FOCUS_SID = "76561198000000001"
ENEMY_SID = "76561198000000002"
MATE1_SID = "76561198000000003"
MATE2_SID = "76561198000000004"
MATE3_SID = "76561198000000005"
SHA_TEST = "8" * 64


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
    rounds: list[RawRoundEconomy] | None = None,
    defuse_attempts: list[RawDefuseAttempt] | None = None,
    rounds_valid: int | None = None,
) -> RawEconomySignals:
    rnds = rounds or []
    return RawEconomySignals(
        demo_sha256=SHA_TEST,
        map="de_nuke",
        source="valve",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        rounds_valid=len(rnds) if rounds_valid is None else rounds_valid,
        rounds=rnds,
        defuse_attempts=defuse_attempts or [],
    )


def test_economy_signals_schema_strict_loss_bonus_and_bundle_compat() -> None:
    schema_obj = export_economy_signals_json_schema()
    assert schema_obj["additionalProperties"] is False
    for def_schema in schema_obj.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False

    assert compute_loss_bonus(0) == 1400
    assert compute_loss_bonus(1) == 1900
    assert compute_loss_bonus(2) == 2400
    assert compute_loss_bonus(3) == 2900
    assert compute_loss_bonus(4) == 3400
    assert compute_loss_bonus(7) == 3400

    rep = analyze_economy_signals(_make_raw())
    assert rep.economy_signals_schema_version == ECONOMY_SIGNALS_SCHEMA_VERSION

    raw_dict = rep.model_dump()
    raw_dict["extra_key"] = "x"
    with pytest.raises(ValidationError):
        EconomySignalsReport.model_validate(raw_dict)

    payload = _make_payload()
    diag = diagnose_match(payload)
    rec = build_recommendations(diag)
    legacy_bundle = {
        "bundle_schema_version": "1.0.0",
        "diagnostic": diag.model_dump(),
        "recommendations": rec.model_dump(),
    }
    parsed_legacy = DiagnoseBundle.model_validate(legacy_bundle)
    assert parsed_legacy.economy_signals is None

    new_bundle = DiagnoseBundle(diagnostic=diag, recommendations=rec, economy_signals=rep)
    reloaded = DiagnoseBundle.model_validate_json(new_bundle.model_dump_json())
    assert reloaded.economy_signals == rep


def test_individual_economy_misalignments_loss_bonus_and_low_sample() -> None:
    # 1. Amostra baixa (< 8 não-pistol) -> insufficient_data sem falso positivo
    low_rounds = [
        RawRoundEconomy(
            round=1,
            eval_tick=3000,
            focus_side="CT",
            winner="T",
            is_pistol=True,
            focus_balance=200,
            focus_spent=600,
            focus_equip=600,
            teammate_equips=[600, 600, 600, 600],
            teammate_spends=[600, 600, 600, 600],
            team_equip_total=3000,
            consecutive_losses=1,
        ),
        RawRoundEconomy(
            round=2,
            eval_tick=8000,
            focus_side="CT",
            winner="T",
            is_pistol=False,
            focus_balance=0,
            focus_spent=3200,
            focus_equip=3400,
            teammate_equips=[800, 800, 900, 900],
            teammate_spends=[0, 0, 200, 200],
            team_equip_total=6800,
            consecutive_losses=2,
        ),
    ]
    low_rep = analyze_economy_signals(_make_raw(rounds=low_rounds))
    assert low_rep.individual_economy.status == "insufficient_data"
    assert any("Economia individual" in n for n in low_rep.insufficient_data_notes)

    # 2. Amostra suficiente (>= 8 rounds não-pistol) com os 3 desalinhamentos:
    # - R2: solo_force (foco força $3500 com aliados em eco <=$1000)
    # - R4: underbuy_with_cash ($2800 em caixa e equip=$1200 enquanto aliados com $4600+)
    # - R12: unspent_half_end (fim do half com $2400 sem gastar e equip=$2500)
    # - R1 (pistol) e R11 (round_valid=False) devem ser ignorados na taxa
    rounds = [
        RawRoundEconomy(
            round=1,
            eval_tick=3000,
            focus_side="CT",
            winner="T",
            is_pistol=True,
            focus_balance=800,
            focus_spent=0,
            focus_equip=200,
            teammate_equips=[500, 500, 500, 500],
            teammate_spends=[500, 500, 500, 500],
            team_equip_total=2200,
            consecutive_losses=1,
        ),
        RawRoundEconomy(
            round=2,
            eval_tick=8000,
            focus_side="CT",
            winner="T",
            focus_balance=100,
            focus_spent=3300,
            focus_equip=3500,
            teammate_equips=[600, 800, 700, 900],
            teammate_spends=[0, 200, 0, 300],
            team_equip_total=6500,
            consecutive_losses=2,
        ),
        RawRoundEconomy(
            round=4,
            eval_tick=18000,
            focus_side="CT",
            winner="T",
            focus_balance=2800,
            focus_spent=700,
            focus_equip=1200,
            teammate_equips=[4600, 4800, 4500, 4900],
            teammate_spends=[4600, 4800, 4500, 4900],
            team_equip_total=20000,
            consecutive_losses=0,
        ),
        RawRoundEconomy(
            round=11,
            eval_tick=52000,
            focus_side="CT",
            winner="T",
            round_valid=False,
            focus_balance=4000,
            focus_spent=0,
            focus_equip=200,
            teammate_equips=[4800, 4800, 4800, 4800],
            teammate_spends=[4000, 4000, 4000, 4000],
            team_equip_total=19400,
            consecutive_losses=0,
        ),
        RawRoundEconomy(
            round=12,
            eval_tick=58000,
            focus_side="CT",
            winner="CT",
            is_half_end=True,
            focus_balance=2400,
            focus_spent=1900,
            focus_equip=2500,
            teammate_equips=[4800, 4800, 5000, 4900],
            teammate_spends=[4800, 4800, 5000, 4900],
            team_equip_total=22000,
            consecutive_losses=0,
        ),
    ]
    for n in (3, 5, 6, 7, 8, 9, 10):
        rounds.append(
            RawRoundEconomy(
                round=n,
                eval_tick=n * 5000,
                focus_side="CT",
                winner="CT",
                focus_balance=400,
                focus_spent=4400,
                focus_equip=4800,
                teammate_equips=[4700, 4800, 4900, 4600],
                teammate_spends=[4000, 4200, 4100, 3900],
                team_equip_total=23800,
                consecutive_losses=1,
            )
        )

    rep = analyze_economy_signals(_make_raw(rounds=rounds))
    econ = rep.individual_economy
    assert econ.status == "notable"  # 3/10 = 30% >= 15%
    assert econ.eligible_rounds == 10
    assert econ.misaligned_rounds == 3
    assert econ.misaligned_rate == 0.3
    assert econ.solo_force_count == 1
    assert econ.underbuy_with_cash_count == 1
    assert econ.unspent_half_end_count == 1
    assert econ.max_consecutive_losses == 2
    assert [ev.kind for ev in econ.events] == ["solo_force", "underbuy_with_cash", "unspent_half_end"]
    assert [ev.round for ev in econ.evidence] == [2, 4, 12]


def test_defuse_kit_discipline_critical_rounds_attempts_and_low_sample() -> None:
    # 7 compras CT elegíveis (>= 6): apenas 1 com kit (14.3% < 25%),
    # 2 armados com 0 kits no time, 1 tentativa do foco sem kit (com 2 taps deduplicados!)
    ct_rounds = [
        RawRoundEconomy(
            round=1,
            eval_tick=3000,
            focus_side="CT",
            winner="T",
            is_pistol=True,
            focus_balance=200,
            focus_spent=600,
            focus_equip=600,
            team_equip_total=3000,
            bomb_planted=True,
            bomb_exploded=True,
        )
    ]
    for n in range(2, 9):
        has_kit = n == 2
        team_kits = 1 if has_kit else (0 if n in (3, 4) else 2)
        ct_rounds.append(
            RawRoundEconomy(
                round=n,
                eval_tick=n * 5000,
                focus_side="CT",
                winner="T" if n in (3, 4, 5) else "CT",
                focus_balance=800,
                focus_spent=4200,
                focus_equip=4600,
                focus_has_defuser=has_kit,
                team_kits_total=team_kits,
                team_equip_total=20000,
                bomb_planted=(n in (3, 4, 5)),
                bomb_exploded=(n in (3, 4, 5)),
            )
        )

    attempts = [
        # Dois taps do foco sem kit no mesmo round (R5) -> deduplica para 1 tentativa sem kit
        RawDefuseAttempt(round=5, tick=26000, by_focus=True, player_name="Focus", has_kit=False),
        RawDefuseAttempt(round=5, tick=26120, by_focus=True, player_name="Focus", has_kit=False),
        # Tentativa de aliado sem kit no R1 pistol
        RawDefuseAttempt(round=1, tick=4500, by_focus=False, player_name="Mate1", has_kit=False),
    ]

    rep = analyze_economy_signals(_make_raw(rounds=ct_rounds, defuse_attempts=attempts))
    kd = rep.defuse_kit_discipline
    assert kd.status == "notable"
    assert kd.ct_rounds_valid == 8
    assert kd.ct_kit_eligible_rounds == 7
    assert kd.focus_kit_rounds == 1
    assert kd.zero_team_kit_buy_rounds == 2
    assert kd.focus_defuse_attempts == 1
    assert kd.focus_defuse_without_kit == 1
    assert kd.team_defuse_attempts_without_kit == 2  # Focus em R5 + Mate1 em R1
    assert len(kd.critical_rounds) >= 2
    assert kd.evidence[0].round == 5  # Prioriza tentativa do foco sem kit

    # Amostra CT insuficiente (< 6 rounds elegíveis) -> insufficient_data
    low_ct = ct_rounds[:3]
    low_rep = analyze_economy_signals(_make_raw(rounds=low_ct))
    assert low_rep.defuse_kit_discipline.status == "insufficient_data"
    assert any("kit de defuse" in n for n in low_rep.insufficient_data_notes)


def test_economy_signals_determinism_with_shuffled_inputs() -> None:
    rounds = [
        RawRoundEconomy(
            round=n,
            eval_tick=n * 5000,
            focus_side="CT",
            winner="CT",
            focus_balance=500,
            focus_spent=4200,
            focus_equip=4600,
            focus_has_defuser=True,
            teammate_equips=[4500, 4600, 4700, 4800],
            teammate_spends=[4000, 4100, 4200, 4300],
            team_kits_total=3,
            team_equip_total=23200,
            consecutive_losses=n % 3,
        )
        for n in range(2, 11)
    ]
    attempts = [
        RawDefuseAttempt(round=3, tick=16000, by_focus=True, player_name="Focus", has_kit=True),
        RawDefuseAttempt(round=5, tick=26000, by_focus=False, player_name="Mate1", has_kit=False),
    ]
    r1 = analyze_economy_signals(_make_raw(rounds=rounds, defuse_attempts=attempts))
    r2 = analyze_economy_signals(
        _make_raw(rounds=list(reversed(rounds)), defuse_attempts=list(reversed(attempts)))
    )
    assert r1.model_dump_json() == r2.model_dump_json()


def test_extract_raw_economy_signals_uses_buytime_ended_and_filters_ct_defuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_dem = tmp_path / "econ.dem"
    fake_dem.write_bytes(b"DEMO_BYTES")

    class _FakeParser:
        def __init__(self, _path: str) -> None:
            pass

        def parse_header(self) -> dict:
            return {"map_name": "de_nuke", "tickrate": 64, "server_name": "Valve"}

        def list_game_events(self) -> list[str]:
            return [
                "round_freeze_end",
                "buytime_ended",
                "bomb_planted",
                "bomb_exploded",
                "bomb_begindefuse",
            ]

        def parse_events(self, _names: list[str], **_kwargs) -> list[tuple[str, list[dict]]]:
            return [
                ("round_start", [{"tick": 100}, {"tick": 5000}]),
                ("round_freeze_end", [{"tick": 200}, {"tick": 5200}]),
                ("buytime_ended", [{"tick": 800}, {"tick": 5800}]),
                ("round_end", [{"tick": 1500, "winner": 2, "reason": 1}, {"tick": 6500, "winner": 2, "reason": 9}]),
                ("bomb_planted", [{"tick": 1100}]),
                ("bomb_exploded", [{"tick": 1500}]),
                # R1 (CT): foco tenta defuse sem kit -> entra; R2 (T): inimigo tenta defuse -> ignorado!
                (
                    "bomb_begindefuse",
                    [
                        {"tick": 1300, "user_steamid": FOCUS_SID, "user_name": "Focus", "haskit": False},
                        {"tick": 6100, "user_steamid": ENEMY_SID, "user_name": "Enemy", "haskit": True},
                    ],
                ),
            ]

    def _fake_ticks(_parser, ticks: list[int], *, base_props=None) -> list[dict]:
        rows = []
        for t in ticks:
            if t in (200, 800):
                # Em R1: freeze_end=200 (antes da compra), buytime_ended=800 (após compra!)
                spent = 0 if t == 200 else 650
                bal = 800 if t == 200 else 150
                eq = 200 if t == 200 else 850
                rows.extend(
                    [
                        {
                            "tick": t,
                            "steamid": FOCUS_SID,
                            "name": "Focus",
                            "team_num": 3,
                            "is_connected": 0,
                            "balance": bal,
                            "cash_spent_this_round": spent,
                            "current_equip_value": eq,
                            "armor_value": 100 if t == 800 else 0,
                            "has_helmet": False,
                            "has_defuser": False,
                            "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveCTLoses": 1,
                            "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveTerroristLoses": 0,
                        },
                        {
                            "tick": t,
                            "steamid": MATE1_SID,
                            "name": "Mate1",
                            "team_num": 3,
                            "is_connected": 0,
                            "balance": 100,
                            "cash_spent_this_round": 700,
                            "current_equip_value": 900,
                            "has_defuser": True,
                        },
                    ]
                )
            elif t in (5200, 5800):
                # Em R2: lado T, 2 derrotas seguidas
                rows.append(
                    {
                        "tick": t,
                        "steamid": FOCUS_SID,
                        "name": "Focus",
                        "team_num": 2,
                        "is_connected": 0,
                        "balance": 400,
                        "cash_spent_this_round": 2400,
                        "current_equip_value": 2600,
                        "armor_value": 100,
                        "has_helmet": True,
                        "has_defuser": False,
                        "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveCTLoses": 0,
                        "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveTerroristLoses": 2,
                    }
                )
        return rows

    monkeypatch.setattr(economy_signals, "_import_demoparser2", lambda: _FakeParser)
    monkeypatch.setattr(economy_signals, "_parse_ticks_resilient", _fake_ticks)

    raw = extract_raw_economy_signals(fake_dem, focus_steamid=FOCUS_SID)
    assert len(raw.rounds) == 2
    assert raw.rounds[0].eval_tick == 800
    assert raw.rounds[0].focus_spent == 650
    assert raw.rounds[0].team_kits_total == 1
    assert raw.rounds[0].consecutive_losses == 1
    assert raw.rounds[0].bomb_planted and raw.rounds[0].bomb_exploded

    assert raw.rounds[1].eval_tick == 5800
    assert raw.rounds[1].focus_side == "T"
    assert raw.rounds[1].consecutive_losses == 2

    # Apenas defuse do round CT (R1) deve estar presente
    assert len(raw.defuse_attempts) == 1
    assert raw.defuse_attempts[0].round == 1
    assert raw.defuse_attempts[0].by_focus is True
    assert raw.defuse_attempts[0].has_kit is False


def test_cli_economy_diagnose_integration_and_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    payload = _make_payload()
    fake_dem = tmp_path / "match.dem"
    fake_dem.write_bytes(b"FAKE_DEM")

    sample_rounds = [
        RawRoundEconomy(
            round=n,
            eval_tick=n * 5000,
            focus_side="CT",
            winner="T" if n <= 4 else "CT",
            focus_balance=2500 if n == 4 else 500,
            focus_spent=500 if n == 4 else 4200,
            focus_equip=1200 if n == 4 else 4600,
            focus_has_defuser=False if n <= 6 else True,
            teammate_equips=[4600, 4700, 4800, 4500],
            teammate_spends=[4000, 4100, 4200, 3900],
            team_kits_total=0 if n <= 3 else 2,
            team_equip_total=19800,
            consecutive_losses=1,
            bomb_planted=(n <= 3),
            bomb_exploded=(n <= 3),
        )
        for n in range(2, 11)
    ]
    sample_economy = analyze_economy_signals(_make_raw(rounds=sample_rounds))

    monkeypatch.setattr(cli, "parse_demo", lambda _path, focus_steamid: payload)
    monkeypatch.setattr(cli, "analyze_economy_signals_from_file", lambda _path, _sid: sample_economy)

    # 1. Subcomando economy --json
    assert cli.main(["economy", str(fake_dem), "--focus-steamid", FOCUS_SID, "--json"]) == 0
    parsed = EconomySignalsReport.model_validate_json(capsys.readouterr().out)
    assert parsed.individual_economy.eligible_rounds == 9
    assert parsed.defuse_kit_discipline.zero_team_kit_buy_rounds == 2

    # 2. diagnose em .dem exibe seção de Economia Individual e Kit de Defuse
    assert cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "--no-recommendations"]) == 0
    out_diag = capsys.readouterr().out
    assert "=== Economia Individual e Kit de Defuse ===" in out_diag

    # 3. --no-context suprime a seção textual
    assert (
        cli.main(
            ["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "--no-context", "--no-recommendations"]
        )
        == 0
    )
    assert "=== Economia Individual e Kit de Defuse ===" not in capsys.readouterr().out

    # 4. -o diag.json mantém DiagnosticReport (1.0.0) puro e --with-recommendations inclui economy_signals
    diag_file = tmp_path / "diag.json"
    assert cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID, "-o", str(diag_file)]) == 0
    _ = capsys.readouterr()
    diag_raw = json.loads(diag_file.read_text(encoding="utf-8"))
    assert "economy_signals" not in diag_raw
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
    assert bundle.economy_signals is not None
    assert bundle.economy_signals.defuse_kit_discipline.ct_kit_eligible_rounds == 9

    # 5. schema --target economy
    assert cli.main(["schema", "--target", "economy"]) == 0
    econ_schema = json.loads(capsys.readouterr().out)
    assert econ_schema["title"] == "EconomySignalsReport"
    assert econ_schema["additionalProperties"] is False

    text = format_economy_signals(sample_economy)
    assert "=== Economia Individual e Kit de Defuse ===" in text
    assert "Kit de Defuse (CT)" in text
