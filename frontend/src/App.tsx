import { useEffect, useRef, useState, type DragEvent } from 'react'
import {
  Activity, ArrowRight, BarChart3, Check, CheckCircle2, ChevronDown, CircleHelp, Clock3, Database,
  FileSpreadsheet, LayoutDashboard, LifeBuoy, LoaderCircle, LogOut, Menu, MoreHorizontal, Network,
  Plus, Settings2, ShieldCheck, Sparkles, Target, UploadCloud, Workflow, X, AlertCircle, Zap,
} from 'lucide-react'
import { api, formatCurrency, formatFileSize, formatNumber, SESSION_EXPIRED_EVENT, tokenStore } from './services/api'
import type { HealthStatus } from './services/api'
import type { AnalyticsResult, AuthUser, DashboardSummary, Dataset, DatasetListResponse, DatasetMapping, SaleItem, ValidationResult } from './types/api'
import AuthPage from './pages/AuthPage'
import CampaignStudio from './pages/CampaignStudio'
import DataProductsPage from './pages/DataProductsPage'
import SettingsPage from './pages/SettingsPage'
import AgentCenter from './pages/AgentCenter'
import ApprovalCenter from './pages/ApprovalCenter'
import ActivityLogs from './pages/ActivityLogs'
import DailyMonitor from './pages/DailyMonitor'
import MonthlyReview from './pages/MonthlyReview'

type PageKey = 'dashboard' | 'workspace' | 'data' | 'agents' | 'campaigns' | 'monitor' | 'monthly' | 'approvals' | 'activity' | 'settings'
type ConnectionState = 'checking' | 'connected' | 'degraded' | 'offline'

const navigation: { key: PageKey; label: string; icon: typeof LayoutDashboard }[] = [
  { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { key: 'workspace', label: 'AI Workspace', icon: Sparkles },
  { key: 'data', label: 'Data & Produk', icon: Database },
  { key: 'agents', label: 'Agent Center', icon: Workflow },
  { key: 'campaigns', label: 'Campaign Studio', icon: Target },
  { key: 'monitor', label: 'Daily Monitor', icon: Activity },
  { key: 'monthly', label: 'Monthly Review', icon: BarChart3 },
  { key: 'approvals', label: 'Approval Center', icon: ShieldCheck },
  { key: 'activity', label: 'Activity Logs', icon: Activity },
]

const pageTitles: Record<PageKey, { title: string; subtitle: string }> = {
  dashboard: { title: 'Dashboard', subtitle: 'Pantau performa data dan aktivitas workspace retail Anda.' },
  workspace: { title: 'AI Workspace', subtitle: 'Unggah data penjualan, validasi, lalu analisis dengan Pandas.' },
  data: { title: 'Data & Produk', subtitle: 'Kelola dataset penjualan dan katalog produk Anda.' },
  agents: { title: 'Agent Center', subtitle: 'Pantau proses kerja agent dan aliran tugas AI.' },
  campaigns: { title: 'Campaign Studio', subtitle: 'Susun strategi dan materi pemasaran dari hasil analisis.' },
  monitor: { title: 'Daily Monitor', subtitle: 'Pantau snapshot penjualan dan produk setiap hari.' },
  monthly: { title: 'Monthly Review', subtitle: 'Evaluasi revenue dan tren penjualan per bulan.' },
  approvals: { title: 'Approval Center', subtitle: 'Kendalikan tindakan dan ekspor melalui persetujuan manusia.' },
  activity: { title: 'Activity Logs', subtitle: 'Telusuri perubahan dan aktivitas yang tercatat di sistem.' },
  settings: { title: 'Settings', subtitle: 'Kelola profil, nama workspace, dan keamanan akun Anda.' },
}

const connectionLabel: Record<ConnectionState, string> = {
  checking: 'Memeriksa koneksi',
  connected: 'API & database terhubung',
  degraded: 'Database bermasalah',
  offline: 'API offline',
}

function initialsOf(name: string): string {
  const parts = name.split(' ').filter(Boolean).slice(0, 2)
  return parts.map((part) => part[0]).join('').toUpperCase() || 'NA'
}

function App() {
  const [activePage, setActivePage] = useState<PageKey>('dashboard')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [userMenuOpen, setUserMenuOpen] = useState(false)
  const [user, setUser] = useState<AuthUser | null>(null)
  const [sessionChecked, setSessionChecked] = useState(false)
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [datasetError, setDatasetError] = useState('')
  const [campaignCount, setCampaignCount] = useState(0)
  const [connection, setConnection] = useState<ConnectionState>('checking')
  const [loadingDatasets, setLoadingDatasets] = useState(true)
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [recentSales, setRecentSales] = useState<SaleItem[]>([])
  const userMenuRef = useRef<HTMLDivElement>(null)

  const refreshData = async () => {
    try {
      const result: DatasetListResponse = await api.listDatasets()
      setDatasets(result.items)
      setDatasetError('')
    } catch (err) {
      setDatasets([])
      setDatasetError(err instanceof Error ? `Daftar dataset gagal dimuat: ${err.message}` : 'Daftar dataset gagal dimuat.')
    } finally {
      setLoadingDatasets(false)
    }
  }

  // Ringkasan dashboard dan penjualan terbaru. Kegagalan di sini tidak menghalangi halaman lain.
  const refreshOperations = async () => {
    try {
      const [dashboard, sales] = await Promise.all([api.dashboard(), api.listSales()])
      setSummary(dashboard)
      setRecentSales(sales.items.slice(0, 6))
    } catch {
      setSummary(null)
      setRecentSales([])
    }
  }

  // Cek koneksi API dan database saat aplikasi dibuka, lalu setiap 30 detik.
  useEffect(() => {
    const checkHealth = () => {
      api.health()
        .then((health: HealthStatus) => setConnection(health.database === 'connected' ? 'connected' : 'degraded'))
        .catch(() => setConnection('offline'))
    }
    checkHealth()
    const timer = window.setInterval(checkHealth, 30000)

    const handleSessionExpired = () => {
      setUser(null)
      setDatasets([])
      setCampaignCount(0)
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)

    if (tokenStore.get()) {
      api.me()
        .then((profile) => setUser(profile))
        .catch(() => tokenStore.clear())
        .finally(() => setSessionChecked(true))
    } else {
      setSessionChecked(true)
    }
    return () => {
      window.clearInterval(timer)
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired)
    }
  }, [])

  useEffect(() => {
    if (!user) return
    setLoadingDatasets(true)
    void refreshData()
    api.listCampaigns()
      .then((result) => setCampaignCount(result.total))
      .catch(() => setCampaignCount(0))
    // Data dimuat ulang setiap kali pengguna berganti sesi.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user])

  // Ringkasan dimuat ulang setiap kali Dashboard dibuka atau akun berganti.
  useEffect(() => {
    if (!user || activePage !== 'dashboard') return
    void refreshOperations()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, activePage])

  // Tutup menu akun saat klik di luar atau menekan Escape.
  useEffect(() => {
    if (!userMenuOpen) return
    const handlePointer = (event: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(event.target as Node)) setUserMenuOpen(false)
    }
    const handleKey = (event: KeyboardEvent) => { if (event.key === 'Escape') setUserMenuOpen(false) }
    document.addEventListener('mousedown', handlePointer)
    document.addEventListener('keydown', handleKey)
    return () => {
      document.removeEventListener('mousedown', handlePointer)
      document.removeEventListener('keydown', handleKey)
    }
  }, [userMenuOpen])

  const handleAuthenticated = (authUser: AuthUser) => {
    setUser(authUser)
    setActivePage('dashboard')
  }

  const handleLogout = () => {
    tokenStore.clear()
    setUser(null)
    setDatasets([])
    setCampaignCount(0)
    setUserMenuOpen(false)
    setActivePage('dashboard')
  }

  if (!sessionChecked) return <div className="auth-loading">Memeriksa sesi...</div>
  if (!user) return <AuthPage onAuthenticated={handleAuthenticated} />

  const activeTitle = pageTitles[activePage]
  const initials = initialsOf(user.name)

  const navigate = (page: PageKey) => {
    setActivePage(page)
    setSidebarOpen(false)
    setUserMenuOpen(false)
  }

  return (
    <div className="app-shell">
      {sidebarOpen && <button className="mobile-scrim" aria-label="Tutup menu" onClick={() => setSidebarOpen(false)} />}
      <aside className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}>
        <div className="brand-lockup">
          <div className="brand-mark"><Network size={21} strokeWidth={2.2} /></div>
          <div className="brand-copy"><strong>NEXUS<span>AI</span></strong><small>RETAIL INTELLIGENCE</small></div>
          <button className="icon-button sidebar-close" onClick={() => setSidebarOpen(false)} aria-label="Tutup menu"><X size={18} /></button>
        </div>

        <button className="workspace-switcher" onClick={() => navigate('settings')} title="Ubah nama workspace">
          <div className="workspace-avatar">{initialsOf(user.workspace_name)}</div>
          <div className="workspace-copy"><span>WORKSPACE</span><strong>{user.workspace_name}</strong></div>
          <Settings2 size={15} className="muted-icon" />
        </button>

        <div className="nav-section-label">MENU</div>
        <nav className="side-nav" aria-label="Navigasi utama">
          {navigation.map((item) => {
            const Icon = item.icon
            return (
              <button key={item.key} className={`nav-link ${activePage === item.key ? 'active' : ''}`} onClick={() => navigate(item.key)}>
                <Icon size={18} strokeWidth={1.9} />
                <span>{item.label}</span>
                {item.key === 'approvals' && <span className="nav-dot" />}
              </button>
            )
          })}
        </nav>

        <div className="sidebar-spacer" />
        <div className="help-card">
          <div className="help-icon"><LifeBuoy size={17} /></div>
          <strong>Butuh bantuan?</strong>
          <p>Mulai dari unggah dataset, lalu validasi dan buat kampanye.</p>
          <button onClick={() => navigate('workspace')}>Buka AI Workspace <ArrowRight size={14} /></button>
        </div>
        <div className="sidebar-bottom">
          <button className={`nav-link ${activePage === 'settings' ? 'active' : ''}`} onClick={() => navigate('settings')}>
            <Settings2 size={18} /><span>Settings</span>
          </button>
          <button className="nav-link" onClick={handleLogout}><LogOut size={18} /><span>Keluar</span></button>
          <div className="profile-row">
            <div className="profile-avatar">{initials}</div>
            <div className="profile-copy"><strong>{user.name}</strong><span>{user.email}</span></div>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button menu-trigger" onClick={() => setSidebarOpen(true)} aria-label="Buka menu"><Menu size={20} /></button>
            <div className="breadcrumb"><span>{user.workspace_name}</span><span className="crumb-slash">/</span><strong>{activeTitle.title}</strong></div>
          </div>
          <div className="topbar-actions">
            <div className={`connection-pill ${connection}`} title="Status diperbarui setiap 30 detik">
              <span className="connection-dot" />
              <span className="connection-text">{connectionLabel[connection]}</span>
            </div>
            <div className="topbar-divider" />
            <div className="user-menu" ref={userMenuRef}>
              <button className="user-menu-trigger" onClick={() => setUserMenuOpen((open) => !open)} aria-haspopup="menu" aria-expanded={userMenuOpen}>
                <div className="profile-avatar small">{initials}</div>
                <span className="user-menu-name">{user.name}</span>
                <ChevronDown size={14} className="muted-icon" />
              </button>
              {userMenuOpen && (
                <div className="user-menu-dropdown" role="menu">
                  <div className="user-menu-head">
                    <strong>{user.name}</strong>
                    <span>{user.email}</span>
                  </div>
                  <button role="menuitem" onClick={() => navigate('settings')}><Settings2 size={15} /> Pengaturan</button>
                  <button role="menuitem" className="danger" onClick={handleLogout}><LogOut size={15} /> Keluar</button>
                </div>
              )}
            </div>
          </div>
        </header>

        <div className="page-content">
          {datasetError && (
            <div className="alert-banner error">
              <span><AlertCircle size={17} /></span>
              <p>{datasetError}</p>
              <button className="icon-button" onClick={() => setDatasetError('')} aria-label="Tutup notifikasi"><X size={16} /></button>
            </div>
          )}
          <div className="page-heading">
            <div>
              <div className="eyebrow">NEXUS AI / {activeTitle.title.toUpperCase()}</div>
              <h1>{activeTitle.title}</h1>
              <p>{activeTitle.subtitle}</p>
            </div>
            {activePage === 'dashboard' && <button className="button button-primary" onClick={() => navigate('workspace')}><Plus size={17} /> Analisis baru</button>}
          </div>

          {activePage === 'dashboard' && (
            <DashboardPage
              datasets={datasets}
              campaignCount={campaignCount}
              loading={loadingDatasets}
              summary={summary}
              recentSales={recentSales}
              onNavigate={navigate}
              onDemoLoaded={() => { void refreshOperations(); void refreshData() }}
            />
          )}
          {activePage === 'workspace' && <WorkspacePage onDatasetChanged={refreshData} />}
          {activePage === 'data' && (
            <DataProductsPage
              datasets={datasets}
              loading={loadingDatasets}
              onDatasetsChanged={refreshData}
              onOpenWorkspace={() => navigate('workspace')}
            />
          )}
          {activePage === 'agents' && <AgentCenter />}
          {activePage === 'campaigns' && <CampaignStudio datasets={datasets} onOpenWorkspace={() => navigate('workspace')} onCampaignsChanged={setCampaignCount} />}
          {activePage === 'monitor' && <DailyMonitor />}
          {activePage === 'monthly' && <MonthlyReview />}
          {activePage === 'approvals' && <ApprovalCenter onChanged={() => void refreshOperations()} />}
          {activePage === 'activity' && <ActivityLogs />}
          {activePage === 'settings' && <SettingsPage user={user} onUserChanged={setUser} />}
        </div>

        <AppFooter />
      </main>
    </div>
  )
}

export function AppFooter() {
  return (
    <footer className="page-footer">
      <span>© {new Date().getFullYear()} NEXUS AI · Retail Marketing Intelligence</span>
      <span>Dibuat untuk keputusan retail yang lebih baik</span>
    </footer>
  )
}

function DashboardPage({
  datasets, campaignCount, loading, summary, recentSales, onNavigate, onDemoLoaded,
}: {
  datasets: Dataset[]
  campaignCount: number
  loading: boolean
  summary: DashboardSummary | null
  recentSales: SaleItem[]
  onNavigate: (page: PageKey) => void
  onDemoLoaded: () => void
}) {
  const [demoBusy, setDemoBusy] = useState(false)
  const [demoError, setDemoError] = useState('')
  const [yearDemoBusy, setYearDemoBusy] = useState(false)
  const validated = datasets.filter((item) => item.status === 'validated').length
  const totalRows = datasets.reduce((sum, item) => sum + item.row_count, 0)
  const emptyWorkspace = summary !== null && summary.total_products === 0 && recentSales.length === 0

  const loadDemo = async () => {
    setDemoBusy(true)
    setDemoError('')
    try {
      await api.seedDemo()
      onDemoLoaded()
    } catch (err) {
      setDemoError(err instanceof Error ? err.message : 'Data contoh gagal dimasukkan.')
    } finally {
      setDemoBusy(false)
    }
  }

  const loadYearDemo = async () => {
    setYearDemoBusy(true)
    setDemoError('')
    try {
      await api.seedDemoYear()
      onDemoLoaded()
    } catch (err) {
      setDemoError(err instanceof Error ? err.message : 'Sample tahunan gagal dimuat.')
    } finally {
      setYearDemoBusy(false)
    }
  }

  return (
    <div className="content-stack">
      <section className="welcome-banner">
        <div className="welcome-orb orb-one" /><div className="welcome-orb orb-two" />
        <div className="welcome-text"><div className="welcome-kicker"><Sparkles size={14} /> WORKSPACE AI</div><h2>Ubah data retail menjadi<br /><em>strategi pemasaran.</em></h2><p>Mulai dari data penjualan, temukan peluang, lalu siapkan strategi kampanye yang lebih terarah.</p><button className="button button-light" onClick={() => onNavigate('workspace')}>Mulai dari data Anda <ArrowRight size={16} /></button></div>
        <div className="welcome-graphic"><div className="graphic-ring ring-a" /><div className="graphic-ring ring-b" /><div className="graphic-center"><Network size={36} /></div><div className="graphic-node node-a"><BarChart3 size={17} /></div><div className="graphic-node node-b"><Sparkles size={17} /></div><div className="graphic-node node-c"><Target size={17} /></div><div className="graphic-label">DATA → INSIGHT → ACTION</div></div>
      </section>

      {demoError && <AlertBanner type="error" message={demoError} onClose={() => setDemoError('')} />}
      {emptyWorkspace && (
        <section className="panel demo-panel">
          <div><strong>Workspace masih kosong</strong><p>Muat data contoh berisi 5 produk, 9 transaksi, dan 2 approval untuk mencoba agent dan Approval Center.</p></div>
          <button className="button button-primary" onClick={() => void loadDemo()} disabled={demoBusy}>{demoBusy ? 'Memuat data...' : 'Muat data contoh'}</button>
        </section>
      )}
      {!emptyWorkspace && (
        <section className="panel demo-panel">
          <div><strong>Demo monitoring 2026</strong><p>Tambahkan satu transaksi contoh untuk setiap bulan agar tren tahunan bisa diuji.</p></div>
          <button className="button button-outline" onClick={() => void loadYearDemo()} disabled={yearDemoBusy}>{yearDemoBusy ? 'Memuat sample...' : 'Muat sample 12 bulan'}</button>
        </section>
      )}

      <div className="section-heading"><div><h2>Ringkasan workspace</h2><p>Angka dihitung dari data yang tersimpan di database untuk akun Anda.</p></div><span className="period-label"><Clock3 size={14} /> Sepanjang waktu</span></div>
      <div className="metric-grid">
        <MetricCard label="Total revenue" value={summary ? formatCurrency(summary.total_revenue) : '—'} note={`${formatNumber(summary?.total_transactions ?? 0)} transaksi selesai`} icon={BarChart3} accent="blue" />
        <MetricCard label="Produk" value={summary ? formatNumber(summary.total_products) : '—'} note={`${formatNumber(summary?.low_stock_products ?? 0)} perlu diisi ulang`} icon={Database} accent="teal" />
        <MetricCard label="Approval menunggu" value={summary ? formatNumber(summary.pending_approvals) : '—'} note="Keputusan manusia diperlukan" icon={ShieldCheck} accent="amber" />
        <MetricCard label="Dataset diunggah" value={loading ? '—' : formatNumber(datasets.length)} note={`${formatNumber(validated)} tervalidasi · ${formatNumber(totalRows)} baris`} icon={FileSpreadsheet} accent="green" />
      </div>

      <div className="dashboard-grid">
        <section className="panel recent-panel">
          <div className="panel-heading"><div><h3>Dataset terbaru</h3><p>Dataset terbaru yang diunggah ke workspace.</p></div><button className="text-button" onClick={() => onNavigate('data')}>Lihat semua <ArrowRight size={14} /></button></div>
          {loading ? <div className="empty-inline">Memuat dataset...</div> : datasets.length === 0 ? <EmptyState icon={FileSpreadsheet} title="Belum ada data" description="Unggah dataset penjualan pertama Anda untuk memulai analisis." action="Unggah dataset" onAction={() => onNavigate('workspace')} /> : (
            <div className="dataset-list">{datasets.slice(0, 5).map((dataset) => <DatasetRow key={dataset.id} dataset={dataset} />)}</div>
          )}
        </section>
        <section className="panel getting-started-panel">
          <div className="panel-heading"><div><h3>Mulai cepat</h3><p>Langkah awal membangun insight.</p></div><span className="sparkle-chip"><Sparkles size={15} /></span></div>
          <div className="step-list">
            <div className="step-item done"><span className="step-number"><Check size={13} /></span><div><strong>Akun dan workspace</strong><small>Akun Anda sudah aktif</small></div></div>
            <div className={`step-item ${datasets.length > 0 ? 'done' : 'current'}`}><span className="step-number">{datasets.length > 0 ? <Check size={13} /> : '2'}</span><div><strong>Unggah data penjualan</strong><small>File CSV atau XLSX</small></div></div>
            <div className={`step-item ${datasets.some((item) => item.status === 'validated') ? 'done' : datasets.length > 0 ? 'current' : ''}`}><span className="step-number">{datasets.some((item) => item.status === 'validated') ? <Check size={13} /> : '3'}</span><div><strong>Validasi dan analisis</strong><small>Petakan kolom dan hitung performa</small></div></div>
            <div className={`step-item ${campaignCount > 0 ? 'done' : ''}`}><span className="step-number">{campaignCount > 0 ? <Check size={13} /> : '4'}</span><div><strong>Buat kampanye</strong><small>Strategi dibuat dari hasil analisis lalu diperiksa ulang</small></div></div>
          </div>
          <button className="button button-outline full-width" onClick={() => onNavigate('workspace')}>Lanjutkan <ArrowRight size={15} /></button>
        </section>
      </div>

      <section className="panel">
        <div className="panel-heading"><div><h3>Penjualan terbaru</h3><p>Transaksi terakhir dari data contoh atau dataset yang sudah dimasukkan.</p></div><button className="text-button" onClick={() => onNavigate('agents')}>Tanya agent <ArrowRight size={14} /></button></div>
        {recentSales.length === 0 ? (
          <div className="empty-inline">Belum ada transaksi penjualan di workspace ini.</div>
        ) : (
          <div className="table-wrap">
            <table className="crud-table">
              <thead><tr><th>Tanggal</th><th>Kode</th><th>Produk</th><th>Qty</th><th>Total</th></tr></thead>
              <tbody>
                {recentSales.map((sale) => (
                  <tr key={sale.id}><td>{sale.sale_date}</td><td>{sale.code}</td><td>{sale.product_name}</td><td>{formatNumber(sale.quantity)}</td><td>{formatCurrency(sale.total)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <div className="info-strip"><div className="info-icon"><ShieldCheck size={18} /></div><div><strong>Berbasis data yang bisa diperiksa</strong><p>Perhitungan penjualan dilakukan oleh Pandas di backend. Gemini hanya menyusun narasi dari ringkasan tersebut, lalu setiap angka diperiksa ulang terhadap hasil analisis.</p></div><span className="info-tag">LOCAL DEMO</span></div>
    </div>
  )
}

function MetricCard({ label, value, note, icon: Icon, accent }: { label: string; value: string; note: string; icon: typeof Database; accent: string }) {
  return <div className="metric-card"><div className="metric-top"><span>{label}</span><span className={`metric-icon ${accent}`}><Icon size={18} /></span></div><div className="metric-value">{value}</div><div className="metric-note">{note}</div></div>
}

function WorkspacePage({ onDatasetChanged }: { onDatasetChanged: () => void }) {
  const [dataset, setDataset] = useState<Dataset | null>(null)
  const [mapping, setMapping] = useState<DatasetMapping>({ transaction_date: '', product_name: '', quantity: '', unit_price: null, total_amount: null, category: null })
  const [validation, setValidation] = useState<ValidationResult | null>(null)
  const [analytics, setAnalytics] = useState<AnalyticsResult | null>(null)
  const [busy, setBusy] = useState<'upload' | 'validate' | 'analyze' | null>(null)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [dragActive, setDragActive] = useState(false)

  const handleUpload = async (file?: File) => {
    if (!file) return
    setError(''); setSuccess(''); setValidation(null); setAnalytics(null)
    const extension = file.name.split('.').pop()?.toLowerCase()
    if (!['csv', 'xlsx'].includes(extension || '')) { setError('Format file belum didukung. Gunakan CSV atau XLSX.'); return }
    if (file.size > 10 * 1024 * 1024) { setError('Ukuran file melebihi batas 10 MB.'); return }
    setBusy('upload')
    try {
      const uploaded = await api.uploadDataset(file)
      setDataset(uploaded)
      setMapping({
        transaction_date: uploaded.auto_mapping.transaction_date || '',
        product_name: uploaded.auto_mapping.product_name || '',
        quantity: uploaded.auto_mapping.quantity || '',
        unit_price: uploaded.auto_mapping.unit_price || null,
        total_amount: uploaded.auto_mapping.total_amount || null,
        category: uploaded.auto_mapping.category || null,
      })
      setSuccess('Dataset berhasil diunggah. Periksa pemetaan kolom sebelum validasi.')
      onDatasetChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload dataset gagal.')
    } finally {
      setBusy(null)
    }
  }

  const updateMapping = (field: keyof DatasetMapping, value: string) => {
    setMapping((current) => ({ ...current, [field]: value || null }))
    setValidation(null); setAnalytics(null)
  }

  const validateAndAnalyze = async () => {
    if (!dataset) return
    setBusy('validate'); setError(''); setSuccess(''); setAnalytics(null)
    try {
      if (!mapping.transaction_date || !mapping.product_name || !mapping.quantity) {
        throw new Error('Pilih kolom tanggal transaksi, nama produk, dan quantity terlebih dahulu.')
      }
      if (!mapping.total_amount && !mapping.unit_price) throw new Error('Pilih kolom total penjualan atau harga satuan.')
      const result = await api.validateDataset(dataset.id, mapping)
      setValidation(result)
      onDatasetChanged()
      if (!result.is_valid) {
        setError(`Validasi menemukan ${result.invalid_rows} baris bermasalah. Periksa detail di bawah.`)
        return
      }
      setSuccess('Validasi berhasil. Menghitung ringkasan penjualan dari dataset...')
      setBusy('analyze')
      const calculated = await api.analyzeDataset(dataset.id)
      setAnalytics(calculated)
      setSuccess('Dataset berhasil divalidasi dan dianalisis menggunakan Pandas.')
      onDatasetChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Validasi atau analisis gagal.')
    } finally {
      setBusy(null)
    }
  }

  const handleDrop = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault(); setDragActive(false)
    void handleUpload(event.dataTransfer.files?.[0])
  }

  return (
    <div className="content-stack">
      <div className="workspace-intro"><div className="intro-icon"><Sparkles size={20} /></div><div><strong>Mulai dari data yang bisa dipercaya</strong><p>Unggah dataset transaksi, cocokkan kolom, lalu jalankan validasi dan analisis numerik.</p></div><div className="intro-step">LANGKAH 01 <span> / 03</span></div></div>
      {error && <AlertBanner type="error" message={error} onClose={() => setError('')} />}
      {success && <AlertBanner type="success" message={success} onClose={() => setSuccess('')} />}

      <section className="panel upload-panel">
        <div className="panel-heading"><div><div className="eyebrow">PENGUMPULAN DATA</div><h3>Unggah dataset penjualan</h3><p>Format CSV atau XLSX · Maksimal 10 MB per file.</p></div><span className="panel-step">01</span></div>
        <label className={`dropzone ${dragActive ? 'drag-active' : ''} ${busy === 'upload' ? 'dropzone-busy' : ''}`} onDragOver={(e) => { e.preventDefault(); setDragActive(true) }} onDragLeave={() => setDragActive(false)} onDrop={handleDrop}>
          <input type="file" accept=".csv,.xlsx" disabled={busy !== null} onChange={(e) => { void handleUpload(e.target.files?.[0]); e.currentTarget.value = '' }} />
          <div className="upload-icon">{busy === 'upload' ? <LoaderCircle className="spin" size={25} /> : <UploadCloud size={25} />}</div>
          <strong>{busy === 'upload' ? 'Mengunggah dan membaca data...' : 'Seret file ke sini, atau pilih dari komputer'}</strong>
          <span>CSV atau XLSX, maksimal 10 MB</span>
          <span className="browse-label">Pilih file <ArrowRight size={13} /></span>
        </label>
        <div className="sample-download"><FileSpreadsheet size={14} /><span>Butuh contoh? <a href="/sample_sales.csv" download>Unduh contoh data penjualan (CSV)</a></span></div>
        {dataset && <div className="uploaded-file"><div className="file-icon"><FileSpreadsheet size={20} /></div><div className="file-meta"><strong>{dataset.filename}</strong><span>{formatFileSize(dataset.file_size)} · {formatNumber(dataset.row_count)} baris · {dataset.columns.length} kolom</span></div><span className={`status-badge ${dataset.status}`}>{dataset.status.replace('_', ' ')}</span><button className="icon-button" onClick={() => { setDataset(null); setValidation(null); setAnalytics(null); setSuccess(''); setError('') }} aria-label="Hapus pilihan dataset"><X size={17} /></button></div>}
      </section>

      {dataset && <>
        <section className="panel mapping-panel">
          <div className="panel-heading"><div><div className="eyebrow">PEMETAAN KOLOM</div><h3>Cocokkan kolom data</h3><p>Kolom dicocokkan otomatis berdasarkan nama. Pastikan setiap pilihan sudah benar.</p></div><span className="panel-step">02</span></div>
          <div className="mapping-grid">
            <MappingSelect label="Tanggal transaksi" required value={mapping.transaction_date} columns={dataset.columns} onChange={(value) => updateMapping('transaction_date', value)} />
            <MappingSelect label="Nama produk" required value={mapping.product_name} columns={dataset.columns} onChange={(value) => updateMapping('product_name', value)} />
            <MappingSelect label="Quantity" required value={mapping.quantity} columns={dataset.columns} onChange={(value) => updateMapping('quantity', value)} />
            <MappingSelect label="Total penjualan" value={mapping.total_amount || ''} columns={dataset.columns} onChange={(value) => updateMapping('total_amount', value)} optional />
            <MappingSelect label="Harga satuan" value={mapping.unit_price || ''} columns={dataset.columns} onChange={(value) => updateMapping('unit_price', value)} optional />
            <MappingSelect label="Kategori" value={mapping.category || ''} columns={dataset.columns} onChange={(value) => updateMapping('category', value)} optional />
          </div>
          <div className="mapping-note"><CircleHelp size={15} /><span>Isi minimal tanggal, nama produk, quantity, dan salah satu dari total penjualan atau harga satuan.</span></div>
        </section>

        <section className="panel preview-panel">
          <div className="panel-heading"><div><div className="eyebrow">PRATINJAU DATA</div><h3>Periksa baris yang diunggah</h3><p>Pratinjau menampilkan maksimal 8 baris pertama dari file.</p></div><span className="row-count">{formatNumber(dataset.row_count)} baris</span></div>
          <div className="table-wrap"><table><thead><tr>{dataset.columns.map((column) => <th key={column}>{column}</th>)}</tr></thead><tbody>{dataset.preview.map((row, index) => <tr key={index}>{dataset.columns.map((column) => <td key={column}>{String(row[column] ?? '—')}</td>)}</tr>)}</tbody></table></div>
        </section>

        <div className="workspace-actions"><div><strong>Siap memvalidasi?</strong><span>Angka analisis akan dihitung dari data yang berhasil dipetakan.</span></div><button className="button button-primary" onClick={() => void validateAndAnalyze()} disabled={busy !== null}>{busy === 'validate' || busy === 'analyze' ? <LoaderCircle className="spin" size={16} /> : <Zap size={16} />}{busy === 'validate' ? 'Memvalidasi...' : busy === 'analyze' ? 'Menganalisis...' : 'Validasi & analisis'}<ArrowRight size={15} /></button></div>

        {validation && <ValidationPanel result={validation} />}
        {analytics && <AnalyticsPanel result={analytics} />}
      </>}
    </div>
  )
}

function MappingSelect({ label, required, optional, value, columns, onChange }: { label: string; required?: boolean; optional?: boolean; value: string; columns: string[]; onChange: (value: string) => void }) {
  return <label className="field-group"><span>{label} {required ? <i className="required-mark">*</i> : <small>Opsional</small>}</span><select value={value} onChange={(e) => onChange(e.target.value)}><option value="">{optional ? 'Tidak dipetakan' : 'Pilih kolom'}</option>{columns.map((column) => <option key={column} value={column}>{column}</option>)}</select></label>
}

function ValidationPanel({ result }: { result: ValidationResult }) {
  return <section className="panel validation-panel"><div className="panel-heading"><div><div className="eyebrow">PEMERIKSAAN KUALITAS DATA</div><h3>Hasil validasi</h3><p>Hasil pemeriksaan struktur dan isi dataset.</p></div><span className={`status-badge ${result.is_valid ? 'validated' : 'validation_failed'}`}>{result.is_valid ? 'Lolos' : 'Perlu perbaikan'}</span></div><div className="validation-metrics"><div><span>Total baris</span><strong>{formatNumber(result.total_rows)}</strong></div><div><span>Baris valid</span><strong className="success-text">{formatNumber(result.valid_rows)}</strong></div><div><span>Baris bermasalah</span><strong className={result.invalid_rows > 0 ? 'danger-text' : ''}>{formatNumber(result.invalid_rows)}</strong></div></div>{result.errors.length > 0 && <div className="issue-list"><strong><AlertCircle size={15} /> Masalah yang ditemukan</strong>{result.errors.slice(0, 8).map((item, index) => <div className="issue-row" key={index}><span>{item.row ? `Baris ${item.row}` : item.column}</span><p>{item.message}</p></div>)}</div>}{result.warnings.length > 0 && <div className="warning-list">{result.warnings.map((warning, index) => <p key={index}><AlertCircle size={14} />{warning}</p>)}</div>}</section>
}

function AnalyticsPanel({ result }: { result: AnalyticsResult }) {
  const maxRevenue = Math.max(...result.sales_trend.map((item) => item.revenue), 1)
  return <section className="panel analytics-panel"><div className="panel-heading"><div><div className="eyebrow">ANALISIS PENJUALAN PANDAS</div><h3>Ringkasan performa penjualan</h3><p>Perhitungan deterministik berdasarkan dataset: {result.dataset_name}</p></div><span className="status-badge validated"><CheckCircle2 size={13} /> Terhitung</span></div><div className="analytics-kpis"><div className="analytics-kpi"><span>Total revenue</span><strong>{formatCurrency(result.total_revenue)}</strong><small>Dalam periode dataset</small></div><div className="analytics-kpi"><span>Unit terjual</span><strong>{formatNumber(result.units_sold)}</strong><small>Total quantity</small></div><div className="analytics-kpi"><span>Transaksi</span><strong>{formatNumber(result.transactions)}</strong><small>Baris transaksi valid</small></div><div className="analytics-kpi"><span>Produk unik</span><strong>{formatNumber(result.unique_products)}</strong><small>Produk teridentifikasi</small></div></div>
    <div className="analytics-bottom"><div className="analytics-chart-block"><div className="chart-title"><strong>Tren penjualan bulanan</strong><span>{result.date_range.start || '—'} — {result.date_range.end || '—'}</span></div>{result.sales_trend.length === 0 ? <p className="muted-copy">Tidak ada data tren yang dapat ditampilkan.</p> : <div className="bar-chart">{result.sales_trend.map((item) => <div className="bar-column" key={item.period}><div className="bar-value" title={formatCurrency(item.revenue)}>{formatCurrency(item.revenue)}</div><div className="bar-track"><div className="bar-fill" style={{ height: `${Math.max(6, item.revenue / maxRevenue * 100)}%` }} /></div><span>{item.period}</span></div>)}</div>}</div>
      <div className="top-products-block"><div className="chart-title"><strong>Produk teratas</strong><span>Berdasarkan revenue</span></div>{result.top_products.length === 0 ? <p className="muted-copy">Belum ada produk.</p> : result.top_products.map((product, index) => <div className="top-product-row" key={product.product}><span className="rank-pill">0{index + 1}</span><div className="top-product-meta"><strong>{product.product}</strong><small>{formatNumber(product.units_sold)} unit terjual</small></div><b>{formatCurrency(product.revenue)}</b></div>)}</div></div>
    <div className="calculation-note"><CircleHelp size={14} />{result.calculation_note}</div>
  </section>
}

function DatasetRow({ dataset }: { dataset: Dataset }) {
  const date = new Date(dataset.created_at)
  return <div className="dataset-row"><div className="dataset-file-icon"><FileSpreadsheet size={18} /></div><div className="dataset-row-main"><strong>{dataset.filename}</strong><span>{formatFileSize(dataset.file_size)} · {formatNumber(dataset.row_count)} baris · {dataset.columns.length} kolom</span></div><div className="dataset-row-date">{Number.isNaN(date.getTime()) ? '—' : date.toLocaleDateString('id-ID', { day: '2-digit', month: 'short', year: 'numeric' })}</div><span className={`status-badge ${dataset.status}`}>{dataset.status.replace('_', ' ')}</span></div>
}

function EmptyState({ icon: Icon, title, description, action, onAction }: { icon: typeof Database; title: string; description: string; action: string; onAction: () => void }) {
  return <div className="empty-state"><div className="empty-icon"><Icon size={22} /></div><strong>{title}</strong><p>{description}</p><button className="button button-outline" onClick={onAction}>{action} <ArrowRight size={14} /></button></div>
}

function AlertBanner({ type, message, onClose }: { type: 'error' | 'success'; message: string; onClose: () => void }) {
  return <div className={`alert-banner ${type}`}><span>{type === 'error' ? <AlertCircle size={17} /> : <CheckCircle2 size={17} />}</span><p>{message}</p><button className="icon-button" onClick={onClose} aria-label="Tutup notifikasi"><X size={16} /></button></div>
}

export default App
