import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { AlertCircle, ArrowRight, CheckCircle2, CircleHelp, FileSpreadsheet, LoaderCircle, Sparkles, X } from 'lucide-react'
import { api, formatCurrency, formatNumber } from '../services/api'
import type { Campaign, CampaignSummary, Dataset } from '../types/api'

const CHANNEL_OPTIONS = ['Instagram', 'WhatsApp', 'Marketplace', 'TikTok', 'Email']
const DEFAULT_CHANNELS = ['Instagram', 'WhatsApp', 'Marketplace']

interface CampaignStudioProps {
  datasets: Dataset[]
  onOpenWorkspace: () => void
  onCampaignsChanged: (total: number) => void
}

function formatDate(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? '—'
    : date.toLocaleDateString('id-ID', { day: '2-digit', month: 'short', year: 'numeric' })
}

export default function CampaignStudio({ datasets, onOpenWorkspace, onCampaignsChanged }: CampaignStudioProps) {
  const validated = useMemo(() => datasets.filter((item) => item.status === 'validated'), [datasets])
  const [selectedDatasetId, setSelectedDatasetId] = useState('')
  const [goal, setGoal] = useState('Dorong penjualan produk teratas di akhir tahun')
  const [channels, setChannels] = useState<string[]>(DEFAULT_CHANNELS)
  const [history, setHistory] = useState<CampaignSummary[]>([])
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [campaign, setCampaign] = useState<Campaign | null>(null)

  const datasetId = validated.some((item) => item.id === selectedDatasetId)
    ? selectedDatasetId
    : (validated[0]?.id ?? '')

  const loadHistory = async () => {
    try {
      const result = await api.listCampaigns()
      setHistory(result.items)
      onCampaignsChanged(result.total)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal memuat riwayat kampanye.')
    } finally {
      setLoadingHistory(false)
    }
  }

  useEffect(() => {
    void loadHistory()
    // Riwayat dimuat sekali saat halaman dibuka.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const toggleChannel = (name: string) => {
    setChannels((current) =>
      current.includes(name) ? current.filter((item) => item !== name) : [...current, name],
    )
  }

  const generate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    if (!datasetId) {
      setError('Pilih dataset yang sudah divalidasi terlebih dahulu.')
      return
    }
    if (goal.trim().length < 5) {
      setError('Tujuan kampanye minimal 5 karakter.')
      return
    }
    if (channels.length === 0) {
      setError('Pilih minimal satu channel.')
      return
    }

    setBusy(true)
    try {
      const created = await api.createCampaign({ dataset_id: datasetId, goal: goal.trim(), channels })
      setCampaign(created)
      await loadHistory()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Pembuatan kampanye gagal.')
    } finally {
      setBusy(false)
    }
  }

  const openCampaign = async (id: string) => {
    setError('')
    try {
      setCampaign(await api.getCampaign(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal membuka kampanye.')
    }
  }

  const removeCampaign = async (id: string) => {
    if (!window.confirm('Hapus kampanye ini? Tindakan ini tidak dapat dibatalkan.')) return
    setError('')
    try {
      await api.deleteCampaign(id)
      setCampaign((current) => (current?.id === id ? null : current))
      await loadHistory()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Gagal menghapus kampanye.')
    }
  }

  if (validated.length === 0) {
    return (
      <div className="content-stack">
        <div className="empty-state panel">
          <div className="empty-icon"><FileSpreadsheet size={22} /></div>
          <strong>Belum ada dataset yang sudah divalidasi</strong>
          <p>Unggah data penjualan dan jalankan validasi di AI Workspace. Kampanye dibuat dari hasil analisis tersebut.</p>
          <button className="button button-outline" onClick={onOpenWorkspace}>Buka AI Workspace <ArrowRight size={14} /></button>
        </div>
      </div>
    )
  }

  return (
    <div className="content-stack">
      {error && (
        <div className="alert-banner error">
          <span><AlertCircle size={17} /></span>
          <p>{error}</p>
          <button className="icon-button" onClick={() => setError('')} aria-label="Tutup notifikasi"><X size={16} /></button>
        </div>
      )}

      <div className="campaign-layout">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <div className="eyebrow">CAMPAIGN BRIEF</div>
              <h3>Buat strategi kampanye</h3>
              <p>Angka dalam strategi berasal dari analisis Pandas dan diperiksa ulang.</p>
            </div>
            <span className="panel-step">AI</span>
          </div>

          <form className="campaign-form" onSubmit={generate}>
            <label className="field-group">
              <span>Dataset <i className="required-mark">*</i></span>
              <select value={datasetId} onChange={(e) => setSelectedDatasetId(e.target.value)}>
                {validated.map((item) => <option key={item.id} value={item.id}>{item.filename}</option>)}
              </select>
            </label>

            <label className="field-group">
              <span>Tujuan kampanye <i className="required-mark">*</i></span>
              <textarea
                className="text-input"
                rows={3}
                maxLength={300}
                value={goal}
                onChange={(e) => setGoal(e.target.value)}
                required
              />
            </label>

            <div className="field-group">
              <span>Channel</span>
              <div className="chip-row">
                {CHANNEL_OPTIONS.map((name) => {
                  const active = channels.includes(name)
                  return (
                    <button
                      key={name}
                      type="button"
                      className={`chip ${active ? 'active' : ''}`}
                      aria-pressed={active}
                      onClick={() => toggleChannel(name)}
                    >
                      {name}
                    </button>
                  )
                })}
              </div>
            </div>

            <button className="button button-primary full-width" type="submit" disabled={busy}>
              {busy ? <LoaderCircle className="spin" size={16} /> : <Sparkles size={16} />}
              {busy ? 'Menyusun strategi...' : 'Buat kampanye'}
            </button>
            <p className="form-note"><CircleHelp size={14} />Jika Gemini belum dikonfigurasi, sistem memakai template fallback yang tetap diverifikasi.</p>
          </form>
        </section>

        <aside className="panel">
          <div className="panel-heading">
            <div>
              <div className="eyebrow">HISTORY</div>
              <h3>Kampanye tersimpan</h3>
            </div>
          </div>
          {loadingHistory ? (
            <div className="empty-inline">Memuat riwayat...</div>
          ) : history.length === 0 ? (
            <p className="muted-copy">Belum ada kampanye. Buat kampanye pertama Anda.</p>
          ) : (
            <div className="history-list">
              {history.map((item) => (
                <button key={item.id} className="history-row" onClick={() => void openCampaign(item.id)}>
                  <strong>{item.goal}</strong>
                  <small>{item.dataset_name} · {formatDate(item.created_at)} · {item.generator === 'gemini' ? 'Gemini' : 'Fallback'}</small>
                </button>
              ))}
            </div>
          )}
        </aside>
      </div>

      {campaign && <CampaignResult campaign={campaign} onDelete={removeCampaign} />}
    </div>
  )
}

function CampaignResult({ campaign, onDelete }: { campaign: Campaign; onDelete: (id: string) => void }) {
  const { strategy, channels, content_calendar: calendar } = campaign.content
  const { verification, brief } = campaign
  const passed = verification.status === 'passed'
  const leadProduct = brief.top_products[0]

  return (
    <div className="content-stack">
      <section className="panel">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">STRATEGI · {campaign.dataset_name}</div>
            <h2 className="campaign-title">{strategy.title}</h2>
            <p>Tujuan: {campaign.goal}</p>
          </div>
          <div className="badge-row">
            <button className="button button-outline small" onClick={() => onDelete(campaign.id)}>Hapus kampanye</button>
            <span className={`status-badge ${passed ? 'validated' : 'validation_failed'}`}>
              {passed ? <CheckCircle2 size={13} /> : <AlertCircle size={13} />}
              {passed ? 'Verifikasi lolos' : 'Perlu ditinjau'}
            </span>
            <span className="status-badge uploaded">
              <Sparkles size={13} />
              {campaign.generator === 'gemini' ? 'Disusun Gemini' : 'Template fallback'}
            </span>
          </div>
        </div>

        <p className="strategy-summary">{strategy.summary}</p>

        <div className="strategy-grid">
          <div><span>Target audiens</span><p>{strategy.target_audience}</p></div>
          <div><span>Pesan utama</span><p>{strategy.key_message}</p></div>
        </div>

        <div className="analytics-kpis">
          <div className="analytics-kpi"><span>Total revenue</span><strong>{formatCurrency(brief.total_revenue)}</strong><small>Dari hasil analisis</small></div>
          <div className="analytics-kpi"><span>Units sold</span><strong>{formatNumber(brief.units_sold)}</strong><small>Total quantity</small></div>
          <div className="analytics-kpi"><span>Transaksi</span><strong>{formatNumber(brief.transactions)}</strong><small>Baris valid</small></div>
          <div className="analytics-kpi"><span>Produk teratas</span><strong>{leadProduct ? leadProduct.product : '—'}</strong><small>{leadProduct ? `${leadProduct.share_percent}% revenue` : 'Belum ada data'}</small></div>
        </div>
      </section>

      <section className="channel-grid">
        {channels.map((item) => (
          <article className="channel-card" key={item.channel}>
            <div className="channel-head">
              <strong>{item.channel}</strong>
              <span className="channel-cta">{item.cta}</span>
            </div>
            <h4>{item.headline}</h4>
            <p>{item.body}</p>
          </article>
        ))}
      </section>

      <div className="campaign-bottom">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <div className="eyebrow">CONTENT CALENDAR</div>
              <h3>Rencana 4 minggu</h3>
            </div>
          </div>
          <ol className="calendar-list">
            {calendar.map((item, index) => (
              <li key={`${item.week}-${index}`}>
                <span className="week-pill">Minggu {item.week}</span>
                <div>
                  <strong>{item.focus}</strong>
                  <small>{item.action}</small>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <div className="eyebrow">VERIFICATION</div>
              <h3>Pemeriksaan strategi</h3>
              <p>{formatNumber(verification.checked_numbers)} angka di teks dibandingkan dengan hasil analisis.</p>
            </div>
          </div>
          <ul className="check-list">
            {verification.checks.map((check) => (
              <li key={check}><CheckCircle2 size={14} />{check}</li>
            ))}
          </ul>

          {verification.unverified_numbers.length > 0 && (
            <div className="warning-list">
              <p><AlertCircle size={14} />Angka tidak ditemukan di data: {verification.unverified_numbers.map((n) => formatNumber(n)).join(', ')}</p>
            </div>
          )}
          {verification.missing_channels.length > 0 && (
            <div className="warning-list">
              <p><AlertCircle size={14} />Channel belum dibuat: {verification.missing_channels.join(', ')}</p>
            </div>
          )}
          {verification.empty_fields.length > 0 && (
            <div className="warning-list">
              <p><AlertCircle size={14} />Field kosong: {verification.empty_fields.join(', ')}</p>
            </div>
          )}
          {verification.generator_notes.map((note) => (
            <div className="calculation-note" key={note}><CircleHelp size={14} />{note}</div>
          ))}
        </section>
      </div>
    </div>
  )
}
