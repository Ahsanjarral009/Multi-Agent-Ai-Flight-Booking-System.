const FEATURES = [
  { icon: "🛫", title: "Live flight search", desc: "Real-time availability, not guesses." },
  { icon: "🏨", title: "Hand-picked stays", desc: "Hotels matched to your budget." },
  { icon: "🛂", title: "Visa & policy guidance", desc: "Baggage, cancellation, entry rules." },
  { icon: "✅", title: "You approve every booking", desc: "Nothing is booked without your go-ahead." },
];

export default function Hero() {
  return (
    <div className="glow-field">
      <nav className="mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#7c5cff] to-[#22d3ee] text-sm font-bold text-white">
            J
          </div>
          <span className="text-lg font-semibold tracking-tight text-white">Journeo</span>
        </div>
        <a
          href="#plan"
          className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm font-medium text-white/90 backdrop-blur transition hover:border-white/20 hover:bg-white/10"
        >
          Plan a trip
        </a>
      </nav>

      <section className="mx-auto max-w-5xl px-6 pb-16 pt-10 sm:pb-20 sm:pt-14">
        <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs font-medium text-white/70 backdrop-blur">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          Now planning trips in real time
        </div>

        <h1 className="mt-5 max-w-2xl text-4xl font-bold tracking-tight text-white sm:text-5xl">
          Your trip, planned by AI —{" "}
          <span className="bg-gradient-to-r from-[#a78bfa] to-[#22d3ee] bg-clip-text text-transparent">
            booked with your approval.
          </span>
        </h1>

        <p className="mt-4 max-w-xl text-lg leading-relaxed text-white/60">
          Tell us where you&apos;re going. We search live flights and hotels, check visa and baggage
          policy, build a complete itinerary, and hold for your sign-off before anything is confirmed.
        </p>

        <div className="mt-8 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((f) => (
            <div
              key={f.title}
              className="rounded-xl border border-white/10 bg-white/[0.03] px-4 py-3.5 backdrop-blur"
            >
              <div className="text-xl">{f.icon}</div>
              <div className="mt-2 text-sm font-semibold text-white">{f.title}</div>
              <div className="mt-0.5 text-xs text-white/50">{f.desc}</div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
