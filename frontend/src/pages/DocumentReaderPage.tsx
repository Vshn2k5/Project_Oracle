import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, ChevronLeft, ChevronRight, Download, ExternalLink, FileText, Maximize2, Minus, Plus, Search, PanelRightClose, PanelRightOpen } from 'lucide-react';
import { AppHeader } from '../components/layout/AppHeader';
import { Sidebar } from '../components/layout/Sidebar';
import { DocumentStatusBadge } from '../components/documents/DocumentTable';
import { DocumentContextPanel, type DocumentContextTab } from '../components/documents/DocumentContextPanel';
import { authService } from '../services/auth';
import { documentsApi } from '../services/api/documentsApi';
import type { DocumentAnalysisUsage, DocumentEntity, DocumentPageContent, DocumentRelationship, DocumentTrace, OracleDocument } from '../types/documents';

function highlightMatches(text: string, query: string): ReactNode {
  if (!query.trim()) return text;
  const escapedQuery = query.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return text.split(new RegExp(`(${escapedQuery})`, 'ig')).map((part, index) => part.toLowerCase() === query.trim().toLowerCase()
    ? <mark key={`${index}-${part}`} className="rounded bg-yellow-200 px-0.5 text-slate-950">{part}</mark>
    : part);
}

export default function DocumentReaderPage() {
  const { documentId } = useParams<{ documentId: string }>();
  const [searchParams] = useSearchParams();
  const initialPageParam = Number(searchParams.get('page'));
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [documentResult, setDocumentResult] = useState<{ id: string; document?: OracleDocument; error?: string } | null>(null);
  const [page, setPage] = useState(Number.isFinite(initialPageParam) && initialPageParam >= 1 ? initialPageParam : 1);
  const [indexedPages, setIndexedPages] = useState<number[]>([]);
  const [pageResult, setPageResult] = useState<{ key: string; content?: DocumentPageContent; error?: string } | null>(null);
  const [zoom, setZoom] = useState(100);
  const [showContext, setShowContext] = useState(false);
  const [activeTab, setActiveTab] = useState<DocumentContextTab>('content');
  const [contextLoading, setContextLoading] = useState(false);
  const [contextError, setContextError] = useState<string | null>(null);
  const [contextLoaded, setContextLoaded] = useState(false);
  const [extractedPages, setExtractedPages] = useState<DocumentPageContent[]>([]);
  const [entities, setEntities] = useState<DocumentEntity[]>([]);
  const [relationships, setRelationships] = useState<DocumentRelationship[]>([]);
  const [analyses, setAnalyses] = useState<DocumentAnalysisUsage[]>([]);
  const [trace, setTrace] = useState<DocumentTrace>();
  const [documentSearch, setDocumentSearch] = useState('');
  const [searchMessage, setSearchMessage] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const user = authService.getCurrentUser();
  const document = documentResult && documentResult.id === documentId ? documentResult.document ?? null : null;
  const isLoading = Boolean(documentId && documentResult?.id !== documentId);
  const error = documentResult && documentResult.id === documentId ? documentResult.error ?? null : null;
  const pageKey = `${documentId ?? ''}:${page}`;
  const pageContent = pageResult?.key === pageKey ? pageResult.content ?? null : null;
  const pageLoading = Boolean(document && pageResult?.key !== pageKey);
  const pageError = pageResult?.key === pageKey ? pageResult.error ?? null : null;

  useEffect(() => {
    if (!documentId) return;
    const controller = new AbortController();
    Promise.all([
      documentsApi.get(documentId, controller.signal),
      documentsApi.getFullChunksBundle(documentId, controller.signal).catch(() => null),
    ])
      .then(([item, bundle]) => {
        if (controller.signal.aborted) return;
        if (bundle) {
          const available = bundle.pages.map((p) => p.page).sort((a, b) => a - b);
          setIndexedPages(available);
          setExtractedPages(bundle.pages);
          setEntities(bundle.entities.entities);
          setRelationships(bundle.relationships.relationships);
          setTrace(bundle.trace.trace);
          setContextLoaded(true);
          const initialPg =
            available.length > 0 && !(Number.isFinite(initialPageParam) && available.includes(initialPageParam))
              ? available[0]
              : Number.isFinite(initialPageParam) && initialPageParam >= 1
                ? initialPageParam
                : 1;
          setPage(initialPg);
          const matchedPage = bundle.pages.find((p) => p.page === initialPg);
          setPageResult({ key: `${documentId}:${initialPg}`, content: matchedPage });
        }
        setDocumentResult({ id: documentId, document: item });
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setDocumentResult({ id: documentId, error: cause instanceof Error ? cause.message : 'Unable to load this document.' });
        }
      });
    return () => controller.abort();
  }, [documentId, initialPageParam]);

  useEffect(() => {
    if (!documentId || !document) return;
    if (contextLoaded) {
      const matched = extractedPages.find((p) => p.page === page);
      setPageResult({ key: pageKey, content: matched });
      return;
    }
    let active = true;
    documentsApi.getPage(documentId, page)
      .then((content) => { if (active) setPageResult({ key: pageKey, content }); })
      .catch((cause: unknown) => { if (active) setPageResult({ key: pageKey, error: cause instanceof Error ? cause.message : 'Unable to load this page.' }); });
    return () => { active = false; };
  }, [documentId, document, page, pageKey, contextLoaded, extractedPages]);

  const loadContext = useCallback(async () => {
    if (!documentId || contextLoading) return;
    setContextLoading(true);
    setContextError(null);
    try {
      const [content, entityResponse, relationshipResponse, analysisResponse, traceResponse] = await Promise.all([
        documentsApi.getContent(documentId),
        documentsApi.getEntities(documentId),
        documentsApi.getRelationships(documentId),
        documentsApi.getAnalyses(documentId),
        documentsApi.getTrace(documentId),
      ]);
      setExtractedPages(content.pages);
      setEntities(entityResponse.entities);
      setRelationships(relationshipResponse.relationships);
      setAnalyses(analysisResponse.analyses);
      setTrace(traceResponse.trace);
      setContextLoaded(true);
    } catch (cause) {
      setContextError(cause instanceof Error ? cause.message : 'Unable to load document extraction and provenance.');
    } finally {
      setContextLoading(false);
    }
  }, [documentId, contextLoading]);

  const openContext = () => {
    setShowContext((current) => !current);
    if (!contextLoaded && !contextLoading) void loadContext();
  };

  const changeContextTab = (tab: DocumentContextTab) => {
    setActiveTab(tab);
    if (!contextLoaded && !contextLoading) void loadContext();
  };

  const jumpToPage = (target: number) => {
    if (!document) return;
    const maxPage = document.pages ?? (indexedPages.length ? Math.max(...indexedPages) : 1);
    const nextPage = Math.min(maxPage, Math.max(1, target));
    setPage(nextPage);
    setSearchMessage(null);
  };

  const runDocumentSearch = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const query = documentSearch.trim().toLowerCase();
    if (!query || !documentId) return;
    setSearchMessage(null);
    try {
      const response = await documentsApi.getContent(documentId);
      const matches = response.pages.filter((item) => item.text.toLowerCase().includes(query));
      if (!matches.length) {
        setSearchMessage('No matches were found in the extracted document text.');
        return;
      }
      setExtractedPages(response.pages);
      jumpToPage(matches[0].page);
      setSearchMessage(`${matches.length} matching page${matches.length === 1 ? '' : 's'} found. Open Extracted Content to review the matching text.`);
    } catch (cause) {
      setSearchMessage(cause instanceof Error ? cause.message : 'Document search is unavailable.');
    }
  };

  const handleDownload = async () => {
    if (!document) return;
    setDownloadError(null);
    try {
      const blob = await documentsApi.download(document.id);
      const url = URL.createObjectURL(blob);
      const link = window.document.createElement('a');
      link.href = url;
      link.download = document.fileName ?? `${document.id}.pdf`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (cause) {
      setDownloadError(cause instanceof Error ? cause.message : 'The original file could not be downloaded.');
    }
  };

  const pageText = pageContent?.text ?? '';
  const searchOccurrences = useMemo(() => {
    const query = documentSearch.trim();
    if (!query || !pageText) return 0;
    return pageText.toLowerCase().split(query.toLowerCase()).length - 1;
  }, [pageText, documentSearch]);

  const maxDisplayPages = document?.pages ?? (indexedPages.length ? Math.max(...indexedPages) : 1);
  if (!user) return null;

  return (
    <div className="min-h-screen bg-[#f4f7fb] text-slate-900 lg:flex">
      <Sidebar user={user} open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <AppHeader user={user} onMenuClick={() => setSidebarOpen(true)} section="Documents" />
        <main className="flex min-h-0 flex-1 flex-col px-3 py-4 sm:px-6 sm:py-6 lg:px-8">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <Link to="/documents" className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-800 hover:text-blue-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"><ArrowLeft size={14} /> Back to documents</Link>
              {isLoading ? <h1 className="mt-2 text-xl font-bold text-slate-900">Loading document…</h1> : document && <><h1 className="mt-2 truncate text-xl font-bold tracking-tight text-slate-950 sm:text-2xl">{document.title}</h1><p className="mt-1 text-sm text-slate-700">{[document.type, document.source, document.year, document.pages !== null ? `${document.pages} pages` : undefined, `${document.chunksCount ?? indexedPages.length} indexed chunks`].filter(Boolean).join(' · ')}</p></>}
            </div>
            {document && <div className="flex flex-wrap items-center gap-2">
              <DocumentStatusBadge status={document.status} />
              <button
                type="button"
                disabled={Boolean(document.isLiveBackend)}
                title={document.isLiveBackend ? 'Original PDF download is disabled in read-only Stage 8.1 mode.' : 'Download document'}
                onClick={() => void handleDownload()}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Download size={14} /> {document.isLiveBackend ? 'Download disabled (Read-Only)' : 'Download'}
              </button>
              {document.fileUrl && <a href={document.fileUrl} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-blue-50"><ExternalLink size={14} /> Open original</a>}
            </div>}
          </div>

          {!documentsApi.isMockDataEnabled() && document?.coveragePreview && (
            <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-950">
              <strong>Partial Knowledge Graph Coverage:</strong> Showing only persisted chunks ({document.coveragePreview.ingested_chunks ?? document.chunksCount} of {document.coveragePreview.total_pdf_chunks} PDF chunks on indexed page{indexedPages.length === 1 ? '' : 's'} {indexedPages.join(', ')}). Unapproved pages are omitted rather than fabricated.
            </p>
          )}
          {documentsApi.isMockDataEnabled() && <p className="mb-4 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs leading-relaxed text-blue-950"><strong>Development preview:</strong> sample metadata and illustrative extracted text are not official source content. The original PDF is not available in this preview.</p>}
          {error && <p role="alert" className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">Unable to open document. {error}</p>}
          {downloadError && <p role="alert" className="mb-4 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950">{downloadError}</p>}
          {pageError && <p role="alert" className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">{pageError}</p>}

          {document?.processing && Object.keys(document.processing).length > 0 && <details className="mb-4 rounded-xl border border-slate-200 bg-white px-4 py-3">
            <summary className="cursor-pointer text-sm font-semibold text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">Document processing status</summary>
            <ol className="mt-3 flex flex-wrap gap-2">
              {Object.entries(document.processing).map(([name, status]) => <li key={name} className={`rounded-lg border px-3 py-2 text-xs font-medium ${status === 'completed' ? 'border-emerald-200 bg-emerald-50 text-emerald-900' : status === 'current' ? 'border-blue-200 bg-blue-50 text-blue-900' : status === 'failed' ? 'border-rose-200 bg-rose-50 text-rose-900' : 'border-slate-200 bg-slate-50 text-slate-700'}`}>{name} · {status}</li>)}
            </ol>
          </details>}

          {document && <section aria-label="Document reader" className="flex min-h-[580px] flex-1 flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_4px_18px_rgba(15,23,42,0.05)]">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-[#f1f6fc] px-3 py-2.5 sm:px-4">
              <form onSubmit={(event) => void runDocumentSearch(event)} className="flex min-w-[210px] flex-1 items-center gap-2 sm:max-w-md">
                <label className="relative min-w-0 flex-1"><span className="sr-only">Search within document</span><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" /><input value={documentSearch} onChange={(event) => setDocumentSearch(event.target.value)} placeholder="Search within document" className="h-9 w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-500 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100" /></label>
                <button type="submit" className="rounded-lg bg-blue-800 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-900">Find</button>
              </form>
              <div className="flex items-center gap-1.5">
                <button type="button" onClick={() => jumpToPage(page - 1)} disabled={page <= 1} aria-label="Previous page" className="rounded-lg border border-slate-300 bg-white p-2 text-slate-700 hover:bg-blue-50 disabled:opacity-40"><ChevronLeft size={16} /></button>
                <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700">Page <input type="number" min={1} max={maxDisplayPages} value={page} onChange={(event) => jumpToPage(Number(event.target.value))} className="h-8 w-14 rounded-md border border-slate-300 text-center text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100" /><span>/ {maxDisplayPages}</span></label>
                <button type="button" onClick={() => jumpToPage(page + 1)} disabled={page >= maxDisplayPages} aria-label="Next page" className="rounded-lg border border-slate-300 bg-white p-2 text-slate-700 hover:bg-blue-50 disabled:opacity-40"><ChevronRight size={16} /></button>
                <span className="mx-1 hidden h-6 border-l border-slate-300 sm:block" />
                <button type="button" onClick={() => setZoom((current) => Math.max(60, current - 10))} aria-label="Zoom out" className="rounded-lg border border-slate-300 bg-white p-2 text-slate-700 hover:bg-blue-50"><Minus size={15} /></button>
                <span className="min-w-12 text-center text-xs font-semibold text-slate-800">{zoom}%</span>
                <button type="button" onClick={() => setZoom((current) => Math.min(160, current + 10))} aria-label="Zoom in" className="rounded-lg border border-slate-300 bg-white p-2 text-slate-700 hover:bg-blue-50"><Plus size={15} /></button>
                <button type="button" onClick={() => setZoom(100)} aria-label="Fit width" className="hidden rounded-lg border border-slate-300 bg-white p-2 text-slate-700 hover:bg-blue-50 sm:inline-flex"><Maximize2 size={15} /></button>
                <button type="button" onClick={openContext} aria-label={showContext ? 'Close Oracle context' : 'Open Oracle context'} aria-expanded={showContext} className="ml-1 inline-flex items-center gap-2 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-900 hover:bg-blue-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">{showContext ? <PanelRightClose size={15} /> : <PanelRightOpen size={15} />}<span className="hidden sm:inline">Oracle context</span></button>
              </div>
            </div>
            {searchMessage && <p role="status" className="border-b border-blue-100 bg-blue-50 px-4 py-2 text-xs text-blue-950">{searchMessage}{searchOccurrences > 0 ? ` ${searchOccurrences} match${searchOccurrences === 1 ? '' : 'es'} on this page.` : ''}</p>}
            <div className="flex min-h-0 flex-1">
              <aside aria-label="Page navigation" className="hidden w-[84px] shrink-0 flex-col items-center gap-2.5 overflow-y-auto border-r border-slate-200 bg-[#f8fafc] py-4 sm:flex">
                <FileText size={18} className="text-blue-700" />
                <span className="text-[10px] font-semibold text-slate-700">Indexed pages</span>
                {(indexedPages.length ? indexedPages : [page]).map((pNum) => (
                  <button
                    key={pNum}
                    type="button"
                    onClick={() => jumpToPage(pNum)}
                    aria-current={pNum === page ? 'page' : undefined}
                    className={`flex h-[68px] w-[58px] flex-col items-center justify-between rounded-md bg-white p-1.5 shadow-sm ${pNum === page ? 'border-2 border-blue-600' : 'border border-slate-200 hover:border-blue-400'}`}
                  >
                    <span className="h-1 w-8 rounded bg-blue-100" />
                    <span className="h-5 w-8 rounded-sm bg-slate-100" />
                    <span className="text-[10px] font-bold text-blue-900">p.{pNum}</span>
                  </button>
                ))}
                <span className="text-[10px] text-slate-600">of {maxDisplayPages}</span>
              </aside>
              <div className="min-w-0 flex-1 overflow-auto bg-[#e8eef5] p-3 sm:p-6">
                {pageLoading ? <div className="mx-auto mt-10 max-w-3xl rounded-sm bg-white p-8 text-center text-sm text-slate-700 shadow-md">Loading page…</div>
                  : document.fileUrl ? <iframe title={`Original document, page ${page}`} src={`${document.fileUrl}#page=${page}&zoom=${zoom}`} className="h-full min-h-[520px] w-full rounded-lg border border-slate-300 bg-white shadow-sm" />
                    : pageContent ? <article className="mx-auto min-h-[520px] max-w-3xl bg-white px-8 py-10 shadow-[0_6px_25px_rgba(15,23,42,0.14)] sm:px-14 sm:py-14" style={{ fontSize: `${zoom}%` }}><div className="mb-8 flex items-center justify-between border-b border-slate-200 pb-4 text-xs text-slate-600"><span>{document.title}</span><span>Page {page} of {maxDisplayPages}</span></div><p className="whitespace-pre-line text-[15px] leading-8 text-slate-900">{highlightMatches(pageContent.text, documentSearch)}</p><div className="mt-10 border-t border-slate-200 pt-3 text-xs text-slate-600">Persisted Knowledge Graph chunk · {pageContent.extractionMethod === 'pdf_text' ? 'PDF text extraction' : pageContent.extractionMethod === 'ocr' ? 'OCR' : 'Other'}</div></article>
                      : <div className="mx-auto mt-10 max-w-xl rounded-2xl border border-slate-300 bg-white p-8 text-center shadow-sm"><FileText size={30} className="mx-auto text-blue-700" /><h2 className="mt-3 text-base font-bold text-slate-900">Page not ingested in Stage 7.1</h2><p className="mt-2 text-sm leading-relaxed text-slate-700">Page {page} is not part of the verified subset persisted in AuraDB.{indexedPages.length ? ` Select indexed page${indexedPages.length === 1 ? '' : 's'} ${indexedPages.join(', ')} from the sidebar.` : ''}</p></div>}
              </div>
              {showContext && <div className="hidden min-w-0 shrink-0 overflow-hidden border-l border-slate-200 lg:flex" style={{ width: 'min(360px, 38vw)' }}><DocumentContextPanel activeTab={activeTab} onTabChange={changeContextTab} isLoading={contextLoading} error={contextError} pages={extractedPages} entities={entities} relationships={relationships} analyses={analyses} trace={trace} onJumpPage={jumpToPage} onClose={() => setShowContext(false)} /></div>}
            </div>
            <div className="flex items-center justify-between border-t border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-700"><span>Page {page} of {maxDisplayPages}</span><span>{pageContent ? `${pageContent.extractionMethod === 'pdf_text' ? 'PDF text extraction' : pageContent.extractionMethod === 'ocr' ? 'OCR extraction' : 'Extracted text'}${documentsApi.isMockDataEnabled() ? ' · development example' : ' · persisted AuraDB chunk'}` : 'Page not ingested in current corpus'}</span></div>
          </section>}

          {showContext && <div className="fixed inset-0 z-[70] bg-slate-950/40 lg:hidden" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowContext(false); }}>
            <div className="absolute inset-x-0 bottom-0 flex h-[min(78vh,700px)] flex-col rounded-t-2xl border border-slate-200 bg-white shadow-2xl">
              <DocumentContextPanel activeTab={activeTab} onTabChange={changeContextTab} isLoading={contextLoading} error={contextError} pages={extractedPages} entities={entities} relationships={relationships} analyses={analyses} trace={trace} onJumpPage={jumpToPage} onClose={() => setShowContext(false)} />
            </div>
          </div>}
        </main>
      </div>
    </div>
  );
}
