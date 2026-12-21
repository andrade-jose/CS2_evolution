import { ChevronDown, ChevronUp } from "lucide-react";
import { useState } from "react";
import type { CoachTone, SideFilter } from "../../types/coach";

export function toneTextClass(tone: CoachTone): string {
  switch (tone) {
    case "priority":
      return "text-red-400";
    case "attention":
      return "text-[#f2c46d]";
    case "ok":
      return "text-emerald-400";
    default:
      return "text-stone-100";
  }
}

export function sideLabel(side: SideFilter): string {
  switch (side) {
    case "ct":
      return "CT";
    case "tr":
      return "TR";
    default:
      return "Geral";
  }
}

export const DEMO_SOURCES = [
  {
    label: "Steam Replays",
    url: "https://steamcommunity.com/my/gcpd/730?tab=matchhistorypremier",
  },
  { label: "FACEIT", url: "https://www.faceit.com/" },
  { label: "Leetify", url: "https://leetify.com/" },
];

export function matchKey(sha: string, sid: string, ruleset: string): string {
  return `${sha}::${sid}::${ruleset}`;
}

export function WhereToFindDemos() {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded-lg border border-stone-800/90 bg-[#151412]/90 text-left">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-3.5 py-2 text-xs font-semibold text-stone-300 transition-colors hover:text-[#e6cfab]"
      >
        <span>Onde encontrar suas demos?</span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>
      {open && (
        <div className="grid gap-2.5 border-t border-stone-800/90 p-3.5 text-[11px] text-stone-300 md:grid-cols-2">
          <div className="rounded-md border border-stone-800 bg-[#121110] p-2.5">
            <div className="mb-1 font-semibold text-[#e6cfab]">CS2 / Steam</div>
            <p className="text-stone-400">
              No jogo, baixe o replay em <strong className="text-stone-200">Assistir → Suas Partidas</strong>. Os arquivos ficam em:
            </p>
            <code className="mt-1 block break-all rounded bg-[#191715] px-2 py-1 font-mono text-[10px] text-stone-300">
              ...\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays\
            </code>
          </div>
          <div className="rounded-md border border-stone-800 bg-[#121110] p-2.5">
            <div className="mb-1 font-semibold text-[#f2c46d]">FACEIT / Leetify</div>
            <p className="text-stone-400">
              Baixe o replay pelo site oficial no navegador. Ele geralmente cai em{" "}
              <strong className="text-stone-200">Downloads</strong> como arquivo compactado (
              <code className="font-mono text-stone-300">.dem.gz</code>,{" "}
              <code className="font-mono text-stone-300">.dem.bz2</code> ou{" "}
              <code className="font-mono text-stone-300">.zip</code>) — importe direto sem descompactar.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

export function ScopeBadge({
  matchesCount,
  side,
  mapName,
}: {
  matchesCount: number;
  side: SideFilter;
  mapName: string;
}) {
  const mapLabel = mapName ? mapName : "Todos";
  return (
    <div className="tabular-nums inline-flex flex-wrap items-center gap-1.5 rounded-md border border-[#c8a97e]/30 bg-[#121110]/90 px-2.5 py-1 text-[11px] text-stone-300">
      <span className="font-semibold text-[#e6cfab]">Escopo:</span>
      <span>{matchesCount} partida(s)</span>
      <span className="text-stone-600">·</span>
      <span>
        Lado: <strong className="text-stone-100">{sideLabel(side)}</strong>
      </span>
      <span className="text-stone-600">·</span>
      <span>
        Mapa: <strong className="text-stone-100">{mapLabel}</strong>
      </span>
    </div>
  );
}
