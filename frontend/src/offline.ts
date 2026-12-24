/* Offline lesson packs, local session/work store, sync queue and service-worker registration.
 * IndexedDB holds lesson JSON, source PDFs, drafts, progress and queued operations.
 */
import type { HmLesson, HmSession } from './holdmyhand/types'
import pdfWorkerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url'

const DB_NAME = 'atlas-offline-v2'
const DB_VERSION = 1
const SHELL_CACHE = 'atlas-shell-v3'
const API_BASE = '/api'

let dbPromise: Promise<IDBDatabase> | null = null
let syncing: Promise<any> | null = null

export function openDb(): Promise<IDBDatabase> {
  if (dbPromise) return dbPromise
  dbPromise = new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') { reject(new Error('IndexedDB unavailable')); return }
    const req = indexedDB.open(DB_NAME, DB_VERSION)
    req.onupgradeneeded = () => {
      const db = req.result
      for (const name of ['lessons', 'files', 'sessions', 'progress', 'meta', 'syncQueue']) {
        if (!db.objectStoreNames.contains(name)) {
          db.createObjectStore(name, { keyPath: name === 'meta' || name === 'syncQueue' ? (name === 'meta' ? 'key' : 'op_id') : 'id' })
        }
      }
    }
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error || new Error('Could not open offline storage'))
  })
  return dbPromise
}

async function txGet<T = any>(store: string, key: string): Promise<T | undefined> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const req = db.transaction(store, 'readonly').objectStore(store).get(key)
    req.onsuccess = () => resolve(req.result as T | undefined)
    req.onerror = () => reject(req.error)
  })
}
async function txGetAll<T = any>(store: string): Promise<T[]> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const req = db.transaction(store, 'readonly').objectStore(store).getAll()
    req.onsuccess = () => resolve((req.result || []) as T[])
    req.onerror = () => reject(req.error)
  })
}
async function txPut(store: string, value: any): Promise<void> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(store, 'readwrite')
    tx.objectStore(store).put(value)
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
    tx.onabort = () => reject(tx.error)
  })
}
async function txDel(store: string, key: string): Promise<void> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(store, 'readwrite')
    tx.objectStore(store).delete(key)
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}
async function txClear(store: string): Promise<void> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const tx = db.transaction(store, 'readwrite')
    tx.objectStore(store).clear()
    tx.oncomplete = () => resolve()
    tx.onerror = () => reject(tx.error)
  })
}

// ---------------------------------------------------------------------------
// Device identity
// ---------------------------------------------------------------------------
export function getDeviceId(): string {
  try {
    let id = localStorage.getItem('atlas:device-id')
    if (!id) { id = `dev_${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36)}`; localStorage.setItem('atlas:device-id', id) }
    return id
  } catch { return 'dev_unknown' }
}
export function getDeviceName(): string {
  try {
    let name = localStorage.getItem('atlas:device-name')
    if (!name) {
      const ua = navigator.userAgent || ''
      const kind = /iPhone|Android|Mobile/i.test(ua) ? 'Phone' : /iPad|Tablet/i.test(ua) ? 'Tablet' : 'Mac'
      const browser = /Safari/i.test(ua) && !/Chrome|Chromium|Edg/i.test(ua) ? 'Safari' : /Firefox/i.test(ua) ? 'Firefox' : /Edg/i.test(ua) ? 'Edge' : 'Chrome'
      name = `${kind} · ${browser}`
      localStorage.setItem('atlas:device-name', name)
    }
    return name
  } catch { return 'This device' }
}
export function setDeviceName(name: string) {
  try { localStorage.setItem('atlas:device-name', name.trim().slice(0, 60)) } catch {}
}

// ---------------------------------------------------------------------------
// Service worker + app shell cache
// ---------------------------------------------------------------------------
export async function registerServiceWorker() {
  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) return
  try { await navigator.serviceWorker.register('/sw.js', { scope: '/' }) } catch {}
}

export async function cacheAppShell(onProgress?: (msg: string) => void): Promise<void> {
  if (typeof caches === 'undefined') return
  try {
    const cache = await caches.open(SHELL_CACHE)
    const urls = new Set<string>(['/', '/index.html', pdfWorkerSrc, '/atlas-icon-v2.png', '/atlas-logo.png', '/pyodide-worker.js', '/pyodide/pyodide.js', '/pyodide/pyodide.asm.js', '/pyodide/pyodide.asm.wasm', '/pyodide/python_stdlib.zip', '/pyodide/pyodide-lock.json', '/fonts/myriad-variable-roman.otf', '/fonts/myriad-variable-italic.otf', '/fonts/myriad-pro-regular.otf'])
    try {
      const htmlRes = await fetch('/index.html', { cache: 'no-store' })
      if (htmlRes.ok) {
        const html = await htmlRes.text()
        await cache.put('/index.html', new Response(html, { headers: { 'Content-Type': 'text/html; charset=utf-8' } }))
        for (const m of html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)) urls.add(m[1])
      }
    } catch {}
    const list = Array.from(urls)
    let done = 0
    for (const url of list) {
      try {
        if (await cache.match(url, { ignoreVary: true })) { done++; continue }
        const res = await fetch(url)
        if (res.ok) {
          // Strip Vary so classic script/style requests (which omit Origin) match the cached response.
          const headers = new Headers(res.headers)
          headers.delete('vary')
          const body = await res.arrayBuffer()
          await cache.put(url, new Response(body, { status: res.status, statusText: res.statusText, headers }))
        }
      } catch {}
      done++
      if (onProgress && (done % 4 === 0 || done === list.length)) onProgress(`Caching app resources ${done}/${list.length}…`)
    }
  } catch {}
}

// ---------------------------------------------------------------------------
// Catalog + lesson packs
// ---------------------------------------------------------------------------
export async function cacheCatalog(catalog: any) {
  try { await txPut('meta', { key: 'catalog', value: catalog }) } catch {}
}
export async function getCachedCatalog(): Promise<any | null> {
  try { return (await txGet('meta', 'catalog'))?.value || null } catch { return null }
}

/** Safe defaults for older downloaded packs that predate frames, requirements and text anchors. */
export function normaliseOfflineLesson(raw: any): HmLesson | null {
  if (!raw || typeof raw !== 'object') return null
  const lesson: any = { ...raw }
  lesson.pack_version = lesson.pack_version || 'legacy-pack'
  lesson.requirements = Array.isArray(lesson.requirements) ? lesson.requirements : []
  lesson.annotations = Array.isArray(lesson.annotations)
    ? lesson.annotations.map((a: any) => ({
        ...a,
        rect: a.rect || { x: 0, y: 0, w: 0, h: 0 },
        anchor: a.anchor || (a.quote ? { quote: a.quote, prefix: '', suffix: '', page: a.page } : undefined),
        rects: Array.isArray(a.rects) ? a.rects : undefined,
      }))
    : []
  lesson.activities = Array.isArray(lesson.activities)
    ? lesson.activities.map((act: any) => ({ ...act, steps: Array.isArray(act.steps) ? act.steps : [] }))
    : []
  return lesson as HmLesson
}

export async function getOfflineLesson(lessonId: string): Promise<HmLesson | null> {
  try {
    const rec = await txGet('lessons', lessonId)
    return normaliseOfflineLesson(rec?.lesson || null)
  } catch { return null }
}
export async function listOfflineLessonIds(): Promise<string[]> {
  try { return (await txGetAll('lessons')).map((x: any) => x.id) } catch { return [] }
}
export async function getOfflineFileBlob(fileId: string): Promise<Blob | null> {
  try { const rec = await txGet('files', fileId); return rec?.blob || null } catch { return null }
}
export async function isLessonDownloaded(lessonId: string): Promise<boolean> {
  try {
    const meta = await txGet('meta', `download:${lessonId}`)
    return meta?.value?.status === 'ready'
  } catch { return false }
}
export async function getDownloadMeta(lessonId: string): Promise<any | null> {
  try { return (await txGet('meta', `download:${lessonId}`))?.value || null } catch { return null }
}
export async function listLocalDownloads(): Promise<any[]> {
  try {
    const all = await txGetAll('meta')
    return all.filter((m: any) => String(m.key).startsWith('download:')).map((m: any) => ({ lesson_id: m.value.lesson_id, ...m.value }))
  } catch { return [] }
}

export async function downloadLessonPack(lessonId: string, quality: 'full' | 'compact' = 'full', onProgress?: (p: { step: string; pct: number }) => void): Promise<any> {
  const report = (step: string, pct: number) => onProgress?.({ step, pct: Math.max(0, Math.min(100, Math.round(pct))) })
  report('Fetching reviewed lesson…', 4)
  const res = await fetch(`${API_BASE}/holdmyhand/lessons/${lessonId}`)
  if (!res.ok) throw new Error(`Lesson could not be downloaded (${res.status})`)
  const lesson: HmLesson = await res.json()
  // Never mark a pack ready until every required asset has been stored.
  const files: { file_id: string; name: string; size: number }[] = []
  const docs = (lesson.source_docs || []).filter(d => d.file_id && d.available && d.raw_url)
  let idx = 0
  for (const doc of docs) {
    idx++
    if (quality === 'compact' && doc.role === 'cross_series_report') continue
    report(`Downloading ${doc.name || doc.role}…`, 10 + (idx / Math.max(1, docs.length)) * 50)
    const r = await fetch(doc.raw_url!)
    if (!r.ok) throw new Error(`Could not download ${doc.name || doc.role} (${r.status})`)
    const blob = await r.blob()
    await txPut('files', { id: doc.file_id, blob, name: doc.name, role: doc.role, type: blob.type || 'application/pdf', downloaded_at: new Date().toISOString() })
    files.push({ file_id: doc.file_id, name: doc.name, size: blob.size })
  }
  report('Storing annotations, worked answers and checks…', 66)
  await txPut('lessons', { id: lesson.id, lesson, version: lesson.lesson_version, downloaded_at: new Date().toISOString() })
  // Store the catalog entry too so offline catalog works even after a cold start.
  const cachedCatalog = await getCachedCatalog()
  if (cachedCatalog) {
    const exists = (cachedCatalog.lessons || []).some((l: any) => l.id === lesson.id)
    if (!exists) {
      cachedCatalog.lessons = [...(cachedCatalog.lessons || []), { id: lesson.id, unit_id: lesson.unit_id, source_kind: lesson.source_kind, title: lesson.title, subtitle: lesson.subtitle, paper_code: lesson.paper_code, series: lesson.series, file_id: lesson.file_id, marks: lesson.total_marks, activity_count: lesson.activities.length, has_mark_scheme: !!lesson.official_document_notes?.mark_scheme_file, has_examiner_report: !!lesson.official_document_notes?.examiner_report_file, duration_minutes: lesson.duration?.minutes || 0, duration_verified: !!lesson.duration?.verified, activities: lesson.activities.map(a => ({ id: a.id, number: a.number, title: a.title, short_title: a.short_title, marks: a.marks, tool: a.tool })) }]
      await txPut('meta', { key: 'catalog', value: cachedCatalog })
    }
  }
  report('Caching Atlas app and offline Python runtime…', 72)
  await cacheAppShell((msg) => report(msg, 78))
  const meta = {
    lesson_id: lesson.id, lesson_version: lesson.lesson_version, pack_version: lesson.pack_version || 'legacy-pack', quality, status: 'ready',
    downloaded_at: new Date().toISOString(), files, size_bytes: files.reduce((s, f) => s + f.size, 0),
    python: true, includes_work: true, includes_annotations: true,
  }
  await txPut('meta', { key: `download:${lessonId}`, value: meta })
  report('Registering downloaded pack…', 95)
  try {
    await fetch(`${API_BASE}/holdmyhand/downloads`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ lesson_id: lessonId, device_id: getDeviceId(), size_bytes: meta.size_bytes, manifest: lesson.download_manifest || {} }) })
  } catch {}
  report('Lesson pack ready — available offline', 100)
  return meta
}

export async function removeLessonPack(lessonId: string): Promise<void> {
  const lesson = await getOfflineLesson(lessonId)
  for (const doc of lesson?.source_docs || []) {
    if (doc.file_id) { try { await txDel('files', doc.file_id) } catch {} }
  }
  await txDel('lessons', lessonId)
  await txDel('meta', `download:${lessonId}`)
}

// ---------------------------------------------------------------------------
// Local sessions + progress
// ---------------------------------------------------------------------------
export async function localSaveSession(session: HmSession & { server_version?: number; pending?: boolean }): Promise<void> {
  try { await txPut('sessions', { ...session, local_updated_at: new Date().toISOString() }) } catch {}
}
export async function localGetSession(id: string): Promise<(HmSession & { server_version?: number; pending?: boolean }) | null> {
  try { return (await txGet('sessions', id)) || null } catch { return null }
}
export async function localListSessions(lessonId?: string): Promise<(HmSession & { server_version?: number; pending?: boolean })[]> {
  try {
    const all = await txGetAll('sessions')
    return (lessonId ? all.filter(s => s.lesson_id === lessonId) : all).sort((a, b) => String(b.updated_at || '').localeCompare(String(a.updated_at || '')))
  } catch { return [] }
}
export async function localDeleteSession(id: string): Promise<void> {
  try { await txDel('sessions', id) } catch {}
}
export async function localSetProgress(p: any): Promise<void> {
  try { await txPut('progress', { ...p }) } catch {}
}
export async function localGetProgress(lessonId?: string): Promise<any[]> {
  try {
    const all = await txGetAll('progress')
    return lessonId ? all.filter(p => p.lesson_id === lessonId) : all
  } catch { return [] }
}
export async function localUpdateProgress(lessonId: string, activityId: string, flags: { viewed?: boolean; attempted?: boolean; helped?: boolean; independent?: boolean; best?: number }): Promise<any> {
  const id = `${lessonId}::${activityId}`
  const cur = (await txGet('progress', id)) || { id, lesson_id: lessonId, activity_id: activityId, viewed: false, attempted: false, solved_with_help: false, independently_demonstrated: false, attempts: 0, best_estimate: null }
  const next = {
    ...cur,
    viewed: cur.viewed || !!flags.viewed,
    attempted: cur.attempted || !!flags.attempted,
    solved_with_help: cur.solved_with_help || !!flags.helped,
    independently_demonstrated: cur.independently_demonstrated || !!flags.independent,
    attempts: (cur.attempts || 0) + (flags.attempted ? 1 : 0),
    best_estimate: flags.best !== undefined ? Math.max(Number(cur.best_estimate || 0), Number(flags.best || 0)) : cur.best_estimate,
    updated_at: new Date().toISOString(),
  }
  try { await txPut('progress', next) } catch {}
  return next
}

// ---------------------------------------------------------------------------
// Sync queue + reconnect
// ---------------------------------------------------------------------------
export async function enqueueSessionOp(session: HmSession & { server_version?: number; pending?: boolean }, kind: 'save' | 'submit' = 'save'): Promise<string> {
  const existing = await txGetAll('syncQueue')
  const prior = existing.find((op: any) => op.entity === 'session' && op.entity_id === session.id)
  const op_id = prior?.op_id || `op_${session.id}_${kind}_${Math.random().toString(36).slice(2, 8)}`
  const payload = {
    lesson_id: session.lesson_id, mode: session.mode, scope: session.scope, activity_id: session.activity_id,
    status: kind === 'submit' || session.status === 'submitted' ? 'submitted' : 'in_progress',
    timer: session.timer, state: session.state, result: session.result,
    submission_id: session.result?.submission_id || (session as any).submission_id || `sub_${session.id}`,
    base_version: session.server_version ?? null,
  }
  await txPut('syncQueue', { op_id, entity: 'session', entity_id: session.id, payload, created_at: new Date().toISOString() })
  await txPut('meta', { key: `queuedAt:${session.id}`, value: new Date().toISOString() })
  scheduleAutoSync()
  return op_id
}
export async function enqueueProgressOp(lessonId: string, activityId: string, flags: any): Promise<void> {
  const op_id = `op_prog_${lessonId}_${activityId}_${Math.random().toString(36).slice(2, 8)}`
  const payload = { lesson_id: lessonId, activity_id: activityId, viewed: !!flags.viewed, attempted: !!flags.attempted, solved_with_help: !!flags.helped, independently_demonstrated: !!flags.independent, attempts: flags.attempted ? 1 : 0, best_estimate: flags.best ?? null }
  await txPut('syncQueue', { op_id, entity: 'progress', entity_id: `${lessonId}::${activityId}`, payload, created_at: new Date().toISOString() })
  scheduleAutoSync()
}
export async function pendingOpsCount(): Promise<number> {
  try {
    const ops = await txGetAll('syncQueue')
    let prefs = 0
    try { prefs = JSON.parse(localStorage.getItem('atlas:pending-pref-sync') || '[]').length } catch {}
    return ops.length + prefs
  } catch { return 0 }
}
export async function listQueuedOps(): Promise<any[]> {
  try { return await txGetAll('syncQueue') } catch { return [] }
}

let autoSyncTimer: number | null = null
function scheduleAutoSync() {
  if (typeof window === 'undefined') return
  if (autoSyncTimer) window.clearTimeout(autoSyncTimer)
  autoSyncTimer = window.setTimeout(() => {
    if (navigator.onLine) syncPendingOps().catch(() => {})
  }, 1200)
}

export async function syncPendingOps(): Promise<any> {
  if (syncing) return syncing
  syncing = (async () => {
    const ops: any[] = await txGetAll('syncQueue')
    // Include queued preference changes saved locally by PreferencesProvider.
    const prefQueue: any[] = (() => { try { return JSON.parse(localStorage.getItem('atlas:pending-pref-sync') || '[]') } catch { return [] } })()
    const prefOps = prefQueue.map((item, i) => ({
      op_id: `op_pref_${item.at || Date.now()}_${i}`, entity: 'preferences', entity_id: item.section,
      payload: { preferences: { [item.section]: item.value } }, created_at: new Date(item.at || Date.now()).toISOString(),
    }))
    const allOps = [...ops, ...prefOps]
    if (!allOps.length) {
      // Still pull conflicts/progress snapshot.
      const snap = await fetch(`${API_BASE}/holdmyhand/sync?device_id=${encodeURIComponent(getDeviceId())}`)
      if (!snap.ok) throw new Error(`Sync failed (${snap.status})`)
      const data = await snap.json()
      localStorage.setItem('atlas:last-sync', data.server_time || new Date().toISOString())
      await txPut('meta', { key: 'lastSync', value: data.server_time })
      return data
    }
    const res = await fetch(`${API_BASE}/holdmyhand/sync`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ device_id: getDeviceId(), device_name: getDeviceName(), ops: allOps }) })
    if (!res.ok) throw new Error(`Sync failed (${res.status})`)
    const data = await res.json()
    const byOp = new Map<string, any>((data.results || []).map((r: any) => [r.op_id, r]))
    let appliedPrefs = 0
    for (const op of ops) {
      const r = byOp.get(op.op_id)
      if (!r) continue
      if (r.status === 'applied' || r.status === 'already_applied' || r.status === 'conflict' || r.status === 'error') {
        if (r.status === 'conflict') {
          const prev = (await txGet('meta', 'conflicts'))?.value || []
          await txPut('meta', { key: 'conflicts', value: [r, ...prev].slice(0, 30) })
        }
        if (op.entity === 'session' && r.session) {
          const local = await localGetSession(op.entity_id)
          if (local && r.status === 'applied') {
            await localSaveSession({ ...local, version: r.session.version, server_version: r.session.version, status: r.session.status, result: r.session.result || local.result, pending: false, offline_only: false })
          } else if (local && r.status === 'already_applied') {
            await localSaveSession({ ...local, version: r.session.version, server_version: r.session.version, pending: false })
          }
        }
        await txDel('syncQueue', op.op_id)
      }
    }
    for (const op of prefOps) {
      const r = byOp.get(op.op_id)
      if (r && ['applied', 'already_applied', 'conflict', 'error'].includes(r.status)) appliedPrefs++
    }
    if (appliedPrefs > 0) {
      try {
        const remain = prefQueue.slice(appliedPrefs)
        if (remain.length) localStorage.setItem('atlas:pending-pref-sync', JSON.stringify(remain)); else localStorage.removeItem('atlas:pending-pref-sync')
      } catch {}
    }
    // Merge server progress into local cache without lowering independent mastery.
    for (const p of data.progress || []) {
      const cur = await txGet('progress', p.id)
      if (!cur || (!cur.independently_demonstrated && p.independently_demonstrated) || (!cur.attempted && p.attempted) || (!cur.viewed && p.viewed)) {
        await txPut('progress', { ...p })
      }
    }
    try { localStorage.setItem('atlas:last-sync', data.server_time || new Date().toISOString()) } catch {}
    await txPut('meta', { key: 'lastSync', value: data.server_time })
    await txPut('meta', { key: 'conflicts', value: data.conflicts || [] })
    window.dispatchEvent(new CustomEvent('atlas:sync-complete', { detail: data }))
    return data
  })()
  try { return await syncing } finally { syncing = null }
}

export async function getLocalConflicts(): Promise<any[]> {
  try { return (await txGet('meta', 'conflicts'))?.value || [] } catch { return [] }
}

export async function resolveConflictOnline(conflictId: string, resolution: 'keep_server' | 'keep_local' | 'keep_both'): Promise<any> {
  const res = await fetch(`${API_BASE}/holdmyhand/conflicts/${conflictId}/resolve`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ resolution }) })
  if (!res.ok) throw new Error(`Could not resolve conflict (${res.status})`)
  const data = await res.json()
  const prev = (await txGet('meta', 'conflicts'))?.value || []
  await txPut('meta', { key: 'conflicts', value: prev.filter((c: any) => c.id !== conflictId) })
  const local = data.session ? await localGetSession(data.session.id) : null
  if (data.session && local) {
    if (resolution === 'keep_local') {
      // The local version was applied to the server session: adopt the new server version.
      await localSaveSession({ ...local, state: data.session.state, timer: data.session.timer, version: data.session.version, server_version: data.session.version, pending: false })
    } else {
      // keep_server / keep_both: main session now follows the server version, so later edits
      // cannot silently overwrite the other device's work.
      if (resolution === 'keep_both' && data.copied_session_id) {
        // Preserve the local version as a separate local draft linked to the server-side copy.
        await localSaveSession({
          ...local, id: data.copied_session_id, version: 1, server_version: 1, status: 'in_progress',
          result: { conflict_copy_of: data.session.id, preserved_from_device: getDeviceId() }, submitted_at: '', pending: false, offline_only: false,
        })
      }
      await localSaveSession({ ...local, state: data.session.state, timer: data.session.timer, result: data.session.result || local.result, version: data.session.version, server_version: data.session.version, pending: false })
    }
  }
  return data
}

export async function cacheSettings(data: any) {
  try { localStorage.setItem('atlas:settings-cache:v2', JSON.stringify(data)) } catch {}
}

export async function downloadJsonBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1500)
}
