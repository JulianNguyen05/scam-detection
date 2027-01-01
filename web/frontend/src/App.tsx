import { useEffect, useState, type FormEvent } from 'react'
import {
  analyzeAudio,
  analyzeText,
  getHealth,
  type AnalysisResult,
  type Channel,
  type Language,
  type Risk,
} from './api'

const TACTIC: Record<string, string> = {
  gia_danh: 'Giả danh người hoặc cơ quan',
  de_doa: 'Đe dọa',
  khan_cap: 'Hối thúc làm ngay',
  du_loi: 'Dụ bằng tiền hoặc quà',
  yeu_cau_thong_tin: 'Đòi mã OTP hoặc thông tin',
  yeu_cau_tien: 'Đòi chuyển tiền',
  cai_ung_dung: 'Bảo cài ứng dụng hoặc bấm liên kết',
  co_lap: 'Bảo giữ bí mật, không cho hỏi ai',
}

const EXAMPLES: { name: string; channel: Channel; text: string }[] = [
  {
    name: 'Cuộc gọi giả công an',
    channel: 'call',
    text: `Alo, tôi gọi từ công an thành phố, anh có phải chủ số điện thoại này không?
Dạ đúng rồi, có chuyện gì vậy ạ?
Tài khoản của anh liên quan đến một đường dây rửa tiền.
Tôi có làm gì đâu ạ.
Anh phải chuyển hết tiền sang tài khoản tạm giữ ngay hôm nay để chúng tôi kiểm tra.
Và không được nói chuyện này với bất kỳ ai, kể cả người nhà.`,
  },
  {
    name: 'Cuộc gọi giao hàng bình thường',
    channel: 'call',
    text: `Alo, em giao hàng đây, anh có ở nhà không ạ?
Anh đang đi làm, em gửi bảo vệ giúp anh nhé.
Dạ vâng, đơn này anh thanh toán rồi nên em gửi luôn ạ.
Cảm ơn em.`,
  },
]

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
  const [file, setFile] = useState<File | null>(null)
  const [audioReady, setAudioReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<AnalysisResult | null>(null)

  useEffect(() => {
    getHealth()
      .then((h) => {
        setServer(h.model_ready ? 'ready' : 'no-model')
        setAudioReady(h.audio_ready)
      })
      .catch(() => setServer('offline'))
  }, [])

  function showExample(example: (typeof EXAMPLES)[number]) {
    setChannel(example.channel)
    setLang('vi')
    setText(example.text)
    setResult(null)
    setError('')
  }

  async function check(analyze: () => Promise<AnalysisResult>) {
    setBusy(true)
    setError('')
    setResult(null)
    try {
      setResult(await analyze())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Không phân tích được')
    } finally {
      setBusy(false)
    }
  }

  function submitText(event: FormEvent) {
    event.preventDefault()
    void check(() => analyzeText({ text, lang, channel }))
  }

  function submitAudio(event: FormEvent) {
    event.preventDefault()
    if (file) void check(() => analyzeAudio(file, lang))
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

      <div className="examples">
        <span>Thử ví dụ:</span>
        {EXAMPLES.map((example) => (
          <button
            key={example.name}
            type="button"
            className="secondary"
            disabled={busy}
            onClick={() => showExample(example)}
          >
            {example.name}
          </button>
        ))}
      </div>

      <form onSubmit={submitText}>
        <div className="options">
          <label>
            Loại nội dung
            <select value={channel} onChange={(e) => setChannel(e.target.value as Channel)}>
              <option value="message">Một tin nhắn</option>
              <option value="call">Cuộc gọi hoặc đoạn chat</option>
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
        {lang === 'en' && (
          <p className="notice">Mô hình chưa được kiểm tra với tiếng Anh, kết quả dễ sai.</p>
        )}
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

      {audioReady && (
        <form className="audio" onSubmit={submitAudio}>
          <label>
            Hoặc chọn tệp ghi âm cuộc gọi (tối đa 24 MB, 10 phút)
            <input
              type="file"
              accept="audio/*,.m4a,.mp3,.wav,.ogg,.amr,.3gp"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </label>
          <button disabled={busy || server !== 'ready' || !file}>
            {busy ? 'Đang xử lý…' : 'Nghe và kiểm tra'}
          </button>
          <small>Tệp được xử lý trên máy chủ này rồi bỏ đi, không lưu lại.</small>
        </form>
      )}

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
  const found = new Map<string, number[]>()
  for (const turn of result.turns) {
    for (const { id } of turn.tactics) found.set(id, [...(found.get(id) ?? []), turn.index + 1])
  }
  const many = result.turns.length > 1
  return (
    <section className={`result risk-${result.overall_risk}`} role="alert">
      <h2>
        <span aria-hidden="true">{risk.icon}</span> {risk.title}
      </h2>
      <p className="advice">{risk.advice}</p>
      {many && result.first_alert_turn !== null && (
        <p>
          Cảnh báo từ câu thứ <strong>{result.first_alert_turn + 1}</strong> trong{' '}
          {result.turns.length} câu.
        </p>
      )}
      {result.overall_risk > 0 && found.size > 0 && (
        <>
          <h3>Dấu hiệu tìm thấy</h3>
          <ul>
            {[...found].map(([id, lines]) => (
              <li key={id}>
                {TACTIC[id] ?? id}
                {many && ` (câu ${lines.join(', ')})`}
              </li>
            ))}
          </ul>
        </>
      )}
      <h3>{many ? 'Diễn biến từng câu' : 'Nội dung đã kiểm tra'}</h3>
      <ol className="turns">
        {result.turns.map((turn) => (
          <li key={turn.index} className={`risk-${turn.risk}`}>
            {turn.text}
            <small>
              <span aria-hidden="true">{RISK[turn.risk].icon}</span>{' '}
              {turn.forecast ? 'Có thể sắp bị đòi tiền hoặc thông tin' : RISK[turn.risk].title}
            </small>
          </li>
        ))}
      </ol>
      <small>Kết quả chỉ để tham khảo, mô hình có thể sai. Bản mô hình: {result.model_version}</small>
    </section>
  )
}
