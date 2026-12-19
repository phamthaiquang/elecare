import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { PointerEvent } from 'react'
import {
  ArrowLeftRight,
  BookmarkPlus,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleCheck,
  Download,
  Focus,
  GraduationCap,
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
import { noteWarnings } from './noteTools'
import './editor.css'

type Tab = 'classify' | 'note'
type EditorProps = {
  photo: Photo
  trainable?: string[]
  cabinets: number
  onLayer: (remove: boolean) => void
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

function TrainingPanel({
  photo,
  categories,
  trainable,
  changed,
  save,
}: {
  photo: Photo
  categories: Category[]
  trainable: string[]
  changed: boolean
  save: (selection: Selection | null) => void
}) {
  const approved = photo.approvedLabels
  const active = photo.trainingLabels
  const allowed = categories.filter((c) => trainable.includes(c.id) && approved?.categories.includes(c.id))
  const [chosen, setChosen] = useState<Selection>(() => ({
    categories: active?.categories.filter((id) => allowed.some((c) => c.id === id)) ?? [],
    angles: active?.angles.filter((id) => approved?.angles.includes(id)) ?? [],
  }))
  const same =
    !!active && sameSet(chosen.categories, active.categories) && sameSet(chosen.angles, active.angles)
  return (
    <section className="training-panel" aria-label="Mẫu huấn luyện">
      <h3>
        <GraduationCap />
        Mẫu huấn luyện
      </h3>
      {active && (
        <p>
          AI đang dùng hạng mục {active.categories.join(', ')}
          {active.angles.length > 0 ? ' · Góc ' + active.angles.join(', ') : ''}.
        </p>
      )}
      {changed || !photo.approved || !approved ? (
        <p>Duyệt nhãn cho hồ sơ trước khi chọn nhãn để AI học.</p>
      ) : !allowed.length ? (
        <p>Biên bản không dùng để huấn luyện.</p>
      ) : (
        <>
          <p>Chỉ các nhãn bạn chọn bên dưới được dùng để học từ ảnh gốc.</p>
          {allowed.map((c) => {
            const selected = chosen.categories.includes(c.id)
            return (
              <div key={c.id}>
                <label>
                  <input
                    type="checkbox"
                    checked={selected}
                    onChange={() =>
                      setChosen(
                        selected
                          ? {
                              categories: chosen.categories.filter((id) => id !== c.id),
                              angles: chosen.angles.filter((id) => !id.startsWith(c.id)),
                            }
                          : { ...chosen, categories: [...chosen.categories, c.id] },
                      )
                    }
                  />
                  {c.id} · {c.name}
                </label>
                {c.angles
                  .filter((a) => approved.angles.includes(a.id))
                  .map((a) => (
                    <label className="training-angle" key={a.id}>
                      <input
                        type="checkbox"
                        disabled={!selected}
                        checked={chosen.angles.includes(a.id)}
                        onChange={(e) =>
                          setChosen({
                            ...chosen,
                            angles: e.target.checked
                              ? [...chosen.angles, a.id]
                              : chosen.angles.filter((id) => id !== a.id),
                          })
                        }
                      />
                      {a.id} · {a.name}
                    </label>
                  ))}
              </div>
            )
          })}
          <button
            className="btn primary"
            disabled={!chosen.categories.length || same}
            onClick={() => save(chosen)}
          >
            {same ? 'Đã xác nhận mẫu' : active ? 'Xác nhận thay mẫu' : 'Xác nhận mẫu huấn luyện'}
          </button>
        </>
      )}
      {active && (
        <button className="btn" disabled={changed} onClick={() => save(null)}>
          Gỡ mẫu khỏi AI
        </button>
      )}
    </section>
  )
}

export default function Editor({
  photo,
  trainable,
  cabinets,
  onLayer,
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
  const [cabinet, setCabinet] = useState(photo.cabinet ?? null)
  const [original, setOriginal] = useState(false)
  const [operation, setOperation] = useState<'scan' | 'save' | null>(null)
  const busy = operation !== null
  const saving = operation === 'save'
  const [feedback, setFeedback] = useState({ error: false, text: '' })
  const changed =
    cabinet !== (photo.cabinet ?? null) ||
    !sameSet(selection.categories, photo.categories) ||
    !sameSet(selection.angles, photo.angles)
  const savedNote = notes.find((n) => n.id === noteId && n.text === text.trim())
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

  function saveLabels(approved: boolean, revoke = false) {
    run(async () => {
      const updated = await api<Photo>(endpoint + '/labels', {
        ...selection,
        cabinet,
        approved,
        version,
        intent: approved ? 'approve' : revoke ? 'revoke' : 'draft',
      })
      setSelection({ categories: updated.categories, angles: updated.angles })
      onUpdate(updated)
      notify(
        revoke
          ? 'Đã bỏ duyệt và loại mẫu khỏi gợi ý.'
          : approved
            ? 'Đã duyệt nhãn cho hồ sơ. Mẫu huấn luyện không thay đổi.'
            : 'Đã lưu nháp. Mẫu huấn luyện không thay đổi.',
      )
    })
  }

  function saveTraining(labels: Selection | null) {
    run(async () => {
      const updated = await api<Photo>(endpoint + '/training', {
        version,
        action: labels ? 'confirm' : 'remove',
        ...labels,
      })
      onUpdate(updated)
      notify(labels ? 'Đã xác nhận mẫu huấn luyện.' : 'Đã gỡ mẫu. Trạng thái duyệt hồ sơ được giữ nguyên.')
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
      setConfidence(null)
      notify(result.note.layer ? 'Đã lưu note kèm nét chữ gốc.' : 'Đã lưu nội dung vào kho note.')
    })
  }

  function reset() {
    if (!confirm('Khôi phục ảnh gốc và bỏ bản sửa cũ?')) return
    run(async () => {
      const updated = await api<Photo>(endpoint + '/edit', { action: 'reset', version })
      onUpdate(updated)
      setOriginal(false)
      setText(updated.text)
      setBox(updated.box)
      setNoteId(undefined)
      setTranscript('current')
      setConfidence(null)
      setManualBox(false)
      setSaveLayer(!!updated.box)
      notify('Đã khôi phục ảnh gốc.')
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
              <Tags /> Duyệt nhãn
            </button>
            <button aria-pressed={tab === 'note'} onClick={() => selectTab('note')} disabled={busy}>
              <NotebookText /> Note
            </button>
          </nav>
          <fieldset className="editor-scroll" key={tab} disabled={busy}>
            {tab === 'classify' ? (
              <>
                <p>
                  {photo.captured ? 'Chụp ' + photo.captured : 'Chưa có ngày chụp EXIF'}
                  {photo.imported ? ' · Nhập ' + new Date(photo.imported).toLocaleString('vi-VN') : ''}
                </p>
                {cabinets > 0 && (
                  <label>
                    Chọn tủ
                    <select
                      aria-label="Tủ của ảnh"
                      value={cabinet ?? ''}
                      onChange={(e) => setCabinet(Number(e.target.value) || null)}
                    >
                      <option value="">Cấp trạm / chưa gán</option>
                      {Array.from({ length: cabinets }, (_, i) => (
                        <option key={i} value={i + 1}>
                          Tủ {i + 1}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                {photo.approvedLabels && !photo.approved && (
                  <p>
                    Đang sửa bản nháp. Nhãn hồ sơ đã duyệt trước đó ·{' '}
                    {photo.approvedLabels.categories.join(', ')} {photo.approvedLabels.angles.join(', ')}
                  </p>
                )}
                {trainable ? (
                  <TrainingPanel
                    key={photo.version}
                    photo={photo}
                    categories={categories}
                    trainable={trainable}
                    changed={changed}
                    save={saveTraining}
                  />
                ) : photo.trainingSample ? (
                  <p>Ảnh đang có mẫu huấn luyện riêng. Bỏ duyệt sẽ gỡ mẫu khỏi AI.</p>
                ) : null}
                <Classification
                  photo={photo}
                  categories={categories}
                  selection={selection}
                  setSelection={(value) => {
                    setSelection(value)
                    notify('')
                  }}
                />
              </>
            ) : (
              <>
                <section>
                  <h3>
                    <ImagePlus /> Lớp ghi chú Elecare
                  </h3>
                  <p>{photo.annotation?.text || 'Chưa thêm lớp ghi chú.'}</p>
                  <p>
                    Chụp · {photo.captured || 'Không có ngày trong EXIF'}
                    <br />
                    Nhập ·{' '}
                    {photo.imported ? new Date(photo.imported).toLocaleString('vi-VN') : 'Chưa ghi nhận'}
                  </p>
                  <p>
                    {(photo.sourceHasNote ?? photo.hasNote) ? 'Ảnh đã có chữ gốc.' : 'Chưa ghi nhận chữ gốc.'}{' '}
                    Ảnh gốc và thông tin chụp được giữ riêng.
                  </p>
                  <div className="editor-row">
                    <button className="btn" onClick={() => leave(() => onLayer(false))}>
                      {photo.annotation ? 'Thay lớp' : 'Thêm ghi chú'}
                    </button>
                    {photo.annotation && (
                      <button className="btn" onClick={() => leave(() => onLayer(true))}>
                        Gỡ lớp Elecare
                      </button>
                    )}
                  </div>
                </section>
                {!photo.annotation && (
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
                  </>
                )}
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
                  onClick={() => saveLabels(false, photo.approved && !changed)}
                >
                  {photo.approved && !changed ? 'Bỏ duyệt' : 'Lưu nháp'}
                </button>
                {photo.approvedLabels && !photo.approved && (
                  <button className="btn" disabled={busy} onClick={() => saveLabels(false, true)}>
                    Bỏ duyệt
                  </button>
                )}
                <button
                  className="btn primary"
                  disabled={
                    busy ||
                    !selection.categories.length ||
                    (photo.approved && !changed && !!photo.approvedLabels)
                  }
                  onClick={() => saveLabels(true)}
                >
                  <CircleCheck />
                  {photo.approved && !changed && photo.approvedLabels ? 'Đã duyệt' : 'Duyệt nhãn'}
                </button>
              </div>
            ) : (
              photo.edited &&
              !photo.annotation && (
                <button className="btn ghost" disabled={busy} onClick={reset}>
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
