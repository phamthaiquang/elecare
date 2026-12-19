import { useEffect, useState } from 'react'
import { Cloud, FileText, FolderOpen, RefreshCw } from 'lucide-react'
import { api, message } from './api'
import type { Station } from './api'
import { caption, docState, Sheet } from './Workspace'

const states = {
  new: 'Mới',
  imported: 'Đã nhập',
  confirm: 'Cần xác nhận',
  waiting: 'Chờ tải',
  retry: 'Cần thử lại',
  removed: 'Đã chuyển hoặc xóa',
}
type Entry = {
  id: string
  path: string
  folder: string
  state: keyof typeof states
  detail: string
  station: string | null
}
type Data = {
  entries: Entry[]
  busy: boolean
  auto: boolean
  scanned: string | null
  folder: string | null
  fixed: boolean
  error: string
}
export default function Inbox({
  stations,
  open,
  refresh,
}: {
  stations: Station[]
  open: (id: string) => void
  refresh: () => void
}) {
  const [data, setData] = useState<Data>()
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('')
  const [working, setWorking] = useState(false)
  const [item, setItem] = useState<Entry>()
  const [target, setTarget] = useState('')
  const [remember, setRemember] = useState(false)
  useEffect(() => {
    let active = true
    let scanned: string | null | undefined
    async function poll() {
      try {
        const next = await api<Data>('/inbox')
        if (!active) return
        setData(next)
        if (next.scanned && next.scanned !== scanned && !next.busy) refresh()
        if (!next.busy) scanned = next.scanned
      } catch (e) {
        if (active) setError(message(e))
      }
    }
    void poll()
    const timer = setInterval(poll, 2000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])
  async function action(body: object, path = '') {
    setWorking(true)
    setError('')
    try {
      const result = await api<{ ok: boolean; detail?: string; station?: string }>('/inbox' + path, body)
      if (!result.ok && result.detail && item) {
        setItem({ ...item, detail: result.detail, state: 'confirm', station: result.station ?? null })
      } else setItem(undefined)
      setData(await api<Data>('/inbox'))
      refresh()
    } catch (e) {
      setError(message(e))
    } finally {
      setWorking(false)
    }
  }
  function inspect(row: Entry) {
    setItem(row)
    setRemember(false)
    setTarget(row.station || '')
    setError('')
  }
  const disabled = working || data?.busy
  const groups = new Map<string, Entry[]>()
  for (const r of data?.entries ?? []) {
    const p = stations.find((s) => s.id === r.station)?.profile
    const key = p ? p.code + ' · ' + p.first + ' – ' + p.last : r.folder
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(r)
  }
  return (
    <section className="desk inbox">
      <div className="desk-heading">
        <div>
          <h1>Hộp ảnh Drive</h1>
          <p>
            {data?.folder || 'Chưa chọn thư mục'} ·{' '}
            {data?.busy
              ? 'Đang quét…'
              : data?.scanned
                ? 'Quét lần cuối ' + new Date(data.scanned).toLocaleString('vi-VN')
                : 'Chưa quét'}
          </p>
        </div>
        <div className="case-actions">
          {!data?.fixed && (
            <button className="btn" disabled={disabled} onClick={() => action({ action: 'pick' })}>
              <FolderOpen /> Chọn thư mục
            </button>
          )}
          <button
            className="btn primary"
            disabled={disabled || !data?.folder}
            onClick={() => action({ action: 'scan' })}
          >
            <RefreshCw /> Quét lại
          </button>
        </div>
      </div>
      <div className="desk-notice">
        <p>
          Chọn thư mục nhận trên máy chạy Elecare. Ứng dụng chỉ đọc tệp, khi mở và mỗi phút. Đặt tên thư mục
          con theo mẫu <code>B.HCM00001_2026-12_2027-01_L1</code>.
        </p>
        <div className="case-actions">
          <label>
            <input
              type="checkbox"
              checked={!!data?.auto}
              disabled={disabled}
              onChange={(e) => action({ action: 'auto', auto: e.target.checked })}
            />{' '}
            Tự nhập vào Chờ duyệt khi khớp duy nhất
          </label>
          {data?.folder && !data.fixed && (
            <button className="btn small" onClick={() => action({ action: 'clear' })} disabled={disabled}>
              Ngừng theo dõi
            </button>
          )}
        </div>
      </div>
      {data?.error && <p role="alert">{data.error}</p>}
      {error && !item && <p role="alert">{error}</p>}
      <div className="desk-units">
        <button className="btn small" aria-pressed={!filter} onClick={() => setFilter('')}>
          Tất cả · {data?.entries.length || 0}
        </button>
        {Object.entries(states).map(([k, label]) => (
          <button key={k} className="btn small" aria-pressed={filter === k} onClick={() => setFilter(k)}>
            {label} · {data?.entries.filter((r) => r.state === k).length || 0}
          </button>
        ))}
      </div>
      {!groups.size && (
        <div className="empty">
          <Cloud />
          <h2>Chưa có tệp trong hộp nhận</h2>
        </div>
      )}
      {[...groups].map(([key, entries]) => {
        const rows = entries.filter((r) => !filter || r.state === filter)
        if (!rows.length) return null
        const imported = entries.filter((r) => r.state === 'imported').length
        const destinations = stations.filter((s) => entries.some((r) => r.station === s.id))
        return (
          <details className="desk-period inbox-group" key={key} open={!!filter || groups.size === 1}>
            <summary>
              {key} · {entries.filter((r) => r.state === 'new').length} mới · {imported} đã nhập ·{' '}
              {entries.filter((r) => ['waiting', 'retry', 'confirm'].includes(r.state)).length} cần xử lý
            </summary>
            {destinations.map((s) => (
              <button className="btn small" key={s.id} onClick={() => open(s.id)}>
                {caption(s)} · BBBD {docState(s.documents || [], 'BBBD', s.profile)} · BBKK{' '}
                {docState(s.documents || [], 'BBKK', s.profile)}
              </button>
            ))}
            {rows.map((r) => (
              <div key={r.id} className="desk-row">
                <button
                  className="desk-open"
                  disabled={['retry', 'waiting', 'removed'].includes(r.state)}
                  onClick={() => inspect(r)}
                >
                  {/\.pdf$/i.test(r.path) ? (
                    <FileText />
                  ) : r.state === 'retry' || r.state === 'waiting' || r.state === 'removed' ? (
                    <Cloud />
                  ) : (
                    <img alt="" loading="lazy" src={'/api/inbox/' + r.id + '/preview'} />
                  )}
                  <span>
                    <strong>{r.path.split('/').pop()}</strong>
                    <small>
                      {states[r.state]} · {r.detail || r.folder}
                    </small>
                  </span>
                </button>
                {r.state === 'retry' ? (
                  <button className="btn small" disabled={disabled} onClick={() => action({}, '/' + r.id)}>
                    Thử lại
                  </button>
                ) : (
                  ['new', 'confirm'].includes(r.state) && (
                    <button className="btn small" disabled={disabled} onClick={() => inspect(r)}>
                      Chọn hồ sơ
                    </button>
                  )
                )}
              </div>
            ))}
          </details>
        )
      })}
      {item && (
        <Sheet title={item.path} wide close={() => setItem(undefined)}>
          {/\.pdf$/i.test(item.path) ? (
            <iframe className="pdf-frame" title={item.path} src={'/api/inbox/' + item.id + '/preview'} />
          ) : (
            <img className="inbox-preview" alt={item.path} src={'/api/inbox/' + item.id + '/preview'} />
          )}
          <p>
            {states[item.state]} · {item.detail}
          </p>
          {item.state === 'imported' ? (
            <p>
              {stations
                .filter((s) => s.id === item.station)
                .map(caption)
                .join('')}
            </p>
          ) : (
            <>
              <select value={target} aria-label="Hồ sơ đích" onChange={(e) => setTarget(e.target.value)}>
                <option value="">Chọn hồ sơ đích…</option>
                {stations
                  .filter((s) => s.profile)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {caption(s)}
                    </option>
                  ))}
              </select>
              <label>
                <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />{' '}
                Ghi nhớ hồ sơ cho thư mục {item.folder === '.' ? data?.folder : item.folder}
              </label>
              <button
                className="btn primary"
                disabled={!target || disabled}
                onClick={() => {
                  const cross = item.state === 'confirm' && !!item.station && item.station === target
                  if (
                    cross &&
                    !confirm('Nội dung đã có trong hồ sơ khác. Bạn đã đối chiếu và vẫn muốn nhập?')
                  )
                    return
                  void action({ station: target, remember, confirm: cross }, '/' + item.id)
                }}
              >
                Nhập vào Chờ duyệt
              </button>
            </>
          )}
          {error && <p role="alert">{error}</p>}
        </Sheet>
      )}
    </section>
  )
}
