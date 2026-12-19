import { useEffect, useRef, useState } from 'react'
import { ChevronLeft, ChevronRight, Copy, Eraser, Eye, ImagePlus, RotateCcw, Scan, X } from 'lucide-react'
import { api, imageUrl, message } from './api'
import type { Box, Note, Photo } from './api'
import { Preview } from './Editor'
import { defaultStampBox, noteWarnings } from './noteTools'
import './batch.css'

type BatchProps = {
  action: 'erase' | 'stamp'
  photos: Photo[]
  notes: Note[]
  onErase?: () => void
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
        const partial = response.headers.get('X-Elecare-Partial-Note') === '1'
        setResult({ url, error: partial ? 'Mới xóa một phần. Ảnh này vẫn ở nhóm có note.' : '' })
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

export default function Batch(props: BatchProps) {
  const { action, photos, onClose, onErase } = props
  const [skipNoted, setSkipNoted] = useState(false)
  const targets = action === 'stamp' ? photos.filter((p) => !p.hasNote) : photos
  const blocked = photos.length - targets.length
  if (blocked && (!skipNoted || !targets.length)) {
    return (
      <dialog
        className="batch-guard"
        aria-labelledby="batch-warning"
        ref={(el) => {
          if (el && !el.open) el.showModal()
        }}
        onCancel={onClose}
      >
        <h2 id="batch-warning">{blocked} ảnh đã có note</h2>
        <p>Xóa note hiện tại trước khi ghép để tránh chồng chữ.</p>
        {onErase && (
          <button className="btn primary" onClick={onErase}>
            <Eraser /> Xóa note trên {blocked} ảnh
          </button>
        )}
        {!!targets.length && (
          <button className="btn" onClick={() => setSkipNoted(true)}>
            Chỉ ghép {targets.length} ảnh chưa có note
          </button>
        )}
        <button className="btn ghost" onClick={onClose}>
          Hủy
        </button>
      </dialog>
    )
  }
  return <BatchEditor key={action} {...props} photos={targets} />
}

function BatchEditor({ action, photos, notes, onClose, onDone }: BatchProps) {
  const stamping = action === 'stamp'
  const title = stamping ? 'Ghép note' : 'Xóa note'
  const dialog = useRef<HTMLDialogElement>(null)
  const activeThumb = useRef<HTMLButtonElement>(null)
  const [index, setIndex] = useState(0)
  const [noteId, setNoteId] = useState(notes[0]?.id ?? '')
  const note = notes.find((n) => n.id === noteId)
  const [useLayer, setUseLayer] = useState(!!note?.layer)
  const stampBox = note?.box ?? defaultStampBox
  const [boxes, setBoxes] = useState<(Box | null)[]>(() =>
    photos.map((p) => (stamping ? stampBox : p.box ?? p.noteBox ?? null)),
  )
  const [mode, setMode] = useState('text')
  const [draft, setDraft] = useState(note?.text ?? '')
  const text = useLayer && note ? note.text : draft.trim()
  const warnings = stamping && text ? noteWarnings(text) : []
  const [color, setColor] = useState('#ffffff')
  const [background, setBackground] = useState(false)
  const [preserveAspect, setPreserveAspect] = useState(true)
  const [align, setAlign] = useState('right')
  const [showPreview, setShowPreview] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const busy = progress > 0
  const photo = photos[index]
  const box = boxes[index]
  const missing = boxes.filter((b) => !b).length
  const hasText = !stamping || (useLayer ? !!note?.layer : !!text)

  function pickNote(id: string) {
    const source = notes.find((n) => n.id === id)
    setNoteId(id)
    setUseLayer(!!source?.layer)
    setDraft(source?.text ?? '')
    setBoxes(photos.map(() => source?.box ?? defaultStampBox))
    setCopied(false)
    setError('')
  }

  function payload(i: number) {
    const options = stamping
      ? { text, color, background, align, noteId: note?.id ?? null, useLayer, preserveAspect }
      : { mode }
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
    if (
      !useLayer &&
      warnings.length &&
      !confirm(warnings.join('\n') + '\n\nBạn đã đối chiếu và muốn dùng nguyên nội dung này?')
    )
      return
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
    const partial = updated.filter((p) => p.partialNote)
    const summary = partial.length
      ? partial.length + ' ảnh mới xóa một phần. Đã chọn lại để bạn kiểm tra và xóa hết note.'
      : 'Đã ' + title.toLowerCase() + ' trên ' + updated.length + '/' + photos.length + ' ảnh.'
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
                  <select value={noteId} onChange={(event) => pickNote(event.target.value)}>
                    {notes.map((n) => (
                      <option key={n.id} value={n.id}>
                        {n.name} · {n.text.slice(0, 55)}
                      </option>
                    ))}
                    <option value="">Nhập note mới</option>
                  </select>
                </label>
                {note?.layer && (
                  <div className="editor-switch batch-style" role="group" aria-label="Kiểu ghép note">
                    <button aria-pressed={useLayer} onClick={() => setUseLayer(true)}>
                      Nét chữ gốc
                    </button>
                    <button aria-pressed={!useLayer} onClick={() => setUseLayer(false)}>
                      Văn bản OCR
                    </button>
                  </div>
                )}
                {useLayer && (
                  <div className="editor-row">
                    <label>
                      <input
                        type="checkbox"
                        checked={preserveAspect}
                        onChange={(e) => setPreserveAspect(e.target.checked)}
                      />
                      Giữ tỷ lệ nét chữ trong khung
                    </label>
                  </div>
                )}
                {useLayer && note ? (
                  <div className="editor-note-preview">
                    <img src={'/api/notes/' + note.id + '/layer'} alt="Nét chữ gốc đã tách nền" />
                  </div>
                ) : (
                  <>
                    <label>
                      Nội dung dùng chung
                      <textarea
                        rows={5}
                        value={draft}
                        maxLength={4000}
                        placeholder="Dán hoặc nhập note…"
                        onChange={(event) => setDraft(event.target.value)}
                      />
                    </label>
                    <div className="batch-row">
                      <label>
                        <input
                          type="color"
                          value={color}
                          onChange={(event) => setColor(event.target.value)}
                        />
                        Màu chữ
                      </label>
                      <label>
                        <input
                          type="checkbox"
                          checked={background}
                          onChange={(event) => setBackground(event.target.checked)}
                        />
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
                  </>
                )}
                {warnings.length ? (
                  <p className="batch-caution" role="status">
                    {warnings.join(' ')}
                  </p>
                ) : (
                  <p>Kiểm tra ngày giờ, tọa độ và mã trạm trước khi ghép.</p>
                )}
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
            {!stamping && photo.noteBox && (
              <button className="btn small" onClick={() => select(photo.noteBox!)}>
                <RotateCcw /> Chọn toàn bộ note
              </button>
            )}
            {stamping && (
              <button className="btn small" onClick={() => select(stampBox)}>
                <RotateCcw />
                {note?.box ? 'Khôi phục vị trí và cỡ note gốc' : 'Đặt lại vùng mặc định'}
              </button>
            )}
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
