import { isPreviewDataMode } from '../../config/runtimeMode';
import apiClient, { classifyApiError } from './client';
import { adaptDocumentChunks, adaptDocumentItem } from './adapters';
import type {
  DocumentAnalysesResponse,
  DocumentChunksResponse,
  DocumentEntitiesResponse,
  DocumentListResponse,
  DocumentMetadataUpdate,
  DocumentPageContent,
  DocumentPageResponse,
  DocumentProcessingStatusResponse,
  DocumentRelationshipsResponse,
  DocumentTraceResponse,
  OracleDocument,
} from '../../types/documents';
import type {
  BackendDocumentChunksResponse,
  BackendDocumentDetailResponse,
  BackendDocumentListResponse,
} from '../../types/oracleApi';
import { mockDocumentAnalysisUsage } from '../../data/mock/analysisUsage';
import { mockDocumentContent } from '../../data/mock/documentContent';
import { mockDocuments } from '../../data/mock/documents';
import { mockDocumentEntities } from '../../data/mock/entities';
import { mockDocumentRelationships } from '../../data/mock/relationships';

let inMemoryDocuments: OracleDocument[] = [...mockDocuments];

function getStoredMockDocuments(): OracleDocument[] {
  try {
    const stored = localStorage.getItem('oracle_mock_documents');
    if (stored) {
      inMemoryDocuments = JSON.parse(stored) as OracleDocument[];
    }
  } catch {
    // keep in-memory
  }
  return inMemoryDocuments;
}

function saveStoredMockDocuments(docs: OracleDocument[]): void {
  inMemoryDocuments = docs;
  try {
    localStorage.setItem('oracle_mock_documents', JSON.stringify(docs));
  } catch {
    // keep in-memory
  }
}

function findMockDocument(id: string): OracleDocument {
  const docs = getStoredMockDocuments();
  const document = docs.find((item) => item.id === id);
  if (!document) throw new Error(`Document ${id} was not found in preview library.`);
  return document;
}

async function fetchLiveDocumentChunks(id: string, signal?: AbortSignal) {
  try {
    const { data } = await apiClient.get<BackendDocumentChunksResponse>(
      `/documents/${encodeURIComponent(id)}/chunks`,
      { signal },
    );
    return adaptDocumentChunks(data);
  } catch (error) {
    throw new Error(classifyApiError(error, `Failed to load indexed chunks for ${id}.`).message);
  }
}

export const documentsApi = {
  isMockDataEnabled: () => isPreviewDataMode(),

  async list(signal?: AbortSignal): Promise<DocumentListResponse> {
    if (isPreviewDataMode()) {
      return { count: getStoredMockDocuments().length, documents: getStoredMockDocuments() };
    }
    try {
      const { data } = await apiClient.get<BackendDocumentListResponse>('/documents', { signal });
      return {
        count: data.count,
        documents: (data.documents ?? []).map(adaptDocumentItem),
      };
    } catch (error) {
      throw new Error(classifyApiError(error, 'Failed to load persisted documents.').message);
    }
  },

  async get(id: string, signal?: AbortSignal): Promise<OracleDocument> {
    if (isPreviewDataMode()) return findMockDocument(id);
    try {
      const { data } = await apiClient.get<BackendDocumentDetailResponse>(
        `/documents/${encodeURIComponent(id)}`,
        { signal },
      );
      return adaptDocumentItem(data);
    } catch (error) {
      throw new Error(classifyApiError(error, `Document ${id} could not be loaded.`).message);
    }
  },

  async getFullChunksBundle(id: string, signal?: AbortSignal): Promise<{
    chunks: DocumentChunksResponse;
    entities: DocumentEntitiesResponse;
    relationships: DocumentRelationshipsResponse;
    trace: DocumentTraceResponse;
    pages: DocumentPageContent[];
  }> {
    if (isPreviewDataMode()) {
      const [chunks, entities, relationships, trace, content] = await Promise.all([
        this.getChunks(id, signal),
        this.getEntities(id, signal),
        this.getRelationships(id),
        this.getTrace(id, signal),
        this.getContent(id, signal),
      ]);
      return { chunks, entities, relationships, trace, pages: content.pages };
    }
    const adapted = await fetchLiveDocumentChunks(id, signal);
    const pagesMap = new Map<number, DocumentPageContent>();
    for (const chunk of adapted.chunks.chunks) {
      const existing = pagesMap.get(chunk.page);
      if (existing) {
        existing.text = `${existing.text}\n\n---\n\n${chunk.content}`;
        existing.chunks = [...(existing.chunks ?? []), chunk];
      } else {
        pagesMap.set(chunk.page, {
          page: chunk.page,
          extractionMethod: 'pdf_text',
          contentType: 'Indexed Chunk Text',
          text: chunk.content,
          chunks: [chunk],
        });
      }
    }
    return {
      ...adapted,
      pages: [...pagesMap.values()].sort((a, b) => a.page - b.page),
    };
  },

  async getPage(id: string, page: number, signal?: AbortSignal): Promise<DocumentPageContent | undefined> {
    if (isPreviewDataMode()) return mockDocumentContent[id]?.find((item) => item.page === page);
    const adapted = await fetchLiveDocumentChunks(id, signal);
    const matching = adapted.chunks.chunks.filter((ch) => ch.page === page);
    if (matching.length === 0) return undefined;
    return {
      page,
      extractionMethod: 'pdf_text',
      contentType: 'Persisted Knowledge Graph Chunks',
      text: matching.map((ch) => ch.content).join('\n\n---\n\n'),
      chunks: matching,
    };
  },

  async getContent(id: string, signal?: AbortSignal): Promise<DocumentPageResponse> {
    if (isPreviewDataMode()) {
      const content = mockDocumentContent[id];
      if (content) return { pages: content };
      const doc = findMockDocument(id);
      return {
        pages: [
          {
            page: 1,
            extractionMethod: 'pdf_text',
            contentType: 'Preview Document Text',
            text: `${doc.title.toUpperCase()}\n\n${doc.summary ?? 'Preview document fixture.'}`,
          },
        ],
      };
    }
    const adapted = await fetchLiveDocumentChunks(id, signal);
    const pagesMap = new Map<number, DocumentPageContent>();
    for (const chunk of adapted.chunks.chunks) {
      const existing = pagesMap.get(chunk.page);
      if (existing) {
        existing.text = `${existing.text}\n\n---\n\n${chunk.content}`;
        existing.chunks = [...(existing.chunks ?? []), chunk];
      } else {
        pagesMap.set(chunk.page, {
          page: chunk.page,
          extractionMethod: 'pdf_text',
          contentType: 'Indexed Chunk Text',
          text: chunk.content,
          chunks: [chunk],
        });
      }
    }
    return { pages: [...pagesMap.values()].sort((a, b) => a.page - b.page) };
  },

  async getChunks(id: string, signal?: AbortSignal): Promise<DocumentChunksResponse> {
    if (isPreviewDataMode()) {
      const pages = mockDocumentContent[id] ?? [];
      const chunks = pages.flatMap((page) => page.chunks ?? []);
      return { chunks };
    }
    const adapted = await fetchLiveDocumentChunks(id, signal);
    return adapted.chunks;
  },

  async getStatus(id: string, signal?: AbortSignal): Promise<DocumentProcessingStatusResponse> {
    if (isPreviewDataMode()) {
      const doc = findMockDocument(id);
      return {
        documentId: doc.id,
        status: doc.status,
        failedStage: doc.failureDetails?.failedStage,
        errorCode: doc.failureDetails?.errorCode,
        message: doc.failureDetails?.message,
        retryable: doc.failureDetails?.retryable ?? true,
        failureDetails: doc.failureDetails,
        stages: doc.stages,
        processing: doc.processing,
        processingStages: doc.processingStages,
      };
    }
    const doc = await this.get(id, signal);
    return {
      documentId: doc.id,
      status: doc.status,
      message: doc.coveragePreview?.policy ?? 'Controlled read-only fixture coverage in AuraDB.',
    };
  },

  async getEntities(id: string, signal?: AbortSignal): Promise<DocumentEntitiesResponse> {
    if (isPreviewDataMode()) {
      const entities = mockDocumentEntities[id];
      if (entities) return { entities };
      return { entities: [] };
    }
    const adapted = await fetchLiveDocumentChunks(id, signal);
    return adapted.entities;
  },

  async getRelationships(id: string): Promise<DocumentRelationshipsResponse> {
    if (isPreviewDataMode()) return { relationships: mockDocumentRelationships[id] ?? [] };
    return { relationships: [] };
  },

  async getAnalyses(id: string): Promise<DocumentAnalysesResponse> {
    if (isPreviewDataMode()) return { analyses: mockDocumentAnalysisUsage[id] ?? [] };
    return { analyses: [] };
  },

  async getTrace(id: string, signal?: AbortSignal): Promise<DocumentTraceResponse> {
    if (isPreviewDataMode()) return { trace: {} };
    const adapted = await fetchLiveDocumentChunks(id, signal);
    return adapted.trace;
  },

  async download(id: string): Promise<Blob> {
    if (isPreviewDataMode()) {
      const doc = findMockDocument(id);
      const content = `[PREVIEW MODE]\nTitle: ${doc.title}\nSource: ${doc.source}\n`;
      return new Blob([content], { type: 'text/plain' });
    }
    throw new Error('Original PDF download is disabled in read-only Stage 8.1 mode.');
  },

  async retry(_id: string): Promise<OracleDocument> {
    if (isPreviewDataMode()) {
      const docs = getStoredMockDocuments();
      const index = docs.findIndex((d) => d.id === _id);
      if (index === -1) throw new Error(`Document ${_id} not found.`);
      return docs[index];
    }
    throw new Error('Pipeline retry is disabled: LLM ingestion & document mutation endpoints require authentication.');
  },

  async replace(_id: string, _file: File): Promise<OracleDocument> {
    throw new Error('Document replacement is disabled in read-only Stage 8.1 mode.');
  },

  async upload(file: File, metadata?: Partial<OracleDocument>): Promise<OracleDocument> {
    if (isPreviewDataMode()) {
      const newId = `DOC-${String(inMemoryDocuments.length + 1).padStart(3, '0')}`;
      const newDoc: OracleDocument = {
        id: newId,
        title: metadata?.title || file.name.replace(/\.pdf$/i, ''),
        type: metadata?.type || 'Preview Upload',
        category: metadata?.category || 'Other',
        source: metadata?.source || 'Preview Workspace',
        year: metadata?.year ?? null,
        pages: null,
        status: 'uploaded',
        indexed: false,
        fileName: file.name,
      };
      saveStoredMockDocuments([newDoc, ...inMemoryDocuments]);
      return newDoc;
    }
    throw new Error('Document upload is disabled: controlled AuraDB writes require offline authorization.');
  },

  async update(_id: string, _metadata: DocumentMetadataUpdate): Promise<OracleDocument> {
    if (isPreviewDataMode()) {
      const docs = getStoredMockDocuments();
      const idx = docs.findIndex((d) => d.id === _id);
      if (idx === -1) throw new Error(`Document ${_id} not found.`);
      const updated: OracleDocument = { ...docs[idx], ..._metadata };
      docs[idx] = updated;
      saveStoredMockDocuments([...docs]);
      return updated;
    }
    throw new Error('Metadata editing is disabled in read-only Stage 8.1 mode.');
  },

  async delete(id: string): Promise<void> {
    if (isPreviewDataMode()) {
      saveStoredMockDocuments(getStoredMockDocuments().filter((d) => d.id !== id));
      return;
    }
    throw new Error('Document deletion is disabled in read-only Stage 8.1 mode.');
  },
};
