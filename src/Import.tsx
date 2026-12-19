import { useEffect, useRef, useState } from 'react'
import { Archive, Check, CloudUpload, FolderOpen, LoaderCircle, X } from 'lucide-react'
import { api, message } from './api'
import type { Station } from './api'
import { caption } from './Workspace'

type Source = { name: string; read: () => Promise<Blob> }
type Props = {
  stations: Station[]
  station: Station
  initial: File[]
  onDone: (station: string, notice: string) => void
  onClose: () => void
}

const isImage = (name: string) => /\.(jpe?g|png|webp|heic|heif|pdf)$/i.test(name)

async function expand(files: File[], errors: string[]) {
  const sources: Source[] = []
  for (const file of files) {
    if (isImage(file.name)) {
      sources.push({ name: file.name, read: async () => file })
    } else if (/\.zip$/i.test(file.name)) {
      const { ZipReader, BlobReader, BlobWriter } = await import('@zip.js/zip.js')
      const reader = new ZipReader(new BlobReader(file))
      try {
        const entries = await reader.getEntries()
        for (const entry of entries) {
          if (entry.directory || !isImage(entry.filename) || /(^|\/)(__MACOSX|\._)/.test(entry.filename))
            continue
          if (entry.uncompressedSize > 32 * 1024 * 1024 || entry.encrypted) {
            errors.push(entry.filename + ' — quá 32 MB hoặc có mật khẩu')
            continue
          }
          sources.push({
            name: entry.filename.split('/').pop()!,
            read: () => entry.getData(new BlobWriter(), { checkSignature: true }),
          })
        }
      } catch {
        errors.push(file.name + ' — không đọc được ZIP')
      } finally {
        await reader.close()
      }
    } else {
      errors.push(file.name + ' — định dạng không hỗ trợ')
    }
  }
  return sources
}

export default function Import({ stations, station, initial, onDone, onClose }: Props) {
  const picker = useRef<HTMLInputElement>(null)
  const folder = useRef<HTMLInputElement>(null)
  const [target, setTarget] = useState(station.demo || initial.length ? '' : station.id)
  const [name, setName] = useState('')
  const [files, setFiles] = useState(initial)
  const [hover, setHover] = useState(false)
  const [progress, setProgress] = useState('')
  const [errors, setErrors] = useState<string[]>([])
  const [done, setDone] = useState<{ station: string; notice: string }>()
  const [preview, setPreview] = useState('')
  useEffect(() => {
    if (files.length !== 1 || !files[0].type.startsWith('image/')) {
      setPreview('')
      return
    }
    const url = URL.createObjectURL(files[0])
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [files])
  const stop = useRef(false)
  const ready = files.length > 0 && (target || name.trim())
  const busy = !!progress
  const accept = (input: FileList | null) => {
    if (!busy && input?.length) {
      setFiles(Array.from(input))
      setErrors([])
    }
  }

  useEffect(() => {
    function appendPasted(event: ClipboardEvent) {
      const images = Array.from(event.clipboardData?.files || []).filter((file) =>
        file.type.startsWith('image/'),
      )
      if (!images.length || busy || done) return
      event.preventDefault()
      setFiles((prev) => [...prev, ...images])
      setErrors([])
    }
    document.addEventListener('paste', appendPasted)
    return () => document.removeEventListener('paste', appendPasted)
  }, [busy, done])

  async function start() {
    if (!ready || busy) return
    stop.current = false
    let id = target
    const issues: string[] = []
    setErrors([])
    setProgress('Đang đọc danh sách ảnh…')
    try {
      const sources = await expand(files, issues)
      if (!sources.length) throw new Error('Không tìm thấy ảnh JPG, PNG, WebP, HEIC hoặc PDF hợp lệ.')
      if (!id) {
        id = (await api<Station>('/stations', { name })).id
        setTarget(id)
      }
      let next = 0,
        added = 0,
        duplicates = 0,
        count = 0
      const report = () => setProgress('Đang nhập ' + count + ' / ' + sources.length + ' tệp')
      report()
      async function worker() {
        while (!stop.current && next < sources.length) {
          const source = sources[next++]
          try {
            const body = new FormData()
            body.append('file', await source.read(), source.name)
            const result = await api<{ duplicate: boolean }>('/stations/' + id + '/upload', body)
            if (result.duplicate) duplicates++
            else added++
          } catch (err) {
            issues.push(source.name + ' — ' + message(err))
          }
          count++
          report()
        }
      }
      await Promise.all([worker(), worker()])
      let notice = 'Đã nhập ' + added + ' tệp'
      if (duplicates) notice += ' · Bỏ qua ' + duplicates + ' tệp trùng'
      if (stop.current) notice += ' · Đã dừng'
      if (!issues.length) onDone(id, notice)
      else setDone({ station: id, notice })
    } catch (err) {
      issues.push(message(err))
    } finally {
      setErrors(issues)
      setProgress('')
    }
  }
  function close() {
    if (busy) return
    if (done) onDone(done.station, done.notice)
    else onClose()
  }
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
      aria-labelledby="import-title"
    >
      <header>
        <h2 id="import-title">Nhập ảnh và PDF</h2>
        <button className="icon-btn" aria-label="Đóng" onClick={close} disabled={busy}>
          <X />
        </button>
      </header>
      {done ? (
        <p>{done.notice}</p>
      ) : (
        <fieldset disabled={busy}>
          {preview && (
            <>
              <img className="paste-preview" alt="Xem trước tạm" src={preview} />
              <p>Ảnh chỉ được lưu khi bạn xác nhận hồ sơ đích và nhập tệp.</p>
            </>
          )}
          <label>
            Hồ sơ đích
            <select value={target} onChange={(e) => setTarget(e.target.value)}>
              <option value="">Tạo thư mục trạm mới</option>
              {stations
                .filter((s) => !s.demo)
                .map((s) => (
                  <option value={s.id} key={s.id}>
                    {caption(s)}
                  </option>
                ))}
            </select>
          </label>
          {!target && (
            <label>
              Mã trạm và kỳ bảo dưỡng (nếu có)
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                maxLength={80}
                placeholder="Ví dụ B.HCM00001 · T12"
              />
            </label>
          )}
          <input
            hidden
            multiple
            type="file"
            accept=".jpg,.jpeg,.png,.webp,.heic,.heif,.pdf,.zip"
            ref={picker}
            onChange={(e) => accept(e.target.files)}
          />
          <input
            hidden
            multiple
            type="file"
            ref={folder}
            {...{ webkitdirectory: '' }}
            onChange={(e) => accept(e.target.files)}
          />
          <button
            className={'dropzone' + (hover ? ' hover' : '')}
            onClick={() => picker.current?.click()}
            onDragOver={(event) => {
              event.preventDefault()
              setHover(true)
            }}
            onDragLeave={() => setHover(false)}
            onDrop={(event) => {
              event.preventDefault()
              setHover(false)
              accept(event.dataTransfer.files)
            }}
          >
            {files.length ? <Check /> : <CloudUpload />}
            <strong>
              {files.length
                ? files.length === 1
                  ? files[0].name
                  : files.length + ' tệp đã chọn'
                : 'Chọn ảnh, kéo thả hoặc nhấn Ctrl+V'}
            </strong>
            <span>
              {files.length
                ? 'Nhấn để chọn lại hoặc Ctrl+V để thêm ảnh'
                : 'JPG, PNG, HEIC, WebP, PDF · tối đa 32 MB mỗi tệp'}
            </span>
          </button>
          <div className="pickers">
            <button className="btn small" onClick={() => folder.current?.click()}>
              <FolderOpen /> Chọn thư mục
            </button>
            <button className="btn small" onClick={() => picker.current?.click()}>
              <Archive /> Chọn tệp ZIP
            </button>
          </div>
          <p>Chọn các tệp của cùng một trạm, kỳ và lần bảo dưỡng. Kiểm tra gợi ý ở bước Chuẩn bị gửi.</p>
        </fieldset>
      )}
      {!!errors.length && (
        <div role="alert" className="issues">
          {errors.map((e, i) => (
            <p key={i}>{e}</p>
          ))}
        </div>
      )}
      <footer>
        {busy ? (
          <>
            <span role="status">
              <LoaderCircle className="spin" />
              {progress}
            </span>
            <button
              className="btn"
              onClick={() => {
                stop.current = true
              }}
            >
              Dừng
            </button>
          </>
        ) : done ? (
          <button className="btn primary" onClick={close}>
            Mở thư viện
          </button>
        ) : (
          <>
            <button className="btn" onClick={close}>
              Hủy
            </button>
            <button className="btn primary" disabled={!ready} onClick={start}>
              Nhập vào hồ sơ
            </button>
          </>
        )}
      </footer>
    </dialog>
  )
}
