import { ArrowLeft, ExternalLink } from "lucide-react";
import type { CoachMatchDetail } from "../../types/coach";
import { BarGroupCard, CalloutCard, TechnicalAuditDrawer } from "../CoachCards";
import { ErrorBoundary } from "../ErrorBoundary";

interface MatchDetailViewProps {
  detail: CoachMatchDetail;
  resetKey: string;
  onBackToMatches: () => void;
  onOpenExternal: (url: string) => void;
}

export function MatchDetailView({
  detail,
  resetKey,
  onBackToMatches,
  onOpenExternal,
}: MatchDetailViewProps) {
  const detailFocusItems = Array.isArray(detail.focusItems) ? detail.focusItems : [];
  const detailRecommendations = Array.isArray(detail.recommendations)
    ? detail.recommendations
    : [];
  const detailSummaryNotes = [
    ...(Array.isArray(detail.combatNotes) ? detail.combatNotes : []),
    ...(Array.isArray(detail.economyNotes) ? detail.economyNotes : []),
    ...(Array.isArray(detail.mapNotes) ? detail.mapNotes : []),
  ];

  return (
    <ErrorBoundary resetKey={resetKey} onBackToMatches={onBackToMatches}>
      <div className="space-y-4">
        <button
          type="button"
          onClick={onBackToMatches}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
        >
          <ArrowLeft className="h-4 w-4" />
          Voltar às partidas
        </button>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-stone-100">
            {detail.mapName || "Partida"} · {detail.playerLabel || "Jogador"}
          </h1>
          <p className="text-sm text-stone-300">{detail.headline || "Resumo da partida"}</p>
          <p className="tabular-nums text-xs text-stone-400">
            {detail.kdaLabel || "—"} · {detail.scoreContext || "—"}
          </p>
        </div>
        {detailFocusItems.length > 0 ? (
          <div className="space-y-3">
            {detailFocusItems.map((item, idx) => (
              <CalloutCard key={item?.ruleId ?? idx} callout={item} />
            ))}
          </div>
        ) : (
          <div className="hud-panel rounded-lg p-4 text-xs text-stone-300">
            Nenhum alerta prioritário acima do limite conservador nesta partida.
          </div>
        )}

        {detailRecommendations.length > 0 && (
          <section className="hud-panel rounded-lg p-4">
            <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
              Guias e vídeos desta partida
            </h3>
            <div className="grid gap-2.5 md:grid-cols-2">
              {detailRecommendations.map((rec, idx) => (
                <div
                  key={`${rec?.title ?? "rec"}-${idx}`}
                  className="rounded-md border border-stone-800 bg-[#121110]/80 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] font-semibold uppercase tracking-[0.1em] text-[#e6cfab]">
                      {rec?.ruleShort || "Treino"}
                    </span>
                    <span className="text-[10px] text-stone-500">{rec?.source || ""}</span>
                  </div>
                  <div className="mt-1 font-semibold text-stone-100">{rec?.title || "Guia"}</div>
                  <p className="mt-1 text-stone-400">{rec?.practicalFocus || ""}</p>
                  {rec?.url && (
                    <button
                      type="button"
                      onClick={() => onOpenExternal(rec.url!)}
                      className="mt-2 inline-flex items-center gap-1 font-semibold text-[#f2c46d] hover:text-[#fbd893]"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                      Abrir vídeo/guia
                    </button>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        <div className="grid gap-3 md:grid-cols-2">
          <BarGroupCard title="Equilíbrio CT vs TR" items={detail.sideBars} />
          <div className="hud-panel rounded-lg p-4 text-xs text-stone-300">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
              Resumo da partida
            </h3>
            {detailSummaryNotes.length > 0 ? (
              <ul className="space-y-1">
                {detailSummaryNotes.map((line, i) => (
                  <li key={i}>• {line}</li>
                ))}
              </ul>
            ) : (
              <p className="text-stone-400">
                Sem notas auxiliares registradas para esta partida.
              </p>
            )}
          </div>
        </div>
        <TechnicalAuditDrawer audit={detail.technicalAudit} />
      </div>
    </ErrorBoundary>
  );
}
