import type { Player } from "./types";

export function fullPositions(player: Player): string[] {
  if (player.position === "GK") return ["GK"];
  return [player.position, ...(player.additional_positions ?? [])
    .filter(p => p.familiarity === 2 && p.position !== "GK").map(p => p.position)];
}

export function partialPositions(player: Player): string[] {
  return (player.additional_positions ?? []).filter(p => p.familiarity === 1).map(p => p.position);
}

export function positionWarning(player: Player, position: string) {
  if (fullPositions(player).includes(position)) return "";
  const level = partialPositions(player).includes(position) ? "partial proficiency" : "unlisted position";
  return `${player.name} at ${position} – ${level}. Full proficiency: ${fullPositions(player).join(", ")}.`;
}
