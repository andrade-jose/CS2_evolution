"""Persistência local em SQLite (stdlib) para histórico de diagnósticos e bundles."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Sequence

from pydantic import Field

from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.recommendations import DiagnoseBundle
from cs2_agent.schema import SourceType, StrictModel
from cs2_agent.summary import _auxiliary_richness_key

STORAGE_SCHEMA_VERSION = 1
DEFAULT_DB_PATH = Path(".cs2_agent") / "history.db"

PayloadKind = Literal["diagnostic_report", "diagnose_bundle"]
IngestOutcome = Literal["inserted", "updated", "ignored"]

_KIND_RANK: dict[str, int] = {"diagnose_bundle": 0, "diagnostic_report": 1}

_ORDER_BY = "ORDER BY map ASC, demo_sha256 ASC, focus_steamid ASC, ruleset_version ASC"

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    demo_sha256 TEXT NOT NULL,
    focus_steamid TEXT NOT NULL,
    ruleset_version TEXT NOT NULL,
    player_name TEXT,
    map TEXT NOT NULL,
    source TEXT NOT NULL,
    rounds_total INTEGER NOT NULL,
    rounds_valid INTEGER NOT NULL,
    rounds_won INTEGER NOT NULL,
    rounds_lost INTEGER NOT NULL,
    kills INTEGER NOT NULL,
    deaths INTEGER NOT NULL,
    assists INTEGER NOT NULL,
    triggered_rules_json TEXT NOT NULL,
    has_auxiliary_signals INTEGER NOT NULL,
    payload_kind TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    UNIQUE (demo_sha256, focus_steamid, ruleset_version)
);
CREATE INDEX IF NOT EXISTS idx_matches_demo_sha256 ON matches (demo_sha256);
CREATE INDEX IF NOT EXISTS idx_matches_focus_steamid ON matches (focus_steamid);
CREATE INDEX IF NOT EXISTS idx_matches_map ON matches (map);
CREATE INDEX IF NOT EXISTS idx_matches_source ON matches (source);
CREATE INDEX IF NOT EXISTS idx_matches_ruleset_version ON matches (ruleset_version);
"""


class StoredMatchRecord(StrictModel):
    """Linha indexada de uma partida armazenada (sem payload e sem timestamp informativo)."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    focus_steamid: str = Field(min_length=1)
    ruleset_version: str = Field(min_length=1)
    player_name: str | None = None
    map: str = Field(min_length=1)
    source: SourceType
    rounds_total: int = Field(ge=0)
    rounds_valid: int = Field(ge=0)
    rounds_won: int = Field(ge=0)
    rounds_lost: int = Field(ge=0)
    kills: int = Field(ge=0)
    deaths: int = Field(ge=0)
    assists: int = Field(ge=0)
    triggered_rules: list[str]
    has_auxiliary_signals: bool
    payload_kind: PayloadKind


class IngestCounts(StrictModel):
    """Contagem agregada de uma ingestão."""

    inserted: int = Field(default=0, ge=0)
    updated: int = Field(default=0, ge=0)
    ignored: int = Field(default=0, ge=0)

    def register(self, outcome: IngestOutcome) -> None:
        setattr(self, outcome, getattr(self, outcome) + 1)


def _unpack(item: DiagnosticReport | DiagnoseBundle) -> tuple[DiagnosticReport, DiagnoseBundle | None]:
    if isinstance(item, DiagnoseBundle):
        return item.diagnostic, item
    return item, None


def _has_auxiliary(bundle: DiagnoseBundle | None) -> bool:
    if bundle is None:
        return False
    return any(
        layer is not None
        for layer in (
            bundle.insights,
            bundle.demo_signals,
            bundle.combat_signals,
            bundle.economy_signals,
            bundle.steam_context,
        )
    )


def _decode_payload(kind: str, payload_json: str) -> DiagnosticReport | DiagnoseBundle:
    if kind == "diagnose_bundle":
        return DiagnoseBundle.model_validate_json(payload_json)
    return DiagnosticReport.model_validate_json(payload_json)


def _compare_key(
    item: DiagnosticReport | DiagnoseBundle, kind: str, payload_json: str
) -> tuple[tuple[int, ...], int, str]:
    """Chave determinística (menor = preferido): riqueza, tipo de payload, JSON canônico."""
    _, bundle = _unpack(item)
    return (_auxiliary_richness_key(bundle), _KIND_RANK[kind], payload_json)


def _clean_name(name: str | None) -> str | None:
    if name is None:
        return None
    cleaned = name.strip()
    return cleaned or None


class LocalMatchStore:
    """Histórico local de partidas em SQLite (sqlite3 da biblioteca padrão)."""

    def __init__(self, db_path: str | Path | None = None, *, create: bool = True) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        if self.db_path.exists() and self.db_path.is_dir():
            raise ValueError(f"O caminho do banco '{self.db_path}' é um diretório; informe um arquivo.")
        if not self.db_path.exists():
            if not create:
                raise FileNotFoundError(
                    f"Banco local não encontrado: {self.db_path}. "
                    "Use 'cs2-agent db ingest <entradas...>' para criá-lo."
                )
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        with self._conn:
            self._conn.executescript(_SCHEMA_SQL)
            self._conn.execute(f"PRAGMA user_version = {STORAGE_SCHEMA_VERSION}")

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "LocalMatchStore":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) AS n FROM matches").fetchone()
        return int(row["n"])

    def ingest(
        self,
        item: DiagnosticReport | DiagnoseBundle,
        *,
        player_name: str | None = None,
    ) -> IngestOutcome:
        """Insere ou atualiza (precedência de riqueza) a partida; idempotente e independente de ordem."""
        report, bundle = _unpack(item)
        kind: PayloadKind = "diagnose_bundle" if bundle is not None else "diagnostic_report"
        payload_json = item.model_dump_json()
        name = _clean_name(player_name)

        agg = report.aggregations
        ct = agg.by_side["CT"]
        tr = agg.by_side["T"]
        played = ct.rounds_played + tr.rounds_played
        won = ct.rounds_won + tr.rounds_won
        columns = {
            "map": report.meta.map,
            "source": report.meta.source,
            "rounds_total": agg.rounds_total,
            "rounds_valid": agg.rounds_valid,
            "rounds_won": won,
            "rounds_lost": max(0, played - won),
            "kills": ct.kills + tr.kills,
            "deaths": ct.deaths + tr.deaths,
            "assists": ct.assists + tr.assists,
            "triggered_rules_json": json.dumps(
                sorted({f.rule_id for f in report.findings}), ensure_ascii=False
            ),
            "has_auxiliary_signals": 1 if _has_auxiliary(bundle) else 0,
            "payload_kind": kind,
            "payload_json": payload_json,
        }
        key = (report.meta.demo_sha256, report.meta.focus_steamid, report.meta.ruleset_version)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")

        with self._conn:
            existing = self._conn.execute(
                "SELECT payload_kind, payload_json, player_name FROM matches "
                "WHERE demo_sha256 = ? AND focus_steamid = ? AND ruleset_version = ?",
                key,
            ).fetchone()

            if existing is None:
                names = ["demo_sha256", "focus_steamid", "ruleset_version", "player_name", "ingested_at"]
                values: list[object] = [*key, name, now]
                for col, val in columns.items():
                    names.append(col)
                    values.append(val)
                placeholders = ", ".join("?" for _ in names)
                self._conn.execute(
                    f"INSERT INTO matches ({', '.join(names)}) VALUES ({placeholders})", values
                )
                return "inserted"

            old_item = _decode_payload(existing["payload_kind"], existing["payload_json"])
            old_key = _compare_key(old_item, existing["payload_kind"], existing["payload_json"])
            new_key = _compare_key(item, kind, payload_json)
            old_name = existing["player_name"]
            merged_name = name if name is not None else old_name

            if new_key < old_key:
                assignments = ", ".join(f"{col} = ?" for col in columns)
                self._conn.execute(
                    f"UPDATE matches SET {assignments}, player_name = ?, ingested_at = ? "
                    "WHERE demo_sha256 = ? AND focus_steamid = ? AND ruleset_version = ?",
                    [*columns.values(), merged_name, now, *key],
                )
                return "updated"

            if merged_name != old_name:
                self._conn.execute(
                    "UPDATE matches SET player_name = ? "
                    "WHERE demo_sha256 = ? AND focus_steamid = ? AND ruleset_version = ?",
                    [merged_name, *key],
                )
                return "updated"
            return "ignored"

    def _filtered_rows(
        self,
        columns: str,
        *,
        focus_steamid: str | None,
        map_name: str | None,
        ruleset_version: str | None,
    ) -> list[sqlite3.Row]:
        clauses: list[str] = []
        params: list[str] = []
        if focus_steamid is not None:
            clauses.append("focus_steamid = ?")
            params.append(focus_steamid.strip())
        if map_name is not None:
            clauses.append("map = ?")
            params.append(map_name.strip())
        if ruleset_version is not None:
            clauses.append("ruleset_version = ?")
            params.append(ruleset_version.strip())
        where = f"WHERE {' AND '.join(clauses)} " if clauses else ""
        sql = f"SELECT {columns} FROM matches {where}{_ORDER_BY}"
        return list(self._conn.execute(sql, params).fetchall())

    def list_matches(
        self,
        *,
        focus_steamid: str | None = None,
        map_name: str | None = None,
        ruleset_version: str | None = None,
    ) -> list[StoredMatchRecord]:
        rows = self._filtered_rows(
            "demo_sha256, focus_steamid, ruleset_version, player_name, map, source, "
            "rounds_total, rounds_valid, rounds_won, rounds_lost, kills, deaths, assists, "
            "triggered_rules_json, has_auxiliary_signals, payload_kind",
            focus_steamid=focus_steamid,
            map_name=map_name,
            ruleset_version=ruleset_version,
        )
        records: list[StoredMatchRecord] = []
        for row in rows:
            records.append(
                StoredMatchRecord(
                    demo_sha256=row["demo_sha256"],
                    focus_steamid=row["focus_steamid"],
                    ruleset_version=row["ruleset_version"],
                    player_name=row["player_name"],
                    map=row["map"],
                    source=row["source"],
                    rounds_total=row["rounds_total"],
                    rounds_valid=row["rounds_valid"],
                    rounds_won=row["rounds_won"],
                    rounds_lost=row["rounds_lost"],
                    kills=row["kills"],
                    deaths=row["deaths"],
                    assists=row["assists"],
                    triggered_rules=json.loads(row["triggered_rules_json"]),
                    has_auxiliary_signals=bool(row["has_auxiliary_signals"]),
                    payload_kind=row["payload_kind"],
                )
            )
        return records

    def load_reports_for_summary(
        self,
        *,
        focus_steamid: str | None = None,
        map_name: str | None = None,
        ruleset_version: str | None = None,
    ) -> list[DiagnosticReport | DiagnoseBundle]:
        rows = self._filtered_rows(
            "payload_kind, payload_json",
            focus_steamid=focus_steamid,
            map_name=map_name,
            ruleset_version=ruleset_version,
        )
        return [_decode_payload(r["payload_kind"], r["payload_json"]) for r in rows]


    def find_payloads(
        self,
        demo_sha256: str,
        focus_steamid: str,
        *,
        ruleset_version: str | None = None,
    ) -> list[tuple[str, DiagnosticReport | DiagnoseBundle]]:
        """Retorna (ruleset_version, payload) da partida, ordenado por ruleset_version."""
        rows = self._conn.execute(
            "SELECT ruleset_version, payload_kind, payload_json FROM matches "
            "WHERE demo_sha256 = ? AND focus_steamid = ? "
            + ("AND ruleset_version = ? " if ruleset_version is not None else "")
            + "ORDER BY ruleset_version ASC",
            [demo_sha256, focus_steamid]
            + ([ruleset_version] if ruleset_version is not None else []),
        ).fetchall()
        return [
            (r["ruleset_version"], _decode_payload(r["payload_kind"], r["payload_json"]))
            for r in rows
        ]


def format_stored_matches(records: Sequence[StoredMatchRecord]) -> str:
    """Tabela alinhada das partidas armazenadas."""
    if not records:
        return "Nenhuma partida armazenada para os filtros informados."
    header = (
        f"{'Mapa':<12} {'Jogador':<19} {'Nick':<14} {'Ruleset':<8} {'Vál/Tot':>7} "
        f"{'Placar':>8} {'K/D/A':>10} {'Aux':>3} {'Tipo':<6} {'SHA':<12} Gargalos"
    )
    lines = [f"Partidas armazenadas: {len(records)}", header, "-" * len(header)]
    for r in records:
        kda = f"{r.kills}/{r.deaths}/{r.assists}"
        score = f"{r.rounds_won}V-{r.rounds_lost}D"
        vt = f"{r.rounds_valid}/{r.rounds_total}"
        kind = "bundle" if r.payload_kind == "diagnose_bundle" else "diag"
        rules = ", ".join(r.triggered_rules) if r.triggered_rules else "-"
        lines.append(
            f"{r.map:<12} {r.focus_steamid:<19} {(r.player_name or '-')[:14]:<14} "
            f"{r.ruleset_version:<8} {vt:>7} {score:>8} {kda:>10} "
            f"{'sim' if r.has_auxiliary_signals else 'não':>3} {kind:<6} "
            f"{r.demo_sha256[:12]:<12} {rules}"
        )
    return "\n".join(lines)
