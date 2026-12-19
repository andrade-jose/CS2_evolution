import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.engine import diagnose_match
from cs2_agent.insights import (
    ContextualInsightsReport,
    INSIGHTS_SCHEMA_VERSION,
    build_contextual_insights,
    export_insights_json_schema,
    format_contextual_insights,
)
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION

FOCUS_SID = "76561198000000001"
MATE1_SID = "76561198000000002"
ENEMY1_SID = "76561198000000006"
ENEMY2_SID = "76561198000000007"
SHA_TEST = "d" * 64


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
    plant_offset: int | None = None,
    site: str | None = None,
) -> dict:
    base = (n - 1) * 5000 + 100
    fe = base + 500
    return {
        "n": n,
        "start": base,
        "freeze_end": fe,
        "end": base + 3500,
        "winner": winner,
        "reason": "t_killed" if winner == "CT" else "ct_killed",
        "eq": {"CT": ct_eq, "T": t_eq},
        "bomb": {
            "plant_tick": (fe + plant_offset) if plant_offset is not None else None,
            "site": site,
        },
        "focus_side": focus_side,
        "focus_disconnected": focus_disconnected,
    }


def _make_kill(
    round_n: int,
    tick_offset: int,
    *,
    att: str | None = ENEMY1_SID,
    vic: str = FOCUS_SID,
    att_zone: str | None = "Mid",
    vic_zone: str = "BombsiteA",
    wpn: str = "ak47",
    alive_ct: int = 5,
    alive_t: int = 5,
) -> dict:
    base = (round_n - 1) * 5000 + 100
    fe = base + 500
    return {
        "t": fe + tick_offset,
        "r": round_n,
        "att": att,
        "vic": vic,
        "ast": None,
        "flash_ast": None,
        "wpn": wpn,
        "hs": True,
        "pen": 0,
        "smoke": False,
        "att_blind": False,
        "alive": {"CT": alive_ct, "T": alive_t},
        "att_pos": [100.0, 0.0, 0.0],
        "vic_pos": [0.0, 0.0, 0.0],
        "att_zone": att_zone,
        "vic_zone": vic_zone,
    }


def _make_payload(
    *,
    rounds: list[dict],
    kills: list[dict] | None = None,
    map_name: str = "de_mirage",
) -> MatchPayload:
    return MatchPayload.model_validate(
        {
            "schema_version": SCHEMA_VERSION,
            "meta": {
                "demo_sha256": SHA_TEST,
                "parser": {"name": "demoparser2", "version": "0.42.2"},
                "game_build": 14201,
                "source": "valve",
                "map": map_name,
                "tickrate": 64,
                "focus_steamid": FOCUS_SID,
                "rounds_total": len(rounds),
            },
            "players": _players(),
            "rounds": rounds,
            "kills": kills or [],
            "engagements": [],
            "shots": [],
            "utility": [],
        }
    )


def test_insights_schema_strict_and_bundle_backward_compat() -> None:
    schema_obj = export_insights_json_schema()
    assert schema_obj["additionalProperties"] is False
    for def_schema in schema_obj.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False

    payload = _make_payload(rounds=[_make_round(1)])
    diag = diagnose_match(payload)
    insights = build_contextual_insights(payload, diag)
    assert insights.insights_schema_version == INSIGHTS_SCHEMA_VERSION

    # extra="forbid" deve rejeitar chave desconhecida
    raw_insights = insights.model_dump()
    raw_insights["campo_extra"] = 123
    with pytest.raises(ValidationError):
        ContextualInsightsReport.model_validate(raw_insights)

    # DiagnoseBundle legado sem campo "insights" continua válido (retrocompatível)
    rec = build_recommendations(diag)
    legacy_bundle_dict = {
        "bundle_schema_version": "1.0.0",
        "diagnostic": diag.model_dump(),
        "recommendations": rec.model_dump(),
    }
    parsed_legacy = DiagnoseBundle.model_validate(legacy_bundle_dict)
    assert parsed_legacy.insights is None

    # DiagnoseBundle com campo "insights" populado também valida estritamente
    new_bundle = DiagnoseBundle(diagnostic=diag, recommendations=rec, insights=insights)
    reloaded = DiagnoseBundle.model_validate_json(new_bundle.model_dump_json())
    assert reloaded.insights == insights


def test_side_asymmetry_gate_detects_strong_gap_and_suppresses_low_sample() -> None:
    # 7 rounds CT (6V-1D) vs 7 rounds T (1V-6D) => assimetria clara pró-CT
    rounds = []
    kills = []
    for n in range(1, 8):
        won = n <= 6
        rounds.append(
            _make_round(
                n,
                winner="CT" if won else "T",
                focus_side="CT",
            )
        )
        if won:
            kills.append(_make_kill(n, 200, att=FOCUS_SID, vic=ENEMY1_SID, vic_zone="Ramp"))
        else:
            kills.append(_make_kill(n, 200, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="BombsiteA"))
    for n in range(8, 15):
        won = n == 8
        rounds.append(
            _make_round(
                n,
                winner="T" if won else "CT",
                focus_side="T",
            )
        )
        kills.append(_make_kill(n, 200, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="Mid"))

    payload = _make_payload(rounds=rounds, kills=kills)
    report = diagnose_match(payload)
    insights = build_contextual_insights(payload, report)

    sa = insights.side_asymmetry
    assert sa.sufficient_sample is True
    assert sa.notable_asymmetry is True
    assert sa.stronger_side == "CT"
    assert sa.ct.win_rate > sa.t.win_rate
    assert any(h.category == "side_asymmetry" for h in insights.highlights)

    # Agora apenas 4 rounds no lado T (< min_rounds_per_side=6) => suprime assimetria
    short_rounds = rounds[:11]  # 7 CT + 4 T
    short_kills = [k for k in kills if k["r"] <= 11]
    short_payload = _make_payload(rounds=short_rounds, kills=short_kills)
    short_report = diagnose_match(short_payload)
    short_insights = build_contextual_insights(short_payload, short_report)

    assert short_insights.side_asymmetry.sufficient_sample is False
    assert short_insights.side_asymmetry.notable_asymmetry is False
    assert short_insights.side_asymmetry.stronger_side is None
    assert not any(h.category == "side_asymmetry" for h in short_insights.highlights)
    assert any("CT vs T" in note for note in short_insights.insufficient_data_notes)


def test_post_pistol_conversion_and_economy_outcomes() -> None:
    # Cenário A: R1 ganho -> R2 perdido (failed_conversion); R13 perdido -> R14 ganho (force_upset)
    rounds_a = [
        _make_round(1, ct_eq=4000, t_eq=4000, winner="CT", focus_side="CT"),
        _make_round(2, ct_eq=19500, t_eq=9000, winner="T", focus_side="CT"),
    ]
    for n in range(3, 13):
        rounds_a.append(_make_round(n, ct_eq=21000, t_eq=21000, winner="CT", focus_side="CT"))
    rounds_a.extend(
        [
            _make_round(13, ct_eq=4000, t_eq=4000, winner="CT", focus_side="T"),
            _make_round(14, ct_eq=19500, t_eq=10000, winner="T", focus_side="T"),
        ]
    )

    payload_a = _make_payload(rounds=rounds_a)
    insights_a = build_contextual_insights(payload_a, diagnose_match(payload_a))
    pp_a = insights_a.economy_profile.post_pistol_conversion

    assert pp_a.eligible_pairs == 2
    assert pp_a.pistol_wins == 1
    assert pp_a.conversions == 0
    assert pp_a.conversion_rate == 0.0
    assert pp_a.pistol_losses == 1
    assert pp_a.upsets == 1
    assert [d.outcome_label for d in pp_a.details] == ["failed_conversion", "force_upset"]
    assert any(h.category == "post_pistol" for h in insights_a.highlights)

    # Cenário B: R1->R2 converted e R13->R14 expected_loss (mas R14 desconectado => par excluído)
    rounds_b = [
        _make_round(1, ct_eq=4000, t_eq=4000, winner="CT", focus_side="CT"),
        _make_round(2, ct_eq=20000, t_eq=6000, winner="CT", focus_side="CT"),
    ]
    for n in range(3, 13):
        rounds_b.append(_make_round(n, ct_eq=21000, t_eq=21000, winner="CT", focus_side="CT"))
    rounds_b.extend(
        [
            _make_round(13, ct_eq=4000, t_eq=4000, winner="CT", focus_side="T"),
            _make_round(
                14,
                ct_eq=20000,
                t_eq=5000,
                winner="CT",
                focus_side="T",
                focus_disconnected=True,
            ),
        ]
    )

    payload_b = _make_payload(rounds=rounds_b)
    insights_b = build_contextual_insights(payload_b, diagnose_match(payload_b))
    pp_b = insights_b.economy_profile.post_pistol_conversion

    assert pp_b.eligible_pairs == 1
    assert pp_b.pistol_wins == 1
    assert pp_b.conversions == 1
    assert pp_b.conversion_rate == 1.0
    assert [d.outcome_label for d in pp_b.details] == ["converted"]


def test_zone_and_site_hotspots_filter_low_sample_and_unknown_zones() -> None:
    rounds = []
    kills = []
    for n in range(1, 12):
        site = "A" if n <= 4 else ("B" if n <= 6 else None)
        plant_offset = 1000 if site is not None else None
        winner = "T" if n <= 4 else "CT"
        rounds.append(
            _make_round(
                n,
                winner=winner,
                focus_side="CT",
                plant_offset=plant_offset,
                site=site,
            )
        )

    # BombsiteA: 4 mortes (4 sem troca, 4 aberturas perdidas pois é 1a kill de cada round 1..4) -> >= 3 entra!
    for n in range(1, 5):
        kills.append(_make_kill(n, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="BombsiteA"))

    # CTLane: 3 mortes (com trade imediato no round 5, sem trade nos rounds 6 e 7) -> >= 3 entra!
    kills.append(_make_kill(5, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="CTLane", alive_ct=4, alive_t=5))
    kills.append(_make_kill(5, 220, att=MATE1_SID, vic=ENEMY1_SID, vic_zone="Mid", alive_ct=4, alive_t=4))
    kills.append(_make_kill(6, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="CTLane"))
    kills.append(_make_kill(7, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="CTLane"))

    # Checkers: 2 mortes (< 3) -> NÃO entra
    kills.append(_make_kill(8, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="Checkers"))
    kills.append(_make_kill(9, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="Checkers"))

    # Zona desconhecida / vazia -> ignorada mesmo com várias ocorrências
    kills.append(_make_kill(10, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone=""))
    kills.append(_make_kill(11, 150, att=ENEMY2_SID, vic=FOCUS_SID, vic_zone="unknown"))

    payload = _make_payload(rounds=rounds, kills=kills, map_name="de_cache")
    report = diagnose_match(payload)
    insights = build_contextual_insights(payload, report)

    hotspots = insights.zone_hotspots
    # Esperados: BombsiteA (4 mortes), site A (4 plants), CTLane (3 mortes);
    # Checkers (2 mortes), site B (2 plants) e zonas vazias devem ficar de fora!
    names_kinds = [(h.kind, h.name, h.occurrences) for h in hotspots]
    assert ("place", "BombsiteA", 4) in names_kinds
    assert ("site", "A", 4) in names_kinds
    assert ("place", "CTLane", 3) in names_kinds
    assert all(h.name not in {"Checkers", "B", "", "unknown"} for h in hotspots)

    bombsite_a_place = next(h for h in hotspots if h.kind == "place" and h.name == "BombsiteA")
    assert bombsite_a_place.deaths == 4
    assert bombsite_a_place.untraded_deaths == 4
    assert bombsite_a_place.opening_losses == 4
    assert [(ev.round, ev.tick) for ev in bombsite_a_place.evidence] == [
        (1, 750),
        (2, 5750),
        (3, 10750),
        (4, 15750),
    ]

    ct_lane = next(h for h in hotspots if h.kind == "place" and h.name == "CTLane")
    assert ct_lane.deaths == 3
    assert ct_lane.untraded_deaths == 2

    site_a = next(h for h in hotspots if h.kind == "site" and h.name == "A")
    assert site_a.site_plants == 4
    assert site_a.site_focus_wins == 0
    assert site_a.site_focus_losses == 4

    # Ordenação canônica: (-occurrences, -untraded_deaths, kind, name)
    assert names_kinds == [
        ("place", "BombsiteA", 4),
        ("site", "A", 4),
        ("place", "CTLane", 3),
    ]


def test_low_sample_match_produces_no_false_highlights_and_is_deterministic() -> None:
    rounds = [_make_round(n, winner="CT", focus_side="CT") for n in range(1, 5)]
    kills = [
        _make_kill(1, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="Mid"),
        _make_kill(2, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="Ramp"),
    ]
    payload = _make_payload(rounds=rounds, kills=kills)
    report = diagnose_match(payload)

    i1 = build_contextual_insights(payload, report)
    i2 = build_contextual_insights(payload, report)

    assert i1.model_dump_json() == i2.model_dump_json()
    assert i1.zone_hotspots == []
    assert i1.highlights == []
    assert len(i1.insufficient_data_notes) >= 2
    formatted = format_contextual_insights(i1)
    assert "=== Leitura Contextual (Lado, Economia e Regiões) ===" in formatted
    assert "Nenhum destaque contextual acima dos limiares conservadores." in formatted


def test_cli_diagnose_context_flags_bundle_and_schema(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rounds = [_make_round(n, winner="T" if n <= 6 else "CT", focus_side="CT" if n <= 6 else "T") for n in range(1, 13)]
    kills = [
        _make_kill(n, 150, att=ENEMY1_SID, vic=FOCUS_SID, vic_zone="BombsiteA")
        for n in range(1, 5)
    ]
    payload = _make_payload(rounds=rounds, kills=kills, map_name="de_cache")
    payload_path = tmp_path / "payload.json"
    payload_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")

    # 1. Padrão: exibe leitura contextual no terminal
    rc_default = cli.main(["diagnose", str(payload_path)])
    assert rc_default == 0
    out_default = capsys.readouterr().out
    assert "=== Leitura Contextual (Lado, Economia e Regiões) ===" in out_default
    assert "[Zona] BombsiteA: 4 mortes" in out_default

    # 2. --no-context omite leitura contextual no terminal
    rc_no_ctx = cli.main(["diagnose", str(payload_path), "--no-context"])
    assert rc_no_ctx == 0
    out_no_ctx = capsys.readouterr().out
    assert "=== Leitura Contextual (Lado, Economia e Regiões) ===" not in out_no_ctx

    # 3. -o diag.json mantém DiagnosticReport (1.0.0) puro sem insights
    diag_out = tmp_path / "diag.json"
    rc_diag = cli.main(["diagnose", str(payload_path), "-o", str(diag_out)])
    assert rc_diag == 0
    capsys.readouterr()
    diag_raw = json.loads(diag_out.read_text(encoding="utf-8"))
    assert "insights" not in diag_raw
    DiagnosticReport.model_validate(diag_raw)

    # 4. --with-recommendations -o bundle.json grava DiagnoseBundle com insights populado
    bundle_out = tmp_path / "bundle.json"
    rc_bundle = cli.main(
        ["diagnose", str(payload_path), "--with-recommendations", "-o", str(bundle_out)]
    )
    assert rc_bundle == 0
    capsys.readouterr()
    bundle_obj = DiagnoseBundle.model_validate_json(bundle_out.read_text(encoding="utf-8"))
    assert bundle_obj.insights is not None
    assert bundle_obj.insights.insights_schema_version == "1.0.0"

    # 5. schema --target insights
    rc_schema = cli.main(["schema", "--target", "insights"])
    assert rc_schema == 0
    schema_obj = json.loads(capsys.readouterr().out)
    assert schema_obj["title"] == "ContextualInsightsReport"
    assert schema_obj["additionalProperties"] is False
