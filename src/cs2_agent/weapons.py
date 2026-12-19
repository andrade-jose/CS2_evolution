"""Tabela de armas do CS2, normalização de nomes e cálculo de velocidade."""

from __future__ import annotations

import math

WEAPON_ALIASES: dict[str, str] = {
    "ak-47": "ak47",
    "ak_47": "ak47",
    "m4a1-s": "m4a1_silencer",
    "m4a1s": "m4a1_silencer",
    "m4a1_s": "m4a1_silencer",
    "m4a1_silencer_off": "m4a1_silencer",
    "m4a4": "m4a1",
    "usp-s": "usp_silencer",
    "usps": "usp_silencer",
    "usp_s": "usp_silencer",
    "usp_silencer_off": "usp_silencer",
    "p2000": "hkp2000",
    "sg556": "sg553",
    "sg-553": "sg553",
    "sg_553": "sg553",
    "ssg-08": "ssg08",
    "ssg_08": "ssg08",
    "scout": "ssg08",
    "galil": "galilar",
    "galil_ar": "galilar",
    "scar-20": "scar20",
    "scar_20": "scar20",
    "cz75": "cz75a",
    "cz75-auto": "cz75a",
    "dual_berettas": "elite",
    "five-seven": "fiveseven",
    "five_seven": "fiveseven",
    "tec-9": "tec9",
    "tec_9": "tec9",
    "desert_eagle": "deagle",
    "mp5-sd": "mp5sd",
    "mp5_sd": "mp5sd",
    "ump-45": "ump45",
    "ump_45": "ump45",
    "pp-bizon": "bizon",
    "mag-7": "mag7",
    "mag_7": "mag7",
    "sawed-off": "sawedoff",
    "sawed_off": "sawedoff",
    "zeus": "taser",
    "zeus_x27": "taser",
    "he_grenade": "hegrenade",
    "flash": "flashbang",
    "smoke": "smokegrenade",
    "incendiary": "incgrenade",
    "molotov_projectile": "molotov",
    "inferno": "molotov",
    "knife_t": "knife",
    "knife_ct": "knife",
    "knife_default_ct": "knife",
    "knife_default_t": "knife",
    "bayonet": "knife",
}

WEAPON_MAX_SPEED_UNSCOPED: dict[str, float] = {
    # Snipers
    "awp": 200.0,
    "ssg08": 230.0,
    "scar20": 215.0,
    "g3sg1": 215.0,
    # Rifles
    "ak47": 215.0,
    "m4a1": 225.0,
    "m4a1_silencer": 225.0,
    "aug": 220.0,
    "sg553": 210.0,
    "famas": 220.0,
    "galilar": 215.0,
    # Pistolas
    "glock": 240.0,
    "usp_silencer": 240.0,
    "hkp2000": 240.0,
    "p250": 240.0,
    "fiveseven": 240.0,
    "tec9": 240.0,
    "cz75a": 240.0,
    "elite": 240.0,
    "deagle": 230.0,
    "revolver": 220.0,
    # SMGs
    "mp9": 240.0,
    "mac10": 240.0,
    "bizon": 240.0,
    "mp5sd": 235.0,
    "ump45": 230.0,
    "p90": 230.0,
    "mp7": 220.0,
    # Escopetas e LMGs
    "mag7": 225.0,
    "nova": 220.0,
    "xm1014": 215.0,
    "sawedoff": 210.0,
    "m249": 195.0,
    "negev": 150.0,
    # Equipamentos / utilitárias / faca
    "taser": 240.0,
    "knife": 250.0,
    "c4": 250.0,
    "hegrenade": 245.0,
    "flashbang": 245.0,
    "smokegrenade": 245.0,
    "molotov": 245.0,
    "incgrenade": 245.0,
    "decoy": 245.0,
}

WEAPON_MAX_SPEED_SCOPED: dict[str, float] = {
    "awp": 100.0,
    "ssg08": 230.0,
    "aug": 150.0,
    "sg553": 150.0,
    "scar20": 120.0,
    "g3sg1": 120.0,
}

SCOPED_WEAPONS: frozenset[str] = frozenset(WEAPON_MAX_SPEED_SCOPED)

NON_FIREARM_WEAPONS: frozenset[str] = frozenset(
    {
        "knife",
        "c4",
        "hegrenade",
        "flashbang",
        "smokegrenade",
        "molotov",
        "incgrenade",
        "decoy",
        "world",
        "worldspawn",
    }
)

DEFAULT_WEAPON_MAX_SPEED = 250.0


def normalize_weapon_name(raw: str | None) -> str:
    """Normaliza o identificador da arma para o padrão canônico do contrato."""
    if not raw:
        return "unknown"
    cleaned = raw.strip().lower().replace(" ", "_")
    if cleaned.startswith("weapon_"):
        cleaned = cleaned[len("weapon_") :]
    if cleaned.startswith("knife_") or cleaned == "bayonet":
        return "knife"
    return WEAPON_ALIASES.get(cleaned, cleaned)


def get_weapon_max_speed(weapon: str, *, scoped: bool = False) -> float:
    """Retorna a velocidade máxima da arma (u/s), considerando estado scoped."""
    canonical = normalize_weapon_name(weapon)
    if scoped and canonical in WEAPON_MAX_SPEED_SCOPED:
        return WEAPON_MAX_SPEED_SCOPED[canonical]
    return WEAPON_MAX_SPEED_UNSCOPED.get(canonical, DEFAULT_WEAPON_MAX_SPEED)


def is_firearm(weapon: str) -> bool:
    """Indica se a arma normalizada deve ser contabilizada em shots."""
    canonical = normalize_weapon_name(weapon)
    return canonical != "unknown" and canonical not in NON_FIREARM_WEAPONS


def compute_horizontal_speed(vx: float, vy: float) -> float:
    """Calcula a velocidade horizontal 2D (u/s) a partir dos componentes X e Y."""
    return math.hypot(float(vx), float(vy))


def compute_min_speed_window(speed_t_minus_1: float | None, speed_t: float) -> float:
    """Retorna a velocidade mínima na janela [t-1, t] para mitigar sub-tick."""
    if speed_t_minus_1 is None:
        return round(float(speed_t), 2)
    return round(min(float(speed_t_minus_1), float(speed_t)), 2)
