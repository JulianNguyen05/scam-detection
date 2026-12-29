import { useEffect, useState, type FormEvent } from 'react'
import {
  analyzeText,
  getHealth,
  type AnalysisResult,
  type Channel,
  type Language,
  type Risk,
} from './api'

const RISK: Record<Risk, { icon: string; title: string; advice: string }> = {
  0: {
    icon: '○',
    title: 'Chưa phát hiện dấu hiệu lừa đảo',
    advice: 'Vẫn không chia sẻ mã OTP hay mật khẩu cho bất kỳ ai.',
  },
  1: {
    icon: '!',
    title: 'Có dấu hiệu đáng ngờ',
    advice: 'Đừng vội làm theo. Hỏi người thân hoặc tự gọi lại số chính thức.',
  },
  2: {
    icon: '⚠',
    title: 'Nguy cơ lừa đảo cao',
    advice: 'Ngừng trao đổi. Không chuyển tiền, không bấm liên kết.',
  },
  3: {
    icon: '⛔',
    title: 'Rất có thể đang bị lừa đảo',
    advice: 'Dừng ngay. Không đọc mã OTP, không chuyển tiền, không cài ứng dụng.',
  },
}

type ServerState = 'checking' | 'ready' | 'no-model' | 'offline'

const SERVER_MESSAGE: Partial<Record<ServerState, string>> = {
  'no-model': 'Mô hình chưa sẵn sàng nên chưa thể phân tích.',
  offline: 'Không kết nối được máy chủ. Hãy kiểm tra máy chủ rồi tải lại trang.',
}

export function App() {
  const [server, setServer] = useState<ServerState>('checking')
  const [text, setText] = useState('')
  const [channel, setChannel] = useState<Channel>('message')
  const [lang, setLang] = useState<Language>('vi')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<AnalysisResult | null>(null)

  useEffect(() => {
    getHealth()
      .then((h) => setServer(h.model_ready ? 'ready' : 'no-model'))
      .catch(() => setServer('offline'))
  }, [])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setResult(null)
    try {
      setResult(await analyzeText({ text, lang, channel }))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Không phân tích được')
    } finally {
      setBusy(false)
    }
  }

  const notice = SERVER_MESSAGE[server]

  return (
    <main>
      <h1>Kiểm tra lừa đảo</h1>
      <p>Dán tin nhắn hoặc nội dung cuộc gọi để tìm dấu hiệu lừa đảo.</p>
      {notice && (
        <p className="notice" role="status">
          {notice}
        </p>
      )}

      <form onSubmit={submit}>
        <div className="options">
          <label>
            Loại nội dung
            <select value={channel} onChange={(e) => setChannel(e.target.value as Channel)}>
              <option value="message">Tin nhắn</option>
              <option value="call">Cuộc gọi</option>
            </select>
          </label>
          <label>
            Ngôn ngữ
            <select value={lang} onChange={(e) => setLang(e.target.value as Language)}>
              <option value="vi">Tiếng Việt</option>
              <option value="en">Tiếng Anh</option>
            </select>
          </label>
        </div>
        <label>
          Nội dung{channel === 'call' && ' (mỗi lượt nói một dòng)'}
          <textarea
            rows={8}
            maxLength={20000}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        </label>
        <button disabled={busy || server !== 'ready' || !text.trim()}>
          {busy ? 'Đang phân tích…' : 'Kiểm tra'}
        </button>
      </form>

      {error && (
        <p className="notice" role="alert">
          {error}
        </p>
      )}
      {result && <Result result={result} />}
    </main>
  )
}

function Result({ result }: { result: AnalysisResult }) {
  const risk = RISK[result.overall_risk]
  return (
    <section className={`result risk-${result.overall_risk}`} role="alert">
      <h2>
        <span aria-hidden="true">{risk.icon}</span> {risk.title}
      </h2>
      <p>{risk.advice}</p>
      <ol>
        {result.turns.map((turn) => (
          <li key={turn.index}>
            {turn.text} <small>{RISK[turn.risk].title}</small>
          </li>
        ))}
      </ol>
      <small>Kết quả chỉ để tham khảo, mô hình có thể sai.</small>
    </section>
  )
}
