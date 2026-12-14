import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, ChevronDown, ChevronRight, CircleAlert, ExternalLink, FileText, GitBranch,
  LoaderCircle, Network, Search as SearchIcon, Shield, X,
} from 'lucide-react';
import type {
  GraphEntityDetails, GraphRelationshipDetails,
} from '../../types/graph';
import { getEntityTypeConfig } from './entityTypeConfig';

/* ──────────────────────────────────────────────────────────────────────────────
 *  EntityDetailsPanel — right sidebar showing selected entity/relationship info.
 *
 *  Sections:
 *  1. Entity header (name, type, description)
 *  2. Properties (if any)
 *  3. Connected entities (relationships)
 *  4. Source documents
 *  5. Evidence
 *  6. Used in analyses (collapsible)
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  entityDetails: GraphEntityDetails | null;
  relationshipDetails: GraphRelationshipDetails | null;
  isLoading: boolean;
  error: string | null;
  onClose: () => void;
  onSelectEntity: (entityId: string) => void;
  open: boolean;
}

function SectionHeader({ title, count, icon: Icon, expanded, onToggle }: {
  title: string; count?: number; icon: React.ElementType; expanded: boolean; onToggle: () => void;
}) {
  return (
    <button
      onClick={onToggle}
      className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left transition-colors hover:bg-slate-50"
    >
      <Icon size={14} className="text-slate-400" />
      <span className="flex-1 text-xs font-bold text-slate-700">{title}</span>
      {count !== undefined && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[9px] font-bold text-slate-500">{count}</span>}
      {expanded ? <ChevronDown size={12} className="text-slate-400" /> : <ChevronRight size={12} className="text-slate-400" />}
    </button>
  );
}

// ── Entity view ─────────────────────────────────────────────────────────────

function EntityView({ details, onSelectEntity }: { details: GraphEntityDetails; onSelectEntity: (id: string) => void }) {
  const config = getEntityTypeConfig(details.type);
  const TypeIcon = config.icon;
  const [showRelationships, setShowRelationships] = useState(true);
  const [showDocuments, setShowDocuments] = useState(true);
  const [showEvidence, setShowEvidence] = useState(false);
  const [showAnalyses, setShowAnalyses] = useState(false);

  return (
    <div className="space-y-1">
      {/* Entity header */}
      <div className="rounded-xl border border-slate-100 bg-slate-50/50 p-4">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl" style={{ backgroundColor: config.bgLight }}>
            <TypeIcon size={20} style={{ color: config.color }} />
          </div>
          <div className="min-w-0 flex-1">
            <h3 className="text-sm font-bold text-slate-900">{details.name}</h3>
            <span className="mt-0.5 inline-block rounded-full px-2 py-0.5 text-[9px] font-bold" style={{ backgroundColor: config.bgLight, color: config.color }}>
              {details.type}
            </span>
          </div>
        </div>
        {details.description && (
          <p className="mt-3 text-xs leading-relaxed text-slate-600">{details.description}</p>
        )}
        <div className="mt-3 flex gap-4 text-[10px] text-slate-500">
          <span>Entity ID: <span className="font-mono font-semibold text-slate-700">{details.id}</span></span>
        </div>
      </div>

      {/* Properties */}
      {details.properties && Object.keys(details.properties).length > 0 && (
        <div className="rounded-xl border border-slate-100 p-3">
          <p className="mb-2 text-[10px] font-bold uppercase tracking-wide text-slate-500">Properties</p>
          <div className="space-y-1">
            {Object.entries(details.properties).map(([key, val]) => (
              <div key={key} className="flex items-center justify-between text-xs">
                <span className="text-slate-500">{key}</span>
                <span className="font-medium text-slate-800">{String(val)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Connected entities (relationships) */}
      <div className="rounded-xl border border-slate-100">
        <SectionHeader
          title="Connected Entities"
          count={details.relationships?.length}
          icon={Network}
          expanded={showRelationships}
          onToggle={() => setShowRelationships((v) => !v)}
        />
        {showRelationships && (
          <div className="max-h-56 overflow-y-auto px-3 pb-3">
            {details.relationships && details.relationships.length > 0 ? (
              <div className="space-y-1">
                {details.relationships.map((rel) => {
                  const relCfg = getEntityTypeConfig(rel.entityType);
                  const RelIcon = relCfg.icon;
                  return (
                    <button
                      key={`${rel.relationshipId}-${rel.entityId}`}
                      onClick={() => onSelectEntity(rel.entityId)}
                      className="flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left transition-colors hover:bg-slate-50"
                    >
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded" style={{ backgroundColor: relCfg.bgLight }}>
                        <RelIcon size={11} style={{ color: relCfg.color }} />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[11px] font-semibold text-slate-800">{rel.entityLabel}</span>
                        <span className="flex items-center gap-1 text-[9px] text-slate-500">
                          {rel.direction === 'outgoing' ? <ArrowRight size={8} /> : <ArrowRight size={8} className="rotate-180" />}
                          <span className="font-mono">{rel.type}</span>
                        </span>
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="py-3 text-center text-[10px] text-slate-400">No relationships available.</p>
            )}
          </div>
        )}
      </div>

      {/* Source Documents */}
      <div className="rounded-xl border border-slate-100">
        <SectionHeader
          title="Source Documents"
          count={details.sourceDocuments?.length}
          icon={FileText}
          expanded={showDocuments}
          onToggle={() => setShowDocuments((v) => !v)}
        />
        {showDocuments && (
          <div className="max-h-48 overflow-y-auto px-3 pb-3">
            {details.sourceDocuments && details.sourceDocuments.length > 0 ? (
              <div className="space-y-1.5">
                {details.sourceDocuments.map((doc) => (
                  <div key={doc.id} className="rounded-lg bg-slate-50 px-3 py-2">
                    <Link
                      to={`/documents/${doc.id}`}
                      className="flex items-center gap-1.5 text-[11px] font-semibold text-blue-700 hover:underline"
                    >
                      <FileText size={11} /> {doc.title}
                    </Link>
                    {doc.pages && doc.pages.length > 0 && (
                      <div className="mt-1 flex flex-wrap gap-1">
                        {doc.pages.map((page) => (
                          <Link
                            key={page}
                            to={`/documents/${doc.id}?page=${page}`}
                            className="rounded bg-white px-1.5 py-0.5 text-[9px] font-medium text-slate-600 shadow-sm transition-colors hover:bg-blue-50 hover:text-blue-700"
                          >
                            p.{page}
                          </Link>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-3 text-center text-[10px] text-slate-400">No source documents linked.</p>
            )}
          </div>
        )}
      </div>

      {/* Evidence */}
      <div className="rounded-xl border border-slate-100">
        <SectionHeader
          title="Evidence"
          count={details.evidence?.length}
          icon={Shield}
          expanded={showEvidence}
          onToggle={() => setShowEvidence((v) => !v)}
        />
        {showEvidence && (
          <div className="max-h-52 overflow-y-auto px-3 pb-3">
            {details.evidence && details.evidence.length > 0 ? (
              <div className="space-y-2">
                {details.evidence.map((ev) => (
                  <div key={ev.id} className="rounded-lg border border-slate-100 bg-white p-2.5">
                    <p className="text-[11px] font-medium text-slate-800">"{ev.claim}"</p>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[9px]">
                      <Link to={`/documents/${ev.documentId}${ev.page ? `?page=${ev.page}` : ''}`} className="inline-flex items-center gap-1 font-semibold text-blue-600 hover:underline">
                        <ExternalLink size={8} /> {ev.documentTitle}{ev.page ? `, p.${ev.page}` : ''}
                      </Link>
                      {ev.verification && (
                        <span className={`rounded-full px-1.5 py-0.5 font-bold ${ev.verification === 'verified' ? 'bg-emerald-50 text-emerald-700' : ev.verification === 'partially_verified' ? 'bg-amber-50 text-amber-700' : 'bg-slate-100 text-slate-500'}`}>
                          {ev.verification.replace('_', ' ')}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-3 text-center text-[10px] text-slate-400">No evidence available for this entity.</p>
            )}
          </div>
        )}
      </div>

      {/* Used in analyses */}
      <div className="rounded-xl border border-slate-100">
        <SectionHeader
          title="Used in Oracle Analyses"
          count={details.analyses?.length}
          icon={SearchIcon}
          expanded={showAnalyses}
          onToggle={() => setShowAnalyses((v) => !v)}
        />
        {showAnalyses && (
          <div className="max-h-48 overflow-y-auto px-3 pb-3">
            {details.analyses && details.analyses.length > 0 ? (
              <div className="space-y-1.5">
                {details.analyses.map((analysis) => (
                  <Link
                    key={analysis.id}
                    to="/history"
                    className="block rounded-lg bg-slate-50 px-3 py-2 transition-colors hover:bg-blue-50"
                  >
                    <p className="text-[11px] font-semibold text-slate-800">{analysis.title}</p>
                    <div className="mt-1 flex items-center gap-2 text-[9px]">
                      <span className={`rounded-full px-1.5 py-0.5 font-bold ${analysis.status === 'verified' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                        {analysis.status.replace('_', ' ')}
                      </span>
                      <span className="text-slate-500">{analysis.evidenceReferences} evidence references</span>
                    </div>
                  </Link>
                ))}
              </div>
            ) : (
              <p className="py-3 text-center text-[10px] text-slate-400">Not used in any analyses yet.</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// ── Relationship view ───────────────────────────────────────────────────────

function RelationshipView({ details, onSelectEntity }: { details: GraphRelationshipDetails; onSelectEntity: (id: string) => void }) {
  const srcCfg = getEntityTypeConfig(details.sourceEntity.type);
  const tgtCfg = getEntityTypeConfig(details.targetEntity.type);
  const SrcIcon = srcCfg.icon;
  const TgtIcon = tgtCfg.icon;

  return (
    <div className="space-y-3">
      <div className="rounded-xl border border-slate-100 bg-slate-50/50 p-4">
        <p className="mb-2 text-[10px] font-bold uppercase tracking-wide text-slate-500">Relationship</p>
        <p className="inline-block rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-700">{details.type}</p>
        <p className="mt-2 text-[10px] text-slate-500">ID: <span className="font-mono font-semibold text-slate-700">{details.id}</span></p>
      </div>

      {/* Source → Target */}
      <div className="flex items-center gap-2 px-2">
        <button onClick={() => onSelectEntity(details.sourceEntity.id)} className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-slate-200 bg-white p-2.5 transition-colors hover:border-blue-300 hover:bg-blue-50">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg" style={{ backgroundColor: srcCfg.bgLight }}>
            <SrcIcon size={13} style={{ color: srcCfg.color }} />
          </span>
          <span className="min-w-0">
            <span className="block truncate text-[10px] font-semibold text-slate-800">{details.sourceEntity.label}</span>
            <span className="block text-[8px]" style={{ color: srcCfg.color }}>{details.sourceEntity.type}</span>
          </span>
        </button>
        <ArrowRight size={14} className="shrink-0 text-blue-500" />
        <button onClick={() => onSelectEntity(details.targetEntity.id)} className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border border-slate-200 bg-white p-2.5 transition-colors hover:border-blue-300 hover:bg-blue-50">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg" style={{ backgroundColor: tgtCfg.bgLight }}>
            <TgtIcon size={13} style={{ color: tgtCfg.color }} />
          </span>
          <span className="min-w-0">
            <span className="block truncate text-[10px] font-semibold text-slate-800">{details.targetEntity.label}</span>
            <span className="block text-[8px]" style={{ color: tgtCfg.color }}>{details.targetEntity.type}</span>
          </span>
        </button>
      </div>

      {/* Evidence */}
      {details.evidence && details.evidence.length > 0 && (
        <div className="rounded-xl border border-slate-100 p-3">
          <p className="mb-2 text-[10px] font-bold uppercase tracking-wide text-slate-500">Evidence</p>
          <div className="space-y-1.5">
            {details.evidence.map((ev, i) => (
              <Link
                key={i}
                to={`/documents/${ev.documentId}${ev.page ? `?page=${ev.page}` : ''}`}
                className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs transition-colors hover:bg-blue-50"
              >
                <FileText size={12} className="shrink-0 text-slate-400" />
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-semibold text-blue-700">{ev.documentTitle}</span>
                  {ev.page && <span className="text-[9px] text-slate-500">Page {ev.page}</span>}
                </span>
                <ExternalLink size={10} className="shrink-0 text-slate-400" />
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ── Main panel ──────────────────────────────────────────────────────────────

export function EntityDetailsPanel({
  entityDetails, relationshipDetails, isLoading, error, onClose, onSelectEntity, open,
}: Props) {
  return (
    <>
      {/* Mobile overlay */}
      {open && <button className="fixed inset-0 z-30 bg-slate-950/40 lg:hidden" onClick={onClose} aria-label="Close details" />}

      <aside
        className={`fixed inset-y-0 right-0 z-40 flex w-[340px] flex-col overflow-y-auto border-l border-blue-100 bg-[#fbfdff] shadow-[-16px_0_32px_-12px_rgba(15,23,42,0.2)] transition-transform lg:static lg:z-auto lg:h-full lg:w-full lg:border-l-0 lg:translate-x-0 lg:shadow-[-10px_0_24px_-14px_rgba(15,23,42,0.26)] ${open ? 'translate-x-0' : 'translate-x-full'}`}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-bold text-slate-900">
            {entityDetails ? 'Entity Details' : relationshipDetails ? 'Relationship Details' : 'Details'}
          </h2>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:text-slate-600" aria-label="Close details panel">
            <X size={16} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 p-3">
          {isLoading && (
            <div className="flex flex-col items-center justify-center py-16">
              <LoaderCircle size={24} className="animate-spin text-blue-500" />
              <p className="mt-3 text-xs text-slate-500">Loading details…</p>
            </div>
          )}

          {error && (
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <CircleAlert size={24} className="mb-2 text-rose-500" />
              <p className="text-xs font-semibold text-slate-800">Unable to load details</p>
              <p className="mt-1 text-[10px] text-slate-500">{error}</p>
            </div>
          )}

          {!isLoading && !error && entityDetails && (
            <EntityView details={entityDetails} onSelectEntity={onSelectEntity} />
          )}

          {!isLoading && !error && relationshipDetails && (
            <RelationshipView details={relationshipDetails} onSelectEntity={onSelectEntity} />
          )}

          {!isLoading && !error && !entityDetails && !relationshipDetails && (
            <div className="flex flex-col items-center justify-center py-20 text-center">
              <GitBranch size={28} className="mb-3 text-slate-300" />
              <p className="text-sm font-bold tracking-tight text-slate-800">Start with a point on the map</p>
              <p className="mt-1 max-w-[200px] text-[10px] leading-relaxed text-slate-500">
                Its connections and source documents will be shown here.
              </p>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
