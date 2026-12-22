import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { Check, CheckCircle2, CircleHelp, FilePlus2, Files, Loader2 } from 'lucide-react'
import { get, patch, post, upload } from '../api'
import { droppedFiles, type DroppedFile } from '../drop'
import { unitLabel } from '../utils'
import type { Destination, Imports, Starter, Unit } from './types'

type Props = {
  imports: Imports
  onChange: (data: Imports) => void
  onBusy: (busy: boolean) => void
  busy: boolean
  ai: boolean
  marksOnly?: boolean
}
type Target = Unit | 'auto'

function scrollBehavior(): ScrollBehavior {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
}

function FileRow({ file, busy, confirm }: {
  file: Starter; busy: boolean; confirm: (file: Starter, unit: Destination) => void
}) {
  const pending = file.sort_status === 'pending'
  const [unit, setUnit] = useState(file.unit_id)
  const changed = unit !== file.unit_id
  return (
    <div className="starter-file">
      <div className="starter-file-name">
        <strong title={file.name}>{file.name}</strong>
        <span title={file.sort_reason}>
          {pending ? <CircleHelp size={14} /> : <CheckCircle2 size={14} />}
          {pending ? 'Check unit' : 'Saved'} · {Math.round(file.confidence * 100)}% confidence
        </span>
      </div>
      <div className="starter-file-actions">
        <select aria-label={'Destination for ' + file.name} value={unit} disabled={busy}
          onChange={e => setUnit(e.target.value as Destination)}>
          <option value="unit3">Unit 3</option><option value="unit4">Unit 4</option>
          <option value="inbox">Inbox</option>
        </select>
        {(pending || changed) && <button type="button" className="setup-subtle" disabled={busy}
          aria-label={'Confirm ' + file.name + ' in ' + unitLabel(unit)}
          onClick={() => confirm(file, unit)}><Check size={15} /> Confirm</button>}
      </div>
    </div>
  )
}

export default function StarterFiles({ imports, onChange, onBusy, busy, ai, marksOnly }: Props) {
  const fileInput = useRef<HTMLInputElement>(null)
  const pendingRef = useRef<HTMLDivElement>(null)
  const errorsRef = useRef<HTMLParagraphElement>(null)
  const previousPending = useRef(0)
  const folderInput = useRef<HTMLInputElement>(null)
  const target = useRef<Target>('auto')
  const [active, setActive] = useState<Target | null>(null)
  const [progress, setProgress] = useState('')
  const [errors, setErrors] = useState<string[]>([])
  const [refine, setRefine] = useState(false)
  const [notice, setNotice] = useState('')
  const pending = imports.files.filter(f => f.sort_status === 'pending')
  const saved = imports.files.filter(f => f.sort_status !== 'pending')

  // New uncertain files may be below the fold on small screens — bring the question into view.
  useEffect(() => {
    const grew = pending.length > previousPending.current
    previousPending.current = pending.length
    if (!grew) return
    const id = requestAnimationFrame(() => pendingRef.current?.scrollIntoView({ block: 'nearest', behavior: scrollBehavior() }))
    return () => cancelAnimationFrame(id)
  }, [pending.length])

  useEffect(() => {
    if (!errors.length || pending.length) return
    const id = requestAnimationFrame(() => errorsRef.current?.scrollIntoView({ block: 'nearest', behavior: scrollBehavior() }))
    return () => cancelAnimationFrame(id)
  }, [errors, pending.length])

  const refresh = async () => onChange(await get<Imports>('/setup/imports'))
  const confirm = async (file: Starter, unit: Destination) => {
    onBusy(true)
    try {
      await patch('/library/files/' + file.id, { unit_id: unit, confirm: true })
      await refresh()
    } catch (e) {
      setErrors([e instanceof Error ? e.message : 'Could not update file.'])
    } finally { onBusy(false) }
  }

  const add = async (files: DroppedFile[], destination: Target) => {
    if (!files.length || busy) return
    onBusy(true)
    setNotice('')
    setErrors([])
    const issues: string[] = []
    let duplicates = 0
    try {
      const name = destination === 'auto' ? (marksOnly ? 'Marks reports' : 'Starter files') : unitLabel(destination) + ' starter files'
      const { pack } = await post('/library/packs', { name, kind: 'setup' })
      for (const [i, { file, relPath }] of files.entries()) {
        setProgress('Adding ' + (i + 1) + ' of ' + files.length + ' · ' + file.name)
        const form = new FormData()
        form.append('file', file)
        form.append('rel_path', relPath)
        try {
          const { outcome } = await upload('/library/packs/' + pack.id + '/files', form)
          duplicates += outcome.duplicates
          if (outcome.skipped) issues.push(...outcome.notes)
        } catch (e) { issues.push(file.name + ' · ' + (e instanceof Error ? e.message : 'Could not upload')) }
      }
      setProgress('Sorting your files…')
      await post('/library/packs/' + pack.id + '/finalize?target=' + destination + '&use_ai=' + (refine && ai))
      if (duplicates) setNotice(duplicates + (duplicates === 1 ? ' duplicate skipped.' : ' duplicates skipped.'))
    } catch (e) {
      issues.push(e instanceof Error ? e.message : 'Could not import files.')
    } finally {
      try { await refresh() }
      catch { issues.push('Could not refresh the list. Reload to check your files.') }
      setErrors(issues)
      setProgress('')
      onBusy(false)
    }
  }

  const picker = (dest: Target, label: string) => (
    <button type="button" key={dest} disabled={busy} className={'starter-picker ' + dest + (dest === active ? ' dragging' : '')}
      onClick={() => { target.current = dest; fileInput.current?.click() }}
      onDragOver={e => { e.preventDefault(); setActive(dest) }}
      onDragLeave={() => setActive(null)}
      onDrop={e => { e.preventDefault(); setActive(null); void droppedFiles(e.dataTransfer).then(files => add(files, dest)) }}>
      {dest === 'auto' ? <FilePlus2 size={19} /> : <span className="setup-folder" aria-hidden><i /></span>}
      <span>{label}</span>
    </button>
  )
  const chosen = (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []).map(file => ({ file, relPath: file.webkitRelativePath || file.name }))
    e.target.value = ''
    void add(files, target.current)
  }
  const folderButton = (dest: Target, label: string) => (
    <button type="button" className="setup-subtle" disabled={busy} aria-label={'Choose a folder for ' + label}
      onClick={() => { target.current = dest; folderInput.current?.click() }}>{label}</button>
  )
  const row = (file: Starter) => <FileRow key={file.id + file.unit_id} file={file} busy={busy} confirm={confirm} />

  return (
    <div className={'starter-files' + (marksOnly ? ' marks-upload' : '')}>
      <input ref={fileInput} hidden type="file" multiple aria-label={marksOnly ? 'Marks reports' : 'Starter files'}
        onChange={chosen} />
      {!marksOnly && <input ref={folderInput} hidden type="file" aria-label="Starter folder" onChange={chosen}
        // @ts-expect-error webkitdirectory is non-standard but supported by current browsers
        webkitdirectory="" />}
      {!marksOnly && <div className="starter-folders">
        {picker('unit3', 'Add to Unit 3')}
        {picker('unit4', 'Add to Unit 4')}
      </div>}
      {picker('auto', marksOnly ? 'Import a marks report' : 'Sort a mix of files automatically')}
      {!marksOnly && <div className="starter-folder-row">
        <span>Or choose a folder for</span>
        {folderButton('unit3', 'Unit 3')}{folderButton('unit4', 'Unit 4')}{folderButton('auto', 'Auto-sort')}
      </div>}
      {ai && !marksOnly && <label className="starter-consent"><input type="checkbox" checked={refine} disabled={busy}
        onChange={e => setRefine(e.target.checked)} /> Share names and short excerpts with AI for uncertain files.</label>}
      {progress && <p role="status" className="setup-hint"><Loader2 className="spin" size={16} /> {progress}</p>}
      {notice && <p role="status" className="setup-hint">{notice}</p>}
      {errors.length > 0 && <p ref={errorsRef} role="alert">{errors.join(' ')}</p>}
      {pending.length > 0 && <div className="starter-review" ref={pendingRef}>
        <h2>Confirm {pending.length === 1 ? 'one file' : pending.length + ' files'}</h2>
        <p className="setup-hint">Choose a unit or leave the file in your Inbox.</p>
        {pending.map(row)}
      </div>}
      {saved.length > 0 && !marksOnly && <details className="starter-review">
        <summary><Files size={16} /> {saved.length} {saved.length === 1 ? 'file' : 'files'} in your library</summary>
        {saved.map(row)}
      </details>}
    </div>
  )
}
