import type { DashboardData, EntityType } from '../types'

const defs: Array<[string, string, string, EntityType, number, number, number, number]> = [
  ['stock', 'AAPL', '$298.21', 'stock', 0, 600, 350, 58], ['options', '期权链', '10 个活跃合约', 'option', 1, 350, 235, 34],
  ['models', '定价引擎', '4 种数值方法', 'model', 1, 845, 230, 18], ['vol', '隐含波动率', '24.7%', 'risk', 1, 835, 485, 65],
  ['macro', '宏观因子', '利率 · VIX · 行业', 'factor', 1, 350, 500, 52], ['bsm', 'BSM', '解析解', 'model', 2, 1040, 135, 12],
  ['mc', 'Monte Carlo', '100K paths', 'model', 2, 1100, 260, 20], ['garch', 'GARCH(1,1)', '波动率预测', 'model', 2, 1040, 505, 28],
  ['rate', 'US 10Y', '4.50%', 'factor', 2, 165, 440, 46], ['vix', 'VIX', '波动率指数', 'risk', 2, 180, 565, 63], ['signal', '风险信号', '评分 58', 'risk', 2, 635, 625, 58],
  ['c285', 'C 285', '$19.31', 'option', 2, 125, 145, 25], ['c300', 'C 300', '$10.08', 'option', 2, 250, 115, 31], ['p285', 'P 285', '$6.43', 'option', 2, 250, 315, 38], ['p300', 'P 300', '$12.18', 'option', 2, 120, 330, 44],
]
const nodes = defs.map(([id, label, value, type, level, x, y, risk]) => ({ id, label, value, type, level, x, y, risk, category: type, color: type }))
const edgePairs: Array<[string, string, string]> = [['stock','options','派生'],['stock','models','输入定价'],['stock','vol','收益驱动'],['macro','stock','市场影响'],['models','bsm','解析估值'],['models','mc','仿真估值'],['vol','garch','条件方差'],['rate','macro','利率传导'],['vix','macro','风险溢价'],['vol','signal','风险聚合'],['stock','signal','趋势输入'],['options','c285','包含'],['options','c300','包含'],['options','p285','包含'],['options','p300','包含']]
const edges = edgePairs.map(([source, target, label], index) => ({ id: `e-${index}`, source, target, label, strength: .48 + (index % 6) * .09, highlighted: index < 3 || index === 9 }))
const price = Array.from({ length: 40 }, (_, index) => ({ date: `${index + 1}`, value: 274 + index * .55 + Math.sin(index / 2.4) * 5 }))

export const fallbackDashboard: DashboardData = {
  ticker: 'AAPL', quote: { name: 'Apple Inc.', price: 298.21, changePercent: -.22, asOf: '2026-05-14', source: '内置演示快照' },
  metrics: { nodes: nodes.length, relations: edges.length, density: 7.1, coreNodes: 5, alerts: 3 }, graph: { nodes, edges },
  series: { price, volatility: price.map((p, i) => ({ date: p.date, value: 22 + Math.sin(i / 4) * 3 + i * .05 })) },
  relationshipMix: [{ name: '定价依赖', value: 38, color: '#6c5ce7' }, { name: '市场关联', value: 27, color: '#00d5c7' }, { name: '风险传导', value: 21, color: '#ff5e7a' }, { name: '宏观影响', value: 14, color: '#ffb547' }],
  models: [{ name: 'euler_maruyama', volatility: 'SMA', rmse: .4703, mae: .4084 }, { name: 'milstein', volatility: 'SMA', rmse: .4707, mae: .4046 }, { name: 'bsm', volatility: 'SMA', rmse: .4773, mae: .4120 }],
  warnings: [{ level: 'high', title: '波动率抬升', detail: '90 日年化波动率达到 24.7%' }, { level: 'medium', title: '短期动量偏离', detail: '20 日动量 +4.8%' }, { level: 'low', title: '模型分歧可控', detail: 'SMA + Euler 在当前样本中 RMSE 最低' }],
  decision: { action: '谨慎看多', tone: 'positive', summary: '趋势保持正向，但波动率不低，建议以牛市价差替代裸多。', confidence: 86 },
  analysis: { annualVolatility: 24.7, momentum20d: 4.8, riskScore: 58, confidence: 86 },
}

const tickerProfiles: Record<string, { name: string; price: number; change: number; volatility: number; momentum: number; risk: number; sector: string }> = {
  AAPL: { name: 'Apple Inc.', price: 298.21, change: -.22, volatility: 24.7, momentum: 4.8, risk: 58, sector: '消费电子' },
  MSFT: { name: 'Microsoft Corp.', price: 487.15, change: .84, volatility: 21.3, momentum: 3.1, risk: 46, sector: '云计算' },
  NVDA: { name: 'NVIDIA Corp.', price: 189.72, change: 1.46, volatility: 38.6, momentum: 7.2, risk: 72, sector: '半导体' },
  TSLA: { name: 'Tesla Inc.', price: 421.31, change: -1.18, volatility: 52.4, momentum: -5.7, risk: 81, sector: '新能源车' },
  SPY: { name: 'SPDR S&P 500 ETF', price: 673.62, change: .31, volatility: 16.8, momentum: 2.4, risk: 35, sector: '大盘指数' },
}

/** Build a complete ticker-specific offline snapshot when the API is unavailable. */
export function dashboardForTicker(symbol: string): DashboardData {
  const ticker = symbol.toUpperCase()
  const profile = tickerProfiles[ticker] || {
    name: ticker,
    price: 100 + ticker.split('').reduce((sum, char) => sum + char.charCodeAt(0), 0) % 300,
    change: 0,
    volatility: 28,
    momentum: 0,
    risk: 55,
    sector: '美股市场',
  }
  const strikes = [0.95, 1, 0.95, 1].map((ratio) => Math.round(profile.price * ratio / 5) * 5)
  const optionIds = ['c285', 'c300', 'p285', 'p300']
  const graphNodes = fallbackDashboard.graph.nodes.map((node) => {
    if (node.id === 'stock') return { ...node, label: ticker, value: `$${profile.price.toFixed(2)}`, risk: profile.risk }
    if (node.id === 'vol') return { ...node, value: `${profile.volatility.toFixed(1)}%`, risk: Math.min(95, profile.risk + 7) }
    if (node.id === 'signal') return { ...node, value: `评分 ${profile.risk}`, risk: profile.risk }
    if (node.id === 'macro') return { ...node, value: `利率 · VIX · ${profile.sector}` }
    const optionIndex = optionIds.indexOf(node.id)
    if (optionIndex >= 0) {
      const side = optionIndex < 2 ? 'C' : 'P'
      const strike = strikes[optionIndex]
      const optionValue = Math.max(2.5, Math.abs(profile.price - strike) * .36 + profile.volatility * .19)
      return { ...node, label: `${side} ${strike}`, value: `$${optionValue.toFixed(2)}`, risk: Math.min(92, profile.risk - 18 + optionIndex * 7) }
    }
    return { ...node }
  })
  const tickerSeed = ticker.split('').reduce((sum, char) => sum + char.charCodeAt(0), 0)
  const tickerPrice = Array.from({ length: 40 }, (_, index) => {
    const trend = .91 + index / 39 * .09
    const wave = Math.sin(index / 2.8 + tickerSeed) * .012
    return { date: `${index + 1}`, value: Number((profile.price * (trend + wave)).toFixed(2)) }
  })
  const action = profile.risk >= 70 ? '降低方向敞口' : profile.momentum > 2 ? '谨慎看多' : '中性观察'
  return {
    ...fallbackDashboard,
    ticker,
    quote: { name: profile.name, price: profile.price, changePercent: profile.change, asOf: '离线快照', source: `${ticker} 离线演示数据` },
    graph: { nodes: graphNodes, edges: fallbackDashboard.graph.edges.map((edge) => ({ ...edge })) },
    series: { price: tickerPrice, volatility: tickerPrice.map((point, index) => ({ date: point.date, value: Number((profile.volatility + Math.sin(index / 4) * 2.8).toFixed(2)) })) },
    warnings: [
      { level: profile.risk >= 70 ? 'high' : 'medium', title: '波动率监测', detail: `90 日年化波动率 ${profile.volatility.toFixed(1)}%` },
      { level: 'medium', title: '短期动量', detail: `20 日动量 ${profile.momentum >= 0 ? '+' : ''}${profile.momentum.toFixed(1)}%` },
      { level: 'low', title: '模型分歧可控', detail: 'SMA + Euler 在当前样本中 RMSE 最低' },
    ],
    decision: { ...fallbackDashboard.decision, action, summary: profile.risk >= 70 ? '风险信号偏强，建议使用价差结构控制尾部损失。' : '趋势与风险处于可控区间，建议结合期权价差管理方向暴露。' },
    analysis: { annualVolatility: profile.volatility, momentum20d: profile.momentum, riskScore: profile.risk, confidence: 86 },
  }
}
