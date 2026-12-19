from pathlib import Path

from cs2_agent import parser as demo_parser
from cs2_agent.normalizer import (
    CanonicalEvent,
    RawDemoData,
    is_enemy_in_fov,
    normalize_demo,
    sort_tick_events,
)

FOCUS_SID = "76561198000000001"
ENEMY_SID = "76561198000000002"
TEAMMATE_SID = "76561198000000003"
SHA_ZERO = "0" * 64


def _tick_row(
    tick: int,
    sid: str | None,
    name: str,
    team_num: int,
    *,
    x: float = 0.0,
    y: float = 0.0,
    z: float = 0.0,
    vx: float = 0.0,
    vy: float = 0.0,
    pitch: float = 0.0,
    yaw: float = 0.0,
    alive: bool = True,
    connected: bool = True,
    bot: bool = False,
    scoped: bool = False,
    ducking: bool = False,
    air: bool = False,
    equip: int = 4000,
    zone: str = "Mid",
) -> dict:
    return {
        "tick": tick,
        "steamid": sid,
        "name": name,
        "team_num": team_num,
        "X": x,
        "Y": y,
        "Z": z,
        "velocity_X": vx,
        "velocity_Y": vy,
        "pitch": pitch,
        "yaw": yaw,
        "is_alive": alive,
        "is_connected": connected,
        "is_bot": bot,
        "is_scoped": scoped,
        "ducking": ducking,
        "is_airborne": air,
        "current_equip_value": equip,
        "last_place_name": zone,
    }


def test_sort_tick_events_places_hurt_before_death() -> None:
    events = [
        CanonicalEvent(name="player_death", tick=500, data={"id": "death"}),
        CanonicalEvent(name="round_end", tick=500, data={"id": "end"}),
        CanonicalEvent(name="player_hurt", tick=500, data={"id": "hurt"}),
        CanonicalEvent(name="weapon_fire", tick=500, data={"id": "fire"}),
    ]
    ordered = sort_tick_events(events)
    assert [e.name for e in ordered] == [
        "weapon_fire",
        "player_hurt",
        "player_death",
        "round_end",
    ]


def test_ignores_warmup_and_knife_round_and_handles_bots_and_disconnection() -> None:
    events = [
        # Warmup
        CanonicalEvent(name="round_start", tick=100, data={"is_warmup_period": True}),
        CanonicalEvent(
            name="player_death",
            tick=200,
            data={
                "is_warmup_period": True,
                "attacker_steamid": FOCUS_SID,
                "user_steamid": ENEMY_SID,
                "weapon": "ak47",
            },
        ),
        CanonicalEvent(
            name="round_end", tick=300, data={"is_warmup_period": True, "winner": 3, "reason": 8}
        ),
        # Knife round antes do início real da partida
        CanonicalEvent(name="round_start", tick=400, data={}),
        CanonicalEvent(name="round_freeze_end", tick=450, data={}),
        CanonicalEvent(
            name="player_death",
            tick=600,
            data={"attacker_steamid": FOCUS_SID, "user_steamid": ENEMY_SID, "weapon": "knife_t"},
        ),
        CanonicalEvent(name="round_end", tick=700, data={"winner": 3, "reason": 8}),
        # Início oficial da partida
        CanonicalEvent(name="round_announce_match_start", tick=900, data={}),
        CanonicalEvent(name="round_start", tick=1000, data={}),
        CanonicalEvent(name="round_freeze_end", tick=1200, data={}),
        # player_death antes de player_hurt na entrada bruta, mesmo tick 1500
        CanonicalEvent(
            name="player_death",
            tick=1500,
            data={
                "attacker_steamid": FOCUS_SID,
                "attacker_name": "Focus",
                "user_steamid": None,
                "user_name": "BotOskar",
                "assister_steamid": TEAMMATE_SID,
                "assistedflash": True,
                "weapon": "weapon_awp",
                "headshot": False,
                "penetrated": 0,
                "thrusmoke": False,
                "attackerblind": False,
            },
        ),
        CanonicalEvent(
            name="player_hurt",
            tick=1500,
            data={
                "attacker_steamid": FOCUS_SID,
                "user_steamid": None,
                "user_name": "BotOskar",
                "weapon": "awp",
                "dmg_health": 100,
            },
        ),
        CanonicalEvent(
            name="weapon_fire",
            tick=1500,
            data={"user_steamid": FOCUS_SID, "weapon": "weapon_awp"},
        ),
        CanonicalEvent(name="round_end", tick=2000, data={"winner": 3, "reason": 8}),
        # Round 2 com desconexão do jogador foco
        CanonicalEvent(name="round_start", tick=2200, data={}),
        CanonicalEvent(name="round_freeze_end", tick=2400, data={}),
        CanonicalEvent(
            name="player_disconnect",
            tick=2500,
            data={"user_steamid": FOCUS_SID, "user_name": "Focus"},
        ),
        CanonicalEvent(name="round_end", tick=3000, data={"winner": 2, "reason": 9}),
    ]

    tick_states = [
        # Round 1 freeze_end
        _tick_row(1200, FOCUS_SID, "Focus", 3, equip=4750, zone="CTSpawn"),
        _tick_row(1200, TEAMMATE_SID, "Mate", 3, equip=3500, zone="CTSpawn"),
        _tick_row(1200, None, "BotOskar", 2, bot=True, equip=4000, zone="TSpawn"),
        # Tiro em 1500: janela [1499, 1500] com menor velocidade em 1499 (12.0 vs 65.0) e AWP scoped
        _tick_row(1499, FOCUS_SID, "Focus", 3, x=0.0, y=0.0, vx=12.0, vy=0.0, yaw=0.0, scoped=True, zone="TopofMid"),
        _tick_row(1500, FOCUS_SID, "Focus", 3, x=1.0, y=0.0, vx=65.0, vy=0.0, yaw=0.0, scoped=True, zone="TopofMid"),
        _tick_row(1500, None, "BotOskar", 2, x=500.0, y=10.0, bot=True, zone="Connector"),
        # Round 2 freeze_end (conectado no início, mas desconecta em 2500)
        _tick_row(2400, FOCUS_SID, "Focus", 3, equip=2000, zone="CTSpawn"),
        _tick_row(2400, None, "BotOskar", 2, bot=True, equip=4200, zone="TSpawn"),
    ]

    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14030,
        source="faceit",
        map_name="de_mirage",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )

    payload = normalize_demo(raw)
    assert payload.meta.rounds_total == 2
    assert len(payload.rounds) == 2
    assert payload.rounds[0].eq.CT == 8250
    assert payload.rounds[0].eq.T == 4000
    assert payload.rounds[0].focus_disconnected is False
    assert payload.rounds[1].focus_disconnected is True

    # Verifica identificação de bot e flash assist
    bot_player = next(p for p in payload.players if p.bot)
    assert bot_player.sid == "bot:BotOskar"
    assert len(payload.kills) == 1
    assert payload.kills[0].vic == "bot:BotOskar"
    assert payload.kills[0].flash_ast == TEAMMATE_SID
    assert payload.kills[0].ast is None
    assert payload.kills[0].att_zone == "TopofMid"
    assert payload.kills[0].vic_zone == "Connector"

    # Verifica tiro AWP scoped com spd_min da janela [t-1, t]
    assert len(payload.shots) == 1
    shot = payload.shots[0]
    assert shot.wpn == "awp"
    assert shot.scoped is True
    assert shot.spd_max_wpn == 100.0
    assert shot.spd_min == 12.0
    assert shot.enemy_in_fov is True
    assert shot.hit is True

    # Verifica engajamento
    assert len(payload.engagements) == 1
    eng = payload.engagements[0]
    assert eng.opp == "bot:BotOskar"
    assert eng.first_dmg_by == "focus"
    assert eng.outcome == "win"
    assert eng.first_visible_t == 1500

    # Verifica determinismo byte-a-byte
    assert payload.model_dump_json() == normalize_demo(raw).model_dump_json()


def test_halftime_and_overtime_focus_side() -> None:
    events: list[CanonicalEvent] = []
    tick_states: list[dict] = []

    # Cria 28 rounds (24 regulamentares + 4 de overtime MR3)
    for rnd in range(1, 29):
        base = rnd * 1000
        events.extend(
            [
                CanonicalEvent(name="round_start", tick=base, data={}),
                CanonicalEvent(name="round_freeze_end", tick=base + 100, data={}),
                CanonicalEvent(name="round_end", tick=base + 500, data={"winner": 3, "reason": 8}),
            ]
        )
        # Rounds 1..12 = CT(3), 13..24 = T(2), 25..27 = T(2), 28 = CT(3)
        if rnd <= 12:
            team = 3
        elif rnd <= 24:
            team = 2
        elif rnd <= 27:
            team = 2
        else:
            team = 3
        # Simula jogador foco ausente no round 26 para testar fallback de OT também
        if rnd != 26:
            tick_states.append(_tick_row(base + 100, FOCUS_SID, "Focus", team))

    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14030,
        source="valve",
        map_name="de_inferno",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert payload.meta.rounds_total == 28
    assert payload.rounds[0].focus_side == "CT"
    assert payload.rounds[11].focus_side == "CT"
    assert payload.rounds[12].focus_side == "T"
    assert payload.rounds[23].focus_side == "T"
    assert payload.rounds[24].focus_side == "T"
    assert payload.rounds[25].focus_side == "T"
    assert payload.rounds[25].focus_disconnected is True
    assert payload.rounds[27].focus_side == "CT"


def test_utility_and_fov_geometry() -> None:
    assert is_enemy_in_fov((0.0, 0.0, 0.0), 0.0, 0.0, [(100.0, 10.0, 0.0)], fov_deg=90.0) is True
    assert is_enemy_in_fov((0.0, 0.0, 0.0), 0.0, 0.0, [(-100.0, 0.0, 0.0)], fov_deg=90.0) is False

    events = [
        CanonicalEvent(name="round_start", tick=100, data={}),
        CanonicalEvent(name="round_freeze_end", tick=200, data={}),
        CanonicalEvent(
            name="weapon_fire",
            tick=300,
            data={"user_steamid": FOCUS_SID, "weapon": "weapon_flashbang"},
        ),
        CanonicalEvent(
            name="flashbang_detonate",
            tick=380,
            data={"user_steamid": FOCUS_SID, "x": 100.0, "y": 50.0, "z": 20.0},
        ),
        CanonicalEvent(
            name="player_blind",
            tick=381,
            data={
                "attacker_steamid": FOCUS_SID,
                "user_steamid": ENEMY_SID,
                "blind_duration": 2.75,
            },
        ),
        CanonicalEvent(
            name="player_blind",
            tick=381,
            data={
                "attacker_steamid": FOCUS_SID,
                "user_steamid": TEAMMATE_SID,
                "blind_duration": 1.1,
            },
        ),
        CanonicalEvent(
            name="hegrenade_detonate",
            tick=450,
            data={"user_steamid": FOCUS_SID, "x": 120.0, "y": 50.0, "z": 10.0},
        ),
        CanonicalEvent(
            name="player_hurt",
            tick=450,
            data={
                "attacker_steamid": FOCUS_SID,
                "user_steamid": ENEMY_SID,
                "weapon": "hegrenade",
                "dmg_health": 48,
            },
        ),
        CanonicalEvent(name="round_end", tick=600, data={"winner": 3, "reason": 8}),
    ]
    tick_states = [
        _tick_row(200, FOCUS_SID, "Focus", 3),
        _tick_row(200, TEAMMATE_SID, "Mate", 3),
        _tick_row(200, ENEMY_SID, "Enemy", 2),
    ]
    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14030,
        source="other",
        map_name="de_ancient",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert len(payload.utility) == 2
    flash_u, he_u = payload.utility
    assert flash_u.type == "flash"
    assert flash_u.t == 300
    assert flash_u.det_t == 380
    assert flash_u.enemies_blind_s == 2.75
    assert flash_u.team_blind_s == 1.1
    assert he_u.type == "he"
    assert he_u.dmg == 48


def test_valve_demo_match_start_at_freeze_end_preserves_round_one() -> None:
    """Regressão de samples/demo1.dem: round_start=65, begin_new_match=66, round_announce_match_start=1761."""
    events = [
        CanonicalEvent(name="round_start", tick=65, data={"total_rounds_played": 0}),
        CanonicalEvent(name="begin_new_match", tick=66, data={"total_rounds_played": 0}),
        CanonicalEvent(name="round_announce_match_start", tick=1761, data={"total_rounds_played": 0}),
        CanonicalEvent(name="round_freeze_end", tick=1761, data={"total_rounds_played": 0}),
        CanonicalEvent(
            name="round_end",
            tick=4892,
            data={"winner": "T", "reason": "ct_killed", "total_rounds_played": 1},
        ),
        CanonicalEvent(name="round_start", tick=5340, data={"total_rounds_played": 1}),
        CanonicalEvent(name="round_freeze_end", tick=6620, data={"total_rounds_played": 1}),
        CanonicalEvent(
            name="round_end",
            tick=13396,
            data={"winner": "T", "reason": "bomb_exploded", "total_rounds_played": 2},
        ),
    ]
    tick_states = [
        _tick_row(1761, FOCUS_SID, "Focus", 3, equip=800),
        _tick_row(1761, ENEMY_SID, "Enemy", 2, equip=800),
        _tick_row(6620, FOCUS_SID, "Focus", 3, equip=1600),
        _tick_row(6620, ENEMY_SID, "Enemy", 2, equip=3200),
    ]
    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14201,
        source="valve",
        map_name="de_cache",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert payload.meta.rounds_total == 2
    assert payload.rounds[0].n == 1
    assert payload.rounds[0].start == 65
    assert payload.rounds[0].freeze_end == 1761
    assert payload.rounds[0].end == 4892
    assert payload.rounds[0].winner == "T"
    assert payload.rounds[0].reason == "ct_killed"


def test_match_start_slightly_after_freeze_end_preserves_round_one() -> None:
    events = [
        CanonicalEvent(name="round_start", tick=65, data={}),
        CanonicalEvent(name="round_freeze_end", tick=1761, data={}),
        CanonicalEvent(name="round_announce_match_start", tick=1765, data={}),
        CanonicalEvent(name="round_end", tick=4892, data={"winner": "CT", "reason": "t_killed"}),
    ]
    tick_states = [
        _tick_row(1761, FOCUS_SID, "Focus", 3),
        _tick_row(1761, ENEMY_SID, "Enemy", 2),
    ]
    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14201,
        source="valve",
        map_name="de_cache",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert payload.meta.rounds_total == 1
    assert payload.rounds[0].start == 65
    assert payload.rounds[0].freeze_end == 1761
    assert payload.rounds[0].end == 4892


def test_knife_round_discarded_while_round_one_with_freeze_announce_preserved() -> None:
    events = [
        CanonicalEvent(name="round_start", tick=400, data={}),
        CanonicalEvent(name="round_freeze_end", tick=450, data={}),
        CanonicalEvent(name="round_end", tick=700, data={"winner": 3, "reason": "t_killed"}),
        CanonicalEvent(name="round_start", tick=1000, data={}),
        CanonicalEvent(name="round_freeze_end", tick=1960, data={}),
        CanonicalEvent(name="round_announce_match_start", tick=1960, data={}),
        CanonicalEvent(name="round_end", tick=4500, data={"winner": 2, "reason": "ct_killed"}),
    ]
    tick_states = [
        _tick_row(450, FOCUS_SID, "Focus", 3),
        _tick_row(1960, FOCUS_SID, "Focus", 3),
        _tick_row(1960, ENEMY_SID, "Enemy", 2),
    ]
    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14201,
        source="faceit",
        map_name="de_mirage",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert payload.meta.rounds_total == 1
    assert payload.rounds[0].start == 1000
    assert payload.rounds[0].freeze_end == 1960
    assert payload.rounds[0].end == 4500
    assert payload.rounds[0].winner == "T"


def test_nan_velocity_in_sparse_ticks_does_not_force_zero_spd_min() -> None:
    events = [
        CanonicalEvent(name="round_start", tick=100, data={}),
        CanonicalEvent(name="round_freeze_end", tick=200, data={}),
        CanonicalEvent(
            name="weapon_fire",
            tick=500,
            data={"user_steamid": FOCUS_SID, "weapon": "weapon_ak47"},
        ),
        CanonicalEvent(name="round_end", tick=900, data={"winner": 3, "reason": "t_killed"}),
    ]
    # Em ticks esparsos, t-1 pode vir com velocity_X/Y = NaN, mas X/Y permitem derivar velocidade (64 * 2.0 = 128 u/s)
    tick_states = [
        _tick_row(200, FOCUS_SID, "Focus", 3),
        _tick_row(200, ENEMY_SID, "Enemy", 2),
        {
            "tick": 498,
            "steamid": FOCUS_SID,
            "name": "Focus",
            "team_num": 3,
            "X": 10.0,
            "Y": 0.0,
            "Z": 0.0,
            "velocity_X": float("nan"),
            "velocity_Y": float("nan"),
        },
        {
            "tick": 499,
            "steamid": FOCUS_SID,
            "name": "Focus",
            "team_num": 3,
            "X": 12.0,
            "Y": 0.0,
            "Z": 0.0,
            "velocity_X": float("nan"),
            "velocity_Y": float("nan"),
        },
        _tick_row(500, FOCUS_SID, "Focus", 3, x=14.0, y=0.0, vx=160.0, vy=0.0),
    ]
    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14201,
        source="valve",
        map_name="de_cache",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert len(payload.shots) == 1
    assert payload.shots[0].spd_min == 128.0


def test_load_raw_demo_parses_synthetic_round_events_absent_from_list_game_events(
    tmp_path: Path, monkeypatch
) -> None:
    demo_file = tmp_path / "valve_sample.dem"
    demo_file.write_bytes(b"PBDEMS2_FAKE_DATA")

    class FakeDemoParser:
        def __init__(self, path: str) -> None:
            self.path = path

        def parse_header(self) -> dict:
            return {
                "map_name": "de_cache",
                "patch_version": "14201",
                "server_name": "Valve Counter-Strike 2 Server",
            }

        def list_game_events(self) -> list[str]:
            # Replica comportamento real do demoparser2: sem round_start e round_end
            return ["begin_new_match", "round_announce_match_start", "round_freeze_end"]

        def parse_event(self, event_name: str, **_kwargs) -> list[dict]:
            if event_name == "round_start":
                return [{"tick": 65, "is_warmup_period": False}]
            if event_name == "round_announce_match_start":
                return [{"tick": 1761, "is_warmup_period": False}]
            if event_name == "round_freeze_end":
                return [{"tick": 1761, "is_warmup_period": False}]
            if event_name == "round_end":
                return [{"tick": 4892, "winner": "T", "reason": "ct_killed", "is_warmup_period": False}]
            return []

        def parse_ticks(self, props: list[str], ticks: list[int] | None = None) -> list[dict]:
            return [
                {
                    "tick": 1761,
                    "steamid": FOCUS_SID,
                    "name": "Focus",
                    "team_num": 3,
                    "X": 0.0,
                    "Y": 0.0,
                    "Z": 0.0,
                    "current_equip_value": 800,
                }
            ]

    monkeypatch.setattr(demo_parser, "_import_demoparser2", lambda: FakeDemoParser)

    payload = demo_parser.parse_demo(demo_file, focus_steamid=FOCUS_SID)
    assert payload.meta.rounds_total == 1
    assert payload.meta.source == "valve"
    assert payload.meta.game_build == 14201
    assert payload.rounds[0].start == 65
    assert payload.rounds[0].freeze_end == 1761
    assert payload.rounds[0].end == 4892


def test_source2_is_connected_enum_values_and_booleans() -> None:
    events = [
        CanonicalEvent(name="round_start", tick=100, data={}),
        CanonicalEvent(name="round_freeze_end", tick=200, data={}),
        CanonicalEvent(name="round_end", tick=500, data={"winner": 3, "reason": 8}),
        CanonicalEvent(name="round_start", tick=600, data={}),
        CanonicalEvent(name="round_freeze_end", tick=700, data={}),
        CanonicalEvent(name="round_end", tick=1000, data={"winner": 2, "reason": 9}),
        CanonicalEvent(name="round_start", tick=1100, data={}),
        CanonicalEvent(name="round_freeze_end", tick=1200, data={}),
        CanonicalEvent(name="round_end", tick=1500, data={"winner": 3, "reason": 8}),
        CanonicalEvent(name="round_start", tick=1600, data={}),
        CanonicalEvent(name="round_freeze_end", tick=1700, data={}),
        CanonicalEvent(name="round_end", tick=2000, data={"winner": 2, "reason": 9}),
    ]
    tick_states = [
        # Round 1: enum Source 2 0 = PlayerConnected -> focus_disconnected False
        _tick_row(200, FOCUS_SID, "Focus", 3, connected=0),
        _tick_row(200, ENEMY_SID, "Enemy", 2, connected=0),
        # Round 2: enum Source 2 4 = PlayerDisconnected -> focus_disconnected True
        _tick_row(700, FOCUS_SID, "Focus", 3, connected=4),
        _tick_row(700, ENEMY_SID, "Enemy", 2, connected=0),
        # Round 3: booleano True -> focus_disconnected False
        _tick_row(1200, FOCUS_SID, "Focus", 3, connected=True),
        # Round 4: booleano False -> focus_disconnected True
        _tick_row(1700, FOCUS_SID, "Focus", 3, connected=False),
    ]
    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14201,
        source="valve",
        map_name="de_cache",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert [r.focus_disconnected for r in payload.rounds] == [False, True, False, True]


def test_bomb_site_resolution_from_numeric_entity_id_and_zones() -> None:
    events = [
        # Round 1: site=337 + user_last_place_name="BombsiteA" -> "A"
        CanonicalEvent(name="round_start", tick=100, data={}),
        CanonicalEvent(name="round_freeze_end", tick=200, data={}),
        CanonicalEvent(
            name="bomb_planted",
            tick=400,
            data={"user_steamid": ENEMY_SID, "site": 337, "user_last_place_name": "BombsiteA"},
        ),
        CanonicalEvent(name="round_end", tick=500, data={"winner": 2, "reason": 1}),
        # Round 2: site=336 + last_place_name="BombsiteB" apenas no snapshot de tick -> "B"
        CanonicalEvent(name="round_start", tick=600, data={}),
        CanonicalEvent(name="round_freeze_end", tick=700, data={}),
        CanonicalEvent(
            name="bomb_planted",
            tick=900,
            data={"user_steamid": ENEMY_SID, "site": 336},
        ),
        CanonicalEvent(name="round_end", tick=1000, data={"winner": 2, "reason": 1}),
        # Round 3: site=337 reaproveitado via mapa da partida mesmo com zona genérica "Mid" -> "A"
        CanonicalEvent(name="round_start", tick=1100, data={}),
        CanonicalEvent(name="round_freeze_end", tick=1200, data={}),
        CanonicalEvent(
            name="bomb_planted",
            tick=1400,
            data={"user_steamid": ENEMY_SID, "site": 337, "user_last_place_name": "Mid"},
        ),
        CanonicalEvent(name="round_end", tick=1500, data={"winner": 2, "reason": 1}),
        # Round 4: site=999 desconhecido + zona "Banana" -> fallback seguro None (sem falso positivo "A")
        CanonicalEvent(name="round_start", tick=1600, data={}),
        CanonicalEvent(name="round_freeze_end", tick=1700, data={}),
        CanonicalEvent(
            name="bomb_planted",
            tick=1900,
            data={"user_steamid": ENEMY_SID, "site": 999, "user_last_place_name": "Banana"},
        ),
        CanonicalEvent(name="round_end", tick=2000, data={"winner": 2, "reason": 1}),
    ]
    tick_states = [
        _tick_row(200, FOCUS_SID, "Focus", 3, connected=0),
        _tick_row(200, ENEMY_SID, "Enemy", 2, connected=0),
        _tick_row(700, FOCUS_SID, "Focus", 3, connected=0),
        _tick_row(900, ENEMY_SID, "Enemy", 2, zone="BombsiteB"),
        _tick_row(1200, FOCUS_SID, "Focus", 3, connected=0),
        _tick_row(1700, FOCUS_SID, "Focus", 3, connected=0),
    ]
    raw = RawDemoData(
        demo_sha256=SHA_ZERO,
        parser_version="0.42.2",
        game_build=14201,
        source="valve",
        map_name="de_cache",
        tickrate=64,
        focus_steamid=FOCUS_SID,
        events=events,
        tick_states=tick_states,
    )
    payload = normalize_demo(raw)
    assert [r.bomb.site for r in payload.rounds] == ["A", "B", "A", None]
    assert [r.bomb.plant_tick for r in payload.rounds] == [400, 900, 1400, 1900]
