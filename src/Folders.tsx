import { useState } from 'react'
import type { ReactNode } from 'react'
import {
  ChevronRight,
  Ellipsis,
  GraduationCap,
  Folder,
  FolderOpen,
  FolderPlus,
  ImagePlus,
  LoaderCircle,
  Pencil,
  Search,
  X,
} from 'lucide-react'
import { api, message } from './api'
import type { Station, Photo } from './api'
import { searchKey, matchesQuery } from './search'
import { Sheet, caption } from './Workspace'
import './folders.css'

// A period belongs to a folder, not to the code. Leave ambiguous names ungrouped.
function stationCode(name: string) {
  const matches = [
    ...name.toUpperCase().matchAll(/(?<![A-Z0-9])B[.\s_-]*([A-Z]{2,5})[.\s_-]*(\d{4,7})(?![A-Z0-9])/g),
  ]
  if (matches.length === 1) return 'B.' + matches[0][1] + matches[0][2]
  // Short forms used in older libraries, e.g. 00001 T11 and 00001 T12.
  const short = name.toUpperCase().match(/^(HCM)?(\d{5,7})(?!\d)/)
  return short ? (short[1] ? 'B.HCM' : '') + short[2] : undefined
}

function folderGroups(stations: Station[], query: string) {
  const groups = new Map<string, Station[]>()
  const key = searchKey(query)
  for (const station of stations) {
    if (!matchesQuery(key, station.name)) continue
    const code = stationCode(station.name) ?? station.id
    const existing = groups.get(code)
    if (existing) existing.push(station)
    else groups.set(code, [station])
  }
  return [...groups]
}

type FormProps = {
  title: string
  action: string
  children: ReactNode
  ready: boolean
  submit: () => Promise<void>
  onClose: () => void
}

function FolderForm({ title, action, children, ready, submit, onClose }: FormProps) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function save() {
    if (!ready || busy) return
    setBusy(true)
    setError('')
    try {
      await submit()
    } catch (err) {
      setError(message(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <dialog
      className="modal folder-dialog"
      aria-label={title}
      ref={(el) => {
        if (el && !el.open) el.showModal()
      }}
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onClose()
      }}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void save()
        }}
        onChange={() => setError('')}
      >
        <header>
          <h2>{title}</h2>
          <button type="button" className="icon-btn" aria-label="Đóng" disabled={busy} onClick={onClose}>
            <X />
          </button>
        </header>
        <fieldset disabled={busy}>{children}</fieldset>
        {error && (
          <div className="issues" role="alert">
            <p>{error}</p>
          </div>
        )}
        <footer>
          <button type="button" className="btn" onClick={onClose} disabled={busy}>
            Hủy
          </button>
          <button type="submit" className="btn primary" disabled={!ready || busy}>
            {busy && <LoaderCircle className="spin" />}
            {action}
          </button>
        </footer>
      </form>
    </dialog>
  )
}

function FolderName({ value, change }: { value: string; change: (name: string) => void }) {
  return (
    <label>
      Mã trạm và kỳ bảo dưỡng (nếu có)
      <input
        autoFocus
        value={value}
        maxLength={80}
        onChange={(e) => change(e.target.value)}
        placeholder="Ví dụ B.HCM00001 · T12"
      />
    </label>
  )
}

type FolderProps = {
  stations: Station[]
  current: string
  onOpen: (id: string, group?: string) => void
  onImport: (id: string) => void
  onRefresh: () => void
}

export function Folders({ stations, current, onOpen, onImport, onRefresh }: FolderProps) {
  const [query, setQuery] = useState('')
  const [editing, setEditing] = useState<Station | 'new'>()
  const [name, setName] = useState('')
  const [menu, setMenu] = useState<Station>()
  const groups = folderGroups(stations, query)

  async function saveName() {
    if (!editing) return
    if (editing === 'new') {
      const created = await api<Station>('/stations', { name: name.trim() })
      setEditing(undefined)
      onOpen(created.id)
    } else {
      await api('/stations/' + editing.id + '/rename', { name: name.trim() })
      setEditing(undefined)
      setQuery('')
      onRefresh()
    }
  }

  return (
    <section className="folders">
      <div className="heading">
        <h1>
          Thư mục trạm{' '}
          <span>
            {query.trim() && groups.reduce((count, [, members]) => count + members.length, 0) + '/'}
            {stations.length}
          </span>
        </h1>
        <button
          className="btn primary"
          onClick={() => {
            setName('')
            setEditing('new')
          }}
        >
          <FolderPlus /> Tạo thư mục
        </button>
      </div>
      <div className="toolbar">
        <label className="search">
          <Search />
          <input
            placeholder="Tìm mã trạm, tên thư mục hoặc kỳ…"
            aria-label="Tìm thư mục trạm"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          {query && (
            <button onClick={() => setQuery('')} aria-label="Xóa từ khóa">
              <X />
            </button>
          )}
        </label>
      </div>
      {!groups.length && (
        <div className="empty">
          <FolderOpen />
          <h2>{query ? 'Không tìm thấy thư mục phù hợp' : 'Chưa có thư mục trạm'}</h2>
          {query && (
            <button className="btn" onClick={() => setQuery('')}>
              Xem tất cả thư mục
            </button>
          )}
        </div>
      )}
      <div className="folder-list">
        {groups.map(([key, members]) => (
          <section className="folder-group" key={key}>
            {members.length > 1 && (
              <h2>
                <Folder /> {key}
                <span>{members.length} thư mục</span>
              </h2>
            )}
            {members.map((s) => (
              <article
                className="folder-row"
                key={s.id}
                onContextMenu={(e) => {
                  if (!s.demo) {
                    e.preventDefault()
                    setMenu(s)
                  }
                }}
              >
                <button
                  className="folder-open"
                  onClick={() => onOpen(s.id)}
                  aria-label={'Mở ' + s.name}
                  aria-current={s.id === current}
                  title={s.name}
                >
                  <span className="folder-thumb">
                    {s.cover ? <img src={s.cover} alt="" loading="lazy" /> : <Folder />}
                  </span>
                  <span className="folder-label">
                    <strong>{s.name}</strong>
                    {s.id === current && <small>Đang mở</small>}
                  </span>
                  <span className="folder-counts">
                    <span>{s.count ?? 0} ảnh</span>
                    <span>{s.approvedCount ?? 0} đã duyệt</span>
                  </span>
                </button>
                {!s.demo && (
                  <>
                    <button
                      className="icon-btn"
                      aria-label={'Menu ' + caption(s)}
                      title="Thao tác thư mục"
                      onClick={() => setMenu(s)}
                    >
                      <Ellipsis />
                    </button>
                    <button
                      className="btn small folder-import"
                      onClick={() => onImport(s.id)}
                      aria-label={'Thêm ảnh vào ' + s.name}
                      title="Thêm ảnh"
                    >
                      <ImagePlus /> <span>Thêm ảnh</span>
                    </button>
                  </>
                )}
                <button
                  className="icon-btn folder-enter"
                  aria-label={'Mở thư mục ' + s.name}
                  title="Mở thư mục"
                  onClick={() => onOpen(s.id)}
                >
                  <ChevronRight />
                </button>
              </article>
            ))}
          </section>
        ))}
      </div>
      {menu && (
        <Sheet title={caption(menu)} close={() => setMenu(undefined)}>
          <div className="desk-menu">
            <button className="btn" onClick={() => onOpen(menu.id, 'training')}>
              <GraduationCap /> Thêm mẫu huấn luyện
            </button>
            <button
              className="btn"
              onClick={() => {
                setName(menu.name)
                setEditing(menu)
                setMenu(undefined)
              }}
            >
              <Pencil /> Đổi tên thư mục
            </button>
          </div>
        </Sheet>
      )}
      {editing && (
        <FolderForm
          title={editing === 'new' ? 'Tạo thư mục trạm' : 'Đổi tên thư mục'}
          action={editing === 'new' ? 'Tạo thư mục' : 'Lưu tên'}
          ready={!!name.trim() && (editing === 'new' || name.trim() !== editing.name)}
          submit={saveName}
          onClose={() => setEditing(undefined)}
        >
          <FolderName value={name} change={setName} />
        </FolderForm>
      )}
    </section>
  )
}

type MoveProps = {
  stations: Station[]
  current: string
  photos: Photo[]
  onClose: () => void
  onMoved: (id: string) => void
}

export function MoveDialog({ stations, current, photos, onClose, onMoved }: MoveProps) {
  const [targets, setTargets] = useState(() => stations.filter((s) => !s.demo && s.id !== current))
  const [target, setTarget] = useState(targets.length ? '' : 'new')
  const [name, setName] = useState('')
  const source = stations.find((s) => s.id === current)
  const ready = target === 'new' ? !!name.trim() : !!target

  async function move() {
    let id = target
    if (id === 'new') {
      const created = await api<Station>('/stations', { name: name.trim() })
      // Preserve the new destination for retries if the subsequent move fails.
      setTargets((prev) => [created, ...prev])
      id = created.id
      setTarget(id)
    }
    await api('/stations/' + current + '/move', {
      target: id,
      versions: Object.fromEntries(photos.map((photo) => [photo.id, photo.version])),
    })
    onMoved(id)
  }

  return (
    <FolderForm
      title={'Chuyển ' + photos.length + ' ảnh'}
      action="Chuyển ảnh"
      ready={ready && photos.length > 0 && !source?.demo}
      submit={move}
      onClose={onClose}
    >
      <p>
        Chuyển ảnh và các note gắn với ảnh từ <strong>{source?.name}</strong> sang thư mục khác.
      </p>
      <label>
        Thư mục đích
        <select value={target} onChange={(event) => setTarget(event.target.value)}>
          <option value="" disabled>
            Chọn thư mục trạm
          </option>
          <option value="new">Tạo thư mục trạm mới</option>
          {targets.map((s) => (
            <option value={s.id} key={s.id}>
              {caption(s)}
            </option>
          ))}
        </select>
      </label>
      {target === 'new' && <FolderName value={name} change={setName} />}
      <p>
        Kiểm tra mã trạm và kỳ bảo dưỡng. Nếu có ảnh trùng ở thư mục đích, ứng dụng sẽ dừng để bạn kiểm tra.
      </p>
    </FolderForm>
  )
}
