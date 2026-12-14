import { BookOpen, FileText, GitBranch, Link2, ListChecks, LoaderCircle, SearchCheck } from 'lucide-react';
import { Link } from 'react-router-dom';
import type {
  DocumentAnalysisUsage,
  DocumentEntity,
  DocumentPageContent,
  DocumentRelationship,
  DocumentTrace,
} from '../../types/documents';

export type DocumentContextTab = 'content' | 'entities' | 'relationships' | 'analyses' | 'trace';

const tabs: { id: DocumentContextTab; label: string; icon: typeof BookOpen }[] = [
  { id: 'content', label: 'Extracted content', icon: FileText },
  { id: 'entities', label: 'Entities', icon: SearchCheck },
  { id: 'relationships', label: 'Relationships', icon: GitBranch },
  { id: 'analyses', label: 'Analysis usage', icon: ListChecks },
  { id: 'trace', label: 'Source trace', icon: Link2 },
];

function EmptyState({ message }: { message: string }) {
  return <p className="rounded-xl border border-dashed border-blue-200 bg-blue-50/70 p-4 text-sm leading-relaxed text-slate-700">{message}</p>;
}

function PageButton({ page, onJump }: { page: number; onJump: (page: number) => void }) {
  return <button type="button" onClick={() => onJump(page)} className="rounded-md border border-blue-200 bg-white px-2.5 py-1 text-xs font-semibold text-blue-900 hover:bg-blue-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">Page {page}</button>;
}

export function DocumentContextPanel({ activeTab, onTabChange, isLoading, error, pages, entities, relationships, analyses, trace, onJumpPage, onClose }: {
  activeTab: DocumentContextTab;
  onTabChange: (tab: DocumentContextTab) => void;
  isLoading: boolean;
  error: string | null;
  pages: DocumentPageContent[];
  entities: DocumentEntity[];
  relationships: DocumentRelationship[];
  analyses: DocumentAnalysisUsage[];
  trace?: DocumentTrace;
  onJumpPage: (page: number) => void;
  onClose?: () => void;
}) {
  const renderTabContent = () => {
    if (isLoading) return <div className="flex items-center justify-center gap-2 py-12 text-sm text-slate-700"><LoaderCircle size={16} className="animate-spin" />Loading document context…</div>;
    if (error) return <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm leading-relaxed text-rose-900">{error}</p>;
    switch (activeTab) {
      case 'content':
        return pages.length ? (
          <div className="space-y-3">
            {pages.map((item) => <article key={item.page} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4">
              <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-bold text-slate-900">Page {item.page}</h3><PageButton page={item.page} onJump={onJumpPage} /></div>
              <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-slate-800">{item.text}</p>
              <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-700"><span className="rounded-md bg-white px-2.5 py-1">{item.contentType ?? 'Extracted text'}</span><span className="rounded-md bg-blue-100 px-2.5 py-1">{item.extractionMethod === 'pdf_text' ? 'PDF text extraction' : item.extractionMethod === 'ocr' ? 'OCR' : 'Other extraction method'}</span></div>
            </article>)}
          </div>
        ) : <EmptyState message="No extracted page content has been returned for this document." />;
      case 'entities':
        return entities.length ? (
          <div className="space-y-3">
            {entities.map((entity) => <article key={entity.id} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4">
              <div className="flex items-start justify-between gap-2"><div><h3 className="text-sm font-semibold text-slate-900">{entity.name}</h3><p className="mt-1 text-xs font-medium text-blue-900">Entity type: {entity.type}</p></div>{entity.confidence !== undefined && <span className="text-xs text-slate-700">Confidence {entity.confidence}%</span>}</div>
              <div className="mt-3 flex flex-wrap gap-2">{entity.pages.map((page) => <PageButton key={page} page={page} onJump={onJumpPage} />)}</div>
            </article>)}
          </div>
        ) : <EmptyState message="No entities have been returned for this document." />;
      case 'relationships':
        return relationships.length ? (
          <div className="space-y-3">
            {relationships.map((relationship, index) => <article key={`${relationship.sourceEntity}-${relationship.relationship}-${index}`} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4">
              <p className="text-sm font-semibold leading-relaxed text-slate-900">{relationship.sourceEntity}<span className="mx-2 text-blue-700">→ {relationship.relationship} →</span>{relationship.targetEntity}</p>
              <div className="mt-3"><PageButton page={relationship.page} onJump={onJumpPage} /></div>
            </article>)}
          </div>
        ) : <EmptyState message="No relationships have been returned for this document." />;
      case 'analyses':
        return analyses.length ? (
          <div className="space-y-3">
            {analyses.map((analysis) => <article key={analysis.id} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4">
              <h3 className="text-sm font-semibold text-slate-900">{analysis.title}</h3>
              <p className="mt-2 text-xs font-medium capitalize text-blue-900">{analysis.status.replace(/_/g, ' ')}</p>
              <p className="mt-1 text-xs text-slate-700">{analysis.evidenceReferences} evidence references</p>
              <Link to={`/history?analysis=${encodeURIComponent(analysis.id)}`} className="mt-3 inline-flex text-xs font-semibold text-blue-800 hover:text-blue-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">Open analysis history</Link>
            </article>)}
          </div>
        ) : <EmptyState message="No Oracle analyses referencing this document have been returned." />;
      case 'trace': {
        const hasTrace = Boolean(trace?.document || trace?.evidence?.length || trace?.claims?.length || trace?.entities?.length || trace?.analyses?.length);
        return hasTrace ? <div className="space-y-4">
          {trace?.document && <section className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4"><h3 className="text-xs font-bold uppercase tracking-wide text-blue-900">Source document</h3><p className="mt-2 text-sm font-semibold text-slate-900">{trace.document}</p></section>}
          {!!trace?.evidence?.length && <section><h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-700">Evidence</h3><div className="space-y-2">{trace.evidence.map((item, index) => <article key={`${item.label}-${index}`} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4"><p className="text-sm font-semibold text-slate-900">{item.label}</p>{item.text && <p className="mt-2 text-sm leading-relaxed text-slate-700">{item.text}</p>}{item.page !== undefined && <div className="mt-3"><PageButton page={item.page} onJump={onJumpPage} /></div>}</article>)}</div></section>}
          {!!trace?.claims?.length && <section><h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-700">Claims</h3><div className="space-y-2">{trace.claims.map((item, index) => <article key={`${item.label}-${index}`} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4"><p className="text-sm font-semibold text-slate-900">{item.label}</p>{item.evidenceId && <p className="mt-1 text-xs text-slate-700">Evidence reference: {item.evidenceId}</p>}</article>)}</div></section>}
          {!!trace?.entities?.length && <section><h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-700">Entities</h3><div className="space-y-2">{trace.entities.map((item, index) => <article key={`${item.label}-${index}`} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4"><p className="text-sm font-semibold text-slate-900">{item.label}</p>{item.entityId && <p className="mt-1 text-xs text-slate-700">Entity reference: {item.entityId}</p>}</article>)}</div></section>}
          {!!trace?.analyses?.length && <section><h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-700">Oracle analyses</h3><div className="space-y-2">{trace.analyses.map((item, index) => <article key={`${item.label}-${index}`} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4"><p className="text-sm font-semibold text-slate-900">{item.label}</p>{item.analysisId && <p className="mt-1 text-xs text-slate-700">Analysis reference: {item.analysisId}</p>}</article>)}</div></section>}
        </div> : <EmptyState message="No provenance chain has been returned for this document." />;
      }
    }
  };

  return (
    <section aria-label="Document context" className="flex h-full min-h-0 flex-col bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div><p className="text-xs font-bold uppercase tracking-wide text-blue-800">Oracle context</p><p className="mt-0.5 text-xs text-slate-700">Extraction & provenance</p></div>
        {onClose && <button type="button" onClick={onClose} aria-label="Close document context" className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">×</button>}
      </div>
      <div role="tablist" aria-label="Document context views" className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-[#f1f6fc] p-2">
        {tabs.map(({ id, label, icon: Icon }) => <button key={id} type="button" role="tab" aria-selected={activeTab === id} onClick={() => onTabChange(id)} className={`flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-2 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${activeTab === id ? 'bg-white text-blue-900 shadow-sm ring-1 ring-blue-200' : 'text-slate-700 hover:bg-white/70'}`}><Icon size={14} />{label}</button>)}
      </div>
      <div role="tabpanel" className="min-h-0 flex-1 overflow-y-auto p-4">{renderTabContent()}</div>
    </section>
  );
}
