import { useEffect, useMemo, useState } from 'react'
import {
  Activity, Bell, Binary, Boxes, ChevronDown, ChevronLeft, ChevronRight, CircleAlert, CloudDownload,
  Database, FileUp, Filter, GitBranch, Hexagon, LayoutDashboard, Network, PanelLeftClose, Play,
  RefreshCw, Search, Settings, ShieldCheck, SlidersHorizontal, Sparkles, Target, X, Zap,
} from 'lucide-react'
import KnowledgeGraph from './components/KnowledgeGraph'
import { RelationDonut, TrendChart } from './components/Charts'
import { moduleMeta, WorkspaceModule, type ModuleId } from './components/WorkspaceModules'
import { dashboardForTicker, fallbackDashboard } from './data/fallback'
import { getDashboard, runScenario, syncMarket } from './lib/api'
import type { DashboardData, EntityType, GraphNodeData, LayoutMode } from './types'

const menuItems = [
  { id: 'import' as ModuleId, label: '数据导入', icon: FileUp },
  { id: 'build' as ModuleId, label: '图谱构建', icon: Network },
  { id: 'relations' as ModuleId, label: '关系分析', icon: GitBranch },
  { id: 'decision' as ModuleId, label: '决策推演', icon: Target },
  { id: 'settings' as ModuleId, label: '系统设置', icon: Settings },
]
type EntityVisualMeta = { id: EntityType; label: string; taxonomy: string; color: string }
const entityMeta: EntityVisualMeta[] = [
  { id: 'stock', label: '股票标的', taxonomy: 'Company', color: '#D7E3FC' },
  { id: 'option', label: '期权合约', taxonomy: 'Activity', color: '#FFE5D0' },
  { id: 'model', label: '定价模型', taxonomy: 'AI model', color: '#C8F7DC' },
  { id: 'factor', label: '市场因子', taxonomy: 'Concept', color: '#E9ECEF' },
  { id: 'risk', label: '风险信号', taxonomy: 'Chunk', color: '#F8D7DA' },
]
const tickers = ['AAPL', 'MSFT', 'NVDA', 'TSLA', 'SPY']
const layouts: Array<{ id: LayoutMode; label: string }> = [{ id: 'force', label: '力导向' }, { id: 'tree', label: '树形' }, { id: 'radial', label: '环形' }]

export default function App() {
  const [collapsed, setCollapsed] = useState(false)
  const [activeModule, setActiveModule] = useState<ModuleId>('relations')
  const [ticker, setTicker] = useState('AAPL')
  const [tickerOpen, setTickerOpen] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchOpen, setSearchOpen] = useState(false)
  const [data, setData] = useState<DashboardData>(fallbackDashboard)
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)
  const [notice, setNotice] = useState('正在连接分析引擎…')
  const [selected, setSelected] = useState<GraphNodeData | null>(fallbackDashboard.graph.nodes[0])
  const [entityTypes, setEntityTypes] = useState<EntityType[]>(['stock', 'option', 'model', 'factor', 'risk'])
  const [highlightType, setHighlightType] = useState<EntityType | null>(null)
  const [threshold, setThreshold] = useState(.42)
  const [layout, setLayout] = useState<LayoutMode>('force')
  const [tab, setTab] = useState<'graph' | 'models'>('graph')
  const [scenarioOpen, setScenarioOpen] = useState(false)
  const [scenarioLoading, setScenarioLoading] = useState(false)
  const [scenarioResult, setScenarioResult] = useState<{ portfolioImpact: number; riskLevel: string; shockedSpot: number } | null>(null)
  const [spotShock, setSpotShock] = useState(-5)
  const [volShock, setVolShock] = useState(10)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setSelected(null)
    getDashboard(ticker, controller.signal)
      .then((payload) => { setData(payload); setSelected(payload.graph.nodes[0]); setNotice(`${payload.quote.source} · ${payload.quote.asOf}`) })
      .catch(() => { const snapshot = dashboardForTicker(ticker); setData(snapshot); setSelected(snapshot.graph.nodes[0]); setNotice(`${ticker} · API 未连接，使用该标的离线快照`) })
      .finally(() => setLoading(false))
    return () => controller.abort()
  }, [ticker])

  const selectedRelations = useMemo(() => selected ? data.graph.edges.filter((edge) => edge.source === selected.id || edge.target === selected.id) : [], [data, selected])
  const filteredRelations = useMemo(() => data.graph.edges.filter((edge) => edge.strength >= threshold).length, [data, threshold])
  const entityCounts = useMemo(() => entityMeta.reduce((counts, entity) => {
    counts[entity.id] = data.graph.nodes.filter((node) => node.type === entity.id).length
    return counts
  }, {} as Record<EntityType, number>), [data.graph.nodes])
  const searchResults = useMemo(() => {
    const query = searchQuery.trim().toLowerCase()
    if (!query) return []
    const tickerResults = tickers
      .filter((item) => item.toLowerCase().includes(query))
      .map((item) => ({ kind: 'ticker' as const, id: item, label: item, detail: item === ticker ? '当前标的' : '切换并重建图谱' }))
    const nodeResults = data.graph.nodes
      .filter((node) => `${node.label} ${node.value} ${node.category}`.toLowerCase().includes(query))
      .map((node) => ({ kind: 'node' as const, id: node.id, label: node.label, detail: `${node.category} · ${node.value}` }))
    const edgeResults = data.graph.edges
      .filter((edge) => edge.label.toLowerCase().includes(query))
      .map((edge) => {
        const source = data.graph.nodes.find((node) => node.id === edge.source)?.label || edge.source
        const target = data.graph.nodes.find((node) => node.id === edge.target)?.label || edge.target
        return { kind: 'edge' as const, id: edge.id, nodeId: edge.source, label: edge.label, detail: `${source} → ${target}` }
      })
    return [...tickerResults, ...nodeResults, ...edgeResults].slice(0, 8)
  }, [searchQuery, data, ticker])

  function toggleEntity(type: EntityType) {
    setEntityTypes((current) => current.includes(type) ? (current.length === 1 ? current : current.filter((item) => item !== type)) : [...current, type])
  }

  useEffect(() => {
    if (highlightType && !entityTypes.includes(highlightType)) setHighlightType(null)
  }, [entityTypes, highlightType])

  function chooseSearchResult(result: (typeof searchResults)[number]) {
    if (result.kind === 'ticker') {
      setTicker(result.id)
    } else {
      const nodeId = result.kind === 'node' ? result.id : result.nodeId
      const node = data.graph.nodes.find((item) => item.id === nodeId)
      if (node) setSelected(node)
    }
    setActiveModule('relations')
    setSearchQuery('')
    setSearchOpen(false)
    setTickerOpen(false)
  }

  async function handleSync() {
    setSyncing(true); setNotice(`正在从 Yahoo Finance 同步 ${ticker}…`)
    try {
      const result = await syncMarket(ticker)
      const payload = await getDashboard(ticker)
      setData(payload); setNotice(`已同步 ${result.rows} 条行情 · ${result.asOf}`)
    } catch (error) {
      setNotice(error instanceof Error ? `同步失败：${error.message}` : '同步失败，请检查网络')
    } finally { setSyncing(false) }
  }

  async function handleScenario() {
    setScenarioLoading(true)
    try { setScenarioResult(await runScenario(ticker, spotShock / 100, volShock / 100)) }
    catch { setScenarioResult({ portfolioImpact: spotShock * .72 - volShock * .11, riskLevel: spotShock < -6 ? '高' : '中', shockedSpot: data.quote.price * (1 + spotShock / 100) }) }
    finally { setScenarioLoading(false) }
  }

  return (
    <main className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`}>
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><Hexagon size={27} /><Network size={14} /></div>{!collapsed && <div><strong>FinGraph</strong><span>INTELLIGENCE</span></div>}</div>
        <button className="collapse-btn" onClick={() => setCollapsed(!collapsed)} aria-label="折叠导航">{collapsed ? <ChevronRight size={15} /> : <ChevronLeft size={15} />}</button>
        <nav className="main-nav">
          <p className="nav-caption">{collapsed ? '·' : '工作台'}</p>
          {menuItems.map(({ id, label, icon: Icon }) => <button className={`nav-item ${activeModule === id ? 'active' : ''}`} key={id} title={label} aria-label={label} onClick={() => { setActiveModule(id); setTickerOpen(false) }}><Icon size={18} /><span>{label}</span>{activeModule === id && <i />}</button>)}
        </nav>
        <div className="sidebar-insight">
          <div className="insight-icon"><Sparkles size={17} /></div>
          {!collapsed && <><span>AI 决策引擎</span><strong>模型服务正常</strong><small><i /> ONLINE</small></>}
        </div>
        <div className="sidebar-user"><div className="avatar">Q</div>{!collapsed && <div><strong>Quant Analyst</strong><span>研究员 · Pro</span></div>}</div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="page-heading"><div><span className="eyebrow">{moduleMeta[activeModule].eyebrow}</span><h1>{moduleMeta[activeModule].title}</h1></div><span className="version-pill"><i /> LIVE · v1.0</span></div>
          <div className="top-actions">
            <div className="search-wrap">
              <label className="search-box"><Search size={15} /><input value={searchQuery} onFocus={() => setSearchOpen(true)} onChange={(event) => { setSearchQuery(event.target.value); setSearchOpen(true) }} onKeyDown={(event) => { if (event.key === 'Enter' && searchResults[0]) chooseSearchResult(searchResults[0]); if (event.key === 'Escape') setSearchOpen(false) }} placeholder="搜索节点、关系或标的" /></label>
              {searchOpen && searchQuery.trim() && <div className="search-results">
                <div className="search-result-head"><span>全局搜索</span><em>{searchResults.length} 个结果</em></div>
                {searchResults.length ? searchResults.map((result) => <button key={`${result.kind}-${result.id}`} onMouseDown={(event) => event.preventDefault()} onClick={() => chooseSearchResult(result)}><i className={result.kind}><SearchResultIcon kind={result.kind} /></i><span><strong>{result.label}</strong><small>{result.detail}</small></span><em>{result.kind === 'ticker' ? '标的' : result.kind === 'node' ? '节点' : '关系'}</em></button>) : <div className="search-empty">未找到匹配结果</div>}
              </div>}
            </div>
            <div className="ticker-picker">
              <button onClick={() => setTickerOpen(!tickerOpen)}><span className="ticker-logo">{ticker.slice(0, 1)}</span><span><small>当前标的</small><strong>{ticker}</strong></span><ChevronDown size={14} /></button>
              {tickerOpen && <div className="ticker-menu">{tickers.map((item) => <button key={item} className={ticker === item ? 'active' : ''} onClick={() => { setTicker(item); setTickerOpen(false) }}>{item}<span>{item === ticker ? '当前' : '美股'}</span></button>)}</div>}
            </div>
            <button className="icon-button" aria-label="消息"><Bell size={17} /><i /></button>
            <button className="sync-button" onClick={handleSync} disabled={syncing}><RefreshCw size={15} className={syncing ? 'spin' : ''} />{syncing ? '同步中' : '同步行情'}</button>
          </div>
        </header>

        <div className="metric-strip">
          <MetricCard icon={Boxes} label="节点总数" value={data.metrics.nodes} suffix="个" delta="+12.4%" color="violet" />
          <MetricCard icon={GitBranch} label="关系总数" value={data.metrics.relations} suffix="条" delta={`${filteredRelations} 可见`} color="cyan" />
          <MetricCard icon={Network} label="关系密度" value={data.metrics.density} suffix="%" delta="健康" color="blue" />
          <MetricCard icon={Target} label="核心节点" value={data.metrics.coreNodes} suffix="个" delta="中心度 > 0.7" color="amber" />
          <MetricCard icon={CircleAlert} label="异常预警" value={data.metrics.alerts} suffix="项" delta="需关注" color="rose" alert />
        </div>

        {activeModule === 'relations' ? <div className="content-grid">
          <aside className="filter-panel panel">
            <div className="panel-heading"><div><Filter size={15} /><strong>图谱筛选</strong></div><button onClick={() => { setThreshold(.42); setEntityTypes(['stock','option','model','factor','risk']); setLayout('force'); setHighlightType(null) }}>重置</button></div>
            <FilterSection title="时间范围" icon={Activity}>
              <div className="range-labels"><span>2025.06</span><strong>近 12 个月</strong><span>2026.06</span></div>
              <div className="double-range"><i /><b /><span className="thumb left" /><span className="thumb right" /></div>
              <div className="quick-ranges"><button>1M</button><button>3M</button><button>6M</button><button className="active">1Y</button></div>
            </FilterSection>
            <FilterSection title="实体类型" icon={Binary}>
              <div className="entity-list">{entityMeta.map((entity) => <button key={entity.id} className={entityTypes.includes(entity.id) ? 'checked' : ''} onClick={() => toggleEntity(entity.id)}><span className="checkbox">✓</span><i style={{ background: entity.color }} />{entity.label}<em>{entityCounts[entity.id]}</em></button>)}</div>
            </FilterSection>
            <FilterSection title="关系强度阈值" icon={SlidersHorizontal}>
              <div className="threshold-value"><span>保留强度 ≥</span><strong>{threshold.toFixed(2)}</strong></div>
              <input className="range-input" type="range" min="0.3" max="0.9" step="0.01" value={threshold} onChange={(event) => setThreshold(Number(event.target.value))} style={{ '--range': `${((threshold - .3) / .6) * 100}%` } as React.CSSProperties} />
              <div className="range-scale"><span>弱 0.30</span><span>强 0.90</span></div>
            </FilterSection>
            <FilterSection title="布局模式" icon={LayoutDashboard}>
              <div className="layout-switch">{layouts.map((item) => <button key={item.id} className={layout === item.id ? 'active' : ''} onClick={() => setLayout(item.id)}><LayoutIcon type={item.id} /><span>{item.label}</span></button>)}</div>
            </FilterSection>
            <div className="filter-summary"><ShieldCheck size={15} /><span><strong>{data.graph.nodes.filter((n) => entityTypes.includes(n.type)).length}</strong> 节点 · <strong>{filteredRelations}</strong> 关系</span></div>
          </aside>

          <section className="graph-panel panel">
            <div className="graph-toolbar">
              <div className="tabs"><button className={tab === 'graph' ? 'active' : ''} onClick={() => setTab('graph')}><Network size={14} />关系图谱</button><button className={tab === 'models' ? 'active' : ''} onClick={() => setTab('models')}><Activity size={14} />模型表现</button></div>
              <div className="quote-line"><span>{data.quote.name}</span><strong>${data.quote.price.toFixed(2)}</strong><em className={data.quote.changePercent >= 0 ? 'up' : 'down'}>{data.quote.changePercent >= 0 ? '+' : ''}{data.quote.changePercent}%</em></div>
              <div className="entity-checkboxes" aria-label="实体类型显隐">
                {entityMeta.map((entity) => <label key={entity.id} className={entityTypes.includes(entity.id) ? 'checked' : ''} style={{ '--chip': entity.color } as React.CSSProperties}>
                  <input type="checkbox" checked={entityTypes.includes(entity.id)} onChange={() => toggleEntity(entity.id)} />
                  <span className="checkbox-chip" />{entity.label}
                </label>)}
              </div>
            </div>
            {tab === 'graph' ? <KnowledgeGraph graphNodes={data.graph.nodes} graphEdges={data.graph.edges} entityTypes={entityTypes} threshold={threshold} layout={layout} selectedNodeId={selected?.id || null} highlightType={highlightType} onSelect={setSelected} /> : <ModelPerformance data={data} />}
            {loading && <div className="loading-overlay"><div className="loader"><Hexagon /><span>正在构建图谱</span></div></div>}
          </section>

          <aside className="detail-panel panel">
            <div className="panel-heading"><div><Sparkles size={15} /><strong>智能决策详情</strong></div><button className="more">•••</button></div>
            <GraphLegend entities={entityMeta} counts={entityCounts} visibleTypes={entityTypes} activeType={highlightType} onToggle={(type) => setHighlightType((current) => current === type ? null : type)} />
            {selected ? <>
              <div className="node-profile"><div className={`node-avatar ${selected.type}`}><Hexagon size={42} /><span>{selected.label.slice(0, 2)}</span><i /></div><div><span>{selected.category}</span><h2>{selected.label}</h2><small>ID · {selected.id.toUpperCase()}</small></div><button onClick={() => setSelected(null)}><X size={14} /></button></div>
              <div className="risk-card"><div className="risk-top"><div><span>综合风险评分</span><strong>{selected.risk}<small>/ 100</small></strong></div><RiskGauge value={selected.risk} /></div><div className="risk-bar"><i style={{ width: `${selected.risk}%` }} /></div><p><CircleAlert size={12} />{selected.risk >= 65 ? '风险偏高，建议降低暴露' : selected.risk >= 40 ? '风险中性，维持动态观察' : '风险较低，模型运行稳定'}</p></div>
              <div className="detail-block"><div className="block-title"><strong>节点活跃度</strong><span>近 30 日</span></div><TrendChart data={data.series.volatility.slice(-26)} color="#765dff" height={83} /></div>
              <div className="detail-block relation-block"><div className="block-title"><strong>关联关系</strong><span>{selectedRelations.length} 条</span></div><div className="relation-list">{selectedRelations.slice(0, 4).map((edge) => { const otherId = edge.source === selected.id ? edge.target : edge.source; const other = data.graph.nodes.find((n) => n.id === otherId); return <button key={edge.id} onClick={() => other && setSelected(other)}><i className={other?.type || 'model'} /><span><strong>{other?.label || otherId}</strong><small>{edge.label} · 强度 {edge.strength.toFixed(2)}</small></span><ChevronRight size={13} /></button> })}</div></div>
              <div className="detail-actions"><button onClick={() => setScenarioOpen(true)}><Play size={14} />加入决策推演</button><button><CloudDownload size={14} /></button></div>
            </> : <DecisionOverview data={data} onScenario={() => setScenarioOpen(true)} />}
          </aside>
        </div> : <WorkspaceModule active={activeModule} data={data} ticker={ticker} syncing={syncing} onSync={handleSync} onScenario={() => setScenarioOpen(true)} />}

        <footer className="statusbar">
          <div><span className="status-ok"><i />系统正常</span><span><Database size={12} />节点 <strong>{data.metrics.nodes}</strong></span><span><GitBranch size={12} />关系 <strong>{data.metrics.relations}</strong></span><span><Filter size={12} />筛选 <strong>{entityTypes.length} 类 / ≥ {threshold.toFixed(2)}</strong></span></div>
          <div><span className={loading || syncing ? 'status-loading' : ''}><RefreshCw size={12} />{loading ? '图谱加载中' : syncing ? '行情同步中' : notice}</span><span>数据源 · Yahoo Finance</span><span>延迟 <strong>28ms</strong></span></div>
        </footer>
      </section>

      {scenarioOpen && <div className="modal-backdrop" onMouseDown={(event) => event.currentTarget === event.target && setScenarioOpen(false)}><div className="scenario-modal">
        <div className="modal-head"><div><span>DECISION SIMULATION</span><h2>压力情景推演</h2></div><button onClick={() => setScenarioOpen(false)}><X /></button></div>
        <p>基于 {ticker} 当前价格、历史波动率与知识图谱风险传导关系，模拟组合冲击。</p>
        <div className="shock-grid"><label><span>标的价格冲击 <strong>{spotShock}%</strong></span><input type="range" min="-30" max="20" value={spotShock} onChange={(e) => setSpotShock(Number(e.target.value))} /></label><label><span>波动率冲击 <strong>+{volShock}%</strong></span><input type="range" min="0" max="80" value={volShock} onChange={(e) => setVolShock(Number(e.target.value))} /></label></div>
        {scenarioResult && <div className="scenario-result"><div><span>冲击后价格</span><strong>${scenarioResult.shockedSpot.toFixed(2)}</strong></div><div><span>组合影响</span><strong className={scenarioResult.portfolioImpact < 0 ? 'negative' : 'positive'}>{scenarioResult.portfolioImpact > 0 ? '+' : ''}{scenarioResult.portfolioImpact}%</strong></div><div><span>风险等级</span><strong>{scenarioResult.riskLevel}</strong></div></div>}
        <button className="run-button" onClick={handleScenario} disabled={scenarioLoading}><Zap size={16} />{scenarioLoading ? '推演计算中…' : '运行情景推演'}</button>
      </div></div>}
    </main>
  )
}

function MetricCard({ icon: Icon, label, value, suffix, delta, color, alert = false }: { icon: typeof Boxes; label: string; value: number; suffix: string; delta: string; color: string; alert?: boolean }) {
  return <article className={`metric-card ${color}`}><div className="metric-icon"><Icon size={19} /></div><div><span>{label}</span><strong>{value}<small>{suffix}</small></strong></div><em className={alert ? 'alert' : ''}>{delta}</em><i className="metric-shine" /></article>
}

function SearchResultIcon({ kind }: { kind: 'ticker' | 'node' | 'edge' }) {
  if (kind === 'ticker') return <Target size={14} />
  if (kind === 'edge') return <GitBranch size={14} />
  return <Hexagon size={14} />
}

function GraphLegend({ entities, counts, visibleTypes, activeType, onToggle }: { entities: EntityVisualMeta[]; counts: Record<EntityType, number>; visibleTypes: EntityType[]; activeType: EntityType | null; onToggle: (type: EntityType) => void }) {
  return (
    <section className="graph-legend-card">
      <div className="legend-card-head">
        <strong>实体图例</strong>
        <span>{activeType ? '已高亮筛选' : '点击高亮类型'}</span>
      </div>
      <div className="graph-legend-list">
        {entities.map((entity) => {
          const visible = visibleTypes.includes(entity.id)
          return (
            <button key={entity.id} className={`${activeType === entity.id ? 'active' : ''} ${visible ? '' : 'muted'}`} onClick={() => visible && onToggle(entity.id)} disabled={!visible}>
              <i style={{ background: entity.color }} />
              <span>{entity.label}({counts[entity.id] || 0})</span>
              <em>{entity.taxonomy}</em>
            </button>
          )
        })}
      </div>
    </section>
  )
}

function FilterSection({ title, icon: Icon, children }: { title: string; icon: typeof Activity; children: React.ReactNode }) {
  return <section className="filter-section"><h3><Icon size={13} />{title}<ChevronDown size={12} /></h3>{children}</section>
}

function LayoutIcon({ type }: { type: LayoutMode }) {
  if (type === 'tree') return <span className="layout-icon tree"><i /><i /><i /></span>
  if (type === 'radial') return <span className="layout-icon radial"><i /><i /><i /></span>
  return <span className="layout-icon force"><i /><i /><i /></span>
}

function RiskGauge({ value }: { value: number }) {
  return <div className="risk-gauge" style={{ '--risk': `${value * 1.8}deg` } as React.CSSProperties}><div><span>{value >= 65 ? '高' : value >= 40 ? '中' : '低'}</span></div></div>
}

function ModelPerformance({ data }: { data: DashboardData }) {
  return <div className="model-view"><div className="model-chart-card"><div className="model-heading"><div><span>MODEL EVALUATION</span><h3>数值定价模型表现</h3></div><em>RMSE 越低越优</em></div><div className="model-bars">{data.models.map((model, index) => <div className="model-row" key={`${model.name}-${model.volatility}`}><span className="rank">0{index + 1}</span><div className="model-name"><strong>{model.name.replace(/_/g, ' ')}</strong><small>{model.volatility} 波动率</small></div><div className="bar-track"><i style={{ width: `${Math.min(100, model.rmse * 115)}%` }} /></div><strong>{model.rmse.toFixed(4)}</strong></div>)}</div></div><div className="model-side"><div className="mini-panel"><span>最佳组合</span><strong>{data.models[0]?.volatility || 'SMA'} + {data.models[0]?.name || 'Euler'}</strong><small>样本期定价误差最低</small></div><div className="mini-panel"><span>置信度</span><strong>{data.analysis.confidence}%</strong><small>跨模型一致性良好</small></div></div></div>
}

function DecisionOverview({ data, onScenario }: { data: DashboardData; onScenario: () => void }) {
  return <div className="decision-overview"><div className={`decision-hero ${data.decision.tone}`}><Sparkles size={20} /><span>AI 综合研判</span><h2>{data.decision.action}</h2><p>{data.decision.summary}</p><div><span>置信度</span><strong>{data.decision.confidence}%</strong></div></div><div className="detail-block"><div className="block-title"><strong>关系构成</strong><span>全图</span></div><div className="mix-content"><RelationDonut data={data.relationshipMix} /><div>{data.relationshipMix.map((item) => <span key={item.name}><i style={{ background: item.color }} />{item.name}<strong>{item.value}%</strong></span>)}</div></div></div><button className="primary-decision" onClick={onScenario}><Play size={15} />启动决策推演</button></div>
}
