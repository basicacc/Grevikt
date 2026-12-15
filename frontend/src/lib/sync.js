import db from './db.js'

export async function deltaSync(userId) {
  const newestTs = await db.getNewestTs(userId)
  const url = `/api/exfil/list${newestTs > 0 ? `?after=${newestTs}` : ''}`
  try {
    // Authenticated by the session cookie.
    const res = await fetch(url)
    if (!res.ok) return
    const items = await res.json()
    if (items.length) await db.upsert(userId, items)
  } catch {}
}

export const getAllCachedExfil = (userId) => db.getAll(userId)
export const pushExfilItem     = (userId, item) => db.upsert(userId, [item])
export const removeExfilItem   = (userId, relPath) => db.remove(userId, relPath)
export const clearExfilCache   = (userId) => db.clear(userId)
