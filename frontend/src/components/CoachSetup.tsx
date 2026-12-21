import { ArrowUpRight, KeyRound } from "lucide-react";

type Props = {
  apiKey: string;
  onKey: (key: string) => void;
  serverKey: boolean;
};

export function CoachSetup({ apiKey, onKey, serverKey }: Props) {
  return (
    <section className="coach-setup rounded-2xl border border-emerald-400/25 p-5 sm:p-6 grid md:grid-cols-[1fr_22rem] items-center gap-5">
      <div>
        <p className="text-xs font-bold tracking-widest text-emerald-300 uppercase">Match preparation</p>
        <h2 className="mt-1 text-2xl font-bold tracking-tight">Build your squad. Get a match plan.</h2>
        <p className="mt-2 text-sm text-slate-300 max-w-lg">
          Choose a manager and add the cards you own. Include a goalkeeper and substitutes for a full match plan. Search, saves and squad checks work without a key.
        </p>
        <nav className="mt-3 flex gap-4 text-emerald-300 font-semibold text-xs">
          <a href="#players">Find players</a><a href="#pitch">Squad pitch</a><a href="#coach">AI coach</a>
        </nav>
      </div>
      <div className="text-xs leading-relaxed text-slate-300">
        <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer"
           className="inline-flex items-center gap-1 text-sm font-bold text-emerald-300 hover:underline">
          Get a key in Google AI Studio <ArrowUpRight size={16} />
        </a>
        <p className="mt-1">Sign in, copy an existing key or select <b>Create API key</b>, choose a project and paste the key below.</p>
        <label className="flex gap-2 items-center my-2 bg-slate-950 rounded-lg px-3 border border-slate-700 focus-within:border-emerald-400">
          <KeyRound size={16} className="text-emerald-300"/>
          <input type="password" id="gemini-key" aria-label="Gemini API key" autoComplete="off"
            className="min-w-0 flex-1 py-2 text-sm outline-none"
            placeholder={serverKey ? "Server key active • optional override" : "Paste Gemini API key"}
            value={apiKey} onChange={e => onKey(e.target.value.trim())}/>
          {apiKey && <button type="button" onClick={() => onKey("")}>Forget</button>}
        </label>
        Your key clears on refresh. AI requests send it through this server to Gemini along with your squad. Use a trusted server.
      </div>
    </section>
  );
}
