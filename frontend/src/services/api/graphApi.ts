import { isPreviewDataMode } from '../../config/runtimeMode';
import apiClient, { classifyApiError } from './client';
import {
  adaptGraphEntityDetails,
  adaptGraphSearch,
  adaptGraphSnapshot,
  adaptGraphSummary,
} from './adapters';
import type {
  GraphEntityDetails,
  GraphOverview,
  GraphPath,
  GraphRelationship,
  GraphRelationshipDetails,
  GraphSearchResult,
  GraphSummary,
} from '../../types/graph';
import type {
  BackendGraphEntityDetailResponse,
  BackendGraphSearchResponse,
  BackendGraphSnapshotResponse,
  BackendGraphSummaryResponse,
} from '../../types/oracleApi';
import {
  getMockEntityDetails,
  getMockRelationshipDetails,
  mockGraphEntities,
  mockGraphRelationships,
  mockGraphSearch,
} from '../../data/mock/graphData';

async function previewDelay(ms = 200): Promise<void> {
  if (isPreviewDataMode()) await new Promise((r) => setTimeout(r, ms));
}

function getPreviewNeighborhood(entityId: string, hops: number): GraphOverview {
  const visitedIds = new Set<string>();
  const frontier = new Set<string>([entityId]);

  for (let hop = 0; hop < hops; hop++) {
    const nextFrontier = new Set<string>();
    for (const id of frontier) {
      visitedIds.add(id);
      for (const rel of mockGraphRelationships) {
        if (rel.source === id && !visitedIds.has(rel.target)) nextFrontier.add(rel.target);
        if (rel.target === id && !visitedIds.has(rel.source)) nextFrontier.add(rel.source);
      }
    }
    for (const id of nextFrontier) frontier.add(id);
  }
  for (const id of frontier) visitedIds.add(id);

  const entities = mockGraphEntities.filter((e) => visitedIds.has(e.id));
  const entityIds = new Set(entities.map((e) => e.id));
  const relationships = mockGraphRelationships.filter(
    (r) => entityIds.has(r.source) && entityIds.has(r.target),
  );
  return { entities, relationships, bounded: true };
}

export const graphApi = {
  /** GET /graph?limit=150 */
  async getGraph(limit = 150, signal?: AbortSignal): Promise<GraphOverview> {
    if (isPreviewDataMode()) {
      await previewDelay(250);
      return getPreviewNeighborhood('ENT-001', 1);
    }
    try {
      const { data } = await apiClient.get<BackendGraphSnapshotResponse>('/graph', {
        params: { limit },
        signal,
      });
      return adaptGraphSnapshot(data);
    } catch (error) {
      throw new Error(classifyApiError(error, 'Unable to load knowledge graph snapshot.').message);
    }
  },

  /** GET /graph/summary */
  async getSummary(signal?: AbortSignal): Promise<GraphSummary> {
    if (isPreviewDataMode()) {
      await previewDelay(150);
      const entityTypes = new Set(mockGraphEntities.map((e) => e.type));
      const relTypes = new Set(mockGraphRelationships.map((r) => r.type));
      const docEntities = mockGraphEntities.filter((e) => e.type === 'Document');
      return {
        entities: mockGraphEntities.length,
        relationships: mockGraphRelationships.length,
        documents: docEntities.length,
        entityTypes: entityTypes.size,
        relationshipTypes: relTypes.size,
        bounded: false,
      };
    }
    try {
      const { data } = await apiClient.get<BackendGraphSummaryResponse>('/graph/summary', { signal });
      return adaptGraphSummary(data);
    } catch (error) {
      throw new Error(classifyApiError(error, 'Unable to load graph summary statistics.').message);
    }
  },

  /** GET /graph/search?q={query} */
  async search(query: string, signal?: AbortSignal): Promise<GraphSearchResult[]> {
    if (isPreviewDataMode()) {
      await previewDelay(150);
      return mockGraphSearch(query);
    }
    try {
      const { data } = await apiClient.get<BackendGraphSearchResponse>('/graph/search', {
        params: { q: query, limit: 25 },
        signal,
      });
      return adaptGraphSearch(data);
    } catch (error) {
      throw new Error(classifyApiError(error, 'Graph search failed.').message);
    }
  },

  /** GET /graph/entity/{entityId} */
  async getEntity(entityId: string, signal?: AbortSignal): Promise<GraphEntityDetails> {
    if (isPreviewDataMode()) {
      await previewDelay(150);
      const details = getMockEntityDetails(entityId);
      if (!details) throw new Error(`Entity ${entityId} was not found.`);
      return details;
    }
    try {
      const { data } = await apiClient.get<BackendGraphEntityDetailResponse>(
        `/graph/entity/${encodeURIComponent(entityId)}`,
        { signal },
      );
      return adaptGraphEntityDetails(data);
    } catch (error) {
      throw new Error(classifyApiError(error, `Unable to load details for ${entityId}.`).message);
    }
  },

  /** GET /graph/entity/{entityId}/neighbors?hops={hops} */
  async getNeighbors(entityId: string, hops = 1, signal?: AbortSignal): Promise<GraphOverview> {
    if (isPreviewDataMode()) {
      await previewDelay(200);
      return getPreviewNeighborhood(entityId, hops);
    }
    try {
      const { data } = await apiClient.get<BackendGraphSnapshotResponse>(
        `/graph/entity/${encodeURIComponent(entityId)}/neighbors`,
        { params: { hops: hops === 2 ? 2 : 1, limit: 100 }, signal },
      );
      return adaptGraphSnapshot(data);
    } catch (error) {
      throw new Error(classifyApiError(error, 'Unable to expand entity neighborhood.').message);
    }
  },

  /** Builds relationship details directly from verified loaded graph entities/edges or preview data. */
  async getRelationship(
    relationshipId: string,
    loadedOverview?: GraphOverview | null,
  ): Promise<GraphRelationshipDetails> {
    if (isPreviewDataMode()) {
      await previewDelay(150);
      const details = getMockRelationshipDetails(relationshipId);
      if (!details) throw new Error(`Relationship ${relationshipId} was not found.`);
      return details;
    }
    if (loadedOverview) {
      const edge = loadedOverview.relationships.find((r) => r.id === relationshipId);
      if (edge) {
        const src = loadedOverview.entities.find((e) => e.id === edge.source);
        const tgt = loadedOverview.entities.find((e) => e.id === edge.target);
        return {
          id: edge.id,
          type: edge.type,
          sourceEntity: {
            id: edge.source,
            label: src?.label || edge.source,
            type: src?.type || 'Unknown',
          },
          targetEntity: {
            id: edge.target,
            label: tgt?.label || edge.target,
            type: tgt?.type || 'Unknown',
          },
          properties: edge.properties,
          evidence: [],
        };
      }
    }
    throw new Error('Relationship metadata could not be resolved from loaded graph context.');
  },

  /** Multi-node shortest-path search is intentionally unavailable in Stage 8.1 read-only mode. */
  async getPath(startId: string, endId: string): Promise<GraphPath> {
    if (isPreviewDataMode()) {
      await previewDelay(250);
      const parent = new Map<string, { from: string; rel: GraphRelationship }>();
      const visited = new Set<string>([startId]);
      const queue = [startId];
      let found = false;
      while (queue.length > 0 && !found) {
        const current = queue.shift()!;
        for (const rel of mockGraphRelationships) {
          let nextId: string | null = null;
          if (rel.source === current && !visited.has(rel.target)) nextId = rel.target;
          if (rel.target === current && !visited.has(rel.source)) nextId = rel.source;
          if (nextId) {
            visited.add(nextId);
            parent.set(nextId, { from: current, rel });
            queue.push(nextId);
            if (nextId === endId) {
              found = true;
              break;
            }
          }
        }
      }
      if (!found) throw new Error('No path found between the selected entities.');

      const steps: GraphPath['steps'] = [];
      let cur = endId;
      while (cur !== startId) {
        const p = parent.get(cur)!;
        const entity = mockGraphEntities.find((e) => e.id === cur)!;
        steps.unshift({
          entity: { id: entity.id, label: entity.label, type: entity.type },
          relationship: {
            id: p.rel.id,
            type: p.rel.type,
            direction: p.rel.source === p.from ? 'outgoing' : 'incoming',
          },
        });
        cur = p.from;
      }
      const startEntity = mockGraphEntities.find((e) => e.id === startId)!;
      steps.unshift({ entity: { id: startEntity.id, label: startEntity.label, type: startEntity.type } });
      return { steps, totalHops: steps.length - 1 };
    }
    throw new Error('Shortest-path traversal endpoint is not implemented in Stage 8.1.');
  },
};

export type { GraphOverview };
