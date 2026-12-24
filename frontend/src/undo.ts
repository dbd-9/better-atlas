import { undoRedoAction } from './platform'

// Universal undo/redo history for every plain text field (inputs and textareas), including
// React-controlled fields where the browser's native stack only reverts a single character.
// CodeMirror manages its own history and is skipped automatically (its surface is not an input).

type TextField = HTMLInputElement | HTMLTextAreaElement
type Snapshot = { value: string; start: number | null; end: number | null }
type FieldHistory = { stack: Snapshot[]; index: number; lastClass: string; lastTime: number }

const TEXT_INPUT_TYPES = new Set(['text', 'search', 'url', 'tel', 'email', 'password', 'number'])
const MERGE_WINDOW_MS = 800
const MAX_HISTORY = 200

let histories = new WeakMap<TextField, FieldHistory>()
let applying = false
let installed = false

function asTextField(target: EventTarget | null): TextField | null {
  if (!(target instanceof HTMLElement)) return null
  if (target instanceof HTMLTextAreaElement) {
    return target.disabled || target.readOnly ? null : target
  }
  if (target instanceof HTMLInputElement) {
    const type = (target.type || 'text').toLowerCase()
    if (!TEXT_INPUT_TYPES.has(type)) return null
    return target.disabled || target.readOnly ? null : target
  }
  return null
}

function selectionOf(el: TextField): { start: number | null; end: number | null } {
  try {
    return { start: el.selectionStart, end: el.selectionEnd }
  } catch {
    return { start: null, end: null }
  }
}

function snapshotOf(el: TextField): Snapshot {
  const sel = selectionOf(el)
  return { value: el.value, start: sel.start, end: sel.end }
}

function freshHistory(snap: Snapshot): FieldHistory {
  return { stack: [snap], index: 0, lastClass: '', lastTime: 0 }
}

/** Return the field's history, resetting it when the value changed programmatically (e.g. a new scenario). */
function historyFor(el: TextField): FieldHistory {
  const cur = snapshotOf(el)
  let h = histories.get(el)
  if (!h || h.stack[h.index].value !== cur.value) {
    h = freshHistory(cur)
    histories.set(el, h)
  } else {
    // Remember where editing starts so Undo returns the caret to the right place.
    h.stack[h.index].start = cur.start
    h.stack[h.index].end = cur.end
  }
  return h
}

function editClass(inputType: string): string {
  if (inputType === 'insertText' || inputType === 'insertCompositionText' || inputType === 'insertLineBreak' || inputType === 'insertParagraph') return 'insert'
  if (inputType === 'deleteContentBackward' || inputType === 'deleteWordBackward'
    || inputType === 'deleteSoftLineBackward' || inputType === 'deleteHardLineBackward') return 'delete-back'
  if (inputType === 'deleteContentForward' || inputType === 'deleteWordForward'
    || inputType === 'deleteSoftLineForward' || inputType === 'deleteHardLineForward') return 'delete-forward'
  return ''
}

function recordInput(el: TextField, inputType: string) {
  const cur = snapshotOf(el)
  const h = histories.get(el)
  if (!h) {
    histories.set(el, freshHistory(cur))
    return
  }
  const active = h.stack[h.index]
  if (active.value === cur.value) {
    // Controlled fields may reject a change (maxLength, clamping) or fire a no-op input event.
    active.start = cur.start
    active.end = cur.end
    return
  }
  const now = Date.now()
  const cls = editClass(inputType)
  const canMerge = cls !== '' && h.index > 0 && h.index === h.stack.length - 1
    && h.lastClass === cls && now - h.lastTime <= MERGE_WINDOW_MS
  if (canMerge) {
    h.stack[h.index] = cur
    h.lastTime = now
    return
  }
  if (h.index < h.stack.length - 1) h.stack = h.stack.slice(0, h.index + 1)
  h.stack.push(cur)
  if (h.stack.length > MAX_HISTORY) h.stack.shift()
  h.index = h.stack.length - 1
  h.lastClass = cls
  h.lastTime = now
}

function setNativeValue(el: TextField, value: string) {
  const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype
  const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set
  if (setter) setter.call(el, value)
  else el.value = value
}

function restoreSelection(el: TextField, start: number | null, end: number | null) {
  if (start == null || end == null) return
  try {
    const max = el.value.length
    const s = Math.max(0, Math.min(max, start))
    const e = Math.max(s, Math.min(max, end))
    el.setSelectionRange(s, e)
  } catch {
    // Some input types (number, email) do not expose a text selection.
  }
}

function applyHistory(el: TextField, action: 'undo' | 'redo'): boolean {
  const h = histories.get(el)
  if (!h) return false
  const current = snapshotOf(el)
  if (h.stack[h.index].value !== current.value) {
    histories.set(el, freshHistory(current))
    return false
  }
  if (action === 'undo') {
    if (h.index <= 0) return false
    h.index -= 1
  } else {
    if (h.index >= h.stack.length - 1) return false
    h.index += 1
  }
  const target = h.stack[h.index]
  h.lastClass = ''
  h.lastTime = 0
  applying = true
  try {
    setNativeValue(el, target.value)
    const event = typeof InputEvent === 'function'
      ? new InputEvent('input', { bubbles: true, inputType: action === 'undo' ? 'historyUndo' : 'historyRedo' })
      : new Event('input', { bubbles: true })
    el.dispatchEvent(event)
  } finally {
    applying = false
  }
  restoreSelection(el, target.start, target.end)
  if (typeof requestAnimationFrame === 'function') {
    requestAnimationFrame(() => {
      if (document.activeElement === el) restoreSelection(el, target.start, target.end)
    })
  }
  return true
}

function onKeyDown(e: KeyboardEvent) {
  const action = undoRedoAction(e)
  if (!action) return
  const el = asTextField(e.target)
  if (!el) return
  // Own the chord for text fields so the browser's per-character native history never fights ours.
  e.preventDefault()
  e.stopPropagation()
  applyHistory(el, action)
}

function onBeforeInput(e: Event) {
  const el = asTextField(e.target)
  if (!el || applying) return
  const inputType = (e as InputEvent).inputType || ''
  if (inputType === 'historyUndo' || inputType === 'historyRedo') {
    // Menu / touch "Undo" actions follow the same history as the keyboard shortcuts.
    e.preventDefault()
    applyHistory(el, inputType === 'historyUndo' ? 'undo' : 'redo')
    return
  }
  historyFor(el)
}

function onInput(e: Event) {
  if (applying) return
  const el = asTextField(e.target)
  if (!el) return
  recordInput(el, (e as InputEvent).inputType || '')
}

function onFocusIn(e: FocusEvent) {
  const el = asTextField(e.target)
  if (el) historyFor(el)
}

/** Install the document-wide text-field undo/redo manager. Safe to call once at startup. */
export function installUndoManager(): () => void {
  if (typeof window === 'undefined' || installed) return () => {}
  installed = true
  window.addEventListener('keydown', onKeyDown, true)
  window.addEventListener('beforeinput', onBeforeInput, true)
  window.addEventListener('input', onInput, false)
  window.addEventListener('focusin', onFocusIn, true)
  return () => {
    installed = false
    histories = new WeakMap<TextField, FieldHistory>()
    window.removeEventListener('keydown', onKeyDown, true)
    window.removeEventListener('beforeinput', onBeforeInput, true)
    window.removeEventListener('input', onInput, false)
    window.removeEventListener('focusin', onFocusIn, true)
  }
}
