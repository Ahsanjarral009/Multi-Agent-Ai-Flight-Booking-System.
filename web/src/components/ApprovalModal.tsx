"use client";

export default function ApprovalModal({
  onApprove,
  onReject,
  busy,
}: {
  onApprove: () => void;
  onReject: () => void;
  busy: boolean;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-white/10 bg-[#0b0f1a] p-6 shadow-2xl">
        <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-amber-400/10 text-lg">
          🔒
        </div>
        <h3 className="text-lg font-semibold text-white">Ready to confirm your trip</h3>
        <p className="mt-2 text-sm leading-relaxed text-white/60">
          Your plan is complete and reviewed. Nothing is booked until you approve it here —
          this is your final sign-off before we lock it in.
        </p>
        <div className="mt-5 flex gap-3">
          <button
            onClick={onReject}
            disabled={busy}
            className="flex-1 rounded-lg border border-white/10 px-4 py-2 text-sm font-medium text-white/70 transition hover:bg-white/5 disabled:opacity-50"
          >
            Not yet
          </button>
          <button
            onClick={onApprove}
            disabled={busy}
            className="flex-1 rounded-lg bg-gradient-to-r from-[#7c5cff] to-[#6a4bff] px-4 py-2 text-sm font-semibold text-white shadow-[0_0_20px_-6px_rgba(124,92,255,0.6)] transition hover:brightness-110 disabled:opacity-50"
          >
            {busy ? "Confirming…" : "Confirm & book"}
          </button>
        </div>
      </div>
    </div>
  );
}
