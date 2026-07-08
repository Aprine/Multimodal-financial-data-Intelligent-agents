import type { DashboardData } from '../types'

export async function getDashboard(ticker: string, signal?: AbortSignal): Promise<DashboardData> {
  const response = await fetch(`/api/dashboard?ticker=${encodeURIComponent(ticker)}`, { signal })
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

export async function syncMarket(ticker: string): Promise<{ rows: number; asOf: string }> {
  const response = await fetch('/api/market/sync', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticker, range: '1y' }),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

export async function importDataset(file: File): Promise<{ rows: number; columns: string[]; storedAs: string }> {
  const form = new FormData()
  form.append('file', file)
  const response = await fetch('/api/data/import', { method: 'POST', body: form })
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

export async function runScenario(ticker: string, spotShock: number, volatilityShock: number) {
  const response = await fetch('/api/analysis/scenario', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticker, spot_shock: spotShock, volatility_shock: volatilityShock, rate_shock_bps: 25 }),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json()
}

async function readError(response: Response) {
  try {
    const payload = await response.json()
    return payload.detail || `请求失败 (${response.status})`
  } catch {
    return `请求失败 (${response.status})`
  }
}
