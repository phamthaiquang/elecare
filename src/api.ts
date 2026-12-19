export type Box = [number, number, number, number]
export type Angle = { id: string; name: string }
export type Category = Angle & { guide: string; angles: Angle[] }
export type Station = {
  id: string
  name: string
  demo: boolean
  profile?: Profile | null
  documents?: DocumentFile[]
  count?: number
  approvedCount?: number
  missingCount?: number
  cover?: string | null
}
export type Photo = {
  id: string
  name: string
  station: string
  categories: string[]
  angles: string[]
  suggested: string[]
  scores: Record<string, number>
  reason: string
  learned?: boolean
  trainingSample?: boolean
  trainingLabels?: { categories: string[]; angles: string[] } | null
  cabinet?: number | null
  captured?: string
  imported?: string
  annotation?: Layer | null
  sourceHasNote?: boolean
  approvedLabels?: { categories: string[]; angles: string[]; cabinet?: number } | null
  manualLabels?: boolean
  searchText?: string | null
  hasNote: boolean
  partialNote?: boolean
  noteBox?: Box | null
  approved: boolean
  edited: boolean
  version: number
  width: number
  height: number
  text: string
  box: Box | null
}
export type Note = {
  id: string
  text: string
  photo: string | null
  name: string
  created: string
  box: Box | null
  layer: boolean
  sourceWidth?: number
  sourceHeight?: number
}
export type Library = {
  trainingCount: number
  trainable: string[]
  profile: Profile | null
  documents: DocumentFile[]
  templates: Template[]
  undo: { token: string; action: string } | null
  quarantined: number
  stations: Station[]
  station: Station
  photos: Photo[]
  notes: Note[]
  categories: Category[]
}

export async function api<T>(url: string, data?: unknown, method?: string): Promise<T> {
  const form = data instanceof FormData
  const response = await fetch('/api' + url, {
    method: method || (data === undefined ? 'GET' : 'POST'),
    headers: form || data === undefined ? {} : { 'Content-Type': 'application/json' },
    body: form ? data : JSON.stringify(data),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    if (Array.isArray(error?.detail)) {
      const field = error.detail[0]?.loc?.at(-1)
      if (field === 'code') throw new Error('Nhập đầy đủ mã trạm, gồm tiền tố và phần số ở cuối.')
      if (field === 'first' || field === 'last') throw new Error('Kiểm tra lại tháng và năm của kỳ.')
    }
    throw new Error(
      typeof error?.detail === 'string' ? error.detail : 'Không thực hiện được yêu cầu. Vui lòng thử lại.',
    )
  }
  return response.json()
}

export function imageUrl(photo: Photo, kind: 'thumb' | 'current' | 'original' = 'current') {
  return '/api/photos/' + photo.id + '/' + kind + '?v=' + photo.version
}

export function message(error: unknown) {
  return error instanceof Error ? error.message : 'Có lỗi xảy ra. Vui lòng thử lại.'
}

export type Profile = {
  station: string
  code: string
  kind: 'BSS' | 'EV'
  first: string
  last: string
  visit: number
  service: string | null
  ticket: string
  cabinets: number | null
  bbkk: boolean
  excluded: Record<string, 'absent' | 'unknown' | 'required'>
  version: number
}

export type DocumentFile = {
  id: string
  name: string
  kind: 'BBBD' | 'BBKK' | null
  pages: number
  version: number
  approved: boolean
  imported: string
}

export type Layer = { text: string; box: Box }
export type Template = Layer & { id: string; name: string }
