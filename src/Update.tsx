import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Download, LoaderCircle, RefreshCw } from 'lucide-react'
import { api } from './api'
import './update.css'

type Version = {
  version: string
  latest: string | null
  managed: boolean
  status: 'idle' | 'installing' | 'restarting' | 'error'
  message: string
  token: string
}

function active(info: Version) {
  return info.status === 'installing' || info.status === 'restarting'
}

export default function Update({ editing }: { editing: boolean }) {
  const [info, setInfo] = useState<Version>()
  const [checking, setChecking] = useState(false)
  const [failure, setFailure] = useState('')
  const [posting, setPosting] = useState(false)
  const [installed, setInstalled] = useState(false)

  async function check() {
    setChecking(true)
    setFailure('')
    try {
      const current = await api<Version>('/update')
      setInfo(current)
      if (current.managed && !active(current)) {
        setInfo(await api<Version>('/update/check'))
      }
    } catch {
      setFailure('Chưa kiểm tra được phiên bản. Hãy thử lại.')
    } finally {
      setChecking(false)
    }
  }

  useEffect(() => {
    void check()
  }, [])

  async function install() {
    if (!info?.latest || posting) return
    setPosting(true)
    setFailure('')
    try {
      const response = await fetch('/api/update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Elecare-Token': info.token },
        body: JSON.stringify({ version: info.latest }),
      })
      if (!response.ok) {
        const error = await response.json().catch(() => null)
        setFailure(
          typeof error?.detail === 'string' ? error.detail : 'Hãy kiểm tra lại phiên bản trước khi cập nhật.',
        )
        return
      }
      const next: Version = await response.json()
      setInfo(next)
      if (next.version !== info.version) setInstalled(true)
    } catch {
      setFailure('Mất kết nối với Elecare. Hãy kiểm tra lại phiên bản.')
    } finally {
      setPosting(false)
    }
  }

  const updating = info && active(info) && !failure
  const version = info?.version
  useEffect(() => {
    if (!updating) return
    let cancelled = false
    let timer: number
    let lastReply = Date.now()
    async function poll() {
      try {
        const current = await api<Version>('/update')
        if (cancelled) return
        lastReply = Date.now()
        setInfo(current)
        if (current.version !== version) {
          setInstalled(true)
          return
        }
        if (!active(current)) return
      } catch {
        // The launcher briefly stops serving HTTP while replacing the running version.
        if (cancelled) return
        if (Date.now() - lastReply > 90000) {
          setFailure('Chưa kết nối lại được. Mở lại Elecare rồi kiểm tra phiên bản.')
          return
        }
      }
      timer = window.setTimeout(poll, 1500)
    }
    timer = window.setTimeout(poll, 1500)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [updating, version])

  useEffect(() => {
    // Another tab can start an update while an editor or import is still open.
    if (installed && !editing) window.location.reload()
  }, [installed, editing])

  const error = failure || (info?.status === 'error' && info.message)
  const available = info?.managed && info.latest && info.latest !== version
  const busy = posting || updating
  return (
    <footer className="version-panel">
      <div>
        <span>{version ? 'Elecare v' + version : 'Phiên bản Elecare'}</span>
        {info?.managed !== false && (
          <button
            className="icon-btn"
            aria-label="Kiểm tra cập nhật"
            title="Kiểm tra cập nhật"
            disabled={busy || checking}
            onClick={check}
          >
            <RefreshCw className={checking ? 'spin' : ''} />
          </button>
        )}
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : info && !info.managed ? (
        <p>
          Dùng{' '}
          <a href="https://github.com/phamthaiquang/elecare#readme" target="_blank" rel="noreferrer">
            bộ cài nhanh
          </a>{' '}
          để cập nhật ngay tại đây.
        </p>
      ) : available ? (
        <button className="btn primary small" disabled={busy || checking} onClick={install}>
          <Download /> Cập nhật v{info.latest}
        </button>
      ) : (
        <p role="status">{checking ? 'Đang kiểm tra phiên bản…' : info?.message || 'Đã dùng bản mới nhất'}</p>
      )}
      {busy &&
        !editing &&
        createPortal(
          <dialog
            className="modal update-progress"
            aria-label="Đang cập nhật Elecare"
            ref={(el) => {
              if (el && !el.open) el.showModal()
            }}
            onCancel={(event) => event.preventDefault()}
          >
            <h2>
              <LoaderCircle className="spin" />
              Đang cập nhật Elecare
            </h2>
            <p role="status">{posting ? 'Đang gửi yêu cầu…' : info?.message || 'Vui lòng chờ…'}</p>
            <p>Trang sẽ tự tải lại khi cập nhật xong.</p>
          </dialog>,
          document.body,
        )}
    </footer>
  )
}
