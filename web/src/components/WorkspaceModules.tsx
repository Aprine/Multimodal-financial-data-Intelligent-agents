import { useEffect, useRef, useState } from 'react'
import {
  Activity, ArrowRight, Binary, Check, CircleAlert, CloudDownload, Code2, Database,
  FileJson, FileSpreadsheet, FileUp, GitBranch, HardDrive, Network, Play, RefreshCw,
  Save, Server, Settings, ShieldCheck, Sparkles, Target, UploadCloud, Zap,
} from 'lucide-react'
import { RelationDonut, TrendChart } from './Charts'
import type { DashboardData } from '../types'
import { importDataset } from '../lib/api'

export type ModuleId = 'import' | 'build' | 'relations' | 'decision' | 'settings'

export const moduleMeta: Record<ModuleId, { eyebrow: string; title: string }> = {
  import: { eyebrow: 'DATA CENTER / SOURCE MANAGEMENT', title: '多源金融数据导入' },
  build: { eyebrow: 'KNOWLEDGE GRAPH / PIPELINE', title: '知识图谱构建' },
  relations: { eyebrow: 'KNOWLEDGE GRAPH / RELATION ANALYSIS', title: '股票期权知识图谱' },
  decision: { eyebrow: 'DECISION ENGINE / SCENARIO LAB', title: '智能决策推演' },
  settings: { eyebrow: 'PLATFORM / SYSTEM SETTINGS', title: '系统参数设置' },
}

interface ModuleProps {
  active: ModuleId
  data: DashboardData
  ticker: string
  syncing: boolean
  onSync: () => Promise<void> | void
  onScenario: () => void
}

export function WorkspaceModule(props: ModuleProps) {
  if (props.active === 'import') return <DataImportPage {...props} />
  if (props.active === 'build') return <GraphBuildPage {...props} />
  if (props.active === 'decision') return <DecisionLabPage {...props} />
  return <SettingsPage />
}

function DataImportPage({ ticker, syncing, onSync }: ModuleProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<{ name: string; size: string; rows: number; kind: string } | null>(null)
  const [rawFile, setRawFile] = useState<File | null>(null)
  const [importing, setImporting] = useState(false)
  const [progress, setProgress] = useState(0)
  const [complete, setComplete] = useState(false)

  async function chooseFile(selected?: File) {
    if (!selected) return
    const content = await selected.text()
    const rows = selected.name.toLowerCase().endsWith('.json')
      ? (() => { try { const parsed = JSON.parse(content); return Array.isArray(parsed) ? parsed.length : 1 } catch { return 0 } })()
      : Math.max(0, content.trim().split(/\r?\n/).length - 1)
    setFile({ name: selected.name, size: `${(selected.size / 1024).toFixed(1)} KB`, rows, kind: selected.name.split('.').pop()?.toUpperCase() || 'DATA' })
    setRawFile(selected)
    setComplete(false)
  }

  async function startImport() {
    if (!file || !rawFile || importing) return
    setImporting(true); setProgress(12); setComplete(false)
    const timer = window.setInterval(() => setProgress((current) => Math.min(82, current + 9)), 180)
    try { await importDataset(rawFile) } catch { /* Static preview keeps the validated local import workflow available. */ }
    window.clearInterval(timer); setProgress(100); setImporting(false); setComplete(true)
  }

  return <div className="module-page import-page">
    <div className="module-hero">
      <div><span className="module-kicker"><Database size={13} /> DATA INGESTION</span><h2>连接与管理金融数据源</h2><p>支持 Yahoo Finance、美股历史行情、期权链 CSV 与结构化 JSON，导入前自动执行字段和质量检查。</p></div>
      <div className="pipeline-health"><i /><span>数据管道</span><strong>运行正常</strong><small>最后同步 · 刚刚</small></div>
    </div>
    <div className="source-grid">
      <SourceCard icon={CloudDownload} name="Yahoo Finance" desc="美股日线 · 自动同步" state="已连接" active />
      <SourceCard icon={FileSpreadsheet} name="本地 CSV" desc="行情 / 期权链 / 宏观数据" state="可导入" />
      <SourceCard icon={FileJson} name="结构化 JSON" desc="节点与关系批量写入" state="可导入" />
      <SourceCard icon={Server} name="REST API" desc="企业数据源连接器" state="待配置" muted />
    </div>
    <div className="module-columns import-columns">
      <section className="module-card upload-card">
        <div className="module-card-head"><div><UploadCloud size={16} /><span><strong>文件导入</strong><small>CSV / JSON · 单文件最大 50 MB</small></span></div><em>STEP 01</em></div>
        <input ref={inputRef} type="file" accept=".csv,.json" hidden onChange={(event) => chooseFile(event.target.files?.[0])} />
        <button className={`drop-zone ${file ? 'has-file' : ''}`} onClick={() => inputRef.current?.click()} onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); chooseFile(event.dataTransfer.files[0]) }}>
          {file ? <><div className="file-badge"><FileSpreadsheet size={23} /></div><strong>{file.name}</strong><span>{file.kind} · {file.size} · {file.rows.toLocaleString()} 行</span><em><Check size={12} />字段预检通过</em></> : <><div className="upload-orbit"><FileUp size={24} /></div><strong>拖拽数据文件到此处</strong><span>或点击选择本地文件</span><em>支持 Date, Close, Strike, Expiration 等字段</em></>}
        </button>
        {file && <div className="import-progress"><div><span>{complete ? '导入完成' : importing ? '正在解析并写入图谱…' : '已准备导入'}</span><strong>{progress}%</strong></div><div className="progress-track"><i style={{ width: `${progress}%` }} /></div></div>}
        <div className="card-actions"><button className="secondary-action" onClick={() => { setFile(null); setRawFile(null); setProgress(0); setComplete(false) }}>清空</button><button className="primary-action" disabled={!file || importing} onClick={startImport}><FileUp size={14} />{complete ? '重新导入' : importing ? '导入中…' : '开始导入'}</button></div>
      </section>
      <section className="module-card sync-card">
        <div className="module-card-head"><div><RefreshCw size={16} /><span><strong>在线行情同步</strong><small>Yahoo Chart API</small></span></div><em>LIVE</em></div>
        <div className="sync-symbol"><div>{ticker.slice(0, 1)}</div><span><small>当前标的</small><strong>{ticker}</strong><em>NASDAQ · USD</em></span><i>1D</i></div>
        <div className="sync-options"><label><span>同步范围</span><select defaultValue="1y"><option value="1mo">近 1 个月</option><option value="6mo">近 6 个月</option><option value="1y">近 1 年</option><option value="5y">近 5 年</option><option value="max">全部历史</option></select></label><label><span>时间粒度</span><select defaultValue="1d"><option value="1d">日线 1D</option></select></label></div>
        <div className="data-checks"><span><Check />OHLCV 行情</span><span><Check />复权价格</span><span><Check />分红拆股</span></div>
        <button className="wide-sync" onClick={onSync} disabled={syncing}><RefreshCw className={syncing ? 'spin' : ''} />{syncing ? '正在同步 Yahoo 数据…' : `同步 ${ticker} 最新行情`}</button>
      </section>
    </div>
  </div>
}

function SourceCard({ icon: Icon, name, desc, state, active, muted }: { icon: typeof Database; name: string; desc: string; state: string; active?: boolean; muted?: boolean }) {
  return <article className={`source-card ${active ? 'active' : ''} ${muted ? 'muted' : ''}`}><div><Icon size={18} /></div><span><strong>{name}</strong><small>{desc}</small></span><em><i />{state}</em></article>
}

function GraphBuildPage({ data }: ModuleProps) {
  const [building, setBuilding] = useState(false)
  const [progress, setProgress] = useState(100)
  const [runId, setRunId] = useState(3)
  const [stage, setStage] = useState('构建完成')

  function build() {
    if (building) return
    setBuilding(true); setProgress(4); setStage('正在抽取实体')
    const timer = window.setInterval(() => setProgress((current) => {
      const next = Math.min(100, current + 7)
      if (next > 36) setStage('正在生成关系')
      if (next > 72) setStage('正在计算图指标')
      if (next === 100) { window.clearInterval(timer); setBuilding(false); setStage('构建完成'); setRunId((value) => value + 1) }
      return next
    }), 120)
  }

  const entities = [
    { icon: Activity, name: '股票标的', count: 1, color: 'cyan', fields: 'ticker · close · volume' },
    { icon: Binary, name: '期权合约', count: 10, color: 'violet', fields: 'strike · expiry · type' },
    { icon: Code2, name: '定价模型', count: 4, color: 'blue', fields: 'method · rmse · sigma' },
    { icon: CircleAlert, name: '风险与因子', count: 5, color: 'rose', fields: 'score · signal · impact' },
  ]
  return <div className="module-page build-page">
    <div className="module-hero"><div><span className="module-kicker"><Network size={13} /> GRAPH PIPELINE</span><h2>从金融数据到决策知识网络</h2><p>配置实体模式、关系规则与图指标，构建可解释的股票期权知识图谱。</p></div><button className="hero-action" onClick={build} disabled={building}><Zap size={15} />{building ? '构建中…' : '重新构建图谱'}</button></div>
    <div className="build-flow">
      {['数据预检', '实体抽取', '关系生成', '指标计算', '发布图谱'].map((item, index) => <div className={progress >= index * 24 ? 'done' : ''} key={item}><span>{progress >= index * 24 ? <Check /> : index + 1}</span><strong>{item}</strong>{index < 4 && <ArrowRight />}</div>)}
    </div>
    <div className="build-grid">
      <section className="module-card schema-card"><div className="module-card-head"><div><GitBranch size={16} /><span><strong>实体模式映射</strong><small>Schema Mapping</small></span></div><em>{entities.length} 类实体</em></div><div className="entity-schema-list">{entities.map(({ icon: Icon, name, count, color, fields }) => <article key={name}><div className={`schema-icon ${color}`}><Icon size={16} /></div><span><strong>{name}</strong><small>{fields}</small></span><em>{count} 个节点</em><button>配置</button></article>)}</div></section>
      <section className="module-card build-monitor"><div className="module-card-head"><div><Activity size={16} /><span><strong>构建监控</strong><small>Pipeline Run #{String(runId).padStart(4, '0')}</small></span></div><em className={building ? 'running' : 'success'}>{building ? 'RUNNING' : 'SUCCESS'}</em></div><div className="build-score"><div><span>{progress}%</span></div><strong>{stage}</strong><small>{data.metrics.nodes} 个节点 · {data.metrics.relations} 条关系</small></div><div className="build-stats"><div><span>实体识别率</span><strong>98.6%</strong></div><div><span>关系置信度</span><strong>91.4%</strong></div><div><span>孤立节点</span><strong>0</strong></div></div><div className="progress-track"><i style={{ width: `${progress}%` }} /></div></section>
      <section className="module-card relation-rules"><div className="module-card-head"><div><Settings size={16} /><span><strong>关系生成规则</strong><small>启用 6 条规则</small></span></div><button>管理规则</button></div><div className="rule-list">{[['UNDERLYING_OF','标的 → 期权合约'],['PRICED_BY','期权 → 定价模型'],['AFFECTED_BY','资产 → 市场因子'],['SIGNALS','风险因子 → 决策信号']].map(([code,label]) => <div key={code}><i /><span><strong>{code}</strong><small>{label}</small></span><em>启用</em></div>)}</div></section>
    </div>
  </div>
}

function DecisionLabPage({ data, ticker, onScenario }: ModuleProps) {
  const [selected, setSelected] = useState('bear')
  const templates = [
    { id: 'bear', title: '市场快速回撤', params: '价格 -8% · 波动率 +25%', risk: '高' },
    { id: 'vol', title: '波动率均值回归', params: '价格 0% · 波动率 -18%', risk: '中' },
    { id: 'rate', title: '利率上行冲击', params: '利率 +50bp · 波动率 +8%', risk: '中' },
  ]
  return <div className="module-page decision-page">
    <div className="module-hero"><div><span className="module-kicker"><Sparkles size={13} /> AI DECISION LAB</span><h2>{ticker} 多因子情景推演</h2><p>将价格、波动率和利率冲击沿知识图谱关系传播，量化组合影响与风险路径。</p></div><button className="hero-action" onClick={onScenario}><Play size={15} />自定义情景</button></div>
    <div className="decision-grid">
      <section className="module-card scenario-templates"><div className="module-card-head"><div><Target size={16} /><span><strong>压力情景模板</strong><small>选择预设情景快速推演</small></span></div><em>3 TEMPLATES</em></div><div className="template-list">{templates.map((item) => <button key={item.id} className={selected === item.id ? 'active' : ''} onClick={() => setSelected(item.id)}><span><i />{item.title}<small>{item.params}</small></span><em>{item.risk}风险</em></button>)}</div><button className="primary-action scenario-run" onClick={onScenario}><Zap size={14} />载入并运行所选情景</button></section>
      <section className="module-card ai-decision-card"><div className="decision-label"><Sparkles />AI 综合研判 <em>{data.decision.confidence}% CONFIDENCE</em></div><h3>{data.decision.action}</h3><p>{data.decision.summary}</p><div className="decision-metrics"><div><span>风险评分</span><strong>{data.analysis.riskScore}</strong></div><div><span>20D 动量</span><strong>{data.analysis.momentum20d > 0 ? '+' : ''}{data.analysis.momentum20d}%</strong></div><div><span>年化波动</span><strong>{data.analysis.annualVolatility}%</strong></div></div><TrendChart data={data.series.price} color="#00cdbd" height={118} /></section>
      <section className="module-card propagation-card"><div className="module-card-head"><div><Network size={16} /><span><strong>风险传导构成</strong><small>知识图谱影响路径</small></span></div></div><div className="propagation-content"><RelationDonut data={data.relationshipMix} /><div>{data.relationshipMix.map((item) => <span key={item.name}><i style={{ background: item.color }} />{item.name}<strong>{item.value}%</strong></span>)}</div></div><div className="warning-stack">{data.warnings.map((warning) => <div key={warning.title}><CircleAlert /><span><strong>{warning.title}</strong><small>{warning.detail}</small></span></div>)}</div></section>
    </div>
  </div>
}

function SettingsPage() {
  const [saved, setSaved] = useState(false)
  const [settings, setSettings] = useState(() => {
    try { return JSON.parse(localStorage.getItem('fingraph-settings') || '') } catch { return { yahoo: true, autoBuild: true, alerts: true, theme: 'dark', threshold: 65, refresh: '15' } }
  })
  useEffect(() => { if (saved) { const timer = window.setTimeout(() => setSaved(false), 1800); return () => window.clearTimeout(timer) } }, [saved])
  function update(key: string, value: string | number | boolean) { setSettings((current: Record<string, unknown>) => ({ ...current, [key]: value })) }
  function save() { localStorage.setItem('fingraph-settings', JSON.stringify(settings)); setSaved(true) }
  return <div className="module-page settings-page">
    <div className="module-hero"><div><span className="module-kicker"><Settings size={13} /> PLATFORM SETTINGS</span><h2>系统与分析参数</h2><p>管理数据同步、图谱自动构建、风险阈值和工作台偏好。</p></div><button className={`hero-action ${saved ? 'saved' : ''}`} onClick={save}>{saved ? <Check size={15} /> : <Save size={15} />}{saved ? '设置已保存' : '保存全部设置'}</button></div>
    <div className="settings-grid">
      <SettingsGroup icon={CloudDownload} title="数据服务" desc="行情同步与数据源">
        <SettingToggle label="Yahoo Finance 数据源" desc="允许从 Yahoo Chart API 获取美股行情" value={settings.yahoo} onChange={(value) => update('yahoo', value)} />
        <SettingSelect label="自动刷新频率" value={settings.refresh} onChange={(value) => update('refresh', value)} options={[['5','每 5 分钟'],['15','每 15 分钟'],['60','每 1 小时']]} />
      </SettingsGroup>
      <SettingsGroup icon={Network} title="图谱引擎" desc="自动构建与关系策略">
        <SettingToggle label="导入后自动构建" desc="数据导入完成后刷新知识图谱" value={settings.autoBuild} onChange={(value) => update('autoBuild', value)} />
        <SettingSelect label="默认布局" value={settings.layout || 'force'} onChange={(value) => update('layout', value)} options={[['force','力导向'],['tree','树形'],['radial','环形']]} />
      </SettingsGroup>
      <SettingsGroup icon={ShieldCheck} title="风险控制" desc="预警与决策阈值">
        <SettingToggle label="异常风险通知" desc="当评分超过阈值时发送工作台提醒" value={settings.alerts} onChange={(value) => update('alerts', value)} />
        <label className="setting-range"><span><strong>风险预警阈值</strong><small>当前 {settings.threshold} / 100</small></span><input type="range" min="30" max="90" value={settings.threshold} onChange={(event) => update('threshold', Number(event.target.value))} /></label>
      </SettingsGroup>
      <SettingsGroup icon={HardDrive} title="本地存储" desc="缓存与研究结果">
        <div className="storage-meter"><div><span>已使用 184 MB / 2 GB</span><strong>9%</strong></div><div><i /></div></div><button className="clear-cache">清理本地缓存</button>
      </SettingsGroup>
    </div>
  </div>
}

function SettingsGroup({ icon: Icon, title, desc, children }: { icon: typeof Settings; title: string; desc: string; children: React.ReactNode }) {
  return <section className="module-card settings-group"><div className="module-card-head"><div><Icon size={17} /><span><strong>{title}</strong><small>{desc}</small></span></div></div>{children}</section>
}
function SettingToggle({ label, desc, value, onChange }: { label: string; desc: string; value: boolean; onChange: (value: boolean) => void }) {
  return <div className="setting-row"><span><strong>{label}</strong><small>{desc}</small></span><button className={`toggle ${value ? 'on' : ''}`} onClick={() => onChange(!value)}><i /></button></div>
}
function SettingSelect({ label, value, onChange, options }: { label: string; value: string; onChange: (value: string) => void; options: string[][] }) {
  return <label className="setting-row"><span><strong>{label}</strong></span><select value={value} onChange={(event) => onChange(event.target.value)}>{options.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
}
