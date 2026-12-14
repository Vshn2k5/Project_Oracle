import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { CircleAlert, GitBranch, RefreshCw, SlidersHorizontal } from 'lucide-react';
import { ReactFlowProvider, useReactFlow } from '@xyflow/react';

import { AppHeader } from '../components/layout/AppHeader';
import { Sidebar } from '../components/layout/Sidebar';
import { GraphStats } from '../components/graph/GraphStats';
import { GraphToolbar } from '../components/graph/GraphToolbar';
import { GraphFilters } from '../components/graph/GraphFilters';
import { EntityDetailsPanel } from '../components/graph/EntityDetailsPanel';
import { KnowledgeGraphCanvas } from '../components/graph/KnowledgeGraphCanvas';

import { useGraph } from '../hooks/useGraph';
import { useGraphSearch } from '../hooks/useGraphSearch';
import { useGraphEntity } from '../hooks/useGraphEntity';
import { authService } from '../services/auth';

/* ──────────────────────────────────────────────────────────────────────────────
 *  GraphPage — Knowledge Graph exploration page for Project Oracle.
 *
 *  Layout:
 *  ┌─────────────────────────────────────────────────────────────┐
 *  │  AppHeader                                                  │
 *  ├──────────┬──────────────────────────────────────┬───────────┤
 *  │ Filters  │  Toolbar                             │  Details  │
 *  │          │  ──────────────────────────────────── │  Panel    │
 *  │          │  Interactive Graph Canvas             │           │
 *  │          │                                       │           │
 *  └──────────┴──────────────────────────────────────┴───────────┘
 * ────────────────────────────────────────────────────────────────────────────── */

function GraphPageInner() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [searchParams] = useSearchParams();

  const user = authService.getCurrentUser();

  // ── Data hooks ──────────────────────────────────────────────────────────
  const { data, summary, isLoading, error, reload, loadNeighborhood } = useGraph();
  const { query, results: searchResults, isSearching, search, clear: clearSearch } = useGraphSearch();
  const {
    entityDetails, relationshipDetails,
    isLoading: detailsLoading, error: detailsError,
    loadEntity, loadRelationship, clearSelection: clearDetails,
  } = useGraphEntity();

  // ── State ───────────────────────────────────────────────────────────────
  const [selectedEntityId, setSelectedEntityId] = useState<string | null>(null);
  const [selectedRelId, setSelectedRelId] = useState<string | null>(null);
  const [hops, setHops] = useState(1);
  const [highlightedEntityIds] = useState<Set<string>>(new Set());

  // ── Filters ─────────────────────────────────────────────────────────────
  const allEntityTypes = useMemo(() => {
    if (!data) return new Set<string>();
    return new Set(data.entities.map((e) => e.type));
  }, [data]);

  const allRelTypes = useMemo(() => {
    if (!data) return new Set<string>();
    return new Set(data.relationships.map((r) => r.type));
  }, [data]);

  const [enabledEntityTypes, setEnabledEntityTypes] = useState<Set<string>>(new Set());
  const [enabledRelTypes, setEnabledRelTypes] = useState<Set<string>>(new Set());

  // Initialize filters when data loads
  useEffect(() => {
    if (data) {
      setEnabledEntityTypes(new Set(data.entities.map((e) => e.type)));
      setEnabledRelTypes(new Set(data.relationships.map((r) => r.type)));
    }
  }, [data]);

  // Handle entityId from URL params
  useEffect(() => {
    const entityId = searchParams.get('entityId');
    if (entityId && data) {
      handleSelectEntity(entityId);
    }
  }, [searchParams, data]); // eslint-disable-line react-hooks/exhaustive-deps

  // ── React Flow controls ─────────────────────────────────────────────────
  const reactFlow = useReactFlow();

  const zoomIn = useCallback(() => reactFlow.zoomIn({ duration: 200 }), [reactFlow]);
  const zoomOut = useCallback(() => reactFlow.zoomOut({ duration: 200 }), [reactFlow]);
  const fitView = useCallback(() => reactFlow.fitView({ padding: 0.15, duration: 300 }), [reactFlow]);
  const resetView = useCallback(() => {
    reload();
    setSelectedEntityId(null);
    setSelectedRelId(null);
    clearDetails();
    setDetailsOpen(false);
  }, [reload, clearDetails]);

  // ── Entity selection ────────────────────────────────────────────────────
  const handleSelectEntity = useCallback(
    (entityId: string) => {
      setSelectedEntityId(entityId);
      setSelectedRelId(null);
      setDetailsOpen(true);
      void loadEntity(entityId);
      // Load neighborhood at current depth
      void loadNeighborhood(entityId, hops);
    },
    [loadEntity, loadNeighborhood, hops],
  );

  const handleEdgeClick = useCallback(
    (relId: string) => {
      setSelectedRelId(relId);
      setSelectedEntityId(null);
      setDetailsOpen(true);
      void loadRelationship(relId, data);
    },
    [loadRelationship, data],
  );

  const handleClearSelection = useCallback(() => {
    setSelectedEntityId(null);
    setSelectedRelId(null);
    clearDetails();
    setDetailsOpen(false);
  }, [clearDetails]);

  const handleExpandNeighborhood = useCallback(() => {
    if (selectedEntityId) {
      void loadNeighborhood(selectedEntityId, hops);
    }
  }, [selectedEntityId, loadNeighborhood, hops]);

  const handleHopsChange = useCallback(
    (h: number) => {
      setHops(h);
      if (selectedEntityId) {
        void loadNeighborhood(selectedEntityId, h);
      }
    },
    [selectedEntityId, loadNeighborhood],
  );

  const handleSearchSelect = useCallback(
    (result: { id: string }) => {
      handleSelectEntity(result.id);
      clearSearch();
    },
    [handleSelectEntity, clearSearch],
  );

  // ── Filter handlers ─────────────────────────────────────────────────────
  const toggleEntityType = useCallback((type: string) => {
    setEnabledEntityTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });
  }, []);

  const toggleRelType = useCallback((type: string) => {
    setEnabledRelTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });
  }, []);

  // ── Render ──────────────────────────────────────────────────────────────
  if (!user) return null;

  const entities = data?.entities ?? [];
  const relationships = data?.relationships ?? [];

  return (
    <div className="min-h-screen bg-[#edf3f9] text-slate-900 lg:flex">
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader user={user} onMenuClick={() => setSidebarOpen(true)} section="Knowledge Graph" />

        <main className="flex min-h-0 flex-1 flex-col">
          {/* Page heading */}
          <div className="relative isolate overflow-hidden border-b border-white/10 bg-gradient-to-r from-[#0c1e37] via-[#12365b] to-[#104766] px-5 py-5 text-white shadow-[0_12px_30px_-18px_rgba(12,30,55,0.55)] sm:px-8">
            <div className="relative mx-auto max-w-[1800px]">
              <div className="mb-5 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="mb-2 flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-cyan-100">
                    <GitBranch size={13} aria-hidden="true" />
                    Evidence map
                  </div>
                  <div className="flex items-center gap-2 text-xs text-blue-100/70">
                    <span>Project Oracle</span>
                    <span className="text-white/40">/</span>
                    <span>Workspace</span>
                    <span className="text-white/40">/</span>
                    <span className="font-semibold text-white">Knowledge Graph</span>
                  </div>
                  <h1 className="text-3xl font-bold tracking-[-0.035em] text-white sm:text-4xl">
                    Knowledge Graph
                  </h1>
                  <p className="mt-2 max-w-2xl text-sm leading-6 text-blue-100/85 sm:text-[15px]">
                    Follow the links between places, infrastructure, policies, and the source documents behind them. Select a point on the map to see what it connects to.
                  </p>
                </div>
                <div className="flex items-center gap-2.5">
                  <button
                    onClick={() => setFiltersOpen(true)}
                    className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-white/20 lg:hidden"
                  >
                    <SlidersHorizontal size={14} /> Map filters
                  </button>
                  <button
                    onClick={() => void reload()}
                    disabled={isLoading}
                    className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-white/20 disabled:cursor-wait disabled:opacity-60"
                  >
                    <RefreshCw size={14} className={isLoading ? 'animate-spin' : ''} /> Refresh
                  </button>
                </div>
              </div>

              {/* Stat Cards Header */}
              <GraphStats summary={summary} isLoading={isLoading} />
            </div>
          </div>

          {/* Error Banner */}
          {error && (
            <div className="mx-5 mt-4 sm:mx-8">
              <div role="alert" className="flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900 shadow-sm">
                <span className="flex items-center gap-2 font-medium">
                  <CircleAlert size={15} className="text-rose-600" />
                  Unable to fetch knowledge graph data. {error}
                </span>
                <button onClick={() => void reload()} className="font-semibold text-rose-700 underline underline-offset-2 hover:text-rose-900">
                  Retry Loading
                </button>
              </div>
            </div>
          )}

          {/* Map workspace */}
          <div className="mx-auto flex min-h-0 w-full max-w-[1800px] flex-1 gap-5 p-5 sm:p-6 lg:p-8">
            {/* Left Filter Card — Desktop */}
            <div className="hidden w-72 shrink-0 lg:flex lg:flex-col">
              <div className="flex h-[calc(100vh-270px)] min-h-[580px] flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-[#fbfdff] shadow-[0_16px_36px_-16px_rgba(15,23,42,0.26),0_5px_14px_-8px_rgba(15,23,42,0.14)]">
                <GraphFilters
                  entities={entities}
                  relationships={relationships}
                  enabledEntityTypes={enabledEntityTypes}
                  enabledRelTypes={enabledRelTypes}
                  onToggleEntityType={toggleEntityType}
                  onToggleRelType={toggleRelType}
                  onSelectAllEntityTypes={() => setEnabledEntityTypes(new Set(allEntityTypes))}
                  onClearEntityTypes={() => setEnabledEntityTypes(new Set())}
                  onSelectAllRelTypes={() => setEnabledRelTypes(new Set(allRelTypes))}
                  onClearRelTypes={() => setEnabledRelTypes(new Set())}
                  open={true}
                  onClose={() => setFiltersOpen(false)}
                />
              </div>
            </div>

            {/* Mobile Filters Drawer */}
            <div className="lg:hidden">
              <GraphFilters
                entities={entities}
                relationships={relationships}
                enabledEntityTypes={enabledEntityTypes}
                enabledRelTypes={enabledRelTypes}
                onToggleEntityType={toggleEntityType}
                onToggleRelType={toggleRelType}
                onSelectAllEntityTypes={() => setEnabledEntityTypes(new Set(allEntityTypes))}
                onClearEntityTypes={() => setEnabledEntityTypes(new Set())}
                onSelectAllRelTypes={() => setEnabledRelTypes(new Set(allRelTypes))}
                onClearRelTypes={() => setEnabledRelTypes(new Set())}
                open={filtersOpen}
                onClose={() => setFiltersOpen(false)}
              />
            </div>

            {/* Center Graph Canvas Card */}
            <div className="flex min-w-0 flex-1 flex-col">
              <div className="flex h-[calc(100vh-270px)] min-h-[580px] flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-[#fbfdff] shadow-[0_16px_36px_-16px_rgba(15,23,42,0.26),0_5px_14px_-8px_rgba(15,23,42,0.14)]">
                {/* Canvas Top Controls Toolbar */}
                <div className="border-b border-blue-100 bg-[#f2f6fb] px-4 py-3">
                  <GraphToolbar
                    query={query}
                    searchResults={searchResults}
                    isSearching={isSearching}
                    onSearch={search}
                    onClearSearch={clearSearch}
                    onSelectSearchResult={handleSearchSelect}
                    hops={hops}
                    onHopsChange={handleHopsChange}
                    onZoomIn={zoomIn}
                    onZoomOut={zoomOut}
                    onFitView={fitView}
                    onReset={resetView}
                    onClearSelection={handleClearSelection}
                    selectedEntityId={selectedEntityId}
                    onExpandNeighborhood={handleExpandNeighborhood}
                  />
                </div>

                {/* Graph View Canvas Area */}
                <div className="relative min-h-0 flex-1 bg-gradient-to-br from-[#f7faff] via-[#f1f6fc] to-[#eaf2fa]">
                  {isLoading ? (
                    <div className="flex h-full items-center justify-center">
                      <div className="flex flex-col items-center gap-3">
                        <div className="h-9 w-9 animate-spin rounded-full border-3 border-slate-200 border-t-blue-600" />
                        <p className="text-xs font-medium text-slate-600">Loading map data…</p>
                      </div>
                    </div>
                  ) : entities.length === 0 ? (
                    <div className="flex h-full flex-col items-center justify-center p-8 text-center">
                      <span className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
                        <GitBranch size={24} />
                      </span>
                      <p className="text-base font-bold tracking-tight text-slate-900">Nothing to map yet</p>
                      <p className="mt-1 max-w-sm text-[13px] leading-5 text-slate-600">
                        When documents are processed, the places, projects, and policies they mention will appear here, along with their connections.
                      </p>
                    </div>
                  ) : (
                    <KnowledgeGraphCanvas
                      entities={entities}
                      relationships={relationships}
                      selectedEntityId={selectedEntityId}
                      selectedRelId={selectedRelId}
                      highlightedEntityIds={highlightedEntityIds}
                      onNodeClick={handleSelectEntity}
                      onEdgeClick={handleEdgeClick}
                      enabledEntityTypes={enabledEntityTypes}
                      enabledRelTypes={enabledRelTypes}
                    />
                  )}
                </div>
              </div>
            </div>

            {/* Right Details Inspector Card — Desktop */}
            <div className="hidden w-80 shrink-0 lg:flex lg:flex-col lg:w-96">
              <div className="flex h-[calc(100vh-270px)] min-h-[580px] flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-[#fbfdff] shadow-[0_16px_36px_-16px_rgba(15,23,42,0.26),0_5px_14px_-8px_rgba(15,23,42,0.14)]">
                <EntityDetailsPanel
                  entityDetails={entityDetails}
                  relationshipDetails={relationshipDetails}
                  isLoading={detailsLoading}
                  error={detailsError}
                  onClose={handleClearSelection}
                  onSelectEntity={handleSelectEntity}
                  open={true}
                />
              </div>
            </div>

            {/* Mobile Details Drawer */}
            <div className="lg:hidden">
              <EntityDetailsPanel
                entityDetails={entityDetails}
                relationshipDetails={relationshipDetails}
                isLoading={detailsLoading}
                error={detailsError}
                onClose={() => { handleClearSelection(); setDetailsOpen(false); }}
                onSelectEntity={handleSelectEntity}
                open={detailsOpen}
              />
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}

/* ──────────────────────────────────────────────────────────────────────────────
 *  Wrap in ReactFlowProvider so the inner component can use useReactFlow().
 * ────────────────────────────────────────────────────────────────────────────── */
export default function GraphPage() {
  return (
    <ReactFlowProvider>
      <GraphPageInner />
    </ReactFlowProvider>
  );
}
