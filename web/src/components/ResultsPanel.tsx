"use client";

import { useState } from "react";
import type { PlanState } from "@/lib/types";

function Metric({ value, label }: { value: string | number; label: string }) {
  return (
    <div className="rounded-xl border border-white/10 bg-white/[0.02] px-4 py-3 text-center">
      <div className="text-xl font-bold text-[#a78bfa]">{value}</div>
      <div className="text-[11px] uppercase tracking-wide text-white/40">{label}</div>
    </div>
  );
}

export default function ResultsPanel({ plan, query, bookingConfirmed }: { plan: PlanState; query: string; bookingConfirmed: boolean }) {
  const [trailOpen, setTrailOpen] = useState(false);

  const fileContent = `# Travel Plan
**Query:** ${query}
**Status:** ${bookingConfirmed ? "Booking confirmed" : "Draft — not booked"}

---

## Flights
${plan.flight_results || "N/A"}

## Hotels
${plan.hotel_results || "N/A"}

## Policy Notes
${plan.policy_notes || "N/A"}

## Itinerary
${plan.itinerary || "N/A"}

## Final Response
${plan.final_message || "N/A"}

---
*LLM calls: ${plan.llm_calls} · Review passes: ${plan.revision_count}*
`;

  const download = () => {
    const blob = new Blob([fileContent], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `travel_plan_${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Metric value={4} label="Desks consulted" />
        <Metric value={plan.llm_calls} label="Planning steps" />
        <Metric value={plan.revision_count} label="Review passes" />
        <Metric value={bookingConfirmed ? "✅" : "⏸"} label={bookingConfirmed ? "Booked" : "Pending"} />
      </div>

      {plan.final_message && (
        <div className="rounded-2xl border-l-4 border-[#7c5cff] bg-white/[0.02] p-6">
          <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-white/50">
            Your trip plan
          </h3>
          <div className="whitespace-pre-wrap text-sm leading-relaxed text-white/80">
            {plan.final_message}
          </div>
        </div>
      )}

      {plan.scratchpad.length > 0 && (
        <div className="rounded-2xl border border-white/10 bg-white/[0.02]">
          <button
            onClick={() => setTrailOpen((v) => !v)}
            className="flex w-full items-center justify-between px-5 py-3 text-left text-sm font-semibold text-white/70"
          >
            <span>📋 Planning activity log ({plan.scratchpad.length})</span>
            <span className="text-white/30">{trailOpen ? "−" : "+"}</span>
          </button>
          {trailOpen && (
            <div className="space-y-1.5 border-t border-white/10 px-5 py-4">
              {plan.scratchpad.map((note, i) => (
                <div key={i} className="rounded-lg bg-black/20 px-3 py-2 font-mono text-xs text-white/50">
                  {note}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <button
        onClick={download}
        className="w-full rounded-xl border border-white/10 bg-white/[0.02] px-4 py-2.5 text-sm font-medium text-white/80 transition hover:border-white/20 hover:bg-white/[0.05]"
      >
        ⬇ Download plan (.md)
      </button>
    </div>
  );
}
