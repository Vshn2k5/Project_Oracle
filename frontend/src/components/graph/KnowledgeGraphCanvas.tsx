import { useCallback, useEffect, useMemo } from 'react';
import {
  ReactFlow,
  Background,
  type Node,
  type Edge,
  useReactFlow,
  ReactFlowProvider,
  MarkerType,
  BackgroundVariant,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { OracleNode, type OracleNodeData } from './OracleNode';
import { GraphLegend } from './GraphLegend';
import { getEntityTypeConfig } from './entityTypeConfig';
import type { GraphEntity, GraphRelationship } from '../../types/graph';

/* ──────────────────────────────────────────────────────────────────────────────
 *  KnowledgeGraphCanvas — interactive graph visualization with React Flow.
 *
 *  Converts GraphEntity[] → React Flow nodes and GraphRelationship[] → edges.
 *  Uses a type-clustered radial layout for initial positioning.
 * ────────────────────────────────────────────────────────────────────────────── */

interface Props {
  entities: GraphEntity[];
  relationships: GraphRelationship[];
  selectedEntityId: string | null;
  selectedRelId: string | null;
  highlightedEntityIds: Set<string>;
  onNodeClick: (entityId: string) => void;
  onEdgeClick: (relId: string) => void;
  enabledEntityTypes: Set<string>;
  enabledRelTypes: Set<string>;
}

// ── Node types registration ─────────────────────────────────────────────────

const nodeTypes = { oracle: OracleNode };

// ── Layout algorithm ────────────────────────────────────────────────────────

function computeLayout(entities: GraphEntity[], relationships: GraphRelationship[]): Map<string, { x: number; y: number }> {
  const positions = new Map<string, { x: number; y: number }>();
  if (entities.length === 0) return positions;

  // Group by type
  const groups = new Map<string, GraphEntity[]>();
  for (const e of entities) {
    const list = groups.get(e.type) ?? [];
    list.push(e);
    groups.set(e.type, list);
  }

  const groupEntries = [...groups.entries()];
  const totalGroups = groupEntries.length;
  const centerX = 600;
  const centerY = 400;
  const groupRadius = 280 + Math.min(totalGroups * 20, 150);

  // Build adjacency for connection-based ordering
  const adj = new Map<string, Set<string>>();
  for (const r of relationships) {
    if (!adj.has(r.source)) adj.set(r.source, new Set());
    if (!adj.has(r.target)) adj.set(r.target, new Set());
    adj.get(r.source)!.add(r.target);
    adj.get(r.target)!.add(r.source);
  }

  groupEntries.forEach(([, groupEntities], groupIdx) => {
    const sectorAngle = -Math.PI / 2 + (2 * Math.PI * groupIdx) / totalGroups;
    const groupCenterX = centerX + groupRadius * Math.cos(sectorAngle);
    const groupCenterY = centerY + groupRadius * Math.sin(sectorAngle);

    const count = groupEntities.length;
    if (count === 1) {
      positions.set(groupEntities[0].id, { x: groupCenterX, y: groupCenterY });
    } else {
      const innerRadius = 40 + count * 18;
      groupEntities.forEach((entity, i) => {
        const angle = -Math.PI / 2 + (2 * Math.PI * i) / count;
        positions.set(entity.id, {
          x: groupCenterX + innerRadius * Math.cos(angle),
          y: groupCenterY + innerRadius * Math.sin(angle),
        });
      });
    }
  });

  // Simple force relaxation to reduce overlap (5 iterations)
  const posArr = [...positions.entries()];
  for (let iter = 0; iter < 5; iter++) {
    for (let i = 0; i < posArr.length; i++) {
      for (let j = i + 1; j < posArr.length; j++) {
        const [, pi] = posArr[i];
        const [, pj] = posArr[j];
        const dx = pj.x - pi.x;
        const dy = pj.y - pi.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const minDist = 160;
        if (dist < minDist) {
          const force = (minDist - dist) / 2;
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          pi.x -= fx;
          pi.y -= fy;
          pj.x += fx;
          pj.y += fy;
        }
      }
    }
  }

  return positions;
}

// ── Inner component (needs ReactFlowProvider context) ────────────────────────

function CanvasInner({
  entities, relationships,
  selectedEntityId, selectedRelId, highlightedEntityIds,
  onNodeClick, onEdgeClick,
  enabledEntityTypes, enabledRelTypes,
}: Props) {
  const reactFlow = useReactFlow();

  // Filter entities and relationships based on enabled types
  const filteredEntities = useMemo(
    () => entities.filter((e) => enabledEntityTypes.has(e.type)),
    [entities, enabledEntityTypes],
  );
  const filteredEntityIds = useMemo(
    () => new Set(filteredEntities.map((e) => e.id)),
    [filteredEntities],
  );
  const filteredRelationships = useMemo(
    () => relationships.filter(
      (r) => enabledRelTypes.has(r.type) && filteredEntityIds.has(r.source) && filteredEntityIds.has(r.target),
    ),
    [relationships, enabledRelTypes, filteredEntityIds],
  );

  // Pure memoized layout (React Compiler / oxlint safe, updates deterministically)
  const layoutPositions = useMemo(
    () => computeLayout(filteredEntities, filteredRelationships),
    [filteredEntities, filteredRelationships],
  );

  // Connected nodes (for dimming unconnected)
  const connectedToSelected = useMemo(() => {
    if (!selectedEntityId) return new Set<string>();
    const connected = new Set<string>([selectedEntityId]);
    for (const r of filteredRelationships) {
      if (r.source === selectedEntityId) connected.add(r.target);
      if (r.target === selectedEntityId) connected.add(r.source);
    }
    return connected;
  }, [selectedEntityId, filteredRelationships]);

  // Build React Flow nodes
  const nodes: Node[] = useMemo(() => {
    return filteredEntities.map((entity) => {
      const pos = layoutPositions.get(entity.id) ?? { x: 0, y: 0 };
      const isSelected = entity.id === selectedEntityId;
      const isHighlighted = highlightedEntityIds.has(entity.id);
      const isDimmed = selectedEntityId !== null && !connectedToSelected.has(entity.id) && !isSelected;

      return {
        id: entity.id,
        type: 'oracle',
        position: pos,
        data: {
          label: entity.label,
          entityType: entity.type,
          entityId: entity.id,
          selected: isSelected,
          highlighted: isHighlighted,
          dimmed: isDimmed,
        } satisfies OracleNodeData,
      };
    });
  }, [filteredEntities, layoutPositions, selectedEntityId, highlightedEntityIds, connectedToSelected]);

  // Build React Flow edges
  const edges: Edge[] = useMemo(() => {
    return filteredRelationships.map((rel) => {
      const isSelected = rel.id === selectedRelId;
      const isConnected = selectedEntityId !== null && (rel.source === selectedEntityId || rel.target === selectedEntityId);
      const isDimmed = selectedEntityId !== null && !isConnected;
      const cfg = getEntityTypeConfig(
        entities.find((e) => e.id === rel.source)?.type ?? '',
      );

      return {
        id: rel.id,
        source: rel.source,
        target: rel.target,
        label: rel.type.replace(/_/g, ' '),
        type: 'default',
        animated: isSelected,
        style: {
          stroke: isSelected ? '#2563eb' : isConnected ? cfg.color : isDimmed ? '#e2e8f0' : '#94a3b8',
          strokeWidth: isSelected ? 2.5 : isConnected ? 2 : 1.2,
          opacity: isDimmed ? 0.25 : 1,
        },
        labelStyle: {
          fontSize: 8,
          fontWeight: 700,
          fill: isDimmed ? '#cbd5e1' : '#64748b',
          opacity: isDimmed ? 0.3 : 1,
        },
        labelBgStyle: { fill: '#f8fafc', fillOpacity: isDimmed ? 0.3 : 0.85 },
        labelBgPadding: [4, 2] as [number, number],
        labelBgBorderRadius: 3,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 12,
          height: 12,
          color: isSelected ? '#2563eb' : isConnected ? cfg.color : isDimmed ? '#e2e8f0' : '#94a3b8',
        },
      };
    });
  }, [filteredRelationships, selectedRelId, selectedEntityId, entities]);

  // Event handlers
  const handleNodeClick = useCallback(
    (_event: React.MouseEvent, node: Node) => onNodeClick(node.id),
    [onNodeClick],
  );

  const handleEdgeClick = useCallback(
    (_event: React.MouseEvent, edge: Edge) => onEdgeClick(edge.id),
    [onEdgeClick],
  );

  // Fit view after initial render
  useEffect(() => {
    const timer = setTimeout(() => {
      reactFlow.fitView({ padding: 0.15, duration: 400 });
    }, 100);
    return () => clearTimeout(timer);
  }, [reactFlow]);

  // Center on selected entity
  useEffect(() => {
    if (selectedEntityId) {
      const pos = layoutPositions.get(selectedEntityId);
      if (pos) {
        reactFlow.setCenter(pos.x + 80, pos.y, { duration: 300, zoom: reactFlow.getZoom() });
      }
    }
  }, [selectedEntityId, layoutPositions, reactFlow]);

  return (
    <div className="relative h-full w-full">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodeClick={handleNodeClick}
        onEdgeClick={handleEdgeClick}
        fitView
        fitViewOptions={{ padding: 0.15 }}
        minZoom={0.15}
        maxZoom={2}
        proOptions={{ hideAttribution: true }}
        defaultEdgeOptions={{ type: 'default' }}
      >
        <Background variant={BackgroundVariant.Dots} gap={24} size={1} color="#cbd8e8" />
      </ReactFlow>

      {/* Legend overlay */}
      <div className="absolute bottom-3 left-3 right-3 z-10">
        <GraphLegend />
      </div>
    </div>
  );
}

// ── Exported wrapper with ReactFlowProvider ─────────────────────────────────

export function KnowledgeGraphCanvas(props: Props) {
  return (
    <ReactFlowProvider>
      <CanvasInner {...props} />
    </ReactFlowProvider>
  );
}
