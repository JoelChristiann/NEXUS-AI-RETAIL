import { useEffect, useState } from 'react'
import { Activity, CheckCircle2, LoaderCircle, RefreshCw } from 'lucide-react'
import { api, formatCurrency, formatNumber } from '../services/api'

type Metrics = { transactions: number; units_sold: number; total_revenue: number; estimated_profit?: number; profit_margin_percent?: number; top_products: { product: string; revenue: number; units_sold: number }[] }

export default function DailyMonitor() {
  const today = new Date().toISOString().slice(0, 10)
  const [date, setDate] = useState(today)
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')

  const load = async () => {
    setBusy(true); setMessage('')
    try {
      const result = await api.dailySnapshot(date)
      setMetrics(result.metrics)
      setMessage(`Snapshot ${result.date} berhasil disimpan.`)
    } catch (err) { setMessage(err instanceof Error ? err.message : 'Snapshot gagal dibuat.') }
    finally { setBusy(false) }
  }

  useEffect(() => { void load() }, [])

  return <div className="content-stack">
    <section className="monitor-toolbar panel">
      <div><div className="eyebrow">DAILY MONITOR</div><h3>Snapshot penjualan harian</h3><p>Data difilter langsung dari transaksi selesai di database.</p></div>
      <div className="monitor-actions"><input className="text-input" type="date" value={date} onChange={(event) => setDate(event.target.value)} /><button className="button button-primary" onClick={() => void load()} disabled={busy}>{busy ? <LoaderCircle className="spin" size={15} /> : <RefreshCw size={15} />} Ambil snapshot</button></div>
    </section>
    {message && <div className="info-strip"><CheckCircle2 size={17} /><p>{message}</p></div>}
    <section className="metric-grid">
      <Metric label="Revenue" value={formatCurrency(metrics?.total_revenue ?? 0)} />
      <Metric label="Transaksi" value={formatNumber(metrics?.transactions ?? 0)} />
      <Metric label="Unit terjual" value={formatNumber(metrics?.units_sold ?? 0)} />
      <Metric label="Estimasi profit" value={formatCurrency(metrics?.estimated_profit ?? 0)} />
      <Metric label="Status" value={metrics ? 'Tersimpan' : '—'} />
    </section>
    <section className="panel"><div className="panel-heading"><div><div className="eyebrow">TOP PRODUCTS</div><h3>Produk hari itu</h3></div><Activity size={19} /></div>
      {!metrics?.top_products.length ? <div className="empty-inline">Belum ada transaksi pada tanggal ini.</div> : <div className="monitor-product-list">{metrics.top_products.map((item) => <div className="monitor-product-row" key={item.product}><strong>{item.product}</strong><span>{formatNumber(item.units_sold)} unit</span><b>{formatCurrency(item.revenue)}</b></div>)}</div>}
    </section>
  </div>
}

function Metric({ label, value }: { label: string; value: string }) { return <div className="metric-card"><span>{label}</span><strong>{value}</strong></div> }
