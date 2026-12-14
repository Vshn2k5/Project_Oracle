import React, { useState } from 'react';
import {
  Server,
  CheckCircle2,
  RefreshCw,
  Cpu,
  Database,
  GitBranch,
  ShieldCheck,
  Activity,
  Terminal,
  AlertTriangle,
} from 'lucide-react';
import type { OracleSystemStatus } from '../../types/settings';

interface SystemStatusSectionProps {
  status: OracleSystemStatus | null;
  loading: boolean;
  error?: string | null;
  onRefresh: () => Promise<void>;
}

export const SystemStatusSection: React.FC<SystemStatusSectionProps> = ({
  status,
  loading,
  error,
  onRefresh,
}) => {
  const [refreshing, setRefreshing] = useState(false);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  const getHealthBadge = (health?: string) => {
    if (health === 'operational') {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800 shadow-sm">
          <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-500" />
          Operational
        </span>
      );
    }
    if (health === 'degraded') {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800">
          <span className="h-2 w-2 rounded-full bg-amber-500" />
          Degraded
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-3 py-1 text-xs font-bold text-rose-800">
        <span className="h-2 w-2 rounded-full bg-rose-500" />
        Unavailable
      </span>
    );
  };

  const dbOnline = status?.knowledgeBase === 'operational';
  const apiOnline = status?.backend === 'operational';
  const embComponent = status?.components?.cpu_embeddings;
  const llmComponent = status?.components?.llm_inference;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 border-b border-slate-200/80 pb-4 sm:flex-row sm:items-center">
        <div>
          <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <Server className="h-5 w-5 text-blue-600" />
            System Architecture &amp; Infrastructure Diagnostics
          </h3>
          <p className="mt-1 text-xs text-slate-500">
            Live telemetry from <code className="rounded bg-slate-100 px-1 py-0.5">/api/v1/system/status</code> and AuraDB readiness probes.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleRefresh()}
          disabled={refreshing || loading}
          className="flex shrink-0 items-center gap-2 self-start rounded-xl border border-slate-300/80 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm transition-all hover:bg-slate-50 disabled:opacity-50 sm:self-auto"
        >
          <RefreshCw className={`h-3.5 w-3.5 text-slate-500 ${refreshing || loading ? 'animate-spin' : ''}`} />
          {refreshing ? 'Probing Backend...' : 'Re-test Subsystems'}
        </button>
      </div>

      {error && (
        <div role="alert" className="flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900">
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {/* Primary Status Overview */}
      <div className="space-y-6 rounded-2xl border border-slate-200/90 bg-white p-6 shadow-sm">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-2xl border border-slate-100 bg-slate-50/80 p-4">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">API Version</p>
            <p className="mt-1.5 text-xl font-extrabold text-slate-900">{status?.version || 'Unknown'}</p>
            <div className="mt-2 flex items-center gap-1.5 font-mono text-[11px] text-slate-500">
              <Terminal className="h-3 w-3 text-slate-400" />
              FastAPI Stage 8.1
            </div>
          </div>

          <div className="rounded-2xl border border-slate-100 bg-slate-50/80 p-4">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Database Target</p>
            <p className="mt-1.5 font-mono text-xl font-extrabold text-slate-900">
              {status?.databaseName || 'Unavailable'}
            </p>
            <div className="mt-2 flex items-center gap-1.5 text-[11px] text-slate-500">
              <Activity className={`h-3 w-3 ${dbOnline ? 'text-emerald-500' : 'text-rose-500'}`} />
              {status?.uriScheme ? `${status.uriScheme}:// AuraDB` : 'Connection unavailable'}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-100 bg-slate-50/80 p-4">
            <p className="text-[10px] font-bold uppercase tracking-widest text-slate-400">Global Health Status</p>
            <div className="mt-2">{getHealthBadge(status?.overallStatus)}</div>
            <p className="mt-2 text-[10px] text-slate-500">
              {status?.latencyMs !== undefined ? `Probe latency: ${status.latencyMs.toFixed(1)} ms` : 'Probe latency unavailable'}
            </p>
          </div>
        </div>

        {/* Subsystem Health Diagnostics */}
        <div className="border-t border-slate-100 pt-6">
          <h4 className="mb-4 text-xs font-extrabold uppercase tracking-widest text-slate-400">Core Service Stack Diagnostics</h4>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/30 p-4">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-100 text-blue-700">
                  <Cpu className="h-5 w-5" />
                </div>
                <span className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${apiOnline ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-rose-200 bg-rose-50 text-rose-700'}`}>
                  <CheckCircle2 className="h-3 w-3" />
                  {apiOnline ? 'Online' : 'Offline'}
                </span>
              </div>
              <div>
                <p className="text-xs font-bold text-slate-900">FastAPI GraphRAG Backend</p>
                <p className="mt-0.5 text-[11px] text-slate-500">Hybrid Retrieval &amp; Provenance API</p>
              </div>
            </div>

            <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/30 p-4">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-100 text-indigo-700">
                  <GitBranch className="h-5 w-5" />
                </div>
                <span className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${dbOnline ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-rose-200 bg-rose-50 text-rose-700'}`}>
                  <CheckCircle2 className="h-3 w-3" />
                  {dbOnline ? 'Connected' : 'Unavailable'}
                </span>
              </div>
              <div>
                <p className="text-xs font-bold text-slate-900">Neo4j AuraDB ({status?.databaseName || '—'})</p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  Entity catalog: {status?.entityCatalogSize ?? 0} nodes
                </p>
              </div>
            </div>

            <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-slate-50/30 p-4">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-100 text-cyan-700">
                  <Database className="h-5 w-5" />
                </div>
                <span className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${status?.embeddingReady ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-amber-200 bg-amber-50 text-amber-700'}`}>
                  <CheckCircle2 className="h-3 w-3" />
                  {status?.vectorIndexState || (status?.embeddingReady ? 'Ready' : 'Offline')}
                </span>
              </div>
              <div>
                <p className="text-xs font-bold text-slate-900">CPU Vector &amp; Full-Text Indexes</p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {embComponent?.details || 'all-MiniLM-L6-v2 (384-D, CPU)'}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Verified Runtime Specifications */}
        <div className="space-y-4 rounded-2xl border border-slate-900 bg-slate-950 p-6 text-slate-200 shadow-xl">
          <div className="flex flex-col justify-between gap-2 border-b border-slate-800 pb-3 sm:flex-row sm:items-center">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-cyan-400">
              <ShieldCheck className="h-4 w-4" />
              Verified Stage 8.1 Runtime Specifications
            </span>
            <span className="font-mono text-[11px] text-slate-400">
              Target DB: {status?.databaseName || 'Unavailable'}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-4 font-mono text-xs sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <p className="text-[10px] uppercase text-slate-400">Embedding Model</p>
              <p className="mt-1 font-semibold text-white">all-MiniLM-L6-v2 (384-D, CPU)</p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-slate-400">Vector &amp; Full-Text Index</p>
              <p className="mt-1 font-semibold text-white">
                {status?.vectorIndexState || 'Unavailable'} · fulltext={String(Boolean(status?.fulltextIndexPresent))}
              </p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-slate-400">Remote LLM Inference</p>
              <p className="mt-1 font-semibold text-amber-300">
                {llmComponent?.status || 'frozen_unavailable_not_required'}
              </p>
            </div>
            <div>
              <p className="text-[10px] uppercase text-slate-400">Deferred Endpoints</p>
              <p className="mt-1 font-semibold text-slate-300">
                {status?.futureEndpointsNotImplemented?.length ?? 2} agent routes pending
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
