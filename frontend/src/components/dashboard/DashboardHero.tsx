import { CalendarDays, ShieldCheck } from 'lucide-react';

export function DashboardHero({ userName }: { userName: string }) {
  const now = new Date();
  const date = new Intl.DateTimeFormat('en', { weekday: 'long', month: 'long', day: 'numeric' }).format(now);
  const greeting = now.getHours() < 12 ? 'Good morning' : now.getHours() < 18 ? 'Good afternoon' : 'Good evening';

  return (
    <section className="relative isolate overflow-hidden rounded-3xl bg-gradient-to-br from-[#0c1e37] via-[#12365b] to-[#0c5270] p-6 text-white shadow-[0_20px_50px_-28px_rgba(12,30,55,0.7)] sm:p-8 lg:p-9">
      <div aria-hidden="true" className="absolute -right-16 -top-28 -z-10 h-72 w-72 rounded-full bg-cyan-300/10 blur-3xl" />
      <div aria-hidden="true" className="absolute -bottom-28 right-1/3 -z-10 h-56 w-56 rounded-full bg-blue-400/10 blur-3xl" />
      <div className="flex flex-col justify-between gap-7 sm:flex-row sm:items-end">
        <div className="max-w-2xl">
          <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.07] px-3 py-1.5 text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-100">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            City resilience workspace
          </p>
          <h2 className="text-2xl font-semibold tracking-tight text-white sm:text-3xl">{greeting}, {userName || 'Project Member'}</h2>
          <p className="mt-2 max-w-xl text-sm leading-6 text-blue-100/80">
            A clear view of your flood-resilience data, evidence, and system health.
          </p>
          <div className="mt-6 flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.07] px-3 py-2 text-xs font-medium text-blue-50">
              <ShieldCheck size={15} className="text-cyan-200" /> Evidence-led decisions
            </span>
            <span className="inline-flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.07] px-3 py-2 text-xs font-medium text-blue-50">
              <CalendarDays size={15} className="text-cyan-200" /> {date}
            </span>
          </div>
        </div>
        <div className="hidden shrink-0 rounded-2xl border border-white/10 bg-slate-950/15 p-4 sm:block">
          <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-blue-100/65">Decision support</p>
          <p className="mt-1 text-sm font-semibold text-white">Plan with confidence</p>
        </div>
      </div>
    </section>
  );
}
