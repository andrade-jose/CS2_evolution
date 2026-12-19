"""Interface web v1 em NiceGUI com foco em Treinador Pessoal sobre LocalMatchStore."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from cs2_agent.coach_view import (
    COACH_SECTIONS,
    TICK_EXPLANATION,
    CoachBarItem,
    CoachCallout,
    CoachMatchDetail,
    CoachSectionKey,
    CoachTone,
    CoachWorkspaceState,
    build_coach_match_detail,
    build_coach_state,
)
from cs2_agent.storage import DEFAULT_DB_PATH, LocalMatchStore

DEFAULT_COACH_HOST = "127.0.0.1"
DEFAULT_COACH_PORT = 8765

_TONE_BADGE_COLOR: dict[CoachTone, str] = {
    "priority": "negative",
    "attention": "warning",
    "ok": "positive",
    "neutral": "blue-grey-6",
}

_TONE_BORDER: dict[CoachTone, str] = {
    "priority": "border-left: 4px solid #ef4444;",
    "attention": "border-left: 4px solid #f59e0b;",
    "ok": "border-left: 4px solid #10b981;",
    "neutral": "border-left: 4px solid #64748b;",
}

_TONE_BAR_COLOR: dict[CoachTone, str] = {
    "priority": "negative",
    "attention": "warning",
    "ok": "positive",
    "neutral": "primary",
}


def _ensure_nicegui() -> Any:
    try:
        from nicegui import ui  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "NiceGUI não está instalado neste ambiente. "
            "Instale com: pip install \".[web]\" (ou pip install nicegui)."
        ) from exc
    return ui


def _render_bars(ui: Any, title: str, items: tuple[CoachBarItem, ...]) -> None:
    if not items:
        return
    with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4 rounded-xl"):
        ui.label(title).classes("text-sm font-semibold text-slate-200 mb-3")
        for item in items:
            pct_val = max(0.0, min(1.0, float(item.value)))
            color = _TONE_BAR_COLOR.get(item.tone, "primary")
            with ui.column().classes("w-full gap-1 mb-2"):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label(item.label).classes("text-xs text-slate-300")
                    ui.label(item.display).classes("text-xs font-medium text-slate-100")
                ui.linear_progress(value=pct_val, show_value=False, color=color).props("rounded size=8px")
                if item.detail:
                    ui.label(item.detail).classes("text-[11px] text-slate-400")


def _render_callout(
    ui: Any,
    callout: CoachCallout,
    *,
    on_open_match: Any = None,
    compact: bool = False,
) -> None:
    style = _TONE_BORDER.get(callout.tone, "")
    pad = "p-4" if compact else "p-5"
    with ui.card().classes(f"w-full bg-slate-900 border border-slate-800 rounded-xl {pad}").style(style):
        with ui.row().classes("w-full items-center justify-between gap-2 mb-1"):
            ui.label(callout.title).classes("text-base font-bold text-slate-100")
            ui.badge(callout.badge, color=_TONE_BADGE_COLOR.get(callout.tone, "grey")).props("rounded")
        ui.label(callout.diagnosis).classes("text-sm text-slate-300 mb-2")
        with ui.row().classes("items-start gap-2 bg-slate-800/70 rounded-lg p-2.5 w-full"):
            ui.icon("arrow_forward", color="primary").classes("text-base mt-0.5")
            with ui.column().classes("gap-0.5 flex-1"):
                ui.label("O que fazer no próximo jogo").classes("text-[11px] uppercase tracking-wide text-sky-400 font-semibold")
                ui.label(callout.next_step).classes("text-sm text-slate-100")
        if callout.drill and not compact:
            ui.label(f"Treino rápido: {callout.drill}").classes("text-xs text-slate-400 mt-2")
        if callout.evidence_moments:
            with ui.row().classes("flex-wrap gap-1.5 mt-2"):
                for moment in callout.evidence_moments:
                    ui.badge(moment, color="blue-grey-9").classes("text-slate-200 px-2 py-1")
        if on_open_match and callout.target_match_key:
            key = callout.target_match_key
            ui.button(
                "Abrir partida com esses lances",
                icon="open_in_new",
                on_click=lambda k=key: on_open_match(k[0], k[1], k[2]),
            ).props("flat dense color=primary").classes("mt-2")


def _register_coach_page(db_path: Path) -> None:
    ui = _ensure_nicegui()

    @ui.page("/")
    def index_page() -> None:
        ui.dark_mode(True)
        ui.colors(
            primary="#4da3ff",
            secondary="#f0a44b",
            positive="#10b981",
            negative="#ef4444",
            warning="#f59e0b",
            dark="#0b0f17",
            dark_page="#090d14",
        )

        view_state: dict[str, Any] = {
            "section": "inicio",
            "steamid": None,
            "map": None,
            "detail_key": None,
            "show_audit": False,
        }

        def load_state() -> CoachWorkspaceState:
            with LocalMatchStore(db_path, create=False) as store:
                return build_coach_state(
                    store,
                    selected_steamid=view_state["steamid"],
                    map_name=view_state["map"],
                )

        def load_detail(key: tuple[str, str, str]) -> CoachMatchDetail | None:
            with LocalMatchStore(db_path, create=False) as store:
                return build_coach_match_detail(store, key[0], key[1], key[2])

        with ui.left_drawer(value=True, bordered=True).classes("bg-slate-950 border-r border-slate-800 p-4 gap-4 w-64"):
            with ui.row().classes("items-center gap-2 pb-3 border-b border-slate-800 w-full"):
                ui.icon("track_changes", color="primary").classes("text-2xl")
                with ui.column().classes("gap-0"):
                    ui.label("CS2 Evolution").classes("text-base font-bold text-slate-100 leading-tight")
                    ui.label("Treinador pessoal local").classes("text-[11px] text-slate-400")
            identity_slot = ui.column().classes("w-full gap-2")
            sidebar_nav = ui.column().classes("w-full gap-1")
            with ui.column().classes("mt-auto pt-3 border-t border-slate-800 text-[11px] text-slate-500"):
                ui.label("Local · somente leitura")

        content = ui.column().classes("w-full max-w-6xl mx-auto p-5 gap-4")

        def select_section(sec: CoachSectionKey) -> None:
            view_state["section"] = sec
            view_state["detail_key"] = None
            refresh()

        def open_match(sha: str, sid: str, ruleset: str) -> None:
            view_state["detail_key"] = (sha, sid, ruleset)
            view_state["section"] = "partidas"
            refresh()

        def pick_player(sid: str | None) -> None:
            view_state["steamid"] = sid
            view_state["map"] = None
            view_state["detail_key"] = None
            refresh()

        def pick_map(map_val: str | None) -> None:
            view_state["map"] = map_val
            refresh()

        def render_sidebar(ws: CoachWorkspaceState) -> None:
            identity_slot.clear()
            with identity_slot:
                ui.label("QUEM SOU EU").classes("text-[11px] font-semibold tracking-wider text-slate-400 px-1")
                if ws.players:
                    opts = {p.steamid: f"{p.display_name} ({p.matches_count})" for p in ws.players}
                    ui.select(
                        options=opts,
                        value=ws.selected_steamid,
                        label="Seu perfil",
                        on_change=lambda e: pick_player(e.value),
                    ).props("outlined dense dark").classes("w-full")
                if ws.selected_steamid and ws.available_maps:
                    map_opts: dict[str, str] = {"": "Todos os mapas"}
                    for mp in ws.available_maps:
                        map_opts[mp] = mp
                    ui.select(
                        options=map_opts,
                        value=ws.selected_map or "",
                        label="Mapa",
                        on_change=lambda e: pick_map(e.value or None),
                    ).props("outlined dense dark").classes("w-full")

            sidebar_nav.clear()
            with sidebar_nav:
                ui.label("TREINAMENTO").classes("text-[11px] font-semibold tracking-wider text-slate-400 px-1 mb-1")
                for key, label, icon_name in COACH_SECTIONS:
                    is_active = view_state["section"] == key
                    btn_props = "unelevated align=left" if is_active else "flat align=left"
                    btn_color = "primary" if is_active else "grey-4"
                    ui.button(
                        label,
                        icon=icon_name,
                        on_click=lambda k=key: select_section(k),
                    ).props(f"{btn_props} no-caps color={btn_color}").classes("w-full rounded-lg")

                ui.separator().classes("my-3 bg-slate-800")
                ui.switch(
                    "Dados brutos / auditoria",
                    value=view_state["show_audit"],
                    on_change=lambda e: (view_state.update({"show_audit": bool(e.value)}), refresh()),
                ).classes("text-xs text-slate-400")

        def render_identity_gate(ws: CoachWorkspaceState) -> None:
            ui.label("Antes de começar: quem é você?").classes("text-2xl font-bold text-slate-100")
            ui.label(
                "Encontramos mais de um jogador no seu histórico local. "
                "Escolha o seu perfil para que o treinador avalie apenas o seu jogo, sem misturar estatísticas."
            ).classes("text-sm text-slate-300 mb-2")
            with ui.row().classes("w-full grid grid-cols-1 md:grid-cols-2 gap-3"):
                for p in ws.players:
                    with ui.card().classes(
                        "bg-slate-900 border border-slate-700 hover:border-sky-400 cursor-pointer p-4 rounded-xl"
                    ).on("click", lambda sid=p.steamid: pick_player(sid)):
                        with ui.row().classes("items-center justify-between w-full"):
                            with ui.column().classes("gap-0.5"):
                                ui.label(p.display_name).classes("text-lg font-bold text-slate-100")
                                ui.label(f"{p.matches_count} partida(s) · {', '.join(p.maps)}").classes("text-xs text-slate-400")
                            ui.button(
                                "Sou eu",
                                icon="person",
                                on_click=lambda sid=p.steamid: pick_player(sid),
                            ).props("unelevated dense color=primary no-caps")

        def render_overview(ws: CoachWorkspaceState) -> None:
            ui.label(f"Olá, {ws.selected_player_label}").classes("text-2xl font-bold text-slate-100")
            ui.label("Seu resumo de evolução focado no que você controla dentro do round.").classes("text-sm text-slate-400")
            if ws.headline_callout:
                _render_callout(ui, ws.headline_callout, on_open_match=open_match)

            ui.label("Seu impacto individual").classes("text-xs uppercase tracking-wider text-slate-400 font-semibold mt-2")
            with ui.row().classes("w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3"):
                for kpi in ws.primary_kpis:
                    with ui.card().classes("bg-slate-900 border border-slate-800 p-4 rounded-xl"):
                        with ui.row().classes("items-center justify-between w-full"):
                            ui.label(kpi.label).classes("text-xs text-slate-400 font-medium")
                            ui.badge(kpi.badge, color=_TONE_BADGE_COLOR.get(kpi.tone, "grey")).classes("text-[10px]")
                        ui.label(kpi.value).classes("text-3xl font-bold text-slate-100 my-1")
                        ui.label(kpi.hint).classes("text-xs text-slate-400")

            # Win Rate rebaixado para contexto secundário de equipe
            with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 p-3.5 rounded-xl"):
                ui.label("Contexto de equipe (secundário)").classes("text-[11px] uppercase tracking-wider text-slate-400 font-semibold")
                with ui.row().classes("flex-wrap gap-6 mt-1 text-sm text-slate-300"):
                    ui.label(ws.team_context.get("score", ""))
                    ui.label(ws.team_context.get("kda", ""))
                    ui.label(ws.team_context.get("matches", ""))
                ui.label(ws.team_context.get("note", "")).classes("text-xs text-slate-500 mt-1")

            if ws.data_notes:
                with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 p-3.5 rounded-xl"):
                    ui.label("Sobre a quantidade de dados").classes("text-xs font-semibold text-slate-300")
                    for n in ws.data_notes:
                        ui.label(f"• {n}").classes("text-xs text-slate-400")

        def render_training(ws: CoachWorkspaceState) -> None:
            ui.label("Plano de Treino").classes("text-2xl font-bold text-slate-100")
            ui.label("Trabalhe um hábito por vez — foque primeiro no topo da lista.").classes("text-sm text-slate-400")
            if not ws.training_plan:
                if ws.headline_callout:
                    _render_callout(ui, ws.headline_callout)
                return
            for item in ws.training_plan:
                _render_callout(ui, item, on_open_match=open_match)

        def render_combat(ws: CoachWorkspaceState) -> None:
            ui.label("Combate & Mira").classes("text-2xl font-bold text-slate-100")
            ui.label("Como seus duelos e sua altura de mira estão se comportando.").classes("text-sm text-slate-400")
            for item in ws.combat_highlights:
                _render_callout(ui, item, compact=True)
            with ui.row().classes("w-full grid grid-cols-1 md:grid-cols-2 gap-3"):
                _render_bars(ui, "Troca de dano por round", ws.combat_bars.get("adr", ()))
                _render_bars(ui, "Onde seus tiros acertam", ws.combat_bars.get("hitgroups", ()))
                _render_bars(ui, "Desempenho por distância", ws.combat_bars.get("distance", ()))

        def render_economy(ws: CoachWorkspaceState) -> None:
            ui.label("Economia & Granadas").classes("text-2xl font-bold text-slate-100")
            ui.label("Compras em equipe, kit de desarme na defesa (CT) e aproveitamento das utilitárias.").classes("text-sm text-slate-400")
            for item in ws.economy_highlights:
                _render_callout(ui, item, compact=True)
            with ui.row().classes("w-full grid grid-cols-1 md:grid-cols-2 gap-3"):
                _render_bars(ui, "Disciplina de compra e kit CT", ws.economy_bars)
                if ws.utility_breakdown:
                    with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4 rounded-xl"):
                        ui.label("Granadas que sobraram ao morrer").classes("text-sm font-semibold text-slate-200 mb-1")
                        ui.label(ws.utility_summary_sentence).classes("text-xs text-slate-300 mb-3")
                        for b in ws.utility_breakdown:
                            with ui.row().classes("w-full items-center justify-between text-xs text-slate-300"):
                                ui.label(b.label)
                                ui.label(b.display)
                            ui.linear_progress(value=max(0.0, min(1.0, b.value)), show_value=False).props("rounded size=6px")

        def render_map(ws: CoachWorkspaceState) -> None:
            ui.label("Leitura de Mapa / Rotação").classes("text-2xl font-bold text-slate-100")
            ui.label("Separando o que é movimento coletivo do time das regiões onde você mais corre risco.").classes("text-sm text-slate-400")
            with ui.row().classes("w-full grid grid-cols-1 md:grid-cols-2 gap-3"):
                _render_bars(ui, "Ritmo na defesa (CT) vs ataque (T)", ws.map_side_bars)
                with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4 rounded-xl"):
                    ui.label("Contexto coletivo do time").classes("text-sm font-semibold text-slate-200 mb-2")
                    if ws.map_team_context:
                        for line in ws.map_team_context:
                            ui.label(f"• {line}").classes("text-sm text-slate-300 mb-1")
                    else:
                        ui.label("Ainda não há dados coletivos suficientes para este mapa.").classes("text-xs text-slate-400")
            if ws.map_zones:
                ui.label("Regiões individuais de atenção").classes("text-xs uppercase tracking-wider text-slate-400 font-semibold mt-2")
                for z in ws.map_zones:
                    _render_callout(ui, z, compact=True)

        def render_matches_list(ws: CoachWorkspaceState) -> None:
            ui.label("Partidas").classes("text-2xl font-bold text-slate-100")
            ui.label("Escolha uma partida para rever o que aconteceu e os lances do replay.").classes("text-sm text-slate-400")
            with ui.row().classes("w-full grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3"):
                for mc in ws.match_cards:
                    with ui.card().classes(
                        "bg-slate-900 border border-slate-800 hover:border-sky-400 cursor-pointer p-4 rounded-xl"
                    ).on(
                        "click",
                        lambda c=mc: open_match(c.demo_sha256, c.focus_steamid, c.ruleset_version),
                    ):
                        with ui.row().classes("items-center justify-between w-full"):
                            ui.label(mc.map_name).classes("text-lg font-bold text-slate-100")
                            ui.badge(
                                "Completa" if mc.has_full_analysis else "Básica",
                                color="primary" if mc.has_full_analysis else "grey-7",
                            )
                        ui.label(f"Placar de equipe {mc.score_label} · {mc.rounds_label}").classes("text-xs text-slate-400")
                        ui.label(f"{mc.kda_label} (K/D {mc.kd_value})").classes("text-sm text-slate-200 my-1")
                        with ui.row().classes("flex-wrap gap-1 mt-1"):
                            if mc.focus_tags:
                                for ft in mc.focus_tags:
                                    ui.badge(ft, color="warning").classes("text-[10px]")
                            else:
                                ui.badge("Sem alertas fortes", color="positive").classes("text-[10px]")

        def render_match_detail(detail: CoachMatchDetail) -> None:
            ui.button(
                "Voltar às partidas",
                icon="arrow_back",
                on_click=lambda: (view_state.update({"detail_key": None}), refresh()),
            ).props("flat dense no-caps color=primary")
            ui.label(f"{detail.map_name} · {detail.player_label}").classes("text-2xl font-bold text-slate-100")
            ui.label(f"{detail.headline}").classes("text-base text-slate-200")
            ui.label(f"{detail.kda_label} · {detail.score_context}").classes("text-xs text-slate-400")
            ui.label(detail.moments_note).classes("text-xs text-sky-300/90 bg-sky-950/40 border border-sky-900/60 rounded-lg p-2.5")

            for item in detail.focus_items:
                _render_callout(ui, item)

            with ui.row().classes("w-full grid grid-cols-1 md:grid-cols-2 gap-3"):
                _render_bars(ui, "Equilíbrio defesa (CT) vs ataque (T)", detail.side_context)
                with ui.card().classes("w-full bg-slate-900 border border-slate-800 p-4 rounded-xl"):
                    ui.label("Leitura rápida da partida").classes("text-sm font-semibold text-slate-200 mb-2")
                    for grp in (detail.combat_notes, detail.economy_notes, detail.map_notes):
                        for line in grp:
                            ui.label(f"• {line}").classes("text-xs text-slate-300 mb-1")

            if detail.recommendations:
                ui.label("Materiais sugeridos").classes("text-sm font-semibold text-slate-200 mt-2")
                with ui.row().classes("w-full grid grid-cols-1 md:grid-cols-2 gap-3"):
                    for rec in detail.recommendations:
                        with ui.card().classes("bg-slate-900 border border-slate-800 p-4 rounded-xl"):
                            ui.badge(rec["rule_short"], color="primary").classes("text-[10px] mb-1")
                            if rec["url"]:
                                ui.link(rec["title"], rec["url"], new_tab=True).classes("text-sm font-semibold text-sky-400")
                            else:
                                ui.label(rec["title"]).classes("text-sm font-semibold text-slate-100")
                            ui.label(rec["practical_focus"]).classes("text-xs text-slate-300 mt-1")
                            ui.label(rec["when_to_apply"]).classes("text-[11px] text-slate-400 mt-1")

            if view_state["show_audit"]:
                with ui.expansion("Dados brutos / auditoria", value=True).classes("w-full bg-slate-950 border border-slate-800 rounded-xl mt-2"):
                    ui.code(json.dumps(detail.technical_audit, indent=2, ensure_ascii=False), language="json").classes("w-full")

        def refresh() -> None:
            ws = load_state()
            render_sidebar(ws)
            content.clear()
            with content:
                if not ws.has_matches:
                    ui.label("Seu histórico ainda está vazio").classes("text-2xl font-bold text-slate-100")
                    ui.label("Ingira uma demo para o treinador começar a analisar seu jogo:").classes("text-sm text-slate-300")
                    ui.code("cs2-agent db ingest <arquivo.dem ou pasta>")
                    return
                if ws.needs_player_selection:
                    render_identity_gate(ws)
                    return
                if view_state["detail_key"] is not None:
                    detail = load_detail(view_state["detail_key"])
                    if detail is not None:
                        render_match_detail(detail)
                        return
                sec = view_state["section"]
                if sec == "inicio":
                    render_overview(ws)
                elif sec == "treino":
                    render_training(ws)
                elif sec == "combate":
                    render_combat(ws)
                elif sec == "economia":
                    render_economy(ws)
                elif sec == "mapa":
                    render_map(ws)
                else:
                    render_matches_list(ws)

                if view_state["show_audit"] and ws.technical_audit:
                    with ui.expansion("Dados brutos / auditoria", value=False).classes("w-full bg-slate-950 border border-slate-800 rounded-xl mt-4"):
                        ui.code(json.dumps(ws.technical_audit, indent=2, ensure_ascii=False), language="json").classes("w-full")

        refresh()


def run_nicegui_app(
    db_path: str | Path | None = None,
    *,
    host: str = DEFAULT_COACH_HOST,
    port: int = DEFAULT_COACH_PORT,
    open_browser: bool = True,
) -> None:
    """Valida o SQLite local e inicia o servidor NiceGUI da interface de coach."""
    if not 0 <= int(port) <= 65535:
        raise ValueError(f"Porta inválida: {port} (use 0-65535).")
    resolved = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    with LocalMatchStore(resolved, create=False):
        pass
    ui = _ensure_nicegui()
    _register_coach_page(resolved)
    ui.run(
        host=host,
        port=int(port),
        title="CS2 Evolution — Treinador Pessoal",
        dark=True,
        show=open_browser,
        reload=False,
    )
