import {
  BookOpen,
  LayoutGrid,
  Loader2,
  Pencil,
  Plus,
  Trash2,
  Users,
  X,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { deleteTactic, formatBridgeError, listTactics, saveTactic } from "../lib/bridge";
import type { Tactic, TacticCategory, TacticInput, TacticSide } from "../types/coach";
import { TacticalBoard } from "./TacticalBoard";
import { CtShieldIcon, GrenadeSmokeIcon, TrStarIcon } from "./TacticalIcons";

const TACTIC_MAPS = [
  "de_mirage",
  "de_inferno",
  "de_dust2",
  "de_nuke",
  "de_ancient",
  "de_anubis",
  "de_train",
];

const TACTIC_CATEGORIES: TacticCategory[] = [
  "Default",
  "Spawn",
  "Execute",
  "Rush",
  "Retake",
  "Eco/Force",
];

function emptyForm(defaultMap: string): TacticInput {
  return {
    id: 0,
    map: defaultMap && TACTIC_MAPS.includes(defaultMap) ? defaultMap : "de_mirage",
    side: "CT",
    category: "Default",
    title: "",
    summary: "",
    positions: "",
    spawnNotes: "",
    utilityNotes: "",
    boardJson: "",
  };
}

export function TacticsView({ defaultMap = "" }: { defaultMap?: string }) {
  const [subTab, setSubTab] = useState<"playbook" | "board">("playbook");
  const [boardTacticId, setBoardTacticId] = useState<number | null>(null);
  const [mapFilter, setMapFilter] = useState(
    defaultMap && TACTIC_MAPS.includes(defaultMap) ? defaultMap : ""
  );
  const [sideFilter, setSideFilter] = useState<"" | TacticSide>("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [tactics, setTactics] = useState<Tactic[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  // Modal de criação / edição
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState<TacticInput>(() => emptyForm(defaultMap));
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Confirmação em 2 cliques para exclusão
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await listTactics(mapFilter, sideFilter, categoryFilter);
        if (!active) return;
        setTactics(Array.isArray(res) ? res : []);
      } catch (err) {
        if (!active) return;
        setTactics([]);
        setError(formatBridgeError(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [mapFilter, sideFilter, categoryFilter, reloadToken]);

  function openNewModal() {
    setForm(emptyForm(mapFilter || defaultMap));
    setFormError(null);
    setModalOpen(true);
  }

  function openEditModal(t: Tactic) {
    setForm({
      id: t.id,
      map: t.map || "de_mirage",
      side: t.side === "TR" ? "TR" : "CT",
      category: t.category || "Default",
      title: t.title || "",
      summary: t.summary || "",
      positions: t.positions || "",
      spawnNotes: t.spawnNotes || "",
      utilityNotes: t.utilityNotes || "",
      boardJson: t.boardJson || "",
    });
    setFormError(null);
    setModalOpen(true);
  }

  async function handleSaveBoard(tactic: Tactic, boardJson: string) {
    const saved = await saveTactic({
      id: tactic.id,
      map: tactic.map,
      side: tactic.side,
      category: tactic.category,
      title: tactic.title,
      summary: tactic.summary,
      positions: tactic.positions,
      spawnNotes: tactic.spawnNotes || "",
      utilityNotes: tactic.utilityNotes || "",
      boardJson,
    });
    setTactics((prev) =>
      prev.map((item) => (item.id === saved.id ? saved : item))
    );
  }

  function openBoardForTactic(t: Tactic) {
    setBoardTacticId(t.id);
    setSubTab("board");
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!form.map.trim()) {
      setFormError("Selecione o mapa da tática.");
      return;
    }
    if (!form.title.trim()) {
      setFormError("Informe o título da tática.");
      return;
    }
    if (!form.summary.trim()) {
      setFormError("Informe um resumo curto da jogada.");
      return;
    }
    if (!form.positions.trim()) {
      setFormError("Informe a divisão dos 5 jogadores (posições).");
      return;
    }

    setSaving(true);
    setFormError(null);
    try {
      await saveTactic({
        ...form,
        map: form.map.trim().toLowerCase(),
        title: form.title.trim(),
        summary: form.summary.trim(),
        positions: form.positions.trim(),
        spawnNotes: form.spawnNotes.trim(),
        utilityNotes: form.utilityNotes.trim(),
      });
      setModalOpen(false);
      setReloadToken((n) => n + 1);
    } catch (err) {
      setFormError(formatBridgeError(err));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id: number) {
    if (confirmDeleteId !== id) {
      setConfirmDeleteId(id);
      return;
    }
    setDeletingId(id);
    setError(null);
    try {
      await deleteTactic(id);
      setConfirmDeleteId(null);
      setReloadToken((n) => n + 1);
    } catch (err) {
      setError(formatBridgeError(err));
    } finally {
      setDeletingId(null);
    }
  }

  const safeTactics = Array.isArray(tactics) ? tactics : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#c8a97e]/40 bg-[#c8a97e]/12 text-[#e6cfab]">
            <BookOpen className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-stone-100">
              {subTab === "playbook" ? "Playbook de Táticas" : "Quadro Tático 2D"}
            </h1>
            <p className="text-xs text-stone-400">
              {subTab === "playbook"
                ? "Jogadas offline prontas para PUG por mapa, lado e categoria — crie e edite as suas."
                : "Radar 2D offline com tokens 1–5, utilitárias, passos (keyframes) e reprodução animada."}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div
            role="tablist"
            aria-label="Sub-abas de Táticas"
            className="inline-flex items-center rounded-md border border-stone-700/80 bg-[#121110] p-0.5"
          >
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "playbook"}
              onClick={() => setSubTab("playbook")}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-semibold transition-colors ${
                subTab === "playbook"
                  ? "bg-[#c8a97e]/20 text-[#e6cfab] ring-1 ring-[#c8a97e]/45"
                  : "text-stone-400 hover:text-stone-200"
              }`}
            >
              <BookOpen className="h-3.5 w-3.5" />
              Playbook
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={subTab === "board"}
              onClick={() => setSubTab("board")}
              className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-semibold transition-colors ${
                subTab === "board"
                  ? "bg-[#e5a93c]/20 text-[#f2c46d] ring-1 ring-[#e5a93c]/45"
                  : "text-stone-400 hover:text-stone-200"
              }`}
            >
              <LayoutGrid className="h-3.5 w-3.5" />
              Quadro Tático
            </button>
          </div>
          {subTab === "playbook" && (
            <button
              type="button"
              onClick={openNewModal}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3.5 py-2 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97]"
            >
              <Plus className="h-4 w-4" />
              Nova Tática
            </button>
          )}
        </div>
      </div>

      {/* Filtros */}
      <div className="hud-panel flex flex-wrap items-end gap-3 rounded-lg p-3.5">
        <div>
          <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
            Mapa
          </label>
          <select
            value={mapFilter}
            onChange={(e) => setMapFilter(e.target.value)}
            className="rounded-md border border-stone-700/80 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
          >
            <option value="">Todos os mapas</option>
            {TACTIC_MAPS.map((mp) => (
              <option key={mp} value={mp}>
                {mp}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
            Lado
          </label>
          <div
            role="group"
            aria-label="Filtrar táticas por lado"
            className="inline-flex items-center rounded-md border border-stone-700/80 bg-[#121110] p-0.5"
          >
            {(
              [
                { key: "", label: "Todos" },
                { key: "CT", label: "CT" },
                { key: "TR", label: "TR" },
              ] as const
            ).map((opt) => {
              const active = sideFilter === opt.key;
              const activeClass =
                opt.key === "CT"
                  ? "bg-[#5ea8e6]/20 text-[#7cc0f5] ring-1 ring-[#5ea8e6]/50"
                  : opt.key === "TR"
                    ? "bg-[#e5a93c]/20 text-[#f2c46d] ring-1 ring-[#e5a93c]/50"
                    : "bg-stone-700/60 text-stone-100";
              return (
                <button
                  key={opt.label}
                  type="button"
                  onClick={() => setSideFilter(opt.key)}
                  className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.06em] transition-colors ${
                    active ? activeClass : "text-stone-400 hover:text-stone-200"
                  }`}
                >
                  {opt.key === "CT" && <CtShieldIcon className="h-3.5 w-3.5" />}
                  {opt.key === "TR" && <TrStarIcon className="h-3.5 w-3.5" />}
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
            Categoria
          </label>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-md border border-stone-700/80 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
          >
            <option value="">Todas as categorias</option>
            {TACTIC_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>

        <div className="tabular-nums ml-auto text-[11px] font-semibold uppercase tracking-[0.1em] text-stone-400">
          {safeTactics.length} tática(s)
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-500/40 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-300">
          {error}
        </div>
      )}

      {subTab === "board" ? (
        loading ? (
          <div className="hud-panel flex items-center gap-2 rounded-lg p-6 text-xs text-stone-400">
            <Loader2 className="h-4 w-4 animate-spin text-[#c8a97e]" />
            Carregando táticas para o quadro…
          </div>
        ) : (
          <TacticalBoard
            tactics={safeTactics}
            selectedTacticId={boardTacticId}
            onSelectTactic={setBoardTacticId}
            onSaveBoard={handleSaveBoard}
          />
        )
      ) : loading ? (
        <div className="hud-panel flex items-center gap-2 rounded-lg p-6 text-xs text-stone-400">
          <Loader2 className="h-4 w-4 animate-spin text-[#c8a97e]" />
          Carregando playbook…
        </div>
      ) : safeTactics.length === 0 ? (
        <div className="hud-panel rounded-lg border-dashed border-stone-700 p-8 text-center">
          <p className="text-sm font-semibold text-stone-200">
            Nenhuma tática encontrada para este filtro
          </p>
          <p className="mt-1 text-xs text-stone-400">
            Ajuste os filtros acima ou crie uma tática personalizada.
          </p>
          <button
            type="button"
            onClick={openNewModal}
            className="mt-4 inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3.5 py-1.5 text-xs font-semibold text-stone-950 hover:bg-[#d9be97]"
          >
            <Plus className="h-3.5 w-3.5" />
            Nova Tática
          </button>
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {safeTactics.map((t) => {
            const isCt = t.side === "CT";
            const isConfirming = confirmDeleteId === t.id;
            return (
              <article
                key={t.id}
                className={`hud-panel flex flex-col justify-between rounded-lg border-l-[3px] p-4 ${
                  isCt ? "border-l-[#5ea8e6]" : "border-l-[#e5a93c]"
                }`}
              >
                <div className="space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.08em]">
                      <span
                        className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 ${
                          isCt
                            ? "border-[#5ea8e6]/45 bg-[#5ea8e6]/15 text-[#7cc0f5]"
                            : "border-[#e5a93c]/45 bg-[#e5a93c]/15 text-[#f2c46d]"
                        }`}
                      >
                        {isCt ? (
                          <CtShieldIcon className="h-3 w-3" />
                        ) : (
                          <TrStarIcon className="h-3 w-3" />
                        )}
                        {t.side}
                      </span>
                      <span className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 text-stone-300">
                        {t.map}
                      </span>
                      <span className="rounded border border-[#c8a97e]/35 bg-[#c8a97e]/12 px-2 py-0.5 text-[#e6cfab]">
                        {t.category}
                      </span>
                      {t.isCustom && (
                        <span className="rounded border border-emerald-500/35 bg-emerald-500/12 px-2 py-0.5 text-emerald-300">
                          Minha tática
                        </span>
                      )}
                      {t.boardJson && (
                        <span className="rounded border border-[#e5a93c]/40 bg-[#e5a93c]/12 px-2 py-0.5 text-[#f2c46d]">
                          Quadro salvo
                        </span>
                      )}
                    </div>
                  </div>

                  <div>
                    <h3 className="text-base font-bold tracking-tight text-stone-100">
                      {t.title}
                    </h3>
                    <p className="mt-1 text-xs text-stone-300">{t.summary}</p>
                  </div>

                  <div className="space-y-1.5 text-[11px]">
                    <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-2">
                      <div className="mb-0.5 inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-500">
                        <Users className="h-3 w-3 text-[#c8a97e]" />
                        Posições (5 jogadores)
                      </div>
                      <p className="text-stone-200">{t.positions}</p>
                    </div>

                    {t.spawnNotes && (
                      <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-2">
                        <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-[0.1em] text-[#e6cfab]">
                          Variação por spawn
                        </div>
                        <p className="text-stone-300">{t.spawnNotes}</p>
                      </div>
                    )}

                    {t.utilityNotes && (
                      <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-2">
                        <div className="mb-0.5 inline-flex items-center gap-1 text-[10px] font-semibold uppercase tracking-[0.1em] text-[#f2c46d]">
                          <GrenadeSmokeIcon className="h-3 w-3" />
                          Utilitárias principais
                        </div>
                        <p className="text-stone-300">{t.utilityNotes}</p>
                      </div>
                    )}
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap items-center justify-end gap-2 border-t border-stone-800/80 pt-2.5">
                  <button
                    type="button"
                    onClick={() => openBoardForTactic(t)}
                    className="mr-auto inline-flex items-center gap-1 rounded border border-[#e5a93c]/40 bg-[#e5a93c]/10 px-2.5 py-1 text-[11px] font-semibold text-[#f2c46d] transition-colors hover:bg-[#e5a93c]/20"
                  >
                    <LayoutGrid className="h-3 w-3" />
                    Quadro Tático
                  </button>
                  <button
                    type="button"
                    onClick={() => openEditModal(t)}
                    className="inline-flex items-center gap-1 rounded border border-stone-700 bg-[#121110] px-2.5 py-1 text-[11px] font-semibold text-stone-200 transition-colors hover:border-[#c8a97e] hover:text-[#e6cfab]"
                  >
                    <Pencil className="h-3 w-3" />
                    Editar
                  </button>
                  <button
                    type="button"
                    disabled={deletingId === t.id}
                    onClick={() => void handleDelete(t.id)}
                    onBlur={() => {
                      if (confirmDeleteId === t.id) setConfirmDeleteId(null);
                    }}
                    className={`inline-flex items-center gap-1 rounded border px-2.5 py-1 text-[11px] font-semibold transition-colors disabled:opacity-60 ${
                      isConfirming
                        ? "border-red-500/60 bg-red-500/20 text-red-200"
                        : "border-stone-700 bg-[#121110] text-stone-400 hover:border-red-500/50 hover:text-red-300"
                    }`}
                  >
                    {deletingId === t.id ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : (
                      <Trash2 className="h-3 w-3" />
                    )}
                    {isConfirming ? "Confirmar?" : "Excluir"}
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Modal Nova / Editar Tática */}
      {modalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label={form.id > 0 ? "Editar tática" : "Nova tática"}
        >
          <form
            onSubmit={(e) => void handleSubmit(e)}
            className="hud-panel max-h-[90vh] w-full max-w-xl space-y-3.5 overflow-y-auto rounded-lg border-[#c8a97e]/35 p-5"
          >
            <div className="flex items-center justify-between border-b border-stone-800 pb-2.5">
              <h2 className="text-base font-bold text-stone-100">
                {form.id > 0 ? "Editar Tática" : "Nova Tática"}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                aria-label="Fechar formulário"
                className="rounded p-1 text-stone-400 hover:bg-stone-800 hover:text-stone-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {formError && (
              <div className="rounded-md border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
                {formError}
              </div>
            )}

            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                  Mapa *
                </label>
                <select
                  value={form.map}
                  onChange={(e) => setForm((f) => ({ ...f, map: e.target.value }))}
                  className="w-full rounded-md border border-stone-700 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
                >
                  {TACTIC_MAPS.map((mp) => (
                    <option key={mp} value={mp}>
                      {mp}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                  Lado *
                </label>
                <select
                  value={form.side}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      side: e.target.value === "TR" ? "TR" : "CT",
                    }))
                  }
                  className="w-full rounded-md border border-stone-700 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
                >
                  <option value="CT">CT</option>
                  <option value="TR">TR</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                  Categoria *
                </label>
                <select
                  value={form.category}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      category: e.target.value as TacticCategory,
                    }))
                  }
                  className="w-full rounded-md border border-stone-700 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
                >
                  {TACTIC_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                Título *
              </label>
              <input
                type="text"
                value={form.title}
                onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
                placeholder="Ex.: Split A com flash alta da Varanda"
                className="w-full rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                Resumo da jogada *
              </label>
              <textarea
                rows={2}
                value={form.summary}
                onChange={(e) => setForm((f) => ({ ...f, summary: e.target.value }))}
                placeholder="Objetivo principal e tempo de execução..."
                className="w-full rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                Posições (divisão dos 5 jogadores) *
              </label>
              <input
                type="text"
                value={form.positions}
                onChange={(e) => setForm((f) => ({ ...f, positions: e.target.value }))}
                placeholder="Ex.: A: 2 · Mid: 1 · B: 2"
                className="w-full rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                Variação por spawn (opcional)
              </label>
              <textarea
                rows={2}
                value={form.spawnNotes}
                onChange={(e) => setForm((f) => ({ ...f, spawnNotes: e.target.value }))}
                placeholder="Quando vale quebrar o padrão por spawn favorável..."
                className="w-full rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
              />
            </div>

            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
                Utilitárias principais (opcional)
              </label>
              <textarea
                rows={2}
                value={form.utilityNotes}
                onChange={(e) => setForm((f) => ({ ...f, utilityNotes: e.target.value }))}
                placeholder="Smokes, molotovs e flashes essenciais..."
                className="w-full rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
              />
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-stone-800 pt-3">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded-md border border-stone-700 bg-[#121110] px-3.5 py-1.5 text-xs font-semibold text-stone-300 hover:border-stone-500"
              >
                Cancelar
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-4 py-1.5 text-xs font-semibold text-stone-950 hover:bg-[#d9be97] disabled:opacity-60"
              >
                {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                {form.id > 0 ? "Salvar alterações" : "Criar tática"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
