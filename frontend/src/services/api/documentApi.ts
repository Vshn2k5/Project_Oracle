import { documentsApi } from './documentsApi';
import type { OracleDocument } from '../../types/documents';

export const documentApi = {
  async getDocuments(): Promise<OracleDocument[]> {
    const res = await documentsApi.list();
    return res.documents;
  },
  async uploadDocument(_file: File): Promise<OracleDocument> {
    throw new Error('Document upload is disabled in read-only Stage 8.1 mode.');
  },
};
