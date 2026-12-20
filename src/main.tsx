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
  FolderInput,
  Folders as FolderIcon,
  GraduationCap,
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
import { matchesQuery, searchableOCR, searchKey } from './search'
import { Folders, MoveDialog } from './Folders'
import Import from './Import'
import Batch from './Batch'
import { CasePanel, Desk, caption, period } from './Workspace'
import Inbox from './Inbox'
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
  folders: 'Kho hồ sơ',
  inbox: 'Hộp ảnh Drive',
  albums: 'Thư mục cũ',
  prepare: 'Chuẩn bị gửi',
  training: 'Duyệt mẫu huấn luyện',
  all: 'Thư viện ảnh',
  noteAll: 'Tất cả ảnh',
  with: 'Ảnh có note',
  without: 'Ảnh không có note',
  notes: 'Kho note',
}
const statusNames = ['Tất cả', 'Chờ duyệt', 'Đã duyệt', 'Chưa phân loại']
type EditorTab = 'classify' | 'note' | 'extract'
type Dialog = 'guide' | 'import' | 'export' | 'erase' | 'stamp' | 'remove' | 'move' | 'more' | 'labels'
type EditState = { id: string; tab: EditorTab; order: string[] }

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
      {photo.cabinet && <b>Tủ {photo.cabinet}</b>}
      {photo.categories.length > 1 && <b>+{photo.categories.length - 1}</b>}
    </span>
  )
}

function App() {
  const [library, setLibrary] = useState<Library>()
  const [failure, setFailure] = useState('')
  const [group, setGroup] = useState('folders')
  const [proposals, setProposals] = useState<Partial<Photo>[]>([])
  const [preparing, setPreparing] = useState(false)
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
  const [approvedOnly, setApprovedOnly] = useState(false)
  const [exportSnapshot, setExportSnapshot] = useState<Photo[]>([])
  const [importFolder, setImportFolder] = useState('')
  const [indexing, setIndexing] = useState(false)
  const opener = useRef<HTMLElement | null>(null)
  const [working, setWorking] = useState(false)
  const [dragging, setDragging] = useState(false)
  const timer = useRef(0)
  const request = useRef<symbol | null>(null)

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

  async function load(id?: string, destination = 'all', keepFilters = false) {
    // A scan can finish while the user is opening a different dossier.
    // Let navigation supersede a background refresh, never the reverse.
    const background = keepFilters && (destination === 'folders' || destination === 'inbox')
    if (background && request.current) return
    const index = Symbol()
    request.current = index
    try {
      const data = await api<Library>('/library' + (id ? '?station=' + encodeURIComponent(id) : ''))
      if (index !== request.current) return
      localStorage.setItem('elecare.station', data.station.id)
      setLibrary(data)
      if (keepFilters) setSelection([])
      else filter(destination)
      setFailure('')
    } catch (err) {
      if (index !== request.current || background) return
      if (id) return void load()
      setFailure(message(err))
    } finally {
      if (index === request.current) request.current = null
    }
  }
  useEffect(() => {
    void load(localStorage.getItem('elecare.station') || undefined, 'folders')
  }, [])

  // A startup scan may finish after the initial library response.
  useEffect(() => {
    if (group !== 'folders' || !library) return
    let active = true
    let observed: string | null | undefined
    async function refresh() {
      try {
        const state = await api<{ scanned: string | null; busy: boolean; folder: string | null }>(
          '/inbox?summary=true',
        )
        if (!active || !state.folder || state.busy || !state.scanned || state.scanned === observed) return
        observed = state.scanned
        await load(library?.station.id, 'folders', true)
      } catch {
        /* The inbox itself reports connection errors. */
      }
    }
    const timer = setInterval(refresh, 5000)
    return () => {
      active = false
      clearInterval(timer)
    }
  }, [group, library?.station.id])

  // Fill the searchable OCR cache lazily for existing and new photos.
  // This does not save a note or replace the user's text.
  useEffect(() => {
    setIndexing(false)
    const search = searchKey(query)
    if (
      !library ||
      !search ||
      library.station.demo ||
      group === 'notes' ||
      ['folders', 'albums', 'inbox'].includes(group) ||
      group === 'without' ||
      matchesQuery(search, library.station.name)
    )
      return
    const pending = library.photos.filter(
      (p) =>
        p.hasNote &&
        !p.text &&
        p.searchText == null &&
        (!/^\d{2}$/.test(group) || p.categories.includes(group)),
    )
    if (!pending.length) return
    let cancelled = false
    const timer = window.setTimeout(async () => {
      setIndexing(true)
      for (const photo of pending) {
        if (cancelled) break
        try {
          const { text } = await api<{ text: string }>('/photos/' + photo.id + '/index', {
            version: photo.version,
          })
          if (!cancelled)
            setLibrary(
              (prev) =>
                prev && {
                  ...prev,
                  photos: prev.photos.map((p) =>
                    p.id === photo.id && p.version === photo.version ? { ...p, searchText: text } : p,
                  ),
                },
            )
        } catch {
          /* A stale photo can be indexed on the next search. */
        }
      }
      if (!cancelled) setIndexing(false)
    }, 450)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [query, group, library?.station.id])

  function openImport(files: File[] = [], id = '') {
    setImportFolder(id)
    setInitial(files)
    setDialog('import')
    setPopup('')
  }
  useEffect(() => {
    function paste(event: ClipboardEvent) {
      const files = Array.from(event.clipboardData?.files || []).filter((f) => f.type.startsWith('image/'))
      if (!files.length || edited || dialog || document.querySelector('dialog[open]')) return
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

  const reviewMode = group === 'prepare' || group === 'training'
  const stamp = reviewMode ? library?.photos.map((p) => p.id + p.version).join(',') : ''
  useEffect(() => {
    let active = true
    setProposals([])
    setPreparing(false)
    if (reviewMode && library && !library.station.demo) {
      setPreparing(true)
      api<Partial<Photo>[]>('/dossiers/' + library.station.id + '/suggest', {})
        .then((rows) => {
          if (active) setProposals(rows)
        })
        .catch((e) => {
          if (active) notify(message(e))
        })
        .finally(() => {
          if (active) setPreparing(false)
        })
    }
    return () => {
      active = false
    }
  }, [reviewMode, library?.station.id, stamp])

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

  const { categories, station, stations, notes } = library
  const byId = new Map(proposals.map((s) => [s.id, s]))
  const photos = reviewMode
    ? library.photos
        .map((p) => {
          const hint = byId.get(p.id)
          return hint && hint.version === p.version ? { ...p, ...hint } : p
        })
        .sort(
          (a, b) =>
            Number(a.approved) - Number(b.approved) ||
            Number(!!a.angles.length) - Number(!!b.angles.length) ||
            (a.cabinet ?? 0) - (b.cabinet ?? 0),
        )
    : library.photos
  const inbox = group === 'inbox'
  const albums = group === 'albums'
  async function undo() {
    if (!library?.undo) return
    try {
      await api('/dossiers/' + station.id + '/undo/' + library.undo.token, {})
      await load(station.id, group, true)
      notify('Đã hoàn tác lô vừa sửa.')
    } catch (e) {
      notify(message(e))
    }
  }
  const current = categories.find((c) => c.id === group)
  const noteView = group === 'notes'
  const folderView = group === 'folders'
  const noteMode = ['noteAll', 'with', 'without', 'notes'].includes(group)
  const withNote = photos.filter((p) => p.hasNote).length
  const selected = photos.filter((p) => selection.includes(p.id))
  const section = photos.filter((p) => {
    if (group === 'with') return p.hasNote
    if (group === 'without') return !p.hasNote
    return !current || p.categories.includes(group)
  })
  const search = searchKey(query.trim())
  const matches = section.filter((p) =>
    matchesQuery(search, p.name, p.text, searchableOCR(p.searchText ?? ''), station.name),
  )
  const filters = [
    matches,
    matches.filter((p) => !p.approved),
    matches.filter((p) => p.approved),
    matches.filter((p) => !p.categories.length),
  ]
  const visible = filters[status]
  const noteList = notes.filter((n) => matchesQuery(search, n.text, n.name))
  const total = noteView ? notes.length : section.length
  const shown = noteView ? noteList.length : visible.length
  const editing = photos.find((p) => p.id === edited?.id)
  const cursor = edited?.order.indexOf(edited.id) ?? -1
  const exporting = dialog === 'export' ? exportSnapshot : selected.length ? selected : visible
  const pendingCount = exporting.filter((p) => !p.approved).length
  const exportCount = approvedOnly ? exporting.length - pendingCount : exporting.length
  const allSelected = visible.length > 0 && visible.every((p) => selection.includes(p.id))
  function openPhoto(photo: Photo, tab: EditorTab = noteMode ? 'note' : 'classify') {
    opener.current = document.activeElement as HTMLElement
    setPopup('')
    setSelection([])
    setEdited({ id: photo.id, tab, order: (noteView ? photos : visible).map((p) => p.id) })
  }
  function closeEditor() {
    const returnTo = opener.current
    setEdited(undefined)
    requestAnimationFrame(() => {
      const target =
        returnTo?.isConnected && returnTo !== document.body
          ? returnTo
          : (document.querySelector<HTMLElement>('[data-photo="' + edited?.id + '"] .thumbnail') ??
            document.querySelector<HTMLElement>('.gallery .thumbnail, .search input'))
      target?.focus({ preventScroll: true })
    })
  }
  function replacePhotos(updated: Photo[]) {
    const byId = new Map(updated.map((p) => [p.id, p]))
    setLibrary((prev) => {
      if (!prev) return prev
      let trainingCount = prev.trainingCount
      const photos = prev.photos.map((p) => {
        const next = byId.get(p.id)
        if (!next) return p
        trainingCount += Number(!!next.trainingSample) - Number(!!p.trainingSample)
        return next
      })
      const stations = prev.stations.map((s) =>
        s.id === prev.station.id
          ? {
              ...s,
              approvedCount: photos.filter((p) => p.approved).length,
              cover: photos.length ? imageUrl(photos[photos.length - 1], 'thumb') : null,
            }
          : s,
      )
      return { ...prev, photos, trainingCount, stations }
    })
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
    if (action === 'export') {
      setApprovedOnly(false)
      setExportSnapshot(exporting)
    }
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
      await load(station.id, group)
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
        body: JSON.stringify({
          ids: exporting.map((p) => p.id),
          versions: Object.fromEntries(exporting.map((p) => [p.id, p.version])),
          original,
          approvedOnly,
        }),
      })
      if (res.status === 409) {
        await load(station.id, group, true)
        notify('Ảnh đã thay đổi. Đã dừng xuất ZIP và tải lại danh sách. Hãy kiểm tra và chọn lại ảnh.')
        return
      }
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
        onClick={() => (id === 'folders' ? load(station.id, 'folders') : filter(id))}
        aria-current={group === id ? 'page' : undefined}
        title={groupNames[id] || categories[Number(id) - 1]?.name}
      >
        <Icon />
        <span>{groupNames[id] || shortNames[Number(id) - 1]}</span>
        {id !== 'inbox' && <small>{count}</small>}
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
          {nav('folders', FolderIcon, stations.filter((s) => s.profile).length)}
          {nav('inbox', CloudUpload, 0)}
          {nav(noteMode ? 'noteAll' : 'all', Images, photos.length)}
          <div className="rule" />
          {folderView || inbox || albums ? (
            <>
              <h3>Hồ sơ gần đây</h3>
              {stations
                .filter((s) => s.profile)
                .slice(0, 8)
                .map((s) => (
                  <button key={s.id} className="nav recent" title={caption(s)} onClick={() => load(s.id)}>
                    <FolderOpen />
                    <span>
                      {s.profile?.code}
                      <small>
                        {s.profile && period(s.profile)} · Lần {s.profile?.visit}
                      </small>
                    </span>
                  </button>
                ))}
              {nav('albums', Images, stations.filter((s) => !s.profile && !s.demo).length)}
            </>
          ) : noteMode ? (
            <>
              <h3>Quản lý note</h3>
              {nav('with', StickyNote, withNote)}
              {nav('without', ImageIcon, photos.length - withNote)}
              {nav('notes', NotebookText, notes.length)}
            </>
          ) : (
            <>
              <h3>Hạng mục VOMS</h3>
              <div className="cat-nav">
                {categories.map((c, i) =>
                  nav(c.id, symbols[i], photos.filter((p) => p.categories.includes(c.id)).length),
                )}
              </div>
            </>
          )}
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
              <span className="truncate">
                {folderView
                  ? 'Kho hồ sơ'
                  : inbox
                    ? 'Hộp ảnh Drive'
                    : caption(stations.find((s) => s.id === station.id) ?? station)}
              </span>
              <ChevronDown />
            </button>
            {popup === 'station' && (
              <div className="popover station-pop">
                <button onClick={() => filter('folders')}>
                  <FolderIcon />
                  Kho hồ sơ
                </button>
                <h4>Chuyển thư mục</h4>
                {stations.map((s) => (
                  <button key={s.id} onClick={() => load(s.id, noteMode ? 'noteAll' : 'all')}>
                    <FolderOpen />
                    <span className="truncate">{caption(s)}</span>
                    {s.id === station.id && <Check />}
                  </button>
                ))}
                <button onClick={() => openImport()}>
                  <Plus />
                  Nhập ảnh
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
        <div className="tools-strip">
          <div className="work-modes" role="group" aria-label="Không gian làm việc">
            <button aria-pressed={folderView} onClick={() => load(station.id, 'folders')}>
              <FolderIcon />
              Kho hồ sơ
            </button>
            <button aria-pressed={inbox} onClick={() => filter('inbox')}>
              <CloudUpload /> Drive
            </button>
            <button
              aria-pressed={!folderView && !noteMode && !inbox && !albums}
              onClick={() => filter('all')}
            >
              <Images />
              Hồ sơ
            </button>
            <button aria-pressed={noteMode} onClick={() => filter('noteAll')}>
              <NotebookText />
              Note
            </button>
          </div>
          {!folderView && !noteMode && !inbox && !albums && (
            <div className="menu-wrap" data-menu>
              <button
                className="learning-info"
                aria-label={'Đã học từ ' + library.trainingCount + ' ảnh'}
                aria-expanded={popup === 'learn'}
                onClick={() => togglePopup('learn')}
              >
                <GraduationCap />
                <span>{library.trainingCount ? 'Đã học từ ' : 'Mẫu đã học · '}</span>
                {library.trainingCount}
                {library.trainingCount > 0 && <span> ảnh</span>}
              </button>
              {popup === 'learn' && (
                <div className="popover learning-pop">
                  <strong>Học từ mẫu đã xác nhận</strong>
                  <p>
                    Duyệt nhãn chỉ cập nhật hồ sơ. Để dạy AI, mở menu thư mục, chọn Thêm mẫu huấn luyện rồi
                    xác nhận các nhãn muốn dùng. Bỏ duyệt ảnh sẽ gỡ mẫu.
                  </p>
                  <p>
                    Ảnh minh họa và biên bản không dùng để học. {library.quarantined} mẫu cũ thiếu xác nhận
                    huấn luyện đã được cách ly.
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
        <main>
          {folderView ? (
            <Desk
              stations={stations}
              open={load}
              importFiles={(id) => openImport([], id)}
              albums={() => filter('albums')}
            />
          ) : inbox ? (
            <Inbox
              stations={stations}
              open={(id) => void load(id)}
              refresh={() => void load(station.id, 'inbox', true)}
            />
          ) : albums ? (
            <Folders
              stations={stations}
              current={station.id}
              onOpen={load}
              onImport={(id) => openImport([], id)}
              onRefresh={() => void load(station.id, 'albums')}
            />
          ) : (
            <>
              {!noteMode && !station.demo && (
                <CasePanel
                  key={station.id}
                  lib={library}
                  preview={group === 'prepare'}
                  prepare={() => filter('prepare')}
                  reload={() => void load(station.id, group, true)}
                />
              )}
              {reviewMode && (
                <p className="desk-notice">
                  {preparing
                    ? 'Đang tính gợi ý từ ảnh gốc…'
                    : group === 'training'
                      ? 'Mở từng ảnh đã duyệt, chọn nhãn và xác nhận mẫu huấn luyện. AI chỉ học sau khi bạn xác nhận riêng.'
                      : 'Ảnh chờ duyệt và chưa có góc được xếp trước. Duyệt hồ sơ không làm thay đổi mẫu huấn luyện.'}
                </p>
              )}
              {library.undo && (
                <button className="btn small undo" onClick={undo}>
                  Hoàn tác lô {library.undo.action === 'labels' ? 'đổi hạng mục' : 'ghi chú'}
                </button>
              )}
              <div className="heading">
                <h1>
                  {groupTitle}
                  <span aria-live="polite">
                    {query.trim() || status ? shown + '/' + total + (noteView ? ' note' : ' ảnh') : shown}
                  </span>
                </h1>
                {noteView ? (
                  <a className="btn" href={'/api/stations/' + station.id + '/notes.csv'} download>
                    <Download />
                    Xuất CSV
                  </a>
                ) : (
                  <button className="btn" disabled={!exporting.length} onClick={() => batch('export')}>
                    <Download />
                    Xuất ảnh
                  </button>
                )}
              </div>
              {noteMode && (
                <div className="note-views" role="group" aria-label="Bộ sưu tập note">
                  {(['noteAll', 'with', 'without', 'notes'] as const).map((g, i) => (
                    <button key={g} aria-pressed={g === group} onClick={() => filter(g)}>
                      {groupNames[g]}{' '}
                      <span>{[photos.length, withNote, photos.length - withNote, notes.length][i]}</span>
                    </button>
                  ))}
                </div>
              )}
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
              {indexing && (
                <p role="status" className="guide-line">
                  Đang tìm thêm nội dung chữ trên ảnh…
                </p>
              )}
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
                              if (!confirm('Gỡ lớp này khỏi kho lưu trữ?')) return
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
                        {n.layer && (
                          <img
                            className="note-glyphs"
                            alt="Lớp chữ gốc"
                            src={'/api/notes/' + n.id + '/layer'}
                            loading="lazy"
                          />
                        )}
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
                      <article
                        key={photo.id}
                        data-photo={photo.id}
                        className={'card' + (isSelected ? ' checked' : '')}
                      >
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
                          {noteMode ? (
                            <span className="category">
                              <StickyNote />
                              {photo.annotation
                                ? 'Lớp Elecare'
                                : photo.hasNote
                                  ? 'Chữ trên ảnh'
                                  : 'Không có note'}
                            </span>
                          ) : (
                            <TagLine photo={photo} />
                          )}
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
                              <button onClick={() => openPhoto(photo, 'classify')}>
                                <Tag />
                                Duyệt nhãn
                              </button>
                              <button onClick={() => openPhoto(photo, 'extract')}>
                                <ScanText />
                                Lấy note
                              </button>
                              <button onClick={() => batch('erase', photo)}>
                                <Eraser />
                                Gỡ lớp
                              </button>
                              <button onClick={() => batch('stamp', photo)}>
                                <ImagePlus />
                                Ghi chú
                              </button>
                              {!station.demo && (
                                <button onClick={() => batch('move', photo)}>
                                  <FolderInput />
                                  Chuyển thư mục
                                </button>
                              )}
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
            </>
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
          <div className="selection-tools">
            {noteMode ? (
              <>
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
                  Gỡ lớp
                </button>
                <button onClick={() => batch('stamp')}>
                  <ImagePlus />
                  Ghi chú
                </button>
              </>
            ) : (
              <>
                <button onClick={() => batch('labels')}>
                  <Tag /> Đổi hạng mục
                </button>
                <button
                  onClick={() => {
                    filter('noteAll')
                    setSelection(selected.map((p) => p.id))
                  }}
                >
                  <NotebookText />
                  Mở Note
                </button>
              </>
            )}
          </div>
          <i />
          {!station.demo && (
            <button onClick={() => batch('move')} title="Chuyển thư mục" aria-label="Chuyển thư mục">
              <FolderInput />
            </button>
          )}
          <button onClick={() => batch('export')} aria-label="Xuất ảnh đã chọn" title="Xuất ảnh đã chọn">
            <Download />
          </button>
          <button onClick={() => batch('more')} aria-label="Thao tác khác" title="Thao tác khác">
            <Ellipsis />
          </button>
        </div>
      )}
      {dialog === 'more' && (
        <Modal title={'Đã chọn ' + selected.length + ' ảnh'} close={close}>
          <button className="btn danger" onClick={() => batch('remove')}>
            <Trash2 /> Xóa ảnh đã chọn
          </button>
        </Modal>
      )}
      {edited && editing && (
        <Editor
          key={editing.id}
          photo={editing}
          trainable={group === 'training' && !station.demo ? library.trainable : undefined}
          cabinets={library.profile?.cabinets ?? 0}
          onLayer={(remove) => {
            setEdited(undefined)
            batch(remove ? 'erase' : 'stamp', editing)
          }}
          initialTab={edited.tab}
          categories={categories}
          notes={notes}
          onClose={closeEditor}
          onTabChange={(tab) => setEdited((prev) => prev && { ...prev, tab })}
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
      {dialog === 'move' && (
        <MoveDialog
          stations={stations}
          current={station.id}
          photos={selected}
          onClose={close}
          onMoved={(id) => {
            close()
            void load(id)
            notify('Đã chuyển ' + selected.length + ' ảnh và note kèm theo.')
          }}
        />
      )}
      {dialog === 'import' && (
        <Import
          stations={stations}
          station={stations.find((s) => s.id === importFolder) ?? station}
          initial={initial}
          onClose={close}
          onDone={(id, notice) => {
            close()
            void load(id, noteMode ? 'noteAll' : 'all')
            notify(notice)
          }}
        />
      )}
      {(dialog === 'erase' || dialog === 'stamp' || dialog === 'labels') && selected.length > 0 && (
        <Batch
          key={dialog}
          action={dialog}
          lib={library}
          photos={selected}
          onClose={close}
          onDone={(feedback) => {
            close()
            void load(station.id, group, true)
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
            Chọn ảnh trong Note để đọc chữ gốc hoặc thêm lớp ghi chú Elecare. Xem trước rồi áp dụng. Gỡ lớp
            chỉ tác động lên ghi chú đã thêm.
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
        <Modal title={'Xuất ' + exportCount + ' ảnh'} close={close}>
          <p>
            Tệp ZIP chia ảnh theo hạng mục VOMS, kèm hai bảng CSV phân loại và note. Ảnh có nhiều nhãn sẽ xuất
            hiện trong từng thư mục tương ứng.
          </p>
          <p>
            Ghi chú trong phan-loai.csv theo bản ảnh được xuất. Ghi chú chưa trích xuất sẽ để trống. Tệp
            ghi-chu.csv liệt kê các note đã lưu trong kho của ảnh nguồn.
          </p>
          {station.demo && <p>Đây là ảnh minh họa do AI tạo, dùng để thử ứng dụng.</p>}
          {!!pendingCount && (
            <p role="status" className="review-notice">
              {pendingCount}/{exporting.length} ảnh đang chờ duyệt.
              {approvedOnly ? ' Các ảnh này sẽ được bỏ qua.' : ' Tệp ZIP sẽ gồm cả ảnh chờ duyệt.'}
            </p>
          )}
          <fieldset disabled={working}>
            <label className="radio">
              <input
                type="checkbox"
                checked={approvedOnly}
                onChange={(e) => setApprovedOnly(e.target.checked)}
              />
              Chỉ xuất ảnh đã duyệt ({exporting.length - pendingCount})
            </label>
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
            <button className="btn primary" disabled={working || !exportCount} onClick={download}>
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
