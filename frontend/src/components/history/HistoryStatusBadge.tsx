import type { AnalysisStatus } from '../../types/history';
import { CheckCircle2, AlertTriangle, AlertCircle, HelpCircle, XCircle } from 'lucide-react';

/* ──────────────────────────────────────────────────────────────────────────────
 *  HistoryStatusBadge — clean status badges for decision analysis records.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  status: AnalysisStatus;
  size?: 'sm' | 'md' | 'lg';
}

const config: Record<
  AnalysisStatus,
  { label: string; bg: string; text: string; border: string; icon: React.ElementType }
> = {
  verified: {
    label: 'Verified',
    bg: 'bg-emerald-50',
    text: 'text-emerald-700',
    border: 'border-emerald-200',
    icon: CheckCircle2,
  },
  partially_verified: {
    label: 'Partially Verified',
    bg: 'bg-amber-50',
    text: 'text-amber-700',
    border: 'border-amber-200',
    icon: AlertTriangle,
  },
  conflicting: {
    label: 'Conflicting Evidence',
    bg: 'bg-rose-50',
    text: 'text-rose-700',
    border: 'border-rose-200',
    icon: AlertCircle,
  },
  insufficient: {
    label: 'Insufficient Evidence',
    bg: 'bg-slate-100',
    text: 'text-slate-700',
    border: 'border-slate-300',
    icon: HelpCircle,
  },
  failed: {
    label: 'Failed',
    bg: 'bg-red-50',
    text: 'text-red-700',
    border: 'border-red-200',
    icon: XCircle,
  },
};

export function HistoryStatusBadge({ status, size = 'md' }: Props) {
  const item = config[status] ?? config.verified;
  const Icon = item.icon;

  const iconSizes = { sm: 11, md: 13, lg: 15 };
  const textSizes = {
    sm: 'text-[10px] px-2 py-0.5',
    md: 'text-xs px-2.5 py-1',
    lg: 'text-xs px-3 py-1 font-semibold',
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium ${item.bg} ${item.text} ${item.border} ${textSizes[size]}`}
    >
      <Icon size={iconSizes[size]} className="shrink-0" />
      <span>{item.label}</span>
    </span>
  );
}
