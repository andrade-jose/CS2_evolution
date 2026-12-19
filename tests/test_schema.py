import pytest
from pydantic import ValidationError

from cs2_agent.schema import (
    BombInfo,
    EngagementEvent,
    KillEvent,
    MatchMeta,
    MatchPayload,
    ParserInfo,
    PlayerInfo,
    RoundInfo,
    SCHEMA_VERSION,
    ShotEvent,
    TeamIntMap,
    UtilityEvent,
    export_json_schema,
)

SAMPLE_SHA = "a" * 64


def _base_payload_dict() -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "meta": {
            "demo_sha256": SAMPLE_SHA,
            "parser": {"name": "demoparser2", "version": "0.42.2"},
            "game_build": 14030,
            "source": "valve",
            "map": "de_mirage",
            "tickrate": 64,
            "focus_steamid": "76561198000000001",
            "rounds_total": 1,
        },
        "players": [
            {
                "sid": "76561198000000001",
                "name": "FocusPlayer",
                "start_side": "CT",
                "bot": False,
            },
            {
                "sid": "76561198000000002",
                "name": "EnemyOne",
                "start_side": "T",
                "bot": False,
            },
        ],
        "rounds": [
            {
                "n": 1,
                "start": 1000,
                "freeze_end": 1640,
                "end": 5000,
                "winner": "CT",
                "reason": "terrorists_eliminated",
                "eq": {"CT": 4200, "T": 4000},
                "bomb": {"plant_tick": None, "site": None},
                "focus_side": "CT",
                "focus_disconnected": False,
            }
        ],
        "kills": [
            {
                "t": 2500,
                "r": 1,
                "att": "76561198000000001",
                "vic": "76561198000000002",
                "ast": None,
                "flash_ast": None,
                "wpn": "ak47",
                "hs": True,
                "pen": 0,
                "smoke": False,
                "att_blind": False,
                "alive": {"CT": 5, "T": 5},
                "att_pos": [10.0, 20.0, 30.0],
                "vic_pos": [100.0, 20.0, 30.0],
                "att_zone": "TopofMid",
                "vic_zone": "Connector",
            }
        ],
        "engagements": [
            {
                "r": 1,
                "opp": "76561198000000002",
                "first_visible_t": 2480,
                "first_dmg_t": 2500,
                "first_dmg_by": "focus",
                "outcome": "win",
                "zone": "TopofMid",
            }
        ],
        "shots": [
            {
                "t": 2500,
                "r": 1,
                "wpn": "ak47",
                "spd_min": 12.3,
                "spd_max_wpn": 215.0,
                "duck": False,
                "air": False,
                "scoped": False,
                "enemy_in_fov": True,
                "hit": True,
            }
        ],
        "utility": [
            {
                "t": 2000,
                "r": 1,
                "by": "76561198000000001",
                "type": "flash",
                "det_t": 2090,
                "det_pos": [50.0, 50.0, 60.0],
                "enemies_blind_s": 2.4,
                "team_blind_s": 0.0,
                "dmg": 0,
            }
        ],
    }


def test_valid_payload_and_schema_export() -> None:
    payload = MatchPayload.model_validate(_base_payload_dict())
    assert payload.schema_version == "1.0.0"

    json_schema = export_json_schema()
    assert json_schema["additionalProperties"] is False
    for def_schema in json_schema.get("$defs", {}).values():
        if def_schema.get("type") == "object":
            assert def_schema.get("additionalProperties") is False


def test_extra_forbid_on_root_and_nested() -> None:
    data_root = _base_payload_dict()
    data_root["unexpected_field"] = 123
    with pytest.raises(ValidationError):
        MatchPayload.model_validate(data_root)

    data_nested = _base_payload_dict()
    data_nested["shots"][0]["extra_shot_prop"] = True
    with pytest.raises(ValidationError):
        MatchPayload.model_validate(data_nested)


def test_rejects_non_monotonic_ticks() -> None:
    data = _base_payload_dict()
    data["shots"].append(
        {
            "t": 2400,
            "r": 1,
            "wpn": "ak47",
            "spd_min": 0.0,
            "spd_max_wpn": 215.0,
            "duck": False,
            "air": False,
            "scoped": False,
            "enemy_in_fov": True,
            "hit": False,
        }
    )
    with pytest.raises(ValidationError, match="monotônicos"):
        MatchPayload.model_validate(data)


def test_rejects_more_than_ten_kills_per_round() -> None:
    data = _base_payload_dict()
    kills = []
    for i in range(11):
        kills.append(
            {
                "t": 2000 + i * 10,
                "r": 1,
                "att": "76561198000000001",
                "vic": "76561198000000002",
                "ast": None,
                "flash_ast": None,
                "wpn": "ak47",
                "hs": False,
                "pen": 0,
                "smoke": False,
                "att_blind": False,
                "alive": {"CT": 5, "T": max(1, 5 - (i % 5))},
                "att_pos": [0.0, 0.0, 0.0],
                "vic_pos": [1.0, 1.0, 0.0],
                "att_zone": "Mid",
                "vic_zone": "Mid",
            }
        )
    data["kills"] = kills
    with pytest.raises(ValidationError, match="limite de 10"):
        MatchPayload.model_validate(data)


def test_rejects_incoherent_alive_counts() -> None:
    data = _base_payload_dict()
    data["kills"].append(
        {
            "t": 2600,
            "r": 1,
            "att": "76561198000000001",
            "vic": "76561198000000002",
            "ast": None,
            "flash_ast": None,
            "wpn": "ak47",
            "hs": False,
            "pen": 0,
            "smoke": False,
            "att_blind": False,
            # Total não diminuiu em relação à morte anterior (CT=5, T=5)
            "alive": {"CT": 5, "T": 5},
            "att_pos": [0.0, 0.0, 0.0],
            "vic_pos": [1.0, 1.0, 0.0],
            "att_zone": "Mid",
            "vic_zone": "Mid",
        }
    )
    with pytest.raises(ValidationError, match="não diminuiu"):
        MatchPayload.model_validate(data)


def test_rejects_mismatched_rounds_total_and_missing_focus() -> None:
    data = _base_payload_dict()
    data["meta"]["rounds_total"] = 2
    with pytest.raises(ValidationError, match="rounds_total"):
        MatchPayload.model_validate(data)

    data_focus = _base_payload_dict()
    data_focus["meta"]["focus_steamid"] = "76561198999999999"
    with pytest.raises(ValidationError, match="focus_steamid"):
        MatchPayload.model_validate(data_focus)
