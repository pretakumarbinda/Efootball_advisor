import React, { useState } from "react";
import {
  Award,
  BookOpen,
  MessageSquare,
  Send,
  Shield,
  Sliders,
  Sparkles,
  Swords,
  Target,
} from "lucide-react";
import type { ChatMessage, TacticalAnalysis } from "../types";

interface AnalysisPanelProps {
  analysis: TacticalAnalysis | null;
  analyzing: boolean;
  chatMessages: ChatMessage[];
  chatLoading: boolean;
  onSendChat: (query: string) => void;
  onApplyAiFormation: (analysis: TacticalAnalysis) => void;
}

type TabId = "formation" | "instructions" | "techniques" | "skills" | "chat";

export const AnalysisPanel: React.FC<AnalysisPanelProps> = ({
  analysis,
  analyzing,
  chatMessages,
  chatLoading,
  onSendChat,
  onApplyAiFormation,
}) => {
  const [activeTab, setActiveTab] = useState<TabId>("formation");
  const [chatInput, setChatInput] = useState("");

  React.useEffect(() => {
    if (analysis) setActiveTab("formation");
  }, [analysis]);

  const conversation = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => {
    const box = conversation.current;
    if (box) box.scrollTop = box.scrollHeight;
  }, [chatMessages, chatLoading, activeTab]);

  const tabs: Array<{ id: TabId; label: string; icon: React.ReactNode }> = [
    { id: "formation", label: "Formation & XI", icon: <Target className="w-4 h-4" /> },
    { id: "instructions", label: "Instructions", icon: <Sliders className="w-4 h-4" /> },
    { id: "techniques", label: "In-Game Playbook", icon: <BookOpen className="w-4 h-4" /> },
    { id: "skills", label: "Skills & Training", icon: <Sparkles className="w-4 h-4" /> },
    { id: "chat", label: "Coach Chat", icon: <MessageSquare className="w-4 h-4" /> },
  ];

  const handleChatSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const clean = chatInput.trim();
    if (!clean || chatLoading) return;
    setChatInput("");
    onSendChat(clean);
  };

  return (
    <section id="coach" className="rounded-2xl bg-slate-900/90 border border-slate-800 overflow-hidden shadow-xl">
      <div className="px-4 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2 bg-slate-950/60">
        <div className="flex flex-wrap gap-1.5">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition ${
                activeTab === tab.id
                  ? "bg-emerald-500 text-slate-950"
                  : "bg-slate-900 text-slate-300 hover:bg-slate-800 border border-slate-800"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>

        {analysis && (
          <button
            type="button"
            onClick={() => onApplyAiFormation(analysis)}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-amber-400/20 text-amber-300 border border-amber-400/40 hover:bg-amber-400/30"
          >
            Apply XI to Pitch
          </button>
        )}
      </div>

      {analysis?.notice && !analyzing && (
        <p role="status" className="bg-amber-400/10 px-5 py-3 text-sm text-amber-200">
          {analysis.notice}
        </p>
      )}
      <div className="p-5">
        {analyzing && (
          <div className="py-12 text-center text-slate-300">
            <div className="inline-block w-7 h-7 border-2 border-emerald-400 border-t-transparent rounded-full animate-spin mb-3" />
            <p className="text-sm font-medium">
              Analyzing manager proficiencies, player styles, skills &amp; tactical playbook...
            </p>
          </div>
        )}

        {!analyzing && !analysis && activeTab !== "chat" && (
          <div className="py-10 text-center text-slate-400 text-sm">
            Build your squad above, enter your Gemini API Key, and click{" "}
            <span className="text-emerald-400 font-semibold">
              Analyze Squad &amp; Generate Plan
            </span>{" "}
            to get your best formation, playstyle, individual instructions, skill matrix, and in-game passing guide.
          </div>
        )}

        {!analyzing && analysis && activeTab === "formation" && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div className="rounded-xl bg-slate-950/70 border border-emerald-500/30 p-4">
                <div className="text-xs text-slate-400">Best Formation</div>
                <div className="text-2xl font-extrabold text-emerald-400 mt-0.5">
                  {analysis.best_formation}
                </div>
                {analysis.alternative_formation && (
                  <div className="text-xs text-slate-400 mt-1">
                    Alt: <span className="text-slate-200">{analysis.alternative_formation}</span>
                  </div>
                )}
              </div>

              <div className="rounded-xl bg-slate-950/70 border border-amber-500/30 p-4 md:col-span-2">
                <div className="text-xs text-slate-400">Recommended Playstyle</div>
                <div className="text-lg font-bold text-amber-300 mt-0.5">
                  {analysis.recommended_playstyle}
                </div>
                <p className="text-xs text-slate-300 mt-1 leading-relaxed">
                  {analysis.playstyle_reasoning}
                </p>
              </div>
            </div>

            <div className="bg-slate-950/60 rounded-xl p-4 text-sm">
              <h4 className="text-emerald-300 font-bold mb-1">Captain &amp; handover</h4>
              {analysis.captain_plan}
            </div>
            {analysis.starting_xi?.length > 0 && (
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                  Starting XI Role Assignments
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                  {analysis.starting_xi.map((slot, idx) => (
                    <div
                      key={`${slot.player_id}-${idx}`}
                      className="rounded-xl bg-slate-950/60 border border-slate-800 p-3 flex gap-3"
                    >
                      <span className="px-2 py-1 h-fit rounded bg-emerald-500/20 text-emerald-300 text-xs font-bold">
                        {slot.assigned_position}
                      </span>
                      <div className="min-w-0">
                        <div className="text-sm font-semibold text-white">
                          {slot.player_name}
                        </div>
                        <p className="text-xs text-slate-300 mt-0.5">{slot.role_note}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {analysis.bench?.length > 0 && (
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                  Bench &amp; Substitution Plan
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                  {analysis.bench.map((sub, idx) => (
                    <div
                      key={`${sub.player_id}-${idx}`}
                      className="rounded-xl bg-slate-950/60 border border-slate-800 p-3"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-semibold text-amber-300">
                          {sub.player_name}
                        </span>
                        <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                          {sub.cover_position
                            ? `Cover ${sub.cover_position} for ${sub.recommended_sub_for} • ${sub.sub_minute}`
                            : "Formation change required"}
                        </span>
                      </div>
                      <p className="text-xs text-slate-300 mt-1">{sub.reason}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {analysis.suggested_signings?.length > 0 && (
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                  Suggested Signings / Squad Upgrades
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                  {analysis.suggested_signings.map((sig, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl bg-slate-950/60 border border-slate-800 p-3"
                    >
                      <div className="text-xs font-bold text-cyan-300">
                        {sig.position} — {sig.playing_style}
                      </div>
                      <p className="text-xs text-slate-300 mt-1">{sig.reason}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {!analyzing && analysis && activeTab === "instructions" && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="rounded-xl bg-slate-950/70 border border-rose-500/30 p-4 space-y-3">
              <div className="flex items-center gap-2 text-rose-300 font-bold text-sm">
                <Swords className="w-4 h-4" /> Attacking Instructions (Max 2)
              </div>
              {analysis.individual_instructions?.attacking?.length ? (
                analysis.individual_instructions.attacking.map((item, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg bg-slate-900 border border-slate-800 p-3"
                  >
                    <div className="text-xs font-bold text-white">
                      {item.instruction} →{" "}
                      <span className="text-rose-300">{item.player_name}</span>
                    </div>
                    <p className="text-xs text-slate-300 mt-1">{item.reason}</p>
                  </div>
                ))
              ) : (
                <p className="text-xs text-slate-400">No attacking instruction needed.</p>
              )}
            </div>

            <div className="rounded-xl bg-slate-950/70 border border-sky-500/30 p-4 space-y-3">
              <div className="flex items-center gap-2 text-sky-300 font-bold text-sm">
                <Shield className="w-4 h-4" /> Defensive Instructions (Max 2)
              </div>
              {analysis.individual_instructions?.defensive?.length ? (
                analysis.individual_instructions.defensive.map((item, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg bg-slate-900 border border-slate-800 p-3"
                  >
                    <div className="text-xs font-bold text-white">
                      {item.instruction} →{" "}
                      <span className="text-sky-300">{item.player_name}</span>
                    </div>
                    <p className="text-xs text-slate-300 mt-1">{item.reason}</p>
                  </div>
                ))
              ) : (
                <p className="text-xs text-slate-400">No defensive instruction needed.</p>
              )}
            </div>
          </div>
        )}

        {!analyzing && analysis && activeTab === "techniques" && (
          <div className="space-y-4">
            <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
              <h4 className="text-sm font-bold text-emerald-300 mb-1.5">
                How to Play This Squad
              </h4>
              <p className="text-xs sm:text-sm text-slate-200 leading-relaxed whitespace-pre-line">
                {analysis.ingame_techniques?.how_to_play}
              </p>
            </div>

            <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
              <h4 className="text-emerald-300 font-bold text-sm">Against different opponents</h4>
              <ul className="mt-2 space-y-2 text-sm list-disc pl-4">
                {analysis.ingame_techniques.opponent_plans.map((plan, i) => <li key={i}>{plan}</li>)}
              </ul>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                <h4 className="text-sm font-bold text-amber-300 mb-2">
                  When &amp; How to Pass (Decision Triggers)
                </h4>
                <ul className="space-y-2 text-xs sm:text-sm text-slate-200 list-disc pl-4">
                  {(analysis.ingame_techniques?.when_to_pass ?? []).map((tip, i) => (
                    <li key={i}>{tip}</li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                <h4 className="text-sm font-bold text-cyan-300 mb-2">
                  Build-Up &amp; Attack Initiation
                </h4>
                <ul className="space-y-2 text-xs sm:text-sm text-slate-200 list-disc pl-4">
                  {(analysis.ingame_techniques?.build_up_and_attack ?? []).map((tip, i) => (
                    <li key={i}>{tip}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                <h4 className="text-sm font-bold text-sky-300 mb-2">
                  Defending &amp; Pressing Cues
                </h4>
                <ul className="space-y-2 text-xs sm:text-sm text-slate-200 list-disc pl-4">
                  {(analysis.ingame_techniques?.defending_and_pressing ?? []).map((tip, i) => (
                    <li key={i}>{tip}</li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                <h4 className="text-sm font-bold text-purple-300 mb-2">
                  Second-Half &amp; Super-Sub Plan
                </h4>
                <p className="text-xs sm:text-sm text-slate-200 leading-relaxed whitespace-pre-line">
                  {analysis.ingame_techniques?.second_half_plan}
                </p>
              </div>
            </div>
          </div>
        )}

        {!analyzing && analysis && activeTab === "skills" && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {(analysis.player_skill_advice ?? []).map((item, idx) => (
              <div
                key={`${item.player_id}-${idx}`}
                className="rounded-xl bg-slate-950/70 border border-slate-800 p-4 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <div className="font-bold text-sm text-white flex items-center gap-1.5">
                    <Award className="w-4 h-4 text-amber-400" />
                    {item.player_name}
                  </div>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-emerald-300 font-semibold">
                    {item.assigned_position}
                  </span>
                </div>

                <div>
                  <div className="text-[11px] text-slate-400 mb-1">
                    Recommended Skills to Add (up to 5)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {(item.recommended_add_skills ?? []).map((sk) => (
                      <span
                        key={sk}
                        className="text-xs px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-400/40 font-medium"
                      >
                        + {sk}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="text-xs text-cyan-300">
                  <span className="font-semibold">Progression:</span>{" "}
                  {item.progression_focus}
                </div>
                <p className="text-xs text-slate-300">{item.why}</p>
              </div>
            ))}
          </div>
        )}

        {activeTab === "chat" && (
          <div className="space-y-4">
            <div ref={conversation} aria-live="polite" className="max-h-96 overflow-y-auto space-y-3 pr-1">
              {chatMessages.length === 0 && (
                <div className="text-xs text-slate-400 py-6 text-center">
                  Ask anything about your squad—e.g. &ldquo;How do I stop LBC ping-pong counters with this midfield?&rdquo; or &ldquo;Should I start Gullit at CF or AMF?&rdquo;
                </div>
              )}
              {chatMessages.map((msg, idx) => (
                <div
                  key={idx}
                  className={`rounded-xl p-3.5 text-xs sm:text-sm whitespace-pre-wrap leading-relaxed ${
                    msg.role === "user"
                      ? "bg-emerald-500/15 border border-emerald-500/30 text-emerald-100 ml-8"
                      : "bg-slate-950/80 border border-slate-800 text-slate-200 mr-8"
                  }`}
                >
                  <div className="text-[10px] font-bold uppercase tracking-wider opacity-60 mb-1">
                    {msg.role === "user" ? "You" : msg.source === "local" ? "Local coach" : "AI Tactical Coach"}
                  </div>
                  {msg.content}
                  {msg.source === "local" && idx === chatMessages.length - 1 && idx > 0 && (
                    <button className="block mt-3 text-emerald-300 font-bold" disabled={chatLoading}
                      onClick={() => onSendChat(chatMessages[idx-1].content)}>Try Gemini again</button>
                  )}
                </div>
              ))}
              {chatLoading && (
                <div className="text-xs text-slate-400 italic">
                  Coach is thinking...
                </div>
              )}
            </div>

            <form onSubmit={handleChatSubmit} className="flex gap-2">
              <input
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask your AI Tactical Coach a follow-up question..."
                className="flex-1 rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2 text-sm text-white focus:outline-none focus:border-emerald-400"
              />
              <button
                type="submit"
                disabled={chatLoading || !chatInput.trim()}
                className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-40 text-slate-950 font-semibold text-xs flex items-center gap-1.5"
              >
                <Send className="w-3.5 h-3.5" /> Send
              </button>
            </form>
          </div>
        )}
      </div>
    </section>
  );
};
