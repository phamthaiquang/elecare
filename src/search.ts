export function searchKey(value: string) {
  return value
    .toLowerCase()
    .normalize('NFD')
    .replaceAll('đ', 'd')
    .replace(/[^a-z0-9]/g, '')
}

export function matchesQuery(query: string, ...fields: string[]) {
  if (!query) return true
  // Some camera apps print HCM00001 while others include the B. prefix.
  const compact = /^b[a-z]{2,4}\d{4,7}$/.test(query) ? query.slice(1) : query
  return fields.some((field) => searchKey(field).includes(compact))
}

// Only expand ambiguous OCR matches in the numeric part of an HCM code.
// The transcription in the editor and in exported files stays untouched.
export function searchableOCR(text: string) {
  const numeric = text.replace(/HCM[O0-9]{5}\b/gi, (code) => code.replace(/o/gi, '0'))
  return text === numeric ? text : text + ' ' + numeric
}
