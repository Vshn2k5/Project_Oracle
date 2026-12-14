export interface OracleDocument {
  id: string;
  title: string;
  status: 'queued' | 'processing' | 'indexed' | 'failed';
  pageCount?: number;
  uploadedAt?: string;
}
