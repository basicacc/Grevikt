/**
 * Fetch a protected URL and trigger a browser download. The session cookie rides
 * along automatically, so the token never appears in the URL or in headers.
 * `token` is accepted and ignored so existing call sites keep working.
 */
export async function fetchDownload(url, filename) {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`Download failed: ${res.status}`)
  const blob = await res.blob()
  const objectUrl = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = objectUrl
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(objectUrl)
}

export function formatBytes(n) {
  if (!n) return '0 B'
  if (n < 1024) return `${n} B`
  if (n < 1048576) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / 1048576).toFixed(2)} MB`
}

export function relativeTime(ts) {
  const d = Math.floor(Date.now() / 1000) - ts
  if (d < 60) return `${d}s ago`
  if (d < 3600) return `${Math.floor(d / 60)}m ago`
  if (d < 86400) return `${Math.floor(d / 3600)}h ago`
  return `${Math.floor(d / 86400)}d ago`
}

export function fmtTs(ts) {
  return new Date(ts * 1000).toLocaleString()
}

export function tagColor(tag) {
  const map = {
    SCREENSHOT: '#e5e5e5', WEBCAM: '#b0b0b0', KEYLOG: '#c8c8c8',
    CLIPBOARD: '#a0a0a0', CLIPBOARD_IMG: '#a0a0a0', RECON: '#4ade80',
    AUDIO: '#b0b0b0', FILE: '#888888',
    CREDS: '#ef4444', COOKIES: '#ef4444',
    PAM: '#f97316', FS: '#f97316', SSH_HARVEST: '#fb923c', AF: '#94a3b8',
  }
  return map[tag] || '#888888'
}

export function sessionLabel(s) {
  const parts = s.id.split('_')
  if (parts.length >= 3) return `${parts[1]}\\${parts[2]}`
  return s.addr
}

export function stripAnsi(str) {
  return str.replace(/\x1b\[[0-9;]*[a-zA-Z]/g, '').replace(/\x1b\[[0-9;]*m/g, '')
}

export function parseKeylog(raw) {
  if (!raw) return []
  const segments = []
  const lines = raw.split('\n')
  let current = { type: 'keys', text: '' }
  for (const line of lines) {
    const wm = line.match(/^@@WINDOW\|(.+?)\|(.+?)@@$/)
    if (wm) {
      if (current.text.trim()) segments.push(current)
      segments.push({ type: 'window', time: wm[1], title: wm[2] })
      current = { type: 'keys', text: '' }
      continue
    }
    const lm = line.match(/^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) \| (.+?)\]$/)
    if (lm) {
      if (current.text.trim()) segments.push(current)
      segments.push({ type: 'window', time: lm[1], title: lm[2] })
      current = { type: 'keys', text: '' }
      continue
    }
    current.text += line + '\n'
  }
  if (current.text.trim()) segments.push(current)
  return segments
}

export function renderKeys(text) {
  return text
    .replace(/\[RET\]\n?/g,   '<span class="kl-key kl-ret">↵</span>\n')
    .replace(/\[ENTER\]\n?/g, '<span class="kl-key kl-ret">↵</span>\n')
    .replace(/\[BS\]/g,       '<span class="kl-key kl-bs">⌫</span>')
    .replace(/\[TAB\]/g,      '<span class="kl-key">⇥</span>')
    .replace(/\[ESC\]/g,      '<span class="kl-key">ESC</span>')
    .replace(/\[DEL\]/g,      '<span class="kl-key">DEL</span>')
    .replace(/\[←\]/g,        '<span class="kl-key">←</span>')
    .replace(/\[→\]/g,        '<span class="kl-key">→</span>')
    .replace(/\[↑\]/g,        '<span class="kl-key">↑</span>')
    .replace(/\[↓\]/g,        '<span class="kl-key">↓</span>')
    .replace(/\[<-\]/g,       '<span class="kl-key">←</span>')
    .replace(/\[->\]/g,       '<span class="kl-key">→</span>')
    .replace(/\[UP\]/g,       '<span class="kl-key">↑</span>')
    .replace(/\[DN\]/g,       '<span class="kl-key">↓</span>')
    .replace(/\[WIN\]/g,      '<span class="kl-key kl-mod">⊞</span>')
    .replace(/\[CAPS\]/g,     '<span class="kl-key kl-mod">CAPS</span>')
    .replace(/\[C-([A-Z])\]/g,  '<span class="kl-key kl-mod">Ctrl+$1</span>')
    .replace(/\[\^([A-Z])\]/g,  '<span class="kl-key kl-mod">Ctrl+$1</span>')
    .replace(/\[(F\d+)\]/g,     '<span class="kl-key">$1</span>')
    .replace(/\[(HOME|END|PGUP|PGDN|INS|PRTSC|PAUSE|NUM|SCRL|NUMLK|SCRLK|MENU)\]/g, '<span class="kl-key">$1</span>')
    .replace(/\[(MUTE|VOL[+-]|NEXT|PREV|PLAY|STOP|BWD|FWD)\]/g, '<span class="kl-key kl-media">$1</span>')
    .replace(/\[([0-9A-F]{2})\]/g, '<span class="kl-key kl-hex">0x$1</span>')
}
