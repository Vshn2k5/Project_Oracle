import { useEffect, useState } from 'react';
import { BookOpen, FileText, GitBranch, ListChecks, ShieldAlert, X } from 'lucide-react';
import type { SpecialistAnalysis } from '../../types/query';

type AnalysisSection = 'summary' | 'findings' | 'risks' | 'evidence' | 'entities' | 'details';

const sections: { id: AnalysisSection; label: string; icon: typeof BookOpen }[] = [
  { id: 'summary', label: 'Summary', icon: BookOpen },
  { id: 'findings', label: 'Key findings', icon: ListChecks },
  { id: 'risks', label: 'Risks & constraints', icon: ShieldAlert },
  { id: 'evidence', label: 'Evidence sources', icon: FileText },
  { id: 'entities', label: 'Related entities', icon: GitBranch },
  { id: 'details', label: 'Full details', icon: ListChecks },
];

function EmptySection({ children }: { children: string }) {
  return <p className="rounded-xl border border-dashed border-blue-200 bg-blue-50/70 px-4 py-5 text-sm leading-relaxed text-slate-700 dark:border-slate-600 dark:bg-slate-800/70 dark:text-slate-300">{children}</p>;
}

function TextList({ items, emptyText }: { items?: string[]; emptyText: string }) {
  if (!items?.length) return <EmptySection>{emptyText}</EmptySection>;
  return <ul className="space-y-3">{items.map((item, index) => <li key={`${index}-${item}`} className="flex gap-3 rounded-xl border border-blue-100 bg-[#f5f9ff] p-4 text-sm leading-relaxed text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"><span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-100 text-xs font-bold text-blue-900 dark:bg-blue-950 dark:text-blue-200">{index + 1}</span><span>{item}</span></li>)}</ul>;
}

export function SpecialistAnalysisModal({ agentName, analysis, onClose }: {
  agentName: string;
  analysis?: SpecialistAnalysis;
  onClose: () => void;
}) {
  const [activeSection, setActiveSection] = useState<AnalysisSection>('summary');

  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', closeOnEscape);
    return () => document.removeEventListener('keydown', closeOnEscape);
  }, [onClose]);

  const renderContent = () => {
    switch (activeSection) {
      case 'summary':
        return analysis?.summary
          ? <p className="whitespace-pre-line text-sm leading-7 text-slate-700 dark:text-slate-200">{analysis.summary}</p>
          : <EmptySection>{analysis ? 'No summary was returned for this agent.' : 'The backend has not returned an analysis for this agent.'}</EmptySection>;
      case 'findings':
        return <TextList items={analysis?.keyFindings} emptyText="No key findings were returned for this agent." />;
      case 'risks':
        return <div className="space-y-5"><section><h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-700 dark:text-slate-300">Risk factors</h3><TextList items={analysis?.riskFactors} emptyText="No risk factors were returned." /></section><section><h3 className="mb-2 text-sm font-bold uppercase tracking-wide text-slate-700 dark:text-slate-300">Constraints</h3><TextList items={analysis?.constraints} emptyText="No constraints were returned." /></section></div>;
      case 'evidence':
        return analysis?.evidenceSources?.length
          ? <div className="space-y-3">{analysis.evidenceSources.map((source) => <article key={source.id} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4 dark:border-slate-700 dark:bg-slate-800"><div className="flex flex-wrap items-start justify-between gap-2"><h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">{source.title}</h3>{source.status && <span className="rounded-full bg-blue-100 px-2.5 py-1 text-xs font-semibold text-blue-900 dark:bg-blue-950 dark:text-blue-200">{source.status.replace(/_/g, ' ')}</span>}</div><p className="mt-2 text-sm text-slate-700 dark:text-slate-300">{[source.documentType, source.relevantPages, source.section].filter(Boolean).join(' · ') || 'Source details not provided'}</p></article>)}</div>
          : <EmptySection>No evidence sources were returned for this agent.</EmptySection>;
      case 'entities':
        return analysis?.relatedEntities?.length
          ? <div className="grid gap-3 sm:grid-cols-2">{analysis.relatedEntities.map((entity) => <article key={entity.id} className="rounded-xl border border-blue-100 bg-[#f5f9ff] p-4 dark:border-slate-700 dark:bg-slate-800"><p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{entity.label}</p><p className="mt-1 text-sm text-slate-700 dark:text-slate-300">{entity.type}{entity.relationship ? ` · ${entity.relationship}` : ''}</p></article>)}</div>
          : <EmptySection>No related entities were returned for this agent.</EmptySection>;
      case 'details':
        return analysis
          ? <pre className="overflow-auto rounded-xl border border-slate-200 bg-slate-950 p-4 text-xs leading-relaxed text-slate-100">{JSON.stringify(analysis, null, 2)}</pre>
          : <EmptySection>The backend has not returned details for this agent.</EmptySection>;
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/55 p-3 backdrop-blur-sm sm:p-6" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="analysis-dialog-title" className="flex max-h-[min(850px,calc(100vh-1.5rem))] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-white/70 bg-[#f7f9fc] shadow-[0_28px_100px_rgba(3,17,38,0.32)] dark:border-slate-700 dark:bg-[#0e2238] sm:max-h-[min(850px,calc(100vh-3rem))]">
        <header className="flex items-start justify-between gap-4 border-b border-slate-200 bg-white px-5 py-4 dark:border-slate-700 dark:bg-[#102943] sm:px-7 sm:py-5">
          <div className="min-w-0"><p className="text-xs font-bold uppercase tracking-[0.16em] text-blue-800 dark:text-sky-300">Specialist agent analysis</p><h2 id="analysis-dialog-title" className="mt-1 truncate text-lg font-bold tracking-tight text-slate-900 dark:text-white sm:text-xl">{agentName}</h2><p className="mt-1 text-sm text-slate-700 dark:text-slate-300">Only information returned by the Oracle backend is shown here.</p></div>
          <button type="button" onClick={onClose} aria-label="Close analysis details" className="rounded-lg p-2 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white"><X size={18} /></button>
        </header>
        <div className="flex min-h-0 flex-1 flex-col sm:flex-row">
          <nav aria-label="Analysis sections" className="flex shrink-0 gap-1 overflow-x-auto border-b border-slate-200 bg-[#edf2f8] p-2 dark:border-slate-700 dark:bg-[#0a1b2d] sm:w-56 sm:flex-col sm:gap-1.5 sm:overflow-y-auto sm:border-b-0 sm:border-r sm:p-4">
            {sections.map((section) => {
              const Icon = section.icon;
              return <button key={section.id} type="button" onClick={() => setActiveSection(section.id)} aria-current={activeSection === section.id ? 'page' : undefined} className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2.5 text-left text-sm font-semibold transition-colors sm:w-full ${activeSection === section.id ? 'bg-white text-blue-900 shadow-sm ring-1 ring-blue-200 dark:bg-slate-800 dark:text-blue-200 dark:ring-slate-700' : 'text-slate-700 hover:bg-white/70 hover:text-slate-950 dark:text-slate-300 dark:hover:bg-slate-800'}`}><Icon size={16} /><span>{section.label}</span></button>;
            })}
          </nav>
          <main className="min-h-0 flex-1 overflow-y-auto p-5 sm:p-7">
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><h3 className="text-lg font-bold text-slate-950 dark:text-white">{sections.find((section) => section.id === activeSection)?.label}</h3><span className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${analysis?.status === 'completed' ? 'border-emerald-200 bg-emerald-50 text-emerald-900' : analysis?.status === 'unavailable' ? 'border-rose-200 bg-rose-50 text-rose-900' : analysis?.status === 'processing' ? 'border-blue-200 bg-blue-50 text-blue-900 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-200' : 'border-slate-300 bg-slate-100 text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'}`}>{analysis?.status === 'completed' ? 'Analysis complete' : analysis?.status === 'processing' ? 'In progress' : analysis?.status === 'unavailable' ? 'Unavailable' : 'Awaiting response'}</span></div>
            {renderContent()}
          </main>
        </div>
      </section>
    </div>
  );
}
