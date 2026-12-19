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
