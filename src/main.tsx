import { useEffect, useRef, useState } from 'react'
import type { ComponentType, PropsWithChildren } from 'react'
import { createRoot } from 'react-dom/client'
import {
  BatteryCharging,
  BookOpen,
  Camera,
  Check,
  CheckCheck,
  ChevronDown,
  CircleCheck,
  ClipboardList,
  ClipboardPaste,
  CloudUpload,
  Copy,
  Download,
  Ellipsis,
  Eraser,
  FileCheck2,
  FireExtinguisher,
  FolderOpen,
  Image as ImageIcon,
  ImageOff,
  Images,
  ImagePlus,
  Layers,
  LayoutGrid,
  Lightbulb,
  List,
  Menu,
  NotebookText,
  PanelLeft,
  Plus,
  ScanText,
  Search,
  Server,
  Settings2,
  ShieldCheck,
  Signpost,
  SlidersHorizontal,
  Sparkles,
  SquareCheck,
  StickyNote,
  Tag,
  Trash2,
  X,
  Zap,
} from 'lucide-react'
import '@fontsource-variable/inter'
import './style.css'
import { api, imageUrl, message } from './api'
import type { Photo, Note, Library } from './api'
import Editor from './Editor'
import Import from './Import'
import Batch from './Batch'
import Update from './Update'

const symbols = [
  Sparkles,
  Signpost,
  Lightbulb,
  FireExtinguisher,
  Tag,
  Server,
  Zap,
  BatteryCharging,
  ShieldCheck,
  Settings2,
  ClipboardList,
  Layers,
  Camera,
  FileCheck2,
]
const colors = [
  '#16846e',
  '#3671bf',
  '#c58214',
  '#d44f42',
  '#9152b8',
  '#3974b7',
  '#c28108',
  '#16856c',
  '#347ec2',
  '#9563b5',
  '#3974b7',
  '#657284',
  '#7757b6',
  '#16846e',
]
const shortNames = [
  'Vệ sinh / ngoại quan',
  'Biển bảng',
  'Đèn chiếu sáng',
  'Tủ và bình PCCC',
  'Tem nhãn / nội quy',
  'Tủ mạng / rack',
  'Tủ điện',
  'Tủ đổi pin',
  'An toàn điện',
  'Tính năng tủ',
  'Biên bản kiểm đếm',
  'Bệ bê tông',
  'Hệ thống camera',
  'Biên bản bảo dưỡng',
]
const groupNames: Record<string, string> = {
  all: 'Thư viện ảnh',
  with: 'Ảnh có note',
  without: 'Ảnh không có note',
  notes: 'Kho note',
}
const statusNames = ['Tất cả', 'Chờ duyệt', 'Đã duyệt', 'Chưa phân loại']
type EditorTab = 'classify' | 'note' | 'extract'
type Dialog = 'guide' | 'import' | 'export' | 'erase' | 'stamp' | 'remove'
type EditState = { id: string; tab: EditorTab; order: string[] }

function plain(value: string) {
  return value
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replaceAll('đ', 'd')
}

function Modal({ title, close, children }: PropsWithChildren<{ title: string; close: () => void }>) {
  return (
    <dialog
      className="modal"
      ref={(el) => {
        if (el && !el.open) el.showModal()
      }}
      onCancel={(event) => {
        event.preventDefault()
        close()
      }}
      aria-label={title}
    >
      <header>
        <h2>{title}</h2>
        <button className="icon-btn" aria-label="Đóng" onClick={close}>
          <X />
        </button>
      </header>
      {children}
    </dialog>
  )
}

function SearchBox({
  value,
  change,
  notes,
}: {
  value: string
  change: (value: string) => void
  notes: boolean
}) {
  return (
    <label className="search">
      <Search />
      <input
        placeholder={notes ? 'Tìm trong kho note…' : 'Tìm tên ảnh, nội dung note…'}
        aria-label="Tìm kiếm"
        value={value}
        onChange={(e) => change(e.target.value)}
      />
      {value && (
        <button onClick={() => change('')} aria-label="Xóa từ khóa">
          <X />
        </button>
      )}
    </label>
  )
}

function TagLine({ photo }: { photo: Photo }) {
  const index = Number(photo.categories[0]) - 1
  const Icon = symbols[index] || Tag
  return (
    <span className="category" style={{ color: colors[index] }}>
      <Icon />
      <span className="truncate">{shortNames[index] || 'Chưa phân loại'}</span>
      {photo.categories.length > 1 && <b>+{photo.categories.length - 1}</b>}
    </span>
  )
}

function App() {
  const [library, setLibrary] = useState<Library>()
  const [failure, setFailure] = useState('')
  const [group, setGroup] = useState('all')
  const [status, setStatus] = useState(0)
  const [query, setQuery] = useState('')
  const [list, setList] = useState(false)
  const [sidebar, setSidebar] = useState(false)
  const [popup, setPopup] = useState('')
  const [dialog, setDialog] = useState<Dialog>()
  const [edited, setEdited] = useState<EditState>()
  const [selection, setSelection] = useState<string[]>([])
  const [initial, setInitial] = useState<File[]>([])
  const [toast, setToast] = useState('')
  const [original, setOriginal] = useState(false)
  const [working, setWorking] = useState(false)
  const [dragging, setDragging] = useState(false)
  const timer = useRef(0)
  const request = useRef(0)

  function notify(text: string) {
    setToast(text)
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setToast(''), 5000)
  }

  function filter(id: string) {
    setGroup(id)
    setQuery('')
    setStatus(0)
    setSelection([])
    setPopup('')
    setSidebar(false)
    window.scrollTo(0, 0)
  }

  async function load(id?: string) {
    const index = ++request.current
    try {
      const data = await api<Library>('/library' + (id ? '?station=' + encodeURIComponent(id) : ''))
      if (index !== request.current) return
      localStorage.setItem('elecare.station', data.station.id)
      setLibrary(data)
      filter('all')
      setFailure('')
    } catch (err) {
      if (id) return void load()
      setFailure(message(err))
    }
  }
  useEffect(() => {
    void load(localStorage.getItem('elecare.station') || undefined)
  }, [])

  function openImport(files: File[] = []) {
    setInitial(files)
    setDialog('import')
    setPopup('')
  }
  useEffect(() => {
    function paste(event: ClipboardEvent) {
      const files = Array.from(event.clipboardData?.files || []).filter((f) => f.type.startsWith('image/'))
      if (!files.length || edited || dialog || document.querySelector('.update-progress[open]')) return
      event.preventDefault()
      openImport(files)
    }
    function outside(event: Event) {
      if (!(event.target as Element).closest('[data-menu]')) setPopup('')
    }
    function key(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setPopup('')
        setSidebar(false)
      }
    }
    document.addEventListener('paste', paste)
    document.addEventListener('pointerdown', outside)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('paste', paste)
      document.removeEventListener('pointerdown', outside)
      document.removeEventListener('keydown', key)
    }
  }, [dialog, edited])

  if (failure || !library)
    return (
      <div className="startup">
        {failure || 'Đang mở thư viện ảnh…'}
        {failure && (
          <button className="btn" onClick={() => load()}>
            Thử lại
          </button>
        )}
      </div>
    )

  const { photos, categories, station, stations, notes } = library
  const current = categories.find((c) => c.id === group)
  const noteView = group === 'notes'
  const withNote = photos.filter((p) => p.hasNote).length
  const selected = photos.filter((p) => selection.includes(p.id))
  const section = photos.filter((p) => {
    if (group === 'with') return p.hasNote
    if (group === 'without') return !p.hasNote
    return !current || p.categories.includes(group)
  })
  const search = plain(query.trim())
  const matches = section.filter((p) => plain(p.name + ' ' + p.text).includes(search))
  const filters = [
    matches,
    matches.filter((p) => !p.approved),
    matches.filter((p) => p.approved),
    matches.filter((p) => !p.categories.length),
  ]
  const visible = filters[status]
  const noteList = notes.filter((n) => plain(n.text + ' ' + n.name).includes(search))
  const editing = photos.find((p) => p.id === edited?.id)
  const cursor = edited?.order.indexOf(edited.id) ?? -1
  const exporting = selected.length ? selected : visible
  const allSelected = visible.length > 0 && visible.every((p) => selection.includes(p.id))
  function openPhoto(photo: Photo, tab: EditorTab = 'classify') {
    setPopup('')
    setSelection([])
    setEdited({ id: photo.id, tab, order: (noteView ? photos : visible).map((p) => p.id) })
  }
  function replacePhotos(updated: Photo[]) {
    const byId = new Map(updated.map((p) => [p.id, p]))
    setLibrary((prev) => prev && { ...prev, photos: prev.photos.map((p) => byId.get(p.id) || p) })
  }
  function storeNote(note: Note) {
    setLibrary((prev) => prev && { ...prev, notes: [note, ...prev.notes.filter((n) => n.id !== note.id)] })
  }
  function close() {
    if (!working) {
      setDialog(undefined)
      setInitial([])
    }
  }
  function togglePopup(id: string) {
    setPopup(id === popup ? '' : id)
  }
  function check(id: string) {
    setSelection((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]))
  }
  function changeQuery(value: string) {
    setQuery(value)
    setSelection([])
  }
  function batch(action: Dialog, photo?: Photo) {
    setPopup('')
    if (photo) setSelection([photo.id])
    setDialog(action)
  }

  async function remove() {
    setWorking(true)
    try {
      await api('/stations/' + station.id + '/remove', {
        versions: Object.fromEntries(selected.map((p) => [p.id, p.version])),
      })
      setSelection([])
      setDialog(undefined)
      await load(station.id)
      notify('Đã xóa ' + selected.length + ' ảnh khỏi thư viện.')
    } catch (err) {
      notify(message(err))
      setDialog(undefined)
    } finally {
      setWorking(false)
    }
  }

  async function download() {
    setWorking(true)
    try {
      const res = await fetch('/api/stations/' + station.id + '/export', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ids: exporting.map((p) => p.id), original }),
      })
      if (!res.ok) throw new Error('Không xuất được ảnh. Hãy tải lại trang và thử lại.')
      const a = document.createElement('a')
      a.href = URL.createObjectURL(await res.blob())
      a.download =
        (station.demo ? 'MINH-HOA-' : '') + station.name + (original ? '-goc' : '-hien-tai') + '.zip'
      a.click()
      window.setTimeout(() => URL.revokeObjectURL(a.href), 30000)
    } catch (err) {
      notify(message(err))
    } finally {
      setWorking(false)
      setDialog(undefined)
    }
  }
  async function pasteImage() {
    try {
      const entries = await navigator.clipboard.read()
      const files: File[] = []
      for (const entry of entries) {
        const type = entry.types.find((t) => t.startsWith('image/'))
        if (type)
          files.push(
            new File([await entry.getType(type)], 'Anh-dan-' + Date.now() + '.' + type.split('/')[1], {
              type,
            }),
          )
      }
      if (files.length) openImport(files)
      else notify('Sao chép một ảnh rồi nhấn Ctrl+V để dán.')
    } catch {
      notify('Sao chép ảnh rồi nhấn Ctrl+V hoặc ⌘V để dán vào thư viện.')
    }
  }

  function nav(id: string, Icon: ComponentType, count: number) {
    return (
      <button
        key={id}
        className={group === id ? 'nav active' : 'nav'}
        onClick={() => filter(id)}
        aria-current={group === id ? 'page' : undefined}
        title={groupNames[id] || categories[Number(id) - 1]?.name}
      >
        <Icon />
        <span>{groupNames[id] || shortNames[Number(id) - 1]}</span>
        <small>{count}</small>
      </button>
    )
  }

  const groupTitle = current?.name || groupNames[group]
  return (
    <div
      className={'shell' + (sidebar ? ' toggled' : '')}
      onDragOver={(e) => {
        if (!dialog && !edited && e.dataTransfer.types.includes('Files')) {
          e.preventDefault()
          setDragging(true)
        }
      }}
      onDrop={(e) => {
        if (dialog || edited) return
        e.preventDefault()
        setDragging(false)
        if (e.dataTransfer.files.length) openImport(Array.from(e.dataTransfer.files))
      }}
    >
      <div className="veil" onClick={() => setSidebar(false)} />
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-icon">
            <Zap fill="white" />
          </span>
          Elecare
          <button className="icon-btn hide-side" onClick={() => setSidebar(false)} aria-label="Đóng danh mục">
            <X />
          </button>
        </div>
        <nav>
          {nav('all', Images, photos.length)}
          {nav('with', StickyNote, withNote)}
          {nav('without', ImageIcon, photos.length - withNote)}
          {nav('notes', NotebookText, notes.length)}
          <div className="rule" />
          <h3>Hạng mục VOMS</h3>
          <div className="cat-nav">
            {categories.map((c, i) =>
              nav(c.id, symbols[i], photos.filter((p) => p.categories.includes(c.id)).length),
            )}
          </div>
        </nav>
        <Update editing={!!dialog || !!edited} />
      </aside>

      <div className="workspace">
        <header className="topbar">
          <button
            className="icon-btn side-toggle"
            onClick={() => setSidebar(!sidebar)}
            aria-label="Bật tắt danh mục"
          >
            <PanelLeft className="wide" />
            <Menu className="narrow" />
          </button>
          <div className="station" data-menu>
            <button
              className="station-btn"
              onClick={() => togglePopup('station')}
              aria-expanded={popup === 'station'}
            >
              <FolderOpen />
              <span className="truncate">{station.name}</span>
              <ChevronDown />
            </button>
            {popup === 'station' && (
              <div className="popover station-pop">
                <h4>Bộ ảnh bảo dưỡng</h4>
                {stations.map((s) => (
                  <button key={s.id} onClick={() => load(s.id)}>
                    <FolderOpen />
                    <span className="truncate">{s.name}</span>
                    {s.id === station.id && <Check />}
                  </button>
                ))}
                <button onClick={() => openImport()}>
                  <Plus />
                  Nhập bộ ảnh
                </button>
              </div>
            )}
          </div>
          <div className="grow" />
          <button className="guide-btn" aria-label="Hướng dẫn V03" onClick={() => setDialog('guide')}>
            <BookOpen />
            <span>Hướng dẫn V03</span>
          </button>
          <div className="divider" />
          <button className="btn paste" aria-label="Dán ảnh" title="Dán ảnh (Ctrl+V)" onClick={pasteImage}>
            <ClipboardPaste />
            <span>Dán ảnh</span>
          </button>
          <button className="btn primary" aria-label="Tải ảnh lên" onClick={() => openImport()}>
            <CloudUpload />
            <span>Tải ảnh lên</span>
          </button>
        </header>
        <main>
          <div className="heading">
            <h1>
              {groupTitle}
              <span>{noteView ? notes.length : section.length}</span>
            </h1>
            {noteView ? (
              <a className="btn" href={'/api/stations/' + station.id + '/notes.csv'} download>
                <Download />
                Xuất CSV
              </a>
            ) : (
              <button className="btn" disabled={!exporting.length} onClick={() => setDialog('export')}>
                <Download />
                Xuất ảnh
              </button>
            )}
          </div>
          {current && <div className="guide-line">{current.guide}</div>}
          <div className="toolbar">
            <SearchBox value={query} change={changeQuery} notes={noteView} />
            {!noteView && (
              <>
                <div className="menu-wrap" data-menu>
                  <button
                    className={'btn status-filter' + (status ? ' active' : '')}
                    aria-label={status ? statusNames[status] : 'Trạng thái'}
                    onClick={() => togglePopup('status')}
                  >
                    <SlidersHorizontal />
                    <span>{status ? statusNames[status] : 'Trạng thái'}</span>
                    <ChevronDown />
                  </button>
                  {popup === 'status' && (
                    <div className="popover filters">
                      {statusNames.map((name, i) => (
                        <button
                          key={name}
                          className={status === i ? 'chosen' : ''}
                          onClick={() => {
                            setStatus(i)
                            setSelection([])
                            setPopup('')
                          }}
                        >
                          {name}
                          <small>{filters[i].length}</small>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <div className="grow" />
                <button
                  className="select-all"
                  aria-label={allSelected ? 'Bỏ chọn' : 'Chọn tất cả'}
                  disabled={!visible.length}
                  onClick={() => setSelection(allSelected ? [] : visible.map((p) => p.id))}
                >
                  <SquareCheck />
                  {allSelected ? 'Bỏ chọn' : 'Chọn tất cả'}
                </button>
                <div className="views">
                  <button aria-label="Dạng lưới" aria-pressed={!list} onClick={() => setList(false)}>
                    <LayoutGrid />
                  </button>
                  <button aria-label="Dạng danh sách" aria-pressed={list} onClick={() => setList(true)}>
                    <List />
                  </button>
                </div>
              </>
            )}
          </div>
          {noteView ? (
            <div className="notes-list">
              {noteList.map((n) => {
                const source = photos.find((p) => p.id === n.photo)
                return (
                  <article key={n.id}>
                    <header>
                      {source && (
                        <button className="source" onClick={() => openPhoto(source, 'note')}>
                          <img alt="" src={imageUrl(source, 'thumb')} />
                        </button>
                      )}
                      <strong className="truncate">{n.name}</strong>
                      <button
                        className="icon-btn"
                        aria-label="Sao chép note"
                        title="Sao chép note"
                        onClick={async () => {
                          try {
                            await navigator.clipboard.writeText(n.text)
                            notify('Đã sao chép note.')
                          } catch {
                            notify('Hãy chọn nội dung rồi nhấn Ctrl+C để sao chép.')
                          }
                        }}
                      >
                        <Copy />
                      </button>
                      <button
                        className="icon-btn"
                        aria-label="Xóa khỏi kho note"
                        onClick={async () => {
                          if (!confirm('Xóa note này khỏi kho lưu trữ?')) return
                          try {
                            await api('/notes/' + n.id, undefined, 'DELETE')
                            setLibrary(
                              (prev) =>
                                prev && { ...prev, notes: prev.notes.filter((item) => item.id !== n.id) },
                            )
                          } catch (err) {
                            notify(message(err))
                          }
                        }}
                      >
                        <Trash2 />
                      </button>
                    </header>
                    <p>{n.text}</p>
                    {source && (
                      <button className="source-link" onClick={() => openPhoto(source, 'note')}>
                        Mở ảnh nguồn
                      </button>
                    )}
                  </article>
                )
              })}
            </div>
          ) : (
            <div className={list ? 'gallery rows' : 'gallery'}>
              {visible.map((photo) => {
                const isSelected = selection.includes(photo.id)
                return (
                  <article key={photo.id} className={'card' + (isSelected ? ' checked' : '')}>
                    <button
                      className="thumbnail"
                      aria-label={'Mở ' + photo.name}
                      onClick={() => openPhoto(photo)}
                    >
                      <img loading="lazy" alt={photo.name} src={imageUrl(photo, 'thumb')} />
                      {photo.edited && <span className="changed">Đã sửa</span>}
                    </button>
                    <button
                      className="choose"
                      role="checkbox"
                      aria-checked={isSelected}
                      aria-label={'Chọn ' + photo.name}
                      onClick={() => check(photo.id)}
                    >
                      {isSelected && <Check />}
                    </button>
                    {photo.hasNote && (
                      <button
                        title="Xem note"
                        className="note-mark"
                        aria-label={'Note trên ' + photo.name}
                        onClick={() => openPhoto(photo, 'note')}
                      >
                        <StickyNote />
                      </button>
                    )}
                    <button className="details" onClick={() => openPhoto(photo)}>
                      <span className="filename">
                        <strong className="truncate" title={photo.name}>
                          {photo.name}
                        </strong>
                        {photo.approved && (
                          <span title="Đã duyệt">
                            <CircleCheck className="approved" aria-label="Đã duyệt" />
                          </span>
                        )}
                      </span>
                      <TagLine photo={photo} />
                    </button>
                    <div className="actions" data-menu>
                      <button
                        className="icon-btn"
                        aria-label={'Thao tác ' + photo.name}
                        onClick={(e) => {
                          const rect = e.currentTarget.getBoundingClientRect()
                          e.currentTarget.parentElement?.classList.toggle('menu-below', rect.top < 265)
                          togglePopup(photo.id)
                        }}
                      >
                        <Ellipsis />
                      </button>
                      {popup === photo.id && (
                        <div className="popover card-menu">
                          <button onClick={() => openPhoto(photo)}>
                            <Tag />
                            Phân loại
                          </button>
                          <button onClick={() => openPhoto(photo, 'extract')}>
                            <ScanText />
                            Lấy note
                          </button>
                          <button onClick={() => batch('erase', photo)}>
                            <Eraser />
                            Xóa note
                          </button>
                          <button onClick={() => batch('stamp', photo)}>
                            <ImagePlus />
                            Ghép note
                          </button>
                          <a href={imageUrl(photo) + '&download=1'} onClick={() => setPopup('')} download>
                            <Download />
                            Tải ảnh
                          </a>
                          <button className="red" onClick={() => batch('remove', photo)}>
                            <Trash2 />
                            Xóa ảnh
                          </button>
                        </div>
                      )}
                    </div>
                  </article>
                )
              })}
            </div>
          )}
          {(noteView ? !noteList.length : !visible.length) && (
            <section className="empty">
              {noteView ? <NotebookText /> : <ImageOff />}
              <h2>
                {query || status
                  ? 'Không có kết quả phù hợp'
                  : noteView
                    ? 'Kho note đang trống'
                    : 'Chưa có ảnh trong mục này'}
              </h2>
              {query || status ? (
                <button className="btn" onClick={() => filter(group)}>
                  Xóa bộ lọc
                </button>
              ) : noteView ? (
                <button className="btn" onClick={() => filter('with')}>
                  Mở ảnh có note
                </button>
              ) : (
                <button className="btn" onClick={() => openImport()}>
                  <CloudUpload />
                  Tải ảnh lên
                </button>
              )}
            </section>
          )}
        </main>
      </div>
      {!!selected.length && (
        <div className="selection-bar">
          <button onClick={() => setSelection([])} aria-label="Bỏ chọn ảnh">
            <X />
          </button>
          <strong>{selected.length} ảnh</strong>
          <i />
          <button
            onClick={() => openPhoto(selected[0], 'extract')}
            disabled={selected.length !== 1}
            title="Chọn một ảnh để lấy note"
          >
            <ScanText />
            Lấy note
          </button>
          <button onClick={() => batch('erase')}>
            <Eraser />
            Xóa note
          </button>
          <button onClick={() => batch('stamp')}>
            <ImagePlus />
            Ghép note
          </button>
          <i />
          <button onClick={() => batch('export')} aria-label="Xuất ảnh đã chọn" title="Xuất ảnh đã chọn">
            <Download />
          </button>
          <button onClick={() => batch('remove')} aria-label="Xóa ảnh đã chọn" title="Xóa ảnh đã chọn">
            <Trash2 />
          </button>
        </div>
      )}
      {edited && editing && (
        <Editor
          key={editing.id}
          photo={editing}
          initialTab={edited.tab}
          categories={categories}
          notes={notes}
          onClose={() => setEdited(undefined)}
          onUpdate={(p) => replacePhotos([p])}
          onNote={storeNote}
          onPrev={cursor > 0 ? () => setEdited({ ...edited, id: edited.order[cursor - 1] }) : undefined}
          onNext={
            cursor < edited.order.length - 1
              ? () => setEdited({ ...edited, id: edited.order[cursor + 1] })
              : undefined
          }
        />
      )}
      {dialog === 'import' && (
        <Import
          stations={stations}
          station={station}
          initial={initial}
          onClose={close}
          onDone={(id, notice) => {
            close()
            void load(id)
            notify(notice)
          }}
        />
      )}
      {(dialog === 'erase' || dialog === 'stamp') && (
        <Batch
          action={dialog}
          photos={selected}
          notes={notes}
          onClose={close}
          onDone={(updated, feedback) => {
            close()
            replacePhotos(updated)
            if (updated.length) {
              filter(dialog === 'erase' ? 'without' : 'with')
              setSelection(updated.map((p) => p.id))
            }
            notify(feedback)
          }}
        />
      )}
      {dialog === 'guide' && (
        <Modal title="Hướng dẫn BSS · V03" close={close}>
          <p>
            Nhập ảnh cùng trạm và kỳ bảo dưỡng. Mở ảnh để kiểm tra gợi ý, chọn hạng mục và góc chụp trước khi
            duyệt. Mục 11 và 14 cần chọn thủ công.
          </p>
          <p>
            Chọn một ảnh → Lấy note → kiểm tra chữ → Lưu vào kho. Chọn các ảnh đích → Xóa note. Trong bộ ảnh
            không có note, chọn Ghép note rồi chọn nội dung đã lưu.
          </p>
          <div className="guides">
            {categories.map((c) => (
              <details key={c.id}>
                <summary>
                  {c.id} · {c.name}
                </summary>
                <p>{c.guide}</p>
                {c.angles.map((a) => (
                  <p key={a.id}>
                    {a.id} · {a.name}
                  </p>
                ))}
              </details>
            ))}
          </div>
        </Modal>
      )}
      {dialog === 'remove' && (
        <Modal title={'Xóa ' + selected.length + ' ảnh?'} close={close}>
          <p>
            Thao tác này xóa cả bản gốc và bản sửa trong ứng dụng. Các note đã lưu trong kho vẫn có thể dùng
            lại.
          </p>
          <footer>
            <button className="btn" disabled={working} onClick={close}>
              Hủy
            </button>
            <button className="btn danger" disabled={working} onClick={remove}>
              Xóa ảnh
            </button>
          </footer>
        </Modal>
      )}
      {dialog === 'export' && (
        <Modal title={'Xuất ' + exporting.length + ' ảnh'} close={close}>
          <p>
            Tệp ZIP chia ảnh theo hạng mục VOMS, kèm hai bảng CSV phân loại và note. Ảnh có nhiều nhãn sẽ xuất
            hiện trong từng thư mục tương ứng.
          </p>
          {station.demo && <p>Đây là ảnh minh họa do AI tạo, dùng để thử ứng dụng.</p>}
          <fieldset disabled={working}>
            <label className="radio">
              <input type="radio" checked={!original} onChange={() => setOriginal(false)} />
              Bản hiện tại, gồm các chỉnh sửa
            </label>
            <label className="radio">
              <input type="radio" checked={original} onChange={() => setOriginal(true)} />
              Ảnh gốc
            </label>
          </fieldset>
          <footer>
            <button className="btn" disabled={working} onClick={close}>
              Hủy
            </button>
            <button className="btn primary" disabled={working} onClick={download}>
              <Download />
              {working ? 'Đang tạo ZIP…' : 'Tải ZIP'}
            </button>
          </footer>
        </Modal>
      )}
      {toast && (
        <div className="toast" role="status">
          <CheckCheck />
          {toast}
          <button onClick={() => setToast('')} aria-label="Đóng thông báo">
            <X />
          </button>
        </div>
      )}
      {dragging && (
        <div className="drag-over" onDragLeave={() => setDragging(false)}>
          <CloudUpload />
          Thả ảnh để nhập vào thư viện
        </div>
      )}
    </div>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
