import { useState, type FormEvent } from 'react'
import { AlertCircle, CheckCircle2, LoaderCircle } from 'lucide-react'
import { api } from '../services/api'
import type { AuthUser } from '../types/api'

interface SettingsPageProps {
  user: AuthUser
  onUserChanged: (user: AuthUser) => void
}

type Notice = { type: 'success' | 'error'; message: string } | null

export default function SettingsPage({ user, onUserChanged }: SettingsPageProps) {
  return (
    <div className="content-stack settings-grid">
      <ProfileForm user={user} onUserChanged={onUserChanged} />
      <PasswordForm />
    </div>
  )
}

function ProfileForm({ user, onUserChanged }: SettingsPageProps) {
  const [name, setName] = useState(user.name)
  const [workspaceName, setWorkspaceName] = useState(user.workspace_name)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<Notice>(null)

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setNotice(null)
    if (name.trim().length < 2 || workspaceName.trim().length < 2) {
      setNotice({ type: 'error', message: 'Nama dan nama workspace minimal 2 karakter.' })
      return
    }
    setBusy(true)
    try {
      const updated = await api.updateProfile({ name: name.trim(), workspace_name: workspaceName.trim() })
      onUserChanged(updated)
      setNotice({ type: 'success', message: 'Profil dan workspace berhasil disimpan.' })
    } catch (err) {
      setNotice({ type: 'error', message: err instanceof Error ? err.message : 'Gagal menyimpan profil.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <div className="eyebrow">PROFIL & WORKSPACE</div>
          <h3>Informasi akun</h3>
          <p>Nama workspace tampil di sidebar dan header.</p>
        </div>
      </div>
      {notice && <NoticeBar notice={notice} />}
      <form className="settings-form" onSubmit={save}>
        <label className="field-group">
          <span>Nama lengkap</span>
          <input className="text-input" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} required />
        </label>
        <label className="field-group">
          <span>Email</span>
          <input className="text-input" value={user.email} disabled />
          <small>Email dipakai sebagai nama login dan tidak dapat diubah.</small>
        </label>
        <label className="field-group">
          <span>Nama workspace</span>
          <input className="text-input" value={workspaceName} maxLength={120} onChange={(e) => setWorkspaceName(e.target.value)} required />
        </label>
        <div className="form-footer">
          <button className="button button-primary" type="submit" disabled={busy}>
            {busy ? <LoaderCircle className="spin" size={15} /> : null}
            {busy ? 'Menyimpan...' : 'Simpan perubahan'}
          </button>
        </div>
      </form>
    </section>
  )
}

function PasswordForm() {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<Notice>(null)

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setNotice(null)
    if (next.length < 8) {
      setNotice({ type: 'error', message: 'Password baru minimal 8 karakter.' })
      return
    }
    if (next !== confirmation) {
      setNotice({ type: 'error', message: 'Konfirmasi password tidak sama.' })
      return
    }
    setBusy(true)
    try {
      await api.changePassword(current, next)
      setCurrent(''); setNext(''); setConfirmation('')
      setNotice({ type: 'success', message: 'Password berhasil diganti.' })
    } catch (err) {
      setNotice({ type: 'error', message: err instanceof Error ? err.message : 'Gagal mengganti password.' })
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <div className="eyebrow">KEAMANAN</div>
          <h3>Ganti password</h3>
          <p>Gunakan minimal 8 karakter yang sulit ditebak.</p>
        </div>
      </div>
      {notice && <NoticeBar notice={notice} />}
      <form className="settings-form" onSubmit={save}>
        <label className="field-group">
          <span>Password saat ini</span>
          <input className="text-input" type="password" value={current} autoComplete="current-password" onChange={(e) => setCurrent(e.target.value)} required />
        </label>
        <label className="field-group">
          <span>Password baru</span>
          <input className="text-input" type="password" value={next} autoComplete="new-password" minLength={8} onChange={(e) => setNext(e.target.value)} required />
        </label>
        <label className="field-group">
          <span>Ulangi password baru</span>
          <input className="text-input" type="password" value={confirmation} autoComplete="new-password" minLength={8} onChange={(e) => setConfirmation(e.target.value)} required />
        </label>
        <div className="form-footer">
          <button className="button button-primary" type="submit" disabled={busy}>
            {busy ? <LoaderCircle className="spin" size={15} /> : null}
            {busy ? 'Memproses...' : 'Ganti password'}
          </button>
        </div>
      </form>
    </section>
  )
}

function NoticeBar({ notice }: { notice: NonNullable<Notice> }) {
  return (
    <div className={`alert-banner ${notice.type}`}>
      <span>{notice.type === 'error' ? <AlertCircle size={16} /> : <CheckCircle2 size={16} />}</span>
      <p>{notice.message}</p>
    </div>
  )
}
