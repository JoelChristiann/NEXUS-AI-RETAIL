import { useEffect, useState } from 'react'
import { AlertCircle, LoaderCircle, RefreshCw } from 'lucide-react'
import { api } from '../services/api'
import type { ActivityItem } from '../types/api'
import { formatDateTime } from './ApprovalCenter'

const actionLabel: Record<string, string> = {
  gemini_chat: 'Tanya agent (Gemini)',
  agent_chat_local: 'Tanya agent (lokal)',
  approval_requested: 'Approval diajukan',
  approval_approved: 'Approval disetujui',
  approval_rejected: 'Approval ditolak',
  demo_seeded: 'Data contoh dimasukkan',
  workflow_created: 'Workflow dibuat',
  workflow_failed: 'Workflow gagal',
  workflow_cancelled: 'Workflow dibatalkan',
  approval_executed: 'Ekspor dijalankan',
}

export default function ActivityLogs() {
  const [items, setItems] = useState<ActivityItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    try {
      const result = await api.listActivity()
      setItems(result.items)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat aktivitas.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [])

  return (
    <div className="content-stack">
      {error && <div className="alert-banner error"><span><AlertCircle size={17} /></span><p>{error}</p></div>}
      <section className="panel">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">AUDIT TRAIL</div>
            <h3>Riwayat aktivitas</h3>
            <p>Setiap tanya agent, pengajuan approval, dan keputusan tercatat di sini.</p>
          </div>
          <button className="button button-outline" onClick={() => void load()} disabled={loading}>
            {loading ? <LoaderCircle className="spin" size={15} /> : <RefreshCw size={15} />} Muat ulang
          </button>
        </div>
        {loading && items.length === 0 ? (
          <div className="empty-inline">Memuat aktivitas...</div>
        ) : items.length === 0 ? (
          <div className="empty-state"><strong>Belum ada aktivitas</strong><p>Aktivitas akan muncul setelah Anda bertanya ke agent atau memproses approval.</p></div>
        ) : (
          <div className="table-wrap">
            <table className="crud-table">
              <thead><tr><th>Waktu</th><th>Pelaku</th><th>Aktivitas</th><th>Ringkasan</th><th>Status</th></tr></thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td className="nowrap">{formatDateTime(item.created_at)}</td>
                    <td>{item.actor}</td>
                    <td>{actionLabel[item.action] ?? item.action}</td>
                    <td className="summary-cell">
                      {item.summary}
                      {item.correlation_id && <small className="corr-id"> · corr {item.correlation_id.slice(0, 8)}</small>}
                    </td>
                    <td><span className="status-badge validated">{item.status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
