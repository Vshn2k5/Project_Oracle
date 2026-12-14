import { ShieldCheck, CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';
import type { AnalysisRecordDetail } from '../../types/history';
import { HistoryStatusBadge } from './HistoryStatusBadge';

/* ──────────────────────────────────────────────────────────────────────────────
 *  VerificationStatusCard — verification status and verification check details.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  verification: AnalysisRecordDetail['verificationStatus'];
}

export function VerificationStatusCard({ verification }: Props) {
  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
          <ShieldCheck size={16} className="text-blue-600" /> Verification Status & Integrity Audit
        </div>
        <HistoryStatusBadge status={verification.overallStatus} size="md" />
      </div>

      <p className="text-xs leading-relaxed text-slate-700 bg-slate-50/70 p-3 rounded-xl border border-slate-100 font-medium">
        {verification.summaryText}
      </p>

      {/* Checks Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
        {verification.checks.map((chk) => (
          <div
            key={chk.id}
            className="flex items-start gap-3 rounded-xl border border-slate-200/80 bg-white p-3.5 shadow-2xs"
          >
            {chk.status === 'passed' ? (
              <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600" />
            ) : chk.status === 'warning' ? (
              <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-600" />
            ) : (
              <XCircle size={16} className="mt-0.5 shrink-0 text-rose-600" />
            )}

            <div className="min-w-0 flex-1 space-y-0.5">
              <p className="text-xs font-bold text-slate-900">{chk.name}</p>
              <p className="text-[11px] text-slate-600 leading-normal">{chk.detail}</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
