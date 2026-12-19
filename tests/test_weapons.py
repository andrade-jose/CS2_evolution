import math

from cs2_agent.weapons import (
    compute_horizontal_speed,
    compute_min_speed_window,
    get_weapon_max_speed,
    is_firearm,
    normalize_weapon_name,
)


def test_weapon_name_normalization() -> None:
    assert normalize_weapon_name("weapon_ak47") == "ak47"
    assert normalize_weapon_name("AK-47") == "ak47"
    assert normalize_weapon_name("weapon_m4a1_silencer_off") == "m4a1_silencer"
    assert normalize_weapon_name("m4a4") == "m4a1"
    assert normalize_weapon_name("weapon_usp_silencer") == "usp_silencer"
    assert normalize_weapon_name("sg556") == "sg553"
    assert normalize_weapon_name("knife_karambit") == "knife"


def test_scoped_weapon_max_speeds() -> None:
    assert get_weapon_max_speed("awp", scoped=False) == 200.0
    assert get_weapon_max_speed("awp", scoped=True) == 100.0

    assert get_weapon_max_speed("ssg08", scoped=False) == 230.0
    assert get_weapon_max_speed("ssg08", scoped=True) == 230.0

    assert get_weapon_max_speed("aug", scoped=False) == 220.0
    assert get_weapon_max_speed("aug", scoped=True) == 150.0

    assert get_weapon_max_speed("sg553", scoped=False) == 210.0
    assert get_weapon_max_speed("sg553", scoped=True) == 150.0

    assert get_weapon_max_speed("scar20", scoped=True) == 120.0
    assert get_weapon_max_speed("g3sg1", scoped=True) == 120.0
    assert get_weapon_max_speed("ak47", scoped=True) == 215.0


def test_firearm_filtering_and_speed_window() -> None:
    assert is_firearm("weapon_ak47") is True
    assert is_firearm("weapon_knife_t") is False
    assert is_firearm("smokegrenade") is False
    assert is_firearm("c4") is False

    assert math.isclose(compute_horizontal_speed(3.0, 4.0), 5.0)
    assert compute_min_speed_window(80.5, 110.2) == 80.5
    assert compute_min_speed_window(120.0, 12.349) == 12.35
    assert compute_min_speed_window(None, 45.678) == 45.68
