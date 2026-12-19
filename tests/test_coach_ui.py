from pathlib import Path

import pytest

from cs2_agent import cli, nicegui_app
from cs2_agent.coach_view import (
    COACH_SECTIONS,
    TICK_EXPLANATION,
    build_coach_match_detail,
    build_coach_state,
    format_replay_moment,
    list_player_identities,
)
from cs2_agent.engine import diagnose_match
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.storage import LocalMatchStore

from test_summary import (
    ALT_SID,
    FOCUS_SID,
    _make_enriched_bundle,
    _make_full_match_payload,
)

SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64


def _bundle_for_player(sha: str, map_name: str, sid: str) -> DiagnoseBundle:
    payload = _make_full_match_payload(sha=sha, map_name=map_name, focus_sid=sid)
    diag = diagnose_match(payload)
    rec = build_recommendations(diag)
    return DiagnoseBundle(diagnostic=diag, recommendations=rec)


def test_coach_empty_store_and_single_player_auto_select(tmp_path: Path) -> None:
    empty_db = tmp_path / "empty.db"
    with LocalMatchStore(empty_db) as store:
        ws = build_coach_state(store)
        assert ws.has_matches is False
        assert ws.needs_player_selection is False
        assert ws.primary_kpis == ()

    single_db = tmp_path / "single.db"
    bundle = _make_enriched_bundle(sha=SHA_A, map_name="de_mirage")
    with LocalMatchStore(single_db) as store:
        store.ingest(bundle, player_name="mono_kawai")
        ws = build_coach_state(store)
        assert ws.has_matches is True
        assert ws.needs_player_selection is False
        assert ws.selected_steamid == FOCUS_SID
        assert ws.selected_player_label == "mono_kawai"
        assert len(ws.primary_kpis) == 4
        assert "Win Rate" not in [k.label for k in ws.primary_kpis]
        assert "score" in ws.team_context


def test_coach_blocks_silent_mixing_of_multiple_players(tmp_path: Path) -> None:
    db_path = tmp_path / "multi.db"
    b1 = _make_enriched_bundle(sha=SHA_A, map_name="de_cache")
    b2 = _bundle_for_player(SHA_B, "de_nuke", ALT_SID)
    with LocalMatchStore(db_path) as store:
        store.ingest(b1, player_name="mono_kawai")
        store.ingest(b2, player_name="LastPanda")

        identities = list_player_identities(store)
        assert [p.steamid for p in identities] == sorted([FOCUS_SID, ALT_SID])

        # Sem escolha explícita -> bloqueia KPIs para não misturar jogadores
        blocked = build_coach_state(store)
        assert blocked.has_matches is True
        assert blocked.needs_player_selection is True
        assert blocked.selected_steamid is None
        assert blocked.primary_kpis == ()
        assert blocked.match_cards == ()

        # Com escolha explícita -> isola apenas o jogador escolhido
        chosen = build_coach_state(store, selected_steamid=FOCUS_SID)
        assert chosen.needs_player_selection is False
        assert chosen.selected_steamid == FOCUS_SID
        assert len(chosen.match_cards) == 1
        assert chosen.match_cards[0].map_name == "de_cache"
        assert chosen.technical_audit["focus_steamid"] == FOCUS_SID


def test_coach_sections_human_copy_tick_explanation_and_unified_economy(tmp_path: Path) -> None:
    labels = [lbl for _, lbl, _ in COACH_SECTIONS]
    assert labels == [
        "Início do Coach",
        "Plano de Treino",
        "Combate & Mira",
        "Economia & Granadas",
        "Partidas",
        "Leitura de Mapa / Rotação",
    ]

    db_path = tmp_path / "coach.db"
    b1 = _make_enriched_bundle(sha=SHA_A, map_name="de_mirage")
    b2 = _make_enriched_bundle(sha=SHA_B, map_name="de_mirage")
    with LocalMatchStore(db_path) as store:
        store.ingest(b1, player_name="mono_kawai")
        store.ingest(b2, player_name="mono_kawai")

        ws = build_coach_state(store, selected_steamid=FOCUS_SID)
        assert ws.headline_callout is not None
        assert ws.utility_breakdown
        assert any("kit" in h.title.lower() or "kit" in h.diagnosis.lower() for h in ws.economy_highlights)
        assert ws.combat_highlights
        assert ws.map_side_bars

        visible_texts = [
            ws.headline_callout.title,
            ws.headline_callout.diagnosis,
            ws.headline_callout.next_step,
            ws.utility_summary_sentence,
            *[k.label for k in ws.primary_kpis],
            *[h.title + " " + h.diagnosis for h in ws.economy_highlights],
            *[h.title + " " + h.diagnosis for h in ws.combat_highlights],
            *ws.map_team_context,
        ]
        joined = " | ".join(visible_texts).lower()
        for banned in (
            "diagnóstico l5",
            "sinais da demo",
            "ruleset",
            "mortes elegíveis com granadas no inventário",
        ):
            assert banned not in joined

        detail = build_coach_match_detail(
            store, SHA_A, FOCUS_SID, b1.diagnostic.meta.ruleset_version
        )
        assert detail is not None
        assert detail.moments_note == TICK_EXPLANATION
        assert "tick" in detail.moments_note.lower() and "frame" in detail.moments_note.lower()
        assert "demo_sha256" in detail.technical_audit
        assert "evaluations" in detail.technical_audit
        assert format_replay_moment(13, 90209, "Mid") == "Round 13 · frame 90209 (Mid)"


def test_nicegui_import_missing_db_and_cli_coach(tmp_path: Path, monkeypatch, capsys) -> None:
    ui = nicegui_app._ensure_nicegui()
    assert ui is not None

    missing_db = tmp_path / "nao_existe.db"
    with pytest.raises(FileNotFoundError):
        nicegui_app.run_nicegui_app(missing_db, open_browser=False)

    assert cli.main(["coach", "--db", str(missing_db), "--no-open"]) == 1
    assert "Banco local não encontrado" in capsys.readouterr().err

    calls: list[tuple[Path | None, str, int, bool]] = []

    def _fake_run(db_path, *, host, port, open_browser):
        calls.append((db_path, host, port, open_browser))

    monkeypatch.setattr(cli, "run_nicegui_app", _fake_run)
    valid_db = tmp_path / "ok.db"
    assert cli.main(["coach", "--db", str(valid_db), "--port", "9001", "--no-open"]) == 0
    assert cli.main(["web", "--ui", "nicegui", "--db", str(valid_db), "--port", "9002"]) == 0
    assert calls == [
        (valid_db, "127.0.0.1", 9001, False),
        (valid_db, "127.0.0.1", 9002, True),
    ]
