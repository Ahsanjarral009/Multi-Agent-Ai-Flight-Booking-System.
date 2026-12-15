"use client";

const EXAMPLES = [
  "3 day trip to Karachi with flights and hotels under 100000 PKR",
  "Do I need a visa and what's the baggage policy for Japan?",
  "2 day trip to Lahore, hotel under 40000 PKR",
];

export default function QueryForm({
  query,
  setQuery,
  onSubmit,
  running,
}: {
  query: string;
  setQuery: (v: string) => void;
  onSubmit: () => void;
  running: boolean;
}) {
  return (
    <div id="plan" className="rounded-2xl border border-white/10 bg-white/[0.02] p-5 backdrop-blur">
      <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-white/50">
        Where are you headed?
      </label>
      <textarea
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="e.g. Plan a 3 day trip to Karachi with flights and hotels under 100,000 PKR"
        rows={3}
        disabled={running}
        className="w-full resize-none rounded-xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-white placeholder-white/30 outline-none transition focus:border-[#7c5cff]/60 focus:ring-2 focus:ring-[#7c5cff]/20 disabled:opacity-60"
      />

      <div className="mt-3 flex flex-wrap gap-2">
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            onClick={() => setQuery(ex)}
            disabled={running}
            className="rounded-full border border-white/10 bg-white/[0.03] px-3 py-1 text-xs text-white/60 transition hover:border-[#7c5cff]/40 hover:text-white disabled:opacity-50"
          >
            {ex}
          </button>
        ))}
      </div>

      <button
        onClick={onSubmit}
        disabled={running || !query.trim()}
        className="mt-4 w-full rounded-xl bg-gradient-to-r from-[#7c5cff] to-[#6a4bff] px-4 py-3 text-sm font-semibold text-white shadow-[0_0_24px_-6px_rgba(124,92,255,0.6)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40 disabled:shadow-none"
      >
        {running ? "Planning your trip…" : "Plan my trip"}
      </button>
    </div>
  );
}
