import { useEffect, useState, type FormEvent } from 'react'
import { AlertCircle, ArrowRight, CheckCircle2, LoaderCircle, Play, RefreshCw, ShieldCheck, Workflow, X, XCircle } from 'lucide-react'
import { api } from '../services/api'
import type { AgentRunView, Dataset, WorkflowDetail, WorkflowSummary } from '../types/api'

const CHANNELS = ['Instagram', 'WhatsApp', 'Marketplace', 'TikTok', 'Email']
const STEPS = ['CREATED', 'PLANNING', 'RUNNING', 'VERIFYING', 'AWAITING_APPROVAL', 'APPROVED', 'EXECUTING', 'COMPLETED'] as const
const STEP_LABEL: Record<string, string> = {
  CREATED: 'Dibuat', PLANNING: 'Perencanaan', RUNNING: 'Agent bekerja', VERIFYING: 'Verifikasi',
  AWAITING_APPROVAL: 'Menunggu approval', APPROVED: 'Disetujui', EXECUTING: 'Ekspor', COMPLETED: 'Selesai',
}
const TERMINAL_BAD = new Set(['REJECTED', 'EXPIRED', 'FAILED', 'CANCELLED'])
const CANCELLABLE = new Set(['QUEUED', 'PLANNING', 'RUNNING', 'VERIFYING', 'AWAITING_APPROVAL', 'APPROVED'])

function formatDateTime(value: string | null): string {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString('id-ID', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
}

export default function WorkflowPanel() {
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [workflows, setWorkflows] = useState<WorkflowSummary[]>([])
  const [selected, setSelected] = useState<WorkflowDetail | null>(null)
  const [loadingList, setLoadingList] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  const loadList = async () => {
    try {
      const [list, data] = await Promise.all([api.listWorkflows(), api.listDatasets()])
      setWorkflows(list.items)
      setDatasets(data.items.filter((item) => item.status === 'validated'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat workflow.')
    } finally {
      setLoadingList(false)
    }
  }

  useEffect(() => { void loadList() }, [])

  const open = async (id: string) => {
    setError('')
    try {
      setSelected(await api.getWorkflow(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal membuka workflow.')
    }
  }

  const cancel = async () => {
    if (!selected || !window.confirm('Batalkan workflow ini? Approval yang masih menunggu ikut dibatalkan.')) return
    try {
      setSelected(await api.cancelWorkflow(selected.id))
      void loadList()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Workflow tidak dapat dibatalkan.')
    }
  }

  return (
    <div className="workflow-layout">
      <section className="panel workflow-form-panel">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">MULTI-AGENT WORKFLOW</div>
            <h3>Jalankan workflow kampanye</h3>
            <p>Orchestrator membuat rencana, agent bekerja sesuai dependensi, beberapa tugas berjalan paralel, lalu verifier memeriksa hasil.</p>
          </div>
        </div>
        {error && <div className="alert-banner error"><span><AlertCircle size={16} /></span><p>{error}</p><button className="icon-button" onClick={() => setError('')} aria-label="Tutup"><X size={15} /></button></div>}
        {datasets.length === 0 && !loadingList ? (
          <div className="empty-state"><strong>Belum ada dataset tervalidasi</strong><p>Unggah dan validasi dataset di AI Workspace terlebih dahulu.</p></div>
        ) : (
          <WorkflowForm
            datasets={datasets}
            busy={running}
            onSubmit={async (payload) => {
              setRunning(true); setError('')
              try {
                const detail = await api.createWorkflow(payload)
                setSelected(detail)
                void loadList()
              } catch (err) {
                setError(err instanceof Error ? err.message : 'Workflow gagal dijalankan.')
              } finally {
                setRunning(false)
              }
            }}
          />
        )}
      </section>

      <section className="panel workflow-list-panel">
        <div className="panel-heading">
          <div><div className="eyebrow">RIWAYAT</div><h3>Workflow Anda</h3></div>
          <button className="icon-button" onClick={() => void loadList()} aria-label="Muat ulang daftar"><RefreshCw size={15} /></button>
        </div>
        {loadingList ? <div className="empty-inline">Memuat workflow...</div> : workflows.length === 0 ? (
          <div className="empty-inline">Belum ada workflow.</div>
        ) : (
          <div className="workflow-list">
            {workflows.map((item) => (
              <button key={item.id} className={`workflow-row ${selected?.id === item.id ? 'active' : ''}`} onClick={() => void open(item.id)}>
                <span className={`status-badge ${statusTone(item.status)}`}>{item.status.replace(/_/g, ' ').toLowerCase()}</span>
                <strong>{item.objective}</strong>
                <small>{formatDateTime(item.created_at)} · {item.correlation_id.slice(0, 8)}</small>
              </button>
            ))}
          </div>
        )}
      </section>

      {selected && <WorkflowDetailView detail={selected} onCancel={() => void cancel()} />}
    </div>
  )
}

function statusTone(status: string): string {
  if (status === 'COMPLETED' || status === 'APPROVED') return 'validated'
  if (status === 'AWAITING_APPROVAL') return 'uploaded'
  if (TERMINAL_BAD.has(status)) return 'validation_failed'
  return ''
}

export function WorkflowForm({
  datasets, busy, onSubmit,
}: {
  datasets: Dataset[]
  busy: boolean
  onSubmit: (payload: { dataset_id: string; goal: string; channels: string[] }) => Promise<void>
}) {
  // Dataset dimuat setelah form tampil, jadi pilihan default diturunkan dari daftar, bukan dari nilai awal.
  const [chosenId, setDatasetId] = useState('')
  const datasetId = datasets.some((item) => item.id === chosenId) ? chosenId : (datasets[0]?.id ?? '')
  const [goal, setGoal] = useState('')
  const [channels, setChannels] = useState<string[]>(['Instagram', 'WhatsApp'])
  const [formError, setFormError] = useState('')

  const toggle = (channel: string) =>
    setChannels((current) => (current.includes(channel) ? current.filter((item) => item !== channel) : [...current, channel]))

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError('')
    if (!datasetId) return setFormError('Pilih dataset tervalidasi.')
    if (goal.trim().length < 5) return setFormError('Tujuan kampanye minimal 5 karakter.')
    if (channels.length === 0) return setFormError('Pilih minimal satu channel.')
    await onSubmit({ dataset_id: datasetId, goal: goal.trim(), channels })
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      {formError && <div className="alert-banner error auth-alert"><span><AlertCircle size={16} /></span><p>{formError}</p></div>}
      <label className="field-group">
        <span>Dataset <i className="required-mark">*</i></span>
        <select className="text-input" value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
          {datasets.map((item) => <option key={item.id} value={item.id}>{item.filename}</option>)}
        </select>
      </label>
      <label className="field-group">
        <span>Tujuan kampanye <i className="required-mark">*</i></span>
        <textarea className="text-input" rows={2} maxLength={300} value={goal} placeholder="Contoh: Dorong pembelian paket NEXUS Starter bulan ini" onChange={(e) => setGoal(e.target.value)} />
      </label>
      <div className="field-group">
        <span>Channel</span>
        <div className="quick-prompts">
          {CHANNELS.map((channel) => (
            <button type="button" key={channel} className={`quick-prompt ${channels.includes(channel) ? 'chip-on' : ''}`} onClick={() => toggle(channel)} aria-pressed={channels.includes(channel)}>{channel}</button>
          ))}
        </div>
      </div>
      <div className="modal-actions">
        <button type="submit" className="button button-primary" disabled={busy}>
          {busy ? <LoaderCircle className="spin" size={15} /> : <Play size={15} />}
          {busy ? 'Agent bekerja...' : 'Jalankan workflow'}
        </button>
      </div>
    </form>
  )
}

function WorkflowDetailView({ detail, onCancel }: { detail: WorkflowDetail; onCancel: () => void }) {
  const currentIndex = STEPS.indexOf(detail.status as (typeof STEPS)[number])
  const failed = TERMINAL_BAD.has(detail.status)
  return (
    <section className="panel workflow-detail">
      <div className="panel-heading">
        <div>
          <div className="eyebrow">WORKFLOW · {detail.correlation_id.slice(0, 8)}</div>
          <h3>{detail.objective}</h3>
          <p>Channel: {detail.channels.join(', ')} · Dibuat {formatDateTime(detail.created_at)}</p>
        </div>
        <div className="detail-actions">
          <span className={`status-badge ${statusTone(detail.status)}`}>{detail.status.replace(/_/g, ' ').toLowerCase()}</span>
          {CANCELLABLE.has(detail.status) && <button className="button button-outline" onClick={onCancel}><X size={14} /> Batalkan</button>}
        </div>
      </div>

      <div className="wf-steps">
        {STEPS.map((step, index) => {
          const done = currentIndex >= 0 && index < currentIndex
          const active = index === currentIndex
          return (
            <div key={step} className={`wf-step ${done ? 'done' : ''} ${active ? 'active' : ''}`}>
              <span className="wf-dot">{done ? <CheckCircle2 size={13} /> : index + 1}</span>
              <small>{STEP_LABEL[step]}</small>
            </div>
          )
        })}
      </div>
      {failed && (
        <div className="alert-banner error">
          <span><XCircle size={17} /></span>
          <p>Workflow berakhir dengan status {detail.status}. {detail.error?.error ?? 'Tidak ada tindakan yang dijalankan.'}</p>
        </div>
      )}

      <div className="wf-grid">
        <div>
          <div className="chart-title"><strong>Rencana orchestrator</strong><span>{detail.plan.length} langkah</span></div>
          <ol className="plan-list">
            {detail.plan.map((step) => (
              <li key={step.step}><strong>{step.agent}</strong><span>{step.task}</span>{step.depends_on.length > 0 && <small>setelah {step.depends_on.join(', ')}</small>}</li>
            ))}
          </ol>
        </div>
        <div>
          <div className="chart-title"><strong>Jejak agent</strong><span>{detail.tool_calls.length} pemanggilan tool</span></div>
          <div className="run-list">
            {detail.agent_runs.map((run) => <AgentRunCard key={run.agent} run={run} />)}
          </div>
        </div>
      </div>

      {detail.context?.planner && (
        <div className="info-strip planner-strip">
          <div className="info-icon"><Workflow size={18} /></div>
          <div>
            <strong>Planner dependency-aware</strong>
            <p>Agent terpilih: {detail.context.planner.selected_agents.join(', ')}. Grup independen: {detail.context.planner.parallel_groups.join(', ') || '—'}.</p>
          </div>
        </div>
      )}

      <div className="agent-message-panel">
        <div className="chart-title">
          <strong>Komunikasi antar-agent</strong>
          <span>{detail.messages.length} pesan · {detail.revision_count} revisi</span>
        </div>
        <div className="message-list">
          {detail.messages.map((message, index) => (
            <div className="agent-message" key={`${message.created_at}-${index}`}>
              <strong>{message.sender} → {message.recipient}</strong>
              <span>{message.type.replace(/_/g, ' ')}</span>
              <small>{formatDateTime(message.created_at)}</small>
            </div>
          ))}
        </div>
      </div>

      {detail.approval_id && detail.approval_status === 'pending' && (
        <div className="info-strip">
          <div className="info-icon"><ShieldCheck size={18} /></div>
          <div><strong>Menunggu keputusan Anda</strong><p>Buka Approval Center untuk meninjau payload dan menyetujui atau menolak ekspor. Agent tidak akan mengekspor tanpa persetujuan.</p></div>
          <span className="info-tag"><ArrowRight size={12} /></span>
        </div>
      )}
    </section>
  )
}

function AgentRunCard({ run }: { run: AgentRunView }) {
  const [open, setOpen] = useState(false)
  const findings = Array.isArray((run.output as Record<string, unknown> | null)?.findings)
    ? ((run.output as { findings: { severity: string; message: string }[] }).findings)
    : []
  return (
    <article className={`run-card ${run.status.toLowerCase()}`}>
      <button className="run-head" onClick={() => setOpen((value) => !value)} aria-expanded={open}>
        <span className={`status-badge ${run.status === 'COMPLETED' ? 'validated' : run.status === 'FAILED' ? 'validation_failed' : 'uploaded'}`}>{run.status.toLowerCase()}</span>
        <strong>{run.title}</strong>
        <small>{formatDateTime(run.started_at)}</small>
      </button>
      {run.error && <p className="run-error">{run.error.error}</p>}
      {findings.length > 0 && (
        <ul className="finding-list">
          {findings.map((item, index) => (
            <li key={index} className={item.severity}><AlertCircle size={13} />{item.message}</li>
          ))}
        </ul>
      )}
      {open && run.output && <pre className="run-output">{JSON.stringify(run.output, null, 2).slice(0, 4000)}</pre>}
    </article>
  )
}
