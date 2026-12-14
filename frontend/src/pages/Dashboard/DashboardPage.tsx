import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, FileText, GitBranch, Plus, SearchCheck } from 'lucide-react';
import { AppHeader } from '../../components/layout/AppHeader';
import { Sidebar } from '../../components/layout/Sidebar';
import { DashboardHero } from '../../components/dashboard/DashboardHero';
import { MetricCard } from '../../components/dashboard/MetricCard';
import { RecentAnalyses } from '../../components/dashboard/RecentAnalyses';
import { KnowledgeBaseCard } from '../../components/dashboard/KnowledgeBaseCard';
import { SystemStatus } from '../../components/dashboard/SystemStatus';
import { RecentActivity } from '../../components/dashboard/RecentActivity';
import { FloodRiskOverview } from '../../components/dashboard/FloodRiskOverview';
import { useDashboard } from '../../hooks/useDashboard';
import { getRuntimeModeLabel } from '../../config/runtimeMode';
import { authService } from '../../services/auth';

export default function DashboardPage() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const { data, isLoading, error, reload } = useDashboard();
  const user = authService.getCurrentUser();
  if (!user) return null;

  const metricValues = data?.metrics;
  return (
    <div className="min-h-screen bg-[#f4f7fb] text-slate-900 lg:flex">
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader
          user={user}
          onMenuClick={() => setSidebarOpen(true)}
          activities={data?.recentActivity}
          systemStatus={data?.systemStatus}
          isLoading={isLoading}
          hasError={Boolean(error)}
        />
        <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-6 sm:px-7 sm:py-8 lg:px-10 lg:py-9">
          <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="flex items-center gap-2 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-500">
                <span className="h-2 w-2 rounded-full bg-cyan-500 ring-4 ring-cyan-100" />
                Project Oracle <span className="text-slate-300">/</span> Workspace <span className="ml-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-semibold normal-case tracking-normal text-blue-800">{getRuntimeModeLabel()}</span>
              </p>
              <h1 className="mt-3 text-3xl font-bold tracking-tight text-slate-950 sm:text-[34px]">Overview</h1>
              <p className="mt-1.5 text-sm text-slate-600">Your city&apos;s decision intelligence, at a glance.</p>
            </div>
            <button onClick={() => navigate('/ask')} className="inline-flex items-center gap-2 rounded-xl bg-blue-700 px-5 py-3 text-sm font-semibold text-white shadow-[0_8px_20px_rgba(29,78,216,0.2)] transition-all hover:-translate-y-0.5 hover:bg-blue-800 hover:shadow-[0_12px_24px_rgba(29,78,216,0.25)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"><Plus size={17} /> New Evidence Search</button>
          </div>
          {error && <div role="alert" className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900"><span>Unable to load dashboard data. {error}</span><button onClick={() => void reload()} className="font-semibold underline underline-offset-2">Try again</button></div>}
          <DashboardHero userName={user.name || 'Project Member'} />
          <section aria-label="Project summary metrics" className="mt-6 grid grid-cols-1 gap-4 min-[480px]:grid-cols-2 xl:grid-cols-4">
            <MetricCard title="Documents Persisted" value={metricValues?.documentsIndexed} icon={FileText} trendLabel={data?.coverageSummary ? `${data.coverageSummary.ingestedChunks} / ${data.coverageSummary.totalPdfChunks} PDF chunks ingested` : undefined} isLoading={isLoading} />
            <MetricCard title="Domain Entities" value={metricValues?.graphEntities} icon={GitBranch} trendLabel={data?.knowledgeBase?.totalNodes !== undefined ? `${data.knowledgeBase.totalNodes} total graph nodes` : undefined} isLoading={isLoading} />
            <MetricCard title="Evidence Records" value={metricValues?.evidenceSources} icon={SearchCheck} trendLabel={data?.knowledgeBase?.claimsCount !== undefined ? `Supporting ${data.knowledgeBase.claimsCount} claims` : undefined} isLoading={isLoading} />
            <MetricCard title="Recent Analyses" value={metricValues?.recentAnalyses} unavailableLabel="Multi-agent analyses frozen" icon={Activity} isLoading={isLoading} />
          </section>
          <div className="mt-7 grid grid-cols-1 items-stretch gap-5 xl:grid-cols-[minmax(0,2.1fr)_minmax(230px,0.95fr)_minmax(230px,0.95fr)]">
            <FloodRiskOverview data={data?.floodRisk} />
            <KnowledgeBaseCard data={data?.knowledgeBase} isLoading={isLoading} hasError={Boolean(error)} />
            <SystemStatus data={data?.systemStatus} isLoading={isLoading} />
          </div>
          <div className="mt-6 grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(0,1.7fr)_minmax(320px,0.9fr)]">
            <RecentAnalyses items={data?.recentAnalyses ?? []} isLoading={isLoading} hasError={Boolean(error)} analysesAvailable={data?.analysesAvailable ?? false} />
            <RecentActivity items={data?.recentActivity ?? []} isLoading={isLoading} hasError={Boolean(error)} />
          </div>
          <footer className="mt-9 border-t border-slate-200/80 py-5 text-center text-xs leading-relaxed text-slate-500">Project Oracle provides evidence-grounded recommendations to support human decision-makers; final decisions remain with authorized people.</footer>
        </main>
      </div>
    </div>
  );
}
