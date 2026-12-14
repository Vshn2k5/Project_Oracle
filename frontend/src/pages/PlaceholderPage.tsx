import { Link } from 'react-router-dom';
import { ArrowLeft, Construction } from 'lucide-react';

export function PlaceholderPage({ section }: { section: string }) {
  const title = section === 'ask' ? 'Ask Oracle' : section.charAt(0).toUpperCase() + section.slice(1);
  return (
    <main className="min-h-screen bg-slate-50 p-8 text-slate-800">
      <div className="mx-auto max-w-2xl rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <Construction className="mb-4 h-8 w-8 text-blue-600" aria-hidden="true" />
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-blue-700">Project Oracle</p>
        <h1 className="mt-2 text-3xl font-bold">{title}</h1>
        <p className="mt-3 text-slate-600">This workspace section is planned and will be available in a future implementation.</p>
        <Link to="/dashboard" className="mt-6 inline-flex items-center gap-2 font-semibold text-blue-700 hover:text-blue-900">
          <ArrowLeft className="h-4 w-4" /> Back to Overview
        </Link>
      </div>
    </main>
  );
}
