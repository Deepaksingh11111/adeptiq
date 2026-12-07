// Thin fetch wrapper: attaches the JWT, normalises errors, and signals forced password change.
const BASE = import.meta.env.VITE_API_URL || '/api'
export const TOKEN_KEY = 'adeptiq-token'

export class ApiError extends Error {
  constructor(message, status, code) { super(message); this.status = status; this.code = code }
}

async function request(method, path, body, opts = {}) {
  const headers = {}
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) headers.Authorization = `Bearer ${token}`
  let payload
  if (body instanceof FormData) payload = body
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  const res = await fetch(`${BASE}${path}`, { method, headers, body: payload })
  if (opts.blob && res.ok) return res.blob()
  let data = {}
  try { data = await res.json() } catch { /* empty body */ }
  if (!res.ok || data.success === false) {
    if (res.status === 401 && token) { localStorage.removeItem(TOKEN_KEY); window.dispatchEvent(new Event('adeptiq-logout')) }
    if (data.code === 'PASSWORD_CHANGE_REQUIRED') window.dispatchEvent(new Event('adeptiq-pwd-required'))
    throw new ApiError(data.message || `Request failed (${res.status})`, res.status, data.code)
  }
  return data
}

export const api = {
  get: (p) => request('GET', p),
  post: (p, b) => request('POST', p, b ?? {}),
  patch: (p, b) => request('PATCH', p, b ?? {}),
  put: (p, b) => request('PUT', p, b ?? {}),
  del: (p) => request('DELETE', p),
  blob: (p) => request('GET', p, undefined, { blob: true }),
  // A file download: resolves to { blob, filename } (the name comes from the server's Content-Disposition header).
  file: async (p) => {
    const headers = {}
    const token = localStorage.getItem(TOKEN_KEY)
    if (token) headers.Authorization = `Bearer ${token}`
    const res = await fetch(`${BASE}${p}`, { headers })
    if (!res.ok) {
      let data = {}
      try { data = await res.json() } catch { /* empty body */ }
      throw new ApiError(data.message || `Download failed (${res.status})`, res.status, data.code)
    }
    const m = /filename="?([^";]+)"?/.exec(res.headers.get('Content-Disposition') || '')
    return { blob: await res.blob(), filename: m ? m[1] : 'result.pdf' }
  },
}

export function download(blob, filename) {
  const url = URL.createObjectURL(blob)
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url)
}
