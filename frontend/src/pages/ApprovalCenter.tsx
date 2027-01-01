import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, Check, Download, LoaderCircle, Plus, ShieldCheck, X } from 'lucide-react'
import { api } from '../services/api'
import type { Approval, ApprovalStatus, ExecutionResult, RiskLevel } from '../types/api'

type Filter = 'all' | ApprovalStatus

function downloadFile(result: ExecutionResult) {
  const blob = new Blob([result.content], { type: `${result.mime_type};charset=utf-8` })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = result.filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
type Notice = { type: 'success' | 'error'; message: string } | null

const filters: { key: Filter; label: string }[] = [
  { key: 'all', label: 'Semua' },
  { key: 'pending', label: 'Menunggu' },
  { key: 'approved', label: 'Disetujui' },
  { key: 'rejected', label: 'Ditolak' },
  { key: 'expired', label: 'Kedaluwarsa' },
]

const statusLabel: Record<ApprovalStatus, string> = { pending: 'Menunggu', approved: 'Disetujui', rejected: 'Ditolak', expired: 'Kedaluwarsa', cancelled: 'Dibatalkan' }
const riskLabel: Record<RiskLevel, string> = { low: 'Risiko rendah', medium: 'Risiko sedang', high: 'Risiko tinggi' }
const typeOptions = [
  { value: 'discount', label: 'Diskon / harga' },
  { value: 'inventory', label: 'Pengadaan stok' },
  { value: 'export', label: 'Ekspor data' },
  { value: 'other', label: 'Lainnya' },
]

export function formatDateTime(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleString('id-ID', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export default function ApprovalCenter({ onChanged }: { onChanged: () => void }) {
  const [items, setItems] = useState<Approval[]>([])
  const [filter, setFilter] = useState<Filter>('all')
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [notice, setNotice] = useState<Notice>(null)

  const load = async (current: Filter) => {
    try {
      const result = await api.listApprovals(current === 'all' ? undefined : current)
      setItems(result.items)
    } catch (err) {
      setNotice({ type: 'error', message: err instanceof Error ? err.message : 'Gagal memuat approval.' })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setLoading(true)
    void load(filter)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter])

  const execute = async (item: Approval) => {
    setBusyId(item.id)
    setNotice(null)
    try {
      const result = await api.executeApproval(item.id)
      downloadFile(result)
      setNotice({ type: 'success', message: result.idempotent ? `${item.code}: ${result.filename} diunduh ulang. Ekspor tidak diulang.` : `${item.code}: ${result.filename} diekspor dan diunduh.` })
      await load(filter)
      onChanged()
    } catch (err) {
      setNotice({ type: 'error', message: err instanceof Error ? err.message : 'Ekspor gagal dijalankan.' })
    } finally {
      setBusyId(null)
    }
  }

  const decide = async (item: Approval, decision: 'approve' | 'reject') => {
    setBusyId(item.id)
    setNotice(null)
    try {
      if (decision === 'approve') await api.approveApproval(item.id)
      else await api.rejectApproval(item.id)
      setNotice({ type: 'success', message: `${item.code} ${decision === 'approve' ? 'disetujui' : 'ditolak'}.` })
      await load(filter)
      onChanged()
    } catch (err) {
      setNotice({ type: 'error', message: err instanceof Error ? err.message : 'Keputusan gagal disimpan.' })
    } finally {
      setBusyId(null)
    }
  }

  const pendingCount = items.filter((item) => item.status === 'pending').length

  return (
    <div className="content-stack">
      {notice && (
        <div className={`alert-banner ${notice.type}`}>
          <span>{notice.type === 'error' ? <AlertCircle size={17} /> : <Check size={17} />}</span>
          <p>{notice.message}</p>
          <button className="icon-button" onClick={() => setNotice(null)} aria-label="Tutup notifikasi"><X size={16} /></button>
        </div>
      )}

      <div className="toolbar-row">
        <div className="filter-tabs" role="tablist">
          {filters.map((item) => (
            <button key={item.key} role="tab" aria-selected={filter === item.key} className={filter === item.key ? 'active' : ''} onClick={() => setFilter(item.key)}>
              {item.label}
            </button>
          ))}
        </div>
        <button className="button button-primary" onClick={() => setShowForm((open) => !open)}><Plus size={16} /> Ajukan approval</button>
      </div>

      {showForm && (
        <RequestForm
          onCancel={() => setShowForm(false)}
          onCreated={async () => {
            setShowForm(false)
            setNotice({ type: 'success', message: 'Approval diajukan dan menunggu keputusan.' })
            setFilter('all')
            await load('all')
            onChanged()
          }}
          onError={(message) => setNotice({ type: 'error', message })}
        />
      )}

      <section className="panel">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">KEPUTUSAN MANUSIA</div>
            <h3>Daftar approval</h3>
            <p>Tindakan berisiko menunggu persetujuan sebelum dijalankan. {filter === 'all' || filter === 'pending' ? `${pendingCount} menunggu pada tampilan ini.` : ''}</p>
          </div>
        </div>

        {loading ? (
          <div className="empty-inline">Memuat approval...</div>
        ) : items.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon"><ShieldCheck size={22} /></div>
            <strong>Tidak ada approval di daftar ini</strong>
            <p>Ajukan approval baru, atau muat data contoh dari Dashboard untuk melihat contohnya.</p>
          </div>
        ) : (
          <div className="approval-list">
            {items.map((item) => (
              <article key={item.id} className={`approval-item ${item.status}`}>
                <div className="approval-main">
                  <div className="approval-code">{item.code}</div>
                  <div>
                    <strong>{item.title}</strong>
                    <span>Diajukan oleh {item.requested_by} · {formatDateTime(item.created_at)}</span>
                    {item.approved_by && <small>{statusLabel[item.status]} oleh {item.approved_by}{item.decided_at ? ` · ${formatDateTime(item.decided_at)}` : ''}</small>}
                    {item.status === 'pending' && item.expires_at && <small>Berlaku sampai {formatDateTime(item.expires_at)}</small>}
                    {item.workflow_id && <small>Workflow {item.workflow_id.slice(0, 8)}</small>}
                    {item.executable && (
                      <div className="approval-payload">
                        <span className="payload-chip">Format: {String(item.payload.format ?? '—').toUpperCase()}</span>
                        <span className="payload-chip">Kampanye {String(item.payload.campaign_id ?? '').slice(0, 8)}</span>
                        <span className="payload-chip">Hash {String(item.payload.content_sha256 ?? '').slice(0, 10)}</span>
                        {!item.payload_intact && <span className="payload-chip warn"><AlertCircle size={11} /> Payload berubah</span>}
                      </div>
                    )}
                  </div>
                </div>
                <div className="approval-meta">
                  <span className={`risk-badge ${item.risk}`}>{riskLabel[item.risk]}</span>
                  <span className={`status-badge ${item.status === 'pending' ? 'uploaded' : item.status === 'approved' ? 'validated' : 'validation_failed'}`}>{statusLabel[item.status]}</span>
                </div>
                {item.executable && item.status === 'approved' && (
                  <div className="approval-actions">
                    <button className="button button-primary" disabled={busyId !== null || !item.payload_intact} onClick={() => void execute(item)}>
                      {busyId === item.id ? <LoaderCircle className="spin" size={14} /> : <Download size={14} />}
                      {item.executed ? ' Unduh ulang' : ' Jalankan ekspor'}
                    </button>
                  </div>
                )}
                {item.status === 'pending' && (
                  <div className="approval-actions">
                    <button className="button button-outline" disabled={busyId !== null} onClick={() => void decide(item, 'reject')}>
                      {busyId === item.id ? <LoaderCircle className="spin" size={14} /> : <X size={14} />} Tolak
                    </button>
                    <button className="button button-primary" disabled={busyId !== null} onClick={() => void decide(item, 'approve')}>
                      {busyId === item.id ? <LoaderCircle className="spin" size={14} /> : <Check size={14} />} Setujui
                    </button>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}

function RequestForm({ onCancel, onCreated, onError }: { onCancel: () => void; onCreated: () => void; onError: (message: string) => void }) {
  const [type, setType] = useState('discount')
  const [title, setTitle] = useState('')
  const [risk, setRisk] = useState<RiskLevel>('medium')
  const [busy, setBusy] = useState(false)
  const [formError, setFormError] = useState('')

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError('')
    if (title.trim().length < 3) return setFormError('Judul minimal 3 karakter.')
    setBusy(true)
    try {
      await api.createApproval({ type, title: title.trim(), risk })
      onCreated()
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Gagal mengajukan approval.'
      setFormError(message)
      onError(message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel">
      <form className="auth-form" onSubmit={submit}>
        {formError && <div className="alert-banner error auth-alert"><span><AlertCircle size={16} /></span><p>{formError}</p></div>}
        <div className="form-two-col">
          <label className="field-group">
            <span>Jenis tindakan</span>
            <select className="text-input" value={type} onChange={(e) => setType(e.target.value)}>
              {typeOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </select>
          </label>
          <label className="field-group">
            <span>Tingkat risiko</span>
            <select className="text-input" value={risk} onChange={(e) => setRisk(e.target.value as RiskLevel)}>
              <option value="low">Rendah</option>
              <option value="medium">Sedang</option>
              <option value="high">Tinggi</option>
            </select>
          </label>
        </div>
        <label className="field-group">
          <span>Judul tindakan <i className="required-mark">*</i></span>
          <input className="text-input" value={title} maxLength={200} placeholder="Contoh: Diskon 10% untuk paket training" onChange={(e) => setTitle(e.target.value)} required />
        </label>
        <div className="modal-actions">
          <button type="button" className="button button-outline" onClick={onCancel}>Batal</button>
          <button type="submit" className="button button-primary" disabled={busy}>{busy ? 'Mengajukan...' : 'Ajukan'}</button>
        </div>
      </form>
    </section>
  )
}
