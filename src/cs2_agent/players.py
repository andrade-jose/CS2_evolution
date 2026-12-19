"""Listagem, validação e resolução determinística de jogadores (nickname/alias -> steamid64)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Callable, Mapping, Sequence, TextIO

from pydantic import Field

from cs2_agent.context import build_match_context
from cs2_agent.normalizer import normalize_steamid
from cs2_agent.schema import MatchPayload, Side, StrictModel

ALIASES_ENV_VAR = "CS2_AGENT_ALIASES"


class PlayerRosterEntry(StrictModel):
    """Resumo de um jogador detectado na partida/demo para seleção e validação."""

    steamid64: str = Field(min_length=1)
    name: str
    start_side: Side | None = None
    bot: bool = False
    kills: int = Field(default=0, ge=0)
    deaths: int = Field(default=0, ge=0)
    assists: int = Field(default=0, ge=0)
    rounds_participated: int = Field(default=0, ge=0)
    is_focus: bool = False


class PlayerResolutionError(ValueError):
    """Erro legível quando a resolução de jogador falha, anexando a lista da demo."""

    def __init__(
        self,
        reason: str,
        available_players: Sequence[PlayerRosterEntry] = (),
    ) -> None:
        self.reason = reason
        self.available_players = list(available_players)
        if self.available_players:
            msg = f"{reason}\n\n{format_players_table(self.available_players)}"
        else:
            msg = reason
        super().__init__(msg)


def sort_player_roster(players: Sequence[PlayerRosterEntry]) -> list[PlayerRosterEntry]:
    """Ordena deterministicamente os jogadores por tipo, lado inicial, nick e SteamID64."""
    return sorted(
        players,
        key=lambda p: (
            p.bot,
            0 if p.start_side == "CT" else (1 if p.start_side == "T" else 2),
            p.name.casefold(),
            p.steamid64,
        ),
    )


def format_players_table(
    players: Sequence[PlayerRosterEntry],
    *,
    numbered: bool = False,
    title: str = "Jogadores disponíveis na demo:",
) -> str:
    """Formata a lista de jogadores com SteamID64, lado, K/D/A e rounds participados."""
    roster = sort_player_roster(players)
    if not roster:
        return f"{title}\n  (nenhum jogador encontrado)"

    nick_width = max(12, min(28, max(len(p.name) for p in roster)))
    prefix = f"{'#':>3} " if numbered else ""
    header = (
        f"{prefix}{'Nick':<{nick_width}}  {'SteamID64':<17}  {'Lado':<4}  "
        f"{'K/D/A':>10}  {'Rnds':>4}"
    )
    lines: list[str] = [title, header, "-" * len(header)]

    for idx, p in enumerate(roster, start=1):
        nick_disp = p.name if len(p.name) <= nick_width else p.name[: nick_width - 3] + "..."
        side_disp = p.start_side or "-"
        kda_disp = f"{p.kills}/{p.deaths}/{p.assists}"
        tags: list[str] = []
        if p.bot:
            tags.append("BOT")
        if p.is_focus:
            tags.append("FOCO")
        tag_str = f" [{' | '.join(tags)}]" if tags else ""
        idx_prefix = f"{idx:>3} " if numbered else ""
        lines.append(
            f"{idx_prefix}{nick_disp:<{nick_width}}  {p.steamid64:<17}  {side_disp:<4}  "
            f"{kda_disp:>10}  {p.rounds_participated:>4}{tag_str}"
        )

    return "\n".join(lines)


def extract_players_from_payload(payload: MatchPayload) -> list[PlayerRosterEntry]:
    """Extrai jogadores do MatchPayload (1.0.0) com K/D/A e rounds participados."""
    focus_sid = payload.meta.focus_steamid
    total_rounds = len(payload.rounds)
    ctx = build_match_context(payload)
    focus_valid_rounds = sum(1 for rnd_ctx in ctx.rounds.values() if rnd_ctx.is_valid)

    stats: dict[str, dict[str, int]] = {
        p.sid: {"k": 0, "d": 0, "a": 0} for p in payload.players
    }
    for kill in payload.kills:
        if kill.att and kill.att in stats:
            stats[kill.att]["k"] += 1
        if kill.vic in stats:
            stats[kill.vic]["d"] += 1
        if kill.ast and kill.ast in stats:
            stats[kill.ast]["a"] += 1
        if kill.flash_ast and kill.flash_ast in stats and kill.flash_ast != kill.ast:
            stats[kill.flash_ast]["a"] += 1

    entries: list[PlayerRosterEntry] = []
    for p in payload.players:
        row = stats[p.sid]
        is_focus = p.sid == focus_sid
        rounds_part = focus_valid_rounds if is_focus else total_rounds
        entries.append(
            PlayerRosterEntry(
                steamid64=p.sid,
                name=(p.name or "").strip() or p.sid,
                start_side=p.start_side,
                bot=p.bot,
                kills=row["k"],
                deaths=row["d"],
                assists=row["a"],
                rounds_participated=rounds_part,
                is_focus=is_focus,
            )
        )

    return sort_player_roster(entries)


def load_player_aliases(
    aliases_path: str | Path | None = None,
    *,
    env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Carrega mapa JSON local opcional (nick/alias -> steamid64) sem banco de dados."""
    target: Path | None = None
    if aliases_path is not None:
        target = Path(aliases_path)
    else:
        source_env = os.environ if env is None else env
        env_val = (source_env.get(ALIASES_ENV_VAR) or "").strip()
        if env_val:
            target = Path(env_val)

    if target is None:
        return {}
    if not target.is_file():
        raise ValueError(f"Arquivo de aliases não encontrado: {target}")

    try:
        raw_obj = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Arquivo de aliases inválido ({target}): {exc}") from exc

    if not isinstance(raw_obj, dict):
        raise ValueError(
            f"Arquivo de aliases ({target}) deve conter um objeto JSON {{'nick': 'steamid64'}}."
        )

    normalized: dict[str, str] = {}
    for raw_key, raw_val in raw_obj.items():
        if not isinstance(raw_key, str) or not raw_key.strip():
            raise ValueError(f"Chave de alias inválida em {target}: {raw_key!r}")
        if not isinstance(raw_val, str) or not raw_val.strip():
            raise ValueError(
                f"SteamID64 inválido para alias '{raw_key}' em {target}: {raw_val!r}"
            )
        norm_sid, _ = normalize_steamid(raw_val.strip())
        if norm_sid is None:
            raise ValueError(
                f"SteamID64 inválido para alias '{raw_key}' em {target}: {raw_val!r}"
            )
        normalized[raw_key.strip().casefold()] = norm_sid

    return normalized


def _prompt_player_selection(
    candidates: Sequence[PlayerRosterEntry],
    *,
    title: str,
    input_fn: Callable[[str], str] | None = None,
    output_stream: TextIO | None = None,
) -> PlayerRosterEntry:
    ordered = sort_player_roster(candidates)
    out = sys.stderr if output_stream is None else output_stream
    reader = input if input_fn is None else input_fn

    out.write(format_players_table(ordered, numbered=True, title=title) + "\n")
    out.flush()

    max_attempts = 3
    for attempt in range(max_attempts):
        try:
            raw_choice = reader(f"Escolha o número do jogador [1-{len(ordered)}] (ou 'q' para cancelar): ")
        except EOFError as exc:
            raise PlayerResolutionError(
                "Seleção interativa cancelada (EOF recebido).", ordered
            ) from exc

        cleaned = raw_choice.strip()
        if cleaned.lower() in {"q", "quit", "sair", "cancel"}:
            raise PlayerResolutionError("Seleção de jogador cancelada pelo usuário.", ordered)
        if cleaned.isdigit():
            idx = int(cleaned)
            if 1 <= idx <= len(ordered):
                return ordered[idx - 1]
        if attempt < max_attempts - 1:
            out.write(f"Opção inválida '{cleaned}'. Informe um número de 1 a {len(ordered)}.\n")
            out.flush()

    raise PlayerResolutionError(
        "Número máximo de tentativas inválidas excedido na seleção interativa.",
        ordered,
    )


def _resolve_by_focus_sid(
    roster: Sequence[PlayerRosterEntry],
    focus_steamid: str,
) -> PlayerRosterEntry:
    norm_sid, _ = normalize_steamid(focus_steamid.strip())
    if norm_sid is None:
        raise PlayerResolutionError(
            f"SteamID64 inválido: '{focus_steamid}'.",
            roster,
        )
    for player in roster:
        if player.steamid64 == norm_sid:
            return player
    raise PlayerResolutionError(
        f"SteamID64 '{norm_sid}' não encontrado na demo.",
        roster,
    )


def _resolve_by_query(
    roster: Sequence[PlayerRosterEntry],
    query: str,
    *,
    aliases: Mapping[str, str],
    interactive: bool,
    input_fn: Callable[[str], str] | None,
    output_stream: TextIO | None,
) -> PlayerRosterEntry:
    raw = query.strip()
    if not raw:
        raise PlayerResolutionError("O identificador do jogador (--player) está vazio.", roster)

    alias_sid = aliases.get(raw.casefold())
    if alias_sid is not None:
        for player in roster:
            if player.steamid64 == alias_sid:
                return player
        raise PlayerResolutionError(
            f"Alias '{raw}' aponta para SteamID64 '{alias_sid}', que não foi encontrado nesta demo.",
            roster,
        )

    norm_sid, _ = normalize_steamid(raw)
    if norm_sid is not None:
        for player in roster:
            if player.steamid64 == norm_sid:
                return player

    # Evita casar um SteamID64 ausente por substring contra nicks numéricos.
    if raw.isdigit() and len(raw) >= 15:
        raise PlayerResolutionError(
            f"SteamID64 '{raw}' não encontrado na demo.",
            roster,
        )

    folded = raw.casefold()
    exact_matches = [p for p in roster if p.name.strip().casefold() == folded]
    if len(exact_matches) == 1:
        return exact_matches[0]

    candidates: list[PlayerRosterEntry]
    if len(exact_matches) > 1:
        candidates = exact_matches
    else:
        partial_matches = [p for p in roster if folded in p.name.casefold()]
        if len(partial_matches) == 1:
            return partial_matches[0]
        if not partial_matches:
            raise PlayerResolutionError(
                f"Nenhum jogador encontrado na demo para '{raw}'.",
                roster,
            )
        candidates = partial_matches

    if interactive:
        return _prompt_player_selection(
            candidates,
            title=f"Múltiplos jogadores correspondem a '{raw}':",
            input_fn=input_fn,
            output_stream=output_stream,
        )

    raise PlayerResolutionError(
        f"Múltiplos jogadores correspondem a '{raw}' em modo não-interativo. "
        "Informe o SteamID64 exato ou um nickname mais específico.",
        candidates,
    )


def resolve_player(
    players: Sequence[PlayerRosterEntry],
    *,
    query: str | None = None,
    focus_steamid: str | None = None,
    select_interactive: bool = False,
    aliases: Mapping[str, str] | None = None,
    is_interactive: bool | None = None,
    input_fn: Callable[[str], str] | None = None,
    output_stream: TextIO | None = None,
) -> PlayerRosterEntry:
    """Resolve deterministicamente um jogador por SteamID64, alias, nick exato/parcial ou menu numerado."""
    roster = sort_player_roster(players)
    if not roster:
        raise PlayerResolutionError("Nenhum jogador disponível para seleção na partida.", [])

    interactive = (
        (sys.stdin.isatty() and sys.stderr.isatty())
        if is_interactive is None
        else is_interactive
    )
    normalized_aliases: dict[str, str] = {}
    if aliases:
        for k, v in aliases.items():
            key_clean = k.strip().casefold()
            val_sid, _ = normalize_steamid(str(v).strip())
            if key_clean and val_sid:
                normalized_aliases[key_clean] = val_sid

    has_query = query is not None and bool(query.strip())
    has_sid = focus_steamid is not None and bool(focus_steamid.strip())

    if has_sid and has_query:
        assert focus_steamid is not None and query is not None
        by_sid = _resolve_by_focus_sid(roster, focus_steamid)
        by_query = _resolve_by_query(
            roster,
            query,
            aliases=normalized_aliases,
            interactive=interactive,
            input_fn=input_fn,
            output_stream=output_stream,
        )
        if by_sid.steamid64 != by_query.steamid64:
            raise PlayerResolutionError(
                f"Conflito entre --focus-steamid ({by_sid.steamid64}: {by_sid.name}) e "
                f"--player '{query}' ({by_query.steamid64}: {by_query.name}).",
                roster,
            )
        return by_sid

    if has_sid:
        assert focus_steamid is not None
        return _resolve_by_focus_sid(roster, focus_steamid)

    if has_query:
        assert query is not None
        return _resolve_by_query(
            roster,
            query,
            aliases=normalized_aliases,
            interactive=interactive,
            input_fn=input_fn,
            output_stream=output_stream,
        )

    if select_interactive:
        if not interactive:
            raise PlayerResolutionError(
                "Seleção interativa (--select-player) indisponível em ambiente não-interativo. "
                "Informe --player <nick_ou_steamid> ou --focus-steamid <steamid64>.",
                roster,
            )
        return _prompt_player_selection(
            roster,
            title="Selecione o jogador foco da demo:",
            input_fn=input_fn,
            output_stream=output_stream,
        )

    raise PlayerResolutionError(
        "Nenhum critério de seleção de jogador foi informado (--player, --focus-steamid ou --select-player).",
        roster,
    )
