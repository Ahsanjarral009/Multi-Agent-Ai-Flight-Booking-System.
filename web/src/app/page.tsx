"use client";

import { useCallback, useState } from "react";
import Hero from "@/components/Hero";
import QueryForm from "@/components/QueryForm";
import AgentPipeline from "@/components/AgentPipeline";
import ApprovalModal from "@/components/ApprovalModal";
import ResultsPanel from "@/components/ResultsPanel";
import { streamPlan, approvePlan } from "@/lib/api";
import { EMPTY_PLAN_STATE, type AgentStatus, type PlanState, type StreamEvent } from "@/lib/types";

const SPECIALIST_IDS = ["flight_agent", "hotel_agent", "policy_agent"];

export default function Home() {
  const [query, setQuery] = useState("");
  const [threadId, setThreadId] = useState("");
  const [running, setRunning] = useState(false);
  const [nodeStatus, setNodeStatus] = useState<Record<string, AgentStatus>>({});
  const [selectedSpecialists, setSelectedSpecialists] = useState<string[] | null>(null);
  const [plan, setPlan] = useState<PlanState>(EMPTY_PLAN_STATE);
  const [awaitingApproval, setAwaitingApproval] = useState(false);
  const [bookingBusy, setBookingBusy] = useState(false);
  const [bookingConfirmed, setBookingConfirmed] = useState(false);
  const [bookingMessage, setBookingMessage] = useState("");
  const [error, setError] = useState<string | null>(null);

  const handleEvent = useCallback((ev: StreamEvent) => {
    const { node, update } = ev;

    if (node === "__error__") {
      setError((update.error as string) ?? "The agent graph raised an unexpected error.");
      setRunning(false);
      return;
    }
    if (node === "__awaiting_approval__") {
      setAwaitingApproval(true);
      setRunning(false);
      return;
    }
    if (node === "__done__") {
      setRunning(false);
      return;
    }

    setPlan((prev) => ({
      ...prev,
      flight_results: (update.flight_results as string) ?? prev.flight_results,
      hotel_results: (update.hotel_results as string) ?? prev.hotel_results,
      policy_notes: (update.policy_notes as string) ?? prev.policy_notes,
      itinerary: (update.itinerary as string) ?? prev.itinerary,
      critic_feedback: (update.critic_feedback as string) ?? prev.critic_feedback,
      approved: typeof update.approved === "boolean" ? (update.approved as boolean) : prev.approved,
      revision_count:
        typeof update.revision_count === "number" ? (update.revision_count as number) : prev.revision_count,
      llm_calls: prev.llm_calls + (typeof update.llm_calls === "number" ? (update.llm_calls as number) : 0),
      next_agents: Array.isArray(update.next_agents) ? (update.next_agents as string[]) : prev.next_agents,
      scratchpad: Array.isArray(update.scratchpad)
        ? [...prev.scratchpad, ...(update.scratchpad as string[])]
        : prev.scratchpad,
      final_message:
        node === "final_agent" && Array.isArray(update.messages)
          ? ((update.messages as string[]).slice(-1)[0] ?? prev.final_message)
          : prev.final_message,
    }));

    // We only get an event once a node finishes (LangGraph "updates" stream mode), so
    // "running" status for the *next* node is predicted from the known graph topology —
    // this is what makes the pipeline feel live instead of just a spinner.
    setNodeStatus((prev) => {
      const next: Record<string, AgentStatus> = { ...prev, [node]: "done" };

      if (node === "supervisor") {
        const chosen = (update.next_agents as string[] | undefined) ?? [];
        const targets = chosen.length ? chosen : ["itinerary_agent"];
        setSelectedSpecialists(targets);
        targets.forEach((t) => {
          next[t] = "running";
        });
      } else if (SPECIALIST_IDS.includes(node)) {
        next["itinerary_agent"] = "running";
      } else if (node === "itinerary_agent") {
        next["critic_agent"] = "running";
      } else if (node === "critic_agent") {
        const approved = update.approved as boolean;
        const revCount = (update.revision_count as number) ?? 0;
        if (approved || revCount >= 2) {
          next["final_agent"] = "running";
        } else {
          next["itinerary_agent"] = "running";
        }
      } else if (node === "final_agent") {
        next["booking_agent"] = "running";
      }

      return next;
    });
  }, []);

  const handleSubmit = useCallback(async () => {
    if (!query.trim() || running) return;

    const newThreadId = crypto.randomUUID();
    setThreadId(newThreadId);
    setPlan(EMPTY_PLAN_STATE);
    setNodeStatus({ supervisor: "running" });
    setSelectedSpecialists(null);
    setAwaitingApproval(false);
    setBookingConfirmed(false);
    setError(null);
    setRunning(true);

    try {
      await streamPlan(query, newThreadId, handleEvent);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not reach the backend API.");
      setRunning(false);
    }
  }, [query, running, handleEvent]);

  const handleApprove = useCallback(async () => {
    setBookingBusy(true);
    try {
      const res = await approvePlan(threadId, true);
      // booking_agent's message is a short confirmation ("Booking confirmed and locked in"),
      // not a replacement for the detailed itinerary in plan.final_message — keep them separate.
      setBookingMessage(res.final_message ?? "Booking confirmed.");
      setNodeStatus((prev) => ({ ...prev, booking_agent: "done" }));
      setBookingConfirmed(true);
      setAwaitingApproval(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not confirm the booking.");
    } finally {
      setBookingBusy(false);
    }
  }, [threadId]);

  const handleReject = useCallback(async () => {
    setBookingBusy(true);
    try {
      await approvePlan(threadId, false);
      setAwaitingApproval(false);
    } finally {
      setBookingBusy(false);
    }
  }, [threadId]);

  const hasStarted = Object.keys(nodeStatus).length > 0;

  return (
    <main className="min-h-screen bg-[#05070d]">
      <Hero />

      <section className="mx-auto max-w-5xl px-6 py-10">
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
          <div className="space-y-6">
            <QueryForm query={query} setQuery={setQuery} onSubmit={handleSubmit} running={running} />

            {error && (
              <div className="rounded-xl border border-red-400/20 bg-red-400/10 px-4 py-3 text-sm text-red-300">
                ⚠ {error}
                <div className="mt-1 text-xs text-red-400/70">
                  We couldn&apos;t reach the planning service — please try again in a moment.
                </div>
              </div>
            )}

            {bookingConfirmed && (
              <div className="rounded-xl border border-emerald-400/20 bg-emerald-400/10 px-4 py-3 text-sm text-emerald-300">
                {bookingMessage}
              </div>
            )}

            {plan.itinerary && (plan.llm_calls > 0 || plan.final_message) && (
              <ResultsPanel plan={plan} query={query} bookingConfirmed={bookingConfirmed} />
            )}
          </div>

          <div>
            {hasStarted ? (
              <AgentPipeline
                nodeStatus={nodeStatus}
                selectedSpecialists={selectedSpecialists}
                revisionCount={plan.revision_count}
                awaitingApproval={awaitingApproval}
              />
            ) : (
              <AgentPipeline nodeStatus={{}} selectedSpecialists={null} revisionCount={0} awaitingApproval={false} />
            )}
          </div>
        </div>
      </section>

      <footer className="border-t border-white/10 py-8 text-center text-xs text-white/30">
        © {new Date().getFullYear()} Journeo. Trip plans are AI-assisted — please confirm critical
        travel details before departure.
      </footer>

      {awaitingApproval && <ApprovalModal onApprove={handleApprove} onReject={handleReject} busy={bookingBusy} />}
    </main>
  );
}
