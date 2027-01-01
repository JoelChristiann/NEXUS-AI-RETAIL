import { useState, type FormEvent } from 'react'
import { AlertCircle, ArrowRight, CheckCircle2, LoaderCircle, Network, ShieldCheck, X } from 'lucide-react'
import { api, tokenStore } from '../services/api'
import type { AuthUser } from '../types/api'

interface AuthPageProps {
  onAuthenticated: (user: AuthUser) => void
}

type Mode = 'login' | 'register'

const highlights = [
  'Hitung revenue dan tren bulanan dengan Pandas, bukan tebakan AI',
  'Strategi kampanye disusun dari ringkasan data yang sudah dihitung',
  'Setiap angka di strategi diperiksa ulang sebelum ditampilkan',
]

export default function AuthPage({ onAuthenticated }: AuthPageProps) {
  const [mode, setMode] = useState<Mode>('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const switchMode = () => {
    setMode((current) => (current === 'login' ? 'register' : 'login'))
    setError('')
  }

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')

    if (mode === 'register') {
      if (name.trim().length < 2) {
        setError('Nama minimal 2 karakter.')
        return
      }
      if (password.length < 8) {
        setError('Password minimal 8 karakter.')
        return
      }
    }

    setBusy(true)
    try {
      const response = mode === 'register'
        ? await api.register(name.trim(), email.trim(), password)
        : await api.login(email.trim(), password)
      tokenStore.set(response.access_token)
      onAuthenticated(response.user)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Autentikasi gagal. Coba lagi.')
    } finally {
      setBusy(false)
    }
  }

  const isRegister = mode === 'register'

  return (
    <div className="auth-shell">
      <div className="auth-page">
        <section className="auth-hero">
          <div className="brand-lockup auth-brand">
            <div className="brand-mark"><Network size={21} strokeWidth={2.2} /></div>
            <div className="brand-copy"><strong>NEXUS<span>AI</span></strong><small>RETAIL INTELLIGENCE</small></div>
          </div>
          <h1>Dari data penjualan ke strategi kampanye yang bisa dipercaya.</h1>
          <p>Platform untuk UMKM retail: unggah data, validasi, analisis, lalu susun kampanye pemasaran.</p>
          <div className="auth-points">
            {highlights.map((item) => (
              <div key={item}><ShieldCheck size={16} /><span>{item}</span></div>
            ))}
          </div>
        </section>

        <section className="auth-panel">
          <div className="auth-card">
            <div className="eyebrow">{isRegister ? 'BUAT AKUN' : 'MASUK'}</div>
            <h2>{isRegister ? 'Mulai workspace Anda' : 'Selamat datang kembali'}</h2>
            <p>{isRegister ? 'Data dan kampanye Anda hanya dapat diakses oleh akun ini.' : 'Masuk untuk melanjutkan analisis dan kampanye Anda.'}</p>

            {error && (
              <div className="alert-banner error auth-alert">
                <span><AlertCircle size={16} /></span>
                <p>{error}</p>
                <button className="icon-button" onClick={() => setError('')} aria-label="Tutup notifikasi"><X size={15} /></button>
              </div>
            )}

            <form className="auth-form" onSubmit={submit}>
              {isRegister && (
                <label className="field-group">
                  <span>Nama lengkap</span>
                  <input className="text-input" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" maxLength={120} required />
                </label>
              )}
              <label className="field-group">
                <span>Email</span>
                <input className="text-input" type="email" placeholder="nama@contoh.com" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" maxLength={255} required />
              </label>
              <label className="field-group">
                <span>Password</span>
                <input
                  className="text-input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  minLength={isRegister ? 8 : 1}
                  maxLength={128}
                  required
                />
              </label>
              <button className="button button-primary full-width" type="submit" disabled={busy}>
                {busy ? <LoaderCircle className="spin" size={16} /> : <CheckCircle2 size={16} />}
                {busy ? 'Memproses...' : isRegister ? 'Buat akun' : 'Masuk'}
                {!busy && <ArrowRight size={15} />}
              </button>
            </form>

            <p className="auth-switch">
              {isRegister ? 'Sudah punya akun? ' : 'Belum punya akun? '}
              <button type="button" onClick={switchMode}>{isRegister ? 'Masuk' : 'Daftar sekarang'}</button>
            </p>
          </div>
        </section>
      </div>
      <footer className="page-footer auth-footer">
        <span>© {new Date().getFullYear()} NEXUS AI · Retail Marketing Intelligence</span>
        <span>Dibuat untuk keputusan retail yang lebih baik</span>
      </footer>
    </div>
  )
}
