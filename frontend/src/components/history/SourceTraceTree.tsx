import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronDown, ChevronRight, FileText, ArrowDownRight, CheckCircle2 } from 'lucide-react';
import type { SourceTraceNode } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  SourceTraceTree — expandable tree showing line-of-sight from recommendation
 *  down to claim, evidence, document, and exact page number.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  traceNodes: SourceTraceNode[];
}

function TraceNodeItem({ node, depth = 0 }: { node: SourceTraceNode; depth?: number }) {
  const [expanded, setExpanded] = useState(true);
  const hasChildren = node.children && node.children.length > 0;

  const levelStyles: Record<
    SourceTraceNode['level'],
    { label: string; bg: string; text: string; border: string }
  > = {
    recommendation: {
      label: 'Recommendation',
      bg: 'bg-blue-50',
      text: 'text-blue-700',
      border: 'border-blue-200',
    },
    agent: {
      label: 'Agent Finding',
      bg: 'bg-indigo-50',
      text: 'text-indigo-700',
      border: 'border-indigo-200',
    },
    claim: {
      label: 'Claim',
      bg: 'bg-purple-50',
      text: 'text-purple-700',
      border: 'border-purple-200',
    },
    evidence: {
      label: 'Evidence Chunk',
      bg: 'bg-emerald-50',
      text: 'text-emerald-700',
      border: 'border-emerald-200',
    },
    document: {
      label: 'Source Document',
      bg: 'bg-slate-100',
      text: 'text-slate-700',
      border: 'border-slate-300',
    },
  };

  const badge = levelStyles[node.level];

  return (
    <div className="space-y-2">
      <div
        className="flex items-start gap-2.5 rounded-xl border border-slate-200/90 bg-white p-3 shadow-2xs transition hover:border-slate-300"
        style={{ marginLeft: depth * 16 }}
      >
        {hasChildren ? (
          <button
            onClick={() => setExpanded(!expanded)}
            className="mt-0.5 rounded p-0.5 text-slate-400 hover:text-slate-700"
          >
            {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
        ) : (
          <ArrowDownRight size={14} className="mt-1 shrink-0 text-slate-400" />
        )}

        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`rounded border px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider ${badge.bg} ${badge.text} ${badge.border}`}
            >
              {badge.label}
            </span>
            <span className="text-xs font-bold text-slate-900">{node.title}</span>
          </div>

          <p className="text-xs text-slate-600 leading-relaxed">{node.detail}</p>

          {node.documentId && node.page && (
            <div className="pt-1">
              <Link
                to={`/documents/${node.documentId}?page=${node.page}`}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-700 hover:underline"
              >
                <FileText size={12} /> View Page {node.page} in Document
              </Link>
            </div>
          )}
        </div>
      </div>

      {hasChildren && expanded && (
        <div className="space-y-2">
          {node.children!.map((child) => (
            <TraceNodeItem key={child.id} node={child} depth={depth + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

export function SourceTraceTree({ traceNodes }: Props) {
  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-4">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div>
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
            <CheckCircle2 size={16} className="text-blue-600" /> End-to-End Source Trace
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Traceable line-of-sight from high-level recommendation down to verified document pages.
          </p>
        </div>
      </div>

      <div className="space-y-3 pt-1">
        {traceNodes.map((node) => (
          <TraceNodeItem key={node.id} node={node} />
        ))}
      </div>
    </div>
  );
}
