import { Search, RotateCcw, SlidersHorizontal } from 'lucide-react';
import type { AnalysisCategory } from '../../types/history';

/* ──────────────────────────────────────────────────────────────────────────────
 *  HistoryFiltersToolbar — professional search and filter controls.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  search: string;
  status: string;
  category: string;
  dateRange: string;
  onSearchChange: (val: string) => void;
  onStatusChange: (val: string) => void;
  onCategoryChange: (val: string) => void;
  onDateRangeChange: (val: string) => void;
  onClearFilters: () => void;
}

const statusOptions = [
  'All',
  'Verified',
  'Partially Verified',
  'Conflicting Evidence',
  'Insufficient Evidence',
  'Failed',
];

const categoryOptions: (AnalysisCategory | 'All')[] = [
  'All',
  'Flood Risk',
  'Infrastructure',
  'Budget & Finance',
  'Policy & Compliance',
  'Mitigation & Preparedness',
];

const dateOptions = ['All Time', 'Today', 'Last 7 days', 'Last 30 days'];

export function HistoryFiltersToolbar({
  search,
  status,
  category,
  dateRange,
  onSearchChange,
  onStatusChange,
  onCategoryChange,
  onDateRangeChange,
  onClearFilters,
}: Props) {
  const hasActiveFilters =
    search.trim() !== '' || status !== 'All' || category !== 'All' || dateRange !== 'All Time';

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-blue-200 bg-[#fcfdff] p-3.5 shadow-[0_10px_24px_-14px_rgba(15,23,42,0.24),0_3px_8px_-5px_rgba(15,23,42,0.12)]">
      {/* Search Input */}
      <div className="relative flex-1" style={{ minWidth: 220, maxWidth: 360 }}>
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          type="text"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search analyses by question or topic..."
          className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-1 focus:ring-blue-500"
        />
      </div>

      {/* Select Filters */}
      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5 text-xs text-slate-500 font-medium">
          <SlidersHorizontal size={14} className="text-slate-400" /> Filter:
        </div>

        {/* Status */}
        <select
          value={status}
          onChange={(e) => onStatusChange(e.target.value)}
          className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-white focus:border-blue-500 focus:outline-none"
        >
          {statusOptions.map((opt) => (
            <option key={opt} value={opt}>
              Status: {opt}
            </option>
          ))}
        </select>

        {/* Category */}
        <select
          value={category}
          onChange={(e) => onCategoryChange(e.target.value)}
          className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-white focus:border-blue-500 focus:outline-none"
        >
          {categoryOptions.map((cat) => (
            <option key={cat} value={cat}>
              Category: {cat}
            </option>
          ))}
        </select>

        {/* Date */}
        <select
          value={dateRange}
          onChange={(e) => onDateRangeChange(e.target.value)}
          className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-white focus:border-blue-500 focus:outline-none"
        >
          {dateOptions.map((d) => (
            <option key={d} value={d}>
              Date: {d}
            </option>
          ))}
        </select>

        {/* Clear */}
        {hasActiveFilters && (
          <button
            onClick={onClearFilters}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          >
            <RotateCcw size={13} /> Clear Filters
          </button>
        )}
      </div>
    </div>
  );
}
