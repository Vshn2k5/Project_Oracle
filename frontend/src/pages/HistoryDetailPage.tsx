import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  RotateCcw,
  GitBranch,
  FileText,
  Archive,
  Clock,
  CircleAlert,
  LoaderCircle,
} from 'lucide-react';
import { AppHeader } from '../components/layout/AppHeader';
import { Sidebar } from '../components/layout/Sidebar';
import { HistoryStatusBadge } from '../components/history/HistoryStatusBadge';
import { RecommendationCard } from '../components/history/RecommendationCard';
import { DecisionSynthesisCard } from '../components/history/DecisionSynthesisCard';
import { SpecialistAgentCardsGrid } from '../components/history/SpecialistAgentCardsGrid';
import { EvidenceSourcesList } from '../components/history/EvidenceSourcesList';
import { KnowledgeGraphContextView } from '../components/history/KnowledgeGraphContextView';
import { SourceTraceTree } from '../components/history/SourceTraceTree';
import { VerificationStatusCard } from '../components/history/VerificationStatusCard';
import { AnalysisPipelineStatus } from '../components/history/AnalysisPipelineStatus';
import { AgentDetailModal } from '../components/history/AgentDetailModal';
import { RerunConfirmationModal } from '../components/history/RerunConfirmationModal';
import { authService } from '../services/auth';
import { historyApi } from '../services/api/historyApi';
import { useSettings } from '../context/SettingsContext';
import type { AgentFinding, AnalysisRecordDetail } from '../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  HistoryDetailPage — full formal decision-analysis record view.
 *  Route: /history/:analysisId
 * ────────────────────────────────────────────────────────────────────────────── */

export default function HistoryDetailPage() {
  const { analysisId } = useParams<{ analysisId: string }>();
  const navigate = useNavigate();
  const user = authService.getCurrentUser();
  const { settings } = useSettings();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [record, setRecord] = useState<AnalysisRecordDetail | null>(null);

  // Modals
  const [selectedAgent, setSelectedAgent] = useState<AgentFinding | null>(null);
  const [showRerunModal, setShowRerunModal] = useState(false);

  useEffect(() => {
    if (!analysisId) return;
    setIsLoading(true);
    setError(null);
    historyApi
      .getAnalysisDetail(analysisId)
      .then((data) => {
        setRecord(data);
      })
      .catch((err: Error) => {
        setError(err.message || 'Failed to load analysis record.');
      })
      .finally(() => {
        setIsLoading(false);
      });
  }, [analysisId]);

  if (!user) return null;

  return (
    <div className="min-h-screen bg-[#edf3f9] text-slate-900 lg:flex">
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader user={user} onMenuClick={() => setSidebarOpen(true)} section="Analysis History" />

        <main className="flex-1 p-5 sm:p-6 lg:p-8 max-w-[1800px] mx-auto w-full space-y-6">
          {/* Back Button */}
          <div>
            <button
              onClick={() => navigate('/history')}
              className="inline-flex items-center gap-2 text-xs font-semibold text-slate-600 transition hover:text-blue-600"
            >
              <ArrowLeft size={15} /> Back to Analysis History
            </button>
          </div>

          {isLoading ? (
            <div className="flex h-96 flex-col items-center justify-center rounded-2xl border border-slate-200/90 bg-white p-8">
              <LoaderCircle size={32} className="animate-spin text-blue-600" />
              <p className="mt-4 text-xs font-medium text-slate-500">
                Retrieving decision analysis record from backend archive…
              </p>
            </div>
          ) : error || !record ? (
            <div className="flex h-96 flex-col items-center justify-center rounded-2xl border border-rose-200 bg-rose-50 p-8 text-center">
              <CircleAlert size={32} className="text-rose-600 mb-2" />
              <h3 className="text-sm font-bold text-slate-900">Analysis Record Not Found</h3>
              <p className="mt-1 max-w-sm text-xs text-slate-600">{error || 'The requested analysis ID could not be retrieved.'}</p>
              <button
                onClick={() => navigate('/history')}
                className="mt-4 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-slate-800"
              >
                Return to History List
              </button>
            </div>
          ) : (
            <>
              {/* Record Top Title Card */}
              <div className="relative isolate overflow-hidden rounded-2xl border border-white/15 bg-gradient-to-br from-[#0c1e37] via-[#12365b] to-[#0c5270] p-6 text-white shadow-[0_20px_50px_-28px_rgba(12,30,55,0.7)] space-y-4">
                <div aria-hidden="true" className="pointer-events-none absolute -right-14 -top-24 h-64 w-64 rounded-full bg-cyan-300/10 blur-3xl" />
                <div className="relative flex flex-wrap items-start justify-between gap-4 border-b border-white/15 pb-4">
                  <div className="flex-1 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="rounded-md bg-blue-50 border border-blue-100 px-2 py-0.5 font-mono font-bold text-blue-700">
                        {record.displayId}
                      </span>
                      <span className="rounded-md bg-slate-100 px-2.5 py-0.5 font-semibold text-slate-700">
                        {record.category}
                      </span>
                      <HistoryStatusBadge status={record.status} size="sm" />
                    </div>

                    <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
                      {record.question}
                    </h1>

                    <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-blue-100/80">
                      <span className="flex items-center gap-1.5">
                        <Clock size={13} className="text-cyan-200" /> {record.timestamp}
                      </span>
                      <span className="flex items-center gap-1.5">
                        <FileText size={13} className="text-cyan-200" /> {record.evidenceCount} Evidentiary Sources
                      </span>
                    </div>
                  </div>

                  {/* Actions Header Bar */}
                  <div className="relative flex flex-wrap items-center gap-2.5">
                    <button
                      onClick={() => setShowRerunModal(true)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-white/20"
                    >
                      <RotateCcw size={14} /> Re-run Analysis
                    </button>
                    <button
                      onClick={() => navigate(`/graph?queryId=${record.id}`)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-white/20"
                    >
                      <GitBranch size={14} /> View Knowledge Graph
                    </button>
                    <button
                      onClick={() => {
                        const el = document.getElementById('evidence-section');
                        el?.scrollIntoView({ behavior: 'smooth' });
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-white/20"
                    >
                      <FileText size={14} /> View Evidence
                    </button>
                    <button
                      onClick={() => historyApi.archiveAnalysis(record.id).then(() => navigate('/history'))}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-100"
                    >
                      <Archive size={14} /> Archive
                    </button>
                  </div>
                </div>
              </div>

              {/* 1. Recommendation Section */}
              <RecommendationCard recommendation={record.recommendation} />

              {/* 2. Decision Synthesis / Mediator */}
              <DecisionSynthesisCard synthesis={record.decisionSynthesis} />

              {/* 3. Specialist Agent Contributions (5 Agent Cards) */}
              {settings.analysis.showAgentFindings && (
                <SpecialistAgentCardsGrid
                  agents={record.agentFindings}
                  onOpenAgentModal={(agent) => setSelectedAgent(agent)}
                />
              )}

              {/* 4. Evidence Sources Section */}
              {settings.evidence.showSourceDocuments && (
                <div id="evidence-section">
                  <EvidenceSourcesList evidence={record.evidenceItems} />
                </div>
              )}

              {/* 5. Knowledge Graph Context Section */}
              {settings.analysis.showGraphContext && (
                <KnowledgeGraphContextView graphContext={record.graphContext} analysisId={record.id} />
              )}

              {/* 6. End-to-End Source Trace Tree */}
              {settings.evidence.showSourceTrace && (
                <SourceTraceTree traceNodes={record.sourceTrace} />
              )}

              {/* 7. Verification Status & Audit */}
              {settings.evidence.showVerificationStatus && (
                <VerificationStatusCard verification={record.verificationStatus} />
              )}

              {/* 8. Analysis Audit Timeline Record */}
              <AnalysisPipelineStatus pipeline={record.pipelineStatus} />
            </>
          )}
        </main>
      </div>

      {/* Specialist Agent Detail Popup Modal */}
      <AgentDetailModal
        agent={selectedAgent}
        onClose={() => setSelectedAgent(null)}
        analysisId={record?.id ?? ''}
      />

      {/* Re-run Confirmation Modal */}
      <RerunConfirmationModal
        analysisId={showRerunModal && record ? record.id : null}
        onClose={() => setShowRerunModal(false)}
      />
    </div>
  );
}
