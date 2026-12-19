"""Interface de linha de comando (L0/L1) para parsing, validação e reconciliação."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import webbrowser
from pathlib import Path
from typing import Sequence

from pydantic import ValidationError

from cs2_agent.catalog import export_catalog_json_schema, load_catalog
from cs2_agent.combat_signals import (
    analyze_combat_signals_from_file,
    export_combat_signals_json_schema,
    format_combat_signals,
)
from cs2_agent.demo_signals import (
    analyze_demo_signals_from_file,
    export_demo_signals_json_schema,
    format_demo_signals,
)
from cs2_agent.diagnostic_schema import DiagnosticReport, export_diagnostic_json_schema
from cs2_agent.economy_signals import (
    analyze_economy_signals_from_file,
    export_economy_signals_json_schema,
    format_economy_signals,
)
from cs2_agent.engine import diagnose_match, format_diagnostic_report
from cs2_agent.insights import (
    build_contextual_insights,
    export_insights_json_schema,
    format_contextual_insights,
)
from cs2_agent.parser import (
    IntegrityError,
    extract_players_from_demo,
    list_demo_players,
    parse_demo,
)
from cs2_agent.players import (
    PlayerResolutionError,
    extract_players_from_payload,
    format_players_table,
    load_player_aliases,
    resolve_player,
)
from cs2_agent.reconcile import build_reconciliation, format_reconciliation_table
from cs2_agent.recommendations import (
    DiagnoseBundle,
    build_recommendations,
    export_bundle_json_schema,
    export_recommendation_json_schema,
    format_recommendations,
)
from cs2_agent.schema import MatchPayload, export_json_schema
from cs2_agent.steam import (
    export_steam_context_json_schema,
    fetch_steam_player_context,
    format_steam_context,
    resolve_steam_api_key,
)
from cs2_agent.nicegui_app import run_nicegui_app
from cs2_agent.storage import (
    DEFAULT_DB_PATH,
    IngestCounts,
    LocalMatchStore,
    format_stored_matches,
)
from cs2_agent.web import DEFAULT_WEB_HOST, DEFAULT_WEB_PORT, create_web_server
from cs2_agent.summary import (
    export_summary_json_schema,
    format_multi_match_summary,
    load_summary_input,
    load_summary_inputs,
    summarize_diagnostics,
)


def _write_json_output(output_path: Path, json_text: str) -> None:
    """Grava JSON UTF-8 via -o de forma segura, falhando de modo claro se o alvo for inválido."""
    if output_path.exists() and output_path.is_dir():
        raise ValueError(
            f"O caminho de saída '{output_path}' é um diretório; informe um arquivo .json."
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json_text + "\n", encoding="utf-8")


def _collect_auxiliary_layers(
    input_path: Path,
    payload: MatchPayload | None,
    report: DiagnosticReport,
    *,
    demo_path: Path | None,
    steam_api_key: str | None,
    no_steam: bool,
) -> tuple[Any, Any, Any, Any, Any]:
    """Extrai camadas auxiliares opcionais (insights, signals, combat, economy e steam)."""
    insights = build_contextual_insights(payload, report) if payload is not None else None

    demo_signals = None
    combat_signals = None
    economy_signals = None
    if demo_path is not None:
        if not demo_path.is_file():
            raise FileNotFoundError(
                f"Arquivo .dem informado em --demo não encontrado: {demo_path}"
            )
        demo_signals = analyze_demo_signals_from_file(demo_path, report.meta.focus_steamid)
        if demo_signals.meta.demo_sha256 != report.meta.demo_sha256:
            raise ValueError(
                f"O arquivo --demo '{demo_path}' (sha256={demo_signals.meta.demo_sha256[:12]}...) "
                f"não corresponde ao diagnóstico/payload JSON (sha256={report.meta.demo_sha256[:12]}...)."
            )
        combat_signals = analyze_combat_signals_from_file(demo_path, report.meta.focus_steamid)
        economy_signals = analyze_economy_signals_from_file(demo_path, report.meta.focus_steamid)
    elif input_path.suffix.lower() != ".json":
        try:
            demo_signals = analyze_demo_signals_from_file(input_path, report.meta.focus_steamid)
        except IntegrityError:
            demo_signals = None
        try:
            combat_signals = analyze_combat_signals_from_file(input_path, report.meta.focus_steamid)
        except IntegrityError:
            combat_signals = None
        try:
            economy_signals = analyze_economy_signals_from_file(input_path, report.meta.focus_steamid)
        except IntegrityError:
            economy_signals = None

    steam_context = None
    if not no_steam and resolve_steam_api_key(steam_api_key) is not None:
        steam_context = fetch_steam_player_context(
            report.meta.focus_steamid,
            api_key=steam_api_key,
        )

    return insights, demo_signals, combat_signals, economy_signals, steam_context


def _add_player_selection_args(cmd: argparse.ArgumentParser, *, required_hint: str) -> None:
    cmd.add_argument(
        "--focus-steamid",
        dest="focus_steamid",
        default=None,
        help=f"SteamID64 do jogador foco ({required_hint}).",
    )
    cmd.add_argument(
        "--player",
        dest="player",
        default=None,
        help="Nickname (exato ou substring case-insensitive), alias ou SteamID64 do jogador foco.",
    )
    cmd.add_argument(
        "--select-player",
        dest="select_player",
        action="store_true",
        help="Abre seletor numerado interativo no terminal para escolher o jogador.",
    )
    cmd.add_argument(
        "--aliases",
        type=Path,
        default=None,
        help="Arquivo JSON local opcional de aliases (nick -> steamid64). Também aceita env CS2_AGENT_ALIASES.",
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cs2-agent",
        description="Parser local (L0/L1) e contrato JSON estrito para demos de CS2.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    parse_cmd = subparsers.add_parser(
        "parse",
        help="Processa um arquivo .dem e gera o JSON validado (schema 1.0.0).",
    )
    parse_cmd.add_argument("demo", type=Path, help="Caminho para o arquivo .dem.")
    _add_player_selection_args(parse_cmd, required_hint="obrigatório com --player/--select-player ausentes")
    parse_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho do arquivo JSON de saída (padrão: stdout).",
    )
    parse_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    parse_cmd.add_argument(
        "--reconcile",
        action="store_true",
        help="Exibe também a tabela de reconciliação K/D/A e placar por round.",
    )

    reconcile_cmd = subparsers.add_parser(
        "reconcile",
        help="Exibe K/D/A e placar por round a partir de um JSON ou arquivo .dem.",
    )
    reconcile_cmd.add_argument(
        "input_path",
        type=Path,
        help="Caminho para o payload .json ou replay .dem.",
    )
    _add_player_selection_args(
        reconcile_cmd,
        required_hint="obrigatório ao reconciliar .dem sem --player/--select-player",
    )

    players_cmd = subparsers.add_parser(
        "players",
        help="Lista jogadores de um replay .dem ou MatchPayload .json (SteamID64, nick, K/D/A e rounds).",
    )
    players_cmd.add_argument(
        "input_path",
        type=Path,
        help="Caminho para o payload .json (MatchPayload) ou replay .dem.",
    )
    players_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho opcional para salvar a lista de jogadores em JSON.",
    )
    players_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    players_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime a lista de jogadores em JSON no stdout (quando -o não for usado).",
    )

    validate_cmd = subparsers.add_parser(
        "validate",
        help="Valida estritamente um arquivo JSON contra o contrato MatchPayload (1.0.0).",
    )
    validate_cmd.add_argument("json_path", type=Path, help="Caminho para o arquivo .json.")

    schema_cmd = subparsers.add_parser(
        "schema",
        help="Exporta o JSON Schema estrito (additionalProperties: false).",
    )
    schema_cmd.add_argument(
        "--target",
        choices=(
            "match",
            "diagnostic",
            "catalog",
            "recommendation",
            "bundle",
            "summary",
            "insights",
            "signals",
            "combat",
            "economy",
            "steam",
        ),
        default="match",
        help="Qual contrato exportar (padrão: match).",
    )
    schema_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para gravar o schema JSON (padrão: stdout).",
    )

    diagnose_cmd = subparsers.add_parser(
        "diagnose",
        help="Executa o motor determinístico L2–L6 a partir de um .json ou .dem.",
    )
    diagnose_cmd.add_argument(
        "input_path",
        type=Path,
        help="Caminho para o payload .json (schema 1.0.0) ou replay .dem.",
    )
    _add_player_selection_args(
        diagnose_cmd,
        required_hint="obrigatório ao diagnosticar .dem sem --player/--select-player",
    )
    diagnose_cmd.add_argument(
        "--catalog",
        type=Path,
        default=None,
        help="Caminho opcional para catálogo curado JSON customizado.",
    )
    diagnose_cmd.add_argument(
        "--demo",
        type=Path,
        default=None,
        help="Arquivo .dem opcional para extrair sinais diretos (utilitárias na morte e recarga) ao diagnosticar um .json.",
    )
    diagnose_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para salvar o relatório JSON validado (DiagnosticReport ou DiagnoseBundle).",
    )
    diagnose_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    diagnose_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime o JSON no stdout (quando -o não for usado).",
    )
    diagnose_cmd.add_argument(
        "--no-context",
        "--no-insights",
        dest="no_context",
        action="store_true",
        help="Suprime a seção de leitura contextual (lado, economia e regiões) na saída textual.",
    )
    diagnose_cmd.add_argument(
        "--no-recommendations",
        action="store_true",
        help="Suprime a seção de recomendações curadas na saída textual.",
    )
    diagnose_cmd.add_argument(
        "--with-recommendations",
        "--bundle",
        dest="with_recommendations",
        action="store_true",
        help="Na saída JSON (-o ou --json), inclui recomendações e camadas auxiliares via DiagnoseBundle (1.0.0).",
    )
    diagnose_cmd.add_argument(
        "--steam-api-key",
        dest="steam_api_key",
        default=None,
        help="Chave opcional da Steam Web API para enriquecimento complementar (ou env STEAM_API_KEY).",
    )
    diagnose_cmd.add_argument(
        "--no-steam",
        dest="no_steam",
        action="store_true",
        help="Desabilita consulta à Steam Web API mesmo com STEAM_API_KEY configurada.",
    )

    recommend_cmd = subparsers.add_parser(
        "recommend",
        help="Gera recomendações curadas a partir de um DiagnosticReport .json, MatchPayload .json ou .dem.",
    )
    recommend_cmd.add_argument(
        "input_path",
        type=Path,
        help="Caminho para DiagnosticReport .json, MatchPayload .json ou replay .dem.",
    )
    _add_player_selection_args(
        recommend_cmd,
        required_hint="obrigatório ao recomendar de .dem sem --player/--select-player",
    )
    recommend_cmd.add_argument(
        "--catalog",
        type=Path,
        default=None,
        help="Caminho opcional para catálogo curado JSON customizado.",
    )
    recommend_cmd.add_argument(
        "--max-per-priority",
        type=int,
        default=2,
        help="Máximo de itens curados por prioridade (padrão: 2).",
    )
    recommend_cmd.add_argument(
        "--demo",
        type=Path,
        default=None,
        help="Arquivo .dem opcional para extrair sinais diretos quando --bundle for usado sobre um .json.",
    )
    recommend_cmd.add_argument(
        "--bundle",
        action="store_true",
        help="Grava/imprime um DiagnoseBundle (1.0.0) compatível com 'cs2-agent summary' no lugar de apenas RecommendationReport.",
    )
    recommend_cmd.add_argument(
        "--steam-api-key",
        dest="steam_api_key",
        default=None,
        help="Chave opcional da Steam Web API quando --bundle estiver ativo (ou env STEAM_API_KEY).",
    )
    recommend_cmd.add_argument(
        "--no-steam",
        dest="no_steam",
        action="store_true",
        help="Desabilita consulta à Steam Web API mesmo com STEAM_API_KEY configurada.",
    )
    recommend_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para gravar RecommendationReport (ou DiagnoseBundle com --bundle) em JSON.",
    )
    recommend_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    recommend_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime o RecommendationReport em JSON no stdout (quando -o não for usado).",
    )

    summary_cmd = subparsers.add_parser(
        "summary",
        help="Consolida múltiplos DiagnosticReport ou DiagnoseBundle em um resumo multi-partida.",
    )
    summary_cmd.add_argument(
        "inputs",
        nargs="+",
        help="Arquivos .json (DiagnosticReport/DiagnoseBundle), diretórios ou padrões glob.",
    )
    summary_cmd.add_argument(
        "--focus-steamid",
        dest="focus_steamid",
        default=None,
        help="Filtra apenas partidas do SteamID64 informado.",
    )
    summary_cmd.add_argument(
        "--min-recurrence",
        type=int,
        default=2,
        help="Mínimo de partidas disparadas para considerar um gargalo recorrente (padrão: 2).",
    )
    summary_cmd.add_argument(
        "--no-dedupe",
        action="store_true",
        help="Não deduplica partidas com mesmo (demo_sha256, focus_steamid).",
    )
    summary_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para gravar MultiMatchSummary em JSON.",
    )
    summary_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    summary_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime o MultiMatchSummary em JSON no stdout (quando -o não for usado).",
    )

    signals_cmd = subparsers.add_parser(
        "signals",
        help="Extrai sinais diretos da .dem: utilitárias perdidas na morte e mortes durante recarga.",
    )
    signals_cmd.add_argument(
        "demo_path",
        type=Path,
        help="Caminho para o arquivo replay .dem.",
    )
    _add_player_selection_args(
        signals_cmd,
        required_hint="obrigatório quando --player/--select-player não forem informados",
    )
    signals_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para salvar DemoSignalsReport em JSON.",
    )
    signals_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    signals_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime o DemoSignalsReport em JSON no stdout (quando -o não for usado).",
    )

    combat_cmd = subparsers.add_parser(
        "combat",
        help="Extrai sinais de dano e combate da .dem: ADR, distribuição por hitgroup e distância.",
    )
    combat_cmd.add_argument(
        "demo_path",
        type=Path,
        help="Caminho para o arquivo replay .dem.",
    )
    _add_player_selection_args(
        combat_cmd,
        required_hint="obrigatório quando --player/--select-player não forem informados",
    )
    combat_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para salvar CombatSignalsReport em JSON.",
    )
    combat_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    combat_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime o CombatSignalsReport em JSON no stdout (quando -o não for usado).",
    )

    economy_cmd = subparsers.add_parser(
        "economy",
        help="Extrai sinais econômicos individuais e gestão de kit de defuse (CT) da .dem.",
    )
    economy_cmd.add_argument(
        "demo_path",
        type=Path,
        help="Caminho para o arquivo replay .dem.",
    )
    _add_player_selection_args(
        economy_cmd,
        required_hint="obrigatório quando --player/--select-player não forem informados",
    )
    economy_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para salvar EconomySignalsReport em JSON.",
    )
    economy_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    economy_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime o EconomySignalsReport em JSON no stdout (quando -o não for usado).",
    )

    steam_cmd = subparsers.add_parser(
        "steam",
        help="Consulta contexto público opcional na Steam Web API (offline-first se sem chave).",
    )
    steam_cmd.add_argument(
        "target",
        help="SteamID64 direto, MatchPayload/DiagnosticReport/DiagnoseBundle .json ou replay .dem.",
    )
    _add_player_selection_args(
        steam_cmd,
        required_hint="opcional ao informar .json ou obrigatório em .dem sem --player/--select-player",
    )
    steam_cmd.add_argument(
        "--steam-api-key",
        dest="steam_api_key",
        default=None,
        help="Chave opcional da Steam Web API (ou env STEAM_API_KEY).",
    )
    steam_cmd.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Caminho para salvar SteamPlayerContext em JSON.",
    )
    steam_cmd.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Indentação do JSON gerado (use 0 para compacto; padrão: 2).",
    )
    steam_cmd.add_argument(
        "--json",
        action="store_true",
        help="Imprime o SteamPlayerContext em JSON no stdout (quando -o não for usado).",
    )

    db_cmd = subparsers.add_parser(
        "db",
        help="Histórico local em SQLite: ingest, list e summary.",
    )
    db_sub = db_cmd.add_subparsers(dest="db_command", required=True)

    def _add_db_path(cmd: argparse.ArgumentParser) -> None:
        cmd.add_argument(
            "--db",
            type=Path,
            default=None,
            help="Caminho do banco SQLite (padrão: .cs2_agent/history.db).",
        )

    def _add_db_filters(cmd: argparse.ArgumentParser) -> None:
        cmd.add_argument("--focus-steamid", dest="focus_steamid", default=None, help="Filtra por SteamID64.")
        cmd.add_argument("--map", dest="map_name", default=None, help="Filtra por mapa (ex.: de_cache).")
        cmd.add_argument(
            "--ruleset-version", dest="ruleset_version", default=None, help="Filtra por versão do ruleset."
        )

    db_ingest = db_sub.add_parser(
        "ingest",
        help="Ingere .dem, DiagnosticReport/DiagnoseBundle .json ou diretórios (idempotente).",
    )
    db_ingest.add_argument("inputs", nargs="+", type=Path, help="Arquivos .dem/.json ou diretórios.")
    _add_db_path(db_ingest)
    _add_player_selection_args(db_ingest, required_hint="obrigatório para .dem sem --player/--select-player")
    db_ingest.add_argument("--steam-api-key", dest="steam_api_key", default=None, help="Chave opcional da Steam Web API (.dem).")
    db_ingest.add_argument("--no-steam", dest="no_steam", action="store_true", help="Desabilita a Steam Web API.")

    db_list = db_sub.add_parser("list", help="Lista partidas armazenadas.")
    _add_db_path(db_list)
    _add_db_filters(db_list)
    db_list.add_argument("--indent", type=int, default=2, help="Indentação do JSON (0 = compacto).")
    db_list.add_argument("--json", action="store_true", help="Imprime a lista em JSON.")

    db_summary = db_sub.add_parser("summary", help="Resumo multi-partida a partir do banco.")
    _add_db_path(db_summary)
    _add_db_filters(db_summary)
    db_summary.add_argument(
        "--recurrence-min-matches",
        "--min-recurrence",
        dest="recurrence_min_matches",
        type=int,
        default=2,
        help="Mínimo de partidas disparadas para gargalo recorrente (padrão: 2).",
    )
    db_summary.add_argument("-o", "--output", type=Path, default=None, help="Grava MultiMatchSummary em JSON.")
    db_summary.add_argument("--indent", type=int, default=2, help="Indentação do JSON (0 = compacto).")
    db_summary.add_argument("--json", action="store_true", help="Imprime o MultiMatchSummary em JSON.")

    web_cmd = subparsers.add_parser(
        "web",
        help="Interface web local somente leitura sobre o histórico SQLite (offline).",
    )
    web_cmd.add_argument("--db", type=Path, default=None, help="Caminho do banco SQLite (padrão: .cs2_agent/history.db).")
    web_cmd.add_argument("--host", default=DEFAULT_WEB_HOST, help=f"Endereço de bind (padrão: {DEFAULT_WEB_HOST}).")
    web_cmd.add_argument("--port", type=int, default=DEFAULT_WEB_PORT, help=f"Porta (padrão: {DEFAULT_WEB_PORT}; 0 = efêmera).")
    web_cmd.add_argument("--no-open", dest="no_open", action="store_true", help="Não abre o navegador automaticamente.")
    web_cmd.add_argument(
        "--ui",
        choices=("stdlib", "nicegui"),
        default="stdlib",
        help="Interface web a iniciar: 'stdlib' (API JSON + HTML leve) ou 'nicegui' (treinador pessoal v1).",
    )

    coach_cmd = subparsers.add_parser(
        "coach",
        help="Interface web de Treinador Pessoal (NiceGUI) sobre o histórico SQLite.",
    )
    coach_cmd.add_argument("--db", type=Path, default=None, help="Caminho do banco SQLite (padrão: .cs2_agent/history.db).")
    coach_cmd.add_argument("--host", default=DEFAULT_WEB_HOST, help=f"Endereço de bind (padrão: {DEFAULT_WEB_HOST}).")
    coach_cmd.add_argument("--port", type=int, default=DEFAULT_WEB_PORT, help=f"Porta (padrão: {DEFAULT_WEB_PORT}).")
    coach_cmd.add_argument("--no-open", dest="no_open", action="store_true", help="Não abre o navegador automaticamente.")

    return parser


def _print_available_players(demo_path: Path) -> None:
    try:
        roster = extract_players_from_demo(demo_path)
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException:
        return
    if roster:
        print(format_players_table(roster, title="Jogadores detectados na demo:"), file=sys.stderr)


def _resolve_demo_focus_sid(
    demo_path: Path,
    args: argparse.Namespace,
    *,
    action_label: str,
) -> str | None:
    focus_sid = getattr(args, "focus_steamid", None)
    player_query = getattr(args, "player", None)
    select_player = bool(getattr(args, "select_player", False))
    aliases_path = getattr(args, "aliases", None)

    if not (focus_sid or player_query or select_player):
        print(
            f"Erro: informe --player <nick>, --focus-steamid <steamid64> ou --select-player ao {action_label} um arquivo .dem.",
            file=sys.stderr,
        )
        _print_available_players(demo_path)
        return None

    aliases = load_player_aliases(aliases_path)
    if player_query or select_player:
        roster = extract_players_from_demo(demo_path)
        chosen = resolve_player(
            roster,
            query=player_query,
            focus_steamid=focus_sid,
            select_interactive=select_player,
            aliases=aliases,
        )
        return chosen.steamid64

    try:
        roster = extract_players_from_demo(demo_path)
    except IntegrityError:
        return str(focus_sid)

    if roster:
        chosen = resolve_player(roster, focus_steamid=focus_sid, aliases=aliases)
        return chosen.steamid64
    return str(focus_sid)


def _validate_payload_player_selection(
    payload: MatchPayload,
    args: argparse.Namespace,
) -> None:
    focus_sid = getattr(args, "focus_steamid", None)
    player_query = getattr(args, "player", None)
    select_player = bool(getattr(args, "select_player", False))
    aliases_path = getattr(args, "aliases", None)
    if not (focus_sid or player_query or select_player):
        return

    aliases = load_player_aliases(aliases_path)
    roster = extract_players_from_payload(payload)
    chosen = resolve_player(
        roster,
        query=player_query,
        focus_steamid=focus_sid,
        select_interactive=select_player,
        aliases=aliases,
    )
    if chosen.steamid64 != payload.meta.focus_steamid:
        raise PlayerResolutionError(
            f"O payload JSON informado foi extraído para o jogador foco '{payload.meta.focus_steamid}', "
            f"não para '{chosen.name}' ({chosen.steamid64}). Informe o arquivo .dem original com "
            f"--player \"{chosen.name}\" para analisá-lo.",
            roster,
        )


def _handle_parse(args: argparse.Namespace) -> int:
    focus_sid = _resolve_demo_focus_sid(args.demo, args, action_label="extrair")
    if focus_sid is None:
        return 2

    payload = parse_demo(args.demo, focus_steamid=focus_sid)
    indent = None if args.indent <= 0 else args.indent
    json_text = payload.model_dump_json(indent=indent)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json_text + "\n", encoding="utf-8")
        if args.reconcile:
            report = build_reconciliation(payload)
            print(format_reconciliation_table(report))
    else:
        print(json_text)
        if args.reconcile:
            report = build_reconciliation(payload)
            print("\n" + format_reconciliation_table(report), file=sys.stderr)

    return 0


def _handle_reconcile(args: argparse.Namespace) -> int:
    path: Path = args.input_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    if path.suffix.lower() == ".json":
        payload = MatchPayload.model_validate_json(path.read_text(encoding="utf-8"))
        _validate_payload_player_selection(payload, args)
    else:
        focus_sid = _resolve_demo_focus_sid(path, args, action_label="reconciliar")
        if focus_sid is None:
            return 2
        payload = parse_demo(path, focus_steamid=focus_sid)

    report = build_reconciliation(payload)
    print(format_reconciliation_table(report))
    return 0


def _handle_players(args: argparse.Namespace) -> int:
    path: Path = args.input_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    if path.suffix.lower() == ".json":
        payload = MatchPayload.model_validate_json(path.read_text(encoding="utf-8"))
        roster = extract_players_from_payload(payload)
    else:
        roster = extract_players_from_demo(path)

    indent = None if args.indent <= 0 else args.indent
    json_text = json.dumps(
        [entry.model_dump() for entry in roster],
        indent=indent,
        ensure_ascii=False,
    )
    table_text = format_players_table(
        roster,
        numbered=False,
        title=f"Jogadores da partida ({len(roster)}):",
    )

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json_text + "\n", encoding="utf-8")
        print(table_text)
    elif args.json:
        print(json_text)
    else:
        print(table_text)
    return 0


def _handle_validate(args: argparse.Namespace) -> int:
    path: Path = args.json_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    payload = MatchPayload.model_validate_json(path.read_text(encoding="utf-8"))
    print(
        f"OK: schema_version={payload.schema_version}, map={payload.meta.map}, "
        f"rounds={payload.meta.rounds_total}, kills={len(payload.kills)}, "
        f"shots={len(payload.shots)}, engagements={len(payload.engagements)}, utility={len(payload.utility)}"
    )
    return 0


def _handle_schema(args: argparse.Namespace) -> int:
    target = getattr(args, "target", "match")
    schema_factories = {
        "match": export_json_schema,
        "diagnostic": export_diagnostic_json_schema,
        "catalog": export_catalog_json_schema,
        "recommendation": export_recommendation_json_schema,
        "bundle": export_bundle_json_schema,
        "summary": export_summary_json_schema,
        "insights": export_insights_json_schema,
        "signals": export_demo_signals_json_schema,
        "combat": export_combat_signals_json_schema,
        "economy": export_economy_signals_json_schema,
        "steam": export_steam_context_json_schema,
    }
    schema_obj = schema_factories[target]()
    schema_text = json.dumps(schema_obj, indent=2, ensure_ascii=False)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(schema_text + "\n", encoding="utf-8")
    else:
        print(schema_text)
    return 0


def _handle_diagnose(args: argparse.Namespace) -> int:
    path: Path = args.input_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    if path.suffix.lower() == ".json":
        payload = MatchPayload.model_validate_json(path.read_text(encoding="utf-8"))
        _validate_payload_player_selection(payload, args)
    else:
        focus_sid = _resolve_demo_focus_sid(path, args, action_label="diagnosticar")
        if focus_sid is None:
            return 2
        payload = parse_demo(path, focus_steamid=focus_sid)

    report = diagnose_match(payload)
    indent = None if args.indent <= 0 else args.indent

    insights = None
    demo_signals = None
    combat_signals = None
    economy_signals = None
    steam_context = None
    if args.with_recommendations or not args.no_context:
        insights, demo_signals, combat_signals, economy_signals, steam_context = (
            _collect_auxiliary_layers(
                path,
                payload,
                report,
                demo_path=args.demo,
                steam_api_key=args.steam_api_key,
                no_steam=args.no_steam,
            )
        )

    rec_report = None
    if args.with_recommendations or not args.no_recommendations:
        catalog = load_catalog(args.catalog) if args.catalog is not None else load_catalog()
        rec_report = build_recommendations(report, catalog=catalog)

    if args.with_recommendations:
        assert rec_report is not None
        assert insights is not None
        out_model: DiagnosticReport | DiagnoseBundle = DiagnoseBundle(
            diagnostic=report,
            recommendations=rec_report,
            insights=insights,
            demo_signals=demo_signals,
            combat_signals=combat_signals,
            economy_signals=economy_signals,
            steam_context=steam_context,
        )
        json_text = out_model.model_dump_json(indent=indent)
    else:
        json_text = report.model_dump_json(indent=indent)

    if args.output is not None:
        _write_json_output(args.output, json_text)
        print(format_diagnostic_report(report))
        if not args.no_context and insights is not None:
            print("")
            print(format_contextual_insights(insights))
        if not args.no_context and demo_signals is not None:
            print("")
            print(format_demo_signals(demo_signals))
        if not args.no_context and combat_signals is not None:
            print("")
            print(format_combat_signals(combat_signals))
        if not args.no_context and economy_signals is not None:
            print("")
            print(format_economy_signals(economy_signals))
        if not args.no_context and steam_context is not None:
            print("")
            print(format_steam_context(steam_context))
        if not args.no_recommendations and rec_report is not None:
            print("")
            print(format_recommendations(rec_report, include_header=False))
    elif args.json:
        print(json_text)
    else:
        print(format_diagnostic_report(report))
        if not args.no_context and insights is not None:
            print("")
            print(format_contextual_insights(insights))
        if not args.no_context and demo_signals is not None:
            print("")
            print(format_demo_signals(demo_signals))
        if not args.no_context and combat_signals is not None:
            print("")
            print(format_combat_signals(combat_signals))
        if not args.no_context and economy_signals is not None:
            print("")
            print(format_economy_signals(economy_signals))
        if not args.no_context and steam_context is not None:
            print("")
            print(format_steam_context(steam_context))
        if not args.no_recommendations and rec_report is not None:
            print("")
            print(format_recommendations(rec_report, include_header=False))

    return 0


def _handle_recommend(args: argparse.Namespace) -> int:
    path: Path = args.input_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    payload: MatchPayload | None = None
    existing_bundle: DiagnoseBundle | None = None
    if path.suffix.lower() == ".json":
        raw_text = path.read_text(encoding="utf-8-sig")
        raw_obj = json.loads(raw_text)
        if isinstance(raw_obj, dict) and "bundle_schema_version" in raw_obj:
            existing_bundle = DiagnoseBundle.model_validate(raw_obj)
            diag_report = existing_bundle.diagnostic
            if args.focus_steamid and args.focus_steamid.strip() != diag_report.meta.focus_steamid:
                raise PlayerResolutionError(
                    f"O DiagnoseBundle foi gerado para '{diag_report.meta.focus_steamid}', "
                    f"não para '{args.focus_steamid}'."
                )
            if args.player or args.select_player:
                raise PlayerResolutionError(
                    "Resolução por nickname (--player/--select-player) exige MatchPayload .json ou replay .dem "
                    f"(este arquivo contém DiagnoseBundle do SteamID '{diag_report.meta.focus_steamid}')."
                )
        elif isinstance(raw_obj, dict) and "diagnostic_schema_version" in raw_obj:
            diag_report = DiagnosticReport.model_validate(raw_obj)
            if args.focus_steamid and args.focus_steamid.strip() != diag_report.meta.focus_steamid:
                raise PlayerResolutionError(
                    f"O DiagnosticReport foi gerado para '{diag_report.meta.focus_steamid}', "
                    f"não para '{args.focus_steamid}'."
                )
            if args.player or args.select_player:
                raise PlayerResolutionError(
                    "Resolução por nickname (--player/--select-player) exige MatchPayload .json ou replay .dem "
                    f"(este arquivo contém apenas DiagnosticReport do SteamID '{diag_report.meta.focus_steamid}')."
                )
        else:
            payload = MatchPayload.model_validate(raw_obj)
            _validate_payload_player_selection(payload, args)
            diag_report = diagnose_match(payload)
    else:
        focus_sid = _resolve_demo_focus_sid(path, args, action_label="recomendar")
        if focus_sid is None:
            return 2
        payload = parse_demo(path, focus_steamid=focus_sid)
        diag_report = diagnose_match(payload)

    catalog = load_catalog(args.catalog) if args.catalog is not None else load_catalog()
    rec_report = build_recommendations(
        diag_report,
        catalog=catalog,
        max_items_per_priority=args.max_per_priority,
    )

    indent = None if args.indent <= 0 else args.indent
    if args.bundle:
        insights, demo_signals, combat_signals, economy_signals, steam_context = (
            _collect_auxiliary_layers(
                path,
                payload,
                diag_report,
                demo_path=args.demo,
                steam_api_key=args.steam_api_key,
                no_steam=args.no_steam,
            )
        )
        if existing_bundle is not None:
            insights = insights or existing_bundle.insights
            demo_signals = demo_signals or existing_bundle.demo_signals
            combat_signals = combat_signals or existing_bundle.combat_signals
            economy_signals = economy_signals or existing_bundle.economy_signals
            steam_context = steam_context or existing_bundle.steam_context
        out_bundle = DiagnoseBundle(
            diagnostic=diag_report,
            recommendations=rec_report,
            insights=insights,
            demo_signals=demo_signals,
            combat_signals=combat_signals,
            economy_signals=economy_signals,
            steam_context=steam_context,
        )
        json_text = out_bundle.model_dump_json(indent=indent)
    else:
        json_text = rec_report.model_dump_json(indent=indent)

    if args.output is not None:
        _write_json_output(args.output, json_text)
        print(format_recommendations(rec_report, include_header=True))
    elif args.json:
        print(json_text)
    else:
        print(format_recommendations(rec_report, include_header=True))

    return 0


def _handle_summary(args: argparse.Namespace) -> int:
    reports = load_summary_inputs(args.inputs)
    summary = summarize_diagnostics(
        reports,
        recurrence_min_matches=args.min_recurrence,
        deduplicate=not args.no_dedupe,
        focus_steamid=args.focus_steamid,
    )
    indent = None if args.indent <= 0 else args.indent
    json_text = summary.model_dump_json(indent=indent)

    if args.output is not None:
        _write_json_output(args.output, json_text)
        print(format_multi_match_summary(summary))
    elif args.json:
        print(json_text)
    else:
        print(format_multi_match_summary(summary))

    return 0


def _handle_signals(args: argparse.Namespace) -> int:
    path: Path = args.demo_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    focus_sid = _resolve_demo_focus_sid(path, args, action_label="analisar sinais de")
    if focus_sid is None:
        return 2

    signals_report = analyze_demo_signals_from_file(path, focus_sid)
    indent = None if args.indent <= 0 else args.indent
    json_text = signals_report.model_dump_json(indent=indent)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json_text + "\n", encoding="utf-8")
        print(format_demo_signals(signals_report))
    elif args.json:
        print(json_text)
    else:
        print(format_demo_signals(signals_report))
    return 0


def _handle_combat(args: argparse.Namespace) -> int:
    path: Path = args.demo_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    focus_sid = _resolve_demo_focus_sid(path, args, action_label="analisar combate de")
    if focus_sid is None:
        return 2

    combat_report = analyze_combat_signals_from_file(path, focus_sid)
    indent = None if args.indent <= 0 else args.indent
    json_text = combat_report.model_dump_json(indent=indent)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json_text + "\n", encoding="utf-8")
        print(format_combat_signals(combat_report))
    elif args.json:
        print(json_text)
    else:
        print(format_combat_signals(combat_report))
    return 0


def _handle_economy(args: argparse.Namespace) -> int:
    path: Path = args.demo_path
    if not path.is_file():
        print(f"Erro: arquivo não encontrado: {path}", file=sys.stderr)
        return 1

    focus_sid = _resolve_demo_focus_sid(path, args, action_label="analisar economia de")
    if focus_sid is None:
        return 2

    economy_report = analyze_economy_signals_from_file(path, focus_sid)
    indent = None if args.indent <= 0 else args.indent
    json_text = economy_report.model_dump_json(indent=indent)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json_text + "\n", encoding="utf-8")
        print(format_economy_signals(economy_report))
    elif args.json:
        print(json_text)
    else:
        print(format_economy_signals(economy_report))
    return 0


def _handle_steam(args: argparse.Namespace) -> int:
    raw_target = str(args.target).strip()
    target_path = Path(raw_target)

    focus_sid: str
    if target_path.suffix.lower() == ".json":
        if not target_path.is_file():
            print(f"Erro: arquivo não encontrado: {target_path}", file=sys.stderr)
            return 1
        raw_obj = json.loads(target_path.read_text(encoding="utf-8"))
        if isinstance(raw_obj, dict) and "bundle_schema_version" in raw_obj:
            bundle = DiagnoseBundle.model_validate(raw_obj)
            focus_sid = bundle.diagnostic.meta.focus_steamid
        elif isinstance(raw_obj, dict) and "diagnostic_schema_version" in raw_obj:
            diag = DiagnosticReport.model_validate(raw_obj)
            focus_sid = diag.meta.focus_steamid
        else:
            payload = MatchPayload.model_validate(raw_obj)
            if args.focus_steamid or args.player or args.select_player:
                aliases = load_player_aliases(args.aliases)
                roster = extract_players_from_payload(payload)
                chosen = resolve_player(
                    roster,
                    query=args.player,
                    focus_steamid=args.focus_steamid,
                    select_interactive=args.select_player,
                    aliases=aliases,
                )
                focus_sid = chosen.steamid64
            else:
                focus_sid = payload.meta.focus_steamid
    elif target_path.suffix.lower() == ".dem":
        if not target_path.is_file():
            print(f"Erro: arquivo não encontrado: {target_path}", file=sys.stderr)
            return 1
        resolved = _resolve_demo_focus_sid(
            target_path, args, action_label="consultar na Steam para"
        )
        if resolved is None:
            return 2
        focus_sid = resolved
    else:
        focus_sid = raw_target

    ctx = fetch_steam_player_context(focus_sid, api_key=args.steam_api_key)
    indent = None if args.indent <= 0 else args.indent
    json_text = ctx.model_dump_json(indent=indent)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json_text + "\n", encoding="utf-8")
        print(format_steam_context(ctx))
    elif args.json:
        print(json_text)
    else:
        print(format_steam_context(ctx))
    return 0


def _expand_ingest_inputs(inputs: Sequence[Path]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for item in inputs:
        if item.is_dir():
            candidates = sorted(
                p for p in item.iterdir() if p.is_file() and p.suffix.lower() in (".json", ".dem")
            )
        elif item.is_file():
            candidates = [item]
        else:
            raise FileNotFoundError(f"Entrada não encontrada: {item}")
        for cand in candidates:
            resolved = cand.resolve()
            if resolved not in seen:
                seen.add(resolved)
                files.append(cand)
    return files


def _handle_db_ingest(args: argparse.Namespace) -> int:
    files = _expand_ingest_inputs(args.inputs)
    counts = IngestCounts()
    with LocalMatchStore(args.db) as store:
        for path in files:
            suffix = path.suffix.lower()
            if suffix == ".dem":
                focus_sid = _resolve_demo_focus_sid(path, args, action_label="ingerir")
                if focus_sid is None:
                    return 2
                payload = parse_demo(path, focus_steamid=focus_sid)
                report = diagnose_match(payload)
                insights, demo_sig, combat_sig, econ_sig, steam_ctx = _collect_auxiliary_layers(
                    path,
                    payload,
                    report,
                    demo_path=None,
                    steam_api_key=args.steam_api_key,
                    no_steam=args.no_steam,
                )
                bundle = DiagnoseBundle(
                    diagnostic=report,
                    recommendations=build_recommendations(report),
                    insights=insights,
                    demo_signals=demo_sig,
                    combat_signals=combat_sig,
                    economy_signals=econ_sig,
                    steam_context=steam_ctx,
                )
                name = next(
                    (p.name for p in payload.players if p.sid == payload.meta.focus_steamid), None
                )
                counts.register(store.ingest(bundle, player_name=name))
                continue

            try:
                loaded = load_summary_input(path)
            except (ValueError, ValidationError) as exc:
                print(f"Aviso: ignorado '{path}': {exc}", file=sys.stderr)
                counts.register("ignored")
                continue
            counts.register(store.ingest(loaded))
        total = store.count()
    print(
        f"Ingestão concluída: {counts.inserted} inserido(s), {counts.updated} atualizado(s), "
        f"{counts.ignored} ignorado(s) | Total no banco: {total} ({args.db or DEFAULT_DB_PATH})"
    )
    return 0


def _handle_db_list(args: argparse.Namespace) -> int:
    with LocalMatchStore(args.db, create=False) as store:
        records = store.list_matches(
            focus_steamid=args.focus_steamid,
            map_name=args.map_name,
            ruleset_version=args.ruleset_version,
        )
    if args.json:
        indent = None if args.indent <= 0 else args.indent
        print(json.dumps([r.model_dump(mode="json") for r in records], indent=indent, ensure_ascii=False))
    else:
        print(format_stored_matches(records))
    return 0


def _handle_db_summary(args: argparse.Namespace) -> int:
    with LocalMatchStore(args.db, create=False) as store:
        items = store.load_reports_for_summary(
            focus_steamid=args.focus_steamid,
            map_name=args.map_name,
            ruleset_version=args.ruleset_version,
        )
    if not items:
        raise ValueError("Nenhuma partida armazenada para os filtros informados.")
    summary = summarize_diagnostics(items, recurrence_min_matches=args.recurrence_min_matches)
    indent = None if args.indent <= 0 else args.indent
    json_text = summary.model_dump_json(indent=indent)
    if args.output is not None:
        _write_json_output(args.output, json_text)
        print(format_multi_match_summary(summary))
    elif args.json:
        print(json_text)
    else:
        print(format_multi_match_summary(summary))
    return 0


def _handle_db(args: argparse.Namespace) -> int:
    if args.db_command == "ingest":
        return _handle_db_ingest(args)
    if args.db_command == "list":
        return _handle_db_list(args)
    return _handle_db_summary(args)


def _handle_coach(args: argparse.Namespace) -> int:
    run_nicegui_app(
        args.db,
        host=args.host,
        port=args.port,
        open_browser=not args.no_open,
    )
    return 0


def _handle_web(args: argparse.Namespace) -> int:
    if getattr(args, "ui", "stdlib") == "nicegui":
        return _handle_coach(args)
    server = create_web_server(args.db, host=args.host, port=args.port)
    try:
        url = server.url
        if args.host not in ("127.0.0.1", "localhost", "::1"):
            print(
                f"Aviso: servidor ouvindo em '{args.host}' (fora do loopback); a interface não tem autenticação.",
                file=sys.stderr,
            )
        print(f"Interface web local em {url} (Ctrl+C para encerrar)", flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nServidor encerrado.")
    finally:
        server.server_close()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada principal da CLI cs2-agent."""
    parser = _build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        if args.command == "parse":
            return _handle_parse(args)
        if args.command == "reconcile":
            return _handle_reconcile(args)
        if args.command == "players":
            return _handle_players(args)
        if args.command == "validate":
            return _handle_validate(args)
        if args.command == "schema":
            return _handle_schema(args)
        if args.command == "diagnose":
            return _handle_diagnose(args)
        if args.command == "recommend":
            return _handle_recommend(args)
        if args.command == "summary":
            return _handle_summary(args)
        if args.command == "signals":
            return _handle_signals(args)
        if args.command == "combat":
            return _handle_combat(args)
        if args.command == "economy":
            return _handle_economy(args)
        if args.command == "steam":
            return _handle_steam(args)
        if args.command == "db":
            return _handle_db(args)
        if args.command == "web":
            return _handle_web(args)
        if args.command == "coach":
            return _handle_coach(args)
        parser.print_help()
        return 2
    except (IntegrityError, ValidationError, ValueError, RuntimeError, FileNotFoundError, OSError, sqlite3.Error) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
