import { ExternalLink, FilePlus2, FolderOpen, FolderPlus, Loader2, Trash2 } from "lucide-react";
import type { BatchIngestResult, CoachOverview, DemoFileEntry } from "../../types/coach";
import { DEMO_SOURCES, WhereToFindDemos, matchKey } from "./shared";

interface ImportNotice {
  tone: "ok" | "attention" | "error";
  text: string;
}

interface MatchesSectionProps {
  overview: CoachOverview;
  demoBusy: boolean;
  clearingHistory: boolean;
  confirmClearHistory: boolean;
  importProgress: string | null;
  importNotice: ImportNotice | null;
  noticeClass: string;
  batchSummary: BatchIngestResult | null;
  scannedDir: string;
  scannedDemos: DemoFileEntry[];
  compareKeys: string[];
  onImportSingleFile: (explicitPath?: string) => void;
  onImportFolder: () => void;
  onRunImportDirectory: (dir: string) => void;
  onOpenDataDir: () => void;
  onOpenExternal: (url: string) => void;
  onSetConfirmClearHistory: (val: boolean) => void;
  onConfirmClearHistory: () => void;
  onDismissBatchSummary: () => void;
  onToggleCompare: (key: string) => void;
  onClearCompare: () => void;
  onOpenMatch: (sha: string, sid: string, ruleset: string) => void;
}

export function MatchesSection({
  overview,
  demoBusy,
  clearingHistory,
  confirmClearHistory,
  importProgress,
  importNotice,
  noticeClass,
  batchSummary,
  scannedDir,
  scannedDemos,
  compareKeys,
  onImportSingleFile,
  onImportFolder,
  onRunImportDirectory,
  onOpenDataDir,
  onOpenExternal,
  onSetConfirmClearHistory,
  onConfirmClearHistory,
  onDismissBatchSummary,
  onToggleCompare,
  onClearCompare,
  onOpenMatch,
}: MatchesSectionProps) {
  const safeMatches = Array.isArray(overview.matches) ? overview.matches : [];
  const comparedMatches = safeMatches.filter((m) =>
    compareKeys.includes(matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion))
  );

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-stone-100">Partidas & Demos</h1>
        <p className="text-xs text-stone-400">
          Importe replays nativamente em Go (.dem, .bz2, .gz, .zip) e compare partidas lado a lado.
        </p>
      </div>

      <section className="hud-panel space-y-3 rounded-lg p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-200">
              Importação nativa para o histórico
            </h2>
            <p className="text-[11px] text-stone-400">
              Descompactação e parsing 100% locais. JSONs salvos em{" "}
              <code className="font-mono text-stone-300">parsed/</code> dentro da pasta oficial de dados.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={demoBusy || clearingHistory}
              onClick={() => onImportSingleFile()}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3 py-1.5 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97] disabled:opacity-60"
            >
              {demoBusy ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FilePlus2 className="h-3.5 w-3.5" />
              )}
              Importar para o histórico
            </button>
            <button
              type="button"
              disabled={demoBusy || clearingHistory}
              onClick={onImportFolder}
              className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs font-semibold text-stone-200 transition-colors hover:border-[#c8a97e] disabled:opacity-60"
            >
              <FolderPlus className="h-3.5 w-3.5" />
              Importar pasta inteira
            </button>
            <button
              type="button"
              onClick={onOpenDataDir}
              className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs font-semibold text-stone-300 transition-colors hover:border-[#c8a97e]"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Abrir pasta de dados
            </button>
            {!confirmClearHistory ? (
              <button
                type="button"
                disabled={demoBusy || clearingHistory}
                onClick={() => onSetConfirmClearHistory(true)}
                className="inline-flex items-center gap-1.5 rounded-md border border-red-500/35 bg-red-500/10 px-3 py-1.5 text-xs font-semibold text-red-300 transition-colors hover:border-red-400/60 hover:bg-red-500/15 disabled:opacity-60"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Limpar histórico
              </button>
            ) : (
              <div className="inline-flex flex-wrap items-center gap-1.5 rounded-md border border-red-500/45 bg-red-500/12 px-2.5 py-1 text-[11px]">
                <span className="font-semibold text-red-200">Apagar partidas e JSONs?</span>
                <button
                  type="button"
                  disabled={clearingHistory}
                  onClick={onConfirmClearHistory}
                  className="rounded bg-red-500 px-2 py-0.5 font-semibold text-white hover:bg-red-400 disabled:opacity-60"
                >
                  {clearingHistory ? "Limpando…" : "Confirmar limpeza"}
                </button>
                <button
                  type="button"
                  disabled={clearingHistory}
                  onClick={() => onSetConfirmClearHistory(false)}
                  className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 font-semibold text-stone-300 hover:text-stone-100"
                >
                  Cancelar
                </button>
              </div>
            )}
          </div>
        </div>
        {confirmClearHistory && (
          <p className="text-[11px] text-stone-400">
            Suas táticas do playbook (incluindo personalizadas) e preferências (
            <code className="font-mono text-stone-300">focus_steamid</code>,{" "}
            <code className="font-mono text-stone-300">IGL</code>) serão mantidas.
          </p>
        )}

        <div className="flex flex-wrap items-center gap-2 border-t border-stone-800/80 pt-2.5 text-[11px]">
          <span className="text-stone-500">Baixar demo (externo):</span>
          {DEMO_SOURCES.map((src) => (
            <button
              key={src.label}
              type="button"
              onClick={() => onOpenExternal(src.url)}
              className="inline-flex items-center gap-1 rounded border border-stone-700/80 bg-[#121110] px-2 py-0.5 font-medium text-stone-300 hover:border-[#c8a97e] hover:text-[#e6cfab]"
            >
              <ExternalLink className="h-3 w-3" />
              {src.label}
            </button>
          ))}
        </div>

        {importProgress && (
          <div className="inline-flex items-center gap-2 rounded-md border border-[#c8a97e]/35 bg-[#121110] px-3 py-1.5 text-xs text-[#e6cfab]">
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            {importProgress}
          </div>
        )}

        {importNotice && (
          <div className={`rounded-md border px-3 py-2 text-xs ${noticeClass}`}>
            {importNotice.text}
          </div>
        )}

        {batchSummary && (
          <div className="rounded-md border border-stone-800 bg-[#121110]/90 p-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="tabular-nums flex flex-wrap items-center gap-3">
                <span className="font-semibold text-emerald-400">
                  {batchSummary.imported} importado(s)
                </span>
                <span className="font-semibold text-[#f2c46d]">
                  {batchSummary.skipped} ignorado(s)/duplicado(s)
                </span>
                <span
                  className={`font-semibold ${
                    batchSummary.failed > 0 ? "text-red-400" : "text-stone-400"
                  }`}
                >
                  {batchSummary.failed} falha(s)
                </span>
              </div>
              <button
                type="button"
                onClick={onDismissBatchSummary}
                className="text-[11px] font-semibold text-stone-400 hover:text-stone-200"
              >
                Fechar
              </button>
            </div>
            {Array.isArray(batchSummary.results) &&
              batchSummary.results.some((r) => Boolean(r.error)) && (
                <ul className="mt-2 space-y-1 border-t border-stone-800 pt-2 text-[11px] text-red-300">
                  {batchSummary.results
                    .filter((r) => Boolean(r.error))
                    .map((r, idx) => (
                      <li key={`${r.fileName}-${idx}`}>
                        <strong className="text-red-200">{r.fileName}:</strong> {r.error}
                      </li>
                    ))}
                </ul>
              )}
          </div>
        )}

        <WhereToFindDemos />

        {scannedDemos.length > 0 && (
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-stone-400">
              <span>
                {scannedDemos.length} arquivo(s) encontrados em{" "}
                <span className="font-mono text-stone-300">{scannedDir}</span>
              </span>
              <button
                type="button"
                disabled={demoBusy || clearingHistory || !scannedDir}
                onClick={() => onRunImportDirectory(scannedDir)}
                className="inline-flex items-center gap-1 rounded border border-[#c8a97e]/50 bg-[#c8a97e]/12 px-2.5 py-1 text-[11px] font-semibold text-[#e6cfab] transition-colors hover:bg-[#c8a97e]/20 disabled:opacity-60"
              >
                <FolderPlus className="h-3 w-3" />
                Importar todos da pasta
              </button>
            </div>
            <div className="max-h-44 divide-y divide-stone-800/80 overflow-y-auto rounded-md border border-stone-800 bg-[#121110]/85">
              {scannedDemos.map((entry) => (
                <div
                  key={entry.path}
                  className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                >
                  <div className="min-w-0">
                    <div className="truncate font-semibold text-stone-100">{entry.fileName}</div>
                    <div className="tabular-nums truncate text-[10px] text-stone-500">
                      {entry.sizeMb} · {entry.modTime} · {entry.dir}
                    </div>
                  </div>
                  <button
                    type="button"
                    disabled={demoBusy}
                    onClick={() => onImportSingleFile(entry.path)}
                    className="rounded border border-stone-700 bg-[#191715] px-2.5 py-1 text-[11px] font-semibold text-[#e6cfab] hover:border-[#c8a97e] disabled:opacity-60"
                  >
                    Importar
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {comparedMatches.length >= 2 && (
        <section className="hud-panel space-y-3 rounded-lg p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#e6cfab]">
              Comparação lado a lado ({comparedMatches.length} partidas)
            </h2>
            <button
              type="button"
              onClick={onClearCompare}
              className="text-[11px] font-semibold text-stone-400 hover:text-stone-200"
            >
              Limpar seleção
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-stone-800 text-[10px] uppercase tracking-[0.1em] text-stone-500">
                <tr>
                  <th className="py-2 pr-3">Mapa</th>
                  <th className="py-2 pr-3">Placar</th>
                  <th className="py-2 pr-3">K/D</th>
                  <th className="py-2 pr-3">K/D/A</th>
                  <th className="py-2 pr-3">Rounds</th>
                  <th className="py-2 pr-3">Alertas</th>
                  <th className="py-2 text-right">Ação</th>
                </tr>
              </thead>
              <tbody className="tabular-nums divide-y divide-stone-800/70">
                {comparedMatches.map((m) => (
                  <tr key={matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion)}>
                    <td className="py-2 pr-3 font-semibold text-stone-100">{m.mapName}</td>
                    <td className="py-2 pr-3 text-stone-300">{m.scoreLabel}</td>
                    <td className="py-2 pr-3 font-semibold text-[#e6cfab]">{m.kdValue}</td>
                    <td className="py-2 pr-3 text-stone-300">{m.kdaLabel}</td>
                    <td className="py-2 pr-3 text-stone-400">{m.roundsLabel}</td>
                    <td className="py-2 pr-3">
                      {Array.isArray(m.focusTags) && m.focusTags.length > 0
                        ? m.focusTags.join(", ")
                        : "Estável"}
                    </td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        onClick={() => onOpenMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)}
                        className="font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
                      >
                        Abrir
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
        {safeMatches.map((m) => {
          const key = matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion);
          const isCompared = compareKeys.includes(key);
          const tags = Array.isArray(m.focusTags) ? m.focusTags : [];
          return (
            <div
              key={key}
              className={`hud-panel flex flex-col justify-between rounded-lg p-4 transition-colors ${
                isCompared ? "border-[#c8a97e]" : "hover:border-[#c8a97e]/60"
              }`}
            >
              <button
                type="button"
                onClick={() => onOpenMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)}
                className="text-left"
              >
                <div className="flex items-center justify-between">
                  <span className="text-base font-bold text-stone-100">{m.mapName}</span>
                  <span className="tabular-nums text-xs font-semibold text-stone-300">
                    {m.scoreLabel}
                  </span>
                </div>
                <div className="tabular-nums mt-1 text-xs text-stone-400">
                  {m.roundsLabel} · K/D {m.kdValue} ({m.kdaLabel})
                </div>
                <div className="mt-2 flex flex-wrap gap-1">
                  {tags.length > 0 ? (
                    tags.map((ft) => (
                      <span
                        key={ft}
                        className="rounded border border-[#e5a93c]/35 bg-[#e5a93c]/12 px-2 py-0.5 text-[10px] font-medium text-[#f2c46d]"
                      >
                        {ft}
                      </span>
                    ))
                  ) : (
                    <span className="rounded border border-emerald-500/30 bg-emerald-500/12 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                      Sem alertas fortes
                    </span>
                  )}
                </div>
              </button>

              <div className="mt-3 flex items-center justify-between border-t border-stone-800/80 pt-2">
                <button
                  type="button"
                  onClick={() => onToggleCompare(key)}
                  className={`text-[11px] font-semibold transition-colors ${
                    isCompared ? "text-[#e6cfab]" : "text-stone-400 hover:text-stone-200"
                  }`}
                >
                  {isCompared ? "✓ Selecionada p/ comparar" : "+ Comparar"}
                </button>
                <button
                  type="button"
                  onClick={() => onOpenMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)}
                  className="text-[11px] font-semibold text-stone-300 hover:text-[#e6cfab]"
                >
                  Detalhes →
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
