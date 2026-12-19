import { useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, NotebookText, X } from 'lucide-react'
import { api, imageUrl, message } from './api'
import type { Box, Library, Photo } from './api'
import { Preview } from './Editor'
import { Sheet } from './Workspace'
import './batch.css'

type Props = {
  action: 'stamp' | 'erase' | 'labels'
  lib: Library
  photos: Photo[]
  onClose: () => void
  onDone: (text: string) => void
}
export default function Batch({ action, lib, photos, onClose, onDone }: Props) {
  const [error, setError] = useState('')
  const [index, setIndex] = useState(0)
  const [text, setText] = useState(photos[0].annotation?.text ?? '')
  const [name, setName] = useState('')
  const [templates, setTemplates] = useState(lib.templates)
  const [box, setBox] = useState<Box>(photos[0].annotation?.box ?? [0.04, 0.7, 0.82, 0.19])
  const [show, setShow] = useState(false)
  const [preview, setPreview] = useState<{ url: string; key: string }>()
  const [busy, setBusy] = useState(false)
  const [category, setCategory] = useState('')
  const [angle, setAngle] = useState('')
  const [cabinet, setCabinet] = useState('')
  const photo = photos[index]
  const remove = action === 'erase'
  const title = remove ? 'Gỡ lớp Elecare' : 'Ghi chú Elecare'
  const layer = remove ? null : { box, text }
  const payload = JSON.stringify({ layer, version: photo.version })
  const key = photo.id + payload
  const url = show && preview?.key === key ? preview.url : undefined
  useEffect(() => {
    if (!show) return
    const controller = new AbortController()
    let blob = ''
    setError('')
    async function fetchPreview() {
      try {
        const result = await fetch('/api/photos/' + photo.id + '/annotation', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: payload,
          signal: controller.signal,
        })
        if (!result.ok) throw new Error((await result.json()).detail)
        const data = await result.blob()
        if (!controller.signal.aborted) {
          blob = URL.createObjectURL(data)
          setPreview({ url: blob, key })
        }
      } catch (e) {
        if (!controller.signal.aborted) setError(message(e))
      }
    }
    void fetchPreview()
    return () => {
      controller.abort()
      if (blob) URL.revokeObjectURL(blob)
    }
  }, [show, key, payload, photo.id])
  async function apply() {
    setBusy(true)
    try {
      await api('/dossiers/' + lib.station.id + '/batch', {
        action: action === 'labels' ? 'labels' : remove ? 'remove' : 'layer',
        versions: Object.fromEntries(photos.map((p) => [p.id, p.version])),
        ...(action === 'labels'
          ? { categories: [category], angles: angle ? [angle] : [], cabinet: Number(cabinet) || null }
          : { layer }),
      })
      onDone('Đã cập nhật ' + photos.length + ' ảnh. Có thể hoàn tác lô vừa sửa.')
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  async function saveTemplate() {
    try {
      await api('/templates', { name, text, box })
      setTemplates((await api<Library>('/library?station=' + lib.station.id)).templates)
      setName('')
      setError('')
    } catch (e) {
      setError(message(e))
    }
  }
  if (action === 'labels') {
    const target = lib.categories.find((c) => c.id === category)
    return (
      <Sheet title="Đổi hạng mục theo lô" close={onClose}>
        <p>
          {lib.station.name} · {photos.length} ảnh. Thao tác thay các nhãn làm việc và giữ mẫu đã duyệt trước
          đó.
        </p>
        <label>
          Hạng mục đích
          <select
            value={category}
            onChange={(e) => {
              setCategory(e.target.value)
              setAngle('')
            }}
          >
            <option value="">Chọn hạng mục…</option>
            {lib.categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.id} · {c.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Góc chụp
          <select value={angle} onChange={(e) => setAngle(e.target.value)}>
            <option value="">Chưa chọn góc</option>
            {target?.angles.map((a) => (
              <option key={a.id} value={a.id}>
                {a.id} · {a.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Tủ
          <select value={cabinet} onChange={(e) => setCabinet(e.target.value)}>
            <option value="">Chưa gán tủ</option>
            {Array.from({ length: lib.profile?.cabinets ?? 0 }, (_, i) => (
              <option key={i} value={i + 1}>
                Tủ {i + 1}
              </option>
            ))}
          </select>
        </label>
        {target && (
          <p className="desk-notice">
            {photos.length} ảnh → {target.id} · {target.name} {angle} {cabinet && ' · Tủ ' + cabinet}
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <button className="btn primary" disabled={!target || busy} onClick={apply}>
          Lưu nháp {photos.length} ảnh
        </button>
      </Sheet>
    )
  }
  return (
    <dialog
      className="batch"
      ref={(el) => {
        if (el && !el.open) el.showModal()
      }}
      onCancel={onClose}
    >
      <header className="batch-heading">
        <NotebookText />
        <h2>
          {title} · {photos.length} ảnh
        </h2>
        <button className="icon-btn" disabled={busy} aria-label="Đóng" onClick={onClose}>
          <X />
        </button>
      </header>
      <div className="batch-content">
        <div className="batch-view">
          <Preview
            key={photo.id}
            photo={photo}
            selecting={!remove && !show && !busy}
            box={box}
            onSelect={(b) => b && setBox(b)}
            previewUrl={url}
          />
          {show && (
            <span className="batch-label">
              {url ? 'Xem trước' : error ? 'Ảnh hiện tại' : 'Đang tạo bản xem trước…'}
            </span>
          )}
          <div className="batch-nav">
            <button aria-label="Ảnh trước" disabled={!index} onClick={() => setIndex(index - 1)}>
              <ChevronLeft />
            </button>
            <span>
              {index + 1}/{photos.length}
            </span>
            <strong>{photo.name}</strong>
            <button
              aria-label="Ảnh sau"
              disabled={index === photos.length - 1}
              onClick={() => setIndex(index + 1)}
            >
              <ChevronRight />
            </button>
          </div>
          <div className="batch-thumbs">
            {photos.map((p, i) => (
              <button key={p.id} aria-pressed={index === i} onClick={() => setIndex(i)}>
                <img alt={p.name} src={imageUrl(p, 'thumb')} />
              </button>
            ))}
          </div>
        </div>
        <div className="batch-options">
          <fieldset disabled={busy}>
            <p className="batch-caution">
              Chữ trên ảnh gốc được giữ nguyên.{' '}
              {remove
                ? 'Chỉ gỡ lớp ghi chú của Elecare.'
                : 'Một lớp ghi chú sẽ được thêm hoặc thay trên bản xem. Không sao chép ngày giờ, GPS hay mã trạm.'}
            </p>
            {!remove && (
              <>
                <label>
                  Mẫu Note
                  <select
                    value=""
                    onChange={(e) => {
                      const selected = templates.find((t) => t.id === e.target.value)
                      if (selected) {
                        setText(selected.text)
                        setBox(selected.box)
                        setShow(false)
                      }
                    }}
                  >
                    <option value="">Chọn mẫu đã lưu…</option>
                    {templates.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Nội dung bổ sung
                  <textarea
                    rows={4}
                    maxLength={600}
                    value={text}
                    onChange={(e) => {
                      setText(e.target.value)
                      setShow(false)
                    }}
                  />
                </label>
                <p>
                  Kéo trên ảnh để thay đổi khung cho cả lô. Dùng mũi tên để kiểm tra từng ảnh trước khi áp
                  dụng.
                </p>
                <label>
                  Tên mẫu
                  <input
                    className="layer-name"
                    placeholder="Ví dụ Kiểm tra sau vệ sinh"
                    value={name}
                    maxLength={70}
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <button className="btn" disabled={!text.trim() || !name.trim()} onClick={saveTemplate}>
                  Lưu mẫu Note
                </button>
              </>
            )}
          </fieldset>
          <footer>
            {error && <p role="alert">{error}</p>}
            <button
              className="btn"
              disabled={busy || (!remove && !text.trim())}
              onClick={() => {
                setShow(!show)
                setPreview(undefined)
                setError('')
              }}
            >
              {show ? 'Chỉnh vùng chọn' : 'Xem trước'}
            </button>
            <button className="btn primary" disabled={!url || busy} onClick={apply}>
              {remove ? 'Gỡ lớp' : 'Áp dụng'} trên {photos.length} ảnh
            </button>
          </footer>
        </div>
      </div>
    </dialog>
  )
}
