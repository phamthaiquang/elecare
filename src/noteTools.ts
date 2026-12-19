import type { Box } from './api'

export const defaultStampBox: Box = [0.45, 0.02, 0.53, 0.25]

const months = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec']

function validDate(first: string, middle: string, last: string) {
  const [day, year] = first.length === 4 ? [last, first] : [first, last]
  const month = Number(middle) || months.indexOf(middle.slice(0, 3).toLowerCase()) + 1
  const fullYear = year.length === 2 ? 2000 + Number(year) : Number(year)
  if (fullYear < 1900 || fullYear > 2100) return false
  const date = new Date(Date.UTC(fullYear, month - 1, Number(day)))
  return date.getUTCMonth() === month - 1 && date.getUTCDate() === Number(day)
}

// Free-form notes are valid. Check missing fields only for recognizable camera overlays.
export function noteWarnings(text: string): string[] {
  const warnings: string[] = []
  const dates = [
    ...text.matchAll(/\b(\d{1,4})[./-](\d{1,2})[./-](\d{1,4})\b/g),
    ...text.matchAll(/\b(\d{1,2})\s+([a-z]{3,9}),?\s+(\d{4})\b/gi),
    ...text.matchAll(/\b(\d{1,2})\s+th(?:áng|g)\s*(\d{1,2}),?\s+(\d{4})\b/gi),
  ]
  const times = [...text.matchAll(/\b(\d{1,3}):(\d{1,3})(?::(\d{1,3}))?\b/g)]
  const stations = [
    ...text.matchAll(/\b(?:B\s*[.:-]\s*([A-Z\d]+)|(B?HCM[A-Z\d]*\d[A-Z\d]*|[A-Z]{2,5}\d{4,6}))\b/gi),
  ]
  const coordinates = [
    ...text.matchAll(
      /(?<![\d.:/])([+-]?\d{1,9}(?:[.,]\d+)?)(?:[ \t]*[,;][ \t]*|[ \t]+)([+-]?\d{1,9}(?:[.,]\d+)?)/g,
    ),
  ].filter(
    ([, lat, lon]) => (/[.,]/.test(lat) && /[.,]/.test(lon)) || (/^[+-]/.test(lat) && /^[+-]/.test(lon)),
  )
  const camera = [dates, times, coordinates, stations].filter((matches) => matches.length > 0).length >= 3
  if (dates.some(([, d, m, y]) => !validDate(d, m, y))) {
    warnings.push('Ngày tháng không hợp lệ. Kiểm tra lại ngày, tháng và năm.')
  } else if (camera && !dates.length) {
    warnings.push('Chưa nhận ra ngày chụp.')
  }
  if (
    times.some(
      ([, h, m, s]) =>
        Number(h) > 23 || Number(m) > 59 || (s && Number(s) > 59) || m.length !== 2 || (s && s.length !== 2),
    )
  ) {
    warnings.push('Giờ chụp không hợp lệ. Kiểm tra lại giờ, phút và giây.')
  } else if (camera && !times.length) {
    warnings.push('Chưa nhận ra giờ chụp.')
  }
  if (
    coordinates.some(
      ([, lat, lon]) =>
        Math.abs(Number(lat.replace(',', '.'))) > 90 || Math.abs(Number(lon.replace(',', '.'))) > 180,
    )
  ) {
    warnings.push('Tọa độ GPS vượt giới hạn ±90° vĩ độ hoặc ±180° kinh độ.')
  } else if ((camera || /\bGPS\b|tọa độ/iu.test(text)) && !coordinates.length) {
    warnings.push('Chưa nhận ra cặp tọa độ GPS. Kiểm tra dấu thập phân và dấu âm, dương.')
  }
  if (
    stations.some(([, code, compact]) => {
      const station = code || compact
      return /^b?hcm/i.test(station)
        ? !/^b?hcm\d{5}$/i.test(station)
        : !/^b?[a-z]{2,4}\d{4,6}$/i.test(station)
    })
  ) {
    warnings.push('Mã trạm có ký tự hoặc độ dài bất thường. Hãy đối chiếu với ảnh gốc.')
  } else if ((camera || /mã trạm|\bB\./iu.test(text)) && !stations.length) {
    warnings.push('Chưa nhận ra mã trạm. Kiểm tra mã dạng B.HCM00001.')
  }
  if (/�|\?{2,}|\d[OoIl|]\d|\d[OoIl|](?=[.:/])|[.:/][OoIl|]\d/.test(text)) {
    warnings.push('Có ký tự khó đọc hoặc dễ nhầm với chữ số. Hãy đối chiếu với ảnh gốc.')
  }
  return warnings
}
