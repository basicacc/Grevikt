const DB_VERSION = 1
const STORE = 'files'
const _dbs = {}

function _name(userId) { return `gk_exfil_${userId}` }

async function open(userId) {
  if (_dbs[userId]) return _dbs[userId]
  return new Promise((resolve, reject) => {
    if (!window.indexedDB) { reject(new Error('no idb')); return }
    const req = indexedDB.open(_name(userId), DB_VERSION)
    req.onupgradeneeded = e => {
      const db = e.target.result
      if (!db.objectStoreNames.contains(STORE)) {
        const store = db.createObjectStore(STORE, { keyPath: 'rel_path' })
        store.createIndex('by_ts', 'ts')
        store.createIndex('by_session', 'session')
      }
    }
    req.onsuccess = e => { _dbs[userId] = e.target.result; resolve(_dbs[userId]) }
    req.onerror = () => reject(req.error)
  })
}

async function getAll(userId) {
  try {
    const db = await open(userId)
    return new Promise((resolve) => {
      const tx = db.transaction(STORE, 'readonly')
      const req = tx.objectStore(STORE).getAll()
      req.onsuccess = () => {
        const items = (req.result || []).slice().sort((a, b) => b.ts - a.ts)
        resolve(items)
      }
      req.onerror = () => resolve([])
    })
  } catch { return [] }
}

async function getNewestTs(userId) {
  try {
    const db = await open(userId)
    return new Promise(resolve => {
      const tx = db.transaction(STORE, 'readonly')
      const req = tx.objectStore(STORE).index('by_ts').openCursor(null, 'prev')
      req.onsuccess = () => resolve(req.result?.value?.ts ?? 0)
      req.onerror = () => resolve(0)
    })
  } catch { return 0 }
}

async function upsert(userId, items) {
  if (!items?.length) return
  try {
    const db = await open(userId)
    await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE, 'readwrite')
      const store = tx.objectStore(STORE)
      items.forEach(item => store.put(item))
      tx.oncomplete = resolve
      tx.onerror = () => reject(tx.error)
    })
  } catch {}
}

async function remove(userId, relPath) {
  try {
    const db = await open(userId)
    await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE, 'readwrite')
      tx.objectStore(STORE).delete(relPath)
      tx.oncomplete = resolve
      tx.onerror = () => reject(tx.error)
    })
  } catch {}
}

async function clear(userId) {
  try {
    const db = await open(userId)
    await new Promise((resolve, reject) => {
      const tx = db.transaction(STORE, 'readwrite')
      tx.objectStore(STORE).clear()
      tx.oncomplete = resolve
      tx.onerror = () => reject(tx.error)
    })
  } catch {}
}

export default { open, getAll, getNewestTs, upsert, remove, clear }
