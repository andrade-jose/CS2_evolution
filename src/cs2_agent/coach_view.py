"""Camada pura de visão de Treinador Pessoal sobre LocalMatchStore e MultiMatchSummary."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from cs2_agent.diagnostic_schema import DiagnosticReport
from cs2_agent.recommendations import DiagnoseBundle
from cs2_agent.storage import LocalMatchStore, StoredMatchRecord
from cs2_agent.summary import MultiMatchSummary, summarize_diagnostics

CoachSectionKey = Literal["inicio", "treino", "combate", "economia", "partidas", "mapa"]
CoachTone = Literal["priority", "attention", "ok", "neutral"]

COACH_SECTIONS: tuple[tuple[CoachSectionKey, str, str], ...] = (
    ("inicio", "Início do Coach", "home"),
    ("treino", "Plano de Treino", "school"),
    ("combate", "Combate & Mira", "gps_fixed"),
    ("economia", "Economia & Granadas", "savings"),
    ("partidas", "Partidas", "sports_esports"),
    ("mapa", "Leitura de Mapa / Rotação", "map"),
)

TICK_EXPLANATION = (
    "Cada número de frame (tick) aponta o instante exato dentro do round no replay do CS2 "
    "(em partidas de 64 ticks, 64 frames equivalem a 1 segundo)."
)

_RULE_COACH_COPY: dict[str, dict[str, str]] = {
    "RULE-MOV-001": {
        "title": "Você está atirando antes de parar",
        "short": "Parada antes do tiro",
        "why": "Quando você dispara ainda deslizando, a bala foge da mira mesmo mirando certo.",
        "action": "No próximo jogo, toque rapidamente a tecla de lado oposta para travar os pés antes de abrir o primeiro tiro de rifle.",
        "drill": "5 min de aquecimento: dê 1 strafe curto, pare seco e dispare rajadas de 3 balas na cabeça.",
    },
    "RULE-TRD-001": {
        "title": "Você está morrendo isolado, sem troca",
        "short": "Jogo em dupla e trocas",
        "why": "Quando você entra longe do companheiro, o inimigo te elimina de graça e o time fica com um a menos.",
        "action": "No próximo jogo, antes de puxar o gatilho ou avançar, olhe o radar e confirme se há um aliado a 1–2 segundos para vingar seu duelo.",
        "drill": "Combine em voz com um colega: um abre o ângulo, o segundo acompanha colado pronto para cobrar o abate.",
    },
    "RULE-OPN-001": {
        "title": "Primeiros duelos estão custando caro",
        "short": "Duelos de abertura",
        "why": "Perder o primeiro confronto do round coloca seu time em desvantagem logo no começo.",
        "action": "No próximo jogo, evite abrir o primeiro ângulo no seco: peça uma flash de apoio ou espere informação antes de se expor.",
        "drill": "Escolha um ponto favorito do mapa e só dispute a abertura quando tiver utilitária ou vantagem de posicionamento.",
    },
    "RULE-UTL-001": {
        "title": "Suas flashes estão atrapalhando o próprio time",
        "short": "Uso de flash em equipe",
        "why": "Cegar companheiros na hora do avanço quebra a entrada e deixa aliados indefesos.",
        "action": "No próximo jogo, avise 'flashando' antes de soltar ou use flashes curtas que estourem atrás da linha do seu time.",
        "drill": "Treine 2 flashes simples (pop-flash) para o seu mapa mais jogado sem cegar quem está entrando.",
    },
    "RULE-ECO-001": {
        "title": "Compras fora de ritmo estão quebrando o caixa",
        "short": "Disciplina de compra",
        "why": "Gastar sozinho quando o time segura dinheiro atrasa a compra completa dos próximos rounds.",
        "action": "No próximo jogo, sempre pergunte 'vamos comprar ou segurar?' nos primeiros 5 segundos e acompanhe o plano da equipe.",
        "drill": "Em rounds perdidos, defina um valor mínimo de sobra com o time para todos voltarem armados juntos.",
    },
}


@dataclass(frozen=True)
class PlayerIdentityOption:
    """Jogador disponível no histórico local para seleção de identidade."""

    steamid: str
    display_name: str
    matches_count: int
    maps: tuple[str, ...]


@dataclass(frozen=True)
class CoachKpi:
    """Indicador focado em impacto individual com leitura simples."""

    label: str
    value: str
    hint: str
    tone: CoachTone
    badge: str


@dataclass(frozen=True)
class CoachCallout:
    """Recomendação curta em tom de treinador: diagnóstico + próximo passo."""

    title: str
    tone: CoachTone
    badge: str
    diagnosis: str
    next_step: str
    drill: str = ""
    evidence_moments: tuple[str, ...] = ()
    rule_id: str | None = None
    target_match_key: tuple[str, str, str] | None = None


@dataclass(frozen=True)
class CoachBarItem:
    """Item simples para gráficos horizontais."""

    label: str
    value: float  # 0..1 ou escala numérica
    display: str
    tone: CoachTone = "neutral"
    detail: str = ""


@dataclass(frozen=True)
class CoachMatchCard:
    """Resumo enxuto de partida para listagem."""

    demo_sha256: str
    focus_steamid: str
    ruleset_version: str
    map_name: str
    player_label: str
    score_label: str
    kda_label: str
    kd_value: str
    rounds_label: str
    focus_tags: tuple[str, ...]
    has_full_analysis: bool


@dataclass(frozen=True)
class CoachMatchDetail:
    """Detalhe de partida em linguagem de treinador + bloco isolado de auditoria."""

    map_name: str
    player_label: str
    score_context: str
    kda_label: str
    headline: str
    focus_items: tuple[CoachCallout, ...]
    recommendations: tuple[dict[str, Any], ...]
    moments_note: str
    side_context: tuple[CoachBarItem, ...]
    economy_notes: tuple[str, ...]
    combat_notes: tuple[str, ...]
    map_notes: tuple[str, ...]
    technical_audit: dict[str, Any]


@dataclass(frozen=True)
class CoachWorkspaceState:
    """Estado consolidado consumido pela interface NiceGUI."""

    players: tuple[PlayerIdentityOption, ...]
    available_maps: tuple[str, ...]
    selected_steamid: str | None
    selected_player_label: str
    selected_map: str | None
    needs_player_selection: bool
    has_matches: bool
    headline_callout: CoachCallout | None
    primary_kpis: tuple[CoachKpi, ...]
    team_context: dict[str, str]
    training_plan: tuple[CoachCallout, ...]
    combat_highlights: tuple[CoachCallout, ...]
    combat_bars: dict[str, tuple[CoachBarItem, ...]]
    economy_highlights: tuple[CoachCallout, ...]
    economy_bars: tuple[CoachBarItem, ...]
    utility_breakdown: tuple[CoachBarItem, ...]
    utility_summary_sentence: str
    map_team_context: tuple[str, ...]
    map_side_bars: tuple[CoachBarItem, ...]
    map_zones: tuple[CoachCallout, ...]
    match_cards: tuple[CoachMatchCard, ...]
    data_notes: tuple[str, ...]
    technical_audit: dict[str, Any] = field(default_factory=dict)


def format_replay_moment(round_num: int, tick: int, context: str = "") -> str:
    """Formata um lance em linguagem clara (round em destaque + frame do replay)."""
    base = f"Round {round_num} · frame {tick}"
    cleaned = context.strip()
    return f"{base} ({cleaned})" if cleaned else base


def _pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value * 100:.0f}%"


def _pick_match_for_rule(
    summary: MultiMatchSummary, rule_id: str
) -> tuple[str, str, str] | None:
    candidates = [m for m in summary.matches if rule_id in (m.triggered_rules or [])]
    if not candidates:
        first = summary.matches[0] if summary.matches else None
        return (first.demo_sha256, first.focus_steamid, first.ruleset_version) if first else None
    candidates.sort(key=lambda m: (-len(m.triggered_rules), -m.rounds_valid, m.map))
    top = candidates[0]
    return (top.demo_sha256, top.focus_steamid, top.ruleset_version)


def list_player_identities(store: LocalMatchStore) -> list[PlayerIdentityOption]:
    """Lista identidades distintas do banco ordenadas deterministicamente."""
    records = store.list_matches()
    grouped: dict[str, dict[str, Any]] = {}
    for rec in records:
        entry = grouped.setdefault(
            rec.focus_steamid,
            {"name": None, "count": 0, "maps": set()},
        )
        entry["count"] += 1
        entry["maps"].add(rec.map)
        if rec.player_name and not entry["name"]:
            entry["name"] = rec.player_name

    options: list[PlayerIdentityOption] = []
    for sid in sorted(grouped):
        entry = grouped[sid]
        display = str(entry["name"]) if entry["name"] else f"Jogador {sid[-6:]}"
        options.append(
            PlayerIdentityOption(
                steamid=sid,
                display_name=display,
                matches_count=int(entry["count"]),
                maps=tuple(sorted(entry["maps"])),
            )
        )
    return options


def _build_callout_for_rule(
    summary: MultiMatchSummary,
    rule_id: str,
    *,
    is_recurrent: bool,
    matches_triggered: int,
    matches_evaluated: int,
    pooled_raw_rate: float,
) -> CoachCallout:
    copy = _RULE_COACH_COPY.get(
        rule_id,
        {
            "title": "Ponto de melhoria detectado",
            "short": "Ajuste tático",
            "why": "Esse padrão apareceu com frequência suficiente para merecer atenção no treino.",
            "action": "Revise os rounds sinalizados e defina um objetivo simples para o próximo jogo.",
            "drill": "Foque em corrigir um hábito por partida antes de passar ao próximo.",
        },
    )
    if is_recurrent:
        tone: CoachTone = "priority"
        badge = "Prioridade principal"
        freq_txt = f"Isso apareceu de forma repetida ({matches_triggered} de {matches_evaluated} jogos)."
    else:
        tone = "attention"
        badge = "Ponto de atenção"
        freq_txt = (
            f"Apareceu em {matches_triggered} de {matches_evaluated} jogo(s) neste recorte "
            "(precisa de 2+ jogos para virar prioridade recorrente)."
        )
    return CoachCallout(
        title=copy["title"],
        tone=tone,
        badge=badge,
        diagnosis=f"{copy['why']} {freq_txt}",
        next_step=copy["action"],
        drill=copy["drill"],
        rule_id=rule_id,
        target_match_key=_pick_match_for_rule(summary, rule_id),
    )


def _human_utility_sentence(total_lost: int, deaths_with: int, eligible: int, by_type: Any) -> str:
    if eligible <= 0:
        return "Ainda não há mortes suficientes para avaliar o uso de granadas antes de cair."
    if total_lost <= 0:
        return "Você quase sempre usa suas granadas antes de morrer — ótimo aproveitamento do kit."
    parts: list[tuple[int, str]] = [
        (int(by_type.flash), "flashes"),
        (int(by_type.smoke), "smokes"),
        (int(by_type.molotov), "molotovs"),
        (int(by_type.he), "HEs"),
    ]
    parts.sort(key=lambda item: (-item[0], item[1]))
    top_label = parts[0][1] if parts[0][0] > 0 else "granadas"
    ratio_txt = f"em {deaths_with} de {eligible} mortes ({deaths_with / eligible * 100:.0f}%)"
    return (
        f"Você caiu carregando granadas sem usar {ratio_txt}, principalmente {top_label}. "
        "Tente gastar uma utilitária útil antes de disputar o duelo decisivo."
    )


def _make_match_cards(
    records: list[StoredMatchRecord], player_label: str
) -> tuple[CoachMatchCard, ...]:
    cards: list[CoachMatchCard] = []
    for r in records:
        kd = r.kills / r.deaths if r.deaths > 0 else float(r.kills)
        short_tags = tuple(
            (_RULE_COACH_COPY.get(rid, {}).get("short") or "Ajuste tático")
            for rid in r.triggered_rules[:3]
        )
        cards.append(
            CoachMatchCard(
                demo_sha256=r.demo_sha256,
                focus_steamid=r.focus_steamid,
                ruleset_version=r.ruleset_version,
                map_name=r.map,
                player_label=r.player_name or player_label,
                score_label=f"{r.rounds_won}–{r.rounds_lost}",
                kda_label=f"{r.kills} abates / {r.deaths} mortes / {r.assists} assist.",
                kd_value=f"{kd:.2f}",
                rounds_label=f"{r.rounds_valid} de {r.rounds_total} rounds válidos",
                focus_tags=short_tags,
                has_full_analysis=r.has_auxiliary_signals,
            )
        )
    return tuple(cards)


def build_coach_state(
    store: LocalMatchStore,
    *,
    selected_steamid: str | None = None,
    map_name: str | None = None,
) -> CoachWorkspaceState:
    """Constrói o estado completo da interface de coach sem misturar jogadores."""
    players = tuple(list_player_identities(store))
    all_records = store.list_matches()
    if not all_records:
        return CoachWorkspaceState(
            players=(),
            available_maps=(),
            selected_steamid=None,
            selected_player_label="",
            selected_map=None,
            needs_player_selection=False,
            has_matches=False,
            headline_callout=None,
            primary_kpis=(),
            team_context={},
            training_plan=(),
            combat_highlights=(),
            combat_bars={},
            economy_highlights=(),
            economy_bars=(),
            utility_breakdown=(),
            utility_summary_sentence="",
            map_team_context=(),
            map_side_bars=(),
            map_zones=(),
            match_cards=(),
            data_notes=("Nenhuma partida salva ainda. Use 'cs2-agent db ingest <entradas>' para começar.",),
        )

    # Identidade obrigatória: só auto-seleciona quando houver exatamente 1 jogador
    active_sid = selected_steamid.strip() if selected_steamid and selected_steamid.strip() else None
    valid_sids = {p.steamid for p in players}
    if active_sid not in valid_sids:
        active_sid = players[0].steamid if len(players) == 1 else None

    if active_sid is None:
        all_maps = tuple(sorted({r.map for r in all_records}))
        return CoachWorkspaceState(
            players=players,
            available_maps=all_maps,
            selected_steamid=None,
            selected_player_label="",
            selected_map=None,
            needs_player_selection=True,
            has_matches=True,
            headline_callout=None,
            primary_kpis=(),
            team_context={},
            training_plan=(),
            combat_highlights=(),
            combat_bars={},
            economy_highlights=(),
            economy_bars=(),
            utility_breakdown=(),
            utility_summary_sentence="",
            map_team_context=(),
            map_side_bars=(),
            map_zones=(),
            match_cards=(),
            data_notes=(),
        )

    player_opt = next(p for p in players if p.steamid == active_sid)
    player_records = store.list_matches(focus_steamid=active_sid)
    available_maps = tuple(sorted({r.map for r in player_records}))
    active_map = map_name.strip() if map_name and map_name.strip() in available_maps else None

    filtered_records = store.list_matches(focus_steamid=active_sid, map_name=active_map)
    items = store.load_reports_for_summary(focus_steamid=active_sid, map_name=active_map)
    summary = summarize_diagnostics(items, recurrence_min_matches=2)
    t = summary.totals
    aux = summary.auxiliary_signals

    # 1. Plano de treino & foco principal
    training_items: list[CoachCallout] = []
    if summary.recurrent_bottlenecks:
        for b in summary.recurrent_bottlenecks:
            training_items.append(
                _build_callout_for_rule(
                    summary,
                    b.rule_id,
                    is_recurrent=True,
                    matches_triggered=b.matches_triggered,
                    matches_evaluated=b.matches_evaluated,
                    pooled_raw_rate=b.pooled_raw_rate,
                )
            )
    else:
        for tr in summary.rule_trends:
            if tr.matches_triggered > 0:
                training_items.append(
                    _build_callout_for_rule(
                        summary,
                        tr.rule_id,
                        is_recurrent=False,
                        matches_triggered=tr.matches_triggered,
                        matches_evaluated=tr.matches_evaluated,
                        pooled_raw_rate=tr.pooled_raw_rate,
                    )
                )

    if training_items:
        headline = training_items[0]
    elif any(tr.matches_insufficient > 0 and tr.matches_ok == 0 for tr in summary.rule_trends):
        headline = CoachCallout(
            title="Precisamos de mais alguns rounds para te dar um plano firme",
            tone="neutral",
            badge="Coletando amostra",
            diagnosis="Com poucas partidas ainda não dá para separar um hábito real de uma partida atípica.",
            next_step="Jogue e ingira mais 1 ou 2 replays para liberar recomendações seguras.",
        )
    else:
        headline = CoachCallout(
            title="Seus fundamentos principais estão equilibrados",
            tone="ok",
            badge="Bom ritmo",
            diagnosis="Nenhum hábito negativo forte se repetiu nas partidas selecionadas.",
            next_step="Mantenha a consistência e use as abas abaixo para lapidar detalhes finos.",
        )

    # 2. KPIs de impacto INDIVIDUAL primeiro (Win Rate vai para team_context!)
    open_diff = t.opening_kills - t.opening_deaths
    trd_trend = next((x for x in summary.rule_trends if x.rule_id == "RULE-TRD-001"), None)
    trade_kpi = CoachKpi(
        label="Sobrevivência em dupla",
        value=_pct(1.0 - trd_trend.pooled_raw_rate) if (trd_trend and trd_trend.total_eligible > 0) else "—",
        hint="Mortes que seu time conseguiu vingar",
        tone="priority" if (trd_trend and trd_trend.is_recurrent) else ("attention" if (trd_trend and trd_trend.matches_triggered > 0) else "ok"),
        badge="Foco em trocas" if (trd_trend and trd_trend.matches_triggered > 0) else "Equilibrado",
    )
    open_kpi = CoachKpi(
        label="Impacto nas aberturas",
        value=f"{'+' if open_diff > 0 else ''}{open_diff}",
        hint=f"{t.opening_kills} aberturas vencidas vs {t.opening_deaths} perdidas",
        tone="ok" if open_diff >= 0 else "attention",
        badge="Saldo positivo" if open_diff >= 0 else "Ajustar entradas",
    )
    adr_val = f"{aux.combat_signals.pooled_adr:.0f}" if (aux and aux.combat_signals) else "—"
    adr_diff = (
        f"{'+' if aux.combat_signals.pooled_damage_diff_per_round >= 0 else ''}"
        f"{aux.combat_signals.pooled_damage_diff_per_round:.0f} de saldo/round"
        if (aux and aux.combat_signals)
        else "Sem dados de combate nas demos"
    )
    adr_kpi = CoachKpi(
        label="Dano por round",
        value=adr_val,
        hint=adr_diff,
        tone="ok" if (aux and aux.combat_signals and aux.combat_signals.pooled_damage_diff_per_round >= 0) else "neutral",
        badge="Impacto direto",
    )
    econ_kpi = (
        CoachKpi(
            label="Disciplina de compra e kit",
            value=_pct(aux.economy_signals.pooled_focus_kit_rate),
            hint=f"Kit CT em rounds comprados · {aux.economy_signals.pooled_misaligned_rounds} compra(s) fora de ritmo",
            tone="attention" if (aux.economy_signals.kit_status == "notable" or aux.economy_signals.economy_status == "notable") else "ok",
            badge="Atenção" if (aux.economy_signals.kit_status == "notable" or aux.economy_signals.economy_status == "notable") else "Em dia",
        )
        if (aux and aux.economy_signals)
        else CoachKpi(
            label="Disciplina de compra e kit",
            value="—",
            hint="Adicione a demo completa para avaliar caixa e kit CT",
            tone="neutral",
            badge="Sem detalhe",
        )
    )
    primary_kpis = (trade_kpi, open_kpi, adr_kpi, econ_kpi)

    # Contexto secundário de equipe (Win Rate rebaixado)
    team_context = {
        "score": f"{t.rounds_won} rounds vencidos e {t.rounds_lost} perdidos ({_pct(t.win_rate)})",
        "matches": f"{t.matches_total} partida(s) analisada(s) · {t.rounds_valid} rounds válidos",
        "kda": f"{t.kills} abates, {t.deaths} mortes e {t.assists} assistências (K/D {t.kd_ratio:.2f})",
        "note": "Resultado de equipe serve como contexto: seu progresso real aparece nos indicadores individuais acima.",
    }

    # 3. Combate & Mira
    combat_highlights: list[CoachCallout] = []
    combat_bars: dict[str, tuple[CoachBarItem, ...]] = {}
    if aux and aux.combat_signals:
        cs = aux.combat_signals
        if cs.hitgroup_status == "notable":
            combat_highlights.append(
                CoachCallout(
                    title="Sua mira está ficando baixa nos duelos",
                    tone="attention",
                    badge="Ajuste de mira",
                    diagnosis=(
                        f"Apenas {_pct(cs.pooled_head_hit_rate)} dos seus tiros diretos acertam a cabeça, "
                        f"enquanto {_pct(cs.pooled_legs_hit_rate)} pegam nas pernas."
                    ),
                    next_step="Mantenha a mira sempre na altura da cabeça ao contornar esquinas, em vez de olhar para o chão.",
                    drill="No pré-aim, imagine onde a cabeça do adversário vai aparecer antes de abrir o ângulo.",
                )
            )
        else:
            combat_highlights.append(
                CoachCallout(
                    title="Troca de dano consistente",
                    tone="ok",
                    badge="Estável",
                    diagnosis=(
                        f"Você causa cerca de {cs.pooled_adr:.0f} de dano por round e sofre {cs.pooled_adr_taken:.0f}."
                    ),
                    next_step="Continue buscando duelos favoráveis com suporte de utilitárias para ampliar essa vantagem.",
                )
            )
        other_share = max(0.0, 1.0 - cs.pooled_head_hit_rate - cs.pooled_legs_hit_rate)
        combat_bars["hitgroups"] = (
            CoachBarItem("Cabeça", cs.pooled_head_hit_rate, _pct(cs.pooled_head_hit_rate), "ok"),
            CoachBarItem("Peito e braços", other_share, _pct(other_share), "neutral"),
            CoachBarItem("Pernas", cs.pooled_legs_hit_rate, _pct(cs.pooled_legs_hit_rate), "attention" if cs.pooled_legs_hit_rate >= 0.2 else "neutral"),
        )
        combat_bars["distance"] = tuple(
            CoachBarItem(
                b.label,
                b.hit_share,
                f"{_pct(b.hit_share)} · cabeça {_pct(b.head_hit_rate)}",
                "ok" if b.sufficient_sample else "neutral",
                "" if b.sufficient_sample else "Poucos duelos nessa distância",
            )
            for b in cs.distance_buckets
        )
        combat_bars["adr"] = (
            CoachBarItem("Dano causado", min(1.0, cs.pooled_adr / 120.0), f"{cs.pooled_adr:.0f}/round", "ok"),
            CoachBarItem("Dano sofrido", min(1.0, cs.pooled_adr_taken / 120.0), f"{cs.pooled_adr_taken:.0f}/round", "attention"),
        )

    if aux and aux.demo_signals and aux.demo_signals.reload_status == "notable":
        ds = aux.demo_signals
        combat_highlights.append(
            CoachCallout(
                title="Cuidado ao recarregar em área exposta",
                tone="attention",
                badge="Sobrevivência",
                diagnosis=(
                    f"Você foi pego recarregando em {ds.pooled_deaths_during_reload} de "
                    f"{ds.pooled_eligible_reloads} situações de risco."
                ),
                next_step="Se ainda tiver mais de 8 balas, segure a posição ou recue para cobertura antes de recarregar.",
            )
        )

    # 4. Economia & Granadas (unificando Kit CT + compras + utilitárias)
    economy_highlights: list[CoachCallout] = []
    economy_bars: list[CoachBarItem] = []
    utility_breakdown: tuple[CoachBarItem, ...] = ()
    utility_sentence = "Sem dados detalhados de granadas neste recorte."

    if aux and aux.economy_signals:
        es = aux.economy_signals
        if es.kit_status == "notable":
            economy_highlights.append(
                CoachCallout(
                    title="Faltou kit de desarme na defesa (CT)",
                    tone="attention",
                    badge="Kit CT",
                    diagnosis=(
                        f"Você teve kit em {_pct(es.pooled_focus_kit_rate)} dos rounds comprados de CT, "
                        f"e o time ficou totalmente sem kit em {es.pooled_zero_team_kit_rounds} round(s)."
                    ),
                    next_step="Antes de comprar mais uma granada na defesa, garanta ao menos 1 ou 2 kits divididos entre quem segura os sites.",
                )
            )
        if es.economy_status == "notable":
            economy_highlights.append(
                CoachCallout(
                    title="Alinhe suas compras com o restante do time",
                    tone="attention",
                    badge="Economia",
                    diagnosis=(
                        f"Houve {es.pooled_misaligned_rounds} compra(s) fora do ritmo do time "
                        f"(forçado sozinho: {es.solo_force_total}, sub-compra com caixa sobrando: {es.underbuy_with_cash_total})."
                    ),
                    next_step="Combine no freeze time se o round é de save, compra forçada ou compra completa para gastar junto.",
                )
            )
        elif not economy_highlights:
            economy_highlights.append(
                CoachCallout(
                    title="Boa disciplina de caixa e kit CT",
                    tone="ok",
                    badge="Em dia",
                    diagnosis="Suas compras acompanham bem o ritmo do time nos rounds analisados.",
                    next_step="Mantenha a comunicação nos primeiros segundos de compra, principalmente após derrotas seguidas.",
                )
            )
        economy_bars.extend(
            [
                CoachBarItem(
                    "Posse de kit CT",
                    es.pooled_focus_kit_rate,
                    _pct(es.pooled_focus_kit_rate),
                    "attention" if es.kit_status == "notable" else "ok",
                ),
                CoachBarItem(
                    "Alinhamento de compras",
                    max(0.0, 1.0 - es.pooled_misaligned_rate),
                    _pct(max(0.0, 1.0 - es.pooled_misaligned_rate)),
                    "attention" if es.economy_status == "notable" else "ok",
                ),
            ]
        )

    if aux and aux.demo_signals:
        ds = aux.demo_signals
        utility_sentence = _human_utility_sentence(
            ds.total_utilities_lost,
            ds.pooled_deaths_with_utility,
            ds.pooled_eligible_deaths,
            ds.by_type,
        )
        if ds.utility_status == "notable":
            economy_highlights.append(
                CoachCallout(
                    title="Granadas ficando guardadas no inventário",
                    tone="attention",
                    badge="Utilitárias",
                    diagnosis=utility_sentence,
                    next_step="Escolha um momento fixo no início do round para usar sua flash ou smoke de impacto antes da troca franca.",
                )
            )
        total_u = max(1, ds.total_utilities_lost)
        utility_breakdown = (
            CoachBarItem("Flashes", ds.by_type.flash / total_u, f"{ds.by_type.flash} não usada(s)", "neutral"),
            CoachBarItem("Smokes", ds.by_type.smoke / total_u, f"{ds.by_type.smoke} não usada(s)", "neutral"),
            CoachBarItem("Molotovs", ds.by_type.molotov / total_u, f"{ds.by_type.molotov} não usada(s)", "neutral"),
            CoachBarItem("HEs", ds.by_type.he / total_u, f"{ds.by_type.he} não usada(s)", "neutral"),
        )

    # 5. Leitura de Mapa / Rotação (coletivo vs individual)
    map_team_context: list[str] = []
    map_side_bars: tuple[CoachBarItem, ...] = ()
    map_zones: list[CoachCallout] = []
    if aux and aux.insights:
        ins = aux.insights
        map_side_bars = (
            CoachBarItem("Defesa (CT)", ins.ct_win_rate, f"{_pct(ins.ct_win_rate)} · K/D {ins.ct_kd:.2f}", "neutral"),
            CoachBarItem("Ataque (T)", ins.t_win_rate, f"{_pct(ins.t_win_rate)} · K/D {ins.t_kd:.2f}", "neutral"),
        )
        if ins.post_pistol_eligible_pairs > 0:
            conv_txt = (
                f"{ins.post_pistol_conversions} de {ins.post_pistol_wins} convertido(s)"
                if ins.post_pistol_wins > 0
                else "nenhum pistol vencido"
            )
            map_team_context.append(
                f"Contexto coletivo após pistol (rounds 2 e 14): {conv_txt}; "
                f"{ins.post_pistol_upsets} resposta(s) vencendo após perder o pistol."
            )
        if ins.side_status == "notable" and ins.stronger_side:
            weaker = "ataque (T)" if ins.stronger_side == "CT" else "defesa (CT)"
            map_team_context.append(
                f"Seu time rende melhor de {ins.stronger_side} e sofre mais de {weaker} neste recorte."
            )
        for h in ins.recurring_hotspots:
            if h.kind == "site":
                map_team_context.append(
                    f"Evento coletivo em {h.map} (Site {h.name}): a bomba foi plantada aqui {h.site_plants} vez(es) "
                    "— bom ponto para planejar rotações."
                )
            else:
                map_zones.append(
                    CoachCallout(
                        title=f"Zona de risco pessoal: {h.name} ({h.map})",
                        tone="attention",
                        badge="Atenção na rotação",
                        diagnosis=(
                            f"Você morreu {h.deaths} vez(es) aqui ({h.untraded_deaths} sem troca "
                            f"e {h.opening_losses} abertura(s) perdida(s))."
                        ),
                        next_step="Mude seu timing ou peça cobertura com smoke/flash antes de repetir esse posicionamento.",
                    )
                )

    data_notes = tuple(aux.insufficient_data_notes) if aux else ()
    technical_audit = {
        "focus_steamid": active_sid,
        "ruleset_versions": summary.meta.ruleset_versions,
        "matches_total": t.matches_total,
        "duplicates_skipped": summary.meta.duplicates_skipped,
        "raw_rule_trends": [x.model_dump(mode="json") for x in summary.rule_trends],
    }

    return CoachWorkspaceState(
        players=players,
        available_maps=available_maps,
        selected_steamid=active_sid,
        selected_player_label=player_opt.display_name,
        selected_map=active_map,
        needs_player_selection=False,
        has_matches=True,
        headline_callout=headline,
        primary_kpis=primary_kpis,
        team_context=team_context,
        training_plan=tuple(training_items),
        combat_highlights=tuple(combat_highlights),
        combat_bars=combat_bars,
        economy_highlights=tuple(economy_highlights),
        economy_bars=tuple(economy_bars),
        utility_breakdown=utility_breakdown,
        utility_summary_sentence=utility_sentence,
        map_team_context=tuple(map_team_context),
        map_side_bars=map_side_bars,
        map_zones=tuple(map_zones),
        match_cards=_make_match_cards(filtered_records, player_opt.display_name),
        data_notes=data_notes,
        technical_audit=technical_audit,
    )


def build_coach_match_detail(
    store: LocalMatchStore,
    demo_sha256: str,
    focus_steamid: str,
    ruleset_version: str,
) -> CoachMatchDetail | None:
    """Traduz uma partida específica em narrativa de treinador + auditoria isolada."""
    found = store.find_payloads(demo_sha256, focus_steamid, ruleset_version=ruleset_version)
    if not found:
        return None
    _, payload = found[0]
    bundle = payload if isinstance(payload, DiagnoseBundle) else None
    rep: DiagnosticReport = bundle.diagnostic if bundle else payload
    records = store.list_matches(focus_steamid=focus_steamid, map_name=rep.meta.map)
    rec = next((r for r in records if r.demo_sha256 == demo_sha256 and r.ruleset_version == ruleset_version), None)
    player_label = (rec.player_name if rec and rec.player_name else f"Jogador {focus_steamid[-6:]}")

    ct = rep.aggregations.by_side["CT"]
    tr = rep.aggregations.by_side["T"]
    won = ct.rounds_won + tr.rounds_won
    played = ct.rounds_played + tr.rounds_played
    kills = ct.kills + tr.kills
    deaths = ct.deaths + tr.deaths
    assists = ct.assists + tr.assists

    focus_items: list[CoachCallout] = []
    for p in rep.priorities:
        copy = _RULE_COACH_COPY.get(p.rule_id, {})
        moments = tuple(format_replay_moment(ev.round, ev.tick, ev.context) for ev in p.evidence_sample)
        focus_items.append(
            CoachCallout(
                title=copy.get("title", "Ponto de melhoria desta partida"),
                tone="priority" if p.severity == "high" else "attention",
                badge=f"Prioridade #{p.rank}",
                diagnosis=copy.get("why", p.recommended_focus),
                next_step=p.recommended_focus,
                drill=copy.get("drill", ""),
                evidence_moments=moments,
                rule_id=p.rule_id,
            )
        )

    recs_out: list[dict[str, Any]] = []
    if bundle and bundle.recommendations:
        for g in bundle.recommendations.groups:
            for item in g.items:
                recs_out.append(
                    {
                        "rule_short": _RULE_COACH_COPY.get(g.rule_id, {}).get("short", "Treino"),
                        "title": item.title,
                        "source": item.source,
                        "url": item.timestamped_url or item.url,
                        "practical_focus": item.practical_focus,
                        "when_to_apply": item.when_to_apply,
                    }
                )

    ct_wr = ct.rounds_won / ct.rounds_played if ct.rounds_played else 0.0
    tr_wr = tr.rounds_won / tr.rounds_played if tr.rounds_played else 0.0
    side_context = (
        CoachBarItem("Defesa (CT)", ct_wr, f"{ct.rounds_won}V–{ct.rounds_played - ct.rounds_won}D ({_pct(ct_wr)})", "neutral"),
        CoachBarItem("Ataque (T)", tr_wr, f"{tr.rounds_won}V–{tr.rounds_played - tr.rounds_won}D ({_pct(tr_wr)})", "neutral"),
    )

    economy_notes: list[str] = []
    combat_notes: list[str] = []
    map_notes: list[str] = []
    if bundle and bundle.economy_signals:
        es = bundle.economy_signals
        economy_notes.append(
            f"Kit de desarme (CT): presente em {es.defuse_kit_discipline.focus_kit_rounds} de "
            f"{es.defuse_kit_discipline.ct_kit_eligible_rounds} rounds comprados."
        )
        economy_notes.append(
            f"Compras fora de ritmo do time: {es.individual_economy.misaligned_rounds} round(s)."
        )
    if bundle and bundle.demo_signals:
        ds = bundle.demo_signals
        economy_notes.append(
            _human_utility_sentence(
                ds.utility_lost_on_death.total_utilities_lost,
                ds.utility_lost_on_death.deaths_with_utility,
                ds.utility_lost_on_death.eligible_deaths,
                ds.utility_lost_on_death.by_type,
            )
        )
        if ds.deaths_during_reload.deaths_during_reload > 0:
            combat_notes.append(
                f"Você morreu recarregando {ds.deaths_during_reload.deaths_during_reload} vez(es) "
                "— priorize recarregar atrás de cobertura."
            )
    if bundle and bundle.combat_signals:
        cs = bundle.combat_signals
        combat_notes.append(
            f"Dano médio por round: {cs.adr_summary.adr:.0f} causado vs {cs.adr_summary.adr_taken:.0f} sofrido."
        )
        combat_notes.append(
            f"Mira na cabeça em {_pct(cs.hitgroup_distribution.head_hit_rate)} dos tiros diretos."
        )
    if bundle and bundle.insights:
        for h in bundle.insights.zone_hotspots:
            if h.kind == "site":
                map_notes.append(
                    f"Ação coletiva no Site {h.name}: {h.site_plants} plant(s) no mapa."
                )
            else:
                map_notes.append(
                    f"Zona {h.name}: {h.deaths} morte(s) sua(s) ({h.untraded_deaths} sem troca)."
                )

    headline = (
        focus_items[0].title
        if focus_items
        else "Boa partida sem alertas críticos confirmados"
    )
    audit = {
        "demo_sha256": rep.meta.demo_sha256,
        "ruleset_version": rep.meta.ruleset_version,
        "source": rep.meta.source,
        "rounds_excluded": rep.aggregations.rounds_excluded,
        "evaluations": [e.model_dump(mode="json") for e in rep.evaluations],
    }

    return CoachMatchDetail(
        map_name=rep.meta.map,
        player_label=player_label,
        score_context=f"Contexto de equipe: {won}–{played - won}",
        kda_label=f"{kills} abates / {deaths} mortes / {assists} assistências",
        headline=headline,
        focus_items=tuple(focus_items),
        recommendations=tuple(recs_out),
        moments_note=TICK_EXPLANATION,
        side_context=side_context,
        economy_notes=tuple(economy_notes),
        combat_notes=tuple(combat_notes),
        map_notes=tuple(map_notes),
        technical_audit=audit,
    )
