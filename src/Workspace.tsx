import { useState } from 'react'
import type { PropsWithChildren } from 'react'
import {
  ArrowRight,
  CalendarDays,
  ChevronRight,
  Ellipsis,
  FileText,
  Folder,
  GraduationCap,
  Pencil,
  Plus,
  Search,
  X,
} from 'lucide-react'
import { api, message } from './api'
import type { Category, DocumentFile, Library, Photo, Profile, Station } from './api'
import { searchKey, matchesQuery } from './search'
import './workspace.css'

export function Sheet({
  title,
  close,
  children,
  wide = false,
}: PropsWithChildren<{ title: string; close: () => void; wide?: boolean }>) {
  return (
    <dialog
      className={'modal desk-sheet' + (wide ? ' desk-wide' : '')}
      ref={(el) => {
        if (el && !el.open) el.showModal()
      }}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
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

function month(value: string) {
  return value.slice(5) + '/' + value.slice(0, 4)
}
export function period(p: Profile) {
  return month(p.first) + (p.first === p.last ? '' : ' – ' + month(p.last))
}
export function caption(s: Station) {
  const p = s.profile
  return p ? p.code + ' · ' + period(p) + ' · Lần ' + p.visit : s.name
}

function EditProfile({
  station,
  close,
  done,
}: {
  station?: Station
  close: () => void
  done: (id: string) => void
}) {
  const prior = station?.profile
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState(false)
  const [form, setForm] = useState<Omit<Profile, 'station'>>(() => {
    if (prior) {
      const { station: _, ...fields } = prior
      return fields
    }
    const match = station?.name.match(/^([A-Z][A-Z0-9.-]*\d)_(\d{4}-\d\d)_(\d{4}-\d\d)(?:_L(\d+))?$/i)
    return {
      code: match?.[1].toUpperCase() ?? '',
      kind: 'BSS',
      first: match?.[2] ?? '',
      last: match?.[3] ?? '',
      visit: Number(match?.[4] ?? 1),
      service: null,
      ticket: '',
      cabinets: null,
      bbkk: true,
      excluded: {},
      version: 0,
    }
  })
  async function save() {
    if (!prior && !preview) {
      setPreview(true)
      return
    }
    setBusy(true)
    try {
      const excluded = Object.fromEntries(
        Object.entries(form.excluded).filter(([key]) => Number(key.split('/')[0]) <= (form.cabinets ?? 0)),
      )
      const result = await api<Profile>('/dossiers/' + (station?.id ?? 'new'), { ...form, excluded })
      done(result.station)
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <Sheet
      title={prior ? 'Thông tin lần bảo dưỡng' : station ? 'Xác nhận hồ sơ cũ' : 'Tạo hồ sơ'}
      close={close}
    >
      {station && (
        <p>
          {station.name} · {station.count} ảnh · {station.documents?.length ?? 0} PDF
        </p>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void save()
        }}
        onChange={() => setPreview(false)}
      >
        <fieldset className="desk-form" disabled={busy}>
          <label>
            Loại trạm
            <select
              disabled={!!prior}
              value={form.kind}
              onChange={(e) => setForm({ ...form, kind: e.target.value as Profile['kind'] })}
            >
              <option value="BSS">BSS</option>
              <option value="EV">Trạm sạc</option>
            </select>
          </label>
          <label>
            Mã trạm đầy đủ
            <input
              disabled={!!prior}
              required
              value={form.code}
              placeholder="B.HCM00001"
              maxLength={36}
              onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase().trim() })}
            />
          </label>
          <label>
            Từ tháng
            <input
              disabled={!!prior}
              required
              type="month"
              value={form.first}
              onChange={(e) => setForm({ ...form, first: e.target.value })}
            />
          </label>
          <label>
            Đến tháng
            <input
              disabled={!!prior}
              required
              type="month"
              min={form.first}
              value={form.last}
              onChange={(e) => setForm({ ...form, last: e.target.value })}
            />
          </label>
          <label>
            Lần bảo dưỡng
            <input
              disabled={!!prior}
              type="number"
              min={1}
              max={999}
              required
              value={form.visit || ''}
              onChange={(e) => setForm({ ...form, visit: Number(e.target.value) })}
            />
          </label>
          <label>
            Ngày bảo dưỡng
            <input
              type="date"
              value={form.service || ''}
              onChange={(e) => setForm({ ...form, service: e.target.value || null })}
            />
          </label>
          <label>
            Số tủ đã xác nhận
            <input
              placeholder="Theo BBKK / nhập tay"
              type="number"
              min={1}
              max={100}
              value={form.cabinets ?? ''}
              onChange={(e) => setForm({ ...form, cabinets: e.target.value ? Number(e.target.value) : null })}
            />
          </label>
          <label>
            Mã phiếu đã xác nhận
            <input
              value={form.ticket}
              maxLength={100}
              onChange={(e) => setForm({ ...form, ticket: e.target.value })}
            />
          </label>
          <label>
            Yêu cầu BBKK
            <select
              value={form.bbkk ? 'yes' : 'no'}
              onChange={(e) => setForm({ ...form, bbkk: e.target.value === 'yes' })}
            >
              <option value="yes">Cần BBKK</option>
              <option value="no">Không áp dụng</option>
            </select>
          </label>
        </fieldset>
        {preview && (
          <p className="desk-notice">
            Kiểm tra trước khi lưu · {form.kind} · {form.code} · {month(form.first)} – {month(form.last)} ·
            Lần {form.visit}. {station && 'Ảnh và tệp cũ giữ nguyên vị trí.'}
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <footer>
          <button type="button" className="btn" onClick={close}>
            Hủy
          </button>
          <button disabled={busy} className="btn primary">
            {prior ? 'Lưu hồ sơ' : preview ? 'Xác nhận và lưu' : 'Xem trước'}
          </button>
        </footer>
      </form>
    </Sheet>
  )
}

export function docState(docs: DocumentFile[], kind: 'BBBD' | 'BBKK', p?: Profile | null) {
  const rows = docs.filter((d) => d.kind === kind)
  if (rows.some((d) => d.approved)) return 'Đã duyệt'
  if (rows.length) return 'Chờ duyệt'
  if (kind === 'BBKK' && p && !p.bbkk) return 'Không áp dụng'
  if (docs.some((d) => !d.kind && d.name.toUpperCase().includes(kind))) return 'Cần xác nhận'
  return 'Chưa có'
}

type DeskProps = {
  stations: Station[]
  open: (id: string, group?: string) => void
  importFiles: (id: string) => void
  albums: () => void
}
export function Desk({ stations, open, importFiles, albums }: DeskProps) {
  const [query, setQuery] = useState('')
  const [kind, setKind] = useState('')
  const [focus, setFocus] = useState('')
  const [edit, setEdit] = useState<Station | 'new'>()
  const [menu, setMenu] = useState<Station>()
  const now = new Date()
  const today = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0')
  const pending = stations.filter((s) => !s.profile && !s.demo)
  const groups = new Map<string, Station[]>()
  for (const s of stations) {
    const p = s.profile
    const key = p ? p.first + ' / ' + p.last : s.demo ? 'demo' : 'legacy'
    if (kind && p?.kind !== kind) continue
    if (focus && key !== focus) continue
    if (!matchesQuery(searchKey(query), s.name, p?.code ?? '', p?.ticket ?? '')) continue
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(s)
  }
  function rank(key: string) {
    if (key === 'demo') return 3
    if (key === 'legacy') return 2
    return key.slice(0, 7) <= today && key.slice(-7) >= today ? 0 : 1
  }
  const periods = [
    ...new Set(stations.flatMap((s) => (s.profile ? [s.profile.first + ' / ' + s.profile.last] : []))),
  ]
    .sort()
    .reverse()
  return (
    <section className="desk">
      <div className="desk-heading">
        <div>
          <h1>Kho hồ sơ</h1>
          <p>
            {stations.filter((s) => s.profile).length} lần bảo dưỡng · {pending.length} thư mục cần xác nhận
          </p>
        </div>
        <button className="btn primary" onClick={() => setEdit('new')}>
          <Plus /> Tạo hồ sơ
        </button>
      </div>
      <div className="desk-filters">
        <label className="search">
          <Search />
          <input
            aria-label="Tìm hồ sơ"
            placeholder="Tìm mã trạm, mã phiếu…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        <select aria-label="Lọc kỳ" value={focus} onChange={(e) => setFocus(e.target.value)}>
          <option value="">Tất cả kỳ</option>
          {periods.map((k) => (
            <option key={k} value={k}>
              {month(k.slice(0, 7))} – {month(k.slice(-7))}
            </option>
          ))}
          <option value="legacy">Cần xác nhận</option>
        </select>
        <select aria-label="Lọc loại trạm" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">Tất cả loại trạm</option>
          <option value="BSS">BSS</option>
          <option value="EV">Trạm sạc</option>
        </select>
        <button className="btn" onClick={albums}>
          <Folder /> Thư mục cũ
        </button>
      </div>
      {!groups.size && <p className="desk-notice">Không tìm thấy hồ sơ khớp bộ lọc.</p>}
      {[...groups]
        .sort(([a], [b]) => rank(a) - rank(b) || b.localeCompare(a))
        .map(([key, rows]) => {
          const profile = rows[0].profile
          return (
            <section className="desk-period" key={key}>
              <h2>
                <CalendarDays />
                {profile
                  ? period(profile)
                  : key === 'demo'
                    ? 'Thực hành'
                    : 'Cần xác nhận kỳ và lần bảo dưỡng'}
                {rank(key) === 0 && <em>Kỳ hiện tại</em>}
              </h2>
              {rows
                .sort(
                  (a, b) =>
                    (a.profile?.code ?? a.name).localeCompare(b.profile?.code ?? b.name) ||
                    (a.profile?.visit ?? 0) - (b.profile?.visit ?? 0),
                )
                .map((s, i) => {
                  const p = s.profile
                  return (
                    <article
                      key={s.id}
                      onContextMenu={(e) => {
                        e.preventDefault()
                        setMenu(s)
                      }}
                    >
                      {p && p.code !== rows[i - 1]?.profile?.code && (
                        <h3>
                          {p.code} <small>{p.kind === 'EV' ? 'Trạm sạc' : 'BSS'}</small>
                        </h3>
                      )}
                      <div className="desk-row">
                        <button
                          className="desk-open"
                          onClick={() => open(s.id)}
                          aria-label={'Mở ' + caption(s)}
                        >
                          {s.cover ? <img loading="lazy" src={s.cover} alt="" /> : <Folder />}
                          <span>
                            <strong>
                              {p ? 'Lần ' + p.visit + (p.service ? ' · ' + p.service : '') : s.name}
                            </strong>
                            <small>
                              {s.count} ảnh · {(s.count ?? 0) - (s.approvedCount ?? 0)} chờ duyệt ·{' '}
                              {s.documents?.length ?? 0} PDF
                              {s.missingCount ? ' · Thiếu ' + s.missingCount + ' góc' : ''}
                            </small>
                          </span>
                          {p && (
                            <span className="desk-doc-state">
                              {(['BBBD', 'BBKK'] as const).map((k) => (
                                <small key={k}>
                                  {k} · {docState(s.documents ?? [], k, p)}
                                </small>
                              ))}
                            </span>
                          )}
                          <ChevronRight />
                        </button>
                        {!p && !s.demo && (
                          <button className="btn small" onClick={() => setEdit(s)}>
                            Gán kỳ
                          </button>
                        )}
                        <button
                          className="icon-btn"
                          aria-label={'Menu ' + caption(s)}
                          onClick={() => setMenu(s)}
                        >
                          <Ellipsis />
                        </button>
                      </div>
                    </article>
                  )
                })}
            </section>
          )
        })}
      {edit && (
        <EditProfile
          station={edit === 'new' ? undefined : edit}
          close={() => setEdit(undefined)}
          done={(id) => {
            setEdit(undefined)
            open(id)
          }}
        />
      )}
      {menu && (
        <Sheet title={caption(menu)} close={() => setMenu(undefined)}>
          <div className="desk-menu">
            <button className="btn" onClick={() => open(menu.id)}>
              <Folder /> Mở hồ sơ
            </button>
            {!menu.demo && (
              <>
                <button
                  className="btn"
                  onClick={() => {
                    setEdit(menu)
                    setMenu(undefined)
                  }}
                >
                  <Pencil /> {menu.profile ? 'Thông tin hồ sơ' : 'Gán kỳ và lần bảo dưỡng'}
                </button>
                <button
                  className="btn"
                  onClick={() => {
                    importFiles(menu.id)
                    setMenu(undefined)
                  }}
                >
                  <Plus /> Nhập ảnh và PDF
                </button>
                <button className="btn" onClick={() => open(menu.id, 'training')}>
                  <GraduationCap /> Thêm mẫu huấn luyện
                </button>
              </>
            )}
          </div>
        </Sheet>
      )}
    </section>
  )
}

type Row = {
  key: string
  label: string
  unit: number
  state: 'absent' | 'required' | 'unknown'
  approved: number
  pending: number
}
export function checklist(p: Profile, categories: Category[], photos: Photo[]): Row[] {
  const rows: Row[] = []
  for (const cat of categories)
    for (const angle of cat.angles) {
      const each = ['08', '10'].includes(cat.id) || angle.id === '13A'
      for (let unit = each ? 1 : 0; unit <= (each ? (p.cabinets ?? 0) : 0); unit++) {
        const key = unit + '/' + angle.id
        const evidence = photos.filter(
          (pic) => pic.angles.includes(angle.id) && (!unit || pic.cabinet === unit),
        )
        const approved = evidence.filter((pic) => pic.approved).length
        rows.push({
          key,
          unit,
          label: angle.id + ' · ' + angle.name,
          state: p.excluded[key] ?? 'unknown',
          approved,
          pending: evidence.length - approved,
        })
      }
    }
  return rows
}
function state(row: Row) {
  if (row.state === 'absent') return 'Không có tại trạm'
  if (row.state === 'unknown') return 'Chưa xác nhận'
  return row.approved ? 'Đủ minh chứng' : row.pending ? 'Chờ kiểm tra' : 'Thiếu ảnh'
}

export function CasePanel({
  lib,
  reload,
  prepare,
  preview,
}: {
  lib: Library
  reload: () => void
  prepare: () => void
  preview: boolean
}) {
  const [editing, setEditing] = useState(false)
  const [doc, setDoc] = useState<DocumentFile>()
  const [kind, setKind] = useState('')
  const [error, setError] = useState('')
  const [unit, setUnit] = useState(0)
  const [saving, setSaving] = useState(false)
  const p = lib.profile
  const rows = p ? checklist(p, lib.categories, lib.photos) : []
  const groups = Array.from({ length: (p?.cabinets ?? 0) + 1 }, (_, i) => i)
  const missing = rows.filter((r) => state(r) === 'Thiếu ảnh')
  const open = rows.filter((r) => r.state !== 'absent' && (!r.approved || r.state === 'unknown'))
  const station = lib.stations.find((s) => s.id === lib.station.id)!
  async function update(path: string, body: unknown) {
    setSaving(true)
    setError('')
    try {
      await api(path, body)
      setDoc(undefined)
      reload()
    } catch (e) {
      setError(message(e))
    } finally {
      setSaving(false)
    }
  }
  function setExclusions(excluded: Profile['excluded']) {
    if (!p) return
    const { station, ...fields } = p
    void update('/dossiers/' + station, { ...fields, excluded })
  }
  return (
    <section className="case-panel">
      <div className="desk-heading">
        <div>
          <h2>{caption(station)}</h2>
          <p>
            {p
              ? (p.cabinets ? p.cabinets + ' tủ xác nhận' : 'Chưa xác nhận số tủ') +
                ' · ' +
                (p.service || 'Chưa có ngày bảo dưỡng') +
                ' · ' +
                (p.ticket ? 'Phiếu ' + p.ticket : 'Chưa xác nhận mã phiếu')
              : 'Cần xác nhận kỳ và lần bảo dưỡng'}
          </p>
        </div>
        <div className="case-actions">
          <button className="btn" onClick={() => setEditing(true)}>
            <Pencil /> {p ? 'Hồ sơ' : 'Gán kỳ'}
          </button>
          {!preview && (
            <button className="btn primary" onClick={prepare}>
              Chuẩn bị gửi <ArrowRight />
            </button>
          )}
        </div>
      </div>
      {error && !doc && <p role="alert">{error}</p>}
      <div className="case-docs">
        {(['BBBD', 'BBKK'] as const).map((k) => (
          <strong key={k}>
            {k} · {docState(lib.documents, k, p)}
          </strong>
        ))}
        {lib.documents.map((d) => (
          <button
            className="btn small"
            key={d.id}
            onClick={() => {
              setDoc(d)
              setError('')
              setKind(d.kind ?? d.name.toUpperCase().match(/BBBD|BBKK/)?.[0] ?? '')
            }}
          >
            <FileText />
            {d.name} · {d.approved ? 'Đã duyệt' : d.kind ? 'Chờ duyệt' : 'Cần xác nhận'}
          </button>
        ))}
      </div>
      {p && (
        <details className="desk-check">
          <summary>
            Kiểm tra góc chụp · {missing.length} thiếu ảnh · {open.length} cần xem
          </summary>
          <p>Góc theo danh mục V03. Xác nhận thiết bị của từng tủ trước khi đánh giá minh chứng.</p>
          <div className="desk-units">
            {groups.map((n) => (
              <button className="btn small" key={n} aria-pressed={n === unit} onClick={() => setUnit(n)}>
                {n ? 'Tủ ' + n : 'Toàn trạm'} · {open.filter((r) => r.unit === n).length}
              </button>
            ))}
          </div>
          <button
            className="btn small"
            disabled={saving}
            onClick={() => {
              if (confirm('Xác nhận có thiết bị ở tất cả góc chưa xác nhận trong nhóm đang xem?')) {
                const next = { ...p.excluded }
                rows
                  .filter((r) => r.unit === unit && r.state === 'unknown')
                  .forEach((r) => (next[r.key] = 'required'))
                setExclusions(next)
              }
            }}
          >
            Xác nhận các góc còn lại trong nhóm
          </button>
          {rows
            .filter((r) => r.unit === unit)
            .sort((a, b) => Number(!!a.approved) - Number(!!b.approved))
            .map((r) => (
              <div key={r.key} className="check-row">
                <span>{r.label}</span>
                <small className={state(r) === 'Thiếu ảnh' ? 'warn' : ''}>
                  {state(r)} · {r.approved} duyệt / {r.pending} chờ
                </small>
                <select
                  disabled={saving}
                  aria-label={'Thiết bị ' + r.key}
                  value={r.state}
                  onChange={(e) => setExclusions({ ...p.excluded, [r.key]: e.target.value as Row['state'] })}
                >
                  <option value="unknown">Chưa xác nhận</option>
                  <option value="required">Có thiết bị</option>
                  <option value="absent">Không có tại trạm</option>
                </select>
              </div>
            ))}
        </details>
      )}
      {preview && (
        <div className="desk-notice">
          <strong>
            Xem trước hồ sơ · {lib.photos.filter((p) => p.approved).length} ảnh và{' '}
            {lib.documents.filter((d) => d.approved).length} PDF đã duyệt
          </strong>
          <p>Chỉ xem trước trên máy. Chưa kết nối VOMS.</p>
          {lib.documents
            .filter((d) => d.approved)
            .map((d) => (
              <p key={d.id}>
                {d.kind} · {d.name} · {d.pages} trang
              </p>
            ))}
          {(['BBBD', 'BBKK'] as const)
            .filter(
              (k) => (k === 'BBBD' || p?.bbkk) && !lib.documents.some((d) => d.approved && d.kind === k),
            )
            .map((k) => (
              <p key={k}>{k} · Chưa có biên bản đã duyệt</p>
            ))}
          {(!p?.ticket || !p.cabinets) && <p>Cần xác nhận hồ sơ, số tủ và mã phiếu.</p>}
          {missing.map((r) => (
            <p key={r.key}>
              {r.unit ? 'Tủ ' + r.unit : 'Trạm'} · {r.label} · Thiếu ảnh
            </p>
          ))}
          {groups.map((n) => (
            <details key={n}>
              <summary>
                {n ? 'Tủ ' + n : 'Toàn trạm / chưa gán tủ'} ·{' '}
                {lib.photos.filter((q) => q.approved && (q.cabinet ?? 0) === n).length} ảnh đã duyệt
              </summary>
              {lib.photos
                .filter((q) => q.approved && (q.cabinet ?? 0) === n)
                .map((q) => (
                  <p key={q.id}>
                    {q.name} · {q.angles.join(', ') || 'Chưa có góc'}
                  </p>
                ))}
            </details>
          ))}
        </div>
      )}
      {editing && (
        <EditProfile
          station={station}
          close={() => setEditing(false)}
          done={() => {
            setEditing(false)
            setUnit(0)
            reload()
          }}
        />
      )}
      {doc && (
        <Sheet title={doc.name + ' · ' + doc.pages + ' trang'} close={() => setDoc(undefined)} wide>
          <iframe className="pdf-frame" src={'/api/documents/' + doc.id} title={doc.name} />
          <div className="case-actions">
            <a className="btn" href={'/api/documents/' + doc.id} target="_blank" rel="noreferrer">
              Mở PDF
            </a>
            <select aria-label="Loại biên bản" value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="">Cần xác nhận</option>
              <option value="BBBD">BBBD</option>
              <option value="BBKK">BBKK</option>
            </select>
            <button
              className="btn"
              disabled={saving}
              onClick={() =>
                update('/documents/' + doc.id, { kind: kind || null, approved: false, version: doc.version })
              }
            >
              {doc.approved ? 'Bỏ duyệt' : 'Lưu nháp'}
            </button>
            <button
              className="btn primary"
              disabled={saving || !kind}
              onClick={() => update('/documents/' + doc.id, { kind, approved: true, version: doc.version })}
            >
              Duyệt biên bản
            </button>
          </div>
          {error && <p role="alert">{error}</p>}
        </Sheet>
      )}
    </section>
  )
}
