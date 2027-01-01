import { useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from 'react'
import WorkflowPanel from './WorkflowPanel'
import { AlertCircle, LoaderCircle, Send, ShieldCheck, Sparkles, Workflow } from 'lucide-react'
import { api } from '../services/api'
import type { AgentReply } from '../types/api'

interface ChatMessage {
  role: 'user' | 'agent'
  text: string
  generator?: AgentReply['generator']
  note?: string | null
}

const quickPrompts = [
  'Produk mana yang stoknya perlu diisi ulang?',
  'Bagaimana performa penjualan saya?',
  'Ada approval yang masih menunggu?',
]

const MAX_LENGTH = 1000

function ChatPanel() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const listRef = useRef<HTMLDivElement>(null)

  const send = async (text: string) => {
    const message = text.trim()
    if (!message || busy) return
    setError('')
    setInput('')
    setMessages((current) => [...current, { role: 'user', text: message }])
    setBusy(true)
    try {
      const result = await api.chat(message)
      setMessages((current) => [
        ...current,
        { role: 'agent', text: result.reply, generator: result.generator, note: result.note },
      ])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Agent tidak dapat menjawab saat ini.')
    } finally {
      setBusy(false)
      window.setTimeout(() => listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' }), 50)
    }
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    void send(input)
  }

  const handleKey = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void send(input)
    }
  }

  return (
    <div className="agent-layout">
      <section className="panel agent-chat">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">NEXUS BUSINESS AGENT</div>
            <h3>Tanya tentang data bisnis Anda</h3>
            <p>Agent membaca stok, penjualan, dan approval dari workspace ini. Agent tidak mengubah data.</p>
          </div>
          <span className="sparkle-chip"><Sparkles size={15} /></span>
        </div>

        <div className="chat-list" ref={listRef} aria-live="polite">
          {messages.length === 0 && (
            <div className="chat-empty">
              <strong>Mulai dengan salah satu pertanyaan ini</strong>
              <div className="quick-prompts">
                {quickPrompts.map((prompt) => (
                  <button key={prompt} className="quick-prompt" onClick={() => void send(prompt)} disabled={busy}>{prompt}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((item, index) => (
            <div key={index} className={`chat-row ${item.role}`}>
              <div className={`chat-bubble ${item.role}`}>
                {item.role === 'agent' ? renderReply(item.text) : <p>{item.text}</p>}
                {item.role === 'agent' && (
                  <small className="chat-meta">
                    {item.generator === 'gemini' ? 'Dijawab oleh Gemini' : 'Dijawab dari data lokal'}
                    {item.note ? ` · ${item.note}` : ''}
                  </small>
                )}
              </div>
            </div>
          ))}
          {busy && (
            <div className="chat-row agent">
              <div className="chat-bubble agent chat-thinking"><LoaderCircle className="spin" size={15} /> Agent sedang menganalisis data...</div>
            </div>
          )}
        </div>

        {error && <div className="alert-banner error"><span><AlertCircle size={16} /></span><p>{error}</p></div>}

        <form className="chat-input" onSubmit={handleSubmit}>
          <textarea
            value={input}
            maxLength={MAX_LENGTH}
            rows={2}
            placeholder="Tulis pertanyaan Anda. Enter untuk kirim, Shift+Enter untuk baris baru."
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={handleKey}
            disabled={busy}
          />
          <div className="chat-input-foot">
            <span>{input.length}/{MAX_LENGTH}</span>
            <button type="submit" className="button button-primary" disabled={busy || !input.trim()}>
              <Send size={15} /> Kirim
            </button>
          </div>
        </form>
      </section>

      <aside className="panel agent-side">
        <div className="panel-heading">
          <div>
            <div className="eyebrow">ATURAN AGENT</div>
            <h3>Yang boleh dan tidak boleh</h3>
          </div>
          <span className="sparkle-chip"><Workflow size={15} /></span>
        </div>
        <ul className="rule-list">
          <li><ShieldCheck size={15} /> Agent hanya membaca data workspace Anda.</li>
          <li><ShieldCheck size={15} /> Harga, stok, dan transaksi tidak berubah tanpa approval.</li>
          <li><ShieldCheck size={15} /> Tindakan berisiko diteruskan ke Approval Center.</li>
          <li><ShieldCheck size={15} /> Angka berasal dari database, bukan dari tebakan AI.</li>
        </ul>
        <p className="muted-copy">Jika Gemini belum dikonfigurasi, agent tetap menjawab dari data yang sama dan menandainya sebagai mode lokal.</p>
      </aside>
    </div>
  )
}

// Penampil Markdown sederhana: judul (###), bullet (* atau -), dan **tebal**. Tidak memakai HTML mentah.
function renderReply(text: string): ReactNode {
  const blocks: ReactNode[] = []
  let bullets: string[] = []

  const flushBullets = () => {
    if (bullets.length === 0) return
    blocks.push(
      <ul key={`ul-${blocks.length}`}>
        {bullets.map((item, index) => <li key={index}>{inlineBold(item)}</li>)}
      </ul>,
    )
    bullets = []
  }

  text.split('\n').forEach((raw, index) => {
    const line = raw.trimEnd()
    const bullet = line.match(/^\s*[*-]\s+(.*)$/)
    if (bullet) {
      bullets.push(bullet[1])
      return
    }
    flushBullets()
    if (/^\s*-{3,}\s*$/.test(line) || line.trim() === '') return
    const heading = line.match(/^#{1,6}\s+(.*)$/)
    if (heading) {
      blocks.push(<h4 key={index}>{inlineBold(heading[1].replace(/\*+/g, ''))}</h4>)
      return
    }
    blocks.push(<p key={index}>{inlineBold(line)}</p>)
  })
  flushBullets()
  return <div className="reply-body">{blocks}</div>
}

function inlineBold(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).filter(Boolean).map((part, index) =>
    part.startsWith('**') && part.endsWith('**')
      ? <strong key={index}>{part.slice(2, -2)}</strong>
      : <span key={index}>{part.replace(/\*/g, '')}</span>,
  )
}

export default function AgentCenter() {
  const [tab, setTab] = useState<'workflow' | 'chat'>('workflow')
  return (
    <div className="content-stack">
      <div className="filter-tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'workflow'} className={tab === 'workflow' ? 'active' : ''} onClick={() => setTab('workflow')}>Workflow multi-agent</button>
        <button role="tab" aria-selected={tab === 'chat'} className={tab === 'chat' ? 'active' : ''} onClick={() => setTab('chat')}>Tanya agent (chat)</button>
      </div>
      {tab === 'workflow' ? <WorkflowPanel /> : <ChatPanel />}
    </div>
  )
}
