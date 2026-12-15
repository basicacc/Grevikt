// Pure display helpers for the admin page. They used to sit inside
// AdminPage.svelte among 3,500 lines of state; none of them touch state.

export function healthColor(pct) {
  if (pct == null) return 'var(--text-3)'
  if (pct < 60) return '#10b981'
  if (pct < 85) return '#f59e0b'
  return '#ef4444'
}

export function fmtUptime(s) {
  if (s == null) return '—'
  const d = Math.floor(s / 86400)
  const h = Math.floor((s % 86400) / 3600)
  const m = Math.floor((s % 3600) / 60)
  if (d > 0) return `${d}d ${h}h`
  if (h > 0) return `${h}h ${m}m`
  return `${m}m`
}

export function fmtBytesRate(v) {
  if (v >= 1024 * 1024 * 1024) return (v / 1024 / 1024 / 1024).toFixed(2) + ' GB/s'
  if (v >= 1024 * 1024) return (v / 1024 / 1024).toFixed(1) + ' MB/s'
  if (v >= 1024) return (v / 1024).toFixed(1) + ' KB/s'
  return v.toFixed(0) + ' B/s'
}

export function whLogColor(entry) {
  if (entry.error && entry.status_code == null) return 'var(--red, #ef4444)'
  if (entry.status_code == null) return '#f59e0b'
  if (entry.status_code >= 200 && entry.status_code < 300) return '#10b981'
  if (entry.status_code === 0) return '#f59e0b'
  return 'var(--red, #ef4444)'
}

export function inviteUrl(code) {
  return `${location.origin}/#/invite/${code}`
}

// ── Section routing ──────────────────────────────────────────────────────────
// The admin page keeps its section in the hash so a reload lands where you were.

export function sectionToHash(sec, bp, bpTab) {
  if (sec === 'overview') return '#/admin'
  if (sec === 'buildpolicy') return `#/admin/buildpolicy/${bp || bpTab}`
  return `#/admin/${sec}`
}

export function hashToSection(h) {
  const path = h.replace('#/admin', '').replace(/^\//, '')
  if (!path) return { sec: 'overview', bp: null }
  const parts = path.split('/')
  return { sec: parts[0] || 'overview', bp: parts[1] || null }
}
