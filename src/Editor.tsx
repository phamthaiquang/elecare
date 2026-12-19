import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import {
  AlignLeft,
  AlignRight,
  ArrowLeftRight,
  BookmarkPlus,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  Download,
  Eraser,
  Focus,
  Hand,
  ImagePlus,
  Maximize,
  Minus,
  NotebookText,
  Plus,
  RotateCcw,
  ScanText,
  Sparkles,
  Tags,
  X,
} from 'lucide-react'
import { api, imageUrl, message } from './api'
import type { Box, Category, Note, Photo } from './api'
import { defaultStampBox, noteWarnings } from './noteTools'
import './editor.css'

type Tab = 'classify' | 'note'
type EditorProps = {
  photo: Photo
  categories: Category[]
  notes: Note[]
  initialTab: Tab | 'extract'
  onTabChange?: (tab: Tab) => void
  onClose: () => void
  onPrev?: () => void
  onNext?: () => void
  onUpdate: (photo: Photo) => void
  onNote: (note: Note) => void
}

type Selection = { categories: string[]; angles: string[] }
type PreviewProps = {
  photo: Photo
  selecting: boolean
  box: Box | null
  onSelect: (box: Box | null) => void
  original?: boolean
  compare?: () => void
  previewUrl?: string
}

const limit = (value: number, max = 1) => Math.max(0, Math.min(max, value))

export function Preview({ photo, selecting, box, onSelect, original, compare, previewUrl }: PreviewProps) {
  const viewport = useRef<HTMLDivElement>(null)
  const drag = useRef<{ x: number; y: number; from: Box | null; moving: boolean } | null>(null)
  const [scale, setScale] = useState(1)
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState(false)
  const drawing = selecting && !original && !pan

  useLayoutEffect(() => {
    const el = viewport.current!
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect
      setScale(Math.min(width / photo.width, height / photo.height))
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [photo.width, photo.height])

  function changeZoom(next: number) {
    if (next === 1) setPan(false)
    setZoom(next)
    const el = viewport.current!
    requestAnimationFrame(() => {
      const [x, y, w, h] = drawing && box ? box : [0, 0, 1, 1]
      el.scrollLeft = (x + w / 2) * el.scrollWidth - el.clientWidth / 2
      el.scrollTop = (y + h / 2) * el.scrollHeight - el.clientHeight / 2
    })
  }

  function coordinates(event: PointerEvent<HTMLDivElement>) {
    const rect = event.currentTarget.getBoundingClientRect()
    return {
      x: limit((event.clientX - rect.left) / rect.width),
      y: limit((event.clientY - rect.top) / rect.height),
    }
  }

  function start(event: PointerEvent<HTMLDivElement>) {
    if (!drawing || !event.isPrimary || event.button !== 0) return
    event.currentTarget.setPointerCapture(event.pointerId)
    const moving = (event.target as HTMLElement).classList.contains('editor-frame')
    drag.current = { ...coordinates(event), from: box, moving }
  }

  function move(event: PointerEvent<HTMLDivElement>) {
    const begin = drag.current
    if (!begin || !event.currentTarget.hasPointerCapture(event.pointerId)) return
    const { x, y } = coordinates(event)
    const dx = x - begin.x,
      dy = y - begin.y
    if (begin.moving && begin.from) {
      const [left, top, w, h] = begin.from
      onSelect([limit(left + dx, 1 - w), limit(top + dy, 1 - h), w, h])
    } else if (Math.abs(dx) * photo.width >= 2 && Math.abs(dy) * photo.height >= 2) {
      onSelect([Math.min(x, begin.x), Math.min(y, begin.y), Math.abs(dx), Math.abs(dy)])
    }
  }

  return (
    <section className="editor-preview" aria-label="Xem ảnh">
      {original && <span className="editor-original">Đang xem ảnh gốc</span>}
      <div className="editor-viewport" ref={viewport}>
        <div className="editor-scene">
          <div
            className={'editor-image' + (drawing ? ' drawing' : '')}
            style={{ width: photo.width * scale * zoom, height: photo.height * scale * zoom }}
            onPointerDown={start}
            onPointerMove={move}
            onPointerUp={() => {
              drag.current = null
            }}
            onPointerCancel={() => {
              if (drag.current) onSelect(drag.current.from)
              drag.current = null
            }}
          >
            <img
              draggable={false}
              src={original ? imageUrl(photo, 'original') : (previewUrl ?? imageUrl(photo))}
              alt={photo.name}
            />
            {selecting && !original && box && (
              <div
                className="editor-frame"
                style={{
                  left: box[0] * 100 + '%',
                  top: box[1] * 100 + '%',
                  width: box[2] * 100 + '%',
                  height: box[3] * 100 + '%',
                }}
              />
            )}
          </div>
        </div>
      </div>
      <div className="editor-tools">
        <button
          title="Thu nhỏ"
          aria-label="Thu nhỏ"
          disabled={zoom === 1}
          onClick={() => changeZoom(zoom / 2)}
        >
          <Minus />
        </button>
        <button title="Vừa khung" onClick={() => changeZoom(1)}>
          <Maximize />
          {zoom}×
        </button>
        <button
          title="Phóng to"
          aria-label="Phóng to"
          disabled={zoom >= 8}
          onClick={() => changeZoom(zoom * 2)}
        >
          <Plus />
        </button>
        {zoom > 1 && selecting && !original && (
          <button aria-pressed={pan} onClick={() => setPan(!pan)}>
            {pan ? <Focus /> : <Hand />}
            {pan ? 'Chọn vùng' : 'Cuộn ảnh'}
          </button>
        )}
        {photo.edited && compare && (
          <button aria-pressed={original} onClick={compare}>
            <ArrowLeftRight />
            {original ? 'Bản sửa' : 'Ảnh gốc'}
          </button>
        )}
      </div>
    </section>
  )
}

function Classification({
  photo,
  categories,
  selection,
  setSelection,
}: {
  photo: Photo
  categories: Category[]
  selection: Selection
  setSelection: (value: Selection) => void
}) {
  const selected = selection.categories
  const ranked = categories
    .filter((c) => photo.scores[c.id] > 0)
    .sort((a, b) => photo.scores[b.id] - photo.scores[a.id])
    .slice(0, 3)
  function toggle(id: string) {
    if (selected.includes(id)) {
      setSelection({
        categories: selected.filter((c) => c !== id),
        angles: selection.angles.filter((angle) => !angle.startsWith(id)),
      })
    } else {
      setSelection({ ...selection, categories: [...selected, id].sort() })
    }
  }

  return (
    <>
      {ranked.length > 0 && (
        <section>
          <h3>
            <Sparkles /> Điểm xếp hạng V03
          </h3>
          <div className="editor-ranks">
            {ranked.map((c) => (
              <button key={c.id} aria-pressed={selected.includes(c.id)} onClick={() => toggle(c.id)}>
                <span>{selected.includes(c.id) ? <Check /> : <Plus />}</span>
                <span>
                  {c.id} · {c.name}
                </span>
                <b>{photo.scores[c.id].toFixed(2).replace('.', ',')}</b>
              </button>
            ))}
          </div>
          <p>{photo.reason}</p>
        </section>
      )}
      <section>
        <h3>Hạng mục VOMS</h3>
        <select value="" aria-label="Thêm hạng mục" onChange={(event) => toggle(event.target.value)}>
          <option disabled value="">
            Thêm hạng mục…
          </option>
          {categories
            .filter((c) => !selected.includes(c.id))
            .map((c) => (
              <option key={c.id} value={c.id}>
                {c.id} · {c.name}
              </option>
            ))}
        </select>
        {categories
          .filter((c) => selected.includes(c.id))
          .map((c) => (
            <article key={c.id} className="editor-category">
              <header>
                <strong>
                  {c.id} · {c.name}
                </strong>
                <button
                  className="icon-btn"
                  title={'Bỏ ' + c.name}
                  aria-label={'Bỏ ' + c.name}
                  onClick={() => toggle(c.id)}
                >
                  <X />
                </button>
              </header>
              <p>{c.guide}</p>
              {c.angles.map((angle) => {
                const checked = selection.angles.includes(angle.id)
                return (
                  <label key={angle.id}>
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setSelection({
                          ...selection,
                          angles: checked
                            ? selection.angles.filter((a) => a !== angle.id)
                            : [...selection.angles, angle.id].sort(),
                        })
                      }
                    />
                    <span>
                      {angle.id} · {angle.name}
                    </span>
                  </label>
                )
              })}
            </article>
          ))}
        {!selected.length && <p>Chọn một hoặc nhiều hạng mục phù hợp với nội dung trong ảnh.</p>}
      </section>
    </>
  )
}

const sameSet = (a: string[], b: string[]) => a.length === b.length && a.every((item) => b.includes(item))

function isDarkInk(color: string) {
  return [1, 3, 5].reduce((sum, i) => sum + parseInt(color.slice(i, i + 2), 16), 0) < 360
}

export default function Editor({
  photo,
  categories,
  notes,
  initialTab,
  onTabChange,
  onClose,
  onPrev,
  onNext,
  onUpdate,
  onNote,
}: EditorProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [tab, setTab] = useState<Tab>(initialTab === 'extract' ? 'note' : initialTab)
  const autoScanStarted = useRef(false)
  const latestVersion = useRef(photo.version)
  const [selection, setSelection] = useState<Selection>({
    categories: photo.categories,
    angles: photo.angles,
  })
  const [text, setText] = useState(photo.text)
  const [box, setBox] = useState(photo.box)
  const [manualBox, setManualBox] = useState(false)
  const cropRevision = useRef(0)
  const [transcript, setTranscript] = useState<'current' | 'stale' | 'manual'>('current')
  const [confidence, setConfidence] = useState<number | null>(null)
  const [saveLayer, setSaveLayer] = useState(photo.hasNote && !!photo.box)
  const [noteId, setNoteId] = useState(
    () => notes.find((note) => note.photo === photo.id && note.text === photo.text)?.id,
  )
  const [originalInk, setOriginalInk] = useState(true)
  const [mode, setMode] = useState('text')
  const [color, setColor] = useState('#ffffff')
  const [background, setBackground] = useState(false)
  const [preserveAspect, setPreserveAspect] = useState(true)
  const [align, setAlign] = useState<'left' | 'right'>('right')
  const [original, setOriginal] = useState(false)
  const [operation, setOperation] = useState<'scan' | 'save' | null>(null)
  const busy = operation !== null
  const saving = operation === 'save'
  const [feedback, setFeedback] = useState({ error: false, text: '' })
  const changed = !sameSet(selection.categories, photo.categories) || !sameSet(selection.angles, photo.angles)
  const savedNote = notes.find((n) => n.id === noteId && n.text === text.trim())
  const useLayer =
    !!savedNote?.layer && originalInk && color === '#ffffff' && !background && align === 'right'
  const alreadySaved = savedNote?.photo === photo.id && savedNote.layer && !saveLayer
  const unsaved = text.trim() !== photo.text.trim() && !savedNote
  const warnings = noteWarnings(text)
  if (confidence !== null && confidence < 0.7) {
    warnings.push('OCR đọc chưa rõ. Hãy kiểm tra lại nội dung với ảnh gốc.')
  }
  const endpoint = '/photos/' + photo.id
  const version = photo.version

  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])

  useLayoutEffect(() => {
    latestVersion.current = version
  }, [version])

  useEffect(() => {
    if (initialTab === 'extract' && !autoScanStarted.current) {
      autoScanStarted.current = true
      scan(null)
    }
  }, [initialTab])

  function leave(action?: () => void) {
    if (saving || !action) return
    if ((changed || unsaved) && !confirm('Bỏ thay đổi chưa lưu trên ảnh này?')) return
    action()
  }

  function notify(text: string, error = false) {
    setFeedback({ text, error })
  }

  function selectTab(next: Tab) {
    setTab(next)
    onTabChange?.(next)
    notify('')
  }

  function selectBox(region: Box | null) {
    cropRevision.current++
    setTranscript(text.trim() ? 'stale' : 'current')
    setConfidence(null)
    setBox(region)
    setManualBox(!!region)
    setSaveLayer(!!region && photo.hasNote && !savedNote)
    notify('')
  }

  function selectNote(id: string) {
    const note = notes.find((item) => item.id === id)
    if (!note || (unsaved && !confirm('Thay nội dung chưa lưu bằng note đã chọn?'))) return
    setText(note.text)
    setTranscript('stale')
    setConfidence(null)
    setNoteId(note.id)
    setOriginalInk(true)
    setSaveLayer(false)
    if (!manualBox && !photo.hasNote) setBox(note.box ?? photo.box)
    notify('Đã chọn note từ ' + note.name + '.')
  }

  function confirmNote() {
    return (
      !warnings.length ||
      confirm(warnings.join('\n') + '\n\nBạn đã đối chiếu và muốn dùng nguyên nội dung này?')
    )
  }

  async function run(task: () => Promise<void>, kind: 'scan' | 'save' = 'save') {
    if (busy) return
    setOperation(kind)
    notify(kind === 'scan' ? 'Đang nhận dạng note…' : 'Đang lưu…')
    try {
      await task()
    } catch (error) {
      notify(message(error), true)
    } finally {
      setOperation(null)
    }
  }

  function saveLabels(approved: boolean) {
    run(async () => {
      const updated = await api<Photo>(endpoint + '/labels', { ...selection, approved, version })
      setSelection({ categories: updated.categories, angles: updated.angles })
      onUpdate(updated)
      const status = approved ? 'Đã duyệt phân loại.' : 'Đã lưu ở trạng thái chờ duyệt.'
      notify(
        changed && updated.trainingSample && photo.station !== 'demo'
          ? status + ' Ảnh này sẽ giúp phân loại các ảnh tương tự.'
          : status,
      )
    })
  }

  function scan(region: Box | null) {
    if (unsaved && !confirm('Thay nội dung chưa lưu bằng chữ nhận dạng được?')) return
    const revision = cropRevision.current
    run(async () => {
      const result = await api<{ text: string; box: Box | null; confidence: number }>(endpoint + '/ocr', {
        box: region,
        version,
      })
      if (latestVersion.current !== version || revision !== cropRevision.current) {
        notify('Ảnh hoặc vùng chọn đã thay đổi. Hãy đọc lại note.', true)
        return
      }
      if (!result.text.trim()) {
        notify('Chưa đọc được chữ. Hãy kéo khung sát note rồi thử lại.', true)
        return
      }
      setText(result.text)
      setTranscript('current')
      setConfidence(result.confidence)
      setNoteId(undefined)
      setBox(region ?? result.box)
      if (!region) setManualBox(false)
      setSaveLayer(!!(region ?? result.box))
      notify('Đã lấy note. Kiểm tra lại nội dung trước khi lưu.')
    }, 'scan')
  }

  function setCollection(hasNote: boolean) {
    if (photo.hasNote === hasNote) return
    run(async () => {
      const updated = await api<Photo>(endpoint + '/collection', { hasNote, version })
      onUpdate(updated)
      notify(updated.hasNote ? 'Đã chuyển ảnh vào nhóm có note.' : 'Đã chuyển ảnh vào nhóm không có note.')
    })
  }

  function saveNote() {
    if (transcript === 'stale') return
    if (transcript === 'manual' && !confirm('Xác nhận nội dung nhập tay khớp với vùng chọn mới?')) return
    if (!confirmNote()) return
    run(async () => {
      const result = await api<{ note: Note; photo: Photo }>('/notes', {
        station: photo.station,
        photo: photo.id,
        text: text.trim(),
        box,
        useLayer: !!box && saveLayer,
        version,
      })
      onNote(result.note)
      onUpdate(result.photo)
      setNoteId(result.note.id)
      setTranscript('current')
      setOriginalInk(true)
      setConfidence(null)
      notify(result.note.layer ? 'Đã lưu note kèm nét chữ gốc.' : 'Đã lưu nội dung vào kho note.')
    })
  }

  function edit(action: 'stamp' | 'erase' | 'reset') {
    if (action === 'reset' && !confirm('Khôi phục ảnh gốc và bỏ cả chỉnh sửa lẫn nội dung chưa lưu?')) return
    if (action === 'stamp' && (photo.hasNote || (!useLayer && !confirmNote()))) return
    run(async () => {
      const data = {
        erase: { box, mode },
        stamp: {
          box: box ?? defaultStampBox,
          text: text.trim(),
          color,
          background,
          align,
          noteId: savedNote?.id,
          useLayer,
          preserveAspect,
        },
        reset: {},
      }[action]
      const updated = await api<Photo>(endpoint + '/edit', { action, version, ...data })
      onUpdate(updated)
      setOriginal(false)
      setSaveLayer(false)
      setBox(updated.box)
      setManualBox(false)
      if (updated.partialNote) {
        if (!unsaved) setText('')
        setTranscript(unsaved && text.trim() ? 'stale' : 'current')
        setNoteId(undefined)
        setConfidence(null)
        notify('Mới xóa một phần. Ảnh vẫn có note. Kiểm tra và xóa hết khung trước khi ghép.', true)
        return
      }
      setTranscript(action === 'erase' && text.trim() ? 'stale' : 'current')
      if (action !== 'erase') setText(updated.text)
      if (action === 'reset') {
        setConfidence(null)
        setNoteId(undefined)
        setSaveLayer(updated.hasNote && !!updated.box)
      }
      notify(
        {
          stamp: 'Đã ghép note vào ảnh.',
          erase: 'Đã xóa note. Bạn có thể ghép lại note vào cùng khung.',
          reset: 'Đã khôi phục ảnh gốc.',
        }[action],
      )
    })
  }

  return (
    <dialog
      ref={dialog}
      className="editor"
      aria-label="Chi tiết ảnh"
      onCancel={(event) => {
        event.preventDefault()
        leave(onClose)
      }}
      onKeyDown={(event) => {
        if (
          event.target instanceof HTMLInputElement ||
          event.target instanceof HTMLTextAreaElement ||
          event.target instanceof HTMLSelectElement
        )
          return
        if (event.key === 'ArrowLeft') leave(onPrev)
        if (event.key === 'ArrowRight') leave(onNext)
      }}
    >
      <header className="editor-head">
        <button
          className="icon-btn"
          aria-label="Ảnh trước"
          disabled={saving || !onPrev}
          onClick={() => leave(onPrev)}
        >
          <ChevronLeft />
        </button>
        <button
          className="icon-btn"
          aria-label="Ảnh sau"
          disabled={saving || !onNext}
          onClick={() => leave(onNext)}
        >
          <ChevronRight />
        </button>
        <div>
          <h2 title={photo.name}>{photo.name}</h2>
          <span>
            {photo.width} × {photo.height} px · {photo.approved ? 'Đã duyệt' : 'Chờ duyệt'}
            {photo.edited && ' · Đã chỉnh sửa'}
          </span>
        </div>
        <a
          className="btn small"
          aria-label="Tải ảnh"
          href={imageUrl(photo, original ? 'original' : 'current') + '&download=1'}
          download
        >
          <Download />
          <span>Tải ảnh</span>
        </a>
        <button
          className="icon-btn"
          aria-label="Đóng trình chỉnh sửa"
          disabled={saving}
          onClick={() => leave(onClose)}
        >
          <X />
        </button>
      </header>
      <div className="editor-body">
        <Preview
          photo={photo}
          box={box}
          onSelect={selectBox}
          selecting={tab === 'note' && !saving}
          original={original}
          compare={() => setOriginal(!original)}
        />
        <div className="editor-panel">
          <nav className="editor-tabs" aria-label="Công cụ">
            <button aria-pressed={tab === 'classify'} onClick={() => selectTab('classify')} disabled={busy}>
              <Tags /> Phân loại
            </button>
            <button aria-pressed={tab === 'note'} onClick={() => selectTab('note')} disabled={busy}>
              <NotebookText /> Note
            </button>
          </nav>
          <fieldset className="editor-scroll" key={tab} disabled={busy}>
            {tab === 'classify' ? (
              <Classification
                photo={photo}
                categories={categories}
                selection={selection}
                setSelection={(value) => {
                  setSelection(value)
                  notify('')
                }}
              />
            ) : (
              <>
                <div className="editor-collection">
                  <strong>Nhóm ảnh</strong>
                  <div className="editor-switch" role="group" aria-label="Nhóm ảnh">
                    <button aria-pressed={photo.hasNote} onClick={() => setCollection(true)}>
                      Có note
                    </button>
                    <button aria-pressed={!photo.hasNote} onClick={() => setCollection(false)}>
                      Không có note
                    </button>
                  </div>
                </div>
                <section>
                  <h3>
                    <ScanText /> Lấy note
                  </h3>
                  <p>Kéo trên ảnh để khoanh vùng note. Kéo bên trong khung để di chuyển.</p>
                  <div className="editor-row">
                    <button className="btn" disabled={original} onClick={() => scan(box)}>
                      {box ? 'Đọc vùng chọn' : 'Lấy note tự động'}
                    </button>
                    {box && (
                      <button className="btn" disabled={original} onClick={() => scan(null)}>
                        Tự tìm lại
                      </button>
                    )}
                    {box && (
                      <button
                        className="icon-btn"
                        title="Bỏ vùng chọn"
                        aria-label="Bỏ vùng chọn"
                        onClick={() => selectBox(null)}
                      >
                        <X />
                      </button>
                    )}
                  </div>
                  <textarea
                    aria-label="Nội dung note"
                    maxLength={4000}
                    value={text}
                    onChange={(event) => {
                      setText(event.target.value)
                      if (transcript === 'stale' || (manualBox && !text.trim())) setTranscript('manual')
                      setConfidence(null)
                      setOriginalInk(false)
                      notify('')
                    }}
                    rows={4}
                    placeholder="Nhập hoặc nhận dạng note…"
                  />
                  {transcript !== 'current' && (
                    <p className="editor-warnings" role="alert">
                      {transcript === 'stale'
                        ? 'Nội dung cũ chưa khớp vùng chọn. Đọc lại vùng chọn hoặc sửa văn bản và xác nhận trước khi lưu.'
                        : 'Kiểm tra nội dung nhập tay với khung mới trước khi lưu.'}
                    </p>
                  )}
                  {warnings.length > 0 && (
                    <ul className="editor-warnings" role="alert">
                      {warnings.map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  )}
                  {box && (
                    <label>
                      <input
                        type="checkbox"
                        checked={saveLayer}
                        onChange={(event) => setSaveLayer(event.target.checked)}
                      />
                      Lưu cả nét chữ gốc trong khung
                    </label>
                  )}
                  <button
                    className="btn"
                    disabled={!text.trim() || original || alreadySaved || transcript === 'stale'}
                    onClick={saveNote}
                  >
                    <BookmarkPlus /> Lưu vào kho note
                  </button>
                </section>
                <section>
                  <h3>
                    <Eraser /> Xóa note
                  </h3>
                  <div className="editor-row">
                    <select
                      value={mode}
                      aria-label="Cách xóa"
                      onChange={(event) => setMode(event.target.value)}
                    >
                      <option value="text">Chỉ xóa chữ</option>
                      <option value="area">Xóa cả vùng</option>
                    </select>
                    <button className="btn" disabled={!box || original} onClick={() => edit('erase')}>
                      Xóa note
                    </button>
                    {photo.noteBox && (
                      <button className="btn" disabled={original} onClick={() => selectBox(photo.noteBox!)}>
                        Chọn toàn bộ note
                      </button>
                    )}
                  </div>
                  <p>Ứng dụng ước tính nền từ các điểm ảnh xung quanh và lưu kết quả trên bản sao.</p>
                </section>
                <section>
                  <h3>
                    <ImagePlus /> Ghép note
                  </h3>
                  {photo.hasNote && (
                    <p className="editor-warnings">
                      {photo.partialNote
                        ? 'Ảnh mới xóa một phần. Chọn toàn bộ note rồi xóa hết chữ cũ trước khi ghép.'
                        : 'Ảnh đã có note. Hãy xóa note cũ trước khi ghép note mới.'}
                    </p>
                  )}
                  <select
                    value={savedNote?.id ?? ''}
                    disabled={!notes.length}
                    aria-label="Chọn note đã lưu"
                    onChange={(event) => selectNote(event.target.value)}
                  >
                    <option value="" disabled>
                      {notes.length ? 'Chọn note đã lưu…' : 'Kho note trống'}
                    </option>
                    {notes.map((n) => (
                      <option value={n.id} key={n.id}>
                        {n.text.slice(0, 90)} · {n.name}
                      </option>
                    ))}
                  </select>
                  {savedNote?.layer && (
                    <div className="editor-switch editor-ink" role="group" aria-label="Kiểu ghép note">
                      <button
                        aria-pressed={useLayer}
                        onClick={() => {
                          setColor('#ffffff')
                          setAlign('right')
                          setBackground(false)
                          setOriginalInk(true)
                        }}
                      >
                        Nét chữ gốc
                      </button>
                      <button aria-pressed={!useLayer} onClick={() => setOriginalInk(false)}>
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
                  {useLayer && savedNote ? (
                    <div className="editor-note-preview">
                      <img
                        src={'/api/notes/' + savedNote.id + '/layer?v=' + photo.version}
                        alt="Nét chữ gốc đã tách nền"
                      />
                    </div>
                  ) : (
                    text.trim() && (
                      <div
                        className={'editor-note-preview' + (isDarkInk(color) ? ' dark-ink' : '')}
                        aria-label="Xem trước note"
                        style={{ textAlign: align, color }}
                      >
                        <span className={background ? 'with-background' : ''}>{text.trim()}</span>
                      </div>
                    )
                  )}
                  {!useLayer && (
                    <div className="editor-row">
                      <label>
                        <input
                          type="color"
                          value={color}
                          onChange={(event) => setColor(event.target.value)}
                        />{' '}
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
                      <div className="editor-switch" role="group" aria-label="Căn chữ">
                        <button
                          aria-label="Căn trái"
                          title="Căn trái"
                          aria-pressed={align === 'left'}
                          onClick={() => setAlign('left')}
                        >
                          <AlignLeft />
                        </button>
                        <button
                          aria-label="Căn phải"
                          title="Căn phải"
                          aria-pressed={align === 'right'}
                          onClick={() => setAlign('right')}
                        >
                          <AlignRight />
                        </button>
                      </div>
                    </div>
                  )}
                  {manualBox && savedNote?.box && !photo.hasNote && (
                    <button
                      className="btn small"
                      onClick={() => {
                        setManualBox(false)
                        setBox(savedNote.box)
                      }}
                    >
                      Dùng vị trí đã lưu
                    </button>
                  )}
                  {!box && <p>Note sẽ nằm ở góc trên bên phải. Kéo trên ảnh để chọn vị trí khác.</p>}
                  <button
                    className="btn primary"
                    disabled={!text.trim() || original || photo.hasNote}
                    onClick={() => edit('stamp')}
                  >
                    Ghép note
                  </button>
                </section>
              </>
            )}
          </fieldset>
          <footer>
            {feedback.text && (
              <div role="status" className={feedback.error ? 'editor-error' : 'editor-status'}>
                {feedback.text}
              </div>
            )}
            {tab === 'classify' ? (
              <div className="editor-row">
                <button
                  className="btn"
                  disabled={busy || (!changed && !photo.approved)}
                  onClick={() => saveLabels(false)}
                >
                  {photo.approved && !changed ? 'Bỏ duyệt' : 'Lưu nháp'}
                </button>
                <button
                  className="btn primary"
                  disabled={busy || !selection.categories.length || (photo.approved && !changed)}
                  onClick={() => saveLabels(true)}
                >
                  <CircleCheck />
                  {photo.approved && !changed ? 'Đã duyệt' : 'Lưu và duyệt'}
                </button>
              </div>
            ) : (
              photo.edited && (
                <button className="btn ghost" disabled={busy} onClick={() => edit('reset')}>
                  <RotateCcw /> Khôi phục ảnh gốc
                </button>
              )
            )}
          </footer>
        </div>
      </div>
    </dialog>
  )
}
