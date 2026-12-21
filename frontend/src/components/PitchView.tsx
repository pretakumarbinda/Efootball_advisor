import React from "react";
import { Sparkles, X } from "lucide-react";
import { FORMATION_PRESETS } from "../formations";
import type { Player, SquadSlot, TacticalAnalysis } from "../types";

interface PitchViewProps {
  formation: string;
  xiSlots: SquadSlot[];
  playersMap: Record<string, Player>;
  aiOverlay: TacticalAnalysis | null;
  showAiPitch: boolean;
  onSwapSlots: (fromIndex: number, toIndex: number) => void;
  onRemoveFromSlot: (slotIndex: number) => void;
  onInspectPlayer: (player: Player, slotIndex: number) => void;
}

export const PitchView: React.FC<PitchViewProps> = ({
  formation,
  xiSlots,
  playersMap,
  aiOverlay,
  showAiPitch,
  onSwapSlots,
  onRemoveFromSlot,
  onInspectPlayer,
}) => {
  const preset = FORMATION_PRESETS[formation] ?? FORMATION_PRESETS["4-2-1-3"];

  const renderNodes = () => {
    if (showAiPitch && aiOverlay && aiOverlay.starting_xi?.length > 0) {
      return aiOverlay.starting_xi.map((aiSlot, idx) => {
        const player = playersMap[String(aiSlot.player_id)];
        const x = Math.min(90, Math.max(10, Number(aiSlot.x) || 50));
        const y = Math.min(92, Math.max(10, Number(aiSlot.y) || 50));
        return (
          <div
            key={`ai-${aiSlot.player_id}-${idx}`}
            style={{ left: `${x}%`, top: `${y}%` }}
            className="absolute -translate-x-1/2 -translate-y-1/2 w-24 sm:w-28 text-center group"
            title={aiSlot.role_note}
          >
            <div className="mx-auto w-12 h-12 sm:w-14 sm:h-14 rounded-xl bg-slate-900/90 border-2 border-amber-400 shadow-lg overflow-hidden flex items-center justify-center relative">
              {player?.image_src ? (
                <img
                  src={player.image_src}
                  alt={aiSlot.player_name}
                  className="w-full h-full object-cover"
                />
              ) : (
                <span className="text-xs font-bold text-amber-300">
                  {aiSlot.assigned_position}
                </span>
              )}
              <span className="absolute bottom-0 right-0 bg-amber-500 text-slate-950 text-[10px] font-bold px-1 rounded-tl">
                {player?.ovr ?? ""}
              </span>
            </div>
            <div className="mt-1 bg-slate-950/90 border border-amber-500/40 rounded px-1.5 py-0.5 shadow">
              <div className="text-[10px] font-bold text-amber-300 leading-tight">
                {aiSlot.assigned_position}
              </div>
              <div className="text-[11px] font-semibold text-white truncate leading-tight">
                {aiSlot.player_name}
              </div>
            </div>
          </div>
        );
      });
    }

    return preset.map((tpl) => {
      const slot = xiSlots.find((s) => s.slot_index === tpl.slot_index);
      const player = slot ? playersMap[slot.player_id] : undefined;
      const customCount = slot?.custom_skills?.length ?? 0;

      return (
        <div
          key={tpl.slot_index}
          style={{ left: `${tpl.x}%`, top: `${tpl.y}%` }}
          draggable={Boolean(player)}
          onDragStart={(e) => {
            e.dataTransfer.setData("text/plain", String(tpl.slot_index));
          }}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            const raw = e.dataTransfer.getData("text/plain");
            const fromIdx = Number(raw);
            if (!Number.isNaN(fromIdx) && fromIdx !== tpl.slot_index) {
              onSwapSlots(fromIdx, tpl.slot_index);
            }
          }}
          className="absolute -translate-x-1/2 -translate-y-1/2 w-24 sm:w-28 text-center select-none"
        >
          {player ? (
            <div className="relative group">
              <button
                type="button"
                onClick={() => onRemoveFromSlot(tpl.slot_index)}
                className="opacity-100 sm:opacity-0 focus:opacity-100 group-hover:opacity-100 transition-opacity absolute -top-1.5 right-3 z-10 w-5 h-5 rounded-full bg-rose-600 hover:bg-rose-500 text-white flex items-center justify-center shadow"
                title="Remove from Starting XI"
              >
                <X className="w-3 h-3" />
              </button>
              <button
                type="button"
                onClick={() => onInspectPlayer(player, tpl.slot_index)}
                className="mx-auto w-12 h-12 sm:w-14 sm:h-14 rounded-xl bg-slate-900/90 border-2 border-emerald-400 hover:border-amber-300 shadow-lg overflow-hidden flex items-center justify-center relative transition-transform hover:scale-105 cursor-grab active:cursor-grabbing"
                title="Drag to swap slot, or click to view stats & edit custom skills"
              >
                {player.image_src ? (
                  <img
                    src={player.image_src}
                    alt={player.name}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <span className="text-xs font-bold text-emerald-300">
                    {tpl.pos}
                  </span>
                )}
                <span className="absolute bottom-0 right-0 bg-emerald-500 text-slate-950 text-[10px] font-bold px-1 rounded-tl">
                  {player.ovr}
                </span>
                {customCount > 0 && (
                  <span
                    className="absolute top-0 left-0 bg-amber-400 text-slate-950 text-[9px] font-bold px-1 rounded-br flex items-center gap-0.5"
                    title={`${customCount} custom added skill(s)`}
                  >
                    <Sparkles className="w-2.5 h-2.5" />
                    {customCount}
                  </span>
                )}
              </button>
              <div className="mt-1 bg-slate-950/90 border border-emerald-500/40 rounded px-1.5 py-0.5 shadow">
                <div className="text-[10px] font-bold text-emerald-300 leading-tight">
                  {tpl.pos}
                  {player.position !== tpl.pos ? ` (${player.position})` : ""}
                </div>
                <div className="text-[11px] font-semibold text-white truncate leading-tight">
                  {player.name}
                </div>
              </div>
            </div>
          ) : (
            <div className="mx-auto flex flex-col items-center">
              <div className="w-11 h-11 sm:w-12 sm:h-12 rounded-xl border-2 border-dashed border-emerald-300/50 bg-slate-950/40 flex items-center justify-center text-[11px] font-bold text-emerald-200/80">
                {tpl.pos}
              </div>
              <span className="mt-1 text-[10px] text-emerald-100/60 bg-slate-950/50 px-1.5 rounded">
                Drop / Add
              </span>
            </div>
          )}
        </div>
      );
    });
  };

  return (
    <div className="relative w-full aspect-[4/5] max-h-[560px] rounded-2xl overflow-hidden border border-emerald-500/30 pitch-surface shadow-inner">
      {/* SVG Pitch Markings */}
      <svg
        viewBox="0 0 100 125"
        preserveAspectRatio="none"
        className="absolute inset-0 w-full h-full pointer-events-none opacity-40"
      >
        <rect
          x="4"
          y="4"
          width="92"
          height="117"
          fill="none"
          stroke="white"
          strokeWidth="0.6"
        />
        <line
          x1="4"
          y1="62.5"
          x2="96"
          y2="62.5"
          stroke="white"
          strokeWidth="0.5"
        />
        <circle
          cx="50"
          cy="62.5"
          r="11"
          fill="none"
          stroke="white"
          strokeWidth="0.5"
        />
        <rect
          x="24"
          y="4"
          width="52"
          height="18"
          fill="none"
          stroke="white"
          strokeWidth="0.5"
        />
        <rect
          x="36"
          y="4"
          width="28"
          height="7"
          fill="none"
          stroke="white"
          strokeWidth="0.5"
        />
        <rect
          x="24"
          y="103"
          width="52"
          height="18"
          fill="none"
          stroke="white"
          strokeWidth="0.5"
        />
        <rect
          x="36"
          y="114"
          width="28"
          height="7"
          fill="none"
          stroke="white"
          strokeWidth="0.5"
        />
      </svg>

      {renderNodes()}
    </div>
  );
};
