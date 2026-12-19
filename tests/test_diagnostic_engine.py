import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli
from cs2_agent.diagnostic_schema import (
    DiagnosticFinding,
    DiagnosticReport,
    RateSummary,
    export_diagnostic_json_schema,
)
from cs2_agent.engine import diagnose_match, format_diagnostic_report
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION

FOCUS_SID = "76561198000000001"
MATE1_SID = "76561198000000002"
ENEMY1_SID = "76561198000000006"
ENEMY2_SID = "76561198000000007"
SHA_TEST = "b" * 64


def _players() -> list[dict]:
    return [
        {"sid": FOCUS_SID, "name": "Focus", "start_side": "CT", "bot": False},
        {"sid": MATE1_SID, "name": "Mate1", "start_side": "CT", "bot": False},
        {"sid": ENEMY1_SID, "name": "Enemy1", "start_side": "T", "bot": False},
        {"sid": ENEMY2_SID, "name": "Enemy2", "start_side": "T", "bot": False},
    ]


def _make_round(
    n: int,
    *,
    ct_eq: int = 21000,
    t_eq: int = 21000,
    winner: str = "CT",
    focus_side: str = "CT",
    focus_disconnected: bool = False,
) -> dict:
    base = (n - 1) * 5000 + 100
    return {
        "n": n,
        "start": base,
        "freeze_end": base + 500,
        "end": base + 3500,
        "winner": winner,
        "reason": "t_killed" if winner == "CT" else "ct_killed",
        "eq": {"CT": ct_eq, "T": t_eq},
        "bomb": {"plant_tick": None, "site": None},
        "focus_side": focus_side,
        "focus_disconnected": focus_disconnected,
    }


def _make_payload(
    *,
    rounds: list[dict],
    kills: list[dict] | None = None,
    shots: list[dict] | None = None,
    utility: list[dict] | None = None,
) -> MatchPayload:
    return MatchPayload.model_validate(
        {
            "schema_version": SCHEMA_VERSION,
            "meta": {
                "demo_sha256": SHA_TEST,
                "parser": {"name": "demoparser2", "version": "0.42.2"},
                "game_build": 14201,
                "source": "valve",
                "map": "de_mirage",
                "tickrate": 64,
                "focus_steamid": FOCUS_SID,
                "rounds_total": len(rounds),
            },
            "players": _players(),
            "rounds": rounds,
            "kills": kills or [],
            "engagements": [],
            "shots": shots or [],
            "utility": utility or [],
        }
    )


def test_diagnostic_schema_strict_extra_forbid_and_evidence_required() -> None:
    schema_obj = export_diagnostic_json_schema()
    assert schema_obj["additionalProperties"] is False
    for def_schema in schema_obj.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False

    # DiagnosticFinding sem evidência deve falhar
    with pytest.raises(ValidationError):
        DiagnosticFinding(
            rule_id="RULE-MOV-001",
            title="Teste",
            fundamental="counter_strafe",
            severity="low",
            confidence=0.8,
            impact_score=0.02,
            mean_wp_swing_lost=0.06,
            metric_name="moving_rifle_shot_rate",
            metric=RateSummary(
                hits=10,
                eligible=20,
                raw_rate=0.5,
                shrunk_rate=0.41,
                ci_low=0.29,
                ci_high=0.71,
            ),
            reference_rate=0.22,
            summary="Resumo",
            evidence=[],
        )

    # extra="forbid" no DiagnosticReport
    payload = _make_payload(rounds=[_make_round(1)])
    report = diagnose_match(payload)
    raw = report.model_dump()
    raw["extra_root_key"] = "invalido"
    with pytest.raises(ValidationError):
        DiagnosticReport.model_validate(raw)

    raw_nested = report.model_dump()
    raw_nested["meta"]["campo_desconhecido"] = 123
    with pytest.raises(ValidationError):
        DiagnosticReport.model_validate(raw_nested)


def test_low_sample_match_never_triggers_false_positives() -> None:
    # Apenas 3 rounds e pouquíssimos eventos -> tudo deve ficar em insufficient_data
    rounds = [_make_round(1, ct_eq=1600, t_eq=1600), _make_round(2), _make_round(3)]
    shots = [
        {
            "t": 700,
            "r": 1,
            "wpn": "ak47",
            "spd_min": 180.0,
            "spd_max_wpn": 215.0,
            "duck": False,
            "air": False,
            "scoped": False,
            "enemy_in_fov": True,
            "hit": False,
        },
        {
            "t": 5700,
            "r": 2,
            "wpn": "ak47",
            "spd_min": 190.0,
            "spd_max_wpn": 215.0,
            "duck": False,
            "air": False,
            "scoped": False,
            "enemy_in_fov": True,
            "hit": False,
        },
    ]
    kills = [
        {
            "t": 900,
            "r": 1,
            "att": ENEMY1_SID,
            "vic": FOCUS_SID,
            "ast": None,
            "flash_ast": None,
            "wpn": "glock",
            "hs": True,
            "pen": 0,
            "smoke": False,
            "att_blind": False,
            "alive": {"CT": 5, "T": 5},
            "att_pos": [0.0, 0.0, 0.0],
            "vic_pos": [100.0, 0.0, 0.0],
            "att_zone": "Mid",
            "vic_zone": "Connector",
        }
    ]
    utility = [
        {
            "t": 650,
            "r": 1,
            "by": FOCUS_SID,
            "type": "flash",
            "det_t": 720,
            "det_pos": [10.0, 10.0, 10.0],
            "enemies_blind_s": 0.0,
            "team_blind_s": 2.5,
            "dmg": 0,
        }
    ]

    report = diagnose_match(
        _make_payload(rounds=rounds, kills=kills, shots=shots, utility=utility)
    )
    assert report.findings == []
    assert report.priorities == []
    assert len(report.insufficient_data_rules) == 5
    assert "Dados insuficientes" in report.status_note


def test_clean_sufficient_sample_returns_ok_without_findings() -> None:
    rounds = [_make_round(n, ct_eq=22000, t_eq=22000) for n in range(1, 13)]
    shots: list[dict] = []
    kills: list[dict] = []
    utility: list[dict] = []

    for rnd in rounds:
        n = rnd["n"]
        fe = rnd["freeze_end"]
        # 2 tiros limpos por round (24 tiros elegíveis, 0 erros de movimento)
        shots.append(
            {
                "t": fe + 200,
                "r": n,
                "wpn": "m4a1_silencer",
                "spd_min": 5.0,
                "spd_max_wpn": 225.0,
                "duck": False,
                "air": False,
                "scoped": False,
                "enemy_in_fov": True,
                "hit": True,
            }
        )
        shots.append(
            {
                "t": fe + 250,
                "r": n,
                "wpn": "m4a1_silencer",
                "spd_min": 8.0,
                "spd_max_wpn": 225.0,
                "duck": False,
                "air": False,
                "scoped": False,
                "enemy_in_fov": True,
                "hit": True,
            }
        )
        # Foco vence duelo de abertura e depois morre sendo trocado por Mate1
        kills.append(
            {
                "t": fe + 260,
                "r": n,
                "att": FOCUS_SID,
                "vic": ENEMY1_SID,
                "ast": None,
                "flash_ast": None,
                "wpn": "m4a1_silencer",
                "hs": True,
                "pen": 0,
                "smoke": False,
                "att_blind": False,
                "alive": {"CT": 5, "T": 5},
                "att_pos": [0.0, 0.0, 0.0],
                "vic_pos": [100.0, 0.0, 0.0],
                "att_zone": "Mid",
                "vic_zone": "TopofMid",
            }
        )
        if n <= 8:
            kills.append(
                {
                    "t": fe + 400,
                    "r": n,
                    "att": ENEMY2_SID,
                    "vic": FOCUS_SID,
                    "ast": None,
                    "flash_ast": None,
                    "wpn": "ak47",
                    "hs": False,
                    "pen": 0,
                    "smoke": False,
                    "att_blind": False,
                    "alive": {"CT": 5, "T": 4},
                    "att_pos": [50.0, 0.0, 0.0],
                    "vic_pos": [0.0, 0.0, 0.0],
                    "att_zone": "TopofMid",
                    "vic_zone": "Mid",
                }
            )
            kills.append(
                {
                    "t": fe + 460,
                    "r": n,
                    "att": MATE1_SID,
                    "vic": ENEMY2_SID,
                    "ast": None,
                    "flash_ast": None,
                    "wpn": "m4a1_silencer",
                    "hs": True,
                    "pen": 0,
                    "smoke": False,
                    "att_blind": False,
                    "alive": {"CT": 4, "T": 4},
                    "att_pos": [10.0, 0.0, 0.0],
                    "vic_pos": [50.0, 0.0, 0.0],
                    "att_zone": "Mid",
                    "vic_zone": "TopofMid",
                }
            )
        if n <= 6:
            utility.append(
                {
                    "t": fe + 100,
                    "r": n,
                    "by": FOCUS_SID,
                    "type": "flash",
                    "det_t": fe + 160,
                    "det_pos": [10.0, 20.0, 30.0],
                    "enemies_blind_s": 2.4,
                    "team_blind_s": 0.0,
                    "dmg": 0,
                }
            )

    report = diagnose_match(
        _make_payload(rounds=rounds, kills=kills, shots=shots, utility=utility)
    )
    assert report.findings == []
    assert report.priorities == []
    eval_by_id = {ev.rule_id: ev for ev in report.evaluations}
    assert eval_by_id["RULE-MOV-001"].status == "ok"
    assert eval_by_id["RULE-TRD-001"].status == "ok"
    assert eval_by_id["RULE-OPN-001"].status == "ok"
    assert eval_by_id["RULE-UTL-001"].status == "ok"


def test_clear_evidence_triggers_ranked_findings_and_is_deterministic() -> None:
    # 12 rounds: 6 full_buy + 6 force vs full_buy
    rounds = [
        _make_round(n, ct_eq=22000 if n <= 6 else 10000, t_eq=22000, winner="T")
        for n in range(1, 13)
    ]
    shots: list[dict] = []
    kills: list[dict] = []
    utility: list[dict] = []

    for rnd in rounds:
        n = rnd["n"]
        fe = rnd["freeze_end"]
        # 2 tiros de rifle em movimento por round (24/24 erros) -> RULE-MOV-001
        for offset in (150, 200):
            shots.append(
                {
                    "t": fe + offset,
                    "r": n,
                    "wpn": "ak47",
                    "spd_min": 175.0,
                    "spd_max_wpn": 215.0,
                    "duck": False,
                    "air": False,
                    "scoped": False,
                    "enemy_in_fov": True,
                    "hit": False,
                }
            )
        # Foco morre primeiro em 9 rounds sem troca -> RULE-TRD-001, RULE-OPN-001, RULE-ECO-001
        if n <= 10:
            kills.append(
                {
                    "t": fe + 300,  # ~4.7s após freeze_end
                    "r": n,
                    "att": ENEMY1_SID,
                    "vic": FOCUS_SID,
                    "ast": None,
                    "flash_ast": None,
                    "wpn": "ak47",
                    "hs": True,
                    "pen": 0,
                    "smoke": False,
                    "att_blind": False,
                    "alive": {"CT": 5, "T": 5},
                    "att_pos": [100.0, 0.0, 0.0],
                    "vic_pos": [0.0, 0.0, 0.0],
                    "att_zone": "TopofMid",
                    "vic_zone": "Mid",
                }
            )
        # 8 flashes cegando aliado -> RULE-UTL-001
        if n <= 8:
            utility.append(
                {
                    "t": fe + 80,
                    "r": n,
                    "by": FOCUS_SID,
                    "type": "flash",
                    "det_t": fe + 140,
                    "det_pos": [0.0, 0.0, 10.0],
                    "enemies_blind_s": 0.0,
                    "team_blind_s": 2.2,
                    "dmg": 0,
                }
            )

    payload = _make_payload(rounds=rounds, kills=kills, shots=shots, utility=utility)
    report1 = diagnose_match(payload)
    report2 = diagnose_match(payload)

    # Determinismo byte-a-byte
    assert report1.model_dump_json() == report2.model_dump_json()

    triggered_ids = {f.rule_id for f in report1.findings}
    assert triggered_ids == {
        "RULE-MOV-001",
        "RULE-TRD-001",
        "RULE-OPN-001",
        "RULE-UTL-001",
        "RULE-ECO-001",
    }

    # Top 3 prioridades ordenadas por impacto
    assert len(report1.priorities) == 3
    assert [p.rank for p in report1.priorities] == [1, 2, 3]
    assert report1.priorities[0].impact_score >= report1.priorities[1].impact_score
    assert report1.priorities[1].impact_score >= report1.priorities[2].impact_score

    for finding in report1.findings:
        assert finding.severity in {"low", "medium", "high"}
        assert 0.0 < finding.confidence <= 1.0
        assert len(finding.evidence) >= 1
        for ev in finding.evidence:
            assert ev.round >= 1
            assert ev.tick >= 0


def test_eligibility_filters_exclude_disconnected_clutch_decided_and_non_rifle() -> None:
    rounds = [
        _make_round(1, ct_eq=22000, t_eq=22000, focus_disconnected=True),
        _make_round(2, ct_eq=22000, t_eq=22000, focus_disconnected=False),
    ]
    fe1 = rounds[0]["freeze_end"]
    fe2 = rounds[1]["freeze_end"]

    shots = [
        # Round 1 desconectado -> excluído
        {
            "t": fe1 + 100,
            "r": 1,
            "wpn": "ak47",
            "spd_min": 200.0,
            "spd_max_wpn": 215.0,
            "duck": False,
            "air": False,
            "scoped": False,
            "enemy_in_fov": True,
            "hit": False,
        },
        # Round 2: agachado -> excluído
        {
            "t": fe2 + 100,
            "r": 2,
            "wpn": "ak47",
            "spd_min": 200.0,
            "spd_max_wpn": 215.0,
            "duck": True,
            "air": False,
            "scoped": False,
            "enemy_in_fov": True,
            "hit": False,
        },
        # Round 2: no ar -> excluído
        {
            "t": fe2 + 120,
            "r": 2,
            "wpn": "ak47",
            "spd_min": 200.0,
            "spd_max_wpn": 215.0,
            "duck": False,
            "air": True,
            "scoped": False,
            "enemy_in_fov": True,
            "hit": False,
        },
        # Round 2: SMG (mp9) -> excluído da regra de rifles
        {
            "t": fe2 + 140,
            "r": 2,
            "wpn": "mp9",
            "spd_min": 230.0,
            "spd_max_wpn": 240.0,
            "duck": False,
            "air": False,
            "scoped": False,
            "enemy_in_fov": True,
            "hit": False,
        },
        # Round 2: fora do FOV -> excluído
        {
            "t": fe2 + 160,
            "r": 2,
            "wpn": "ak47",
            "spd_min": 200.0,
            "spd_max_wpn": 215.0,
            "duck": False,
            "air": False,
            "scoped": False,
            "enemy_in_fov": False,
            "hit": False,
        },
    ]

    # Round 2: foco morre em clutch 1v4 (WP < 5% e sem aliado vivo para trocar) -> excluído de trade
    kills = [
        {
            "t": fe2 + 500,
            "r": 2,
            "att": ENEMY1_SID,
            "vic": FOCUS_SID,
            "ast": None,
            "flash_ast": None,
            "wpn": "ak47",
            "hs": True,
            "pen": 0,
            "smoke": False,
            "att_blind": False,
            "alive": {"CT": 1, "T": 4},
            "att_pos": [100.0, 0.0, 0.0],
            "vic_pos": [0.0, 0.0, 0.0],
            "att_zone": "A",
            "vic_zone": "B",
        }
    ]

    report = diagnose_match(_make_payload(rounds=rounds, kills=kills, shots=shots))
    assert report.aggregations.rounds_valid == 1
    assert report.aggregations.rounds_excluded == 1
    assert report.aggregations.eligible_shots_cs == 0
    assert report.aggregations.eligible_trade_deaths == 0


def test_cli_diagnose_json_dem_and_formatting(tmp_path: Path, monkeypatch, capsys) -> None:
    rounds = [_make_round(n) for n in range(1, 5)]
    payload = _make_payload(rounds=rounds)

    in_json = tmp_path / "match.json"
    in_json.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
    out_diag = tmp_path / "diag.json"

    # 1. Texto no stdout + arquivo JSON salvo
    rc = cli.main(["diagnose", str(in_json), "-o", str(out_diag)])
    assert rc == 0
    out_text = capsys.readouterr().out
    assert "Diagnóstico CS2" in out_text
    assert "Auditoria de Regras (L5)" in out_text
    loaded = DiagnosticReport.model_validate_json(out_diag.read_text(encoding="utf-8"))
    assert loaded.diagnostic_schema_version == "1.0.0"

    # 2. Flag --json sem -o
    rc_json = cli.main(["diagnose", str(in_json), "--json"])
    assert rc_json == 0
    parsed_stdout = json.loads(capsys.readouterr().out)
    assert parsed_stdout["diagnostic_schema_version"] == "1.0.0"

    # 3. Schema diagnostic via subcomando schema
    rc_schema = cli.main(["schema", "--target", "diagnostic"])
    assert rc_schema == 0
    diag_schema = json.loads(capsys.readouterr().out)
    assert diag_schema["additionalProperties"] is False

    # 4. Entrada .dem sem --focus-steamid -> código 2
    fake_dem = tmp_path / "sample.dem"
    fake_dem.write_bytes(b"FAKE_DEM")
    rc_missing = cli.main(["diagnose", str(fake_dem)])
    assert rc_missing == 2
    _ = capsys.readouterr()

    # 5. Entrada .dem com --focus-steamid usando mock de parse_demo
    monkeypatch.setattr(cli, "parse_demo", lambda path, focus_steamid: payload)
    rc_dem = cli.main(["diagnose", str(fake_dem), "--focus-steamid", FOCUS_SID])
    assert rc_dem == 0
    dem_out = capsys.readouterr().out
    assert "Resumo por Lado" in dem_out

    formatted = format_diagnostic_report(loaded)
    assert "Prioridades de Treino" in formatted


def test_legacy_payload_with_all_disconnected_but_active_play_recovers_valid_rounds() -> None:
    """Regressão de samples/demo1.json: focus_disconnected=True em 100% dos rounds apesar de jogo ativo."""
    rounds = [
        _make_round(n, ct_eq=22000, t_eq=22000, focus_disconnected=True)
        for n in range(1, 11)
    ]
    shots: list[dict] = []
    kills: list[dict] = []
    for rnd in rounds:
        n = rnd["n"]
        fe = rnd["freeze_end"]
        for offset in (150, 200):
            shots.append(
                {
                    "t": fe + offset,
                    "r": n,
                    "wpn": "ak47",
                    "spd_min": 5.0,
                    "spd_max_wpn": 215.0,
                    "duck": False,
                    "air": False,
                    "scoped": False,
                    "enemy_in_fov": True,
                    "hit": True,
                }
            )
        kills.append(
            {
                "t": fe + 250,
                "r": n,
                "att": FOCUS_SID,
                "vic": ENEMY1_SID,
                "ast": None,
                "flash_ast": None,
                "wpn": "ak47",
                "hs": True,
                "pen": 0,
                "smoke": False,
                "att_blind": False,
                "alive": {"CT": 5, "T": 5},
                "att_pos": [0.0, 0.0, 0.0],
                "vic_pos": [100.0, 0.0, 0.0],
                "att_zone": "Mid",
                "vic_zone": "TopofMid",
            }
        )

    report = diagnose_match(_make_payload(rounds=rounds, kills=kills, shots=shots))
    assert report.aggregations.rounds_total == 10
    assert report.aggregations.rounds_valid == 10
    assert report.aggregations.rounds_excluded == 0
    assert report.aggregations.eligible_shots_cs == 20
    assert report.aggregations.eligible_opening_duels == 10
    assert "focus_disconnected marcada em 100% dos rounds" in report.status_note


def test_genuinely_afk_disconnected_match_keeps_all_rounds_excluded() -> None:
    """Se todos os rounds têm focus_disconnected=True e não há ações ativas, mantém exclusão."""
    rounds = [_make_round(n, focus_disconnected=True) for n in range(1, 6)]
    kills = [
        {
            "t": rnd["freeze_end"] + 1500,
            "r": rnd["n"],
            "att": ENEMY1_SID,
            "vic": FOCUS_SID,
            "ast": None,
            "flash_ast": None,
            "wpn": "ak47",
            "hs": True,
            "pen": 0,
            "smoke": False,
            "att_blind": False,
            "alive": {"CT": 5, "T": 5},
            "att_pos": [100.0, 0.0, 0.0],
            "vic_pos": [0.0, 0.0, 0.0],
            "att_zone": "CTSpawn",
            "vic_zone": "CTSpawn",
        }
        for rnd in rounds
    ]

    report = diagnose_match(_make_payload(rounds=rounds, kills=kills))
    assert report.aggregations.rounds_total == 5
    assert report.aggregations.rounds_valid == 0
    assert report.aggregations.rounds_excluded == 5
    assert report.findings == []
    assert len(report.insufficient_data_rules) == 5


def test_format_diagnostic_report_tables_and_totals() -> None:
    rounds = [
        _make_round(1, ct_eq=21000, t_eq=21000, winner="CT", focus_side="CT"),
        _make_round(2, ct_eq=21000, t_eq=21000, winner="T", focus_side="CT"),
        _make_round(3, ct_eq=21000, t_eq=21000, winner="T", focus_side="T"),
    ]
    report = diagnose_match(_make_payload(rounds=rounds))
    text = format_diagnostic_report(report)

    assert "Placar foco: 2V-1D | Rounds válidos: 3/3 (excluídos: 0)" in text
    assert "=== Resumo por Lado (Time do Jogador Foco) ===" in text
    assert "Vál/Tot" in text
    assert "CT         2/2" in text
    assert "T          1/1" in text
    assert "Total      3/3" in text
    assert "66.7%" in text
    assert "=== Resumo por Economia ===" in text
    assert "Faixa" in text
    assert "Regra         Status              Amostra  Mín  Motivo" in text
