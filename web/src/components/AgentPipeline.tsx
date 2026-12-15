"use client";

import type { AgentStatus } from "@/lib/types";

type NodeMeta = {
  id: string;
  icon: string;
  label: string;
  desc: string;
};

const SPECIALISTS: NodeMeta[] = [
  { id: "flight_agent", icon: "🛫", label: "Flight Desk", desc: "Searching live availability" },
  { id: "hotel_agent", icon: "🏨", label: "Stay Finder", desc: "Matching hotels to your budget" },
  { id: "policy_agent", icon: "🛂", label: "Policy Desk", desc: "Checking visa & baggage rules" },
];

function StatusDot({ status }: { status: AgentStatus }) {
  if (status === "done") {
    return <span className="h-2.5 w-2.5 rounded-full bg-emerald-400 shrink-0" />;
  }
  if (status === "running") {
    return (
      <span className="relative flex h-2.5 w-2.5 shrink-0">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[#a78bfa] opacity-75" />
        <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-[#7c5cff]" />
      </span>
    );
  }
  return <span className="h-2.5 w-2.5 rounded-full bg-white/15 shrink-0" />;
}

function NodeCard({
  icon,
  label,
  desc,
  status,
  muted,
}: {
  icon: string;
  label: string;
  desc: string;
  status: AgentStatus;
  muted?: boolean;
}) {
  return (
    <div
      className={`flex items-start gap-3 rounded-xl border px-4 py-3 transition-all duration-300 ${
        status === "running"
          ? "border-[#7c5cff]/50 bg-[#7c5cff]/10 shadow-[0_0_24px_-8px_rgba(124,92,255,0.5)]"
          : status === "done"
          ? "border-emerald-400/20 bg-emerald-400/[0.04]"
          : "border-white/10 bg-white/[0.02]"
      } ${muted ? "opacity-35" : ""}`}
    >
      <span className="text-lg leading-none">{icon}</span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-white">{label}</span>
          <StatusDot status={status} />
        </div>
        <p className="mt-0.5 truncate text-xs text-white/45">{desc}</p>
      </div>
    </div>
  );
}

export default function AgentPipeline({
  nodeStatus,
  selectedSpecialists,
  revisionCount,
  awaitingApproval,
}: {
  nodeStatus: Record<string, AgentStatus>;
  selectedSpecialists: string[] | null;
  revisionCount: number;
  awaitingApproval: boolean;
}) {
  const status = (id: string): AgentStatus => nodeStatus[id] ?? "idle";
  const specialistsKnown = selectedSpecialists !== null;

  return (
    <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-5 backdrop-blur">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-white/50">
          How Journeo is planning your trip
        </h3>
        {revisionCount > 1 && (
          <span className="rounded-full bg-amber-400/10 px-2.5 py-0.5 text-xs font-medium text-amber-300">
            Refining pass {revisionCount}
          </span>
        )}
      </div>

      {/* Stage 1 — Trip Coordinator (supervisor) */}
      <div className="flex justify-center">
        <div className="w-full max-w-xs">
          <NodeCard icon="🧭" label="Trip Coordinator" desc="Deciding what your trip needs" status={status("supervisor")} />
        </div>
      </div>

      <div className="my-2 flex justify-center">
        <div className="h-6 w-px bg-white/10" />
      </div>

      {/* Stage 2 — Parallel specialists (fan-out / fan-in) */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {SPECIALISTS.map((s) => (
          <NodeCard
            key={s.id}
            icon={s.icon}
            label={s.label}
            desc={s.desc}
            status={status(s.id)}
            muted={specialistsKnown && !selectedSpecialists!.includes(s.id)}
          />
        ))}
      </div>
      <p className="mt-2 text-center text-[11px] text-white/30">
        working in parallel, then combined into one plan
      </p>

      <div className="my-2 flex justify-center">
        <div className="h-6 w-px bg-white/10" />
      </div>

      {/* Stage 3 — Itinerary + Quality Review loop */}
      <div className="flex flex-col items-center gap-2 sm:flex-row sm:justify-center sm:gap-4">
        <div className="w-full max-w-[220px]">
          <NodeCard icon="🗓️" label="Itinerary Planner" desc="Building your day-by-day plan" status={status("itinerary_agent")} />
        </div>
        <div className="text-white/25">
          <span className="hidden sm:inline">⇄</span>
          <span className="sm:hidden">↕</span>
        </div>
        <div className="w-full max-w-[220px]">
          <NodeCard icon="🔍" label="Quality Review" desc="Checking it fits your budget" status={status("critic_agent")} />
        </div>
      </div>

      <div className="my-2 flex justify-center">
        <div className="h-6 w-px bg-white/10" />
      </div>

      {/* Stage 4 — Concierge + Booking (human-in-the-loop gate) */}
      <div className="flex flex-col items-center gap-3 sm:flex-row sm:justify-center sm:gap-4">
        <div className="w-full max-w-[220px]">
          <NodeCard icon="🧠" label="Trip Concierge" desc="Preparing your final summary" status={status("final_agent")} />
        </div>
        <div className="w-full max-w-[220px]">
          <NodeCard
            icon="✅"
            label="Booking Desk"
            desc={awaitingApproval ? "Waiting on your approval" : "Holds for your sign-off"}
            status={awaitingApproval ? "running" : status("booking_agent")}
          />
        </div>
      </div>
    </div>
  );
}
