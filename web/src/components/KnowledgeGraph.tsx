import { memo, useCallback, useEffect, useMemo } from 'react'
import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MiniMap,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react'
import type { EntityType, GraphEdgeData, GraphNodeData, LayoutMode } from '../types'

const palette: Record<EntityType, { fill: string; label: string }> = {
  stock: { fill: '#D7E3FC', label: 'Company' },
  option: { fill: '#FFE5D0', label: 'Activity' },
  model: { fill: '#C8F7DC', label: 'AI model' },
  factor: { fill: '#E9ECEF', label: 'Concept' },
  risk: { fill: '#F8D7DA', label: 'Chunk' },
}

interface VisualNodeData extends Record<string, unknown> {
  entity: GraphNodeData
  dimmed: boolean
}

const EntityNode = memo(({ data, selected }: NodeProps<Node<VisualNodeData>>) => {
  const entity = data.entity
  const meta = palette[entity.type]
  const tooltip = `${entity.label} · ${meta.label} · ${entity.category}`
  return (
    <div
      className={`graph-node level-${entity.level} ${selected ? 'is-selected' : ''} ${data.dimmed ? 'is-dimmed' : ''}`}
      title={tooltip}
      style={{ '--node-fill': meta.fill } as React.CSSProperties}
    >
      <Handle type="target" position={Position.Top} className="node-handle" />
      <div className="graph-node__body">
        <strong>{entity.label}</strong>
        <span>{meta.label}</span>
      </div>
      <Handle type="source" position={Position.Bottom} className="node-handle" />
    </div>
  )
})

EntityNode.displayName = 'EntityNode'

const nodeTypes = { entity: EntityNode }

function layoutPosition(node: GraphNodeData, mode: LayoutMode, index: number, count: number) {
  if (mode === 'force') return { x: node.x, y: node.y }
  if (mode === 'tree') {
    const sameLevelIndex = index % Math.max(1, Math.ceil(count / 3))
    return { x: 145 + sameLevelIndex * 180, y: 75 + node.level * 220 }
  }
  if (node.level === 0) return { x: 610, y: 340 }
  const angle = (index / Math.max(1, count - 1)) * Math.PI * 2 - Math.PI / 2
  const radius = node.level === 1 ? 230 : 390
  return { x: 620 + Math.cos(angle) * radius, y: 350 + Math.sin(angle) * radius }
}

interface Props {
  graphNodes: GraphNodeData[]
  graphEdges: GraphEdgeData[]
  entityTypes: EntityType[]
  threshold: number
  layout: LayoutMode
  selectedNodeId: string | null
  highlightType: EntityType | null
  onSelect: (node: GraphNodeData | null) => void
}

export default function KnowledgeGraph({ graphNodes, graphEdges, entityTypes, threshold, layout, selectedNodeId, highlightType, onSelect }: Props) {
  const visibleNodeData = useMemo(() => graphNodes.filter((node) => entityTypes.includes(node.type)), [graphNodes, entityTypes])
  const visibleIds = useMemo(() => new Set(visibleNodeData.map((node) => node.id)), [visibleNodeData])
  const visibleTypeById = useMemo(() => new Map(visibleNodeData.map((node) => [node.id, node.type])), [visibleNodeData])
  const flowNodes = useMemo<Node<VisualNodeData>[]>(
    () => visibleNodeData.map((entity, index) => ({
      id: entity.id,
      type: 'entity',
      data: { entity, dimmed: Boolean(highlightType && entity.type !== highlightType) },
      position: layoutPosition(entity, layout, index, visibleNodeData.length),
      draggable: true,
      selected: entity.id === selectedNodeId,
    })),
    [visibleNodeData, layout, selectedNodeId, highlightType],
  )
  const flowEdges = useMemo<Edge[]>(
    () => graphEdges.filter((edge) => edge.strength >= threshold && visibleIds.has(edge.source) && visibleIds.has(edge.target)).map((edge) => {
      const edgeMatchesHighlight = !highlightType || visibleTypeById.get(edge.source) === highlightType || visibleTypeById.get(edge.target) === highlightType
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        animated: false,
        style: {
          stroke: '#DEE2E6',
          strokeWidth: 1.2,
          opacity: edgeMatchesHighlight ? .7 : .16,
        },
      }
    }),
    [graphEdges, threshold, visibleIds, visibleTypeById, highlightType],
  )
  const [nodes, setNodes, onNodesChange] = useNodesState(flowNodes)
  const [edges, setEdges, onEdgesChange] = useEdgesState(flowEdges)

  useEffect(() => setNodes(flowNodes), [flowNodes, setNodes])
  useEffect(() => setEdges(flowEdges), [flowEdges, setEdges])
  const handleNodeClick = useCallback((_: React.MouseEvent, node: Node<VisualNodeData>) => onSelect(node.data.entity), [onSelect])

  return (
    <div className="graph-stage">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={handleNodeClick}
        onPaneClick={() => onSelect(null)}
        fitView
        fitViewOptions={{ padding: .12 }}
        minZoom={.38}
        maxZoom={1.8}
        selectionOnDrag
        panOnDrag={[1, 2]}
        defaultEdgeOptions={{ type: 'smoothstep' }}
        proOptions={{ hideAttribution: true }}
      >
        <Background variant={BackgroundVariant.Dots} gap={24} size={1} color="#E9ECEF" />
        <Controls showInteractive={false} position="bottom-left" />
        <MiniMap nodeColor={(node) => palette[(node.data as VisualNodeData).entity.type].fill} maskColor="rgba(248,249,250,.72)" position="bottom-right" />
      </ReactFlow>
      <div className="canvas-hint"><span /> 滚轮缩放 · 右键拖拽 · Shift 框选</div>
    </div>
  )
}
