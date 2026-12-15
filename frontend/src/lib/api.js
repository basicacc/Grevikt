import { authToken, authUser } from './stores.js'
import { get } from 'svelte/store'

export async function api(path, opts = {}) {
  const token = get(authToken)
  const headers = { ...(opts.headers || {}) }
  if (token) headers['Authorization'] = `Bearer ${token}`
  if (opts.body && typeof opts.body === 'object' && !(opts.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    opts.body = JSON.stringify(opts.body)
  }
  const res = await fetch(path, { ...opts, headers })
  if (res.status === 401 && path !== '/api/auth/login' && path !== '/api/auth/refresh') {
    const refreshed = await tryRefresh()
    if (refreshed) {
      const newTok = get(authToken)
      if (newTok) headers['Authorization'] = `Bearer ${newTok}`
      else delete headers['Authorization']
      return fetch(path, { ...opts, headers })
    }
    logout()
    return new Response(JSON.stringify({ error: 'Session expired. Please log in again.' }), {
      status: 401,
      headers: { 'Content-Type': 'application/json' },
    })
  }
  return res
}

export async function apiJson(path, opts = {}) {
  const res = await api(path, opts)
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: res.statusText }))
    if (!err.error && err.detail) err.error = err.detail
    if (!err.error) err.error = res.statusText || `HTTP ${res.status}`
    if (err.code === 'email_required') {
      window.dispatchEvent(new CustomEvent('grevikt:email_required'))
    }
    if (err.code === 'password_change_required') {
      window.dispatchEvent(new CustomEvent('grevikt:pw_change_required'))
    }
    throw { status: res.status, ...err }
  }
  return res.json()
}

async function tryRefresh() {
  // The refresh token is an HttpOnly cookie the page cannot read; the browser
  // attaches it to this same-origin request. The response re-issues the access
  // cookie too, so there is nothing to store here.
  try {
    const res = await fetch('/api/auth/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    })
    if (!res.ok) return false
    const data = await res.json()
    // Kept only so WebSockets, which cannot use cookies, can pass ?token=.
    authToken.set(data.access_token || null)
    return true
  } catch {
    return false
  }
}

export function logout() {
  // The server revokes the refresh token from its cookie and clears both.
  fetch('/api/auth/logout', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  }).catch(() => {})
  authToken.set(null)
  authUser.set(null)
  clearLegacyTokenStorage()
  window.location.hash = '#/login'
}

export async function login(username, password) {
  const res = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    throw err
  }
  const data = await res.json()
  if (data.requires_totp || data.requires_totp_setup) {
    return data
  }
  storeSession(data)
  return data
}

// Older builds wrote the JWTs to localStorage, where any script could read them.
// They now live in HttpOnly cookies; this removes the leftovers on next load.
export function clearLegacyTokenStorage() {
  try {
    localStorage.removeItem('grevikt_token')
    localStorage.removeItem('grevikt_refresh')
  } catch {}
}

function storeSession(data) {
  // Held in memory only: WebSocket URLs need ?token= and cannot use cookies.
  // Nothing here is written to disk.
  if (data.access_token) authToken.set(data.access_token)
  if (data.user) authUser.set(data.user)
  clearPendingLogin()
}

// The login challenge (password already verified, code pending) is short lived.
// Keeping it in sessionStorage means an accidental refresh or a phone switching
// apps mid-scan does not force the operator to start over.
export function savePendingLogin(pendingToken, mode) {
  try {
    sessionStorage.setItem('grevikt_totp_pending', pendingToken)
    sessionStorage.setItem('grevikt_totp_mode', mode)
    sessionStorage.setItem('grevikt_totp_at', String(Date.now()))
  } catch {}
}

export function loadPendingLogin() {
  try {
    const token = sessionStorage.getItem('grevikt_totp_pending')
    const mode = sessionStorage.getItem('grevikt_totp_mode')
    const at = Number(sessionStorage.getItem('grevikt_totp_at') || 0)
    if (!token || !mode) return null
    // Server challenges expire after 5 minutes; discard stale ones locally.
    if (at && Date.now() - at > 4.5 * 60 * 1000) { clearPendingLogin(); return null }
    return { token, mode }
  } catch {
    return null
  }
}

export function clearPendingLogin() {
  try {
    sessionStorage.removeItem('grevikt_totp_pending')
    sessionStorage.removeItem('grevikt_totp_mode')
    sessionStorage.removeItem('grevikt_totp_at')
  } catch {}
}

export async function totpVerify(totp_pending_token, code) {
  const res = await fetch('/api/auth/totp/verify', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ totp_pending_token, code }),
  })
  if (!res.ok) {
    const err = await res.json().catch(() => ({}))
    if (!err.error && err.detail) err.error = err.detail
    throw { status: res.status, ...err }
  }
  const data = await res.json()
  storeSession(data)
  return data
}

export async function totpSetup(totp_pending_token) {
  const res = await fetch('/api/auth/totp/setup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(totp_pending_token ? { totp_pending_token } : {}),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw { status: res.status, error: data.error || data.detail || 'Setup failed', code: data.code }
  return data
}

export async function totpEnable(totp_pending_token, code) {
  const res = await fetch('/api/auth/totp/enable', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...(totp_pending_token ? { totp_pending_token } : {}), code }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw { status: res.status, error: data.error || data.detail || 'Invalid code', code: data.code }
  if (data.access_token && data.user) storeSession(data)
  return data
}

export async function totpRecover(username, password, code) {
  const res = await fetch('/api/auth/totp/recover', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password, code }),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw { status: res.status, error: data.error || data.detail || 'Recovery failed', code: data.code }
  return data
}


export async function fetchMe() {
  try {
    const res = await api('/api/auth/me')
    if (!res.ok) return null
    return await res.json()
  } catch {
    return null
  }
}

export function mediaUrl(path) {
  const token = get(authToken)
  const sep = path.includes('?') ? '&' : '?'
  return token ? `${path}${sep}token=${token}` : path
}

export function thumbUrl(relPath, w = 320) {
  return mediaUrl(`/api/exfil/thumb/${relPath}?w=${w}`)
}
