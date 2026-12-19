import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli
from cs2_agent.catalog import (
    CatalogEntry,
    CuratedCatalog,
    export_catalog_json_schema,
    load_catalog,
)
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.engine import diagnose_match
from cs2_agent.recommendations import (
    DiagnoseBundle,
    RecommendationReport,
    build_recommendations,
    export_bundle_json_schema,
    export_recommendation_json_schema,
    format_recommendations,
)
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION

FOCUS_SID = "76561198000000001"
ENEMY_SID = "76561198000000002"
SHA_TEST = "c" * 64


def _base_entry(**overrides) -> dict:
    data = {
        "id": "entry-1",
        "title": "Guia de Counter-Strafe no CS2",
        "source": "Coach Canal",
        "kind": "video",
        "url": "https://www.youtube.com/watch?v=9bZkp7q19f0",
        "start_sec": 125,
        "end_sec": 210,
        "rule_ids": ["RULE-MOV-001"],
        "fundamental": "counter_strafe",
        "map": "all",
        "side": "both",
        "level": "iniciante",
        "practical_focus": "Soltar A/D pressionando a tecla oposta antes do tiro.",
        "when_to_apply": "Quando RULE-MOV-001 disparar.",
        "priority_weight": 80,
    }
    data.update(overrides)
    return data


def _make_triggered_report(map_name: str = "de_cache") -> DiagnosticReport:
    rounds = []
    shots = []
    kills = []
    utility = []
    for n in range(1, 13):
        base = (n - 1) * 5000 + 100
        fe = base + 500
        rounds.append(
            {
                "n": n,
                "start": base,
                "freeze_end": fe,
                "end": base + 3500,
                "winner": "T",
                "reason": "ct_killed",
                "eq": {"CT": 22000 if n <= 6 else 10000, "T": 22000},
                "bomb": {"plant_tick": None, "site": None},
                "focus_side": "CT",
                "focus_disconnected": False,
            }
        )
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
        if n <= 10:
            kills.append(
                {
                    "t": fe + 300,
                    "r": n,
                    "att": ENEMY_SID,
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
                    "att_zone": "Mid",
                    "vic_zone": "A",
                }
            )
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

    payload = MatchPayload.model_validate(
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
            "players": [
                {"sid": FOCUS_SID, "name": "Focus", "start_side": "CT", "bot": False},
                {"sid": ENEMY_SID, "name": "Enemy", "start_side": "T", "bot": False},
            ],
            "rounds": rounds,
            "kills": kills,
            "engagements": [],
            "shots": shots,
            "utility": utility,
        }
    )
    return diagnose_match(payload)


def test_catalog_strict_validation_and_schemas() -> None:
    for schema_fn in (
        export_catalog_json_schema,
        export_recommendation_json_schema,
        export_bundle_json_schema,
    ):
        schema_obj = schema_fn()
        assert schema_obj["additionalProperties"] is False
        for def_schema in schema_obj.get("$defs", {}).values():
            if def_schema.get("type") == "object":
                assert def_schema.get("additionalProperties") is False

    # extra="forbid"
    bad_extra = _base_entry(unexpected=True)
    with pytest.raises(ValidationError):
        CatalogEntry.model_validate(bad_extra)

    # kind="video" exige url
    with pytest.raises(ValidationError):
        CatalogEntry.model_validate(_base_entry(kind="video", url=None))

    # URLs inválidas ou placeholders conhecidos
    for bad_url in (
        "",
        "not-a-url",
        "https://example.com/video",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com/watch?v=placeholder",
    ):
        with pytest.raises(ValidationError):
            CatalogEntry.model_validate(_base_entry(url=bad_url))

    # end_sec <= start_sec
    with pytest.raises(ValidationError):
        CatalogEntry.model_validate(_base_entry(start_sec=200, end_sec=200))

    # IDs duplicados
    with pytest.raises(ValidationError):
        CuratedCatalog.model_validate(
            {
                "catalog_schema_version": "1.0.0",
                "catalog_version": "0.1.0",
                "entries": [_base_entry(id="dup"), _base_entry(id="dup")],
            }
        )

    # URL com timestamp
    entry = CatalogEntry.model_validate(_base_entry())
    assert entry.build_timestamped_url() == "https://www.youtube.com/watch?v=9bZkp7q19f0&t=125s"


def test_default_bundled_catalog_covers_all_rules_without_invented_urls() -> None:
    catalog = load_catalog()
    assert catalog.catalog_schema_version == "1.0.0"
    assert catalog.catalog_version == "0.2.0"
    assert len(catalog.entries) == 27

    videos = [e for e in catalog.entries if e.kind == "video"]
    drills_guides = [e for e in catalog.entries if e.kind in ("drill", "guide")]
    assert len(videos) == 16
    assert len(drills_guides) == 11

    by_id = {e.id: e for e in catalog.entries}
    for vid in videos:
        assert vid.url is not None and vid.url.startswith("https://www.youtube.com/watch?v=")
        if vid.start_sec is not None:
            ts_url = vid.build_timestamped_url()
            assert ts_url is not None and ts_url.endswith(f"&t={vid.start_sec}s")

    assert (
        by_id["vid-utl-001-devil-flash-1"].build_timestamped_url()
        == "https://www.youtube.com/watch?v=6Bdo4Cg5tQM&t=170s"
    )
    assert (
        by_id["vid-mov-001-taco-counter-strafe-spray"].build_timestamped_url()
        == "https://www.youtube.com/watch?v=rwaukteFbFI&t=33s"
    )
    assert by_id["vid-trd-001-taco-ct-cache"].build_timestamped_url() == "https://www.youtube.com/watch?v=43zidXO_8GE"

    covered_rules = {rid for e in catalog.entries for rid in e.rule_ids}
    for expected in (
        "RULE-MOV-001",
        "RULE-TRD-001",
        "RULE-OPN-001",
        "RULE-UTL-001",
        "RULE-ECO-001",
        "*",
    ):
        assert expected in covered_rules


def test_default_catalog_recommendations_prioritize_cache_and_timestamped_videos() -> None:
    report = _make_triggered_report(map_name="de_cache")
    rec = build_recommendations(report, max_items_per_priority=2)
    assert rec.status == "recommendations_ready"
    by_rule = {g.rule_id: g for g in rec.groups}

    if "RULE-TRD-001" in by_rule:
        trd_ids = [item.entry_id for item in by_rule["RULE-TRD-001"].items]
        assert trd_ids[0] == "vid-trd-001-taco-ct-cache"
        assert by_rule["RULE-TRD-001"].items[0].timestamped_url == "https://www.youtube.com/watch?v=43zidXO_8GE"

    if "RULE-UTL-001" in by_rule:
        utl_ids = [item.entry_id for item in by_rule["RULE-UTL-001"].items]
        assert utl_ids[0] == "vid-utl-001-devil-flash-1"
        assert (
            by_rule["RULE-UTL-001"].items[0].timestamped_url
            == "https://www.youtube.com/watch?v=6Bdo4Cg5tQM&t=170s"
        )


def test_recommendations_matching_order_map_fallback_and_determinism() -> None:
    report = _make_triggered_report(map_name="de_cache")
    custom_catalog = CuratedCatalog.model_validate(
        {
            "catalog_schema_version": "1.0.0",
            "catalog_version": "0.2.0",
            "entries": [
                _base_entry(
                    id="all-drill",
                    kind="drill",
                    url=None,
                    start_sec=None,
                    end_sec=None,
                    map="all",
                    rule_ids=["RULE-TRD-001"],
                    fundamental="trading",
                    priority_weight=95,
                ),
                _base_entry(
                    id="cache-video",
                    kind="video",
                    url="https://youtu.be/9bZkp7q19f0",
                    start_sec=45,
                    end_sec=110,
                    map="de_cache",
                    rule_ids=["RULE-TRD-001"],
                    fundamental="trading",
                    priority_weight=70,
                ),
                _base_entry(
                    id="other-map-video",
                    kind="video",
                    url="https://youtu.be/9bZkp7q19f0",
                    start_sec=10,
                    end_sec=30,
                    map="de_inferno",
                    rule_ids=["RULE-TRD-001"],
                    fundamental="trading",
                    priority_weight=99,
                ),
                _base_entry(
                    id="generic-fallback",
                    kind="guide",
                    url=None,
                    start_sec=None,
                    end_sec=None,
                    map="all",
                    rule_ids=["*"],
                    fundamental="general",
                    priority_weight=20,
                ),
            ],
        }
    )

    rec1 = build_recommendations(report, catalog=custom_catalog, max_items_per_priority=2)
    rec2 = build_recommendations(report, catalog=custom_catalog, max_items_per_priority=2)

    assert rec1.model_dump_json() == rec2.model_dump_json()
    assert rec1.status == "recommendations_ready"

    trd_group = next(g for g in rec1.groups if g.rule_id == "RULE-TRD-001")
    # Específico de de_cache vem antes de all; de_inferno fica de fora
    assert [it.entry_id for it in trd_group.items] == ["cache-video", "all-drill"]
    assert trd_group.items[0].timestamped_url == "https://youtu.be/9bZkp7q19f0?t=45s"

    # Prioridade cuja regra não existe no catálogo customizado cai no fallback "*"
    other_groups = [g for g in rec1.groups if g.rule_id != "RULE-TRD-001"]
    assert other_groups
    assert all(g.items[0].entry_id == "generic-fallback" for g in other_groups)


def test_recommendations_no_findings_and_insufficient_data_return_empty_groups() -> None:
    # 1. Baixa amostra -> insufficient_data
    low_payload = MatchPayload.model_validate(
        {
            "schema_version": SCHEMA_VERSION,
            "meta": {
                "demo_sha256": SHA_TEST,
                "parser": {"name": "demoparser2", "version": "0.42.2"},
                "game_build": 14201,
                "source": "valve",
                "map": "de_overpass",
                "tickrate": 64,
                "focus_steamid": FOCUS_SID,
                "rounds_total": 1,
            },
            "players": [
                {"sid": FOCUS_SID, "name": "Focus", "start_side": "CT", "bot": False},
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
                    "eq": {"CT": 1600, "T": 1600},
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
    low_diag = diagnose_match(low_payload)
    low_rec = build_recommendations(low_diag)
    assert low_rec.status == "insufficient_data"
    assert low_rec.groups == []

    # 2. Sem gargalos (simulando DiagnosticReport sem prioridades e com regras em ok)
    no_prio_diag = low_diag.model_copy(
        update={
            "evaluations": [
                ev.model_copy(update={"status": "ok"}) for ev in low_diag.evaluations
            ],
            "insufficient_data_rules": [],
        }
    )
    ok_rec = build_recommendations(no_prio_diag)
    assert ok_rec.status == "no_bottlenecks"
    assert ok_rec.groups == []


def test_cli_diagnose_with_recommendations_and_recommend_subcommand(
    tmp_path: Path, capsys
) -> None:
    report = _make_triggered_report(map_name="de_mirage")
    diag_json = tmp_path / "diag.json"
    diag_json.write_text(report.model_dump_json(indent=2), encoding="utf-8")

    # 1. Subcomando recommend a partir de DiagnosticReport JSON
    rec_json = tmp_path / "rec.json"
    rc_rec = cli.main(["recommend", str(diag_json), "-o", str(rec_json)])
    assert rc_rec == 0
    out_text = capsys.readouterr().out
    assert "Recomendações de Estudo e Treino" in out_text
    loaded_rec = RecommendationReport.model_validate_json(rec_json.read_text(encoding="utf-8"))
    assert loaded_rec.status == "recommendations_ready"
    assert len(loaded_rec.groups) == len(report.priorities)

    # 2. Subcomando diagnose --with-recommendations gerando DiagnoseBundle (1.0.0)
    # Montar MatchPayload mínimo e validar saída bundle
    payload_json = tmp_path / "match.json"
    payload_json.write_text(
        json.dumps(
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
                    "rounds_total": 1,
                },
                "players": [
                    {"sid": FOCUS_SID, "name": "Focus", "start_side": "CT", "bot": False},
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
                        "eq": {"CT": 1600, "T": 1600},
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
        ),
        encoding="utf-8",
    )
    bundle_json = tmp_path / "bundle.json"
    rc_bundle = cli.main(
        ["diagnose", str(payload_json), "--with-recommendations", "-o", str(bundle_json)]
    )
    assert rc_bundle == 0
    _ = capsys.readouterr()
    bundle = DiagnoseBundle.model_validate_json(bundle_json.read_text(encoding="utf-8"))
    assert bundle.bundle_schema_version == "1.0.0"
    assert bundle.diagnostic.diagnostic_schema_version == "1.0.0"
    assert bundle.recommendations.status == "insufficient_data"

    # 2b. Subcomando recommend --bundle -o a partir de MatchPayload e a partir de DiagnoseBundle
    rec_bundle_json = tmp_path / "rec_bundle.json"
    assert (
        cli.main(["recommend", str(payload_json), "--bundle", "-o", str(rec_bundle_json)])
        == 0
    )
    _ = capsys.readouterr()
    rec_bundle = DiagnoseBundle.model_validate_json(rec_bundle_json.read_text(encoding="utf-8"))
    assert rec_bundle.bundle_schema_version == "1.0.0"
    assert rec_bundle.insights is not None

    rec_reused_json = tmp_path / "rec_bundle_reused.json"
    assert (
        cli.main(["recommend", str(rec_bundle_json), "--bundle", "-o", str(rec_reused_json)])
        == 0
    )
    _ = capsys.readouterr()
    rec_reused = DiagnoseBundle.model_validate_json(rec_reused_json.read_text(encoding="utf-8"))
    assert rec_reused.insights == rec_bundle.insights

    # 3. Subcomando schema para catalog, recommendation e bundle
    for target in ("catalog", "recommendation", "bundle"):
        assert cli.main(["schema", "--target", target]) == 0
        parsed_schema = json.loads(capsys.readouterr().out)
        assert parsed_schema["additionalProperties"] is False


def test_format_recommendations_header_and_diagnose_deduplication(
    tmp_path: Path, capsys
) -> None:
    report = _make_triggered_report(map_name="de_cache")
    custom_catalog = CuratedCatalog.model_validate(
        {
            "catalog_schema_version": "1.0.0",
            "catalog_version": "0.3.0",
            "entries": [
                _base_entry(
                    id="cache-video",
                    kind="video",
                    url="https://youtu.be/9bZkp7q19f0",
                    start_sec=45,
                    end_sec=110,
                    map="de_cache",
                    rule_ids=["RULE-TRD-001"],
                    fundamental="trading",
                ),
                _base_entry(
                    id="generic-guide",
                    kind="guide",
                    url=None,
                    start_sec=None,
                    end_sec=None,
                    map="all",
                    rule_ids=["*"],
                    fundamental="general",
                ),
            ],
        }
    )
    rec_report = build_recommendations(report, catalog=custom_catalog)

    standalone_text = format_recommendations(rec_report, include_header=True)
    assert "Mapa: de_cache | Jogador foco:" in standalone_text
    assert "@ 00:45-01:50" in standalone_text
    assert "Link: https://youtu.be/9bZkp7q19f0?t=45s" in standalone_text
    assert "Critério:" in standalone_text

    embedded_text = format_recommendations(rec_report, include_header=False)
    assert "Mapa: de_cache | Jogador foco:" not in embedded_text
    assert "=== Recomendações de Estudo e Treino" in embedded_text

    # No CLI diagnose sem --no-recommendations, "Jogador foco:" aparece apenas uma vez no cabeçalho principal
    match_json = tmp_path / "match_for_fmt.json"
    match_json.write_text(
        json.dumps(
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
                    {"sid": FOCUS_SID, "name": "Focus", "start_side": "CT", "bot": False},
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
                        "eq": {"CT": 1600, "T": 1600},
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
        ),
        encoding="utf-8",
    )
    assert cli.main(["diagnose", str(match_json)]) == 0
    full_out = capsys.readouterr().out
    assert full_out.count("Jogador foco:") == 1
    assert "=== Recomendações de Estudo e Treino" in full_out

    assert cli.main(["diagnose", str(match_json), "--no-recommendations"]) == 0
    no_rec_out = capsys.readouterr().out
    assert "=== Recomendações de Estudo e Treino" not in no_rec_out
