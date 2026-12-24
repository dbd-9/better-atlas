import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import * as pdfjsLib from 'pdfjs-dist'
import type { PDFDocumentProxy } from 'pdfjs-dist'
import workerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import {
  BookOpen, CheckCircle2, ChevronLeft, ChevronRight, CornerUpLeft, ExternalLink, FileText, Highlighter, Loader2, Maximize2, MessageSquarePlus, Minimize2, Minus,
  MousePointer2, PenLine, Plus, RotateCw, Scan, StickyNote, Trash2, X,
} from 'lucide-react'
import { cls } from '../utils'
import { usePreferences } from '../preferences'
import {
  resolveActivityAnnotations,
  resolveStepAnnotation,
  type HmAnnotationExt,
  type HmStepExt,
} from './hmUi'
import type { HmActivity, HmAnnotation, HmLesson } from './types'

pdfjsLib.GlobalWorkerOptions.workerSrc = workerSrc

interface Props {
  lesson: HmLesson
  activeActivity: HmActivity
  activeStep?: HmStepExt | null
  annotations: HmAnnotation[]
  onAddAnnotation: (ann: any) => void
  onDeleteAnnotation: (id: string) => void
  onSelectRequirement: (activityId: string, annotation?: HmAnnotation | null) => void
  offlineFileUrl?: string | null
  selectedRequirementId?: string | null
  onOpenActivity?: (activityId: string) => void
  examLocked?: boolean
  initialPage?: number
  view: 'split' | 'full'
  onClose: () => void
  onToggleFull: () => void
}

type Tool = 'inspect' | 'highlight' | 'area' | 'comment' | 'pen' | 'arrow'
type Norm = { x: number; y: number; w: number; h: number }

function rotatePoint(x: number, y: number, rot: number): [number, number] {
  if (rot === 90) return [1 - y, x]
  if (rot === 180) return [1 - x, 1 - y]
  if (rot === 270) return [y, 1 - x]
  return [x, y]
}
function inverseRotatePoint(x: number, y: number, rot: number): [number, number] {
  if (rot === 90) return [y, 1 - x]
  if (rot === 180) return [1 - x, 1 - y]
  if (rot === 270) return [1 - y, x]
  return [x, y]
}
function rotateRect(rect: Norm, rot: number): Norm {
  const r = { x: rect.x, y: rect.y, w: rect.w, h: rect.h }
  if (rot === 90) return { x: 1 - (r.y + r.h), y: r.x, w: r.h, h: r.w }
  if (rot === 180) return { x: 1 - (r.x + r.w), y: 1 - (r.y + r.h), w: r.w, h: r.h }
  if (rot === 270) return { x: r.y, y: 1 - (r.x + r.w), w: r.h, h: r.w }
  return r
}
function inverseRotateRect(rect: Norm, rot: number): Norm {
  const r = { x: rect.x, y: rect.y, w: rect.w, h: rect.h }
  if (rot === 90) return { x: r.y, y: 1 - (r.x + r.w), w: r.h, h: r.w }
  if (rot === 180) return { x: 1 - (r.x + r.w), y: 1 - (r.y + r.h), w: r.w, h: r.h }
  if (rot === 270) return { x: 1 - (r.y + r.h), y: r.x, w: r.h, h: r.w }
  return r
}
function normFromPoints(ax: number, ay: number, bx: number, by: number): Norm {
  const x1 = Math.max(0, Math.min(1, ax)); const y1 = Math.max(0, Math.min(1, ay))
  const x2 = Math.max(0, Math.min(1, bx)); const y2 = Math.max(0, Math.min(1, by))
  return { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1) }
}
function clampNorm(r: Norm): Norm {
  const x1 = Math.max(0, Math.min(1, r.x)); const y1 = Math.max(0, Math.min(1, r.y))
  const x2 = Math.max(0, Math.min(1, r.x + r.w)); const y2 = Math.max(0, Math.min(1, r.y + r.h))
  return { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1) }
}
function mergeLineRects(rects: Norm[]): Norm[] {
  if (rects.length <= 1) return rects
  const sorted = [...rects].sort((a, b) => (Math.abs(a.y - b.y) < 0.008 ? a.x - b.x : a.y - b.y))
  const merged: Norm[] = []
  for (const r of sorted) {
    const prev = merged[merged.length - 1]
    if (
      prev &&
      Math.abs(prev.y - r.y) < 0.008 &&
      Math.abs(prev.h - r.h) < 0.012 &&
      r.x <= prev.x + prev.w + 0.014
    ) {
      const right = Math.max(prev.x + prev.w, r.x + r.w)
      const bottom = Math.max(prev.y + prev.h, r.y + r.h)
      prev.x = Math.min(prev.x, r.x)
      prev.y = Math.min(prev.y, r.y)
      prev.w = right - prev.x
      prev.h = bottom - prev.y
    } else {
      merged.push({ ...r })
    }
  }
  return merged
}
function unionRects(rects: Norm[]): Norm {
  let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
  for (const r of rects) {
    minX = Math.min(minX, r.x)
    minY = Math.min(minY, r.y)
    maxX = Math.max(maxX, r.x + r.w)
    maxY = Math.max(maxY, r.y + r.h)
  }
  return { x: minX, y: minY, w: Math.max(0.005, maxX - minX), h: Math.max(0.005, maxY - minY) }
}

function getAnnRects(ann: HmAnnotationExt): Norm[] {
  if (Array.isArray(ann.rects) && ann.rects.length > 0) return ann.rects.filter(r => r && r.w > 0 && r.h > 0)
  if (ann.rect && ann.rect.w > 0 && ann.rect.h > 0) return [ann.rect]
  return []
}

export default function HmPaperPane({
  lesson, activeActivity, activeStep, annotations, onAddAnnotation, onDeleteAnnotation, onSelectRequirement, offlineFileUrl,
  selectedRequirementId, onOpenActivity, examLocked = false, initialPage = 1, view, onClose, onToggleFull,
}: Props) {
  const { prefs } = usePreferences()
  const paperPrefs = prefs?.paper
  const holdPrefs = prefs?.holdmyhand
  const questionDoc = (lesson.source_docs || []).find(d => d.role === 'question_paper')
  const isGenerated = lesson.source_kind === 'generated'
  const [doc, setDoc] = useState<PDFDocumentProxy | null>(null)
  const [numPages, setNumPages] = useState(0)
  const [pageNum, setPageNum] = useState(() => Math.max(1, Number(initialPage) || 1))
  const [pageInput, setPageInput] = useState(() => String(Math.max(1, Number(initialPage) || 1)))
  const [scaleMode, setScaleMode] = useState<'fit' | 'width' | number>(paperPrefs?.page_fit === 'page' ? 'fit' : 'width')
  const [rotation, setRotation] = useState(0)
  const [containerWidth, setContainerWidth] = useState(0)
  const [containerHeight, setContainerHeight] = useState(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [pageSize, setPageSize] = useState<{ w: number; h: number } | null>(null)
  const [tool, setTool] = useState<Tool>('inspect')
  const [annotateOpen, setAnnotateOpen] = useState(false)
  const [showTeacher, setShowTeacher] = useState(paperPrefs?.show_teacher_layer !== false && holdPrefs?.paper_annotations !== false)
  const [showLearner, setShowLearner] = useState(paperPrefs?.show_learner_layer !== false)
  const [selectedAnn, setSelectedAnn] = useState<HmAnnotationExt | null>(null)
  const [pendingComment, setPendingComment] = useState<{ x: number; y: number; text: string; quote?: string } | null>(null)
  const [draftHighlight, setDraftHighlight] = useState<Norm | null>(null)
  const [draftPath, setDraftPath] = useState<{ x: number; y: number }[] | null>(null)
  const [drawStart, setDrawStart] = useState<{ x: number; y: number } | null>(null)
  const [drawEnd, setDrawEnd] = useState<{ x: number; y: number } | null>(null)
  const [highlightHint, setHighlightHint] = useState('')
  const [hasTextLayer, setHasTextLayer] = useState(true)
  const [manualNavigated, setManualNavigated] = useState(false)
  const [renderedScale, setRenderedScale] = useState(1)

  const containerRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const textLayerRef = useRef<HTMLDivElement>(null)
  const overlayRef = useRef<HTMLDivElement>(null)
  const renderTaskRef = useRef<any>(null)
  const textTaskRef = useRef<any>(null)
  const loadingTaskRef = useRef<any>(null)
  const highlightOriginRef = useRef<{ x: number; y: number; pointerId: number } | null>(null)
  const drawOriginRef = useRef<{ x: number; y: number; pointerId: number } | null>(null)
  const arrowOriginRef = useRef<{ x: number; y: number; pointerId: number } | null>(null)
  const autoScrollRef = useRef(false)
  const lastStepIdRef = useRef<string | null>(null)

  const sourceUrl = offlineFileUrl || questionDoc?.raw_url || ''
  const fontScale = paperPrefs?.font_scale || 1

  // Measure reading area (canvas, text layer and overlay match rendered page size).
  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const update = () => {
      const cs = getComputedStyle(el)
      const padX = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingRight) || 0)
      const padY = (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0)
      setContainerWidth(Math.max(220, el.clientWidth - padX))
      setContainerHeight(Math.max(240, el.clientHeight - padY))
    }
    update()
    const ro = new ResizeObserver(update); ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const cancelDrafts = useCallback(() => {
    highlightOriginRef.current = null; drawOriginRef.current = null; arrowOriginRef.current = null
    setDraftHighlight(null); setDraftPath(null); setDrawStart(null); setDrawEnd(null)
  }, [])

  useEffect(() => {
    if (!examLocked) return
    setSelectedAnn(prev => (prev && prev.layer !== 'learner' ? null : prev))
    setPendingComment(null); cancelDrafts(); setTool('inspect')
  }, [examLocked, cancelDrafts])

  useEffect(() => {
    setTool('inspect'); setSelectedAnn(null); setPendingComment(null); cancelDrafts()
    const startPage = Math.max(1, Number(initialPage) || 1)
    setPageNum(startPage); setPageInput(String(startPage)); setAnnotateOpen(false); setManualNavigated(false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lesson.id, cancelDrafts])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      if (pendingComment || draftHighlight || draftPath || drawStart || tool !== 'inspect') {
        setPendingComment(null); cancelDrafts(); setTool('inspect'); setHighlightHint('')
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [pendingComment, draftHighlight, draftPath, drawStart, tool, cancelDrafts])

  // Load PDF document.
  useEffect(() => {
    if (isGenerated) return
    if (!sourceUrl) { setError(questionDoc?.missing_note || 'The original paper PDF is not available in this profile.'); return }
    let cancelled = false
    setLoading(true); setError(''); setDoc(null); setNumPages(0); setPageSize(null)
    try {
      const task = pdfjsLib.getDocument({ url: sourceUrl, disableAutoFetch: false, withCredentials: false })
      loadingTaskRef.current = task
      task.promise.then((d) => {
        if (cancelled) { d.destroy(); return }
        setDoc(d); setNumPages(d.numPages); setLoading(false); setPageNum(p => Math.max(1, Math.min(d.numPages, p)))
      }).catch((err: any) => {
        if (cancelled) return
        setError(err?.message || 'This PDF could not be opened.'); setLoading(false)
      })
    } catch (err: any) { setError(err?.message || 'This PDF could not be opened.'); setLoading(false) }
    return () => {
      cancelled = true
      try { renderTaskRef.current?.cancel() } catch {}
      try { textTaskRef.current?.cancel() } catch {}
      try { loadingTaskRef.current?.destroy() } catch {}
    }
  }, [sourceUrl, isGenerated, questionDoc?.missing_note])

  // Render canvas + aligned PDF.js TextLayer at exact displayed scale.
  useEffect(() => {
    if (!doc || !containerWidth) return
    let cancelled = false
    doc.getPage(pageNum).then((page) => {
      if (cancelled) return
      const base = page.getViewport({ scale: 1, rotation })
      const nextFitW = containerWidth / base.width
      const nextFitH = containerHeight / base.height
      const nextFit = Math.max(0.2, Math.min(nextFitW, nextFitH))
      const modeScale = scaleMode === 'fit' ? nextFit : scaleMode === 'width' ? nextFitW : scaleMode
      const actual = Math.max(0.15, Math.min(5, modeScale * fontScale))
      setRenderedScale(actual)
      const viewport = page.getViewport({ scale: actual, rotation })
      const canvas = canvasRef.current
      if (!canvas) return
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      const cssW = Math.max(1, Math.round(viewport.width)); const cssH = Math.max(1, Math.round(viewport.height))
      canvas.width = Math.round(cssW * dpr); canvas.height = Math.round(cssH * dpr)
      canvas.style.width = `${cssW}px`; canvas.style.height = `${cssH}px`
      setPageSize({ w: cssW, h: cssH })
      const ctx = canvas.getContext('2d', { alpha: false })
      if (!ctx) return
      ctx.save(); ctx.fillStyle = '#fff'; ctx.fillRect(0, 0, canvas.width, canvas.height); ctx.restore()
      try { renderTaskRef.current?.cancel() } catch {}
      const task = page.render({ canvasContext: ctx, viewport, transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : undefined })
      renderTaskRef.current = task
      task.promise.catch((err: any) => { if (err?.name !== 'RenderingCancelledException' && !cancelled) setError(err?.message || 'Could not render page.') })

      // Render selectable text layer aligned with the rendered canvas.
      const tlEl = textLayerRef.current
      if (tlEl) {
        try { textTaskRef.current?.cancel() } catch {}
        tlEl.innerHTML = ''
        tlEl.style.width = `${cssW}px`
        tlEl.style.height = `${cssH}px`
        tlEl.style.setProperty('--scale-factor', String(viewport.scale))
        tlEl.style.setProperty('--total-scale-factor', String(viewport.scale))
        const TextLayerCtor = (pdfjsLib as any).TextLayer
        if (TextLayerCtor) {
          try {
            const tl = new TextLayerCtor({
              textContentSource: page.streamTextContent(),
              container: tlEl,
              viewport,
            })
            textTaskRef.current = tl
            tl.render().then(() => {
              if (!cancelled) {
                const chars = (tlEl.textContent || '').trim().length
                setHasTextLayer(chars > 0)
              }
            }).catch((err: any) => {
              if (err?.name !== 'AbortException' && err?.name !== 'RenderingCancelledException' && !cancelled) {
                setHasTextLayer(false)
              }
            })
          } catch {
            setHasTextLayer(false)
          }
        } else {
          setHasTextLayer(false)
        }
      }
    }).catch((err: any) => { if (!cancelled) setError(err?.message || 'Could not load page.') })
    return () => {
      cancelled = true
      try { renderTaskRef.current?.cancel() } catch {}
      try { textTaskRef.current?.cancel() } catch {}
    }
  }, [doc, pageNum, scaleMode, rotation, containerWidth, containerHeight, fontScale])

  const goPage = (p: number, isManual = true) => {
    const next = Math.max(1, Math.min(numPages || 1, p))
    cancelDrafts(); setPendingComment(null); setSelectedAnn(null)
    setPageNum(next); setPageInput(String(next))
    if (isManual) setManualNavigated(true)
  }

  const zoomBy = (delta: number) => {
    const target = Math.max(0.35, Math.min(4, renderedScale + delta))
    setScaleMode(target / Math.max(0.1, fontScale))
  }
  const fitWidth = () => setScaleMode('width')
  const fitPage = () => setScaleMode('fit')

  // Shared requirements: uses DeepSeek requirement_ids / shared_activity_ids + legacy Unit 4 p.6-7 fallback.
  const teacherAnns = useMemo(() => ((lesson.annotations || []).filter(a => a.layer !== 'learner') as HmAnnotationExt[]), [lesson.annotations])
  const activeAnns = useMemo(
    () => resolveActivityAnnotations(lesson, activeActivity, activeStep),
    [lesson, activeActivity, activeStep],
  )
  const stepAnn = useMemo(
    () => (examLocked ? null : resolveStepAnnotation(lesson, activeActivity, activeStep)),
    [examLocked, lesson, activeActivity, activeStep],
  )
  const orderedAnns = useMemo(() => {
    const focusId = selectedRequirementId || stepAnn?.id
    if (!focusId) return activeAnns
    return [...activeAnns].sort((a, b) => (a.id === focusId ? -1 : 0) - (b.id === focusId ? -1 : 0))
  }, [activeAnns, selectedRequirementId, stepAnn?.id])
  const learnerAnns = useMemo(() => ((annotations || []).filter(a => a.layer === 'learner') as HmAnnotationExt[]), [annotations])

  // Default to the active step's requirement highlight only; selecting a chip moves focus.
  const focusTeacherId = selectedRequirementId || stepAnn?.id || activeAnns[0]?.id || null
  const pageTeacher = examLocked ? [] : activeAnns.filter(a => Number(a.page) === pageNum && (!focusTeacherId || a.id === focusTeacherId))
  const pageLearner = learnerAnns.filter(a => Number(a.page) === pageNum)

  const focusTeacherAnn = useMemo(
    () => (examLocked ? null : activeAnns.find(a => a.id === focusTeacherId) || null),
    [examLocked, activeAnns, focusTeacherId],
  )

  const scrollToAnn = useCallback((ann: HmAnnotationExt | null) => {
    if (!ann || !containerRef.current || !pageSize) return
    const rects = getAnnRects(ann)
    if (!rects.length) return
    const r = rotateRect(rects[0], rotation)
    const targetY = r.y * pageSize.h
    const el = containerRef.current
    autoScrollRef.current = true
    el.scrollTo({ top: Math.max(0, targetY - el.clientHeight * 0.28), behavior: 'smooth' })
    window.setTimeout(() => { autoScrollRef.current = false }, 450)
  }, [pageSize, rotation])

  const jumpToRequirement = (ann: HmAnnotationExt) => {
    if (examLocked) return
    setManualNavigated(false)
    setPageNum(Number(ann.page)); setPageInput(String(ann.page)); setSelectedAnn(ann)
    onSelectRequirement(ann.activity_id, ann)
    window.setTimeout(() => scrollToAnn(ann), 80)
  }

  // Follow explicit requirement selection.
  useEffect(() => {
    if (!selectedRequirementId || examLocked) return
    const ann = teacherAnns.find(a => a.id === selectedRequirementId)
    if (ann) {
      setManualNavigated(false)
      setPageNum(Number(ann.page)); setPageInput(String(ann.page)); setSelectedAnn(ann); setTool('inspect')
    }
  }, [selectedRequirementId, teacherAnns, examLocked])

  // Gently follow step changes unless the user navigated away manually.
  useEffect(() => {
    if (examLocked || !activeStep?.id || activeStep.id === lastStepIdRef.current) return
    lastStepIdRef.current = activeStep.id
    if (manualNavigated) return
    if (stepAnn && stepAnn.page && stepAnn.page !== pageNum) {
      setPageNum(Number(stepAnn.page)); setPageInput(String(stepAnn.page))
    }
  }, [examLocked, activeStep?.id, stepAnn, pageNum, manualNavigated])

  const backToStep = () => {
    if (!focusTeacherAnn) return
    setManualNavigated(false)
    if (Number(focusTeacherAnn.page) !== pageNum) {
      setPageNum(Number(focusTeacherAnn.page)); setPageInput(String(focusTeacherAnn.page))
    }
    window.setTimeout(() => scrollToAnn(focusTeacherAnn), 100)
  }

  const offStepPage = !examLocked && focusTeacherAnn && Number(focusTeacherAnn.page) !== pageNum

  const relPoint = (e: React.PointerEvent | React.MouseEvent): { x: number; y: number } => {
    const rect = overlayRef.current!.getBoundingClientRect()
    return {
      x: Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)),
      y: Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height)),
    }
  }

  // Native PDF.js text-selection highlighter (runs on mouseup inside TextLayer).
  const captureTextHighlight = () => {
    if (tool !== 'highlight') return
    const tl = textLayerRef.current
    const sel = window.getSelection()
    if (!tl || !sel || sel.isCollapsed || !sel.rangeCount) return
    const range = sel.getRangeAt(0)
    if (!tl.contains(range.commonAncestorContainer)) return
    const quote = sel.toString().replace(/\s+/g, ' ').trim()
    if (quote.length < 1) return

    const layerRect = tl.getBoundingClientRect()
    if (layerRect.width <= 0 || layerRect.height <= 0) return

    const rawRects: Norm[] = []
    for (const cr of Array.from(range.getClientRects())) {
      if (cr.width < 2 || cr.height < 2) continue
      const norm = clampNorm({
        x: (cr.left - layerRect.left) / layerRect.width,
        y: (cr.top - layerRect.top) / layerRect.height,
        w: cr.width / layerRect.width,
        h: cr.height / layerRect.height,
      })
      if (norm.w > 0.003 && norm.h > 0.004) {
        rawRects.push(clampNorm(inverseRotateRect(norm, rotation)))
      }
    }
    const merged = mergeLineRects(rawRects)
    if (!merged.length) return

    const fullText = (tl.textContent || '').replace(/\s+/g, ' ')
    const idx = fullText.indexOf(quote)
    const prefix = idx > 0 ? fullText.slice(Math.max(0, idx - 24), idx).trim() : ''
    const suffix = idx >= 0 ? fullText.slice(idx + quote.length, idx + quote.length + 24).trim() : ''

    onAddAnnotation({
      id: `ann_${Date.now()}`,
      page: pageNum,
      kind: 'highlight',
      rect: unionRects(merged),
      rects: merged,
      quote,
      anchor: { quote, ...(prefix ? { prefix } : {}), ...(suffix ? { suffix } : {}) },
      text: '',
      colour: paperPrefs?.highlighter_colour || '#ffe066',
      layer: 'learner',
    })
    setHighlightHint('')
    try { sel.removeAllRanges() } catch {}
  }

  const onOverlayPointerDown = (e: React.PointerEvent) => {
    if (tool === 'inspect' || tool === 'highlight' || e.button > 0) return
    const p = relPoint(e)
    const target = e.currentTarget as Element
    if (tool === 'area') {
      highlightOriginRef.current = { x: p.x, y: p.y, pointerId: e.pointerId }
      setDraftHighlight({ x: p.x, y: p.y, w: 0, h: 0 })
      target.setPointerCapture?.(e.pointerId)
    } else if (tool === 'pen') {
      drawOriginRef.current = { x: p.x, y: p.y, pointerId: e.pointerId }
      setDraftPath([p]); target.setPointerCapture?.(e.pointerId)
    } else if (tool === 'arrow') {
      arrowOriginRef.current = { x: p.x, y: p.y, pointerId: e.pointerId }
      setDrawStart(p); setDrawEnd(p); target.setPointerCapture?.(e.pointerId)
    } else if (tool === 'comment') {
      const quote = examLocked ? '' : (selectedAnn?.quote || (activeAnns[0]?.quote ?? ''))
      setPendingComment({ x: p.x, y: p.y, text: '', quote })
    }
  }

  const onOverlayPointerMove = (e: React.PointerEvent) => {
    if (tool === 'inspect' || tool === 'highlight') return
    const p = relPoint(e)
    const h = highlightOriginRef.current
    if (h && h.pointerId === e.pointerId) {
      setDraftHighlight(normFromPoints(h.x, h.y, p.x, p.y))
    } else if (drawOriginRef.current && drawOriginRef.current.pointerId === e.pointerId) {
      setDraftPath(prev => prev ? [...prev, p] : prev)
    } else if (arrowOriginRef.current && arrowOriginRef.current.pointerId === e.pointerId) {
      setDrawEnd(p)
    }
  }

  const onOverlayPointerUp = (e: React.PointerEvent) => {
    const p = relPoint(e)
    const h = highlightOriginRef.current
    if (h && h.pointerId === e.pointerId) {
      const norm = normFromPoints(h.x, h.y, p.x, p.y)
      highlightOriginRef.current = null
      if (norm.w > 0.006 && norm.h > 0.002) {
        const pageRect = clampNorm(inverseRotateRect(norm, rotation))
        onAddAnnotation({ id: `ann_${Date.now()}`, page: pageNum, kind: 'highlight', rect: pageRect, quote: selectedAnn?.quote || '', text: '', colour: paperPrefs?.highlighter_colour || '#ffe066', layer: 'learner' })
      }
      setDraftHighlight(null)
    }
    if (drawOriginRef.current && drawOriginRef.current.pointerId === e.pointerId) {
      drawOriginRef.current = null
      if (draftPath && draftPath.length > 2) {
        const points = draftPath.map(pt => { const q = inverseRotatePoint(pt.x, pt.y, rotation); return { x: q[0], y: q[1] } })
        onAddAnnotation({ id: `ann_${Date.now()}`, page: pageNum, kind: 'pen', rect: {}, points, text: '', quote: '', colour: paperPrefs?.pen_colour || '#c0392b', layer: 'learner' })
      }
      setDraftPath(null)
    }
    if (arrowOriginRef.current && arrowOriginRef.current.pointerId === e.pointerId) {
      const a = arrowOriginRef.current
      arrowOriginRef.current = null
      const norm = normFromPoints(a.x, a.y, p.x, p.y)
      if (norm.w > 0.008 || norm.h > 0.008) {
        const pa = inverseRotatePoint(a.x, a.y, rotation); const pb = inverseRotatePoint(p.x, p.y, rotation)
        onAddAnnotation({ id: `ann_${Date.now()}`, page: pageNum, kind: 'arrow', rect: {}, points: [{ x: pa[0], y: pa[1] }, { x: pb[0], y: pb[1] }], text: '', quote: '', colour: paperPrefs?.pen_colour || '#c0392b', layer: 'learner' })
      }
      setDrawStart(null); setDrawEnd(null)
    }
  }

  const onOverlayPointerCancel = (e: React.PointerEvent) => {
    const h = highlightOriginRef.current; const d = drawOriginRef.current; const a = arrowOriginRef.current
    if (h?.pointerId === e.pointerId || d?.pointerId === e.pointerId || a?.pointerId === e.pointerId) cancelDrafts()
  }

  const saveComment = () => {
    if (!pendingComment || !pendingComment.text.trim()) { setPendingComment(null); return }
    const pt = inverseRotatePoint(pendingComment.x, pendingComment.y, rotation)
    onAddAnnotation({ id: `ann_${Date.now()}`, page: pageNum, kind: 'comment', rect: { x: pt[0], y: pt[1], w: 0.02, h: 0.02 }, text: pendingComment.text.trim(), quote: pendingComment.quote || '', colour: paperPrefs?.pen_colour || '#c0392b', layer: 'learner' })
    setPendingComment(null); setTool('inspect')
  }

  const paperTopBar = (
    <div className="hm-paper-top">
      <div className="hm-paper-top-title">
        <FileText size={15} />
        <strong>{isGenerated ? 'Practice booklet' : 'Exam paper'}</strong>
        {!isGenerated && numPages > 0 && <span>Page {pageNum} of {numPages}</span>}
        {examLocked && <span className="hm-paper-exam-note">Teaching highlights hidden in Exam</span>}
      </div>
      <div className="hm-paper-top-actions">
        <button type="button" className="icon-btn" onClick={onToggleFull} title={view === 'full' ? 'Return to split view' : 'Open full-page reading'} aria-label={view === 'full' ? 'Return to split view' : 'Open full-page reading'}>{view === 'full' ? <Minimize2 size={15} /> : <Maximize2 size={15} />}</button>
        <button type="button" className="icon-btn" onClick={onClose} title="Close paper and return to work" aria-label="Close paper"><X size={16} /></button>
      </div>
    </div>
  )

  // Generated booklet: authored booklet facts when present, with a legacy fallback for older packs.
  if (isGenerated) {
    const facts = lesson.facts
    const booklet = facts.booklet as { heading?: string; brief?: string; rules?: string[]; tables?: { title: string; rows: Record<string, any>[] }[]; examples?: { prompt: string; answer: string }[] } | undefined
    const isPracticeFamily = Boolean((lesson as any).practice_family || lesson.family_id && !['u4-typing', 'u3-smart-town'].includes(lesson.family_id))
    return (
      <div className="hm-paper-pane">
        {paperTopBar}
        <div className="hm-paper-scroll">
          <div className="hm-generated-booklet">
            <div className="hm-gb-cover">
              <div className="hm-gb-topline">
                <span>{lesson.paper_code || 'Practice paper'}</span>
                <span>{isPracticeFamily ? `${lesson.family_title || 'Atlas practice'} · Atlas practice paper` : lesson.variant_seed ? `Atlas practice variant ${lesson.variant_seed}` : 'Atlas practice paper'}</span>
              </div>
              <p className="hm-gb-kicker">BTEC Level 3 National in Computing · {lesson.unit_id === 'unit3' ? 'Unit 3' : 'Unit 4'}</p>
              <h3>{lesson.title}</h3>
              <p className="hm-gb-sub">{lesson.subtitle}</p>
              <div className="hm-gb-meta">
                <span>{lesson.total_marks} marks</span>
                <span>{lesson.activities.length} activities</span>
                <span>Part {lesson.unit_id === 'unit3' ? 'A and Part B' : 'A and Part B'}</span>
              </div>
              <div className="hm-gb-warning">Atlas-authored practice paper — not an official Pearson paper. No official examiner report or matched mark scheme applies; checks give Atlas practice feedback only.</div>
            </div>
            <section className="hm-gb-page">
              <h4>{booklet?.heading || 'Set task brief & information'}</h4>
              {booklet ? (
                <>
                  {booklet.brief && <p className="hm-gb-lead">{booklet.brief}</p>}
                  {Array.isArray(booklet.rules) && booklet.rules.length > 0 && (
                    <ul>{booklet.rules.map((r, i) => <li key={i}>{r}</li>)}</ul>
                  )}
                  {Array.isArray(booklet.tables) && booklet.tables.map((table, ti) => (
                    <div key={ti} className="hm-gb-table">
                      <h5>{table.title}</h5>
                      <table>
                        <thead><tr>{Object.keys(table.rows?.[0] || {}).map(k => <th key={k}>{k}</th>)}</tr></thead>
                        <tbody>{(table.rows || []).map((row, ri) => <tr key={ri}>{Object.keys(table.rows[0] || {}).map(k => <td key={k}>{String(row[k] ?? '')}</td>)}</tr>)}</tbody>
                      </table>
                    </div>
                  ))}
                  {Array.isArray(booklet.examples) && booklet.examples.length > 0 && (
                    <div className="hm-gb-examples">
                      <h5>Worked examples</h5>
                      {booklet.examples.map((ex, i) => <p key={i}><strong>{ex.prompt}</strong> {ex.answer}</p>)}
                    </div>
                  )}
                </>
              ) : lesson.unit_id === 'unit4' ? (
                <>
                  <p>A company wants a program to test a user's typing speed and accuracy using a randomly generated group of characters.</p>
                  <ul>
                    <li>Inputs: {facts.inputs?.join(', ')}.</li>
                    <li>Character count limits: <strong>{facts.min_chars}</strong> to <strong>{facts.max_chars}</strong> inclusive (whole numbers only).</li>
                    <li>Processes: {facts.processes?.join('; ')}.</li>
                    <li>Outputs: {facts.outputs?.join('; ')}.</li>
                  </ul>
                </>
              ) : (
                <>
                  <p>{facts.client} wants a smart town technology hub for {facts.company}. Project manager: {facts.project_manager}. Sponsor: {facts.sponsor}.</p>
                  <ul>
                    <li>Start: <strong>{facts.start_date}</strong> · Deadline: <strong>{facts.deadline}</strong> · Budget: <strong>£{Number(facts.budget).toLocaleString('en-GB')}</strong>.</li>
                    <li>Team and hourly rates: {facts.team?.map((t: any) => `${t.name} (${t.role})`).join('; ')}. Senior Network Engineer: £{facts.senior_network_rate}/hour.</li>
                    <li>Part B issues: cabling delayed {facts.part_b_issues?.cabling_delay_days} days; {facts.part_b_issues?.absence}; security delay {facts.part_b_issues?.security_delay_days} days.</li>
                  </ul>
                </>
              )}
              {!isPracticeFamily && lesson.variation_notes?.length > 0 && <div className="hm-gb-variation"><strong>Deliberate changes from the original paper</strong><ul>{lesson.variation_notes.map((n: string, i: number) => <li key={i}>{n}</li>)}</ul></div>}
              <div className="hm-gb-pfooter"><span>{lesson.paper_code || 'Atlas practice'}</span><span>Practice paper — not an official Pearson paper</span></div>
            </section>
            {lesson.activities.map((act, mi) => (
              <section key={act.id} className={cls('hm-gb-page', 'hm-gb-activity', act.id === activeActivity.id && 'active')}>
                <div className="hm-gb-act-head">
                  <span className="hm-gb-part">{act.part || `Part ${String.fromCharCode(65 + (mi > 1 ? 1 : 0))}`}</span>
                  <h4>{act.title}</h4>
                  <span className="hm-gb-marks">{act.marks} marks · {act.advised_minutes} min</span>
                </div>
                <p className="hm-gb-req">{act.requirement}</p>
                {act.brief && <p className="hm-gb-brief">{act.brief}</p>}
                <button type="button" className="btn btn-secondary btn-sm hm-gb-open" onClick={() => onOpenActivity?.(act.id)}>Open {act.short_title} workspace</button>
                <div className="hm-gb-pfooter"><span>{lesson.paper_code || 'Atlas practice'}</span><span>Activity {mi + 1} of {lesson.activities.length}</span></div>
              </section>
            ))}
          </div>
        </div>
        <GeneratedNotes annotations={learnerAnns} activeActivity={activeActivity} onAddAnnotation={onAddAnnotation} onDeleteAnnotation={onDeleteAnnotation} onSelectRequirement={onSelectRequirement} />
      </div>
    )
  }

  const zoomPct = Math.round(renderedScale * 100)

  return (
    <div className="hm-paper-pane">
      {paperTopBar}
      <div className="hm-paper-toolbar">
        <div className="hm-paper-nav">
          <button type="button" className="icon-btn" onClick={() => goPage(pageNum - 1)} disabled={pageNum <= 1 || loading} aria-label="Previous page"><ChevronLeft size={15} /></button>
          <span className="hm-paper-page-control"><input value={pageInput} onChange={(e) => setPageInput(e.target.value.replace(/[^\d]/g, ''))} onKeyDown={(e) => { if (e.key === 'Enter') { const n = parseInt(pageInput, 10); if (!Number.isNaN(n)) goPage(n) } }} onBlur={() => { const n = parseInt(pageInput, 10); if (!Number.isNaN(n)) goPage(n); else setPageInput(String(pageNum)) }} aria-label="Paper page number" /><span>/ {numPages || '–'}</span></span>
          <button type="button" className="icon-btn" onClick={() => goPage(pageNum + 1)} disabled={pageNum >= numPages || loading} aria-label="Next page"><ChevronRight size={15} /></button>
        </div>
        <div className="hm-paper-zoom-controls">
          <button type="button" className="icon-btn" onClick={() => zoomBy(-0.15)} title="Zoom out" aria-label="Zoom out"><Minus size={14} /></button>
          <span className="hm-paper-zoom" aria-live="polite">{zoomPct}%</span>
          <button type="button" className="icon-btn" onClick={() => zoomBy(0.15)} title="Zoom in" aria-label="Zoom in"><Plus size={14} /></button>
          <button type="button" className="icon-btn" onClick={fitWidth} title="Fit width" aria-label="Fit width"><Maximize2 size={14} /></button>
          <button type="button" className="icon-btn" onClick={fitPage} title="Fit whole page" aria-label="Fit whole page"><Minimize2 size={14} /></button>
          <button type="button" className="icon-btn" onClick={() => setRotation(r => (r + 90) % 360)} title="Rotate 90°" aria-label="Rotate page"><RotateCw size={14} /></button>
          {questionDoc?.library_url && <a className="icon-btn" href={questionDoc.library_url} title="Open in Library" aria-label="Open original in Library"><ExternalLink size={14} /></a>}
        </div>
        <button type="button" className={cls('hm-annotate-toggle', annotateOpen && 'active')} onClick={() => { setAnnotateOpen(v => !v); if (annotateOpen) { setTool('inspect'); setHighlightHint(''); cancelDrafts() } }} aria-expanded={annotateOpen}><Highlighter size={14} /> Annotate</button>
      </div>

      {annotateOpen && (
        <div className="hm-annotate-panel">
          <div className="hm-paper-tools" role="toolbar" aria-label="Annotation tools">
            <button type="button" aria-label="Inspect" className={cls('hm-ptool', tool === 'inspect' && 'active')} onClick={() => { setTool('inspect'); setHighlightHint(''); cancelDrafts() }}><MousePointer2 size={14} /><span>Inspect</span></button>
            <button
              type="button" aria-label="Highlight" className={cls('hm-ptool', tool === 'highlight' && 'active')}
              onClick={() => { setTool('highlight'); cancelDrafts(); setHighlightHint(hasTextLayer ? 'Drag across words to highlight them. Use Area for diagrams or scans.' : 'No selectable text on this page — switch to Area to drag a box.') }}
            ><Highlighter size={14} /><span>Highlight</span></button>
            <button type="button" aria-label="Area" className={cls('hm-ptool', tool === 'area' && 'active')} onClick={() => { setTool('area'); cancelDrafts(); setHighlightHint('Drag a rectangle over a diagram, table or scanned region.') }}><Scan size={14} /><span>Area</span></button>
            <button type="button" aria-label="Comment" className={cls('hm-ptool', tool === 'comment' && 'active')} onClick={() => { setTool('comment'); setHighlightHint(''); cancelDrafts() }}><MessageSquarePlus size={14} /><span>Comment</span></button>
            <button type="button" aria-label="Draw" className={cls('hm-ptool', tool === 'pen' && 'active')} onClick={() => { setTool('pen'); setHighlightHint(''); cancelDrafts() }}><PenLine size={14} /><span>Draw</span></button>
            <button type="button" aria-label="Arrow" className={cls('hm-ptool', tool === 'arrow' && 'active')} onClick={() => { setTool('arrow'); setHighlightHint(''); cancelDrafts() }}><Plus size={14} /><span>Arrow</span></button>
          </div>
          <div className="hm-annotate-layers">
            {!examLocked && <button type="button" className={cls('chip', showTeacher && 'active')} onClick={() => setShowTeacher(v => !v)} title="Toggle Atlas teaching highlights">Atlas highlights</button>}
            <button type="button" className={cls('chip', showLearner && 'active')} onClick={() => setShowLearner(v => !v)} title="Toggle my annotations">My notes</button>
          </div>
          {highlightHint && <div className="hm-paper-tool-hint">{highlightHint}</div>}
        </div>
      )}

      {!examLocked && activeAnns.length > 0 && (
        <div className="hm-requirements-strip" aria-label="Current requirements">
          <div className="hm-req-chips">
            {orderedAnns.map(a => (
              <button key={a.id} type="button" className={cls('hm-req-chip', (focusTeacherId === a.id) && 'active')} onClick={() => jumpToRequirement(a)} title={a.explanation}>
                <span>p.{a.page}</span>{a.label}
              </button>
            ))}
          </div>
          {(offStepPage || manualNavigated) && focusTeacherAnn && (
            <button type="button" className="hm-back-to-step" onClick={backToStep} title={`Jump back to p.${focusTeacherAnn.page}`}>
              <CornerUpLeft size={12} /> Back to step (p.{focusTeacherAnn.page})
            </button>
          )}
        </div>
      )}
      {!examLocked && activeAnns.length === 0 && !isGenerated && (
        <div className="hm-requirements-strip hm-requirements-empty"><span className="card-sub">No teaching highlights for this activity. Use My notes for your own annotations.</span></div>
      )}

      <div
        className="hm-paper-scroll"
        ref={containerRef}
        onScroll={() => {
          if (!autoScrollRef.current && !manualNavigated && focusTeacherAnn) {
            setManualNavigated(true)
          }
        }}
      >
        {loading && <div className="hm-paper-loading"><Loader2 className="spin" size={22} /><span>Opening original PDF…</span></div>}
        {error && (
          <div className="hm-paper-error">
            <FileText size={28} />
            <strong>Original PDF unavailable</strong>
            <span>{error}</span>
            {questionDoc?.library_url && <a className="btn btn-secondary btn-sm" href={questionDoc.library_url}><ExternalLink size={13} /> Open in Library</a>}
            <p className="card-sub">The reviewed offline lesson, annotations list and interactive tools remain available. Upload the original paper to the Library to restore the PDF view.</p>
          </div>
        )}
        {!error && (
          <div className="hm-paper-sheet-wrap" style={pageSize ? { width: pageSize.w, height: pageSize.h } : undefined}>
            <div className="hm-paper-sheet" style={pageSize ? { width: pageSize.w, height: pageSize.h } : undefined}>
              <canvas ref={canvasRef} aria-label={`Original paper page ${pageNum} of ${numPages || '?'}`} />

              {/* Translucent highlight & drawing layer (sits beneath text glyphs in Highlight mode) */}
              <div
                ref={overlayRef}
                className={cls('hm-annot-overlay', `tool-${tool}`)}
                onPointerDown={onOverlayPointerDown}
                onPointerMove={onOverlayPointerMove}
                onPointerUp={onOverlayPointerUp}
                onPointerCancel={onOverlayPointerCancel}
                onLostPointerCapture={onOverlayPointerCancel}
                onClick={() => { if (tool === 'inspect') setSelectedAnn(null) }}
                style={{ width: pageSize?.w || '100%', height: pageSize?.h || '100%' }}
              >
                {/* Teacher highlights: amber translucent strips behind glyphs */}
                {showTeacher && !examLocked && pageTeacher.map(ann => {
                  const rects = getAnnRects(ann)
                  return rects.map((raw, ri) => {
                    const r = rotateRect(raw, rotation)
                    return (
                      <button
                        key={`${ann.id}-${ri}`} type="button"
                        className={cls('hm-ann-highlight teacher', selectedAnn?.id === ann.id && 'selected')}
                        style={{ left: `${r.x * 100}%`, top: `${r.y * 100}%`, width: `${r.w * 100}%`, height: `${r.h * 100}%` }}
                        onClick={(e) => { e.stopPropagation(); if (tool === 'inspect') { setSelectedAnn(ann); onSelectRequirement(ann.activity_id, ann) } }}
                        title={`${ann.label} — ${ann.explanation}`}
                        aria-label={ri === 0 ? `Teaching highlight: ${ann.label}` : `${ann.label} (continued)`}
                      />
                    )
                  })
                })}
                {/* Learner highlights (supports both multi-line rects[] and legacy single rect) */}
                {showLearner && pageLearner.map(ann => {
                  if (ann.kind === 'highlight') {
                    const rects = getAnnRects(ann)
                    if (!rects.length) return null
                    return (
                      <React.Fragment key={ann.id}>
                        {rects.map((raw, ri) => {
                          const r = rotateRect(raw, rotation)
                          return (
                            <button
                              key={`${ann.id}-${ri}`} type="button"
                              className={cls('hm-ann-highlight learner', selectedAnn?.id === ann.id && 'selected')}
                              style={{ left: `${r.x * 100}%`, top: `${r.y * 100}%`, width: `${r.w * 100}%`, height: `${r.h * 100}%`, ['--ann-colour' as any]: ann.colour || '#ffd640' }}
                              onClick={(e) => { e.stopPropagation(); if (tool === 'inspect') setSelectedAnn(ann) }}
                              aria-label={ri === 0 ? 'My highlight' : 'My highlight (continued)'}
                            />
                          )
                        })}
                      </React.Fragment>
                    )
                  }
                  if (ann.kind === 'pen' || ann.kind === 'arrow') {
                    const pts = ((ann.points || []) as any[]).map((p: any) => rotatePoint(p.x ?? p[0], p.y ?? p[1], rotation))
                    if (pts.length < 2) return null
                    return (
                      <svg key={ann.id} className="hm-ann-drawing" viewBox="0 0 1 1" preserveAspectRatio="none">
                        {ann.kind === 'arrow'
                          ? <line x1={pts[0][0]} y1={pts[0][1]} x2={pts[pts.length - 1][0]} y2={pts[pts.length - 1][1]} stroke={ann.colour || '#c0392b'} strokeWidth="0.004" markerEnd="url(#hm-ann-arrow-saved)" vectorEffect="non-scaling-stroke" />
                          : <polyline points={pts.map(p => `${p[0]},${p[1]}`).join(' ')} fill="none" stroke={ann.colour || '#c0392b'} strokeWidth="0.0035" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />}
                      </svg>
                    )
                  }
                  if (ann.kind === 'comment') {
                    const pt = rotatePoint(ann.rect?.x ?? 0.5, ann.rect?.y ?? 0.5, rotation)
                    return <button key={ann.id} type="button" className={cls('hm-ann-comment-pin', selectedAnn?.id === ann.id && 'selected')} style={{ left: `${pt[0] * 100}%`, top: `${pt[1] * 100}%`, borderColor: ann.colour || '#c0392b' }} onClick={(e) => { e.stopPropagation(); if (tool === 'inspect') setSelectedAnn(ann) }} title={ann.text} aria-label={`Comment: ${ann.text}`}><StickyNote size={12} /></button>
                  }
                  return null
                })}
                {/* Live drafts */}
                {draftHighlight && <div className="hm-ann-highlight learner drafting" style={{ left: `${draftHighlight.x * 100}%`, top: `${draftHighlight.y * 100}%`, width: `${draftHighlight.w * 100}%`, height: `${draftHighlight.h * 100}%`, ['--ann-colour' as any]: paperPrefs?.highlighter_colour || '#ffd640' }} />}
                {draftPath && draftPath.length > 1 && <svg className="hm-ann-drawing" viewBox="0 0 1 1" preserveAspectRatio="none"><polyline points={draftPath.map(p => `${p.x},${p.y}`).join(' ')} fill="none" stroke={paperPrefs?.pen_colour || '#c0392b'} strokeWidth="0.0035" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" /></svg>}
                {drawStart && drawEnd && <svg className="hm-ann-drawing" viewBox="0 0 1 1" preserveAspectRatio="none"><line x1={drawStart.x} y1={drawStart.y} x2={drawEnd.x} y2={drawEnd.y} stroke={paperPrefs?.pen_colour || '#c0392b'} strokeWidth="0.004" markerEnd="url(#hm-ann-arrow)" vectorEffect="non-scaling-stroke" /></svg>}
                <svg className="hm-ann-defs" viewBox="0 0 1 1" aria-hidden="true"><defs>
                  <marker id="hm-ann-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill={paperPrefs?.pen_colour || '#c0392b'} /></marker>
                  <marker id="hm-ann-arrow-saved" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#c0392b" /></marker>
                </defs></svg>
              </div>

              {/* PDF.js selectable text layer: interactive with I-beam cursor in Highlight mode */}
              <div
                ref={textLayerRef}
                className={cls('textLayer hm-paper-text-layer', tool === 'highlight' && 'selectable')}
                onMouseUp={captureTextHighlight}
                aria-hidden={tool !== 'highlight'}
              />
            </div>
          </div>
        )}
      </div>

      {/* Selected annotation detail / comment composer */}
      {pendingComment && (
        <div className="hm-ann-comment-box">
          <div className="hm-ann-comment-head"><strong><MessageSquarePlus size={14} /> Add comment at this point</strong><button type="button" className="icon-btn" onClick={() => setPendingComment(null)} aria-label="Close comment"><X size={14} /></button></div>
          {pendingComment.quote && <p className="card-sub">Linked quote: “{pendingComment.quote}”</p>}
          <textarea className="input" rows={3} autoFocus value={pendingComment.text} onChange={(e) => setPendingComment({ ...pendingComment, text: e.target.value })} placeholder="Write your note about this requirement, figure or constraint…" />
          <div className="hm-ann-comment-actions"><button type="button" className="btn btn-secondary btn-sm" onClick={() => setPendingComment(null)}>Cancel</button><button type="button" className="btn btn-primary btn-sm" onClick={saveComment}><CheckCircle2 size={13} /> Save note</button></div>
        </div>
      )}
      {selectedAnn && tool === 'inspect' && !pendingComment && (!examLocked || selectedAnn.layer === 'learner') && (
        <div className="hm-ann-detail">
          <div className="hm-ann-detail-head">
            <span className={cls('hm-ann-layer', selectedAnn.layer === 'learner' ? 'learner' : 'teacher')}>{selectedAnn.layer === 'learner' ? 'My annotation' : 'Atlas teaching highlight'} · page {selectedAnn.page}{selectedAnn.label ? ` · ${selectedAnn.label}` : ''}</span>
            <button type="button" className="icon-btn" onClick={() => setSelectedAnn(null)} aria-label="Close annotation detail"><X size={14} /></button>
          </div>
          {selectedAnn.quote && <blockquote>“{selectedAnn.quote}”</blockquote>}
          {selectedAnn.explanation && <p>{selectedAnn.explanation}</p>}
          {selectedAnn.text && <p className="hm-ann-user-text">{selectedAnn.text}</p>}
          <div className="hm-ann-detail-actions">
            {selectedAnn.layer !== 'learner' && onOpenActivity && <button type="button" className="btn btn-primary btn-sm" onClick={() => onOpenActivity(selectedAnn.activity_id)}>Show in answer</button>}
            {selectedAnn.layer === 'learner' && <button type="button" className="btn btn-secondary btn-sm" onClick={() => { onDeleteAnnotation(selectedAnn.id); setSelectedAnn(null) }}><Trash2 size={13} /> Delete annotation</button>}
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => { setTool('comment'); setPendingComment({ x: 0.5, y: 0.5, text: '', quote: selectedAnn.quote || selectedAnn.text }) }}>Add note</button>
          </div>
        </div>
      )}
      {learnerAnns.length > 0 && annotateOpen && tool === 'inspect' && !selectedAnn && (
        <div className="hm-ann-learner-summary"><strong>My annotations ({learnerAnns.length})</strong><div>{learnerAnns.slice(-4).map(a => <button key={a.id} type="button" className="hm-ann-mini" onClick={() => { if (a.page !== pageNum) goPage(a.page); setSelectedAnn(a) }}><span>p.{a.page} · {a.kind}</span>{(a.text || a.quote || '').slice(0, 60)}</button>)}</div></div>
      )}
    </div>
  )
}

function GeneratedNotes({ annotations, activeActivity, onAddAnnotation, onDeleteAnnotation, onSelectRequirement }: { annotations: HmAnnotation[]; activeActivity: HmActivity; onAddAnnotation: (ann: any) => void; onDeleteAnnotation: (id: string) => void; onSelectRequirement: (activityId: string, ann?: HmAnnotation | null) => void }) {
  const [note, setNote] = useState('')
  const add = () => {
    if (!note.trim()) return
    onAddAnnotation({ id: `ann_${Date.now()}`, page: 1, kind: 'comment', rect: { x: 0.5, y: 0.5, w: 0.02, h: 0.02 }, quote: activeActivity.requirement, text: note.trim(), colour: '#c0392b', layer: 'learner', activity_id: activeActivity.id })
    setNote('')
  }
  return (
    <details className="hm-generated-notes">
      <summary><StickyNote size={13} /> My notes on {activeActivity.short_title} {annotations.length > 0 && `(${annotations.length})`}</summary>
      <div className="hm-generated-note-row"><textarea className="input input-sm" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note about this requirement or constraint…" /><button type="button" className="btn btn-primary btn-sm" onClick={add}>Add note</button></div>
      {annotations.map(a => <div key={a.id} className="hm-generated-note"><div><span>p.{a.page} · {a.quote?.slice(0, 70)}</span><p>{a.text}</p></div><button type="button" className="icon-btn" onClick={() => onDeleteAnnotation(a.id)} aria-label="Delete note"><Trash2 size={13} /></button></div>)}
      <button type="button" className="btn btn-secondary btn-sm" onClick={() => onSelectRequirement(activeActivity.id, null)}>Show {activeActivity.short_title} workspace</button>
    </details>
  )
}
