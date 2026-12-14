import { useCallback, useRef, useState } from 'react';
import { graphApi } from '../services/api/graphApi';
import type { GraphEntityDetails, GraphOverview, GraphRelationshipDetails } from '../types/graph';

/** Loads detailed information for a selected entity or relationship with stale-response protection. */
export function useGraphEntity() {
  const [entityDetails, setEntityDetails] = useState<GraphEntityDetails | null>(null);
  const [relationshipDetails, setRelationshipDetails] = useState<GraphRelationshipDetails | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const loadEntity = useCallback(async (entityId: string) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsLoading(true);
    setError(null);
    setRelationshipDetails(null);
    try {
      const details = await graphApi.getEntity(entityId, controller.signal);
      if (!controller.signal.aborted) {
        setEntityDetails(details);
      }
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : 'Unable to load entity details.');
        setEntityDetails(null);
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoading(false);
      }
    }
  }, []);

  const loadRelationship = useCallback(
    async (relationshipId: string, loadedOverview?: GraphOverview | null) => {
      abortRef.current?.abort();
      setIsLoading(true);
      setError(null);
      setEntityDetails(null);
      try {
        const details = await graphApi.getRelationship(relationshipId, loadedOverview);
        setRelationshipDetails(details);
      } catch (cause) {
        setError(cause instanceof Error ? cause.message : 'Unable to load relationship details.');
        setRelationshipDetails(null);
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  const clearSelection = useCallback(() => {
    abortRef.current?.abort();
    setEntityDetails(null);
    setRelationshipDetails(null);
    setError(null);
  }, []);

  return { entityDetails, relationshipDetails, isLoading, error, loadEntity, loadRelationship, clearSelection };
}
