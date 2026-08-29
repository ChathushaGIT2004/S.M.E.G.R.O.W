const API_BASE = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api').replace(/\/$/, '')
const TOKEN_KEY = 'smegrow_system_admin_token'

export function getToken(){ return sessionStorage.getItem(TOKEN_KEY) || '' }
export function setToken(token){ token ? sessionStorage.setItem(TOKEN_KEY, token) : sessionStorage.removeItem(TOKEN_KEY) }

export async function api(path, options={}){
  const headers = { 'Content-Type':'application/json', ...(options.headers || {}) }
  const token = getToken()
  if(token) headers.Authorization = `Bearer ${token}`
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  let body = null
  try { body = await response.json() } catch { body = null }
  if(!response.ok || body?.success === false){
    let message = body?.message || body?.detail || `Request failed (${response.status})`
    // FastAPI validation errors are returned as an array in `error`.
    // Surface the exact failing field instead of only showing "Validation failed".
    if (Array.isArray(body?.error) && body.error.length) {
      const details = body.error.map((item) => {
        const loc = Array.isArray(item?.loc) ? item.loc.filter(x => x !== 'body').join('.') : ''
        const msg = item?.msg || 'Invalid value'
        return loc ? `${loc}: ${msg}` : msg
      }).filter(Boolean)
      if (details.length) message = details.join(' • ')
    } else if (typeof body?.error === 'string' && body.error) {
      message = body.error
    }
    const error = new Error(message)
    error.status = response.status
    error.payload = body
    throw error
  }
  return body?.data ?? body
}

export const money = (v, currency='LKR') => new Intl.NumberFormat('en-LK',{style:'currency',currency,maximumFractionDigits:2}).format(Number(v||0))
export const dateTime = v => v ? new Date(v).toLocaleString() : '—'
export const dateOnly = v => v ? new Date(v+'T00:00:00').toLocaleDateString() : '—'
