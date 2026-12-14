import { Search } from 'lucide-react';
import type { OracleDocument } from '../../types/documents';

export function DocumentFilters({
  documents,
  search,
  onSearchChange,
  documentType,
  onDocumentTypeChange,
  source,
  onSourceChange,
  status,
  onStatusChange,
  onReset,
}: {
  documents: OracleDocument[];
  search: string;
  onSearchChange: (value: string) => void;
  documentType: string;
  onDocumentTypeChange: (value: string) => void;
  source: string;
  onSourceChange: (value: string) => void;
  status: string;
  onStatusChange: (value: string) => void;
  onReset: () => void;
}) {
  const documentTypes = ['All Types', ...new Set(documents.map((d) => d.type).filter(Boolean))];
  const sources = ['All Sources', ...new Set(documents.map((d) => d.source).filter(Boolean))];
  const statuses = ['All Status', 'Processed', 'Partially Processed', 'Processing', 'Failed'];

  const selectClass =
    'h-9 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-800 outline-none transition hover:border-slate-300 focus:border-blue-500 focus:ring-2 focus:ring-blue-100';

  return (
    <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
      {/* Search Input */}
      <div className="relative flex-1">
        <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          type="search"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search documents by title, keyword, or source..."
          className="h-10 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-4 text-sm font-medium text-slate-800 placeholder:text-slate-500 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
        />
      </div>

      {/* Dropdown Filters & Reset */}
      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5">
          <label className="text-[11px] font-bold text-slate-700">Document Type</label>
          <select
            value={documentType}
            onChange={(e) => onDocumentTypeChange(e.target.value)}
            className={selectClass}
          >
            {documentTypes.map((type) => (
              <option key={type} value={type}>
                {type}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-1.5">
          <label className="text-[11px] font-bold text-slate-700">Source</label>
          <select
            value={source}
            onChange={(e) => onSourceChange(e.target.value)}
            className={selectClass}
          >
            {sources.map((src) => (
              <option key={src} value={src}>
                {src}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-1.5">
          <label className="text-[11px] font-bold text-slate-700">Status</label>
          <select
            value={status}
            onChange={(e) => onStatusChange(e.target.value)}
            className={selectClass}
          >
            {statuses.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          onClick={onReset}
          className="h-9 rounded-xl border border-blue-200 bg-white px-4 text-xs font-semibold text-blue-600 shadow-sm transition hover:bg-blue-50"
        >
          Reset
        </button>
      </div>
    </div>
  );
}
