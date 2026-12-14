import { useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  FileText,
  GitBranch,
  Layers,
  LoaderCircle,
  SearchCheck,
  ShieldCheck,
  Upload,
  X,
} from 'lucide-react';
import { documentCategories, type DocumentCategory, type OracleDocument } from '../../types/documents';

const uploadPipelineStages = [
  { step: 1, name: 'PDF Parsing & Normalization', desc: 'Preserving page-level provenance', icon: FileText },
  { step: 2, name: 'Intelligent Sentence Chunking', desc: 'Page-aware token windows with overlap', icon: Layers },
  { step: 3, name: 'NER & Claim Extraction', desc: 'Extracting hazards, assets, and budgets', icon: SearchCheck },
  { step: 4, name: 'Neo4j Graph Construction', desc: 'Creating entities and semantic relationships', icon: GitBranch },
  { step: 5, name: 'Vector Indexing for GraphRAG', desc: 'Generating embeddings for multi-hop retrieval', icon: ShieldCheck },
];

export function DocumentUploadModal({
  isOpen,
  onClose,
  onUpload,
}: {
  isOpen: boolean;
  onClose: () => void;
  onUpload: (file: File, metadata: Partial<OracleDocument>) => Promise<OracleDocument>;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState<DocumentCategory>('Risk');
  const [department, setDepartment] = useState('Kerala Government');
  const [year, setYear] = useState<number>(new Date().getFullYear());
  const [summary, setSummary] = useState('');
  const [tagsInput, setTagsInput] = useState('');
  const [error, setError] = useState<string | null>(null);

  // Ingestion simulation state
  const [isProcessing, setIsProcessing] = useState(false);
  const [activeStep, setActiveStep] = useState<number>(0);
  const [isComplete, setIsComplete] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFileSelect = (selected: File) => {
    setError(null);
    if (!selected.name.toLowerCase().endsWith('.pdf') && selected.type !== 'application/pdf') {
      setError('Please select a valid PDF document.');
      return;
    }
    setFile(selected);
    if (!title) {
      setTitle(selected.name.replace(/\.pdf$/i, '').replace(/[-_]/g, ' '));
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files?.[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError('Please select a PDF document to upload.');
      return;
    }
    if (!title.trim()) {
      setError('Please enter a document title.');
      return;
    }

    setError(null);
    setIsProcessing(true);
    setActiveStep(1);

    const tags = tagsInput
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);

    try {
      // Simulate live pipeline stages
      for (let i = 1; i <= 5; i++) {
        setActiveStep(i);
        await new Promise((resolve) => setTimeout(resolve, 500));
      }

      await onUpload(file, {
        title: title.trim(),
        category,
        source: department,
        department,
        year,
        summary: summary.trim() || undefined,
        tags: tags.length ? tags : undefined,
      });

      setIsComplete(true);
      setTimeout(() => {
        onClose();
      }, 800);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Upload failed.');
      setIsProcessing(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !isProcessing) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="upload-modal-title"
        className="w-full max-w-xl overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div>
            <h2 id="upload-modal-title" className="text-lg font-bold text-slate-900">
              Upload Document
            </h2>
            <p className="text-xs text-slate-500">
              Add a document for analysis and decision support
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isProcessing}
            aria-label="Close dialog"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 disabled:opacity-50"
          >
            <X size={18} />
          </button>
        </div>

        {/* Body Form or Stepper */}
        <div className="p-6">
          {error && (
            <div role="alert" className="mb-4 flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <AlertCircle size={16} className="shrink-0 text-rose-600" />
              <span>{error}</span>
            </div>
          )}

          {isProcessing ? (
            /* Live Pipeline Stepper */
            <div className="py-4 space-y-4">
              <div className="text-center">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 shadow-sm">
                  {isComplete ? (
                    <CheckCircle2 size={32} className="text-emerald-600" />
                  ) : (
                    <LoaderCircle size={32} className="animate-spin text-blue-600" />
                  )}
                </div>
                <h3 className="mt-3 text-base font-bold text-slate-900">
                  {isComplete ? 'Upload Complete!' : 'Processing Document…'}
                </h3>
                <p className="mt-0.5 text-xs text-slate-500">
                  {isComplete
                    ? 'Document is ready for analysis and retrieval.'
                    : 'Extracting content and relationships.'}
                </p>
              </div>

              <div className="mt-6 space-y-2.5 rounded-2xl border border-slate-100 bg-slate-50/70 p-4">
                {uploadPipelineStages.map((stage) => {
                  const isDone = activeStep > stage.step || isComplete;
                  const isCurrent = activeStep === stage.step && !isComplete;
                  const Icon = stage.icon;

                  return (
                    <div
                      key={stage.step}
                      className={`flex items-center justify-between rounded-xl border p-2.5 transition ${
                        isDone
                          ? 'border-emerald-100 bg-emerald-50/60'
                          : isCurrent
                          ? 'border-blue-200 bg-blue-50/70 shadow-sm'
                          : 'border-transparent bg-transparent opacity-60'
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <span
                          className={`flex h-7 w-7 items-center justify-center rounded-lg ${
                            isDone
                              ? 'bg-emerald-100 text-emerald-700'
                              : isCurrent
                              ? 'bg-blue-100 text-blue-700'
                              : 'bg-slate-200 text-slate-500'
                          }`}
                        >
                          {isDone ? <Check size={14} /> : isCurrent ? <LoaderCircle size={14} className="animate-spin" /> : <Icon size={14} />}
                        </span>
                        <div>
                          <p className="text-xs font-bold text-slate-900">
                            {stage.name}
                          </p>
                          <p className="text-[10px] text-slate-500">
                            {stage.desc}
                          </p>
                        </div>
                      </div>
                      <span
                        className={`text-[9px] font-bold uppercase ${
                          isDone
                            ? 'text-emerald-700'
                            : isCurrent
                            ? 'text-blue-600'
                            : 'text-slate-400'
                        }`}
                      >
                        {isDone ? 'Done' : isCurrent ? 'Running…' : 'Queued'}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Drag & Drop File Zone */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-5 text-center transition ${
                  isDragging
                    ? 'border-blue-500 bg-blue-50/60'
                    : file
                    ? 'border-emerald-400 bg-emerald-50/40'
                    : 'border-slate-300 bg-slate-50/60 hover:border-blue-400 hover:bg-blue-50/30'
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="application/pdf,.pdf"
                  className="hidden"
                  onChange={(e) => {
                    if (e.target.files?.[0]) handleFileSelect(e.target.files[0]);
                  }}
                />
                <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${file ? 'bg-emerald-100 text-emerald-700' : 'bg-blue-100 text-blue-700'}`}>
                  {file ? <Check size={20} /> : <Upload size={20} />}
                </div>
                <p className="mt-2 text-xs font-bold text-slate-800">
                  {file ? file.name : 'Click to select or drag and drop a PDF'}
                </p>
                <p className="mt-0.5 text-[10px] text-slate-500">
                  {file ? `${(file.size / (1024 * 1024)).toFixed(2)} MB · Ready to upload` : 'PDF document (up to 50MB)'}
                </p>
              </div>

              {/* Title */}
              <div>
                <label className="block text-xs font-bold text-slate-700">
                  Document Title <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Ernakulam District Disaster Management Plan 2023"
                  className="mt-1.5 h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-xs text-slate-900 outline-none placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                />
              </div>

              {/* Category & Department */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-bold text-slate-700">
                    Category
                  </label>
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value as DocumentCategory)}
                    className="mt-1.5 h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-xs text-slate-900 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                  >
                    {documentCategories.map((cat: DocumentCategory) => (
                      <option key={cat} value={cat}>
                        {cat}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700">
                    Source
                  </label>
                  <input
                    type="text"
                    value={department}
                    onChange={(e) => setDepartment(e.target.value)}
                    placeholder="e.g. Kerala Government, KWA, PWD"
                    className="mt-1.5 h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-xs text-slate-900 outline-none placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                  />
                </div>
              </div>

              {/* Year & Tags */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-bold text-slate-700">
                    Publication Year
                  </label>
                  <input
                    type="number"
                    min={2000}
                    max={2030}
                    value={year}
                    onChange={(e) => setYear(Number(e.target.value))}
                    className="mt-1.5 h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-xs text-slate-900 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-700">
                    Tags (optional)
                  </label>
                  <input
                    type="text"
                    value={tagsInput}
                    onChange={(e) => setTagsInput(e.target.value)}
                    placeholder="e.g. Flood, Drainage, Plan"
                    className="mt-1.5 h-9 w-full rounded-xl border border-slate-200 bg-white px-3 text-xs text-slate-900 outline-none placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                  />
                </div>
              </div>

              {/* Summary */}
              <div>
                <label className="block text-xs font-bold text-slate-700">
                  Summary (optional)
                </label>
                <textarea
                  rows={2}
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  placeholder="Short description of the document..."
                  className="mt-1.5 w-full rounded-xl border border-slate-200 bg-white p-2.5 text-xs text-slate-900 outline-none placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
                />
              </div>

              {/* Modal Actions */}
              <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-4">
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!file || !title.trim()}
                  className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"
                >
                  <Upload size={14} />
                  <span>Upload Document</span>
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
