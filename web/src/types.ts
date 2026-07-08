export type EntityType = 'stock' | 'option' | 'model' | 'factor' | 'risk'
export type LayoutMode = 'force' | 'tree' | 'radial'

export interface GraphNodeData {
  id: string
  label: string
  value: string
  type: EntityType
  level: number
  x: number
  y: number
  risk: number
  category: string
  color: string
}

export interface GraphEdgeData {
  id: string
  source: string
  target: string
  label: string
  strength: number
  highlighted: boolean
}

export interface DashboardData {
  ticker: string
  quote: { name: string; price: number; changePercent: number; asOf: string; source: string }
  metrics: { nodes: number; relations: number; density: number; coreNodes: number; alerts: number }
  graph: { nodes: GraphNodeData[]; edges: GraphEdgeData[] }
  series: { price: Array<{ date: string; value: number }>; volatility: Array<{ date: string; value: number }> }
  relationshipMix: Array<{ name: string; value: number; color: string }>
  models: Array<{ name: string; volatility: string; rmse: number; mae: number }>
  warnings: Array<{ level: string; title: string; detail: string }>
  decision: { action: string; tone: string; summary: string; confidence: number }
  analysis: { annualVolatility: number; momentum20d: number; riskScore: number; confidence: number }
}
