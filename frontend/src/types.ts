export type LanguageMode = "en" | "bn_en";

export interface Player {
  id: string;
  name: string;
  position: string;
  ovr: number;
  playing_style: string;
  team?: string;
  league?: string;
  height?: number;
  weight?: number;
  preferred_foot?: string;
  weak_foot_usage?: number;
  weak_foot_accuracy?: number;
  form?: number;
  image_url?: string;
  image_src?: string;
  in_db?: boolean;
  stats?: Record<string, number>;
  skills?: string[];
  additional_positions?: Array<{ position: string; familiarity: number }>;
}

export interface Manager {
  id: string;
  name: string;
  age?: number;
  possession_game: number | null;
  quick_counter: number | null;
  long_ball_counter: number | null;
  out_wide: number | null;
  long_ball: number | null;
  overload?: number | null;
  has_boost?: number;
  boosts?: number[];
  linkups?: Array<{ id?: number; name?: string }>;
  image_src?: string;
  in_db?: boolean;
}

export interface SquadSlot {
  slot_index: number;
  role_group: "XI" | "BENCH";
  assigned_position: string;
  player_id: string;
  custom_skills: string[];
}

export interface SavedSquadSummary {
  id: string;
  name: string;
  manager_id: string | null;
  formation: string;
  playstyle: string;
  slots: SquadSlot[];
  notes: string;
  updated_at: string;
}

export interface DiagnosticsResult {
  player_count: number;
  avg_ovr: number;
  position_counts: Record<string, number>;
  style_counts: Record<string, number>;
  manager_playstyle_ranking: Array<{ playstyle: string; rating: number }>;
  recommended_manager_playstyle: string | null;
  warnings: string[];
}

export interface TacticalAnalysis {
  notice?: string;
  best_formation: string;
  alternative_formation: string;
  recommended_playstyle: string;
  playstyle_reasoning: string;
  captain_plan: string;
  starting_xi: Array<{
    slot_index: number;
    player_id: string;
    player_name: string;
    assigned_position: string;
    x: number;
    y: number;
    role_note: string;
  }>;
  bench: Array<{
    player_id: string;
    player_name: string;
    recommended_sub_for: string;
    cover_position: string | null;
    sub_minute: string;
    reason: string;
  }>;
  individual_instructions: {
    attacking: Array<{ instruction: string; player_name: string; reason: string }>;
    defensive: Array<{ instruction: string; player_name: string; reason: string }>;
  };
  player_skill_advice: Array<{
    player_id: string;
    player_name: string;
    assigned_position: string;
    existing_skills: string[];
    recommended_add_skills: string[];
    progression_focus: string;
    why: string;
  }>;
  ingame_techniques: {
    how_to_play: string;
    build_up_and_attack: string[];
    when_to_pass: string[];
    defending_and_pressing: string[];
    second_half_plan: string;
    opponent_plans: string[];
  };
  suggested_signings: Array<{
    position: string;
    playing_style: string;
    reason: string;
  }>;
  summary_markdown: string;
  diagnostics?: DiagnosticsResult;
  language?: LanguageMode;
}

export interface ChatMessage {
  source?: "local" | "gemini";
  role: "user" | "assistant";
  content: string;
}
