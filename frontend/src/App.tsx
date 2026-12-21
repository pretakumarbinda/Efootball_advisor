import { fullPositions, positionWarning } from "./positions";
import { ManagerSearch } from "./components/ManagerSearch";
import { CoachSetup } from "./components/CoachSetup";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  FolderOpen,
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
  arrangeSquad,
  chatWithCoach,
  deleteSavedSquad,
  fetchDiagnostics,
  fetchFilters,
  fetchHealth,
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

  const allowed = fullPositions(player);
  return preset.find(t => !occupied.has(t.slot_index) && allowed.includes(t.pos))?.slot_index ?? null;
}

export default function App() {
  // Meta & Settings
  const [health, setHealth] = useState<{
    db_players: number;
    db_managers: number;
    index_managers: number;
    index_players: number;
    has_env_gemini_key: boolean;
  } | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [focus, setFocus] = useState("");
  const [opponent, setOpponent] = useState("Any opponent");
  const revision = useRef(0);
  const applied = useRef(false);
  const [language, setLanguage] = useState<LanguageMode>("bn_en");
  const [errorBanner, setErrorBanner] = useState<string>("");

  // Managers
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
  const [playstyle, setPlaystyle] = useState("");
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
  const [arranging, setArranging] = useState(false);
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

  useEffect(() => {
    revision.current++;
    if (applied.current) {
      applied.current = false;
      return;
    }
    setAnalysis(null);
    setShowAiPitch(false);
    setChatMessages([]);
  }, [allSlots, selectedManager, language, opponent, focus, formation]);

  useEffect(() => {
    if (errorBanner) document.getElementById("error")?.scrollIntoView({block: "center"});
  }, [errorBanner]);

  function coachReady() {
    if (!allSlots.length) {
      setErrorBanner("Add a player before asking the coach.");
      return false;
    }
    if (!apiKey && !health?.has_env_gemini_key) {
      setErrorBanner("Paste a Gemini key from Google AI Studio to use the coach.");
      document.getElementById("gemini-key")?.focus();
      return false;
    }
    return true;
  }

  // Initial load
  useEffect(() => {
    localStorage.removeItem("ef_gemini_key");
    fetchHealth().then(setHealth).catch(() => setErrorBanner("Cannot reach the squad server. Check that the API is running."));
    fetchFilters()
      .then((res) => setAvailableStyles(res.playing_styles))
      .catch(() => {});
    listSavedSquads()
      .then((res) => setSavedSquads(res.items))
      .catch(() => {});
  }, []);

  // Initial default only. Never overwrite a manager selected during loading.
  useEffect(() => {
    let active = true;
    searchManagers("", 40).then(({ items }) => {
      if (!active) return;
      const cached = items.filter(m => m.in_db);
      const initial = cached.find(m => m.name.toLowerCase().includes("arteta")) ?? cached[0];
      if (initial) setSelectedManager(current => current ?? initial);
    }).catch(() => setErrorBanner("Could not load managers. Try the manager search."));
    return () => { active = false; };
  }, []);

  // Load Catalog Players
  const loadCatalog = useCallback(async (signal: AbortSignal) => {
    setCatalogLoading(true);
    try {
      const res = await searchPlayers({
        q: searchQ,
        position: posFilter,
        style: styleFilter,
        limit: 18,
        offset,
      });
      if (signal.aborted) return;
      setCatalogPlayers(res.items);
      setCatalogTotal(res.db_total + res.index_extra);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to load players");
    } finally {
      if (!signal.aborted) setCatalogLoading(false);
    }
  }, [searchQ, posFilter, styleFilter, offset]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => loadCatalog(controller.signal), 200);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [loadCatalog]);

  // Live zero-key diagnostics whenever squad or manager changes
  useEffect(() => {
    if (!selectedManager && allSquadPlayerIds.length === 0) {
      setDiagnostics(null);
      return;
    }
    let current = true;
    fetchDiagnostics(selectedManager?.id ?? null, allSquadPlayerIds)
      .then((res) => {
        if (!current) return;
        setDiagnostics(res);

      })
      .catch(() => {});
    return () => { current = false; };
  }, [selectedManager, allSquadPlayerIds]);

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
      const before = revision.current;
      const full = await ensureFullPlayer(p);
      if (before !== revision.current) {
        setErrorBanner("The squad changed while the card loaded. Add the card again.");
        return;
      }
      if (full.playing_style) {
        setAvailableStyles(prev => prev.includes(full.playing_style) ? prev : [...prev, full.playing_style].sort());
      }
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
        setErrorBanner(`${full.name} added to the bench. No open slot matches ${fullPositions(full).join(", ")}. Try Arrange by proficiency.`);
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

  const issues = xiSlots.map(slot => {
    const player = squadPlayersMap[slot.player_id];
    const pos = FORMATION_PRESETS[formation]?.[slot.slot_index]?.pos;
    return player && pos ? positionWarning(player, pos) : "Missing player or position.";
  }).filter(Boolean);

  const handleArrange = async (shape?: string) => {
    if (!allSlots.length && shape) {
      setFormation(shape);
      return;
    }
    const before = revision.current;
    setArranging(true);
    setErrorBanner("");
    try {
      const result = await arrangeSquad(allSlots, shape);
      if (revision.current !== before) return;
      setFormation(result.formation);
      setXiSlots(result.slots.filter(slot => slot.role_group === "XI"));
      setBenchSlots(result.slots.filter(slot => slot.role_group === "BENCH"));
      setShowAiPitch(false);
    } catch (error) {
      setErrorBanner(error instanceof Error ? error.message : "Could not arrange squad");
    } finally {
      setArranging(false);
    }
  };

  const handleSwapSlots = (fromIndex: number, toIndex: number) => {
    const preset = FORMATION_PRESETS[formation] ?? FORMATION_PRESETS["4-2-1-3"];
    const warning = [[fromIndex, toIndex], [toIndex, fromIndex]].map(([from, to]) => {
      const slot = xiSlots.find(s => s.slot_index === from);
      return slot && preset[to] ? positionWarning(squadPlayersMap[slot.player_id], preset[to].pos) : "";
    }).find(Boolean);
    if (warning) {
      setErrorBanner(warning);
      return;
    }
    setErrorBanner("");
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
      setErrorBanner(`No open slot matches ${player.name} at ${fullPositions(player).join(", ")}. Try Arrange by proficiency.`);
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
        playstyle: playstyle || diagnostics?.recommended_manager_playstyle || "",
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
    if (!squadId) {
      setActiveSquadId(null);
      setSquadName("New squad");
      setXiSlots([]);
      setBenchSlots([]);
      return;
    }
    setErrorBanner("");
    try {
      const loaded = await loadSavedSquad(squadId);
      setActiveSquadId(loaded.id);
      setSquadName(loaded.name);
      setFormation(loaded.formation || "4-2-1-3");
      setPlaystyle(loaded.playstyle || "Long Ball Counter");
      setSelectedManager(loaded.manager);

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
    if (!activeSquadId || !window.confirm("Delete this saved squad?")) return;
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
    if (!coachReady()) return;
    if (!selectedManager) {
      setErrorBanner("Select a manager for your match plan.");
      return;
    }
    const request = revision.current;
    setErrorBanner("");
    setAnalyzing(true);
    try {
      const result = await analyzeSquad({
        user_focus: [opponent, focus].join(" • "),
        api_key: apiKey || undefined,
        manager_id: selectedManager?.id ?? null,
        player_ids: allSquadPlayerIds,
        squad_slots: allSlots,
        language,
      });
      if (request !== revision.current) return;
      setAnalysis(result);
      document.getElementById("coach")?.scrollIntoView();
      setShowAiPitch(true);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "AI analysis failed");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSendChat = async (query: string) => {
    if (!coachReady()) return;
    const request = revision.current;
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
        user_focus: [opponent, focus, analysis && JSON.stringify({
          shape: analysis.best_formation, style: analysis.recommended_playstyle,
          lineup: analysis.starting_xi, bench: analysis.bench, captain: analysis.captain_plan,
          instructions: analysis.individual_instructions,
        })].filter(Boolean).join(" • "),
        language,
      });
      if (request !== revision.current) return;
      setChatMessages([...nextHistory, { role: "assistant", content: res.reply, source: res.source }]);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Chat failed");
    } finally {
      setChatLoading(false);
    }
  };

  const handleApplyAiFormation = (ai: TacticalAnalysis) => {
    const shape = FORMATION_PRESETS[ai.best_formation];
    if (!shape || ai.starting_xi.some(s => {
      const card = squadPlayersMap[s.player_id];
      return !card || !fullPositions(card).includes(shape[s.slot_index]?.pos);
    })) {
      setErrorBanner("This suggestion includes an unsupported position. Use Arrange by proficiency.");
      return;
    }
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
      const tpl = preset[aiSlot.slot_index];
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
        .map((s, idx) => ({ ...s, assigned_position: squadPlayersMap[s.player_id].position, role_group: "BENCH" as const, slot_index: idx }));
      applied.current = true;
      setXiSlots(nextXi);
      document.getElementById("pitch")?.scrollIntoView();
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
            <img src="/efootball.svg" width="36" height="36" alt="" />
            <div>
              <h1 className="text-base sm:text-lg font-extrabold tracking-tight text-white">
                eFootball AI Squad Advisor
              </h1>
              <p className="text-[11px] text-slate-400">
                {health
                  ? `${health.db_players} cached • ${health.index_players.toLocaleString()} searchable players • ${health.index_managers.toLocaleString()} managers`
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

          </div>
        </div>
      </header>

      <main className="max-w-[1440px] mx-auto px-4 py-5 space-y-5">
        <CoachSetup apiKey={apiKey} onKey={setApiKey} serverKey={!!health?.has_env_gemini_key} />
        {errorBanner && (
          <div id="error" role="alert" className="rounded-xl bg-rose-500/15 border border-rose-500/40 px-4 py-2.5 text-xs sm:text-sm text-rose-200 flex items-center justify-between">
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
                    <span className="px-1.5 py-0.5 rounded bg-slate-800">Long Ball {selectedManager.long_ball}</span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800">Overload {selectedManager.overload}</span>
                  </div>
                )}
              </div>
            </div>

            <ManagerSearch selected={selectedManager} onSelect={manager => {
              setPlaystyle("");
              setSelectedManager(manager);
              setErrorBanner("");
            }} />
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
              <option value="">New squad · {savedSquads.length} saved</option>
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
          <div id="players" className="min-w-0 xl:col-span-6 rounded-2xl bg-slate-900/80 border border-slate-800 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <Search className="w-4 h-4 text-emerald-400" />
                Player Database Search
              </h2>
              <span className="text-xs text-slate-400">
                Search all cards by name or ID. Position and style filters use loaded profiles.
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
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 max-h-[32rem] xl:max-h-[46rem] overflow-y-auto">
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
                            {p.in_db ? p.position + " • Base " : "Index "} {p.ovr}
                          </div>
                          <div className="text-[10px] text-slate-400 truncate">
                            {p.playing_style || "No Style"}
                          </div>
                        </div>
                      </div>

                      <div className="grid grid-cols-2 gap-1.5">
                        <button
                          type="button"
                          disabled={inSquad || !!fetchingId}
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
                          disabled={inSquad || !!fetchingId}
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
                Matches: {catalogTotal} (showing {catalogPlayers.length})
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
          <div id="pitch" className="min-w-0 xl:col-span-6 rounded-2xl bg-slate-900/80 border border-slate-800 p-4 space-y-4">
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
                  aria-label="Squad formation"
                  disabled={arranging}
                  onChange={e => handleArrange(e.target.value)}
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
                    {showAiPitch ? "Viewing suggested XI" : "View suggested XI"}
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

            <div className="space-y-2 text-xs text-slate-300">
              <button type="button" disabled={arranging || !allSlots.length}
                className="rounded-lg px-3 py-2 bg-emerald-500/15 text-emerald-300 font-semibold border border-emerald-500/30 disabled:opacity-50"
                onClick={() => handleArrange()}>
                {arranging ? "Checking positions…" : "Arrange by proficiency"}
              </button>
              <p>Checks all cards, including the bench, and chooses a formation using only fully proficient positions. Select a formation to keep that shape. Save to keep changes.</p>
              {!showAiPitch && issues.length > 0 && <div role="alert" className="space-y-1 rounded-lg bg-amber-400/10 p-3 text-amber-200">
                <strong>Check position proficiency before saving</strong>
                {issues.map((issue, i) => <p key={i}>{issue}</p>)}
              </div>}
              {!showAiPitch && !issues.length && xiSlots.length > 0 && <p className="text-emerald-300">
                Full position proficiency for {xiSlots.length} starters.
              </p>}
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

            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <label>Opponent
                <select value={opponent} onChange={e => setOpponent(e.target.value)}
                  className="mt-1 block w-full bg-slate-950 rounded-lg p-2 border border-slate-700">
                  {["Any opponent", "Quick Counter", "Long Ball Counter", "Possession Game", "Out Wide", "Long Ball", "Overload", "High press", "Low block", "Two strikers"].map(name => <option key={name}>{name}</option>)}
                </select>
              </label>
              <label>Coaching focus
                <input value={focus} onChange={e => setFocus(e.target.value)} maxLength={500}
                  placeholder="e.g. Stop cutbacks on mobile"
                  className="mt-1 block w-full bg-slate-950 rounded-lg p-2 border border-slate-700" />
              </label>
            </div>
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
