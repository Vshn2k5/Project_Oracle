import { useCallback, useEffect, useRef, useState } from 'react';
import { graphApi } from '../services/api/graphApi';
import type { GraphOverview, GraphSummary } from '../types/graph';

/** Loads the bounded graph overview and full-database summary stats with cancellation. */
export function useGraph() {
  const [data, setData] = useState<GraphOverview | null>(null);
  const [summary, setSummary] = useState<GraphSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const reload = useCallback(async () => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setIsLoading(true);
    setError(null);
    try {
      const [graph, stats] = await Promise.all([
        graphApi.getGraph(150, controller.signal),
        graphApi.getSummary(controller.signal),
      ]);
      if (!controller.signal.aborted) {
        setData(graph);
        setSummary(stats);
      }
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : 'Unable to load graph data.');
      }
    } finally {
      if (!controller.signal.aborted) {
        setIsLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    abortRef.current = controller;
    Promise.all([graphApi.getGraph(150, controller.signal), graphApi.getSummary(controller.signal)])
      .then(([graph, stats]) => {
        if (!controller.signal.aborted) {
          setData(graph);
          setSummary(stats);
        }
      })
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setError(cause instanceof Error ? cause.message : 'Unable to load graph data.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoading(false);
      });
    return () => {
      controller.abort();
    };
  }, []);

  /** Load a specific entity's bounded neighborhood and merge into graph. */
  const loadNeighborhood = useCallback(async (entityId: string, hops = 1) => {
    try {
      const neighborhood = await graphApi.getNeighbors(entityId, hops);
      setData((prev) => {
        if (!prev) return neighborhood;
        const existingIds = new Set(prev.entities.map((e) => e.id));
        const existingRelIds = new Set(prev.relationships.map((r) => r.id));
        return {
          ...prev,
          entities: [
            ...prev.entities,
            ...neighborhood.entities.filter((e) => !existingIds.has(e.id)),
          ],
          relationships: [
            ...prev.relationships,
            ...neighborhood.relationships.filter((r) => !existingRelIds.has(r.id)),
          ],
        };
      });
    } catch {
      // Preserve existing graph on transient neighborhood error
    }
  }, []);

  return { data, summary, isLoading, error, reload, loadNeighborhood, setData };
}
