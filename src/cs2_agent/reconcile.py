"""Relatório simples de reconciliação (K/D/A e placar por round) para conferência manual."""

from __future__ import annotations

from dataclasses import dataclass

from cs2_agent.schema import MatchPayload, Side


@dataclass(frozen=True)
class PlayerScoreRow:
    """Linha agregada de K/D/A e HS% de um jogador."""

    sid: str
    name: str
    start_side: Side
    bot: bool
    kills: int
    deaths: int
    assists: int
    flash_assists: int
    headshots: int

    @property
    def hs_pct(self) -> float:
        if self.kills == 0:
            return 0.0
        return round((self.headshots / self.kills) * 100.0, 1)


@dataclass(frozen=True)
class RoundScoreRow:
    """Resumo de placar e contexto de um round para conferência manual."""

    round_n: int
    winner: Side
    reason: str
    ct_score: int
    t_score: int
    focus_side: Side
    focus_disconnected: bool
    eq_ct: int
    eq_t: int
    bomb_site: str | None
    kills_count: int


@dataclass(frozen=True)
class ReconciliationReport:
    """Resultado completo da reconciliação contra o placar do CS2."""

    map_name: str
    source: str
    rounds_total: int
    ct_score: int
    t_score: int
    focus_steamid: str
    players: list[PlayerScoreRow]
    rounds: list[RoundScoreRow]


def build_reconciliation(payload: MatchPayload) -> ReconciliationReport:
    """Calcula placar acumulado round a round e K/D/A por jogador a partir do MatchPayload."""
    kills_by_round: dict[int, int] = {r.n: 0 for r in payload.rounds}
    kills_cnt: dict[str, int] = {}
    deaths_cnt: dict[str, int] = {}
    assists_cnt: dict[str, int] = {}
    flash_assists_cnt: dict[str, int] = {}
    hs_cnt: dict[str, int] = {}

    known_players: dict[str, dict[str, object]] = {
        p.sid: {"name": p.name, "start_side": p.start_side, "bot": p.bot}
        for p in payload.players
    }

    for kill in payload.kills:
        kills_by_round[kill.r] = kills_by_round.get(kill.r, 0) + 1

        if kill.att is not None and kill.att != kill.vic:
            kills_cnt[kill.att] = kills_cnt.get(kill.att, 0) + 1
            if kill.hs:
                hs_cnt[kill.att] = hs_cnt.get(kill.att, 0) + 1
            known_players.setdefault(
                kill.att, {"name": kill.att, "start_side": "CT", "bot": False}
            )

        deaths_cnt[kill.vic] = deaths_cnt.get(kill.vic, 0) + 1
        known_players.setdefault(
            kill.vic, {"name": kill.vic, "start_side": "T", "bot": False}
        )

        if kill.ast is not None and kill.ast != kill.vic:
            assists_cnt[kill.ast] = assists_cnt.get(kill.ast, 0) + 1
            known_players.setdefault(
                kill.ast, {"name": kill.ast, "start_side": "CT", "bot": False}
            )

        if kill.flash_ast is not None and kill.flash_ast != kill.vic:
            flash_assists_cnt[kill.flash_ast] = flash_assists_cnt.get(kill.flash_ast, 0) + 1
            known_players.setdefault(
                kill.flash_ast, {"name": kill.flash_ast, "start_side": "CT", "bot": False}
            )

    player_rows: list[PlayerScoreRow] = []
    for sid, info in known_players.items():
        player_rows.append(
            PlayerScoreRow(
                sid=sid,
                name=str(info["name"]),
                start_side=info["start_side"],  # type: ignore[arg-type]
                bot=bool(info["bot"]),
                kills=kills_cnt.get(sid, 0),
                deaths=deaths_cnt.get(sid, 0),
                assists=assists_cnt.get(sid, 0),
                flash_assists=flash_assists_cnt.get(sid, 0),
                headshots=hs_cnt.get(sid, 0),
            )
        )

    player_rows.sort(key=lambda row: (-row.kills, row.deaths, -row.assists, row.sid))

    ct_score = 0
    t_score = 0
    round_rows: list[RoundScoreRow] = []
    for rnd in payload.rounds:
        if rnd.winner == "CT":
            ct_score += 1
        else:
            t_score += 1
        round_rows.append(
            RoundScoreRow(
                round_n=rnd.n,
                winner=rnd.winner,
                reason=rnd.reason,
                ct_score=ct_score,
                t_score=t_score,
                focus_side=rnd.focus_side,
                focus_disconnected=rnd.focus_disconnected,
                eq_ct=rnd.eq.CT,
                eq_t=rnd.eq.T,
                bomb_site=rnd.bomb.site,
                kills_count=kills_by_round.get(rnd.n, 0),
            )
        )

    return ReconciliationReport(
        map_name=payload.meta.map,
        source=payload.meta.source,
        rounds_total=payload.meta.rounds_total,
        ct_score=ct_score,
        t_score=t_score,
        focus_steamid=payload.meta.focus_steamid,
        players=player_rows,
        rounds=round_rows,
    )


def format_reconciliation_table(report: ReconciliationReport) -> str:
    """Formata o relatório de reconciliação em texto legível para terminal."""
    lines: list[str] = [
        f"Partida: {report.map_name} | Fonte: {report.source} | Rounds: {report.rounds_total} | Placar Final: CT {report.ct_score} x {report.t_score} T",
        f"Jogador foco: {report.focus_steamid}",
        "",
        "=== K / D / A por Jogador ===",
        f"{'Jogador':<22} {'SteamID':<19} {'Side':<4} {'K':>3} {'D':>3} {'A':>3} {'FA':>3} {'HS%':>6}",
        "-" * 70,
    ]
    for row in report.players:
        marker = "*" if row.sid == report.focus_steamid else " "
        name_display = f"{marker}{row.name[:20]}"
        if row.bot:
            name_display = f"{name_display} [BOT]"[:22]
        lines.append(
            f"{name_display:<22} {row.sid:<19} {row.start_side:<4} "
            f"{row.kills:>3} {row.deaths:>3} {row.assists:>3} {row.flash_assists:>3} {row.hs_pct:>5.1f}%"
        )

    lines.extend(
        [
            "",
            "=== Placar por Round ===",
            f"{'R':>2} {'Win':<3} {'Placar':<7} {'Foco':<4} {'Disc':<4} {'Kills':>5} {'Eq CT/T':<13} {'Bomb':<4} {'Motivo'}",
            "-" * 70,
        ]
    )
    for rnd in report.rounds:
        placar = f"{rnd.ct_score:>2}-{rnd.t_score:<2}"
        eq_str = f"{rnd.eq_ct}/{rnd.eq_t}"
        disc_str = "Sim" if rnd.focus_disconnected else "Nao"
        bomb_str = rnd.bomb_site or "-"
        lines.append(
            f"{rnd.round_n:>2} {rnd.winner:<3} {placar:<7} {rnd.focus_side:<4} {disc_str:<4} "
            f"{rnd.kills_count:>5} {eq_str:<13} {bomb_str:<4} {rnd.reason}"
        )

    return "\n".join(lines)
