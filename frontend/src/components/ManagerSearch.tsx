import { useEffect, useState } from "react";
import { Search, X } from "lucide-react";
import { fetchManager, searchManagers } from "../api";
import type { Manager } from "../types";

type Props = {
  selected: Manager | null;
  onSelect: (manager: Manager) => void;
};

export function ManagerSearch({ selected, onSelect }: Props) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [request, setRequest] = useState(0);
  const [result, setResult] = useState<Awaited<ReturnType<typeof searchManagers>> | null>(null);
  const [loadingId, setLoadingId] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const matches = await searchManagers(query, 40);
        if (active) setResult(matches);
      } catch {
        if (active) setError("Could not search managers. Try Search again.");
      }
    }, 160);
    return () => { active = false; clearTimeout(timer); };
  }, [query, open, request]);

  function search() {
    setOpen(true);
    setError("");
    setResult(null);
    setRequest(n => n + 1);
  }

  async function choose(manager: Manager) {
    setLoadingId(manager.id);
    setError("");
    try {
      const profile = manager.in_db ? manager : await fetchManager(manager.id);
      onSelect(profile);
      setOpen(false);
      setQuery("");
    } catch {
      setError("Could not load this profile from efhub. Retry or select a cached card.");
    } finally {
      setLoadingId("");
    }
  }

  return (
    <div className="w-full sm:w-80 shrink-0 space-y-2">
      <form className="flex gap-1.5" onSubmit={e => { e.preventDefault(); search(); }}>
        <input type="search" aria-label="Manager name or ID" placeholder="Search managers by name or ID"
          value={query} disabled={!!loadingId} onFocus={() => { if (!open) search(); }}
          onChange={e => { setQuery(e.target.value); search(); }}
          onKeyDown={e => { if (e.key === "Escape") setOpen(false); }}
          className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-2 py-2 text-xs focus:border-emerald-400"/>
        <button disabled={!!loadingId} className="flex items-center gap-1 px-2 rounded-lg bg-emerald-500 text-slate-950 font-bold text-xs">
          <Search size={14}/> Search
        </button>
      </form>
      {open && <div className="text-xs rounded-lg border border-slate-700 bg-slate-950 p-2">
        <div className="flex items-center justify-between text-slate-300">
          <span role="status">{loadingId ? "Loading manager profile…" : error ? error : !result ? "Searching…" :
            !result.total ? "No matches. Try a surname or card ID." : result.suggested ? "Similar names" :
            `Showing ${result.items.length} of ${result.total} cards`}</span>
          <button type="button" aria-label="Close manager search" disabled={!!loadingId} onClick={() => setOpen(false)} className="p-1"><X size={15}/></button>
        </div>
        <div className="max-h-56 overflow-y-auto">
          {result?.items.map(m => (
            <button key={m.id} type="button" disabled={!!loadingId} onClick={() => choose(m)}
              aria-pressed={selected?.id === m.id}
              className="block w-full rounded-md text-left p-2 hover:bg-slate-800 aria-pressed:bg-emerald-500/15 disabled:opacity-60">
              <span className="block font-bold text-emerald-300">{m.name}</span>
              <span className="text-slate-400">{m.id} · {m.in_db ? `LBC ${m.long_ball_counter} · QC ${m.quick_counter}` : "Load profile"}</span>
            </button>
          ))}
        </div>
      </div>}
    </div>
  );
}
