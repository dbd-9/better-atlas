export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

interface RequestOptions {
  method?: string
  body?: any
  form?: FormData
  signal?: AbortSignal
}

export async function api<T = any>(path: string, opts: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, form, signal } = opts
  const init: RequestInit = { method, signal }
  if (form) {
    init.body = form
  } else if (body !== undefined) {
    init.headers = { 'Content-Type': 'application/json' }
    init.body = JSON.stringify(body)
  }
  let res: Response
  try {
    res = await fetch(`/api${path}`, init)
  } catch (err: any) {
    if (err?.name === 'AbortError') throw err
    throw new ApiError(0, 'Cannot reach the Atlas server. Is it running?')
  }
  const text = await res.text()
  let data: any = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }
  if (!res.ok) {
    const detail = typeof data === 'object' && data?.detail ? data.detail : `Request failed (${res.status})`
    throw new ApiError(res.status, typeof detail === 'string' ? detail : JSON.stringify(detail))
  }
  // Study routes say what the action earned; RewardHost and the streak chip listen for it.
  if (data?.reward) window.dispatchEvent(new CustomEvent('atlas:reward', { detail: data.reward }))
  return data as T
}

export const get = <T = any>(path: string, signal?: AbortSignal) => api<T>(path, { signal })
export const post = <T = any>(path: string, body?: any) => api<T>(path, { method: 'POST', body: body ?? {} })
export const put = <T = any>(path: string, body?: any) => api<T>(path, { method: 'PUT', body: body ?? {} })
export const patch = <T = any>(path: string, body?: any) => api<T>(path, { method: 'PATCH', body: body ?? {} })
export const del = <T = any>(path: string) => api<T>(path, { method: 'DELETE' })
export const upload = <T = any>(path: string, form: FormData) => api<T>(path, { method: 'POST', form })
