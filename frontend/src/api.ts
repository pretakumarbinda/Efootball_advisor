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

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export function fetchHealth() {
  return requestJson<{
    status: string;
    db_players: number;
    db_managers: number;
    saved_squads: number;
    index_players: number;
    index_managers: number;
    has_env_gemini_key: boolean;
  }>("/api/health");
}

export function fetchFilters() {
  return requestJson<{ positions: string[]; playing_styles: string[] }>(
    "/api/filters"
  );
}

export function searchManagers(q = "", limit = 50) {
  const params = new URLSearchParams({ q, limit: String(limit), include_index: "true" });
  return requestJson<{ items: Manager[]; total: number; suggested: boolean }>(`/api/managers?${params}`);
}

export function fetchManager(managerId: string) {
  return requestJson<Manager>(`/api/managers/${encodeURIComponent(managerId)}`);
}

export function searchPlayers(opts: {
  q?: string;
  position?: string;
  style?: string;
  limit?: number;
  offset?: number;
}) {
  const params = new URLSearchParams({
    q: opts.q ?? "",
    position: opts.position ?? "ALL",
    style: opts.style ?? "ALL",
    limit: String(opts.limit ?? 24),
    offset: String(opts.offset ?? 0),
    include_index: "true",
  });
  return requestJson<{ items: Player[]; db_total: number; index_extra: number }>(
    `/api/players?${params}`
  );
}

export function fetchPlayer(playerId: string) {
  return requestJson<Player>(`/api/players/${encodeURIComponent(playerId)}`);
}

export function listSavedSquads() {
  return requestJson<{ items: SavedSquadSummary[] }>("/api/squads");
}

export function saveSquad(payload: {
  id?: string | null;
  name: string;
  manager_id: string | null;
  formation: string;
  playstyle: string;
  slots: SquadSlot[];
  notes?: string;
}) {
  return requestJson<SavedSquadSummary>("/api/squads", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function loadSavedSquad(squadId: string) {
  return requestJson<
    SavedSquadSummary & { players: Player[]; manager: Manager | null }
  >(`/api/squads/${encodeURIComponent(squadId)}`);
}

export function deleteSavedSquad(squadId: string) {
  return requestJson<{ deleted: boolean; id: string }>(
    `/api/squads/${encodeURIComponent(squadId)}`,
    { method: "DELETE" }
  );
}

export function fetchDiagnostics(managerId: string | null, playerIds: string[]) {
  return requestJson<DiagnosticsResult>("/api/analyze/diagnostics", {
    method: "POST",
    body: JSON.stringify({ manager_id: managerId, player_ids: playerIds }),
  });
}

export function analyzeSquad(payload: {
  api_key?: string;
  manager_id: string | null;
  player_ids: string[];
  squad_slots: SquadSlot[];
  language: LanguageMode;
  user_focus?: string;
}) {
  return requestJson<TacticalAnalysis>("/api/analyze", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function chatWithCoach(payload: {
  api_key?: string;
  manager_id: string | null;
  player_ids: string[];
  squad_slots: SquadSlot[];
  user_query: string;
  user_focus?: string;
  chat_history: ChatMessage[];
  language: LanguageMode;
}) {
  return requestJson<{ reply: string; source: "local" | "gemini" }>("/api/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function arrangeSquad(slots: SquadSlot[], formation?: string) {
  return requestJson<{ formation: string; slots: SquadSlot[] }>("/api/arrange", {
    method: "POST",
    body: JSON.stringify({ slots, formation }),
  });
}
