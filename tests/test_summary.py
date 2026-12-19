import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cs2_agent import cli
from cs2_agent.combat_signals import RawCombatSignals, RawDamageEvent, analyze_combat_signals
from cs2_agent.demo_signals import (
    RawDeathSignal,
    RawDemoSignals,
    RawReloadEvent,
    analyze_demo_signals,
)
from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.economy_signals import (
    RawDefuseAttempt,
    RawEconomySignals,
    RawRoundEconomy,
    analyze_economy_signals,
)
from cs2_agent.engine import diagnose_match
from cs2_agent.insights import build_contextual_insights
from cs2_agent.recommendations import DiagnoseBundle, build_recommendations
from cs2_agent.schema import MatchPayload, SCHEMA_VERSION
from cs2_agent.steam import SteamPlayerContext
from cs2_agent.summary import (
    AuxiliaryMultiMatchSummary,
    MultiMatchSummary,
    export_summary_json_schema,
    format_multi_match_summary,
    load_diagnostic_reports,
    load_summary_inputs,
    summarize_diagnostics,
)

FOCUS_SID = "76561198000000001"
ALT_SID = "76561198000000099"
MATE_SID = "76561198000000002"
ENEMY_SID = "76561198000000006"


def _make_match_payload(
    *,
    sha: str,
    map_name: str,
    focus_sid: str = FOCUS_SID,
    trigger_trd: bool = True,
    trigger_utl: bool = False,
    low_sample: bool = False,
) -> MatchPayload:
    n_rounds = 2 if low_sample else 12
    rounds = []
    shots = []
    kills = []
    utility = []
    for n in range(1, n_rounds + 1):
        base = (n - 1) * 5000 + 100
        fe = base + 500
        winner = "CT" if n <= n_rounds // 2 else "T"
        rounds.append(
            {
                "n": n,
                "start": base,
                "freeze_end": fe,
                "end": base + 3500,
                "winner": winner,
                "reason": "t_killed" if winner == "CT" else "ct_killed",
                "eq": {"CT": 22000, "T": 22000},
                "bomb": {"plant_tick": None, "site": None},
                "focus_side": "CT",
                "focus_disconnected": False,
            }
        )
        if not low_sample:
            for off in (150, 200):
                shots.append(
                    {
                        "t": fe + off,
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
            if n <= 10:
                if trigger_trd:
                    # Nos rounds ímpares, foco vence abertura antes de morrer sem troca, mantendo RULE-OPN-001 ok
                    if n <= 5:
                        kills.append(
                            {
                                "t": fe + 200,
                                "r": n,
                                "att": focus_sid,
                                "vic": MATE_SID if focus_sid == ENEMY_SID else ENEMY_SID,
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
                                "vic_zone": "A",
                            }
                        )
                    kills.append(
                        {
                            "t": fe + 300,
                            "r": n,
                            "att": ENEMY_SID,
                            "vic": focus_sid,
                            "ast": None,
                            "flash_ast": None,
                            "wpn": "ak47",
                            "hs": True,
                            "pen": 0,
                            "smoke": False,
                            "att_blind": False,
                            "alive": {"CT": 5, "T": 4 if n <= 5 else 5},
                            "att_pos": [100.0, 0.0, 0.0],
                            "vic_pos": [0.0, 0.0, 0.0],
                            "att_zone": "Mid",
                            "vic_zone": "A",
                        }
                    )
                else:
                    kills.append(
                        {
                            "t": fe + 300,
                            "r": n,
                            "att": focus_sid,
                            "vic": ENEMY_SID,
                            "ast": MATE_SID,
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
                            "vic_zone": "A",
                        }
                    )
            if trigger_utl and n <= 8:
                utility.append(
                    {
                        "t": fe + 80,
                        "r": n,
                        "by": focus_sid,
                        "type": "flash",
                        "det_t": fe + 140,
                        "det_pos": [0.0, 0.0, 10.0],
                        "enemies_blind_s": 0.0,
                        "team_blind_s": 2.4,
                        "dmg": 0,
                    }
                )

    return MatchPayload.model_validate(
        {
            "schema_version": SCHEMA_VERSION,
            "meta": {
                "demo_sha256": sha,
                "parser": {"name": "demoparser2", "version": "0.42.2"},
                "game_build": 14201,
                "source": "valve",
                "map": map_name,
                "tickrate": 64,
                "focus_steamid": focus_sid,
                "rounds_total": n_rounds,
            },
            "players": [
                {"sid": focus_sid, "name": "Focus", "start_side": "CT", "bot": False},
                {"sid": MATE_SID, "name": "Mate", "start_side": "CT", "bot": False},
                {"sid": ENEMY_SID, "name": "Enemy", "start_side": "T", "bot": False},
            ],
            "rounds": rounds,
            "kills": kills,
            "engagements": [],
            "shots": shots,
            "utility": utility,
        }
    )


def test_summary_schema_strict_extra_forbid() -> None:
    schema_obj = export_summary_json_schema()
    assert schema_obj["additionalProperties"] is False
    for def_schema in schema_obj.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False

    rep = diagnose_match(
        _make_match_payload(sha="1" * 64, map_name="de_mirage", trigger_trd=True)
    )
    summary = summarize_diagnostics([rep], recurrence_min_matches=1)
    raw = summary.model_dump()
    raw["campo_extra"] = True
    with pytest.raises(ValidationError):
        MultiMatchSummary.model_validate(raw)


def test_multi_match_aggregation_order_independence_and_recurrence() -> None:
    rep1 = diagnose_match(
        _make_match_payload(
            sha="a" * 64, map_name="de_cache", trigger_trd=True, trigger_utl=True
        )
    )
    rep2 = diagnose_match(
        _make_match_payload(
            sha="b" * 64, map_name="de_nuke", trigger_trd=True, trigger_utl=False
        )
    )

    sum_ab = summarize_diagnostics([rep1, rep2], recurrence_min_matches=2)
    sum_ba = summarize_diagnostics([rep2, rep1], recurrence_min_matches=2)

    # Independência da ordem de entrada (byte-a-byte)
    assert sum_ab.model_dump_json() == sum_ba.model_dump_json()

    assert sum_ab.totals.matches_total == 2
    assert sum_ab.totals.rounds_total == 24
    assert sum_ab.totals.rounds_valid == 24
    assert sum_ab.totals.rounds_won == 12
    assert sum_ab.totals.rounds_lost == 12
    assert sum_ab.totals.win_rate == 0.5
    assert sum_ab.totals.deaths == 20

    # Apenas RULE-TRD-001 disparou nas 2 partidas; RULE-UTL-001 disparou apenas em 1
    assert [rb.rule_id for rb in sum_ab.recurrent_bottlenecks] == ["RULE-TRD-001"]
    rb_trd = sum_ab.recurrent_bottlenecks[0]
    assert rb_trd.matches_triggered == 2
    assert rb_trd.matches_evaluated == 2
    assert rb_trd.trigger_frequency == 1.0
    assert rb_trd.maps_triggered == ["de_cache", "de_nuke"]

    text = format_multi_match_summary(sum_ab)
    assert "Resumo Multi-Partida CS2 | Partidas: 2" in text
    assert "RULE-TRD-001" in text
    assert "de_cache, de_nuke" in text


def test_deduplication_filter_and_no_bottleneck_matches() -> None:
    clean1 = diagnose_match(
        _make_match_payload(sha="c" * 64, map_name="de_mirage", trigger_trd=False)
    )
    clean2 = diagnose_match(
        _make_match_payload(sha="d" * 64, map_name="de_inferno", trigger_trd=False)
    )
    low_other_sid = diagnose_match(
        _make_match_payload(
            sha="e" * 64,
            map_name="de_overpass",
            focus_sid=ALT_SID,
            low_sample=True,
        )
    )

    # Duplicata da partida clean1 deve ser ignorada quando deduplicate=True
    summary = summarize_diagnostics(
        [clean1, clean1, clean2, low_other_sid],
        focus_steamid=FOCUS_SID,
    )
    assert summary.totals.matches_total == 2
    assert summary.meta.duplicates_skipped == 1
    assert summary.meta.focus_steamids == [FOCUS_SID]
    assert summary.recurrent_bottlenecks == []
    assert "Nenhum gargalo recorrente" in summary.status_note


def test_cli_summary_directory_glob_bundle_and_schema(tmp_path: Path, capsys) -> None:
    payload1 = _make_match_payload(sha="1" * 64, map_name="de_cache", trigger_trd=True)
    payload2 = _make_match_payload(sha="2" * 64, map_name="de_nuke", trigger_trd=True)
    rep1 = diagnose_match(payload1)
    rep2 = diagnose_match(payload2)
    bundle2 = DiagnoseBundle(diagnostic=rep2, recommendations=build_recommendations(rep2))

    # Diretório com MatchPayload (deve ser ignorado), DiagnosticReport e DiagnoseBundle (deduplicado)
    (tmp_path / "match1.json").write_text(payload1.model_dump_json(), encoding="utf-8")
    (tmp_path / "m1_diag.json").write_text(rep1.model_dump_json(), encoding="utf-8")
    (tmp_path / "m2_diag.json").write_text(rep2.model_dump_json(), encoding="utf-8")
    (tmp_path / "m2_bundle.json").write_text(bundle2.model_dump_json(), encoding="utf-8")

    out_summary = tmp_path / "out" / "summary.json"
    rc = cli.main(["summary", str(tmp_path), "-o", str(out_summary)])
    assert rc == 0
    out_text = capsys.readouterr().out
    assert "Duplicatas ignoradas: 1" in out_text
    assert "RULE-TRD-001" in out_text

    loaded = MultiMatchSummary.model_validate_json(out_summary.read_text(encoding="utf-8"))
    assert loaded.totals.matches_total == 2
    assert loaded.meta.duplicates_skipped == 1

    # Glob + --json
    glob_pattern = str(tmp_path / "*_diag.json")
    rc_glob = cli.main(["summary", glob_pattern, "--json"])
    assert rc_glob == 0
    parsed_json = json.loads(capsys.readouterr().out)
    assert parsed_json["summary_schema_version"] == "1.0.0"
    assert parsed_json["totals"]["matches_total"] == 2

    # Carregamento direto via load_diagnostic_reports aceita mistura de DiagnosticReport + DiagnoseBundle
    reports = load_diagnostic_reports([tmp_path / "m1_diag.json", tmp_path / "m2_bundle.json"])
    assert len(reports) == 2

    # Schema summary
    assert cli.main(["schema", "--target", "summary"]) == 0
    schema_out = json.loads(capsys.readouterr().out)
    assert schema_out["additionalProperties"] is False


def _make_full_match_payload(
    *,
    sha: str,
    map_name: str,
    focus_sid: str = FOCUS_SID,
    ct_wins: int = 5,
    t_wins: int = 1,
) -> MatchPayload:
    rounds = []
    kills = []
    shots = []
    for n in range(1, 15):
        base = (n - 1) * 5000 + 100
        fe = base + 500
        focus_side = "CT" if n <= 7 else "T"
        if focus_side == "CT":
            won = n <= ct_wins
        else:
            won = (n - 7) <= t_wins
        winner = focus_side if won else ("T" if focus_side == "CT" else "CT")
        rounds.append(
            {
                "n": n,
                "start": base,
                "freeze_end": fe,
                "end": base + 3500,
                "winner": winner,
                "reason": "t_killed" if winner == "CT" else "ct_killed",
                "eq": {"CT": 20000 if n not in (1, 13) else 4000, "T": 20000 if n not in (1, 13) else 4000},
                "bomb": {"plant_tick": None, "site": None},
                "focus_side": focus_side,
                "focus_disconnected": False,
            }
        )
        shots.append(
            {
                "t": fe + 150,
                "r": n,
                "wpn": "ak47",
                "spd_min": 4.0,
                "spd_max_wpn": 215.0,
                "duck": False,
                "air": False,
                "scoped": False,
                "enemy_in_fov": True,
                "hit": True,
            }
        )
        # Morte concentrada em Mid para gerar hotspot no mapa
        kills.append(
            {
                "t": fe + 250,
                "r": n,
                "att": ENEMY_SID,
                "vic": focus_sid,
                "ast": None,
                "flash_ast": None,
                "wpn": "ak47",
                "hs": False,
                "pen": 0,
                "smoke": False,
                "att_blind": False,
                "alive": {"CT": 5, "T": 5},
                "att_pos": [100.0, 0.0, 0.0],
                "vic_pos": [0.0, 0.0, 0.0],
                "att_zone": "TopMid",
                "vic_zone": "Mid",
            }
        )

    return MatchPayload.model_validate(
        {
            "schema_version": SCHEMA_VERSION,
            "meta": {
                "demo_sha256": sha,
                "parser": {"name": "demoparser2", "version": "0.42.2"},
                "game_build": 14201,
                "source": "valve",
                "map": map_name,
                "tickrate": 64,
                "focus_steamid": focus_sid,
                "rounds_total": 14,
            },
            "players": [
                {"sid": focus_sid, "name": "Focus", "start_side": "CT", "bot": False},
                {"sid": MATE_SID, "name": "Mate", "start_side": "CT", "bot": False},
                {"sid": ENEMY_SID, "name": "Enemy", "start_side": "T", "bot": False},
            ],
            "rounds": rounds,
            "kills": kills,
            "engagements": [],
            "shots": shots,
            "utility": [],
        }
    )


def _make_enriched_bundle(
    *,
    sha: str,
    map_name: str,
    steam_status: str = "ok",
    low_sample_aux: bool = False,
) -> DiagnoseBundle:
    payload = _make_full_match_payload(sha=sha, map_name=map_name)
    diag = diagnose_match(payload)
    rec = build_recommendations(diag)
    insights = build_contextual_insights(payload, diag)

    if low_sample_aux:
        demo_sig = analyze_demo_signals(
            RawDemoSignals(
                demo_sha256=sha,
                map=map_name,
                source="valve",
                tickrate=64,
                focus_steamid=FOCUS_SID,
                rounds_valid=2,
                deaths=[
                    RawDeathSignal(
                        round=1,
                        tick=700,
                        zone="Mid",
                        active_weapon="ak47",
                        inventory_items=["flashbang"],
                    )
                ],
                reloads=[RawReloadEvent(round=1, tick=650)],
                interrupts=[],
            )
        )
        combat_sig = analyze_combat_signals(
            RawCombatSignals(
                demo_sha256=sha,
                map=map_name,
                source="valve",
                tickrate=64,
                focus_steamid=FOCUS_SID,
                rounds_valid=3,
                events=[
                    RawDamageEvent(
                        round=n,
                        tick=600 + n,
                        direction="dealt",
                        opponent_steamid=ENEMY_SID,
                        weapon="ak47",
                        hitgroup="chest",
                        dmg_health_raw=27,
                        dmg_health_effective=27,
                        distance_m=15.0,
                    )
                    for n in range(1, 4)
                ],
            )
        )
        econ_sig = analyze_economy_signals(
            RawEconomySignals(
                demo_sha256=sha,
                map=map_name,
                source="valve",
                tickrate=64,
                focus_steamid=FOCUS_SID,
                rounds_valid=2,
                rounds=[
                    RawRoundEconomy(
                        round=2,
                        eval_tick=600,
                        focus_side="CT",
                        winner="CT",
                        focus_balance=500,
                        focus_spent=3000,
                        focus_equip=3500,
                        focus_has_defuser=False,
                        teammate_equips=[3800, 3900],
                        team_kits_total=1,
                        team_equip_total=14000,
                    )
                ],
                defuse_attempts=[],
            )
        )
    else:
        deaths = [
            RawDeathSignal(
                round=n,
                tick=n * 1000 + 700,
                zone="Mid",
                active_weapon="ak47",
                inventory_items=["flashbang", "smokegrenade"] if n <= 4 else [],
            )
            for n in range(1, 7)
        ]
        reloads = [RawReloadEvent(round=n, tick=n * 1000 + 660) for n in range(1, 6)]
        demo_sig = analyze_demo_signals(
            RawDemoSignals(
                demo_sha256=sha,
                map=map_name,
                source="valve",
                tickrate=64,
                focus_steamid=FOCUS_SID,
                rounds_valid=14,
                deaths=deaths,
                reloads=reloads,
                interrupts=[],
            )
        )

        combat_events: list[RawDamageEvent] = []
        for idx in range(1, 15):
            # 15 acertos em média/longa distância com legs predominantes
            combat_events.append(
                RawDamageEvent(
                    round=((idx - 1) % 10) + 1,
                    tick=idx * 1000 + 200,
                    direction="dealt",
                    opponent_steamid=ENEMY_SID,
                    weapon="ak47",
                    hitgroup="legs" if idx <= 6 else "chest",
                    dmg_health_raw=25,
                    dmg_health_effective=25,
                    distance_m=15.0 if idx <= 10 else 30.0,
                )
            )
        combat_events.append(
            RawDamageEvent(
                round=1,
                tick=1500,
                direction="taken",
                opponent_steamid=ENEMY_SID,
                weapon="ak47",
                hitgroup="chest",
                dmg_health_raw=100,
                dmg_health_effective=100,
            )
        )
        combat_sig = analyze_combat_signals(
            RawCombatSignals(
                demo_sha256=sha,
                map=map_name,
                source="valve",
                tickrate=64,
                focus_steamid=FOCUS_SID,
                rounds_valid=10,
                events=combat_events,
            )
        )

        econ_rounds = []
        for r in range(2, 8):
            econ_rounds.append(
                RawRoundEconomy(
                    round=r,
                    eval_tick=r * 1000,
                    focus_side="CT",
                    winner="CT",
                    is_pistol=False,
                    is_half_end=(r == 7),
                    focus_balance=1200,
                    focus_spent=3200 if r <= 3 else 4100,
                    focus_equip=3200 if r <= 3 else 4100,
                    focus_has_defuser=False,
                    teammate_equips=[800, 900, 700] if r <= 3 else [4200, 4400, 4100],
                    teammate_spends=[200, 300, 200] if r <= 3 else [3800, 4000, 3900],
                    team_kits_total=0 if r <= 4 else 1,
                    team_equip_total=14000,
                    consecutive_losses=2,
                )
            )
        econ_sig = analyze_economy_signals(
            RawEconomySignals(
                demo_sha256=sha,
                map=map_name,
                source="valve",
                tickrate=64,
                focus_steamid=FOCUS_SID,
                rounds_valid=14,
                rounds=econ_rounds,
                defuse_attempts=[
                    RawDefuseAttempt(round=2, tick=2500, by_focus=True, player_name="Focus", has_kit=False)
                ],
            )
        )

    steam_ctx = SteamPlayerContext(
        steamid=FOCUS_SID,
        persona_name="FocusPro" if steam_status == "ok" else None,
        visibility_state=3 if steam_status == "ok" else None,
        playtime_forever_hours=1234.5 if steam_status == "ok" else None,
        vac_banned=False if steam_status == "ok" else None,
        game_bans=0 if steam_status == "ok" else None,
        days_since_last_ban=0 if steam_status == "ok" else None,
        status=steam_status,  # type: ignore[arg-type]
        note="Dados públicos carregados." if steam_status == "ok" else "API indisponível.",
    )

    return DiagnoseBundle(
        diagnostic=diag,
        recommendations=rec,
        insights=insights,
        demo_signals=demo_sig,
        combat_signals=combat_sig,
        economy_signals=econ_sig,
        steam_context=steam_ctx,
    )


def test_legacy_summary_backward_compatibility_and_plain_reports() -> None:
    rep = diagnose_match(
        _make_match_payload(sha="3" * 64, map_name="de_mirage", trigger_trd=False)
    )
    summary = summarize_diagnostics([rep], recurrence_min_matches=1)
    assert summary.auxiliary_signals is None
    assert "Consolidação de Sinais Auxiliares" not in format_multi_match_summary(summary)

    # JSON legado de MultiMatchSummary (sem a chave auxiliary_signals) deve validar normalmente
    dumped = summary.model_dump()
    dumped.pop("auxiliary_signals", None)
    validated = MultiMatchSummary.model_validate(dumped)
    assert validated.auxiliary_signals is None


def test_auxiliary_multi_match_consolidation_dedupe_preference_and_determinism(
    tmp_path: Path, capsys
) -> None:
    bundle_a = _make_enriched_bundle(sha="a" * 64, map_name="de_mirage", steam_status="unavailable")
    bundle_b = _make_enriched_bundle(sha="b" * 64, map_name="de_mirage", steam_status="ok")
    # Bundle legado sem nenhum campo auxiliar (compatibilidade mista)
    legacy_payload = _make_match_payload(sha="c" * 64, map_name="de_nuke", trigger_trd=False)
    legacy_diag = diagnose_match(legacy_payload)
    legacy_bundle = DiagnoseBundle(diagnostic=legacy_diag, recommendations=build_recommendations(legacy_diag))
    # Cópia "nua" (apenas DiagnosticReport) da partida "a" para validar preferência pelo bundle rico
    bare_a = bundle_a.diagnostic

    sum_fwd = summarize_diagnostics(
        [bare_a, bundle_a, bundle_b, legacy_bundle],
        recurrence_min_matches=2,
    )
    sum_rev = summarize_diagnostics(
        [legacy_bundle, bundle_b, bundle_a, bare_a],
        recurrence_min_matches=2,
    )

    assert sum_fwd.model_dump_json() == sum_rev.model_dump_json()
    assert sum_fwd.totals.matches_total == 3
    assert sum_fwd.meta.duplicates_skipped == 1

    aux = sum_fwd.auxiliary_signals
    assert isinstance(aux, AuxiliaryMultiMatchSummary)
    assert aux.insights is not None
    assert aux.insights.matches_with_data == 2
    assert aux.insights.side_status == "notable"
    assert aux.insights.stronger_side == "CT"
    assert aux.insights.ct_rounds_valid == 14
    assert aux.insights.t_rounds_valid == 14
    assert aux.insights.recurring_hotspots
    assert aux.insights.recurring_hotspots[0].name == "Mid"
    assert aux.insights.recurring_hotspots[0].matches_present == 2

    assert aux.demo_signals is not None
    assert aux.demo_signals.matches_with_data == 2
    assert aux.demo_signals.pooled_eligible_deaths == 12
    assert aux.demo_signals.pooled_deaths_with_utility == 8
    assert aux.demo_signals.utility_status == "notable"
    assert aux.demo_signals.pooled_eligible_reloads == 10
    assert aux.demo_signals.pooled_deaths_during_reload == 10
    assert aux.demo_signals.reload_status == "notable"

    assert aux.combat_signals is not None
    assert aux.combat_signals.pooled_rounds_valid == 20
    assert aux.combat_signals.adr_status == "ok"
    assert aux.combat_signals.pooled_directed_hits == 28
    assert aux.combat_signals.hitgroup_status == "notable"
    assert aux.combat_signals.distance_status == "ok"

    assert aux.economy_signals is not None
    assert aux.economy_signals.pooled_eligible_rounds == 12
    assert aux.economy_signals.economy_status == "notable"
    assert aux.economy_signals.kit_status == "notable"
    assert aux.economy_signals.pooled_focus_defuse_without_kit == 2

    # Steam deve deduplicar por steamid escolhendo status="ok" sobre status="unavailable"
    assert len(aux.steam_profiles) == 1
    assert aux.steam_profiles[0].status == "ok"
    assert aux.steam_profiles[0].persona_name == "FocusPro"

    # Persistência mista em diretório (bare_a alfabeticamente antes do bundle_a) via CLI
    (tmp_path / "01_a_diag.json").write_text(bare_a.model_dump_json(), encoding="utf-8")
    (tmp_path / "02_a_bundle.json").write_text(bundle_a.model_dump_json(), encoding="utf-8")
    (tmp_path / "03_b_bundle.json").write_text(bundle_b.model_dump_json(), encoding="utf-8")
    (tmp_path / "04_c_legacy_bundle.json").write_text(legacy_bundle.model_dump_json(), encoding="utf-8")

    loaded = load_summary_inputs([tmp_path])
    assert len(loaded) == 4
    out_file = tmp_path / "summary_full.json"
    assert cli.main(["summary", str(tmp_path), "-o", str(out_file)]) == 0
    cli_text = capsys.readouterr().out
    assert "=== Consolidação de Sinais Auxiliares ===" in cli_text
    assert "Perfis Steam: FocusPro" in cli_text
    cli_loaded = MultiMatchSummary.model_validate_json(out_file.read_text(encoding="utf-8"))
    assert cli_loaded.model_dump_json() == sum_fwd.model_dump_json()


def test_auxiliary_multi_match_low_sample_gates() -> None:
    low_bundle = _make_enriched_bundle(
        sha="d" * 64,
        map_name="de_inferno",
        steam_status="missing_key",
        low_sample_aux=True,
    )
    # Reduz rounds válidos do insights substituindo side metrics para validar portão CT/T < 10
    small_payload = _make_match_payload(sha="d" * 64, map_name="de_inferno", low_sample=True)
    small_diag = diagnose_match(small_payload)
    low_bundle = low_bundle.model_copy(
        update={
            "diagnostic": small_diag,
            "insights": build_contextual_insights(small_payload, small_diag),
        }
    )

    summary = summarize_diagnostics([low_bundle], recurrence_min_matches=2)
    aux = summary.auxiliary_signals
    assert aux is not None
    assert aux.insights is not None and aux.insights.side_status == "insufficient_data"
    assert aux.demo_signals is not None
    assert aux.demo_signals.utility_status == "insufficient_data"
    assert aux.demo_signals.reload_status == "insufficient_data"
    assert aux.combat_signals is not None
    assert aux.combat_signals.adr_status == "insufficient_data"
    assert aux.combat_signals.hitgroup_status == "insufficient_data"
    assert aux.combat_signals.distance_status == "insufficient_data"
    assert aux.economy_signals is not None
    assert aux.economy_signals.economy_status == "insufficient_data"
    assert aux.economy_signals.kit_status == "insufficient_data"
    assert len(aux.insufficient_data_notes) >= 7
    rendered = format_multi_match_summary(summary)
    assert "Notas de amostra auxiliar:" in rendered


def test_cli_recommend_bundle_and_summary_end_to_end_and_error_guidance(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    p1 = _make_full_match_payload(sha="a" * 64, map_name="de_mirage")
    p2 = _make_full_match_payload(sha="b" * 64, map_name="de_inferno")

    demo1 = tmp_path / "d1.dem"
    demo2 = tmp_path / "d2.dem"
    demo1.write_bytes(b"DEMO1")
    demo2.write_bytes(b"DEMO2")

    bundles_dir = tmp_path / "bundles"
    rec_only_dir = tmp_path / "rec_only"

    aux_1 = _make_enriched_bundle(sha="a" * 64, map_name="de_mirage", steam_status="ok")
    aux_2 = _make_enriched_bundle(sha="b" * 64, map_name="de_inferno", steam_status="ok")

    payload_by_demo = {demo1.resolve(): p1, demo2.resolve(): p2}
    signals_by_demo = {
        demo1.resolve(): (aux_1.demo_signals, aux_1.combat_signals, aux_1.economy_signals),
        demo2.resolve(): (aux_2.demo_signals, aux_2.combat_signals, aux_2.economy_signals),
    }

    monkeypatch.setattr(cli, "_resolve_demo_focus_sid", lambda path, args, action_label: FOCUS_SID)
    monkeypatch.setattr(cli, "parse_demo", lambda path, focus_steamid: payload_by_demo[Path(path).resolve()])
    monkeypatch.setattr(
        cli,
        "analyze_demo_signals_from_file",
        lambda path, sid: signals_by_demo[Path(path).resolve()][0],
    )
    monkeypatch.setattr(
        cli,
        "analyze_combat_signals_from_file",
        lambda path, sid: signals_by_demo[Path(path).resolve()][1],
    )
    monkeypatch.setattr(
        cli,
        "analyze_economy_signals_from_file",
        lambda path, sid: signals_by_demo[Path(path).resolve()][2],
    )

    # 1. recommend sem --bundle grava RecommendationReport (retrocompatível); summary explica claramente como gerar bundle
    rec_only_path = rec_only_dir / "only_rec.json"
    assert cli.main(["recommend", str(demo1), "--player", "Focus", "-o", str(rec_only_path)]) == 0
    _ = capsys.readouterr()

    assert cli.main(["summary", str(rec_only_dir)]) == 1
    err_dir = capsys.readouterr().err
    assert "RecommendationReport" in err_dir
    assert "--bundle" in err_dir

    assert cli.main(["summary", str(rec_only_path)]) == 1
    err_file = capsys.readouterr().err
    assert "RecommendationReport" in err_file
    assert "--bundle" in err_file

    # 2. Erro claro quando -o aponta para diretório existente
    assert cli.main(["recommend", str(demo1), "--bundle", "-o", str(rec_only_dir)]) == 1
    assert "diretório" in capsys.readouterr().err

    # 3. Fluxo completo: recommend --bundle -o + diagnose --bundle -o + arquivo com BOM e JSON inválido ignorado -> summary
    b1_path = bundles_dir / "b1_rec.json"
    b2_path = bundles_dir / "b2_diag.json"
    assert (
        cli.main(
            ["recommend", str(demo1), "--player", "Focus", "--bundle", "-o", str(b1_path)]
        )
        == 0
    )
    assert (
        cli.main(
            ["diagnose", str(demo2), "--player", "Focus", "--bundle", "-o", str(b2_path)]
        )
        == 0
    )
    _ = capsys.readouterr()

    # Simula arquivo salvo com UTF-8 BOM no Windows e um JSON malformado avulso na pasta
    b1_path.write_bytes(b"\xef\xbb\xbf" + b1_path.read_text(encoding="utf-8").encode("utf-8"))
    (bundles_dir / "corrompido.json").write_text("{invalido", encoding="utf-8")

    assert cli.main(["summary", str(bundles_dir)]) == 0
    summary_text = capsys.readouterr().out
    assert "Resumo Multi-Partida CS2 | Partidas: 2" in summary_text
    assert "=== Consolidação de Sinais Auxiliares ===" in summary_text
    assert "Utilitárias na morte [NOTÁVEL]" in summary_text

    assert cli.main(["summary", str(bundles_dir), "--json"]) == 0
    parsed = MultiMatchSummary.model_validate_json(capsys.readouterr().out)
    assert parsed.totals.matches_total == 2
    assert parsed.auxiliary_signals is not None
    assert parsed.auxiliary_signals.insights is not None
    assert parsed.auxiliary_signals.demo_signals is not None
    assert parsed.auxiliary_signals.combat_signals is not None
    assert parsed.auxiliary_signals.economy_signals is not None
