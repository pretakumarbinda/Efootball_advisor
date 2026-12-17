import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  FolderOpen,
  KeyRound,
  Languages,
  Loader2,
  Plus,
  Rocket,
  Search,
  Sparkles,
  Trash2,
  UserCheck,
  Users,
} from "lucide-react";
import {
  analyzeSquad,
  chatWithCoach,
  deleteSavedSquad,
  fetchDiagnostics,
  fetchFilters,
  fetchHealth,
  fetchManager,
  fetchPlayer,
  listSavedSquads,
  loadSavedSquad,
  saveSquad,
  searchManagers,
  searchPlayers,
} from "./api";
import { AnalysisPanel } from "./components/AnalysisPanel";
import { PitchView } from "./components/PitchView";
import { SkillModal } from "./components/SkillModal";
import { FORMATION_PRESETS } from "./formations";
import type {
  ChatMessage,
  DiagnosticsResult,
  LanguageMode,
  Manager,
  Player,
  SavedSquadSummary,
  SquadSlot,
  TacticalAnalysis,
} from "./types";

const POSITIONS = [
  "ALL",
  "GK",
  "CB",
  "LB",
  "RB",
  "DMF",
  "CMF",
  "AMF",
  "LMF",
  "RMF",
  "LWF",
  "RWF",
  "SS",
  "CF",
];

function findBestOpenSlotIndex(
  formation: string,
  player: Player,
  xiSlots: SquadSlot[]
): number | null {
  const preset = FORMATION_PRESETS[formation] ?? FORMATION_PRESETS["4-2-1-3"];
  const occupied = new Set(xiSlots.map((s) => s.slot_index));

  const exact = preset.find(
    (t) => !occupied.has(t.slot_index) && t.pos === player.position
  );
  if (exact) return exact.slot_index;

  const addPosSet = new Set(
    (player.additional_positions ?? []).map((a) => a.position)
  );
  const fam = preset.find(
    (t) => !occupied.has(t.slot_index) && addPosSet.has(t.pos)
  );
  if (fam) return fam.slot_index;

  const firstOpen = preset.find((t) => !occupied.has(t.slot_index));
  return firstOpen ? firstOpen.slot_index : null;
}

export default function App() {
  // Meta & Settings
  const [health, setHealth] = useState<{
    db_players: number;
    db_managers: number;
    index_players: number;
    has_env_gemini_key: boolean;
  } | null>(null);
  const [apiKey, setApiKey] = useState<string>(
    () => localStorage.getItem("ef_gemini_key") || ""
  );
  const [language, setLanguage] = useState<LanguageMode>("bn_en");
  const [errorBanner, setErrorBanner] = useState<string>("");

  // Managers
  const [managers, setManagers] = useState<Manager[]>([]);
  const [managerQuery, setManagerQuery] = useState("");
  const [selectedManager, setSelectedManager] = useState<Manager | null>(null);

  // Players Catalog
  const [catalogPlayers, setCatalogPlayers] = useState<Player[]>([]);
  const [catalogTotal, setCatalogTotal] = useState(0);
  const [searchQ, setSearchQ] = useState("");
  const [posFilter, setPosFilter] = useState("ALL");
  const [styleFilter, setStyleFilter] = useState("ALL");
  const [availableStyles, setAvailableStyles] = useState<string[]>([]);
  const [offset, setOffset] = useState(0);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [fetchingId, setFetchingId] = useState<string | null>(null);

  // Squad State
  const [formation, setFormation] = useState("4-2-1-3");
  const [playstyle, setPlaystyle] = useState("Long Ball Counter");
  const [squadName, setSquadName] = useState("My Main Squad");
  const [activeSquadId, setActiveSquadId] = useState<string | null>(null);
  const [savedSquads, setSavedSquads] = useState<SavedSquadSummary[]>([]);
  const [xiSlots, setXiSlots] = useState<SquadSlot[]>([]);
  const [benchSlots, setBenchSlots] = useState<SquadSlot[]>([]);
  const [squadPlayersMap, setSquadPlayersMap] = useState<Record<string, Player>>({});
  const [diagnostics, setDiagnostics] = useState<DiagnosticsResult | null>(null);

  // Modals & AI State
  const [inspectTarget, setInspectTarget] = useState<{
    player: Player;
    roleGroup: "XI" | "BENCH";
    slotIndex: number;
  } | null>(null);
  const [analysis, setAnalysis] = useState<TacticalAnalysis | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [showAiPitch, setShowAiPitch] = useState(false);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatLoading, setChatLoading] = useState(false);

  const allSlots = useMemo(
    () => [...xiSlots, ...benchSlots],
    [xiSlots, benchSlots]
  );
  const allSquadPlayerIds = useMemo(
    () => allSlots.map((s) => s.player_id),
    [allSlots]
  );
  const squadIdSet = useMemo(() => new Set(allSquadPlayerIds), [allSquadPlayerIds]);

  const handleSaveApiKey = (val: string) => {
    setApiKey(val);
    localStorage.setItem("ef_gemini_key", val);
  };

  // Initial load
  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    fetchFilters()
      .then((res) => setAvailableStyles(res.playing_styles))
      .catch(() => {});
    listSavedSquads()
      .then((res) => setSavedSquads(res.items))
      .catch(() => {});
  }, []);

  // Load Managers
  useEffect(() => {
    const timer = setTimeout(() => {
      searchManagers(managerQuery, 40)
        .then((res) => {
          setManagers(res.items);
          if (!selectedManager && res.items.length > 0) {
            const arteta = res.items.find((m) =>
              m.name.toLowerCase().includes("arteta")
            );
            setSelectedManager(arteta || res.items[0]);
          }
        })
        .catch(() => {});
    }, 200);
    return () => clearTimeout(timer);
  }, [managerQuery, selectedManager]);

  // Load Catalog Players
  const loadCatalog = useCallback(async () => {
    setCatalogLoading(true);
    try {
      const res = await searchPlayers({
        q: searchQ,
        position: posFilter,
        style: styleFilter,
        limit: 18,
        offset,
      });
      setCatalogPlayers(res.items);
      setCatalogTotal(res.db_total);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to load players");
    } finally {
      setCatalogLoading(false);
    }
  }, [searchQ, posFilter, styleFilter, offset]);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadCatalog();
    }, 200);
    return () => clearTimeout(timer);
  }, [loadCatalog]);

  // Live zero-key diagnostics whenever squad or manager changes
  useEffect(() => {
    if (!selectedManager && allSquadPlayerIds.length === 0) {
      setDiagnostics(null);
      return;
    }
    fetchDiagnostics(selectedManager?.id ?? null, allSquadPlayerIds)
      .then((res) => {
        setDiagnostics(res);
        if (res.recommended_manager_playstyle) {
          setPlaystyle(res.recommended_manager_playstyle);
        }
      })
      .catch(() => {});
  }, [selectedManager, allSquadPlayerIds]);

  const handleSelectManager = async (mgrId: string) => {
    const found = managers.find((m) => m.id === mgrId);
    if (found && found.in_db) {
      setSelectedManager(found);
      return;
    }
    try {
      const fullMgr = await fetchManager(mgrId);
      setSelectedManager(fullMgr);
      setManagers((prev) => [fullMgr, ...prev.filter((m) => m.id !== mgrId)]);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to load manager");
    }
  };

  const ensureFullPlayer = async (p: Player): Promise<Player> => {
    if (p.in_db && p.stats && Object.keys(p.stats).length > 0) {
      return p;
    }
    setFetchingId(p.id);
    try {
      const full = await fetchPlayer(p.id);
      setCatalogPlayers((prev) =>
        prev.map((item) => (item.id === full.id ? full : item))
      );
      return full;
    } finally {
      setFetchingId(null);
    }
  };

  const handleAddPlayer = async (p: Player, target: "XI" | "BENCH") => {
    if (squadIdSet.has(p.id)) return;
    setErrorBanner("");
    try {
      const full = await ensureFullPlayer(p);
      setSquadPlayersMap((prev) => ({ ...prev, [full.id]: full }));

      if (target === "XI") {
        const openIdx = findBestOpenSlotIndex(formation, full, xiSlots);
        if (openIdx !== null) {
          const preset = FORMATION_PRESETS[formation] ?? FORMATION_PRESETS["4-2-1-3"];
          const tpl = preset.find((t) => t.slot_index === openIdx);
          setXiSlots((prev) => [
            ...prev,
            {
              slot_index: openIdx,
              role_group: "XI",
              assigned_position: tpl?.pos || full.position,
              player_id: full.id,
              custom_skills: [],
            },
          ]);
          return;
        }
      }

      setBenchSlots((prev) => [
        ...prev,
        {
          slot_index: prev.length,
          role_group: "BENCH",
          assigned_position: full.position,
          player_id: full.id,
          custom_skills: [],
        },
      ]);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Could not add player");
    }
  };

  const handleSwapSlots = (fromIndex: number, toIndex: number) => {
    const preset = FORMATION_PRESETS[formation] ?? FORMATION_PRESETS["4-2-1-3"];
    setXiSlots((prev) => {
      const fromSlot = prev.find((s) => s.slot_index === fromIndex);
      const toSlot = prev.find((s) => s.slot_index === toIndex);
      if (!fromSlot) return prev;
      const others = prev.filter(
        (s) => s.slot_index !== fromIndex && s.slot_index !== toIndex
      );
      const toPos =
        preset.find((t) => t.slot_index === toIndex)?.pos || fromSlot.assigned_position;
      const fromPos =
        preset.find((t) => t.slot_index === fromIndex)?.pos ||
        toSlot?.assigned_position ||
        "";

      const updated: SquadSlot[] = [
        ...others,
        { ...fromSlot, slot_index: toIndex, assigned_position: toPos },
      ];
      if (toSlot) {
        updated.push({ ...toSlot, slot_index: fromIndex, assigned_position: fromPos });
      }
      return updated;
    });
  };

  const handleRemoveXiSlot = (slotIndex: number) => {
    setXiSlots((prev) => prev.filter((s) => s.slot_index !== slotIndex));
  };

  const handleRemoveBench = (playerId: string) => {
    setBenchSlots((prev) =>
      prev
        .filter((s) => s.player_id !== playerId)
        .map((s, idx) => ({ ...s, slot_index: idx }))
    );
  };

  const handlePromoteBenchToXi = (benchSlot: SquadSlot) => {
    const player = squadPlayersMap[benchSlot.player_id];
    if (!player) return;
    const openIdx = findBestOpenSlotIndex(formation, player, xiSlots);
    if (openIdx === null) {
      setErrorBanner("Starting XI is full (11/11). Remove one XI slot first.");
      return;
    }
    const preset = FORMATION_PRESETS[formation] ?? FORMATION_PRESETS["4-2-1-3"];
    const tpl = preset.find((t) => t.slot_index === openIdx);
    setBenchSlots((prev) =>
      prev
        .filter((s) => s.player_id !== benchSlot.player_id)
        .map((s, idx) => ({ ...s, slot_index: idx }))
    );
    setXiSlots((prev) => [
      ...prev,
      {
        ...benchSlot,
        role_group: "XI",
        slot_index: openIdx,
        assigned_position: tpl?.pos || player.position,
      },
    ]);
  };

  const handleSaveCustomSkills = (skills: string[]) => {
    if (!inspectTarget) return;
    const updater = (list: SquadSlot[]) =>
      list.map((s) =>
        s.player_id === inspectTarget.player.id
          ? { ...s, custom_skills: skills }
          : s
      );
    if (inspectTarget.roleGroup === "XI") {
      setXiSlots(updater);
    } else {
      setBenchSlots(updater);
    }
  };

  const handleSaveSquad = async () => {
    if (!squadName.trim()) return;
    setErrorBanner("");
    try {
      const saved = await saveSquad({
        id: activeSquadId,
        name: squadName,
        manager_id: selectedManager?.id ?? null,
        formation,
        playstyle,
        slots: allSlots,
      });
      setActiveSquadId(saved.id);
      const list = await listSavedSquads();
      setSavedSquads(list.items);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to save squad");
    }
  };

  const handleLoadSquad = async (squadId: string) => {
    if (!squadId) return;
    setErrorBanner("");
    try {
      const loaded = await loadSavedSquad(squadId);
      setActiveSquadId(loaded.id);
      setSquadName(loaded.name);
      setFormation(loaded.formation || "4-2-1-3");
      setPlaystyle(loaded.playstyle || "Long Ball Counter");
      if (loaded.manager) setSelectedManager(loaded.manager);

      const pMap: Record<string, Player> = {};
      for (const p of loaded.players) {
        pMap[p.id] = p;
      }
      setSquadPlayersMap((prev) => ({ ...prev, ...pMap }));
      setXiSlots(loaded.slots.filter((s) => s.role_group === "XI"));
      setBenchSlots(loaded.slots.filter((s) => s.role_group === "BENCH"));
      setAnalysis(null);
      setShowAiPitch(false);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to load squad");
    }
  };

  const handleDeleteSquad = async () => {
    if (!activeSquadId) return;
    try {
      await deleteSavedSquad(activeSquadId);
      setActiveSquadId(null);
      const list = await listSavedSquads();
      setSavedSquads(list.items);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to delete squad");
    }
  };

  const handleAnalyze = async () => {
    if (allSquadPlayerIds.length === 0) {
      setErrorBanner("Add players to your squad before running AI analysis.");
      return;
    }
    setErrorBanner("");
    setAnalyzing(true);
    try {
      const result = await analyzeSquad({
        api_key: apiKey || undefined,
        manager_id: selectedManager?.id ?? null,
        player_ids: allSquadPlayerIds,
        squad_slots: allSlots,
        language,
      });
      setAnalysis(result);
      setShowAiPitch(true);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "AI analysis failed");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSendChat = async (query: string) => {
    const nextHistory: ChatMessage[] = [...chatMessages, { role: "user", content: query }];
    setChatMessages(nextHistory);
    setChatLoading(true);
    setErrorBanner("");
    try {
      const res = await chatWithCoach({
        api_key: apiKey || undefined,
        manager_id: selectedManager?.id ?? null,
        player_ids: allSquadPlayerIds,
        squad_slots: allSlots,
        user_query: query,
        chat_history: chatMessages,
        language,
      });
      setChatMessages([...nextHistory, { role: "assistant", content: res.reply }]);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Chat failed");
    } finally {
      setChatLoading(false);
    }
  };

  const handleApplyAiFormation = (ai: TacticalAnalysis) => {
    if (FORMATION_PRESETS[ai.best_formation]) {
      setFormation(ai.best_formation);
    }
    if (ai.recommended_playstyle) {
      setPlaystyle(ai.recommended_playstyle);
    }
    const preset =
      FORMATION_PRESETS[ai.best_formation] ?? FORMATION_PRESETS[formation] ?? FORMATION_PRESETS["4-2-1-3"];
    const nextXi: SquadSlot[] = [];
    const usedIds = new Set<string>();

    ai.starting_xi.slice(0, 11).forEach((aiSlot, idx) => {
      const pid = String(aiSlot.player_id);
      if (!squadPlayersMap[pid]) return;
      const existing = allSlots.find((s) => s.player_id === pid);
      const tpl = preset[idx];
      nextXi.push({
        slot_index: tpl ? tpl.slot_index : idx,
        role_group: "XI",
        assigned_position: aiSlot.assigned_position || tpl?.pos || "",
        player_id: pid,
        custom_skills: existing?.custom_skills ?? [],
      });
      usedIds.add(pid);
    });

    if (nextXi.length > 0) {
      const remainingBench = allSlots
        .filter((s) => !usedIds.has(s.player_id))
        .map((s, idx) => ({ ...s, role_group: "BENCH" as const, slot_index: idx }));
      setXiSlots(nextXi);
      setBenchSlots(remainingBench);
      setShowAiPitch(false);
    }
  };

  const activeInspectSlot = inspectTarget
    ? allSlots.find((s) => s.player_id === inspectTarget.player.id)
    : undefined;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* TOP BAR */}
      <header className="sticky top-0 z-30 border-b border-slate-800 bg-slate-950/90 backdrop-blur-md">
        <div className="max-w-[1440px] mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-emerald-500 text-slate-950 font-black flex items-center justify-center shadow-lg shadow-emerald-500/20">
              eF
            </div>
            <div>
              <h1 className="text-base sm:text-lg font-extrabold tracking-tight text-white">
                eFootball AI Squad Advisor
              </h1>
              <p className="text-[11px] text-slate-400">
                {health
                  ? `${health.db_players} cached • ${health.index_players.toLocaleString()} searchable players • ${health.db_managers} managers`
                  : "Loading database..."}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {/* Language Toggle */}
            <div className="flex items-center rounded-xl bg-slate-900 border border-slate-800 p-0.5">
              <span className="px-2 text-slate-400">
                <Languages className="w-3.5 h-3.5" />
              </span>
              <button
                type="button"
                onClick={() => setLanguage("bn_en")}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition ${
                  language === "bn_en"
                    ? "bg-emerald-500 text-slate-950"
                    : "text-slate-300 hover:text-white"
                }`}
              >
                বাংলা + EN
              </button>
              <button
                type="button"
                onClick={() => setLanguage("en")}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition ${
                  language === "en"
                    ? "bg-emerald-500 text-slate-950"
                    : "text-slate-300 hover:text-white"
                }`}
              >
                English
              </button>
            </div>

            {/* Gemini API Key */}
            <div className="flex items-center gap-1.5 rounded-xl bg-slate-900 border border-slate-800 px-2.5 py-1">
              <KeyRound className="w-3.5 h-3.5 text-amber-400" />
              <input
                type="password"
                value={apiKey}
                onChange={(e) => handleSaveApiKey(e.target.value)}
                placeholder={
                  health?.has_env_gemini_key
                    ? "Using server GEMINI_API_KEY"
                    : "Paste Gemini API Key..."
                }
                className="w-44 bg-transparent text-xs text-white placeholder:text-slate-500 focus:outline-none"
              />
            </div>
          </div>
        </div>
      </header>

      <main className="max-w-[1440px] mx-auto px-4 py-5 space-y-5">
        {errorBanner && (
          <div className="rounded-xl bg-rose-500/15 border border-rose-500/40 px-4 py-2.5 text-xs sm:text-sm text-rose-200 flex items-center justify-between">
            <span>{errorBanner}</span>
            <button
              type="button"
              onClick={() => setErrorBanner("")}
              className="text-rose-300 hover:text-white font-bold ml-4"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* MANAGER & SAVED SQUADS BAR */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 rounded-2xl bg-slate-900/80 border border-slate-800 p-4 flex flex-col sm:flex-row gap-4 items-start sm:items-center justify-between">
            <div className="flex items-center gap-3 min-w-0">
              {selectedManager?.image_src && (
                <img
                  src={selectedManager.image_src}
                  alt={selectedManager.name}
                  className="w-14 h-14 rounded-xl object-cover border border-slate-700 bg-slate-950 shrink-0"
                />
              )}
              <div className="min-w-0">
                <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                  Selected Manager
                </div>
                <div className="text-base font-bold text-white truncate">
                  {selectedManager?.name ?? "Select a Manager"}
                </div>
                {selectedManager && (
                  <div className="flex flex-wrap gap-1.5 mt-1 text-[11px]">
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-emerald-300">
                      LBC {selectedManager.long_ball_counter ?? "-"}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-amber-300">
                      QC {selectedManager.quick_counter ?? "-"}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-cyan-300">
                      Poss {selectedManager.possession_game ?? "-"}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                      Out Wide {selectedManager.out_wide ?? "-"}
                    </span>
                  </div>
                )}
              </div>
            </div>

            <div className="w-full sm:w-64 space-y-1.5">
              <input
                type="text"
                value={managerQuery}
                onChange={(e) => setManagerQuery(e.target.value)}
                placeholder="Filter 1,000 managers..."
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1 text-xs text-white focus:outline-none focus:border-emerald-400"
              />
              <select
                value={selectedManager?.id ?? ""}
                onChange={(e) => handleSelectManager(e.target.value)}
                className="w-full rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-400"
              >
                {managers.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name}
                    {m.in_db
                      ? ` (LBC:${m.long_ball_counter} QC:${m.quick_counter} Poss:${m.possession_game})`
                      : " [Fetch from efhub]"}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Saved Squads Controls */}
          <div className="lg:col-span-5 rounded-2xl bg-slate-900/80 border border-slate-800 p-4 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold flex items-center gap-1.5">
                <FolderOpen className="w-3.5 h-3.5 text-emerald-400" /> Saved Squads
              </span>
              {activeSquadId && (
                <button
                  type="button"
                  onClick={handleDeleteSquad}
                  className="text-[11px] text-rose-400 hover:text-rose-300 flex items-center gap-1"
                >
                  <Trash2 className="w-3 h-3" /> Delete
                </button>
              )}
            </div>

            <div className="flex gap-2">
              <input
                type="text"
                value={squadName}
                onChange={(e) => setSquadName(e.target.value)}
                placeholder="Squad Name..."
                className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-emerald-400"
              />
              <button
                type="button"
                onClick={handleSaveSquad}
                className="px-3 py-1.5 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 text-xs font-semibold flex items-center gap-1"
              >
                <Bookmark className="w-3.5 h-3.5" /> Save
              </button>
            </div>

            <select
              value={activeSquadId ?? ""}
              onChange={(e) => handleLoadSquad(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-emerald-400"
            >
              <option value="">Load a saved squad ({savedSquads.length})...</option>
              {savedSquads.map((sq) => (
                <option key={sq.id} value={sq.id}>
                  {sq.name} — {sq.formation} ({sq.slots.length} players)
                </option>
              ))}
            </select>
          </div>
        </section>

        {/* MAIN SPLIT: PLAYER SEARCH (LEFT) + PITCH SQUAD BUILDER (RIGHT) */}
        <section className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* LEFT: PLAYER CATALOG */}
          <div className="xl:col-span-6 rounded-2xl bg-slate-900/80 border border-slate-800 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <Search className="w-4 h-4 text-emerald-400" />
                Player Database Search
              </h2>
              <span className="text-xs text-slate-400">
                Type any name to search all {health?.index_players.toLocaleString() ?? "51,453"} players
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <input
                type="text"
                value={searchQ}
                onChange={(e) => {
                  setOffset(0);
                  setSearchQ(e.target.value);
                }}
                placeholder="Search Messi, Gullit, Vieira..."
                className="sm:col-span-2 rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-xs sm:text-sm text-white focus:outline-none focus:border-emerald-400"
              />
              <select
                value={styleFilter}
                onChange={(e) => {
                  setOffset(0);
                  setStyleFilter(e.target.value);
                }}
                className="rounded-xl bg-slate-950 border border-slate-700 px-2.5 py-2 text-xs text-white focus:outline-none focus:border-emerald-400"
              >
                <option value="ALL">All Playing Styles</option>
                {availableStyles.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
            </div>

            {/* Position Filter Pills */}
            <div className="flex flex-wrap gap-1">
              {POSITIONS.map((pos) => (
                <button
                  key={pos}
                  type="button"
                  onClick={() => {
                    setOffset(0);
                    setPosFilter(pos);
                  }}
                  className={`px-2 py-1 rounded-md text-[11px] font-semibold transition ${
                    posFilter === pos
                      ? "bg-emerald-500 text-slate-950"
                      : "bg-slate-950 text-slate-300 border border-slate-800 hover:border-slate-600"
                  }`}
                >
                  {pos}
                </button>
              ))}
            </div>

            {/* Player Cards Grid */}
            {catalogLoading ? (
              <div className="py-12 text-center text-slate-400 text-xs flex items-center justify-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin text-emerald-400" />
                Searching players...
              </div>
            ) : catalogPlayers.length === 0 ? (
              <div className="py-10 text-center text-slate-400 text-xs">
                No players matched this filter.
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                {catalogPlayers.map((p) => {
                  const inSquad = squadIdSet.has(p.id);
                  const isFetching = fetchingId === p.id;
                  return (
                    <div
                      key={p.id}
                      className="rounded-xl bg-slate-950/80 border border-slate-800 hover:border-slate-700 p-2.5 flex flex-col justify-between gap-2"
                    >
                      <div className="flex items-center gap-2.5">
                        <img
                          src={p.image_src}
                          alt={p.name}
                          className="w-12 h-12 rounded-lg object-cover bg-slate-900 border border-slate-800 shrink-0"
                          onError={(e) => {
                            (e.currentTarget as HTMLImageElement).style.opacity = "0.25";
                          }}
                        />
                        <div className="min-w-0">
                          <div className="text-xs font-bold text-white truncate">
                            {p.name}
                          </div>
                          <div className="text-[11px] text-emerald-400 font-semibold">
                            {p.position} • OVR {p.ovr}
                          </div>
                          <div className="text-[10px] text-slate-400 truncate">
                            {p.playing_style || "No Style"}
                          </div>
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-1.5">
                        <button
                          type="button"
                          disabled={inSquad || isFetching}
                          onClick={() => handleAddPlayer(p, "XI")}
                          className="px-2 py-1 rounded-lg bg-emerald-500/20 hover:bg-emerald-500/30 disabled:opacity-40 text-emerald-300 text-[11px] font-semibold flex items-center justify-center gap-1"
                        >
                          {isFetching ? (
                            <Loader2 className="w-3 h-3 animate-spin" />
                          ) : inSquad ? (
                            <UserCheck className="w-3 h-3" />
                          ) : (
                            <Plus className="w-3 h-3" />
                          )}
                          {inSquad ? "In Squad" : "Add XI"}
                        </button>
                        <button
                          type="button"
                          disabled={inSquad || isFetching}
                          onClick={() => handleAddPlayer(p, "BENCH")}
                          className="px-2 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-slate-200 text-[11px] font-semibold"
                        >
                          + Bench
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Pagination */}
            <div className="flex items-center justify-between pt-2 border-t border-slate-800 text-xs text-slate-400">
              <span>
                Cached matches: {catalogTotal} (showing {catalogPlayers.length})
              </span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => setOffset((prev) => Math.max(0, prev - 18))}
                  className="px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 disabled:opacity-40 flex items-center gap-1"
                >
                  <ChevronLeft className="w-3.5 h-3.5" /> Prev
                </button>
                <button
                  type="button"
                  disabled={offset + 18 >= catalogTotal}
                  onClick={() => setOffset((prev) => prev + 18)}
                  className="px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 disabled:opacity-40 flex items-center gap-1"
                >
                  Next <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          </div>

          {/* RIGHT: INTERACTIVE PITCH & BENCH */}
          <div className="xl:col-span-6 rounded-2xl bg-slate-900/80 border border-slate-800 p-4 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Users className="w-4 h-4 text-emerald-400" />
                <h2 className="text-sm font-bold text-white">
                  Squad Pitch ({xiSlots.length}/11 XI • {benchSlots.length} Bench)
                </h2>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={formation}
                  onChange={(e) => {
                    setFormation(e.target.value);
                    setShowAiPitch(false);
                  }}
                  className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1 text-xs font-semibold text-white"
                >
                  {Object.keys(FORMATION_PRESETS).map((fmt) => (
                    <option key={fmt} value={fmt}>
                      {fmt}
                    </option>
                  ))}
                </select>

                {analysis && (
                  <button
                    type="button"
                    onClick={() => setShowAiPitch((v) => !v)}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold border ${
                      showAiPitch
                        ? "bg-amber-400 text-slate-950 border-amber-300"
                        : "bg-slate-950 text-amber-300 border-amber-500/40"
                    }`}
                  >
                    {showAiPitch ? "Viewing AI Pitch" : "View AI Pitch"}
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => {
                    setXiSlots([]);
                    setBenchSlots([]);
                    setAnalysis(null);
                    setShowAiPitch(false);
                  }}
                  disabled={allSlots.length === 0}
                  className="px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-700 hover:border-rose-500/50 text-xs text-slate-300 disabled:opacity-40"
                >
                  Clear
                </button>
              </div>
            </div>

            {/* Live Diagnostics Strip */}
            {diagnostics && allSlots.length > 0 && (
              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3 space-y-1.5">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span>
                    Avg OVR:{" "}
                    <strong className="text-emerald-400">{diagnostics.avg_ovr}</strong>
                  </span>
                  <span>
                    Best Manager Style:{" "}
                    <strong className="text-amber-300">
                      {diagnostics.recommended_manager_playstyle ?? "-"}
                    </strong>
                  </span>
                </div>
                {diagnostics.warnings.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {diagnostics.warnings.map((w, idx) => (
                      <span
                        key={idx}
                        className="text-[11px] text-amber-300 flex items-center gap-1"
                      >
                        <AlertTriangle className="w-3 h-3 shrink-0" /> {w}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}

            <PitchView
              formation={formation}
              xiSlots={xiSlots}
              playersMap={squadPlayersMap}
              aiOverlay={analysis}
              showAiPitch={showAiPitch}
              onSwapSlots={handleSwapSlots}
              onRemoveFromSlot={handleRemoveXiSlot}
              onInspectPlayer={(player, slotIndex) =>
                setInspectTarget({ player, roleGroup: "XI", slotIndex })
              }
            />

            <p className="text-[11px] text-slate-400 text-center">
              Tip: Drag any player on the pitch to swap positions, or click a player card to view stats &amp; log your 0–5 added skills.
            </p>

            {/* Bench List */}
            {benchSlots.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Substitutes / Bench ({benchSlots.length})
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {benchSlots.map((slot) => {
                    const p = squadPlayersMap[slot.player_id];
                    if (!p) return null;
                    return (
                      <div
                        key={slot.player_id}
                        className="rounded-xl bg-slate-950/80 border border-slate-800 px-3 py-2 flex items-center justify-between gap-2"
                      >
                        <button
                          type="button"
                          onClick={() =>
                            setInspectTarget({
                              player: p,
                              roleGroup: "BENCH",
                              slotIndex: slot.slot_index,
                            })
                          }
                          className="text-left min-w-0 flex-1"
                        >
                          <div className="text-xs font-bold text-white truncate flex items-center gap-1">
                            {p.name}
                            {slot.custom_skills.length > 0 && (
                              <span className="text-[10px] text-amber-300 inline-flex items-center">
                                <Sparkles className="w-3 h-3 mr-0.5" />
                                {slot.custom_skills.length}
                              </span>
                            )}
                          </div>
                          <div className="text-[11px] text-slate-400">
                            {p.position} • OVR {p.ovr} • {p.playing_style || "No Style"}
                          </div>
                        </button>
                        <div className="flex gap-1">
                          <button
                            type="button"
                            onClick={() => handlePromoteBenchToXi(slot)}
                            className="px-2 py-1 rounded bg-emerald-500/20 text-emerald-300 text-[11px] font-semibold"
                          >
                            To XI
                          </button>
                          <button
                            type="button"
                            onClick={() => handleRemoveBench(slot.player_id)}
                            className="px-2 py-1 rounded bg-slate-800 text-rose-300 text-[11px]"
                          >
                            ×
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            <button
              type="button"
              onClick={handleAnalyze}
              disabled={analyzing || allSquadPlayerIds.length === 0}
              className="w-full py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-slate-950 font-extrabold text-sm flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/20 transition"
            >
              {analyzing ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Generating Formation, Skills &amp; Playbook...
                </>
              ) : (
                <>
                  <Rocket className="w-4 h-4" />
                  Analyze Squad &amp; Generate Plan
                </>
              )}
            </button>
          </div>
        </section>

        {/* AI TACTICAL ANALYSIS & CHAT */}
        <AnalysisPanel
          analysis={analysis}
          analyzing={analyzing}
          chatMessages={chatMessages}
          chatLoading={chatLoading}
          onSendChat={handleSendChat}
          onApplyAiFormation={handleApplyAiFormation}
        />
      </main>

      {inspectTarget && (
        <SkillModal
          player={inspectTarget.player}
          customSkills={activeInspectSlot?.custom_skills ?? []}
          onSaveCustomSkills={handleSaveCustomSkills}
          onClose={() => setInspectTarget(null)}
        />
      )}
    </div>
  );
}
