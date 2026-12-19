"""Contrato JSON estrito (Camada L1) do payload de observações do CS2."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION = "1.0.0"

Side = Literal["CT", "T"]
SourceType = Literal["valve", "faceit", "other"]
Vec3 = tuple[float, float, float]

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class StrictModel(BaseModel):
    """Base Pydantic com rejeição estrita de campos desconhecidos."""

    model_config = ConfigDict(extra="forbid")


class ParserInfo(StrictModel):
    """Identificação e versão do parser usado na extração."""

    name: str = "demoparser2"
    version: str = Field(min_length=1)


class MatchMeta(StrictModel):
    """Metadados gerais e de integridade da partida analisada."""

    demo_sha256: str
    parser: ParserInfo
    game_build: int = Field(ge=0)
    source: SourceType
    map: str = Field(min_length=1)
    tickrate: int = Field(gt=0)
    focus_steamid: str = Field(min_length=1)
    rounds_total: int = Field(ge=0)

    @field_validator("demo_sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        if not _SHA256_RE.fullmatch(value):
            raise ValueError("demo_sha256 deve conter exatamente 64 caracteres hexadecimais minúsculos")
        return value


class PlayerInfo(StrictModel):
    """Identidade e metadados iniciais de cada jogador da partida."""

    sid: str = Field(min_length=1)
    name: str
    start_side: Side
    bot: bool


class TeamIntMap(StrictModel):
    """Mapa inteiro por lado (CT e T)."""

    CT: int = Field(ge=0)
    T: int = Field(ge=0)


class BombInfo(StrictModel):
    """Estado de plant da bomba em um round."""

    plant_tick: int | None = Field(default=None, ge=0)
    site: Literal["A", "B"] | None = None


class RoundInfo(StrictModel):
    """Resumo normalizado de um round válido da partida."""

    n: int = Field(ge=1)
    start: int = Field(ge=0)
    freeze_end: int = Field(ge=0)
    end: int = Field(ge=0)
    winner: Side
    reason: str = Field(min_length=1)
    eq: TeamIntMap
    bomb: BombInfo
    focus_side: Side
    focus_disconnected: bool

    @model_validator(mode="after")
    def _validate_ticks(self) -> "RoundInfo":
        if not (self.start <= self.freeze_end <= self.end):
            raise ValueError(
                f"Round {self.n}: ordem de ticks inválida (start={self.start}, freeze_end={self.freeze_end}, end={self.end})"
            )
        if self.bomb.plant_tick is not None and self.bomb.plant_tick < self.freeze_end:
            raise ValueError(
                f"Round {self.n}: bomb.plant_tick ({self.bomb.plant_tick}) anterior a freeze_end ({self.freeze_end})"
            )
        return self


class KillEvent(StrictModel):
    """Evento canônico de abate com contexto imediato e zonas."""

    t: int = Field(ge=0)
    r: int = Field(ge=1)
    att: str | None = None
    vic: str = Field(min_length=1)
    ast: str | None = None
    flash_ast: str | None = None
    wpn: str = Field(min_length=1)
    hs: bool
    pen: int = Field(ge=0)
    smoke: bool
    att_blind: bool
    alive: TeamIntMap
    att_pos: Vec3 | None = None
    vic_pos: Vec3
    att_zone: str | None = None
    vic_zone: str


class EngagementEvent(StrictModel):
    """Engajamento do jogador foco contra um oponente em um round."""

    r: int = Field(ge=1)
    opp: str = Field(min_length=1)
    first_visible_t: int | None = Field(default=None, ge=0)
    first_dmg_t: int = Field(ge=0)
    first_dmg_by: Literal["focus", "opp"]
    outcome: Literal["win", "loss", "disengage"]
    zone: str

    @model_validator(mode="after")
    def _validate_visibility_order(self) -> "EngagementEvent":
        if self.first_visible_t is not None and self.first_visible_t > self.first_dmg_t:
            raise ValueError(
                f"Engajamento r={self.r} opp={self.opp}: first_visible_t ({self.first_visible_t}) > first_dmg_t ({self.first_dmg_t})"
            )
        return self


class ShotEvent(StrictModel):
    """Disparo de arma de fogo do jogador foco com velocidade e visibilidade."""

    t: int = Field(ge=0)
    r: int = Field(ge=1)
    wpn: str = Field(min_length=1)
    spd_min: float = Field(ge=0.0)
    spd_max_wpn: float = Field(gt=0.0)
    duck: bool
    air: bool
    scoped: bool
    enemy_in_fov: bool
    hit: bool


class UtilityEvent(StrictModel):
    """Uso e impacto de utilitária no round."""

    t: int = Field(ge=0)
    r: int = Field(ge=1)
    by: str = Field(min_length=1)
    type: Literal["flash", "smoke", "he", "molotov"]
    det_t: int = Field(ge=0)
    det_pos: Vec3
    enemies_blind_s: float = Field(ge=0.0)
    team_blind_s: float = Field(ge=0.0)
    dmg: int = Field(ge=0)

    @model_validator(mode="after")
    def _validate_detonation_tick(self) -> "UtilityEvent":
        if self.det_t < self.t:
            raise ValueError(f"Utilitária r={self.r}: det_t ({self.det_t}) < t ({self.t})")
        return self


class MatchPayload(StrictModel):
    """Contrato raiz enviado do cliente local para as camadas posteriores."""

    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    meta: MatchMeta
    players: list[PlayerInfo]
    rounds: list[RoundInfo]
    kills: list[KillEvent]
    engagements: list[EngagementEvent]
    shots: list[ShotEvent]
    utility: list[UtilityEvent]

    @model_validator(mode="after")
    def _validate_invariants(self) -> "MatchPayload":
        if self.meta.rounds_total != len(self.rounds):
            raise ValueError(
                f"meta.rounds_total ({self.meta.rounds_total}) diverge da quantidade de rounds ({len(self.rounds)})"
            )

        # Rounds 1..N e ticks não-decrescentes entre rounds
        valid_rounds: set[int] = set()
        prev_end = -1
        for idx, rnd in enumerate(self.rounds, start=1):
            if rnd.n != idx:
                raise ValueError(f"Numeração de rounds não sequencial: esperado {idx}, obtido {rnd.n}")
            if rnd.start < prev_end:
                raise ValueError(
                    f"Round {rnd.n}: start ({rnd.start}) menor que end do round anterior ({prev_end})"
                )
            prev_end = rnd.end
            valid_rounds.add(rnd.n)

        # Unicidade de SteamIDs e presença do focus_steamid quando há jogadores
        if self.players:
            seen_sids: set[str] = set()
            for player in self.players:
                if player.sid in seen_sids:
                    raise ValueError(f"Jogador duplicado em players: {player.sid}")
                seen_sids.add(player.sid)
            if self.meta.focus_steamid not in seen_sids:
                raise ValueError(
                    f"meta.focus_steamid ({self.meta.focus_steamid}) não encontrado na lista de players"
                )

        # Ticks monotônicos e referências de round válidas
        _assert_monotonic_events(self.kills, valid_rounds, "kills", tick_attr="t")
        _assert_monotonic_events(self.shots, valid_rounds, "shots", tick_attr="t")
        _assert_monotonic_events(self.utility, valid_rounds, "utility", tick_attr="t")
        _assert_monotonic_events(self.engagements, valid_rounds, "engagements", tick_attr="first_dmg_t")

        # Máximo de 10 mortes por round e contagem de vivos coerente com as mortes
        kills_by_round: dict[int, list[KillEvent]] = {}
        for kill in self.kills:
            kills_by_round.setdefault(kill.r, []).append(kill)

        for rnd_n, rnd_kills in kills_by_round.items():
            if len(rnd_kills) > 10:
                raise ValueError(f"Round {rnd_n}: {len(rnd_kills)} mortes excede o limite de 10 por round")

            prev_kill: KillEvent | None = None
            for kill in rnd_kills:
                if kill.alive.CT > 5 or kill.alive.T > 5:
                    raise ValueError(
                        f"Round {rnd_n} tick {kill.t}: contagem alive excede 5 por lado ({kill.alive})"
                    )
                if kill.alive.CT + kill.alive.T < 1:
                    raise ValueError(
                        f"Round {rnd_n} tick {kill.t}: pelo menos 1 jogador vivo esperado no momento da morte"
                    )
                if prev_kill is not None:
                    if kill.alive.CT > prev_kill.alive.CT or kill.alive.T > prev_kill.alive.T:
                        raise ValueError(
                            f"Round {rnd_n} tick {kill.t}: alive aumentou após morte anterior"
                        )
                    prev_total = prev_kill.alive.CT + prev_kill.alive.T
                    curr_total = kill.alive.CT + kill.alive.T
                    if curr_total >= prev_total:
                        raise ValueError(
                            f"Round {rnd_n} tick {kill.t}: total de vivos ({curr_total}) não diminuiu após morte anterior ({prev_total})"
                        )
                prev_kill = kill

        return self


def _assert_monotonic_events(
    events: list[Any],
    valid_rounds: set[int],
    label: str,
    *,
    tick_attr: str,
) -> None:
    prev_round = 0
    prev_tick = -1
    for item in events:
        rnd = item.r
        tick = getattr(item, tick_attr)
        if rnd not in valid_rounds:
            raise ValueError(f"{label}: referência para round inexistente r={rnd}")
        if rnd < prev_round:
            raise ValueError(f"{label}: rounds fora de ordem ({rnd} < {prev_round})")
        if tick < prev_tick:
            raise ValueError(f"{label}: ticks não monotônicos ({tick} < {prev_tick})")
        prev_round = rnd
        prev_tick = tick


def export_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (com additionalProperties: false) do MatchPayload."""
    return MatchPayload.model_json_schema()
