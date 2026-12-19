"""Camada L6: orquestração L2–L6, ranqueamento de prioridades e formatação."""

from __future__ import annotations

from cs2_agent.context import build_match_context
from cs2_agent.diagnostic_schema import (
    DIAGNOSTIC_SCHEMA_VERSION,
    DiagnosticMeta,
    DiagnosticReport,
    TrainingPriority,
)
from cs2_agent.observations import extract_observations
from cs2_agent.rules import RulesetConfig, evaluate_rules
from cs2_agent.schema import MatchPayload

_RECOMMENDED_FOCUS_BY_RULE: dict[str, str] = {
    "RULE-MOV-001": (
        "Praticar counter-strafe com rifles (parar velocidade abaixo de 34% antes do primeiro disparo) "
        "em sessões curtas de DM/workshop focando no tempo entre soltar A/D e atirar."
    ),
    "RULE-TRD-001": (
        "Ajustar espaçamento e comunicação antes dos contatos: evitar avanços isolados fora do alcance "
        "de troca de um companheiro e sincronizar entradas com utilitária."
    ),
    "RULE-OPN-001": (
        "Revisar posicionamento e leitura dos duelos de abertura (evitar repetir peeks previsíveis sem "
        "flash/suporte e variar ângulos de contato inicial)."
    ),
    "RULE-UTL-001": (
        "Substituir flashes improvisadas por lineups com aviso prévio ao time (pop-flashes atrás da "
        "linha de avanço dos aliados)."
    ),
    "RULE-ECO-001": (
        "Em rounds eco/force contra compra completa, evitar duelos secos precoces de longa distância; "
        "priorizar stacks curtos, crossfires ou jogo por informação com o time."
    ),
}


def diagnose_match(
    payload: MatchPayload,
    *,
    config: RulesetConfig | None = None,
) -> DiagnosticReport:
    """Executa o pipeline puro L2–L6 sobre um MatchPayload validado."""
    cfg = config or RulesetConfig()

    ctx = build_match_context(
        payload,
        wp_decided_low=cfg.wp_decided_low,
        wp_decided_high=cfg.wp_decided_high,
    )
    bundle = extract_observations(
        payload,
        ctx,
        trade_window_s=cfg.trade_window_seconds,
        cs_cutoff_ratio=cfg.cs_speed_limit_ratio + cfg.cs_subtick_tolerance,
        team_flash_min_s=cfg.team_flash_min_seconds,
        early_eco_death_s=cfg.early_eco_death_seconds,
        wp_decided_low=cfg.wp_decided_low,
        wp_decided_high=cfg.wp_decided_high,
    )
    findings, evaluations = evaluate_rules(bundle, cfg)

    ranked_findings = sorted(
        findings,
        key=lambda f: (-f.impact_score, -f.confidence, f.rule_id),
    )

    priorities: list[TrainingPriority] = []
    for idx, finding in enumerate(ranked_findings[: cfg.max_priorities], start=1):
        priorities.append(
            TrainingPriority(
                rank=idx,
                rule_id=finding.rule_id,
                fundamental=finding.fundamental,
                title=finding.title,
                severity=finding.severity,
                confidence=finding.confidence,
                impact_score=finding.impact_score,
                recommended_focus=_RECOMMENDED_FOCUS_BY_RULE.get(
                    finding.rule_id, finding.summary
                ),
                evidence_sample=finding.evidence[:3],
            )
        )

    insufficient_rules = [ev.rule_id for ev in evaluations if ev.status == "insufficient_data"]

    if ranked_findings:
        status_note = (
            f"{len(ranked_findings)} gargalo(s) confirmado(s) com evidência estatística e "
            f"referências (round, tick); {len(insufficient_rules)} regra(s) sem amostra mínima."
        )
    elif len(insufficient_rules) == len(evaluations):
        status_note = (
            "Dados insuficientes nesta partida para emitir diagnósticos conservadores; "
            "acumule mais rounds ou partidas antes de priorizar correções."
        )
    else:
        status_note = (
            "Nenhum gargalo acima dos limiares conservadores foi detectado nesta partida "
            f"({len(insufficient_rules)} regra(s) com amostra insuficiente)."
        )

    if ctx.disconnect_flag_overridden:
        status_note += (
            " Aviso: flag focus_disconnected marcada em 100% dos rounds apesar de atividade ativa "
            "do jogador (provável JSON legado); rounds recuperados como válidos — recomenda-se "
            "regerar o JSON a partir da .dem."
        )

    return DiagnosticReport(
        diagnostic_schema_version=DIAGNOSTIC_SCHEMA_VERSION,
        meta=DiagnosticMeta(
            demo_sha256=payload.meta.demo_sha256,
            map=payload.meta.map,
            source=payload.meta.source,
            focus_steamid=payload.meta.focus_steamid,
            input_schema_version=payload.schema_version,
            ruleset_version=cfg.ruleset_version,
        ),
        aggregations=bundle.aggregations,
        findings=ranked_findings,
        priorities=priorities,
        insufficient_data_rules=insufficient_rules,
        evaluations=evaluations,
        status_note=status_note,
    )


_SEVERITY_LABELS: dict[str, str] = {
    "low": "BAIXA",
    "medium": "MÉDIA",
    "high": "ALTA",
}


def _format_pct(part: int, total: int) -> str:
    if total <= 0:
        return "0.0%"
    return f"{(part / total) * 100.0:.1f}%"


def format_diagnostic_report(report: DiagnosticReport) -> str:
    """Formata o DiagnosticReport em texto legível para conferência no terminal."""
    agg = report.aggregations
    ct_summary = agg.by_side["CT"]
    t_summary = agg.by_side["T"]
    total_played = ct_summary.rounds_played + t_summary.rounds_played
    total_valid = ct_summary.rounds_valid + t_summary.rounds_valid
    total_won = ct_summary.rounds_won + t_summary.rounds_won
    total_lost = max(0, total_played - total_won)

    side_header = (
        f"{'Lado':<6} {'Vál/Tot':>7} {'Vit':>4} {'Der':>4} {'WR%':>6} "
        f"{'K':>4} {'D':>4} {'A':>4} {'OpK':>4} {'OpD':>4}"
    )
    lines: list[str] = [
        f"Diagnóstico CS2 | Mapa: {report.meta.map} | Fonte: {report.meta.source} | Ruleset: {report.meta.ruleset_version}",
        f"Jogador foco: {report.meta.focus_steamid} | Placar foco: {total_won}V-{total_lost}D | Rounds válidos: {agg.rounds_valid}/{agg.rounds_total} (excluídos: {agg.rounds_excluded})",
        f"Status: {report.status_note}",
        "",
        "=== Resumo por Lado (Time do Jogador Foco) ===",
        side_header,
        "-" * len(side_header),
    ]
    for side in ("CT", "T"):
        s = agg.by_side[side]
        losses = max(0, s.rounds_played - s.rounds_won)
        val_tot = f"{s.rounds_valid}/{s.rounds_played}"
        wr = _format_pct(s.rounds_won, s.rounds_played)
        lines.append(
            f"{side:<6} {val_tot:>7} {s.rounds_won:>4} {losses:>4} {wr:>6} "
            f"{s.kills:>4} {s.deaths:>4} {s.assists:>4} {s.opening_kills:>4} {s.opening_deaths:>4}"
        )

    tot_k = ct_summary.kills + t_summary.kills
    tot_d = ct_summary.deaths + t_summary.deaths
    tot_a = ct_summary.assists + t_summary.assists
    tot_opk = ct_summary.opening_kills + t_summary.opening_kills
    tot_opd = ct_summary.opening_deaths + t_summary.opening_deaths
    lines.append("-" * len(side_header))
    lines.append(
        f"{'Total':<6} {f'{total_valid}/{total_played}':>7} {total_won:>4} {total_lost:>4} "
        f"{_format_pct(total_won, total_played):>6} {tot_k:>4} {tot_d:>4} {tot_a:>4} {tot_opk:>4} {tot_opd:>4}"
    )

    econ_header = f"{'Faixa':<10} {'Rounds':>6} {'Vit':>4} {'Der':>4} {'WR%':>6} {'K':>4} {'D':>4}"
    lines.extend(
        [
            "",
            "=== Resumo por Economia ===",
            econ_header,
            "-" * len(econ_header),
        ]
    )
    econ_rounds = 0
    econ_wins = 0
    econ_kills = 0
    econ_deaths = 0
    for eb in agg.by_economy:
        losses = max(0, eb.rounds - eb.wins)
        lines.append(
            f"{eb.bucket:<10} {eb.rounds:>6} {eb.wins:>4} {losses:>4} "
            f"{_format_pct(eb.wins, eb.rounds):>6} {eb.kills:>4} {eb.deaths:>4}"
        )
        econ_rounds += eb.rounds
        econ_wins += eb.wins
        econ_kills += eb.kills
        econ_deaths += eb.deaths
    if agg.by_economy:
        econ_losses = max(0, econ_rounds - econ_wins)
        lines.append("-" * len(econ_header))
        lines.append(
            f"{'Total':<10} {econ_rounds:>6} {econ_wins:>4} {econ_losses:>4} "
            f"{_format_pct(econ_wins, econ_rounds):>6} {econ_kills:>4} {econ_deaths:>4}"
        )

    lines.extend(["", "=== Prioridades de Treino (Top 3) ==="])
    if not report.priorities:
        lines.append("Nenhuma prioridade acionável gerada para esta amostra.")
    else:
        for idx, prio in enumerate(report.priorities):
            if idx > 0:
                lines.append("")
            ev_refs = ", ".join(f"R{e.round}@{e.tick}" for e in prio.evidence_sample)
            sev_label = _SEVERITY_LABELS.get(prio.severity, prio.severity.upper())
            lines.append(
                f"#{prio.rank} [{sev_label}] {prio.title} "
                f"(impacto={prio.impact_score:.4f}, conf={prio.confidence:.2f})"
            )
            lines.append(f"  Foco: {prio.recommended_focus}")
            lines.append(f"  Evidências: {ev_refs}")

    if report.findings:
        lines.extend(["", "=== Achados Detalhados ==="])
        for idx, f in enumerate(report.findings):
            if idx > 0:
                lines.append("")
            sev_label = _SEVERITY_LABELS.get(f.severity, f.severity.upper())
            lines.append(
                f"- {f.rule_id} ({f.fundamental}) | sev={sev_label} | conf={f.confidence:.2f} | "
                f"bruta={f.metric.raw_rate:.1%} | ajustada={f.metric.shrunk_rate:.1%} "
                f"(IC95% [{f.metric.ci_low:.1%}, {f.metric.ci_high:.1%}], ref={f.reference_rate:.1%})"
            )
            lines.append(f"  Resumo: {f.summary}")
            lines.append("  Evidências:")
            for ev in f.evidence[:5]:
                lines.append(f"    - R{ev.round} @ tick {ev.tick}: {ev.context}")

    audit_header = f"{'Regra':<13} {'Status':<17} {'Amostra':>9} {'Mín':>4}  {'Motivo'}"
    lines.extend(
        [
            "",
            "=== Auditoria de Regras (L5) ===",
            audit_header,
            "-" * len(audit_header),
        ]
    )
    for ev in report.evaluations:
        sample_str = f"{ev.metric.hits}/{ev.metric.eligible}"
        lines.append(
            f"{ev.rule_id:<13} {ev.status:<17} {sample_str:>9} {ev.min_samples:>4}  {ev.reason}"
        )

    return "\n".join(lines)
