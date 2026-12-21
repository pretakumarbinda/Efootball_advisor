import { fullPositions, partialPositions } from "../positions";
import React, { useState } from "react";
import { Plus, Sparkles, X } from "lucide-react";
import { POPULAR_ADD_SKILLS } from "../formations";
import type { Player } from "../types";

interface SkillModalProps {
  player: Player;
  customSkills: string[];
  onSaveCustomSkills: (skills: string[]) => void;
  onClose: () => void;
}

export const SkillModal: React.FC<SkillModalProps> = ({
  player,
  customSkills,
  onSaveCustomSkills,
  onClose,
}) => {
  const [selected, setSelected] = useState<string[]>(customSkills);
  const [customInput, setCustomInput] = useState("");

  const baseSkills = player.skills ?? [];
  const normalize = (s: string) => s.replace(/[-\s]/g, "").toLowerCase().replace(/^longrangedrive$/, "longrangecurler");
  const baseNormalized = new Set(baseSkills.map(normalize));

  const toggleSkill = (skill: string) => {
    if (selected.includes(skill)) {
      setSelected(selected.filter((s) => s !== skill));
      return;
    }
    if (selected.length >= 5) return;
    setSelected([...selected, skill]);
  };

  const addCustom = () => {
    const clean = customInput.trim();
    if (!clean || baseNormalized.has(normalize(clean)) || selected.some(s => normalize(s) === normalize(clean)) || selected.length >= 5) return;
    setSelected([...selected, clean]);
    setCustomInput("");
  };

  const topStats = Object.entries(player.stats ?? {})
    .filter(([, v]) => typeof v === "number")
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-2xl rounded-2xl bg-slate-900 border border-slate-700 shadow-2xl overflow-hidden max-h-[90vh] flex flex-col">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            {player.image_src && (
              <img
                src={player.image_src}
                alt={player.name}
                className="w-12 h-12 rounded-lg object-cover border border-slate-700"
              />
            )}
            <div>
              <h3 className="text-lg font-bold text-white">{player.name}</h3>
              <p className="text-xs text-slate-400">
                {player.position} • OVR {player.ovr} •{" "}
                {player.playing_style || "No Style"} • Foot:{" "}
                {player.preferred_foot || "-"} (WF Acc:{" "}
                {player.weak_foot_accuracy ?? "-"})
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-5 overflow-y-auto space-y-5">
          <section className="space-y-1 rounded-lg bg-slate-950 p-3 text-sm">
            <h4 className="font-bold text-white">Position proficiency</h4>
            <p className="text-emerald-300">Full · {fullPositions(player).join(", ")}</p>
            <p className="text-amber-200">Partial · {partialPositions(player).join(", ") || "None"}</p>
            <p className="text-xs text-slate-400">Based on this card’s profile. Check any position training you applied in the game.</p>
          </section>
          {topStats.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                Top Base Attributes
              </h4>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {topStats.map(([stat, val]) => (
                  <div
                    key={stat}
                    className="rounded-lg bg-slate-950/70 border border-slate-800 px-3 py-1.5 flex items-center justify-between"
                  >
                    <span className="text-xs text-slate-300 truncate">{stat}</span>
                    <span className="text-xs font-bold text-emerald-400">
                      {val}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Base Player Skills ({baseSkills.length})
            </h4>
            <div className="flex flex-wrap gap-1.5">
              {baseSkills.length > 0 ? (
                baseSkills.map((s) => (
                  <span
                    key={s}
                    className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-slate-200 border border-slate-700"
                  >
                    {s}
                  </span>
                ))
              ) : (
                <span className="text-xs text-slate-500">None recorded</span>
              )}
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between mb-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5" />
                Your Added Additional Skills ({selected.length}/5)
              </h4>
              <span className="text-[11px] text-slate-400">
                AI will skip skills listed here
              </span>
            </div>

            <div className="flex flex-wrap gap-1.5 mb-3">
              {POPULAR_ADD_SKILLS.map((skill) => {
                const alreadyBase = baseNormalized.has(normalize(skill));
                const selectedSkill = selected.find(s => normalize(s) === normalize(skill));
                const isSelected = !!selectedSkill;
                return (
                  <button
                    key={skill}
                    type="button"
                    disabled={alreadyBase || (!isSelected && selected.length >= 5)}
                    onClick={() => toggleSkill(selectedSkill || skill)}
                    className={`text-xs px-2.5 py-1 rounded-full border transition ${
                      alreadyBase
                        ? "bg-slate-800/40 text-slate-500 border-slate-800 cursor-not-allowed line-through"
                        : isSelected
                          ? "bg-amber-500/20 text-amber-300 border-amber-400"
                          : "bg-slate-950 text-slate-300 border-slate-700 hover:border-emerald-400"
                    }`}
                  >
                    {isSelected ? "✓ " : "+ "}
                    {skill}
                  </button>
                );
              })}
            </div>

            <div className="flex gap-2">
              <input
                type="text"
                value={customInput}
                onChange={(e) => setCustomInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && addCustom()}
                placeholder="Or type another added skill..."
                className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-3 py-1.5 text-sm text-white focus:outline-none focus:border-emerald-400"
              />
              <button
                type="button"
                onClick={addCustom}
                disabled={selected.length >= 5}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white flex items-center gap-1 disabled:opacity-40"
              >
                <Plus className="w-3.5 h-3.5" /> Add
              </button>
            </div>
          </div>
        </div>

        <div className="px-5 py-3 border-t border-slate-800 flex justify-end gap-2 bg-slate-950/60">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg text-xs font-semibold text-slate-300 hover:bg-slate-800"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => {
              onSaveCustomSkills(selected);
              onClose();
            }}
            className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-slate-950"
          >
            Save Skills
          </button>
        </div>
      </div>
    </div>
  );
};
