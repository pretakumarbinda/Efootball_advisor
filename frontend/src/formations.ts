import presets from "./formations.json";

export interface PitchSlotTemplate {
  slot_index: number;
  pos: string;
  x: number;
  y: number;
}

export const FORMATION_PRESETS: Record<string, PitchSlotTemplate[]> = presets;

export const POPULAR_ADD_SKILLS = [
  "One-touch Pass",
  "Through Passing",
  "Weighted Pass",
  "Double Touch",
  "Sole Control",
  "First-time Shot",
  "Long-Range Shooting",
  "Long-Range Curler",
  "Pinpoint Crossing",
  "Heading",
  "Aerial Superiority",
  "Interception",
  "Blocker",
  "Man Marking",
  "Sliding Tackle",
  "Acrobatic Clearance",
  "Track Back",
  "Fighting Spirit",
  "Super-sub",
  "GK Low Punt",
];
