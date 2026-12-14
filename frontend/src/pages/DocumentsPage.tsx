import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CircleAlert, Info, RefreshCw } from 'lucide-react';
import { AppHeader } from '../components/layout/AppHeader';
import { Sidebar } from '../components/layout/Sidebar';
import { DocumentStatsHeader } from '../components/documents/DocumentStatsHeader';
import { DocumentFilters } from '../components/documents/DocumentFilters';
import { DocumentTable } from '../components/documents/DocumentTable';
import { DocumentInspector } from '../components/documents/DocumentInspector';
import { DocumentUploadModal } from '../components/documents/DocumentUploadModal';
import { DocumentEditModal } from '../components/documents/DocumentEditModal';
import { DocumentDeleteModal } from '../components/documents/DocumentDeleteModal';
import { DocumentProcessingModal } from '../components/documents/DocumentProcessingModal';
import { DocumentReplaceModal } from '../components/documents/DocumentReplaceModal';
import { authService } from '../services/auth';
import { documentsApi } from '../services/api/documentsApi';
import type {
  DocumentChunk,
  DocumentEntity,
  DocumentMetadataUpdate,
  OracleDocument,
} from '../types/documents';

export default function DocumentsPage() {
  const navigate = useNavigate();
  const user = authService.getCurrentUser();
  const isMockData = documentsApi.isMockDataEnabled();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [documents, setDocuments] = useState<OracleDocument[]>([]);
  const [isLoadingDocs, setIsLoadingDocs] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string>('');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [selectedDetail, setSelectedDetail] = useState<OracleDocument | null>(null);
  const [selectedChunks, setSelectedChunks] = useState<DocumentChunk[]>([]);
  const [selectedEntities, setSelectedEntities] = useState<DocumentEntity[]>([]);
  const [isLoadingContext, setIsLoadingContext] = useState(false);

  // Filters State
  const [search, setSearch] = useState('');
  const [documentType, setDocumentType] = useState('All Types');
  const [source, setSource] = useState('All Sources');
  const [status, setStatus] = useState('All Status');

  // Modals
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [editingDoc, setEditingDoc] = useState<OracleDocument | null>(null);
  const [deletingDoc, setDeletingDoc] = useState<OracleDocument | null>(null);
  const [detailsDoc, setDetailsDoc] = useState<OracleDocument | null>(null);
  const [replacingDoc, setReplacingDoc] = useState<OracleDocument | null>(null);

  const [isDeleting, setIsDeleting] = useState(false);
  const [isRetryingId, setIsRetryingId] = useState<string | null>(null);
  const [isReplacing, setIsReplacing] = useState(false);

  const loadDocuments = useCallback(async (signal?: AbortSignal) => {
    setIsLoadingDocs(true);
    setLoadError(null);
    try {
      const response = await documentsApi.list(signal);
      if (signal?.aborted) return;
      setDocuments(response.documents);
      if (response.documents.length > 0) {
        setSelectedId((prev) => prev || response.documents[0].id);
        setSelectedIds((prev) => (prev.length ? prev : [response.documents[0].id]));
      }
    } catch (cause) {
      if (!signal?.aborted) {
        setLoadError(cause instanceof Error ? cause.message : 'Unable to load documents.');
      }
    } finally {
      if (!signal?.aborted) setIsLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadDocuments(controller.signal);
    return () => controller.abort();
  }, [loadDocuments]);

  // Filtered documents
  const filteredDocuments = useMemo(() => {
    return documents.filter((doc) => {
      const query = search.trim().toLowerCase();
      const matchesSearch =
        !query ||
        [doc.id, doc.title, doc.type, doc.source, doc.fileName ?? '', String(doc.year ?? '')].some((val) =>
          val.toLowerCase().includes(query)
        );

      const matchesType = documentType === 'All Types' || doc.type === documentType;
      const matchesSource = source === 'All Sources' || doc.source === source;

      let matchesStatus = true;
      if (status === 'Processed') matchesStatus = doc.status === 'indexed' || doc.status === 'verified';
      else if (status === 'Partially Processed') matchesStatus = doc.status === 'partially_processed';
      else if (status === 'Processing') matchesStatus = doc.status === 'processing';
      else if (status === 'Failed') matchesStatus = doc.status === 'failed';

      return matchesSearch && matchesType && matchesSource && matchesStatus;
    });
  }, [documents, search, documentType, source, status]);

  const baseSelected =
    filteredDocuments.find((d) => d.id === selectedId) ?? filteredDocuments[0] ?? documents[0] ?? null;

  useEffect(() => {
    if (!baseSelected) {
      setSelectedDetail(null);
      setSelectedChunks([]);
      setSelectedEntities([]);
      return;
    }
    const controller = new AbortController();
    setIsLoadingContext(true);
    Promise.all([
      documentsApi.get(baseSelected.id, controller.signal),
      documentsApi.getFullChunksBundle(baseSelected.id, controller.signal),
    ])
      .then(([detail, bundle]) => {
        if (controller.signal.aborted) return;
        setSelectedDetail(detail);
        setSelectedChunks(bundle.chunks.chunks);
        setSelectedEntities(bundle.entities.entities);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setSelectedDetail(baseSelected);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoadingContext(false);
      });
    return () => controller.abort();
  }, [baseSelected]);

  const selectedDocument =
    selectedDetail && baseSelected && selectedDetail.id === baseSelected.id ? selectedDetail : baseSelected;

  if (!user) return null;

  const handleResetFilters = () => {
    setSearch('');
    setDocumentType('All Types');
    setSource('All Sources');
    setStatus('All Status');
  };

  const handleToggleSelectId = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleToggleSelectAll = () => {
    if (selectedIds.length === filteredDocuments.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(filteredDocuments.map((d) => d.id));
    }
  };

  const handleUpload = async (file: File, metadata: Partial<OracleDocument>) => {
    const created = await documentsApi.upload(file, metadata);
    setDocuments((prev) => [created, ...prev]);
    setSelectedId(created.id);
    setSelectedIds([created.id]);
    return created;
  };

  const handleSaveMetadata = async (id: string, metadata: DocumentMetadataUpdate) => {
    const updated = await documentsApi.update(id, metadata);
    setDocuments((prev) => prev.map((d) => (d.id === id ? updated : d)));
  };

  const handleDeleteConfirm = async () => {
    if (!deletingDoc) return;
    setIsDeleting(true);
    try {
      await documentsApi.delete(deletingDoc.id);
      const remaining = documents.filter((d) => d.id !== deletingDoc.id);
      setDocuments(remaining);
      setSelectedIds((prev) => prev.filter((id) => id !== deletingDoc.id));
      if (selectedId === deletingDoc.id) {
        setSelectedId(remaining[0]?.id);
      }
      setDeletingDoc(null);
    } finally {
      setIsDeleting(false);
    }
  };

  const handleRetry = async (doc: OracleDocument) => {
    setIsRetryingId(doc.id);
    try {
      const updated = await documentsApi.retry(doc.id);
      setDocuments((prev) => prev.map((d) => (d.id === doc.id ? updated : d)));
      if (detailsDoc?.id === doc.id) setDetailsDoc(null);
    } finally {
      setIsRetryingId(null);
    }
  };

  const handleReplaceConfirm = async (doc: OracleDocument, file: File) => {
    setIsReplacing(true);
    try {
      const updated = await documentsApi.replace(doc.id, file);
      setDocuments((prev) => prev.map((d) => (d.id === doc.id ? updated : d)));
      setReplacingDoc(null);
      if (detailsDoc?.id === doc.id) setDetailsDoc(null);
    } finally {
      setIsReplacing(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#f3f6fa] text-slate-900 lg:flex">
      {/* Sidebar Navigation */}
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      {/* Main Container */}
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader
          user={user}
          onMenuClick={() => setSidebarOpen(true)}
          section="Documents"
        />

        <main className="mx-auto w-full max-w-[1720px] flex-1 px-4 py-5 sm:px-6 sm:py-6 lg:px-8">
          {/* Header Title & Subtitle matching reference */}
          <div className="relative isolate mb-5 overflow-hidden rounded-2xl border border-white/20 bg-gradient-to-br from-[#0c1e37] via-[#12365b] to-[#0c5270] p-6 text-white shadow-[0_18px_36px_-12px_rgba(12,30,55,0.5),0_6px_14px_-6px_rgba(12,30,55,0.22)]">
            <div aria-hidden="true" className="pointer-events-none absolute -right-12 -top-20 h-56 w-56 rounded-full bg-cyan-300/10 blur-3xl" />
            <div className="relative z-10">
              <p className="mb-2 inline-flex items-center rounded-full border border-cyan-100/20 bg-white/[0.08] px-3 py-1.5 text-[10px] font-bold uppercase tracking-[0.16em] text-cyan-100">
                Oracle knowledge library
              </p>
              <h1 className="text-3xl font-bold tracking-[-0.035em] text-white sm:text-4xl">
                Documents
              </h1>
              <p className="mt-2 max-w-2xl text-sm leading-6 text-blue-100/85 sm:text-[15px]">
                Explore the source material, evidence, and processing status behind Oracle&apos;s decision support.
              </p>
            </div>
          </div>

          {/* Top 4 Summary Cards + Upload Button */}
          {!isMockData && (
            <div className="mb-4 flex items-center gap-2.5 rounded-xl border border-blue-200 bg-blue-50/90 px-4 py-2.5 text-xs text-blue-950">
              <Info size={15} className="shrink-0 text-blue-700" />
              <span>
                <strong>Local Read-Only Knowledge Library:</strong> Displaying real documents persisted in Neo4j AuraDB. Upload, edit, replace, retry, and deletion require authenticated ingestion endpoints not enabled in Stage 8.1.
              </span>
            </div>
          )}

          {loadError && (
            <div role="alert" className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-900">
              <span className="flex items-center gap-2 font-medium"><CircleAlert size={15} /> {loadError}</span>
              <button type="button" onClick={() => void loadDocuments()} className="inline-flex items-center gap-1 font-semibold underline"><RefreshCw size={12} /> Retry</button>
            </div>
          )}

          <div className="mb-5">
            <DocumentStatsHeader
              documents={documents}
              onUploadClick={() => setUploadModalOpen(true)}
              uploadDisabled={!isMockData}
              uploadDisabledReason="Upload is disabled in read-only Stage 8.1 mode."
            />
          </div>

          {/* Search & Filters */}
          <div className="mb-5">
            <DocumentFilters
              documents={documents}
              search={search}
              onSearchChange={setSearch}
              documentType={documentType}
              onDocumentTypeChange={setDocumentType}
              source={source}
              onSourceChange={setSource}
              status={status}
              onStatusChange={setStatus}
              onReset={handleResetFilters}
            />
          </div>

          {/* 2-Column Split: Table on the Left, Preview & Info on the Right (Equal Height Stretch) */}
          <div className="grid grid-cols-1 items-stretch gap-5 xl:grid-cols-[minmax(0,1.18fr)_minmax(420px,0.82fr)]">
            {/* Left: Document Table */}
            <div className="min-w-0 h-full flex flex-col">
              <DocumentTable
                documents={filteredDocuments}
                selectedId={selectedDocument?.id}
                selectedIds={selectedIds}
                onToggleSelectId={handleToggleSelectId}
                onToggleSelectAll={handleToggleSelectAll}
                onSelect={(doc) => {
                  setSelectedId(doc.id);
                  setSelectedIds([doc.id]);
                }}
                onEdit={(doc) => setEditingDoc(doc)}
                onDelete={(doc) => setDeletingDoc(doc)}
                onRetry={handleRetry}
                onReplace={(doc) => setReplacingDoc(doc)}
                onViewDetails={(doc) => setDetailsDoc(doc)}
              />
            </div>

            {/* Right: Document Preview & Info Panel */}
            <div className="min-w-0 h-full flex flex-col">
              <DocumentInspector
                document={selectedDocument}
                chunks={selectedChunks}
                entities={selectedEntities}
                isLoadingContext={isLoadingContext || isLoadingDocs}
                onClose={() => setSelectedId('')}
                onEdit={(doc) => setEditingDoc(doc)}
                onOpenFullScreen={(doc) => navigate(`/documents/${encodeURIComponent(doc.id)}`)}
                onRetry={handleRetry}
                onReplace={(doc) => setReplacingDoc(doc)}
                onViewDetails={(doc) => setDetailsDoc(doc)}
              />
            </div>
          </div>
        </main>
      </div>

      {/* Modals */}
      <DocumentUploadModal
        isOpen={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        onUpload={handleUpload}
      />

      <DocumentEditModal
        document={editingDoc}
        isOpen={Boolean(editingDoc)}
        onClose={() => setEditingDoc(null)}
        onSave={handleSaveMetadata}
      />

      <DocumentDeleteModal
        document={deletingDoc}
        isOpen={Boolean(deletingDoc)}
        isDeleting={isDeleting}
        onClose={() => setDeletingDoc(null)}
        onConfirm={handleDeleteConfirm}
      />

      <DocumentProcessingModal
        document={detailsDoc}
        isOpen={Boolean(detailsDoc)}
        isRetrying={Boolean(detailsDoc && isRetryingId === detailsDoc.id)}
        onClose={() => setDetailsDoc(null)}
        onRetry={handleRetry}
        onReplace={(doc) => {
          setDetailsDoc(null);
          setReplacingDoc(doc);
        }}
      />

      <DocumentReplaceModal
        document={replacingDoc}
        isOpen={Boolean(replacingDoc)}
        isReplacing={isReplacing}
        onClose={() => setReplacingDoc(null)}
        onReplaceConfirm={handleReplaceConfirm}
      />
    </div>
  );
}
