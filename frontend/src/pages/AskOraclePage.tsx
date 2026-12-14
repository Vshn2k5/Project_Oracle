import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowUpRight,
  Building2,
  Check,
  CircleAlert,
  Clock3,
  Download,
  ExternalLink,
  FileText,
  GitBranch,
  LoaderCircle,
  MapPinned,
  Pencil,
  Quote,
  Scale,
  Search,
  Send,
  Shield,
  Tag,
  WalletCards,
  Waves,
  XCircle,
} from 'lucide-react';
import { AppHeader } from '../components/layout/AppHeader';
import { Sidebar } from '../components/layout/Sidebar';
import { EvidenceInspectionModal } from '../components/oracle/EvidenceInspectionModal';
import { SpecialistAnalysisModal } from '../components/oracle/SpecialistAnalysisModal';
import { authService } from '../services/auth';
import { queryApi } from '../services/api/queryApi';
import { useSettings } from '../context/SettingsContext';
import type { BackendSearchResponse } from '../types/oracleApi';
import {
  buildDocumentPageUrl,
  formatPageLabel,
  isValidDocumentPage,
  normalizeEvidenceCoverage,
  resolveItemBadge,
} from '../utils/evidenceCoverage';
import type { QuerySummary, SpecialistAgentId } from '../types/query';

type AskWorkspaceMode = 'evidence_search' | 'multi_agent';

const specialists = [
  { id: 'risk', name: 'Flood Risk', description: 'Reviews hazards, exposure, and vulnerable areas.', color: 'blue', icon: Waves },
  { id: 'infrastructure', name: 'Infrastructure', description: 'Assesses critical assets and possible interventions.', color: 'cyan', icon: Building2 },
  { id: 'budget', name: 'Resources', description: 'Considers costs, funding, and resource constraints.', color: 'indigo', icon: WalletCards },
  { id: 'policy', name: 'Policy & Planning', description: 'Checks applicable plans, standards, and constraints.', color: 'sky', icon: Scale },
  { id: 'mitigation', name: 'Preparedness', description: 'Considers mitigation and emergency readiness.', color: 'teal', icon: Shield },
] satisfies { id: SpecialistAgentId; name: string; description: string; color: string; icon: typeof Waves }[];

const specialistStyles: Record<string, string> = {
  blue: 'bg-blue-50 text-blue-700',
  cyan: 'bg-cyan-50 text-cyan-800',
  indigo: 'bg-indigo-50 text-indigo-700',
  sky: 'bg-sky-50 text-sky-700',
  teal: 'bg-teal-50 text-teal-700',
};

const retrievalStatusBadge: Record<string, { label: string; style: string }> = {
  success: { label: 'Grounded Evidence Retrieved', style: 'border-emerald-200 bg-emerald-50 text-emerald-900' },
  no_relevant_context: { label: 'No Relevant Context', style: 'border-amber-200 bg-amber-50 text-amber-900' },
  insufficient_evidence: { label: 'Insufficient Linked Evidence', style: 'border-amber-200 bg-amber-50 text-amber-900' },
  retrieval_component_unavailable: { label: 'Partial Component Failure', style: 'border-rose-200 bg-rose-50 text-rose-900' },
  database_unavailable: { label: 'Database Unavailable', style: 'border-rose-200 bg-rose-50 text-rose-900' },
};

function MediatorFlow({
  result,
  onOpenAnalysis,
}: {
  result: QuerySummary | null;
  onOpenAnalysis: (id: SpecialistAgentId) => void;
}) {
  return (
    <section aria-labelledby="agent-analysis-heading" className="mt-7">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="agent-analysis-heading" className="text-base font-bold text-slate-900">
            Specialist Agent Analysis (LLM Deferred)
          </h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Five specialist agent panels are preserved here; synthesis remains inactive while remote Qwen/vLLM inference is frozen.
          </p>
        </div>
        <p className="text-[11px] font-bold uppercase tracking-[0.13em] text-slate-600 dark:text-slate-300">
          Multi-Agent Tier · Unavailable in Stage 8.1
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3 min-[520px]:grid-cols-2 xl:grid-cols-5">
        {specialists.map((specialist, index) => {
          const analysis = result?.specialistAnalyses?.find((item) => item.id === specialist.id);
          return (
            <article
              key={specialist.id}
              className="flex min-h-[210px] flex-col rounded-xl border border-blue-200 bg-[#eff6ff] p-4 shadow-[0_10px_24px_-12px_rgba(15,23,42,0.24)] dark:border-[#31506f] dark:bg-[#112944]"
            >
              <div className="flex items-center justify-between gap-2">
                <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${specialistStyles[specialist.color]}`}>
                  <specialist.icon size={17} />
                </span>
                <span className="text-[10px] font-bold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                  Agent {String(index + 1).padStart(2, '0')}
                </span>
              </div>
              <h3 className="mt-3 text-sm font-bold leading-5 text-slate-900 dark:text-slate-100">{specialist.name}</h3>
              <p className="mt-1.5 flex-1 text-[13px] leading-relaxed text-slate-700 dark:text-slate-300">
                {analysis?.summary || specialist.description}
              </p>
              <div className="mt-3 flex items-center gap-2 border-t border-blue-100 pt-2.5 dark:border-slate-700">
                <Clock3 size={14} className="text-amber-600" />
                <span className="text-[11px] font-semibold text-amber-800 dark:text-amber-300">
                  Unavailable (LLM frozen)
                </span>
              </div>
              <button
                type="button"
                onClick={() => onOpenAnalysis(specialist.id)}
                className="mt-2 inline-flex w-fit items-center gap-1 text-xs font-bold text-blue-800 hover:text-blue-950 dark:text-sky-300"
              >
                Inspect schema <ArrowUpRight size={14} />
              </button>
            </article>
          );
        })}
      </div>
    </section>
  );
}

export default function AskOraclePage() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [workspaceMode, setWorkspaceMode] = useState<AskWorkspaceMode>('evidence_search');
  const [question, setQuestion] = useState('');
  const [searchResult, setSearchResult] = useState<BackendSearchResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedAgent, setSelectedAgent] = useState<SpecialistAgentId | null>(null);
  const [inspectEvidenceId, setInspectEvidenceId] = useState<string | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const { settings } = useSettings();
  const user = authService.getCurrentUser();
  const isPreview = authService.isMockAuthEnabled();

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  if (!user) return null;

  const cancelInFlight = () => {
    abortRef.current?.abort();
    setIsSubmitting(false);
  };

  const runSearch = async (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || isSubmitting) return;

    if (workspaceMode === 'multi_agent') {
      setError(
        'Multi-agent consensus synthesis is unavailable while remote Qwen/vLLM inference is frozen. Switch to Hybrid Evidence Search to query AuraDB directly.',
      );
      return;
    }

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsSubmitting(true);
    setError(null);
    try {
      const response = await queryApi.searchEvidence({ query: trimmed, top_k: 5 }, controller.signal);
      if (!controller.signal.aborted) {
        setSearchResult(response);
      }
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : 'Unable to complete evidence search.');
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsSubmitting(false);
      }
    }
  };

  const editQuestion = () => {
    setQuestion(searchResult?.query ?? question);
    setSearchResult(null);
    setError(null);
    requestAnimationFrame(() => inputRef.current?.focus());
  };

  const exportEvidenceBundle = () => {
    if (!searchResult) return;
    const blob = new Blob([JSON.stringify(searchResult, null, 2)], {
      type: 'application/json;charset=utf-8',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `oracle-evidence-${searchResult.request_id}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const statusMeta = searchResult
    ? retrievalStatusBadge[searchResult.retrieval_status] ?? {
        label: searchResult.retrieval_status,
        style: 'border-slate-200 bg-slate-100 text-slate-800',
      }
    : null;

  return (
    <div className="min-h-screen bg-[#f4f7fb] text-slate-900 lg:flex">
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader user={user} onMenuClick={() => setSidebarOpen(true)} section="Ask Oracle" showLogout={false} />
        <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-6 sm:px-7 sm:py-8 lg:px-10 lg:py-9">
          {/* Header & Mode Switch */}
          <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-slate-600 dark:text-blue-200">
                Project Oracle <span className="px-1 text-slate-400">/</span> Workspace
              </p>
              <h1 className="mt-2 text-2xl font-bold tracking-tight text-[#102a48] dark:text-white sm:text-[30px]">
                Ask Oracle
              </h1>
              <p className="mt-1 max-w-2xl text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                Query the persisted AuraDB knowledge graph via live Hybrid Evidence Search (Vector + Full-Text Keyword + Bounded Entity Graph).
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
                <button
                  type="button"
                  onClick={() => {
                    setWorkspaceMode('evidence_search');
                    setError(null);
                  }}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    workspaceMode === 'evidence_search'
                      ? 'bg-blue-700 text-white shadow-sm'
                      : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  Hybrid Evidence Search (Live)
                </button>
                <button
                  type="button"
                  onClick={() => setWorkspaceMode('multi_agent')}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    workspaceMode === 'multi_agent'
                      ? 'bg-slate-800 text-white shadow-sm'
                      : 'text-slate-600 hover:bg-slate-100'
                  }`}
                >
                  Multi-Agent Consensus (Unavailable)
                </button>
              </div>
            </div>
          </div>

          {isPreview && (
            <div role="status" className="mb-5 flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm leading-relaxed text-amber-950 shadow-sm">
              <CircleAlert size={16} className="mt-0.5 shrink-0 text-amber-700" />
              <p>
                <strong>Preview Mode is active.</strong> Live AuraDB retrieval requires{' '}
                <code className="rounded bg-amber-100 px-1 py-0.5">VITE_APP_MODE=local_integration</code>.
              </p>
            </div>
          )}

          {/* Question Input Box */}
          <section
            aria-labelledby="question-heading"
            className="rounded-2xl border border-white/20 bg-gradient-to-br from-[#0c1e37] via-[#12365b] to-[#0c5270] p-5 text-white shadow-[0_18px_36px_-12px_rgba(12,30,55,0.5)] sm:p-6"
          >
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-sky-200">
                  {workspaceMode === 'evidence_search'
                    ? 'Live GraphRAG · POST /api/v1/retrieval/search'
                    : 'Deferred · Specialist Multi-Agent Synthesis'}
                </p>
                <h2 id="question-heading" className="mt-1 text-lg font-bold text-white">
                  What flood resilience evidence would you like to retrieve?
                </h2>
              </div>
              {statusMeta && (
                <span className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold ${statusMeta.style}`}>
                  <Check size={14} /> {statusMeta.label}
                </span>
              )}
            </div>

            {searchResult && (
              <div className="mb-4 flex flex-col gap-3 rounded-xl border border-white/20 bg-white/10 p-4 sm:flex-row sm:items-center">
                <div className="min-w-0 flex-1">
                  <p className="text-[11px] font-bold uppercase tracking-wide text-sky-200">Executed Query</p>
                  <p className="mt-1 text-sm font-semibold text-white">{searchResult.query}</p>
                  <p className="mt-1 font-mono text-xs text-blue-100">
                    Request ID: {searchResult.request_id}
                    {searchResult.component_latencies_ms?.total_ms !== undefined
                      ? ` · Total server latency: ${searchResult.component_latencies_ms.total_ms.toFixed(0)} ms`
                      : ''}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={editQuestion}
                  className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-white/30 bg-white/10 px-3 py-2 text-xs font-semibold text-white hover:bg-white/20"
                >
                  <Pencil size={14} /> Edit query
                </button>
              </div>
            )}

            <form onSubmit={(e) => void runSearch(e)}>
              <label htmlFor="oracle-question" className="mb-2 block text-sm font-semibold text-blue-50">
                Your question
              </label>
              <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                <textarea
                  id="oracle-question"
                  ref={inputRef}
                  rows={3}
                  maxLength={500}
                  required
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  placeholder="For example: Why do densely populated urban areas and storm drains suffer flash floods?"
                  className="min-h-[104px] min-w-0 flex-1 resize-y rounded-xl border border-blue-100 bg-[#f8fbff] px-4 py-3 text-base leading-relaxed text-slate-900 outline-none focus:border-sky-300 focus:ring-2 focus:ring-sky-200"
                />
                <div className="flex gap-2">
                  {isSubmitting && (
                    <button
                      type="button"
                      onClick={cancelInFlight}
                      className="inline-flex h-11 items-center justify-center gap-1.5 rounded-xl border border-white/30 bg-white/10 px-4 text-xs font-semibold text-white hover:bg-white/20"
                    >
                      <XCircle size={14} /> Cancel
                    </button>
                  )}
                  <button
                    type="submit"
                    disabled={isSubmitting || !question.trim() || isPreview}
                    className="inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-xl bg-blue-800 px-5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-blue-900 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {isSubmitting ? <LoaderCircle size={15} className="animate-spin" /> : <Send size={14} />}
                    {isSubmitting
                      ? 'Searching AuraDB…'
                      : workspaceMode === 'multi_agent'
                        ? 'Agents Frozen'
                        : 'Search Evidence'}
                  </button>
                </div>
              </div>
              <div className="mt-2 flex flex-wrap justify-between gap-3 text-xs text-blue-100">
                <span>
                  {isSubmitting
                    ? 'Running sequential vector + keyword + bounded graph retrieval on AuraDB (typically 2.8s–8.0s)...'
                    : 'Retrieves grounded chunks, entities, claims, and verbatim quotations without LLM generation.'}
                </span>
                <span>{question.length}/500</span>
              </div>

              {error && (
                <div role="alert" className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-900">
                  <span className="flex items-center gap-2">
                    <CircleAlert size={15} className="shrink-0" />
                    {error}
                  </span>
                  {workspaceMode === 'evidence_search' && (
                    <button type="button" onClick={() => void runSearch()} className="font-bold underline">
                      Retry Search
                    </button>
                  )}
                </div>
              )}
            </form>

            {!searchResult && (
              <div className="mt-5 border-t border-white/20 pt-4">
                <p className="mb-2.5 flex items-center gap-2 text-xs font-bold uppercase tracking-[0.12em] text-blue-50">
                  <MapPinned size={15} className="text-sky-200" />
                  Grounded corpus sample questions
                </p>
                <div className="flex flex-wrap gap-2">
                  {[
                    'Why do densely populated urban areas and storm drains suffer flash floods?',
                    'What flood hazards threaten bridges, buildings, and roads?',
                    'Do standard homeowner insurance policies cover flood damage?',
                  ].map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => {
                        setQuestion(prompt);
                        inputRef.current?.focus();
                      }}
                      className="rounded-xl border border-white/25 bg-white/10 px-3.5 py-2.5 text-left text-xs font-medium text-white hover:border-white/40 hover:bg-white/20"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </section>

          {/* LIVE HYBRID EVIDENCE RESULTS */}
          {searchResult && (
            <section aria-label="Hybrid Evidence Search Results" className="mt-6 space-y-5">
              {/* Warnings & Limitations */}
              {(searchResult.warnings.length > 0 || searchResult.limitations.length > 0) && (
                <div className="rounded-2xl border border-amber-200 bg-amber-50/90 p-4 text-xs text-amber-950">
                  <div className="flex items-center justify-between gap-2">
                    <p className="flex items-center gap-1.5 font-bold">
                      <AlertTriangle size={15} className="text-amber-700" />
                      Retrieval Status, Calibration &amp; Limitations
                    </p>
                    <button
                      type="button"
                      onClick={exportEvidenceBundle}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-amber-900 hover:bg-amber-100"
                    >
                      <Download size={12} /> Export Raw JSON
                    </button>
                  </div>
                  <ul className="mt-2 list-disc space-y-1 pl-5">
                    {searchResult.warnings.map((w, i) => (
                      <li key={`w-${i}`} className="font-medium">{w}</li>
                    ))}
                    {searchResult.limitations.map((l, i) => (
                      <li key={`l-${i}`}>{l}</li>
                    ))}
                  </ul>
                  <p className="mt-2 font-mono text-[11px] text-amber-800">
                    Calibration: {searchResult.score_calibration} · Components:{' '}
                    {Object.entries(searchResult.component_statuses)
                      .map(([k, v]) => `${k}=${v}`)
                      .join(', ')}
                  </p>
                </div>
              )}

              {/* Evidence Coverage & Applicability (Reconciled R1.3 / R1.3-V / CAV Contract) */}
              {(() => {
                const normCov = normalizeEvidenceCoverage(searchResult.evidence_coverage);
                if (!normCov.available) {
                  return (
                    <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-700">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-slate-800">
                          Evidence Coverage: <span className="font-mono text-slate-700">unavailable</span>
                        </span>
                        <span className="rounded bg-slate-200 px-2 py-0.5 font-mono text-[10px] font-semibold text-slate-800">
                          readiness={normCov.conclusionReadiness}
                        </span>
                      </div>
                      <p className="mt-1.5">
                        {normCov.emptyObject
                          ? normCov.applicabilitySummary
                          : 'Applicability metadata unavailable; inspect source provenance and warnings before drawing conclusions.'}
                      </p>
                    </div>
                  );
                }
                return (
                  <div className="rounded-2xl border border-blue-200 bg-white p-4 text-xs shadow-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">
                        Evidence Coverage:{' '}
                        <span className="font-mono text-blue-800">{normCov.coverageStatus}</span>
                      </span>
                      <div className="flex flex-wrap gap-1.5 font-mono text-[10px]">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                          basis={normCov.evidenceBasis}
                        </span>
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                          exec={normCov.retrievalExecutionStatus}
                        </span>
                        <span
                          className={`rounded px-2 py-0.5 font-semibold ${
                            normCov.isSafeForAffirmativeConclusion
                              ? 'bg-emerald-50 text-emerald-800'
                              : normCov.isQualifiedForSynthesis
                                ? 'bg-blue-50 text-blue-800'
                                : 'bg-amber-50 text-amber-900'
                          }`}
                        >
                          readiness={normCov.conclusionReadiness}
                        </span>
                      </div>
                    </div>
                    <p className="mt-1.5 text-slate-700">{normCov.applicabilitySummary}</p>
                    {!normCov.statusContractConsistent && (
                      <p className="mt-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 font-medium text-amber-950">
                        Incomplete or inconsistent applicability status contract detected — conservatively downgraded to non-conclusive synthesis readiness.
                      </p>
                    )}
                    {normCov.hasServiceDegradation && (
                      <p className="mt-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 font-medium text-amber-950">
                        Retrieval service degraded or database unavailable — evidence absence cannot be inferred as negative proof.
                      </p>
                    )}
                    {normCov.hasConflict && (
                      <p className="mt-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 font-medium text-rose-900">
                        Conflicting evidence detected across retrieved records — competing records are preserved without forced resolution; do not treat as a resolved conclusion.
                      </p>
                    )}
                    {normCov.missingRequirements.length > 0 && (
                      <p className="mt-2 text-[11px] text-amber-900">
                        <span className="font-semibold">Missing / unestablished requirements:</span>{' '}
                        <span className="font-mono">{normCov.missingRequirements.join(', ')}</span>
                      </p>
                    )}
                    {(normCov.applicableEvidenceIds.length > 0 || normCov.applicableChunkIds.length > 0) &&
                      normCov.conclusionReadiness !== 'ready_for_synthesis' && (
                        <p className="mt-1.5 text-[11px] text-slate-600">
                          Supporting records below satisfy only subset dimensions (not the complete query). Check missing requirements and per-record roles.
                        </p>
                      )}
                  </div>
                );
              })()}

              {/* Matched Entities & Ambiguity */}
              <div className="rounded-2xl border border-blue-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <Tag size={15} className="text-blue-600" />
                    Matched Graph Entities ({searchResult.matched_entities.length})
                    {searchResult.ambiguous_entities.length > 0 && (
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-800">
                        {searchResult.ambiguous_entities.length} ambiguous
                      </span>
                    )}
                  </h3>
                  <span className="text-[11px] text-slate-500">Resolved automatically by EntityResolver</span>
                </div>
                {searchResult.matched_entities.length > 0 ? (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {searchResult.matched_entities.map((ent, idx) => {
                      const eid = String(ent.entity_id ?? ent.id ?? idx);
                      const name = String(ent.name ?? eid);
                      const label = String(ent.label ?? 'Entity');
                      return (
                        <Link
                          key={eid}
                          to={`/graph?entityId=${encodeURIComponent(eid)}`}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-900 hover:bg-blue-100"
                        >
                          <span>{name}</span>
                          <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-bold text-blue-700">
                            {label}
                          </span>
                          <ExternalLink size={11} />
                        </Link>
                      );
                    })}
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-slate-500">
                    No catalog entity phrases matched the query verbatim; vector and keyword signals drove retrieval.
                  </p>
                )}
              </div>

              {/* Supporting Claims & Evidence + Retrieved Chunks */}
              <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                {/* Supporting Evidence & Claims */}
                <div className="rounded-2xl border border-blue-200 bg-white p-5 shadow-sm">
                  <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <Quote size={15} className="text-amber-700" />
                    Evidence &amp; Claims ({searchResult.evidence.length})
                  </h3>
                  {searchResult.evidence.length > 0 ? (
                    <div className="mt-3 space-y-3">
                      {searchResult.evidence.map((ev, idx) => {
                        const evId = String(ev.id ?? `ev-${idx}`);
                        const quote = String(ev.text ?? '');
                        const claimId = String(ev.claim_id ?? '');
                        const claimObj = searchResult.claims.find((c) => String(c.id ?? '') === claimId);
                        const pageNum = ev.page_number as number | undefined;
                        const docTitle = String(ev.source_title ?? ev.document_id ?? 'Source');
                        const span = Array.isArray(ev.evidence_span) ? ev.evidence_span : null;
                        const normCov = normalizeEvidenceCoverage(searchResult.evidence_coverage);
                        const evBadge = resolveItemBadge(evId, 'evidence', normCov);
                        return (
                          <div key={evId} className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-xs">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              {claimObj ? (
                                <p className="font-semibold text-slate-900">
                                  Claim: {String(claimObj.statement ?? '')}
                                </p>
                              ) : <span />}
                              {evBadge && (
                                <span
                                  aria-label={
                                    evBadge.tone === 'emerald'
                                      ? 'Supporting evidence'
                                      : evBadge.tone === 'amber'
                                        ? 'Partial or scope-limited evidence'
                                        : 'Background Only evidence'
                                  }
                                  className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
                                    evBadge.tone === 'emerald'
                                      ? 'bg-emerald-100 text-emerald-800'
                                      : evBadge.tone === 'amber'
                                        ? 'bg-amber-100 text-amber-900'
                                        : 'bg-slate-200 text-slate-700'
                                  }`}
                                >
                                  {evBadge.label}
                                </span>
                              )}
                            </div>
                            <blockquote className="mt-2 border-l-2 border-amber-400 pl-3 italic text-slate-700">
                              &ldquo;{quote}&rdquo;
                            </blockquote>
                            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
                              <span>
                                {docTitle}
                                {pageNum !== undefined && pageNum !== null
                                  ? ` · ${isValidDocumentPage(pageNum) ? `Page ${pageNum}` : 'Page unknown'}`
                                  : ''}
                                {span ? ` · Span [${span[0]}, ${span[1]}]` : ''}
                              </span>
                              <button
                                type="button"
                                onClick={() => setInspectEvidenceId(evId)}
                                className="inline-flex items-center gap-1 rounded-lg bg-blue-700 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-800"
                              >
                                <Search size={11} /> Inspect Evidence ({evId})
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  ) : (
                    <p className="mt-3 text-xs text-slate-500">
                      No linked Evidence records were returned for this query.
                    </p>
                  )}
                </div>

                {/* Retrieved Chunks */}
                <div className="rounded-2xl border border-blue-200 bg-white p-5 shadow-sm">
                  <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <FileText size={15} className="text-blue-700" />
                    Retrieved Chunks ({searchResult.chunks.length})
                  </h3>
                  {searchResult.chunks.length > 0 ? (
                    <div className="mt-3 space-y-3">
                      {searchResult.chunks.map((chunk) => (
                        <div key={chunk.chunk_id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 text-xs">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <Link
                              to={buildDocumentPageUrl(chunk.document_id, chunk.page_number)}
                              className="font-mono font-bold text-blue-800 hover:underline"
                            >
                              {chunk.chunk_id} ({formatPageLabel(chunk.page_number)})
                            </Link>
                            <div className="flex flex-wrap gap-1">
                              {(() => {
                                const normCov = normalizeEvidenceCoverage(searchResult.evidence_coverage);
                                const chkBadge = resolveItemBadge(chunk.chunk_id, 'chunk', normCov);
                                if (!chkBadge) return null;
                                return (
                                  <span
                                    className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                                      chkBadge.tone === 'emerald'
                                        ? 'bg-emerald-100 text-emerald-800'
                                        : chkBadge.tone === 'amber'
                                          ? 'bg-amber-100 text-amber-900'
                                          : 'bg-slate-200 text-slate-700'
                                    }`}
                                  >
                                    {chkBadge.label}
                                  </span>
                                );
                              })()}
                              {chunk.retrieval_sources.map((src) => (
                                <span key={src} className="rounded bg-blue-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-blue-800">
                                  {src}
                                </span>
                              ))}
                            </div>
                          </div>
                          <p className="mt-2 whitespace-pre-line leading-relaxed text-slate-800">{chunk.text}</p>
                          <div className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 border-t border-slate-200/70 pt-2 font-mono text-[10px] text-slate-500">
                            <span>vec={chunk.vector_score_raw.toFixed(3)}</span>
                            <span>kw={chunk.keyword_score_raw.toFixed(3)}</span>
                            <span>graph={chunk.graph_score_raw.toFixed(3)}</span>
                            <span>rank_signal={chunk.final_score.toFixed(3)} (heuristic)</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-3 text-xs text-slate-500">
                      No chunks cleared the configured relevance thresholds.
                    </p>
                  )}
                </div>
              </div>

              {/* Domain Relationships in Subgraph */}
              {searchResult.relationships.length > 0 && (
                <div className="rounded-2xl border border-blue-200 bg-white p-5 shadow-sm">
                  <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <GitBranch size={15} className="text-indigo-700" />
                    Retrieved Graph Relationships ({searchResult.relationships.length})
                  </h3>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {searchResult.relationships.map((rel, i) => (
                      <span
                        key={i}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 font-mono text-[11px] text-slate-800"
                      >
                        <span>{String(rel.source_id ?? '')}</span>
                        <span className="rounded bg-indigo-100 px-1.5 py-0.5 font-bold text-indigo-800">
                          {String(rel.type ?? 'RELATED_TO')}
                        </span>
                        <span>{String(rel.target_id ?? '')}</span>
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </section>
          )}

          {/* Preserved Multi-Agent Panels (Explicitly Unavailable While LLM Frozen) */}
          {settings.analysis.showAgentFindings && (
            <MediatorFlow result={null} onOpenAnalysis={setSelectedAgent} />
          )}

          <section aria-label="Synthesis and recommendation" className="mt-5 grid grid-cols-1 items-stretch gap-4 lg:grid-cols-2">
            <article aria-labelledby="synthesis-heading" className="flex min-h-[220px] flex-col rounded-2xl border border-blue-200 bg-[#f5f9ff] p-5 shadow-sm dark:border-[#31506f] dark:bg-[#102943] sm:p-6">
              <div className="flex items-center justify-between gap-3">
                <p className="text-[11px] font-bold uppercase tracking-[0.15em] text-blue-800 dark:text-sky-300">
                  Deferred Agent Tier — Oracle Synthesis
                </p>
                <span className="shrink-0 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-900">
                  Unavailable (LLM Frozen)
                </span>
              </div>
              <h2 id="synthesis-heading" className="mt-4 text-lg font-bold text-slate-950 dark:text-white">
                Multi-Agent Consensus
              </h2>
              <p className="mt-3 flex-1 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                Multi-agent consensus generation is disabled while remote Qwen/vLLM inference is frozen. Retrieved evidence records and chunks above come directly from Neo4j AuraDB without fabricated synthesis or fake confidence scores.
              </p>
            </article>

            <article aria-labelledby="recommendation-heading" className="flex min-h-[220px] flex-col rounded-2xl border border-white/20 bg-gradient-to-br from-[#0c1e37] via-[#12365b] to-[#0c5270] p-5 text-white shadow-sm sm:p-6">
              <div className="flex items-center justify-between gap-3">
                <p className="text-[11px] font-bold uppercase tracking-[0.15em] text-sky-200">
                  Deferred Agent Tier — Final Recommendation
                </p>
                <span className="shrink-0 rounded-md border border-white/20 bg-white/10 px-2.5 py-1 text-[11px] font-semibold text-sky-50">
                  Requires Live LLM Agents
                </span>
              </div>
              <h2 id="recommendation-heading" className="mt-4 text-lg font-bold text-white">
                Prioritized Action Plan
              </h2>
              <p className="mt-3 flex-1 text-sm leading-relaxed text-blue-50">
                Action recommendations will populate automatically once specialist synthesis agents and verification workflows are activated against a running LLM endpoint.
              </p>
            </article>
          </section>

          <footer className="mt-8 border-t border-slate-200/80 py-5 text-center text-xs leading-relaxed text-slate-600 dark:border-slate-700 dark:text-slate-400">
            Project Oracle presents raw grounded evidence for human decision-makers without fabricating unverified consensus.
          </footer>
        </main>
      </div>

      {selectedAgent && (
        <SpecialistAnalysisModal
          agentName={specialists.find((specialist) => specialist.id === selectedAgent)?.name ?? 'Specialist agent'}
          analysis={{
            id: selectedAgent,
            status: 'unavailable',
            summary: 'Specialist agent execution is unavailable in Stage 8.1 while remote Qwen/vLLM inference is frozen.',
          }}
          onClose={() => setSelectedAgent(null)}
        />
      )}

      <EvidenceInspectionModal
        evidenceId={inspectEvidenceId}
        onClose={() => setInspectEvidenceId(null)}
      />
    </div>
  );
}
