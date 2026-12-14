import { useNavigate } from 'react-router-dom';
import { GitBranch, ArrowRight, ExternalLink } from 'lucide-react';
import type { GraphContextData } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  KnowledgeGraphContextView — visual entity-relationship context flow.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  graphContext: GraphContextData;
  analysisId: string;
}

export function KnowledgeGraphContextView({ graphContext, analysisId }: Props) {
  const navigate = useNavigate();

  return (
    <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-500">
            <GitBranch size={16} className="text-blue-600" /> Knowledge Graph Context
          </div>
          <p className="text-xs text-slate-500 mt-0.5">
            Structured Neo4j entities and relationships extracted for this decision analysis.
          </p>
        </div>

        <button
          onClick={() => navigate(`/graph?queryId=${analysisId}`)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-slate-800"
        >
          Open in Knowledge Graph <ExternalLink size={13} />
        </button>
      </div>

      {/* Entity Nodes Grid */}
      <div className="flex flex-wrap items-center gap-2.5 pt-1">
        {graphContext.entities.map((entity) => (
          <div
            key={entity.id}
            className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-900 shadow-2xs"
          >
            <span className="h-2 w-2 rounded-full bg-blue-600" />
            <span className="font-semibold">{entity.label}</span>
            <span className="rounded bg-slate-200 px-1.5 py-0.2 text-[9px] font-bold text-slate-600">
              {entity.type}
            </span>
          </div>
        ))}
      </div>

      {/* Relationship Flow Stream */}
      <div className="space-y-2 pt-2">
        <h4 className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
          Key Ontological Relationships
        </h4>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
          {graphContext.relationships.map((rel) => {
            const src = graphContext.entities.find((e) => e.id === rel.sourceId);
            const tgt = graphContext.entities.find((e) => e.id === rel.targetId);
            return (
              <div
                key={rel.id}
                className="flex items-center gap-2 rounded-xl border border-slate-200/80 bg-white p-2.5 text-xs shadow-2xs"
              >
                <span className="truncate font-semibold text-slate-800">{src?.label ?? rel.sourceId}</span>
                <span className="flex shrink-0 items-center gap-1 text-[9px] font-bold text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded border border-blue-100">
                  <ArrowRight size={10} /> {rel.label}
                </span>
                <span className="truncate font-semibold text-slate-800">{tgt?.label ?? rel.targetId}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
