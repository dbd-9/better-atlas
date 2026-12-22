import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2, Copy, FileArchive, FileText, Folder, FolderOpen, Loader2, Upload, X } from 'lucide-react'
import { get, post, upload } from '../api'
import { droppedFiles } from '../drop'
import { formatBytes, plural } from '../utils'
import { Modal, ModalHeader } from './ui'
import { useToast } from './toast'

interface QueueItem {
  id: string
  file: File
  relPath: string
  packName: string
  kind: 'upload' | 'folder' | 'zip'
  sha256?: string
  hashState?: 'checking' | 'ok' | 'duplicate' | 'skipped'
  existingName?: string
  existingUnit?: string
}

const MAX_CLIENT_HASH_BYTES = 250 * 1024 * 1024 // 250 MB — larger files are still SHA-256 deduped server-side

async function computeSha256(file: File): Promise<string | null> {
  if (typeof window === 'undefined' || !window.crypto?.subtle || file.size > MAX_CLIENT_HASH_BYTES) return null
  try {
    const buf = await file.arrayBuffer()
    const digest = await window.crypto.subtle.digest('SHA-256', buf)
    return Array.from(new Uint8Array(digest)).map((b) => b.toString(16).padStart(2, '0')).join('')
  } catch {
    return null
  }
}

function makeQueueId() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`
}

interface UploadGroup {
  packName: string
  kind: 'upload' | 'folder' | 'zip'
  items: QueueItem[]
}

function groupItems(items: QueueItem[]): UploadGroup[] {
  const map = new Map<string, UploadGroup>()
  for (const it of items) {
    const key = `${it.kind}::${it.packName}`
    let g = map.get(key)
    if (!g) {
      g = { packName: it.packName, kind: it.kind, items: [] }
      map.set(key, g)
    }
    g.items.push(it)
  }
  return Array.from(map.values())
}

export default function UploadModal({ open, onClose, onUploaded }: { open: boolean; onClose: () => void; onUploaded?: (summary: any) => void }) {
  const navigate = useNavigate()
  const { toast } = useToast()
  const [items, setItems] = useState<QueueItem[]>([])
  const [dragging, setDragging] = useState(false)
  const [busy, setBusy] = useState(false)
  const [doneCount, setDoneCount] = useState(0)
  const [totalCount, setTotalCount] = useState(0)
  const [currentName, setCurrentName] = useState('')
  const [result, setResult] = useState<any | null>(null)
  const [error, setError] = useState('')
  const [inboxPath, setInboxPath] = useState('')
  const [scanning, setScanning] = useState(false)
  const filesRef = useRef<HTMLInputElement>(null)
  const folderRef = useRef<HTMLInputElement>(null)
  const zipRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!open) return
    setResult(null)
    setError('')
    setItems([])
    setDoneCount(0)
    setTotalCount(0)
    get('/health').then((h) => setInboxPath(h?.paths?.inbox || '')).catch(() => {})
  }, [open])

  const checkQueuedHashes = useCallback(async (newItems: QueueItem[]) => {
    const hashable = newItems.filter((it) => it.file.size <= MAX_CLIENT_HASH_BYTES)
    if (!hashable.length || typeof window === 'undefined' || !window.crypto?.subtle) return
    setItems((prev) => prev.map((it) => hashable.some((h) => h.id === it.id) ? { ...it, hashState: 'checking' } : it))
    const computed: { id: string; name: string; sha256: string; size: number }[] = []
    for (const it of hashable) {
      const sha = await computeSha256(it.file)
      if (sha) computed.push({ id: it.id, name: it.file.name, sha256: sha, size: it.file.size })
    }
    if (!computed.length) {
      setItems((prev) => prev.map((it) => hashable.some((h) => h.id === it.id) ? { ...it, hashState: 'skipped' } : it))
      return
    }
    try {
      const res = await post('/library/check-hashes', { files: computed.map((c) => ({ name: c.name, sha256: c.sha256, size: c.size })) })
      const dupByHash = new Map<string, any>()
      for (const d of res?.duplicates || []) {
        if (d?.sha256) dupByHash.set(d.sha256, d.existing)
      }
      const hashById = new Map(computed.map((c) => [c.id, c.sha256]))
      setItems((prev) => prev.map((it) => {
        const sha = hashById.get(it.id)
        if (!sha) return it.hashState === 'checking' ? { ...it, hashState: 'skipped' } : it
        const existing = dupByHash.get(sha)
        if (existing) {
          return { ...it, sha256: sha, hashState: 'duplicate', existingName: existing.name, existingUnit: existing.unit_id }
        }
        return { ...it, sha256: sha, hashState: 'ok' }
      }))
    } catch {
      setItems((prev) => prev.map((it) => it.hashState === 'checking' ? { ...it, hashState: 'skipped' } : it))
    }
  }, [])

  const addFromFiles = (list: FileList | File[], opts: { kind: 'upload' | 'folder' | 'zip'; packName?: string }) => {
    const arr = Array.from(list)
    if (!arr.length) return
    const queued: QueueItem[] = arr.map((file) => {
      const anyF = file as any
      const rel = anyF.webkitRelativePath || file.name
      let packName = opts.packName
      const kind = opts.kind
      if (opts.kind === 'folder' && !packName) {
        packName = rel.includes('/') ? rel.split('/')[0] : 'Folder upload'
      }
      if (opts.kind === 'zip' && !packName) {
        packName = file.name.replace(/\.zip$/i, '')
      }
      if (!packName) {
        packName = arr.length === 1 ? file.name.replace(/\.[^.]+$/, '') : `Upload · ${new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}`
      }
      return { id: makeQueueId(), file, relPath: rel, packName, kind }
    })
    setItems((prev) => [...prev, ...queued])
    setResult(null)
    setError('')
    void checkQueuedHashes(queued)
  }

  const onDrop = async (e: React.DragEvent) => {
    e.preventDefault()
    setDragging(false)
    if (busy) return
    const out = await droppedFiles(e.dataTransfer)
    if (!out.length) return
    const batchName = out.length === 1 ? out[0].file.name.replace(/\.[^.]+$/, '') : `Upload · ${new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}`
    const queued: QueueItem[] = out.map(({ file, relPath }) => {
      const root = relPath.includes('/') ? relPath.split('/')[0] : ''
      return { id: makeQueueId(), file, relPath, packName: root || batchName, kind: root ? 'folder' : 'upload' }
    })
    setItems((prev) => [...prev, ...queued])
    setResult(null)
    setError('')
    void checkQueuedHashes(queued)
  }

  const startUpload = useCallback(async () => {
    if (!items.length || busy) return
    const preSkipped = items.filter((it) => it.hashState === 'duplicate')
    const toUpload = items.filter((it) => it.hashState !== 'duplicate')
    const summary = {
      packs: 0,
      files_added: 0,
      pending: 0,
      duplicates: preSkipped.length,
      skipped: 0,
      removed_empty_packs: 0,
      notes: preSkipped.map((d) => `${d.file.name}: already in Library${d.existingName && d.existingName !== d.file.name ? ` as ${d.existingName}` : ''} (skipped before upload)`),
    }
    if (!toUpload.length) {
      setResult(summary)
      toast(`All ${plural(preSkipped.length, 'file')} already in Library — nothing re-uploaded`)
      setItems([])
      return
    }
    const groups = groupItems(toUpload)
    setBusy(true)
    setError('')
    setResult(null)
    setTotalCount(toUpload.length)
    setDoneCount(0)
    try {
      for (const group of groups) {
        const packRes = await post('/library/packs', { name: group.packName, kind: group.kind })
        const packId = packRes.pack.id
        summary.packs += 1
        for (const item of group.items) {
          setCurrentName(item.file.name)
          const fd = new FormData()
          fd.append('file', item.file)
          fd.append('rel_path', item.relPath)
          try {
            const res = await upload(`/library/packs/${packId}/files`, fd)
            summary.files_added += res?.outcome?.added || 0
            summary.duplicates += res?.outcome?.duplicates || 0
            summary.skipped += res?.outcome?.skipped || 0
            if (res?.outcome?.notes) summary.notes.push(...res.outcome.notes)
          } catch (err: any) {
            summary.skipped += 1
            summary.notes.push(`${item.file.name}: ${err?.message || 'upload failed'}`)
          }
          setDoneCount((n) => n + 1)
        }
        try {
          const fin = await post(`/library/packs/${packId}/finalize`)
          if (fin?.removed_empty_pack) {
            summary.removed_empty_packs += 1
            summary.packs = Math.max(0, summary.packs - 1)
          }
        } catch {}
      }
      setResult(summary)
      if (summary.files_added > 0) {
        toast(`Uploaded ${plural(summary.files_added, 'file')}${summary.duplicates ? ` · ${plural(summary.duplicates, 'duplicate')} skipped` : ''}`)
      } else if (summary.duplicates > 0) {
        toast(`All files inside were duplicates — already in Library`)
      }
      window.dispatchEvent(new CustomEvent('atlas:library-updated'))
      onUploaded?.(summary)
      setItems([])
    } catch (err: any) {
      setError(err?.message || 'Upload failed')
    } finally {
      setBusy(false)
      setCurrentName('')
    }
  }, [items, busy, toast, onUploaded])

  const scanInbox = async () => {
    setScanning(true)
    setError('')
    try {
      const res = await post('/library/scan-inbox')
      toast(res.files ? `Scanned inbox: ${plural(res.files, 'new file')}` : 'Inbox scanned — no new files found')
      window.dispatchEvent(new CustomEvent('atlas:library-updated'))
      setResult({ scanned: true, packs: res.packs, files_added: res.files, duplicates: 0, skipped: res.skipped, notes: res.errors || [] })
    } catch (err: any) {
      setError(err?.message || 'Could not scan inbox')
    } finally {
      setScanning(false)
    }
  }

  const close = () => {
    if (busy) return
    onClose()
  }

  const totalSelected = items.reduce((sum, it) => sum + it.file.size, 0)
  const dupCount = items.filter((it) => it.hashState === 'duplicate').length
  const newCount = items.length - dupCount
  const checkingHashes = items.some((it) => it.hashState === 'checking')

  return (
    <Modal open={open} onClose={close} labelledBy="upload-title">
      <ModalHeader
        id="upload-title"
        title="Add to Library"
        sub="Drop anything from your course. Atlas extracts, indexes and suggests where it belongs — you confirm."
        onClose={close}
      />
      <div className="modal-body upload-modal-body">
        {!result && (
          <>
            <div
              className={`dropzone ${dragging ? 'dragging' : ''} ${busy ? 'busy' : ''}`}
              onDragOver={(e) => { e.preventDefault(); if (!busy) setDragging(true) }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
            >
              <div className="dropzone-icon"><Upload /></div>
              <div className="dropzone-title">{busy ? 'Uploading and extracting…' : 'Drop files or folders here'}</div>
              <div className="dropzone-sub">PDF · DOCX · PPTX · XLSX · RTF · MPP · XML · code · images · ZIP archives (nested ZIPs supported)</div>
              {!busy && (
                <div className="dropzone-actions">
                  <button className="btn btn-primary btn-sm" onClick={() => filesRef.current?.click()}><FileText /> Choose files</button>
                  <button className="btn btn-secondary btn-sm" onClick={() => folderRef.current?.click()}><FolderOpen /> Choose folder</button>
                  <button className="btn btn-secondary btn-sm" onClick={() => zipRef.current?.click()}><FileArchive /> Choose ZIPs</button>
                </div>
              )}
              <input ref={filesRef} type="file" multiple hidden onChange={(e) => { if (e.target.files) addFromFiles(e.target.files, { kind: 'upload' }); e.target.value = '' }} />
              <input
                ref={folderRef} type="file" hidden
                // @ts-expect-error webkitdirectory is non-standard but supported in Chromium/Safari
                webkitdirectory=""
                onChange={(e) => { if (e.target.files) addFromFiles(e.target.files, { kind: 'folder' }); e.target.value = '' }}
              />
              <input ref={zipRef} type="file" accept=".zip,application/zip" multiple hidden onChange={(e) => { if (e.target.files) { Array.from(e.target.files).forEach((f) => addFromFiles([f], { kind: 'zip', packName: f.name.replace(/\.zip$/i, '') })) } e.target.value = '' }} />
            </div>

            {items.length > 0 && (
              <div className="upload-queue">
                <div className="upload-queue-head">
                  <span>
                    <strong>{plural(items.length, 'file')}</strong> · {formatBytes(totalSelected)}
                    {dupCount > 0 && <span className="badge orange" style={{ marginLeft: 8, fontSize: 10.5 }}>{dupCount} duplicate{dupCount === 1 ? '' : 's'} will skip</span>}
                    {checkingHashes && <span style={{ marginLeft: 8, fontSize: 11, color: 'var(--text-3)' }}>Checking checksums…</span>}
                  </span>
                  {!busy && <button className="btn btn-ghost btn-sm" onClick={() => setItems([])}>Clear</button>}
                </div>
                <div className="upload-queue-list">
                  {items.slice(0, 40).map((it, i) => (
                    <div className="upload-queue-item" key={it.id} style={it.hashState === 'duplicate' ? { opacity: 0.65 } : undefined}>
                      <FileText />
                      <div className="upload-queue-name">
                        <span>{it.file.name}</span>
                        <small>
                          {it.relPath.includes('/') ? it.relPath : it.packName} · {formatBytes(it.file.size)}
                          {it.hashState === 'duplicate' && ` · Duplicate · already in Library${it.existingName && it.existingName !== it.file.name ? ` as ${it.existingName}` : ''}`}
                          {it.hashState === 'ok' && ' · New (SHA-256 verified)'}
                        </small>
                      </div>
                      {it.hashState === 'duplicate' && <span className="badge orange" style={{ fontSize: 10, flexShrink: 0 }}>Duplicate</span>}
                      {it.hashState === 'checking' && <Loader2 className="spin" size={14} />}
                      {!busy && <button className="icon-btn" onClick={() => setItems((prev) => prev.filter((_, idx) => idx !== i))}><X /></button>}
                    </div>
                  ))}
                  {items.length > 40 && <div className="upload-more">+ {items.length - 40} more files</div>}
                </div>
              </div>
            )}

            {busy && (
              <div className="upload-progress">
                <div className="upload-progress-head">
                  <span><Loader2 className="spin" size={14} /> Uploading {Math.min(doneCount + 1, totalCount)} of {totalCount}</span>
                  <span>{currentName}</span>
                </div>
                <div className="progress"><span style={{ width: `${totalCount ? (doneCount / totalCount) * 100 : 0}%` }} /></div>
                <p className="hint-text">Large ZIPs are extracted and indexed as they arrive — keep this tab open.</p>
              </div>
            )}

            {error && <div className="inline-error"><X size={15} /> {error}</div>}
          </>
        )}

        {result && (
          <div className="upload-result">
            <div className="upload-result-icon"><CheckCircle2 /></div>
            <h3>{result.scanned ? 'Inbox scanned' : result.files_added === 0 && result.duplicates > 0 ? 'Duplicates skipped' : 'Upload complete'}</h3>
            <p>
              {result.files_added ? `${plural(result.files_added, 'file')} added and indexed.` : 'No new files were added.'}
              {result.duplicates ? ` ${plural(result.duplicates, 'duplicate')} skipped (SHA-256 match).` : ''}
              {result.skipped ? ` ${plural(result.skipped, 'item')} skipped.` : ''}
            </p>
            {result.removed_empty_packs > 0 && <p className="hint-text">No empty archive pack was left behind in your Library.</p>}
            {result.files_added > 0 && <p className="hint-text">Atlas suggested a Unit or Inbox (General) for each new file. Confirm or keep them in Library.</p>}
            {result.notes?.length > 0 && (
              <div className="upload-notes">
                {result.notes.slice(0, 6).map((n: string, i: number) => <div key={i}>• {n}</div>)}
              </div>
            )}
          </div>
        )}

        <div className="inbox-panel">
          <div className="inbox-panel-icon"><Folder /></div>
          <div className="inbox-panel-body">
            <strong>Bulk upload? Use the inbox folder</strong>
            <p>Drop ZIPs or whole folders straight into <code>{inboxPath || 'atlas/data/materials'}</code>, then let Atlas ingest them. Originals stay untouched.</p>
          </div>
          <div className="inbox-panel-actions">
            <button className="icon-btn" title="Copy inbox path" onClick={() => { navigator.clipboard?.writeText(inboxPath); toast('Inbox path copied') }}><Copy /></button>
            <button className="btn btn-secondary btn-sm" onClick={scanInbox} disabled={scanning || busy}>{scanning ? <Loader2 className="spin" /> : <FolderOpen />} Scan inbox</button>
          </div>
        </div>
      </div>
      <div className="modal-foot">
        {result ? (
          <>
            <button className="btn btn-ghost" onClick={() => { setResult(null); setItems([]) }}>Upload more</button>
            <button className="btn btn-primary" onClick={() => { close(); navigate('/library') }}>Review in Library</button>
          </>
        ) : (
          <>
            <span className="modal-foot-note">Up to 5 GB total · original files stay untouched</span>
            <button className="btn btn-ghost" onClick={close} disabled={busy}>Cancel</button>
            <button className="btn btn-primary" onClick={startUpload} disabled={!items.length || busy || checkingHashes}>
              {busy ? <Loader2 className="spin" /> : <Upload />} {busy ? 'Uploading…' : checkingHashes ? 'Checking…' : newCount === 0 && dupCount > 0 ? 'Skip duplicates' : `Upload ${newCount ? plural(newCount, 'new file') : ''}`}
            </button>
          </>
        )}
      </div>
    </Modal>
  )
}
