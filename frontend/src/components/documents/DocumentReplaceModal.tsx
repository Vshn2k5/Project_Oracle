import { useState } from 'react';
import { FileText, Loader2, Upload, X } from 'lucide-react';
import type { OracleDocument } from '../../types/documents';

export function DocumentReplaceModal({
  document,
  isOpen,
  isReplacing,
  onClose,
  onReplaceConfirm,
}: {
  document: OracleDocument | null;
  isOpen: boolean;
  isReplacing?: boolean;
  onClose: () => void;
  onReplaceConfirm: (doc: OracleDocument, file: File) => Promise<void>;
}) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen || !document) return null;

  const handleFileDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      if (!file.name.match(/\.(pdf|docx|xlsx|csv|txt)$/i)) {
        setError('Please upload a supported document format (.pdf, .docx, .xlsx, .csv, .txt)');
        return;
      }
      setError(null);
      setSelectedFile(file);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
      setError(null);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError('Please select a replacement file.');
      return;
    }
    await onReplaceConfirm(document, selectedFile);
    setSelectedFile(null);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
              <Upload size={16} />
            </span>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Replace Document</h2>
              <p className="text-[11px] text-slate-500 truncate max-w-[240px]">{document.title}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs">
          {error && (
            <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-rose-800 font-medium">
              {error}
            </p>
          )}

          <div
            onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleFileDrop}
            className={`relative flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 text-center transition ${
              dragActive ? 'border-blue-500 bg-blue-50' : 'border-slate-300 bg-slate-50/50 hover:bg-slate-100/50'
            }`}
          >
            <input
              type="file"
              onChange={handleFileSelect}
              accept=".pdf,.docx,.xlsx,.csv,.txt"
              className="absolute inset-0 opacity-0 cursor-pointer"
            />
            <FileText size={28} className="text-blue-600" />
            <p className="mt-2 font-bold text-slate-800">
              {selectedFile ? selectedFile.name : 'Click to select or drop replacement file'}
            </p>
            <p className="mt-1 text-[11px] text-slate-500">
              {selectedFile ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB` : 'PDF, DOCX, XLSX up to 50MB'}
            </p>
          </div>

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-200 bg-white px-4 py-2 font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={!selectedFile || isReplacing}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-700 px-4 py-2 font-semibold text-white shadow-sm hover:bg-blue-800 disabled:opacity-50"
            >
              {isReplacing ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
              <span>Upload & Replace</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
