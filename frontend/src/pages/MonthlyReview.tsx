import { useEffect, useState } from 'react'
import { BarChart3, LoaderCircle, RefreshCw } from 'lucide-react'
import { api, formatCurrency, formatNumber } from '../services/api'

type Row = { month: number; revenue: number; transactions: number; units: number }
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']

export default function MonthlyReview() {
  const [year, setYear] = useState(2026)
  const [rows, setRows] = useState<Row[]>([])
  const [busy, setBusy] = useState(false)
  const load = async () => { setBusy(true); try { const results = await Promise.all(months.map((_, index) => api.monthlyEvaluation(year, index + 1))); setRows(results.map((result) => ({ month: result.month, revenue: result.evaluation.total_revenue, transactions: result.evaluation.transactions, units: result.evaluation.units_sold }))) } finally { setBusy(false) } }
  useEffect(() => { void load() }, [])
  const max = Math.max(...rows.map((row) => row.revenue), 1)
  const highest = rows.length ? rows.reduce((a, b) => a.revenue > b.revenue ? a : b) : null
  return <div className="content-stack">
    <section className="monitor-toolbar panel"><div><div className="eyebrow">MONTHLY REVIEW</div><h3>Evaluasi performa bulanan</h3><p>Ringkasan dibuat dari data transaksi yang sudah difilter.</p></div><div className="monitor-actions"><input className="text-input year-input" type="number" value={year} onChange={(event) => setYear(Number(event.target.value))} /><button className="button button-primary" onClick={() => void load()} disabled={busy}>{busy ? <LoaderCircle className="spin" size={15} /> : <RefreshCw size={15} />} Muat evaluasi</button></div></section>
    <section className="metric-grid"><div className="metric-card"><span>Revenue tahunan</span><strong>{formatCurrency(rows.reduce((sum, row) => sum + row.revenue, 0))}</strong></div><div className="metric-card"><span>Total transaksi</span><strong>{formatNumber(rows.reduce((sum, row) => sum + row.transactions, 0))}</strong></div><div className="metric-card"><span>Bulan terbaik</span><strong>{highest ? months[highest.month - 1] : '—'}</strong></div><div className="metric-card"><span>Mode</span><strong>Database</strong></div></section>
    <section className="panel"><div className="panel-heading"><div><div className="eyebrow">REVENUE TREND</div><h3>Revenue per bulan</h3></div><BarChart3 size={19} /></div><div className="monthly-bars">{rows.map((row) => <div className="monthly-bar-item" key={row.month}><div className="bar-track"><div className="bar-fill" style={{ height: `${Math.max(4, row.revenue / max * 100)}%` }} /></div><strong>{months[row.month - 1]}</strong><small>{formatCurrency(row.revenue)}</small></div>)}</div></section>
  </div>
}
