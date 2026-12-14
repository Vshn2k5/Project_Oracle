import { AlertTriangle, Trash2, X } from 'lucide-react';
import type { OracleDocument } from '../../types/documents';

export function DocumentDeleteModal({
  document,
  isOpen,
  isDeleting,
  onClose,
  onConfirm,
}: {
  document: OracleDocument | null;
  isOpen: boolean;
  isDeleting: boolean;
  onClose: () => void;
  onConfirm: () => Promise<void>;
}) {
  if (!isOpen || !document) return null;

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !isDeleting) onClose();
      }}
    >
      <div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="delete-dialog-title"
        className="w-full max-w-md overflow-hidden rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-[#203c5d] dark:bg-[#0f2742]"
      >
        <div className="flex items-start justify-between">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400">
            <AlertTriangle size={24} />
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isDeleting}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
          >
            <X size={18} />
          </button>
        </div>

        <div className="mt-4">
          <h2 id="delete-dialog-title" className="text-base font-bold text-slate-900 dark:text-white">
            Remove from Project Oracle?
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
            Are you sure you want to delete <strong className="text-slate-800 dark:text-slate-200">“{document.title}”</strong> ({document.id})? This will unbind its associated chunks, Knowledge Graph entities, and vector embeddings from the reasoning layer.
          </p>
        </div>

        <div className="mt-6 flex items-center justify-end gap-2 border-t border-slate-100 pt-4 dark:border-[#1e3b5c]">
          <button
            type="button"
            onClick={onClose}
            disabled={isDeleting}
            className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-[#294566] dark:text-slate-300 dark:hover:bg-[#102a48]"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={isDeleting}
            className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-md hover:bg-rose-700 disabled:opacity-50 dark:bg-rose-600"
          >
            <Trash2 size={13} />
            <span>{isDeleting ? 'Deleting…' : 'Delete Document'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
