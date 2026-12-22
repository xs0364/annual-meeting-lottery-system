export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error((body as { detail?: string }).detail || `请求失败 (${res.status})`)
  }
  return ((body as { data?: T }).data ?? body) as T
}
