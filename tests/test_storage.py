import json
from pathlib import Path

from cs2_agent import cli
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.engine import diagnose_match
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.schema import MatchPayload
from cs2_agent.storage import LocalMatchStore, format_stored_matches
from cs2_agent.summary import MultiMatchSummary, summarize_diagnostics

from test_summary import (
    FOCUS_SID,
    _make_enriched_bundle,
    _make_full_match_payload,
)

SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


def _bare(bundle: DiagnoseBundle) -> DiagnosticReport:
    return bundle.diagnostic


def _legacy_bundle(bundle: DiagnoseBundle) -> DiagnoseBundle:
    return DiagnoseBundle(diagnostic=bundle.diagnostic, recommendations=bundle.recommendations)


def test_store_auto_creates_db_and_ingest_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "nested" / "dir" / "history.db"
    assert not db_path.exists()
    rich = _make_enriched_bundle(sha=SHA_A, map_name="de_mirage")

    with LocalMatchStore(db_path) as store:
        assert db_path.is_file()
        assert store.ingest(_bare(rich)) == "inserted"
        assert store.ingest(_bare(rich)) == "ignored"
        assert store.count() == 1

        # ruleset_version diferente gera outra chave única
        other_ruleset = rich.diagnostic.model_copy(
            update={"meta": rich.diagnostic.meta.model_copy(update={"ruleset_version": "9.9.9"})}
        )
        assert store.ingest(other_ruleset) == "inserted"
        assert store.count() == 2
        records = store.list_matches()
        assert [r.ruleset_version for r in records] == sorted(r.ruleset_version for r in records)
        assert records[0].payload_kind == "diagnostic_report"
        assert records[0].has_auxiliary_signals is False
        assert records[0].rounds_valid == rich.diagnostic.aggregations.rounds_valid


def test_upsert_richness_precedence_is_order_independent(tmp_path: Path) -> None:
    rich = _make_enriched_bundle(sha=SHA_A, map_name="de_mirage")
    partial = rich.model_copy(update={"steam_context": None, "economy_signals": None})
    legacy = _legacy_bundle(rich)
    bare = _bare(rich)

    variants = [bare, legacy, partial, rich]
    import itertools

    results: set[str] = set()
    for idx, order in enumerate(itertools.permutations(variants)):
        with LocalMatchStore(tmp_path / f"db{idx}.db") as store:
            for item in order:
                store.ingest(item)
            assert store.count() == 1
            (record,) = store.list_matches()
            assert record.payload_kind == "diagnose_bundle"
            assert record.has_auxiliary_signals is True
            (loaded,) = store.load_reports_for_summary()
            results.add(loaded.model_dump_json())
    assert results == {rich.model_dump_json()}


def test_upsert_never_downgrades_and_reports_outcomes(tmp_path: Path) -> None:
    rich = _make_enriched_bundle(sha=SHA_A, map_name="de_mirage")
    with LocalMatchStore(tmp_path / "h.db") as store:
        assert store.ingest(_bare(rich)) == "inserted"
        assert store.ingest(rich) == "updated"
        assert store.ingest(_bare(rich)) == "ignored"
        assert store.ingest(_legacy_bundle(rich)) == "ignored"
        (record,) = store.list_matches()
        assert record.has_auxiliary_signals is True


def test_player_name_is_preserved_and_updated(tmp_path: Path) -> None:
    rich = _make_enriched_bundle(sha=SHA_A, map_name="de_mirage")
    with LocalMatchStore(tmp_path / "h.db") as store:
        assert store.ingest(_bare(rich)) == "inserted"
        assert store.list_matches()[0].player_name is None

        assert store.ingest(_bare(rich), player_name="  mono_kawai ") == "updated"
        assert store.list_matches()[0].player_name == "mono_kawai"

        # None nunca regride um nome conhecido (mesmo com bundle mais rico substituindo o payload)
        assert store.ingest(rich) == "updated"
        assert store.list_matches()[0].player_name == "mono_kawai"
        assert store.ingest(rich, player_name=None) == "ignored"

        assert store.ingest(rich, player_name="Outro") == "updated"
        assert store.list_matches()[0].player_name == "Outro"


def test_filters_ordering_and_summary_determinism(tmp_path: Path) -> None:
    b_nuke = _make_enriched_bundle(sha=SHA_B, map_name="de_nuke")
    b_cache = _make_enriched_bundle(sha=SHA_A, map_name="de_cache")
    b_mirage = _make_enriched_bundle(sha=SHA_C, map_name="de_mirage")
    bare_cache = _bare(b_cache)

    forward = [b_nuke, bare_cache, b_mirage, b_cache]
    with LocalMatchStore(tmp_path / "f.db") as s1, LocalMatchStore(tmp_path / "r.db") as s2:
        for item in forward:
            s1.ingest(item)
        for item in reversed(forward):
            s2.ingest(item)

        recs = s1.list_matches()
        assert [r.map for r in recs] == ["de_cache", "de_mirage", "de_nuke"]
        assert [r.model_dump_json() for r in recs] == [r.model_dump_json() for r in s2.list_matches()]

        assert [r.map for r in s1.list_matches(map_name="de_nuke")] == ["de_nuke"]
        assert s1.list_matches(focus_steamid="000") == []
        assert len(s1.list_matches(focus_steamid=FOCUS_SID)) == 3
        assert len(s1.list_matches(ruleset_version=recs[0].ruleset_version)) == 3
        assert s1.list_matches(ruleset_version="0.0.0") == []

        items1 = s1.load_reports_for_summary()
        items2 = s2.load_reports_for_summary()
        assert [i.model_dump_json() for i in items1] == [i.model_dump_json() for i in items2]
        assert len(s1.load_reports_for_summary(map_name="de_cache")) == 1

        sum1 = summarize_diagnostics(items1)
        sum2 = summarize_diagnostics(items2)
        assert sum1.model_dump_json() == sum2.model_dump_json()
        assert sum1.totals.matches_total == 3
        assert sum1.auxiliary_signals is not None

        text = format_stored_matches(recs)
        assert "de_cache" in text and "bundle" in text


def test_cli_db_ingest_list_summary_end_to_end(tmp_path: Path, monkeypatch, capsys) -> None:
    db_path = tmp_path / "cli" / "history.db"

    # Estado inexistente: list/summary falham com mensagem clara e sem criar o banco
    assert cli.main(["db", "list", "--db", str(db_path)]) == 1
    assert "Banco local não encontrado" in capsys.readouterr().err
    assert cli.main(["db", "summary", "--db", str(db_path)]) == 1
    capsys.readouterr()
    assert not db_path.exists()

    rich_json = _make_enriched_bundle(sha=SHA_A, map_name="de_mirage")
    inputs_dir = tmp_path / "inputs"
    inputs_dir.mkdir()
    (inputs_dir / "a1_diag.json").write_text(_bare(rich_json).model_dump_json(), encoding="utf-8")
    (inputs_dir / "a_bundle.json").write_text(rich_json.model_dump_json(), encoding="utf-8")
    (inputs_dir / "ignorado.json").write_text(json.dumps({"foo": 1}), encoding="utf-8")

    assert cli.main(["db", "ingest", str(inputs_dir), "--db", str(db_path)]) == 0
    out = capsys.readouterr()
    assert "1 inserido(s), 1 atualizado(s), 1 ignorado(s)" in out.out
    assert "Total no banco: 1" in out.out

    # Reingestão é idempotente
    assert cli.main(["db", "ingest", str(inputs_dir), "--db", str(db_path)]) == 0
    assert "0 inserido(s), 0 atualizado(s), 3 ignorado(s)" in capsys.readouterr().out

    # Ingestão de .dem (parser e análises simuladas)
    dem = tmp_path / "match.dem"
    dem.write_bytes(b"DEMO")
    payload: MatchPayload = _make_full_match_payload(sha=SHA_B, map_name="de_nuke")
    rich_dem = _make_enriched_bundle(sha=SHA_B, map_name="de_nuke")
    monkeypatch.setattr(cli, "_resolve_demo_focus_sid", lambda path, args, action_label: FOCUS_SID)
    monkeypatch.setattr(cli, "parse_demo", lambda path, focus_steamid: payload)
    monkeypatch.setattr(cli, "analyze_demo_signals_from_file", lambda p, s: rich_dem.demo_signals)
    monkeypatch.setattr(cli, "analyze_combat_signals_from_file", lambda p, s: rich_dem.combat_signals)
    monkeypatch.setattr(cli, "analyze_economy_signals_from_file", lambda p, s: rich_dem.economy_signals)

    assert (
        cli.main(["db", "ingest", str(dem), "--player", "Focus", "--no-steam", "--db", str(db_path)]) == 0
    )
    assert "1 inserido(s), 0 atualizado(s), 0 ignorado(s)" in capsys.readouterr().out

    assert cli.main(["db", "list", "--db", str(db_path)]) == 0
    list_text = capsys.readouterr().out
    assert "Partidas armazenadas: 2" in list_text
    assert "Focus" in list_text

    assert cli.main(["db", "list", "--db", str(db_path), "--map", "de_nuke", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed) == 1
    assert listed[0]["map"] == "de_nuke"
    assert listed[0]["player_name"] == "Focus"
    assert listed[0]["has_auxiliary_signals"] is True
    assert "payload_json" not in listed[0] and "ingested_at" not in listed[0]

    assert cli.main(["db", "summary", "--db", str(db_path), "--json"]) == 0
    first_json = capsys.readouterr().out
    parsed = MultiMatchSummary.model_validate_json(first_json)
    assert parsed.totals.matches_total == 2
    assert parsed.auxiliary_signals is not None

    # Determinismo byte-a-byte entre execuções
    assert cli.main(["db", "summary", "--db", str(db_path), "--json"]) == 0
    assert capsys.readouterr().out == first_json

    out_file = tmp_path / "out" / "hist.json"
    assert (
        cli.main(
            [
                "db",
                "summary",
                "--db",
                str(db_path),
                "--map",
                "de_mirage",
                "--recurrence-min-matches",
                "1",
                "-o",
                str(out_file),
            ]
        )
        == 0
    )
    assert "Resumo Multi-Partida CS2 | Partidas: 1" in capsys.readouterr().out
    assert MultiMatchSummary.model_validate_json(out_file.read_text(encoding="utf-8")).totals.matches_total == 1

    # Filtro sem resultados
    assert cli.main(["db", "summary", "--db", str(db_path), "--map", "de_vertigo"]) == 1
    assert "Nenhuma partida armazenada" in capsys.readouterr().err


def test_cli_db_path_is_directory_error(tmp_path: Path, capsys) -> None:
    assert cli.main(["db", "list", "--db", str(tmp_path)]) == 1
    assert "diretório" in capsys.readouterr().err
