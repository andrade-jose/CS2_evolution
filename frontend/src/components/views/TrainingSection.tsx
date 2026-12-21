import { Compass, Crown, ExternalLink, Layers, PlayCircle, Target, Users } from "lucide-react";
import { useEffect, useState } from "react";
import type { CoachOverview, PlayerRole, SideFilter } from "../../types/coach";
import { CalloutCard } from "../CoachCards";

type TrainingTrackKey = "Geral" | PlayerRole;

const VIDEO_THEMES = [
  "Todos",
  "Mira & Movimentação",
  "Trocas & Abertura",
  "Utilitários & Economia",
];

const TRAINING_TRACKS: TrainingTrackKey[] = ["Geral", "AWPer", "Rifler", "Suporte"];

const ROLE_TRACK_META: Record<TrainingTrackKey, { subtitle: string; drills: string[] }> = {
  Geral: {
    subtitle: "Fundamentos universais aplicáveis a qualquer função ou lado da partida.",
    drills: [
      "10 min de aquecimento focado em altura de mira (crosshair placement) e parada antes de atirar.",
      "Revise o minimapa a cada 2–3 segundos para jogar em dupla, garantir trocas e evitar mortes isoladas.",
      "Nos 10s iniciais do freeze time, alinhe a economia do time e defina qual utilitária usar antes do primeiro duelo.",
    ],
  },
  AWPer: {
    subtitle: "Posicionamento seguro, conversão de primeiro tiro e disciplina econômica.",
    drills: [
      "10 min de aquecimento focado em ângulos de abertura e reposicionamento imediato após o primeiro disparo.",
      "Defina sempre 1 rota de recuo antes de segurar um pixel — evite trocas prolongadas em curta distância.",
      "Combine com o time quando salvar a AWP e não force compras que atrasem o ciclo do rifle longo.",
    ],
  },
  Rifler: {
    subtitle: "Parada (counter-strafe), altura de mira e agressividade com troca garantida.",
    drills: [
      "10 min de DM ou bots priorizando counter-strafe seco + rajadas curtas na altura da cabeça.",
      "Antes de abrir qualquer ângulo disputado, confirme no radar se um aliado está perto para fazer a troca.",
      "Pratique limpar 1 ângulo por vez mantendo o crosshair colado na quina de saída.",
    ],
  },
  Suporte: {
    subtitle: "Utilitárias de impacto, troca rápida e disciplina de economia e kit CT.",
    drills: [
      "Separe 2 pop-flashes e 1 smoke padrão do mapa atual para usar antes de entrar em duelo decisivo.",
      "Jogue em dupla nos avanços e retakes: priorize cegar ou trocar o abate para o companheiro de ponta.",
      "De CT, valide se o bombsite já tem ao menos 1–2 kits de desarme antes de investir em granadas extras.",
    ],
  },
};

const ROLE_TRACK_ICON: Record<TrainingTrackKey, typeof Target> = {
  Geral: Layers,
  AWPer: Target,
  Rifler: Compass,
  Suporte: Users,
};

interface TrainingSectionProps {
  overview: CoachOverview;
  selectedSteamId: string;
  selectedSide: SideFilter;
  isIgl: boolean;
  onOpenMatch: (sha: string, sid: string, ruleset: string) => void;
  onOpenExternal: (url: string) => void;
}

export function TrainingSection({
  overview,
  selectedSteamId,
  selectedSide,
  isIgl,
  onOpenMatch,
  onOpenExternal,
}: TrainingSectionProps) {
  const [videoTheme, setVideoTheme] = useState("Todos");
  const [roleTrackOverride, setRoleTrackOverride] = useState<TrainingTrackKey | null>(null);
  const [showAllRoleVideos, setShowAllRoleVideos] = useState(false);

  useEffect(() => {
    setRoleTrackOverride(null);
    setShowAllRoleVideos(false);
  }, [selectedSteamId, selectedSide]);

  const safeTrainingPlan = Array.isArray(overview.trainingPlan) ? overview.trainingPlan : [];
  const safeTrainingVideos = Array.isArray(overview.trainingVideos) ? overview.trainingVideos : [];

  const closestRole: PlayerRole = overview.roleProfile?.closestRole ?? "Rifler";
  const activeRoleTrack: TrainingTrackKey = roleTrackOverride ?? closestRole;
  const ActiveRoleIcon = ROLE_TRACK_ICON[activeRoleTrack];

  const filteredVideos = safeTrainingVideos.filter((v) => {
    const themeOk = videoTheme === "Todos" || v.theme === videoTheme;
    const roleOk =
      showAllRoleVideos ||
      activeRoleTrack === "Geral" ||
      !Array.isArray(v.roles) ||
      v.roles.length === 0 ||
      v.roles.includes(activeRoleTrack);
    return themeOk && roleOk;
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-stone-100">Plano de Treino</h1>
        <p className="text-sm text-stone-400">
          Prioridades práticas e vídeos curados do YouTube ligados ao seu desempenho.
        </p>
      </div>

      {safeTrainingPlan.length > 0 ? (
        <div className="space-y-3">
          {safeTrainingPlan.map((item, idx) => (
            <CalloutCard key={item.ruleId ?? idx} callout={item} onOpenMatch={onOpenMatch} />
          ))}
        </div>
      ) : (
        overview.headline && <CalloutCard callout={overview.headline} />
      )}

      <section className="hud-panel space-y-3 rounded-lg p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-[0.14em] text-stone-400">
              Plano Geral &amp; Trilhas por perfil
            </div>
            <p className="text-xs text-stone-300">
              Pré-selecionada conforme sua maior afinidade ({closestRole}). Use{" "}
              <strong>Plano Geral</strong> para fundamentos de qualquer função.
            </p>
          </div>
          <div
            role="group"
            aria-label="Selecionar plano geral ou trilha por perfil"
            className="inline-flex flex-wrap items-center gap-1 rounded-md border border-stone-700/80 bg-[#121110] p-1"
          >
            {TRAINING_TRACKS.map((role) => {
              const active = activeRoleTrack === role;
              const isClosest = role === closestRole;
              const Icon = ROLE_TRACK_ICON[role];
              const label = role === "Geral" ? "Plano Geral" : role;
              return (
                <button
                  key={role}
                  type="button"
                  onClick={() => {
                    setRoleTrackOverride(role);
                    setShowAllRoleVideos(false);
                  }}
                  className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                    active
                      ? "bg-[#e5a93c]/20 text-[#f2c46d] ring-1 ring-[#e5a93c]/45"
                      : "text-stone-400 hover:text-stone-200"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                  {isClosest && (
                    <span className="rounded bg-[#c8a97e]/20 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.05em] text-[#e6cfab]">
                      Seu perfil
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        </div>

        <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
          <div className="flex items-center gap-2 text-sm font-bold text-stone-100">
            <ActiveRoleIcon className="h-4 w-4 text-[#e5a93c]" />
            <span>
              {activeRoleTrack === "Geral"
                ? "Plano Geral (todas as funções)"
                : `Trilha ${activeRoleTrack}`}
            </span>
          </div>
          <p className="mt-0.5 text-xs text-stone-400">
            {ROLE_TRACK_META[activeRoleTrack].subtitle}
          </p>
          <ul className="mt-2.5 space-y-1.5 text-xs text-stone-200">
            {ROLE_TRACK_META[activeRoleTrack].drills.map((drill, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#e5a93c]" />
                <span>{drill}</span>
              </li>
            ))}
          </ul>
          {isIgl && (
            <div className="mt-3 flex items-start gap-2 rounded border border-[#c8a97e]/35 bg-[#c8a97e]/10 px-2.5 py-2 text-[11px] text-[#e6cfab]">
              <Crown className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>
                <strong>Complemento IGL / Capitão:</strong> confirme economia e plano do próximo round nos primeiros 10s do freeze time sem abrir mão da sua trilha {activeRoleTrack}.
              </span>
            </div>
          )}
        </div>
      </section>

      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-[0.08em] text-stone-200">
            <PlayCircle className="h-4 w-4 text-[#e5a93c]" />
            Vídeos curados no YouTube
          </h2>
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowAllRoleVideos((v) => !v)}
              className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                showAllRoleVideos
                  ? "border-[#e5a93c]/55 bg-[#e5a93c]/15 text-[#f2c46d]"
                  : "border-stone-700/80 bg-[#121110] text-stone-400 hover:text-stone-200"
              }`}
            >
              {showAllRoleVideos ? "Todos os perfis" : `Filtrando: ${activeRoleTrack}`}
            </button>
            {VIDEO_THEMES.map((theme) => {
              const active = videoTheme === theme;
              return (
                <button
                  key={theme}
                  type="button"
                  onClick={() => setVideoTheme(theme)}
                  className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                    active
                      ? "border-[#c8a97e]/65 bg-[#c8a97e]/15 text-[#e6cfab]"
                      : "border-stone-700/80 bg-[#121110] text-stone-400 hover:text-stone-200"
                  }`}
                >
                  {theme}
                </button>
              );
            })}
          </div>
        </div>

        {filteredVideos.length === 0 ? (
          <div className="hud-panel rounded-lg p-5 text-center text-xs text-stone-400">
            Nenhum vídeo encontrado para a combinação{" "}
            <strong className="text-stone-200">{activeRoleTrack}</strong> +{" "}
            <strong className="text-stone-200">{videoTheme}</strong>.{" "}
            <button
              type="button"
              onClick={() => {
                setShowAllRoleVideos(true);
                setVideoTheme("Todos");
              }}
              className="font-semibold text-[#f2c46d] hover:underline"
            >
              Mostrar todos os vídeos
            </button>
          </div>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {filteredVideos.map((v) => (
              <div
                key={v.id}
                className={`hud-panel flex flex-col justify-between rounded-lg p-4 ${
                  v.matched ? "border-l-[3px] border-l-[#e5a93c]" : ""
                }`}
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-[10px]">
                    <span className="font-semibold uppercase tracking-[0.1em] text-[#c8a97e]">
                      {v.theme}
                    </span>
                    <div className="flex items-center gap-1.5">
                      {v.matched && (
                        <span className="rounded border border-[#e5a93c]/45 bg-[#e5a93c]/15 px-2 py-0.5 font-semibold text-[#f2c46d]">
                          Recomendado
                        </span>
                      )}
                      <span className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 font-mono text-stone-300">
                        {v.timestampLabel}
                      </span>
                    </div>
                  </div>
                  <h3 className="mt-2 text-sm font-bold text-stone-100">{v.title}</h3>
                  <div className="mt-0.5 text-[11px] text-stone-400">Canal: {v.channel}</div>
                  <p className="mt-2 text-xs text-stone-300">{v.practicalFocus}</p>
                  <p className="mt-1 text-[11px] text-stone-400">
                    Quando aplicar: {v.whenToApply}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onOpenExternal(v.url)}
                  className="mt-3 inline-flex w-fit items-center gap-1.5 rounded-md border border-[#e5a93c]/45 bg-[#e5a93c]/12 px-3 py-1.5 text-xs font-semibold text-[#f2c46d] transition-colors hover:bg-[#e5a93c]/20"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  Assistir no YouTube
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
