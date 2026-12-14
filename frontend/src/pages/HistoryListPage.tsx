import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Info, Plus, RefreshCw, Sparkles } from 'lucide-react';
import { AppHeader } from '../components/layout/AppHeader';
import { Sidebar } from '../components/layout/Sidebar';
import { HistoryStatsCards } from '../components/history/HistoryStatsCards';
import { HistoryFiltersToolbar } from '../components/history/HistoryFiltersToolbar';
import { HistoryTable } from '../components/history/HistoryTable';
import { RerunConfirmationModal } from '../components/history/RerunConfirmationModal';
import { authService } from '../services/auth';
import { historyApi } from '../services/api/historyApi';
import type { AnalysisItemSummary, AnalysisSummaryStats } from '../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  HistoryListPage — main decision-analysis archive list page.
 *  Route: /history
 * ────────────────────────────────────────────────────────────────────────────── */

export default function HistoryListPage() {
  const navigate = useNavigate();
  const user = authService.getCurrentUser();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [items, setItems] = useState<AnalysisItemSummary[]>([]);
  const [stats, setStats] = useState<AnalysisSummaryStats | null>(null);

  // Filters State
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('All');
  const [category, setCategory] = useState('All');
  const [dateRange, setDateRange] = useState('All Time');

  // Modal State
  const [rerunModalId, setRerunModalId] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [listRes, statsRes] = await Promise.all([
        historyApi.getHistoryList({ search, status, category, dateRange }),
        historyApi.getSummaryStats(),
      ]);
      setItems(listRes.items);
      setStats(statsRes);
    } catch {
      setItems([]);
    } finally {
      setIsLoading(false);
    }
  }, [search, status, category, dateRange]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (!user) return null;

  const handleClearFilters = () => {
    setSearch('');
    setStatus('All');
    setCategory('All');
    setDateRange('All Time');
  };

  const handleArchive = async (id: string) => {
    await historyApi.archiveAnalysis(id);
    void loadData();
  };

  return (
    <div className="min-h-screen bg-[#edf3f9] text-slate-900 lg:flex">
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader user={user} onMenuClick={() => setSidebarOpen(true)} section="Analysis History" />

        <main className="flex-1 p-5 sm:p-6 lg:p-8 max-w-[1800px] mx-auto w-full space-y-6">
          {/* Oracle archive header */}
          <div className="relative isolate flex flex-wrap items-center justify-between gap-4 overflow-hidden rounded-2xl border border-white/15 bg-gradient-to-br from-[#0c1e37] via-[#12365b] to-[#0c5270] p-6 text-white shadow-[0_20px_50px_-28px_rgba(12,30,55,0.7)]">
            <div aria-hidden="true" className="pointer-events-none absolute -right-14 -top-24 h-64 w-64 rounded-full bg-cyan-300/10 blur-3xl" />
            <div aria-hidden="true" className="pointer-events-none absolute -bottom-28 left-1/3 h-52 w-52 rounded-full bg-blue-300/10 blur-3xl" />
            <div className="relative">
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-cyan-100/20 bg-white/[0.08] px-3 py-1.5 text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-100">
                <Sparkles size={13} aria-hidden="true" />
                Oracle intelligence archive
              </div>
              <div className="flex items-center gap-2 text-xs text-blue-100/75">
                <span>Project Oracle</span>
                <span className="text-white/40">/</span>
                <span>Workspace</span>
                <span className="text-white/40">/</span>
                <span className="font-semibold text-white">Analysis History</span>
              </div>
              <h1 className="mt-2 text-3xl font-bold tracking-[-0.035em] text-white sm:text-4xl">
                Analysis History
              </h1>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-blue-100/85 sm:text-[15px]">
                Revisit the questions, specialist perspectives, evidence, and recommendations behind past Oracle analyses.
              </p>
              <div className="mt-4 flex flex-wrap items-center gap-2 text-[10px] font-semibold text-blue-50/90">
                <span className="rounded-full border border-white/15 bg-white/[0.07] px-2.5 py-1">Specialist perspectives</span>
                <span aria-hidden="true" className="text-cyan-200">→</span>
                <span className="rounded-full border border-white/15 bg-white/[0.07] px-2.5 py-1">Evidence trail</span>
                <span aria-hidden="true" className="text-cyan-200">→</span>
                <span className="rounded-full border border-white/15 bg-white/[0.07] px-2.5 py-1">Recommendation</span>
              </div>
            </div>

            <div className="relative flex items-center gap-3">
              <button
                onClick={() => void loadData()}
                disabled={isLoading}
                className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-white/20 disabled:opacity-50"
              >
                <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} /> Refresh Archive
              </button>

              <button
                onClick={() => navigate('/ask')}
                className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white px-4 py-2 text-xs font-semibold text-[#12365b] shadow-sm transition hover:bg-blue-50"
              >
                <Plus size={15} /> New Analysis
              </button>
            </div>
          </div>

          {!historyApi.isPreviewData() && (
            <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950 shadow-sm">
              <Info size={16} className="mt-0.5 shrink-0 text-amber-700" />
              <p>
                <strong>Live Read-Only Mode:</strong> Persistent multi-agent decision analysis history is not implemented in Stage 8.1 while remote Qwen/vLLM inference is frozen. Use <strong>Ask Oracle → Hybrid Evidence Search</strong> for live AuraDB retrieval.
              </p>
            </div>
          )}

          <section aria-labelledby="history-stats-heading">
            <div className="mb-3 flex items-end justify-between gap-3">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-blue-800">Archive overview</p>
                <h2 id="history-stats-heading" className="mt-1 text-lg font-bold tracking-tight text-slate-900">A clearer view of past decisions</h2>
              </div>
            </div>
          <HistoryStatsCards stats={stats} isLoading={isLoading} />
          </section>

          <section aria-labelledby="history-results-heading" className="space-y-3">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-blue-800">Explore the archive</p>
                <h2 id="history-results-heading" className="mt-1 text-lg font-bold tracking-tight text-slate-900">Analysis records</h2>
              </div>
            </div>
          <HistoryFiltersToolbar
            search={search}
            status={status}
            category={category}
            dateRange={dateRange}
            onSearchChange={setSearch}
            onStatusChange={setStatus}
            onCategoryChange={setCategory}
            onDateRangeChange={setDateRange}
            onClearFilters={handleClearFilters}
          />

          {/* Main Analysis Table / List */}
          <HistoryTable
            items={items}
            isLoading={isLoading}
            onRerun={(id) => setRerunModalId(id)}
            onArchive={(id) => void handleArchive(id)}
          />
          </section>
        </main>
      </div>

      {/* Re-run Confirmation Modal */}
      <RerunConfirmationModal
        analysisId={rerunModalId}
        onClose={() => setRerunModalId(null)}
      />
    </div>
  );
}
