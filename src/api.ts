export type Box = [number, number, number, number]
export type Angle = { id: string; name: string }
export type Category = Angle & { guide: string; angles: Angle[] }
export type Station = {
  id: string
  name: string
  demo: boolean
  count?: number
  approvedCount?: number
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
