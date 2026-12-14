import { AlertTriangle, CheckCircle2, ShieldAlert, Sparkles, Layers } from 'lucide-react';
import type { AnalysisRecordDetail } from '../../types/history';
import { useSettings } from '../../context/SettingsContext';

/* ──────────────────────────────────────────────────────────────────────────────
 *  RecommendationCard — prominent decision support recommendation card.
 *  Wording: "Oracle recommends considering..." (Never "Oracle has decided...")
 *  Connects dynamically to user Analysis Preferences in Settings.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  recommendation: AnalysisRecordDetail['recommendation'];
}

export function RecommendationCard({ recommendation }: Props) {
  const { settings } = useSettings();
  const { showSupportingFactors, showConstraints, showAlternatives } = settings.analysis;

  return (
    <div className="rounded-2xl border border-blue-200/80 bg-white p-6 shadow-sm space-y-5">
      {/* Title Header */}
      <div className="flex items-start justify-between gap-4 border-b border-slate-100 pb-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-blue-700">
            <Sparkles size={15} /> Oracle Recommendation
          </div>
          <h2 className="mt-1 text-lg font-bold text-slate-900">{recommendation.title}</h2>
        </div>
        <span className="rounded-full bg-blue-50 border border-blue-100 px-3 py-1 text-[11px] font-bold text-blue-700">
          Evidence-Grounded Advice
        </span>
      </div>

      {/* Main Recommendation Text */}
      <div className="rounded-xl border border-blue-100 bg-blue-50/40 p-4 leading-relaxed text-xs text-slate-900 font-medium">
        {recommendation.text}
      </div>

      {/* Grid of Factors, Constraints, Alternatives, Limitations */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        {/* Supporting Factors */}
        {showSupportingFactors && (
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/60 p-4 space-y-2">
            <h3 className="flex items-center gap-1.5 font-bold text-slate-900">
              <CheckCircle2 size={14} className="text-emerald-600" /> Supporting Factors
            </h3>
            <ul className="space-y-1.5 text-slate-700">
              {recommendation.supportingFactors.map((f, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-600" />
                  <span>{f}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Constraints */}
        {showConstraints && (
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/60 p-4 space-y-2">
            <h3 className="flex items-center gap-1.5 font-bold text-slate-900">
              <AlertTriangle size={14} className="text-amber-600" /> Key Constraints
            </h3>
            <ul className="space-y-1.5 text-slate-700">
              {recommendation.constraints.map((c, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-600" />
                  <span>{c}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Alternatives Considered */}
        {showAlternatives && (
          <div className="rounded-xl border border-slate-200/90 bg-slate-50/60 p-4 space-y-2">
            <h3 className="flex items-center gap-1.5 font-bold text-slate-900">
              <Layers size={14} className="text-blue-600" /> Alternatives Evaluated
            </h3>
            <ul className="space-y-1.5 text-slate-700">
              {recommendation.alternativesConsidered.map((a, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-blue-600" />
                  <span>{a}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Technical Limitations */}
        <div className="rounded-xl border border-slate-200/90 bg-slate-50/60 p-4 space-y-2">
          <h3 className="flex items-center gap-1.5 font-bold text-slate-900">
            <ShieldAlert size={14} className="text-rose-600" /> Scope & Limitations
          </h3>
          <ul className="space-y-1.5 text-slate-700">
            {recommendation.limitations.map((l, i) => (
              <li key={i} className="flex items-start gap-2">
                <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-rose-600" />
                <span>{l}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
