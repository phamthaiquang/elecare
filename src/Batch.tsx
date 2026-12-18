import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Copy, Eraser, Eye, ImagePlus, Scan, X } from 'lucide-react'
import { api, imageUrl, message } from './api'
import type { Box, Note, Photo } from './api'
import { Preview } from './Editor'
import './batch.css'

type BatchProps = {
  action: 'erase' | 'stamp'
  photos: Photo[]
  notes: Note[]
  onClose: () => void
  onDone: (photos: Photo[], feedback: string) => void
}

function usePreview(id: string, body: string) {
  const [result, setResult] = useState({ url: '', error: '' })
  useEffect(() => {
    setResult({ url: '', error: '' })
    if (!body) return
    const controller = new AbortController()
    let url = ''
    async function load() {
      try {
        const response = await fetch('/api/photos/' + id + '/preview', {
          method: 'POST',
          body,
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
        })
        if (!response.ok) {
          const error = await response.json().catch(() => null)
          throw new Error(typeof error?.detail === 'string' ? error.detail : 'Không thể xem trước ảnh này.')
        }
        const blob = await response.blob()
        if (controller.signal.aborted) return
        url = URL.createObjectURL(blob)
        setResult({ url, error: '' })
      } catch (err) {
        if (!controller.signal.aborted) setResult({ url: '', error: message(err) })
      }
    }
    const timer = setTimeout(load, 200)
    return () => {
      clearTimeout(timer)
      controller.abort()
      if (url) URL.revokeObjectURL(url)
    }
  }, [id, body])
  return result
}

export default function Batch({ action, photos, notes, onClose, onDone }: BatchProps) {
  const stamping = action === 'stamp'
  const title = stamping ? 'Ghép note' : 'Xóa note'
  const dialog = useRef<HTMLDialogElement>(null)
  const activeThumb = useRef<HTMLButtonElement>(null)
  const [index, setIndex] = useState(0)
  const [boxes, setBoxes] = useState<(Box | null)[]>(() =>
    photos.map((p) => p.box ?? (stamping ? [0.45, 0.02, 0.53, 0.25] : null)),
  )
  const [mode, setMode] = useState('text')
  const [text, setText] = useState(notes[0]?.text ?? '')
  const [color, setColor] = useState('#ffffff')
  const [background, setBackground] = useState(false)
  const [align, setAlign] = useState('right')
  const [showPreview, setShowPreview] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const busy = progress > 0
  const photo = photos[index]
  const box = boxes[index]
  const missing = boxes.filter((b) => !b).length
  const hasText = !stamping || !!text.trim()

  function payload(i: number) {
    const options = stamping ? { text: text.trim(), color, background, align } : { mode }
    return { action, version: photos[i].version, box: boxes[i], ...options }
  }

  const previewing = showPreview && !!box && hasText
  const preview = usePreview(photo.id, previewing ? JSON.stringify(payload(index)) : '')
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  useEffect(() => {
    activeThumb.current?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  }, [index])

  function select(region: Box | null) {
    setBoxes((current) => current.map((b, i) => (i === index ? region : b)))
    setShowPreview(false)
    setCopied(false)
    setError('')
  }

  async function apply() {
    if (busy || missing || !hasText) return
    setError('')
    const updated: Photo[] = []
    const failures: string[] = []
    for (const [i, target] of photos.entries()) {
      setProgress(i + 1)
      try {
        updated.push(await api<Photo>('/photos/' + target.id + '/edit', payload(i)))
      } catch (err) {
        failures.push(target.name + ' · ' + message(err))
      }
    }
    setProgress(0)
    if (!updated.length) {
      setError(failures[0])
      return
    }
    const summary = 'Đã ' + title.toLowerCase() + ' trên ' + updated.length + '/' + photos.length + ' ảnh.'
    onDone(updated, failures.length ? summary + ' Lỗi ở ' + failures[0] : summary)
  }

  return (
    <dialog
      ref={dialog}
      className="batch"
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onClose()
      }}
    >
      <header className="batch-heading">
        {stamping ? <ImagePlus /> : <Eraser />}
        <h2>
          {title} · {photos.length} ảnh
        </h2>
        <button className="icon-btn" aria-label="Đóng" onClick={onClose} disabled={busy}>
          <X />
        </button>
      </header>
      <div className="batch-content">
        <div className="batch-view">
          <Preview
            key={photo.id}
            photo={photo}
            selecting={!previewing && !busy}
            box={box}
            onSelect={select}
            previewUrl={previewing ? preview.url || undefined : undefined}
          />
          {previewing && (
            <span role="status" className="batch-label">
              {preview.url ? 'Xem trước' : preview.error ? 'Ảnh hiện tại' : 'Đang tạo bản xem trước…'}
            </span>
          )}
          <div className="batch-nav">
            <button aria-label="Ảnh trước" disabled={!index || busy} onClick={() => setIndex(index - 1)}>
              <ChevronLeft />
            </button>
            <span>
              {index + 1}/{photos.length}
            </span>
            <strong title={photo.name}>{photo.name}</strong>
            <button
              aria-label="Ảnh sau"
              disabled={index === photos.length - 1 || busy}
              onClick={() => setIndex(index + 1)}
            >
              <ChevronRight />
            </button>
          </div>
          <div className="batch-thumbs">
            {photos.map((p, i) => (
              <button
                key={p.id}
                ref={i === index ? activeThumb : undefined}
                title={p.name}
                aria-pressed={index === i}
                disabled={busy}
                onClick={() => setIndex(i)}
              >
                <img src={imageUrl(p, 'thumb')} loading="lazy" alt={p.name} />
                {!boxes[i] && <span aria-label="Chưa chọn vùng">!</span>}
              </button>
            ))}
          </div>
        </div>
        <div className="batch-options">
          <fieldset disabled={busy}>
            {stamping ? (
              <>
                <label>
                  Note đã lưu
                  <select
                    value={notes.find((n) => n.text === text)?.id ?? ''}
                    disabled={!notes.length}
                    onChange={(event) => setText(notes.find((n) => n.id === event.target.value)!.text)}
                  >
                    <option value="" disabled>
                      {notes.length ? 'Chọn note trong kho' : 'Kho note trống'}
                    </option>
                    {notes.map((n) => (
                      <option key={n.id} value={n.id}>
                        {n.name} · {n.text.slice(0, 55)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Nội dung dùng chung
                  <textarea
                    rows={6}
                    value={text}
                    maxLength={4000}
                    placeholder="Dán hoặc nhập note…"
                    onChange={(event) => setText(event.target.value)}
                  />
                </label>
                <div className="batch-row">
                  <label>
                    <input type="color" value={color} onChange={(event) => setColor(event.target.value)} />{' '}
                    Màu chữ
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={background}
                      onChange={(event) => setBackground(event.target.checked)}
                    />{' '}
                    Nền mờ
                  </label>
                  <select
                    aria-label="Căn chữ"
                    value={align}
                    onChange={(event) => setAlign(event.target.value)}
                  >
                    <option value="right">Căn phải</option>
                    <option value="left">Căn trái</option>
                  </select>
                </div>
                <p>Kiểm tra ngày giờ, tọa độ và mã trạm trước khi ghép. Note mới sẽ đặt lên ảnh hiện tại.</p>
              </>
            ) : (
              <>
                <label>
                  Cách xóa
                  <select value={mode} onChange={(event) => setMode(event.target.value)}>
                    <option value="text">Chỉ xóa chữ</option>
                    <option value="area">Xóa cả vùng</option>
                  </select>
                </label>
                <p>Kiểm tra vùng chữ của từng ảnh. Phần nền được ước tính từ các điểm ảnh xung quanh.</p>
              </>
            )}
            <h3>
              <Scan /> Vùng {stamping ? 'ghép' : 'xóa'} note
            </h3>
            <p>Kéo trên ảnh để vẽ khung mới. Kéo bên trong khung để di chuyển.</p>
            {photos.length > 1 && (
              <button
                className="btn small"
                disabled={!box || copied}
                onClick={() => {
                  setBoxes(photos.map(() => box))
                  setCopied(true)
                }}
              >
                <Copy />
                {copied ? 'Đã dùng chung vùng chọn' : 'Dùng vùng này cho tất cả'}
              </button>
            )}
            {!!missing && (
              <button
                className="batch-missing"
                onClick={() => {
                  setIndex(boxes.indexOf(null))
                  setShowPreview(false)
                }}
              >
                {missing} ảnh chưa chọn vùng <ChevronRight />
              </button>
            )}
          </fieldset>
          <footer>
            {(error || (previewing && preview.error)) && <p role="alert">{error || preview.error}</p>}
            <button
              className="btn"
              disabled={busy || !box || !hasText}
              aria-pressed={previewing}
              onClick={() => setShowPreview(!showPreview)}
            >
              <Eye />
              {previewing ? 'Chỉnh vùng chọn' : 'Xem trước'}
            </button>
            <button className="btn primary" disabled={busy || !!missing || !hasText} onClick={apply}>
              {busy
                ? 'Đang xử lý ' + progress + '/' + photos.length
                : title + ' trên ' + photos.length + ' ảnh'}
            </button>
          </footer>
        </div>
      </div>
    </dialog>
  )
}
