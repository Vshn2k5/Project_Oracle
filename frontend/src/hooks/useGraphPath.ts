import { useCallback, useState } from 'react';
import { graphApi } from '../services/api/graphApi';
import type { GraphPath } from '../types/graph';

/** Hook for computing shortest path between two entities. */
export function useGraphPath() {
  const [path, setPath] = useState<GraphPath | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const findPath = useCallback(async (startId: string, endId: string) => {
    setIsLoading(true);
    setError(null);
    try {
      const result = await graphApi.getPath(startId, endId);
      setPath(result);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Unable to compute path.');
      setPath(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const clearPath = useCallback(() => {
    setPath(null);
    setError(null);
  }, []);

  return { path, isLoading, error, findPath, clearPath };
}
