import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowRight, CornerUpLeft, Diamond, Flag, Hand, Link2, Maximize, Play, Plus, Redo2, Square, Trash2, Undo2, X, CircleDot,
} from 'lucide-react'
import { cls } from '../utils'
import { usePreferences } from '../preferences'
import { undoRedoAction } from '../platform'
import { traceFlowchart, type TraceEvent } from './flowTrace'
import {
  cleanInlineText,
  humanizeId,
  useHmUiPrefs,
  WatchStepBar,
  type HmStepExt,
} from './hmUi'
import type { HmActivity, HmDepth, HmLesson, HmMode } from './types'

interface FlowNode { id: string; type: string; label: string; x: number; y: number; w: number; h: number }
interface FlowEdge { id: string; from: string; to: string; label?: string; fromSide?: string; toSide?: string }
interface FlowGraph { nodes: FlowNode[]; edges: FlowEdge[]; viewBox?: { w: number; h: number } }
interface Camera { x: number; y: number; k: number }

interface WatchFrame {
  key: string
  visibleNodes: Set<string>
  visibleEdges: Set<string>
  focusNodes: string[]
  focusEdges: string[]
  stepIdx: number
  title: string
  cue: string
  pauseFor?: 'prediction' | 'input' | 'retry' | 'output'
  variables?: Record<string, any>
  outputs?: string[]
  actionLabel: string
}

interface Props {
  lesson: HmLesson
  activity: HmActivity
  mode: HmMode
  value: any
  onChange: (value: any) => void
  onStarterUsed?: () => void
  onSelectNode?: (nodeId: string | null) => void
  highlightNodeId?: string | null
  readOnly?: boolean
  onStepChange?: (stepIdx: number, step?: HmStepExt | null) => void
}

const SHAPES: { type: string; label: string; icon: React.ComponentType<any>; w: number; h: number }[] = [
  { type: 'start', label: 'Start', icon: CircleDot, w: 150, h: 54 },
  { type: 'end', label: 'End', icon: Flag, w: 150, h: 54 },
  { type: 'input', label: 'Input', icon: ArrowRight, w: 260, h: 60 },
  { type: 'output', label: 'Output', icon: ArrowRight, w: 260, h: 60 },
  { type: 'process', label: 'Process', icon: Square, w: 280, h: 62 },
  { type: 'decision', label: 'Decision', icon: Diamond, w: 320, h: 92 },
]

const DEFAULT_VIEW = { w: 1120, h: 1700 }
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))

function clone<T>(v: T): T { return JSON.parse(JSON.stringify(v)) }
function uid(prefix: string) { return `${prefix}_${Math.random().toString(36).slice(2, 8)}` }

function shapePath(n: FlowNode): string | null {
  const { x, y, w, h } = n
  if (n.type === 'decision') {
    const cx = x + w / 2, cy = y + h / 2
    return `M ${cx} ${y} L ${x + w} ${cy} L ${cx} ${y + h} L ${x} ${cy} Z`
  }
  if (n.type === 'start' || n.type === 'end') {
    const r = Math.min(h / 2, w / 2)
    return `M ${x + r} ${y} H ${x + w - r} A ${r} ${r} 0 0 1 ${x + w - r} ${y + h} H ${x + r} A ${r} ${r} 0 0 1 ${x + r} ${y} Z`
  }
  if (n.type === 'input' || n.type === 'output') {
    const s = Math.min(20, Math.round(h * 0.34))
    return `M ${x + s} ${y} H ${x + w} L ${x + w - s} ${y + h} H ${x} Z`
  }
  return null
}

// Wrap and size shape labels so text never clips against slanted parallelogram/diamond borders.
function layoutNodeText(n: FlowNode): { lines: string[]; fontSize: number; lineHeight: number } {
  const rawLines = String(n.label || '').split('\n')
  const safeW = n.type === 'input' || n.type === 'output'
    ? Math.max(110, n.w - 64)
    : n.type === 'decision'
      ? Math.max(110, n.w * 0.56)
      : Math.max(100, n.w - 30)

  const avgChar = 0.56
  let fontSize = n.type === 'decision' ? 14 : 14.5
  const wrap = (fs: number): string[] => {
    const maxChars = Math.max(10, Math.floor(safeW / (fs * avgChar)))
    const out: string[] = []
    for (const para of rawLines) {
      const words = para.split(/\s+/).filter(Boolean)
      if (!words.length) { out.push(''); continue }
      let cur = ''
      for (const word of words) {
        if (!cur) cur = word
        else if (cur.length + 1 + word.length <= maxChars) cur += ' ' + word
        else { out.push(cur); cur = word }
      }
      if (cur) out.push(cur)
    }
    return out
  }

  let lines = wrap(fontSize)
  const maxLines = n.type === 'decision' ? 3 : 2
  while (lines.length > maxLines && fontSize > 11.5) {
    fontSize -= 1
    lines = wrap(fontSize)
  }
  const lineHeight = Math.round(fontSize * 1.26)
  return { lines, fontSize, lineHeight }
}

function sidePoint(n: FlowNode, side: string): [number, number] {
  if (side === 'top') return [n.x + n.w / 2, n.y]
  if (side === 'bottom') return [n.x + n.w / 2, n.y + n.h]
  if (side === 'left') return [n.x, n.y + n.h / 2]
  return [n.x + n.w, n.y + n.h / 2]
}

function autoSides(a: FlowNode, b: FlowNode): [string, string] {
  const acx = a.x + a.w / 2, acy = a.y + a.h / 2, bcx = b.x + b.w / 2, bcy = b.y + b.h / 2
  const dx = bcx - acx, dy = bcy - acy
  if (Math.abs(dy) >= Math.abs(dx) * 0.7) return dy >= 0 ? ['bottom', 'top'] : ['top', 'bottom']
  return dx >= 0 ? ['right', 'left'] : ['left', 'right']
}

function edgePath(a: FlowNode, b: FlowNode, edge: FlowEdge): { d: string; lx: number; ly: number } {
  const [fs, ts] = edge.fromSide && edge.toSide ? [edge.fromSide, edge.toSide] : autoSides(a, b)
  const [x1, y1] = sidePoint(a, fs)
  const [x2, y2] = sidePoint(b, ts)
  const seed = Array.from(String(edge.id)).reduce((sum, ch) => sum + ch.charCodeAt(0), 0)
  const gap = 24 + (seed % 3) * 12
  const isVert = (side: string) => side === 'top' || side === 'bottom'
  const tol = 16

  // 1. Opposite vertical sides: straight when aligned, otherwise one clean Z with minimal turns.
  if (isVert(fs) && isVert(ts) && fs !== ts) {
    if (Math.abs(x1 - x2) <= tol) {
      const xm = (x1 + x2) / 2
      return { d: `M ${xm} ${y1} L ${xm} ${y2}`, lx: xm + 16, ly: (y1 + y2) / 2 - 2 }
    }
    const s = fs === 'bottom' ? 1 : -1
    const p1y = y1 + s * gap, p2y = y2 - s * gap
    const my = (p1y + p2y) / 2
    return { d: `M ${x1} ${y1} L ${x1} ${p1y} L ${x1} ${my} L ${x2} ${my} L ${x2} ${p2y} L ${x2} ${y2}`, lx: (x1 + x2) / 2 + 4, ly: my - 6 }
  }

  // 2. Opposite horizontal sides: straight when aligned, otherwise one clean Z.
  if (!isVert(fs) && !isVert(ts) && fs !== ts) {
    if (Math.abs(y1 - y2) <= tol) {
      const ym = (y1 + y2) / 2
      return { d: `M ${x1} ${ym} L ${x2} ${ym}`, lx: (x1 + x2) / 2, ly: ym - 10 }
    }
    const s = fs === 'right' ? 1 : -1
    const p1x = x1 + s * gap, p2x = x2 - s * gap
    const mx = (p1x + p2x) / 2
    return { d: `M ${x1} ${y1} L ${p1x} ${y1} L ${mx} ${y1} L ${mx} ${y2} L ${p2x} ${y2} L ${x2} ${y2}`, lx: mx, ly: (y1 + y2) / 2 - 6 }
  }

  // 3. Same horizontal side: one clean lane outside both shapes (loop-back / lane exits).
  if (!isVert(fs) && !isVert(ts) && fs === ts) {
    const laneX = fs === 'right' ? Math.max(x1, x2) + gap : Math.min(x1, x2) - gap
    return { d: `M ${x1} ${y1} L ${laneX} ${y1} L ${laneX} ${y2} L ${x2} ${y2}`, lx: laneX + (fs === 'right' ? 2 : -2), ly: (y1 + y2) / 2 - 4 }
  }

  // 4. Same vertical side: one clean lane above or below both shapes.
  if (isVert(fs) && isVert(ts) && fs === ts) {
    const laneY = fs === 'bottom' ? Math.max(y1, y2) + gap : Math.min(y1, y2) - gap
    return { d: `M ${x1} ${y1} L ${x1} ${laneY} L ${x2} ${laneY} L ${x2} ${y2}`, lx: (x1 + x2) / 2, ly: laneY - 6 }
  }

  // 5. Perpendicular sides: one L-shaped turn when the approach is clear, otherwise a short detour.
  if (isVert(fs)) {
    const outsideTarget = ts === 'right' ? x1 >= x2 + 8 : x1 <= x2 - 8
    if (outsideTarget) {
      return { d: `M ${x1} ${y1} L ${x1} ${y2} L ${x2} ${y2}`, lx: (x1 + x2) / 2, ly: y2 - 10 }
    }
    const laneX = x2 + (ts === 'right' ? gap : -gap)
    const my = (y1 + y2) / 2
    return { d: `M ${x1} ${y1} L ${x1} ${my} L ${laneX} ${my} L ${laneX} ${y2} L ${x2} ${y2}`, lx: (x1 + laneX) / 2, ly: my - 6 }
  }
  const outsideTarget = ts === 'bottom' ? y1 >= y2 + 8 : y1 <= y2 - 8
  if (outsideTarget) {
    return { d: `M ${x1} ${y1} L ${x2} ${y1} L ${x2} ${y2}`, lx: (x1 + x2) / 2, ly: y1 - 10 }
  }
  const laneY = y2 + (ts === 'bottom' ? gap : -gap)
  const mx = (x1 + x2) / 2
  return { d: `M ${x1} ${y1} L ${mx} ${y1} L ${mx} ${laneY} L ${x2} ${laneY} L ${x2} ${y2}`, lx: mx, ly: (y1 + laneY) / 2 - 6 }
}

// Map a graph node to the best-matching teaching step index (fallback when DeepSeek frame data is absent).
function mapNodeToStepIdx(nodeId: string, steps: HmStepExt[]): number {
  const n = steps.length
  if (n <= 1) return 0
  const explicit = steps.findIndex(s => s.frame?.node_ids?.includes(nodeId) || s.frame?.active_ids?.includes(nodeId))
  if (explicit >= 0) return explicit
  // Unit 4 typing task semantic mapping
  const kwRules: [RegExp, RegExp][] = [
    [/^(start|first|last|count)$/, /input|name|count|requirement|start/i],
    [/^(num_dec|num_err)$/, /whole|number|integer|numeric|type|validate/i],
    [/^(range_dec|range_err)$/, /range|5|15|bound|limit/i],
    [/^(generate|show)$/, /generat|random|target|display/i],
    [/^(start_timer|attempt|stop_timer|elapsed)$/, /time|timer|elapsed|attempt/i],
    [/^(init|loop_dec|match_dec|inc_correct|inc_pos)$/, /loop|compar|match|position|accura/i],
    [/^(out|end)$/, /output|result|end|finish/i],
  ]
  for (const [idRe, stepRe] of kwRules) {
    if (idRe.test(nodeId)) {
      const idx = steps.findIndex(s => stepRe.test(`${s.title} ${s.goal}`))
      if (idx >= 0) return idx
    }
  }
  return 0
}

// Build behaviour-ordered teaching frames:
// 1. Prefer DeepSeek's explicit step.frame.{node_ids, edge_ids, active_ids} when present.
// 2. Otherwise walk the graph following decisions, errors and retry/loop arrows BEFORE advancing to END.
function buildWatchFrames(flow: FlowGraph, steps: HmStepExt[]): WatchFrame[] {
  const nodes = flow.nodes || []
  const edges = flow.edges || []
  if (!nodes.length) return []

  const nodeMap = new Map(nodes.map(n => [n.id, n]))
  const hasExplicitFrames = steps.some(s => (s.frame?.node_ids?.length || 0) > 0 || (s.frame?.edge_ids?.length || 0) > 0)

  if (hasExplicitFrames) {
    const cumNodes = new Set<string>()
    const cumEdges = new Set<string>()
    return steps.map((s, idx) => {
      const f = s.frame || {}
      const prevEdges = new Set(cumEdges)
      for (const nid of f.node_ids || []) if (nodeMap.has(nid)) cumNodes.add(nid)
      for (const eid of f.edge_ids || []) if (edges.some(e => e.id === eid)) cumEdges.add(eid)
      const activeIds = f.active_ids || []
      const activeNodeIds = activeIds.filter(id => nodeMap.has(id))
      const activeEdgeIds = activeIds.filter(id => edges.some(e => e.id === id))
      const focusEdges = activeEdgeIds.length ? activeEdgeIds : (f.edge_ids || []).filter(id => edges.some(e => e.id === id) && !prevEdges.has(id))
      const focusNodes = Array.from(new Set([
        ...activeNodeIds,
        ...activeEdgeIds.flatMap(id => { const e = edges.find(x => x.id === id); return e ? [e.from, e.to] : [] }),
      ])).filter(id => nodeMap.has(id))
      if (!focusNodes.length) {
        const visibleNow = (f.node_ids || []).filter(id => nodeMap.has(id))
        if (visibleNow.length) focusNodes.push(visibleNow[visibleNow.length - 1])
      }
      return {
        key: s.id || `step-${idx}`,
        visibleNodes: new Set(cumNodes),
        visibleEdges: new Set(cumEdges),
        focusNodes,
        focusEdges,
        stepIdx: idx,
        title: s.title,
        cue: cleanInlineText(f.focus_label || s.demonstration?.summary || s.goal || s.why),
        pauseFor: s.pause_for,
        variables: f.variables,
        outputs: f.outputs,
        actionLabel: cleanInlineText(f.focus_label || s.title),
      }
    })
  }

  // Behavioural graph walk (DFS prioritising error/retry/loop branches before moving towards END).
  const outByFrom = new Map<string, FlowEdge[]>()
  for (const e of edges) {
    const arr = outByFrom.get(e.from) || []
    arr.push(e)
    outByFrom.set(e.from, arr)
  }

  const startNode = nodes.find(n => n.type === 'start') || nodes[0]
  const visN = new Set<string>()
  const visE = new Set<string>()
  const frames: WatchFrame[] = []

  const pushFrame = (
    focusNodeIds: string[],
    focusEdgeIds: string[],
    actionLabel: string,
    cue?: string,
    pauseFor?: WatchFrame['pauseFor'],
  ) => {
    const primary = focusNodeIds[0] || ''
    const stepIdx = mapNodeToStepIdx(primary, steps)
    const step = steps[stepIdx] || steps[0]
    frames.push({
      key: `f-${frames.length}-${primary || focusEdgeIds[0] || 'step'}`,
      visibleNodes: new Set(visN),
      visibleEdges: new Set(visE),
      focusNodes: focusNodeIds,
      focusEdges: focusEdgeIds,
      stepIdx,
      title: step?.title || humanizeId(primary),
      cue: cleanInlineText(cue || actionLabel || step?.goal || ''),
      pauseFor,
      actionLabel: cleanInlineText(actionLabel),
    })
  }

  const scoreOutEdge = (e: FlowEdge): number => {
    const target = nodeMap.get(e.to)
    const lbl = (e.label || '').toLowerCase()
    if (target?.type === 'end') return 90
    if (/no|invalid|error|retry|false/.test(lbl)) return 5
    if (target && /err|invalid/.test(target.id)) return 6
    if (target && visN.has(target.id)) return 10 // close retry/loop arrows right away!
    if (/yes|valid|true/.test(lbl)) return 20
    return 15
  }

  const dfs = (nodeId: string) => {
    const node = nodeMap.get(nodeId)
    if (!node) return
    if (visN.has(nodeId)) return
    visN.add(nodeId)
    const isEnd = node.type === 'end'
    const cleanLbl = node.label.replace(/\n/g, ' ')
    const isDecision = node.type === 'decision'
    const isError = /err/i.test(node.id)
    const defaultCue = node.type === 'start'
      ? 'Every flowchart starts with one START oval.'
      : node.type === 'input'
        ? `Collect this input from the user: ${cleanLbl}.`
        : node.type === 'output'
          ? (isError ? `Tell the user what went wrong, then send them back to try again.` : `Show this message or result: ${cleanLbl}.`)
          : isDecision
            ? `Ask a yes/no question: ${cleanLbl}. Follow the error path first to see how bad input is handled.`
            : isEnd
              ? 'All branches and loops are complete. Now the chart reaches END.'
              : `Run this step: ${cleanLbl}.`
    pushFrame(
      [nodeId],
      [],
      node.type === 'start' ? 'Start the flowchart' : cleanLbl,
      defaultCue,
      isDecision ? 'prediction' : node.type === 'input' ? 'input' : node.type === 'output' ? 'output' : undefined,
    )

    if (isEnd) return
    const outs = [...(outByFrom.get(nodeId) || [])].sort((a, b) => scoreOutEdge(a) - scoreOutEdge(b))
    for (const e of outs) {
      if (visE.has(e.id)) continue
      const target = nodeMap.get(e.to)
      if (!target) continue

      // Retry / loop back-edge to an already-visible node: reveal arrow immediately and frame both nodes!
      if (visN.has(e.to)) {
        visE.add(e.id)
        const targetLbl = target.label.replace(/\n/g, ' ')
        const isRetry = target.type === 'input' || /count/.test(e.to)
        pushFrame(
          [nodeId, e.to],
          [e.id],
          `Loop back: ${cleanLbl} → ${targetLbl}`,
          isRetry
            ? `Don't stop at the error message — connect back to ${targetLbl} so the user can try again.`
            : `Repeat the check by looping back to ${targetLbl}.`,
          'retry',
        )
        continue
      }

      // Forward edge to an unvisited node (defer END until all other nodes are shown)
      if (target.type === 'end') continue
      visE.add(e.id)
      const edgeLbl = e.label ? ` (${e.label})` : ''
      const tgtClean = target.label.replace(/\n/g, ' ')
      visN.add(e.to)
      const firstIsInput = node.type === 'start' && target.type === 'input'
      pushFrame(
        [nodeId, e.to],
        [e.id],
        firstIsInput ? `Add ${tgtClean}` : `${e.label ? e.label + ' branch: ' : ''}${tgtClean}`,
        firstIsInput
          ? `Connect START to ${tgtClean}.`
          : `Follow${edgeLbl} arrow to ${tgtClean}.`,
        /err/i.test(target.id) ? 'output' : target.type === 'decision' ? 'prediction' : undefined,
      )
      // Explore children of e.to right away so branches & retries finish before continuing
      const nextOuts = [...(outByFrom.get(e.to) || [])].sort((a, b) => scoreOutEdge(a) - scoreOutEdge(b))
      for (const ne of nextOuts) {
        if (visE.has(ne.id)) continue
        const nt = nodeMap.get(ne.to)
        if (!nt) continue
        if (visN.has(ne.to)) {
          visE.add(ne.id)
          const isRetry = nt.type === 'input' || /count/.test(ne.to)
          pushFrame(
            [e.to, ne.to],
            [ne.id],
            `Loop back to ${nt.label.replace(/\n/g, ' ')}`,
            isRetry
              ? `After the error, loop back to ${nt.label.replace(/\n/g, ' ')} so invalid input never ends the program.`
              : `Return to ${nt.label.replace(/\n/g, ' ')} to repeat for the next character.`,
            'retry',
          )
        } else if (nt.type !== 'end') {
          visE.add(ne.id)
          dfs(ne.to)
        }
      }
    }
  }

  dfs(startNode.id)

  // Connect any remaining non-END nodes (defensive for disconnected subgraphs)
  for (const n of nodes) {
    if (n.type === 'end' || visN.has(n.id)) continue
    dfs(n.id)
  }

  // Reveal any remaining edges except END edges
  for (const e of edges) {
    const target = nodeMap.get(e.to)
    if (!target || target.type === 'end' || visE.has(e.id)) continue
    visE.add(e.id)
    visN.add(e.from); visN.add(e.to)
    pushFrame(
      [e.from, e.to],
      [e.id],
      `Connect ${humanizeId(e.from)} → ${humanizeId(e.to)}`,
      `Link ${nodeMap.get(e.from)?.label.replace(/\n/g, ' ')} to ${target.label.replace(/\n/g, ' ')}.`,
    )
  }

  // Finally reveal END nodes and their incoming edges!
  for (const endNode of nodes.filter(n => n.type === 'end')) {
    const inEdges = edges.filter(e => e.to === endNode.id && !visE.has(e.id))
    for (const e of inEdges) visE.add(e.id)
    visN.add(endNode.id)
    pushFrame(
      [endNode.id, ...inEdges.map(e => e.from)],
      inEdges.map(e => e.id),
      'Finish at END',
      'Now that every error retries and the loop finishes, connect to END.',
      'output',
    )
  }

  return frames
}

export default function HmFlowchart({
  lesson, activity, mode, value, onChange, onStarterUsed, onSelectNode, highlightNodeId, readOnly, onStepChange,
}: Props) {
  const { prefs, device } = usePreferences()
  const [uiPrefs] = useHmUiPrefs()
  const worked: FlowGraph = (activity.worked?.flowchart || { nodes: [], edges: [] }) as FlowGraph
  const [selected, setSelected] = useState<{ type: 'node' | 'edge'; id: string } | null>(null)
  const [tool, setTool] = useState<'select' | 'connect'>('select')
  const [connectFrom, setConnectFrom] = useState<string | null>(null)
  const [connectFromSide, setConnectFromSide] = useState<string | null>(null)
  const [linkDrag, setLinkDrag] = useState<{ fromId: string; fromSide: string; x: number; y: number; targetId: string | null; targetSide: string | null } | null>(null)
  const linkDragRef = useRef<typeof linkDrag>(null); linkDragRef.current = linkDrag
  const [history, setHistory] = useState<FlowGraph[]>([])
  const [future, setFuture] = useState<FlowGraph[]>([])
  const [traceOpen, setTraceOpen] = useState(false)
  const typingMin = Number.isFinite(Number(lesson.facts.min_chars)) ? Number(lesson.facts.min_chars) : 5
  const typingMax = Number.isFinite(Number(lesson.facts.max_chars)) ? Number(lesson.facts.max_chars) : 15
  const isTypingFlow = Number.isFinite(Number(lesson.facts.min_chars)) && Number.isFinite(Number(lesson.facts.max_chars))
  const [traceInput, setTraceInput] = useState({
    countRaw: String(typingMin - 1),
    count2Raw: String(typingMin),
    attempt: 'ABXDY',
    target: 'ABCDE',
  })
  const [traceEvents, setTraceEvents] = useState<TraceEvent[] | null>(null)
  const [traceIdx, setTraceIdx] = useState(0)
  const [traceError, setTraceError] = useState('')
  const [traceOutputs, setTraceOutputs] = useState<string[]>([])
  const [traceVars, setTraceVars] = useState<Record<string, any>>({})
  const [watchIndex, setWatchIndex] = useState(0)
  const [watchPlaying, setWatchPlaying] = useState(false)
  const [watchSpeed, setWatchSpeed] = useState<number>(prefs?.holdmyhand?.demo_speed || 1)
  const [watchWhy, setWatchWhy] = useState(false)
  const [replayKey, setReplayKey] = useState(0)
  const [cam, setCam] = useState<Camera>({ x: 40, y: 40, k: 1 })
  const [size, setSize] = useState({ w: 800, h: 520 })
  const [interacting, setInteracting] = useState(false)
  const [userMovedCamera, setUserMovedCamera] = useState(false)

  const wrapRef = useRef<HTMLDivElement>(null)
  const svgRef = useRef<SVGSVGElement>(null)
  const camRef = useRef(cam); camRef.current = cam
  const sizeRef = useRef(size); sizeRef.current = size
  const dragRef = useRef<{ id: string; startX: number; startY: number; nx: number; ny: number; k: number; before: FlowGraph; moved: boolean } | null>(null)
  const panRef = useRef<{ pointerId: number; startX: number; startY: number; camX: number; camY: number; moved: boolean } | null>(null)
  const manualCameraRef = useRef(false)
  const didInitRef = useRef(false)
  const graphRef = useRef<FlowGraph>({ nodes: [], edges: [] })

  const depth = (prefs?.holdmyhand?.explanation_depth || 'standard') as HmDepth
  const manualStepping = !!prefs?.holdmyhand?.manual_stepping
  const grid = prefs?.gantt?.flowchart_grid || 10
  const reduceMotion = device.reduced_motion

  const isWatch = mode === 'watch'
  const editable = !isWatch && !readOnly
  const graph: FlowGraph = useMemo(() => {
    if (isWatch) return clone(worked)
    const v = value?.flowchart || value
    if (v && Array.isArray(v.nodes)) return { nodes: v.nodes, edges: v.edges || [], viewBox: v.viewBox || worked.viewBox || DEFAULT_VIEW }
    return { nodes: [], edges: [], viewBox: worked.viewBox || DEFAULT_VIEW }
  }, [isWatch, value, worked])
  graphRef.current = graph

  const wrapGraph = useCallback((next: FlowGraph) => ({ ...(value && typeof value === 'object' && !value.flowchart ? value : {}), flowchart: next }), [value])
  const stepsExt = (activity.steps || []) as HmStepExt[]
  const frames = useMemo(() => buildWatchFrames(worked, stepsExt), [worked, stepsExt])
  const activeFrame: WatchFrame | null = isWatch && frames.length ? frames[Math.min(watchIndex, frames.length - 1)] : null
  const watchStep = activeFrame ? (stepsExt[activeFrame.stepIdx] || stepsExt[0]) : stepsExt[0]

  const visibleNodes = isWatch && activeFrame ? graph.nodes.filter(n => activeFrame.visibleNodes.has(n.id)) : graph.nodes
  const visibleEdges = isWatch && activeFrame ? graph.edges.filter(e => activeFrame.visibleEdges.has(e.id)) : graph.edges
  const nodeById = useMemo(() => new Map(graph.nodes.map(n => [n.id, n])), [graph.nodes])

  useEffect(() => {
    if (isWatch && activeFrame) onStepChange?.(activeFrame.stepIdx, watchStep)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isWatch, activeFrame?.stepIdx, watchStep?.id])

  const applyCamera = useCallback((next: Camera) => { setCam(next); camRef.current = next }, [])

  const fitDrawing = useCallback((override?: FlowGraph, manual = true) => {
    if (manual) { manualCameraRef.current = true; setUserMovedCamera(true) }
    const g = override || graphRef.current
    const { w, h } = sizeRef.current
    if (!g.nodes.length) {
      const k = 1
      applyCamera({ k, x: w / 2 - 380 * k, y: Math.max(40, h / 2 - 190 * k) })
      return
    }
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
    for (const n of g.nodes) { minX = Math.min(minX, n.x); minY = Math.min(minY, n.y); maxX = Math.max(maxX, n.x + n.w); maxY = Math.max(maxY, n.y + n.h) }
    const pad = 84
    minX -= pad; minY -= pad; maxX += pad; maxY += pad
    const bw = Math.max(120, maxX - minX), bh = Math.max(120, maxY - minY)
    const margin = 22
    const k = clamp(Math.min((w - margin * 2) / bw, (h - margin * 2) / bh), 0.16, 1.25)
    applyCamera({ k, x: (w - bw * k) / 2 - minX * k, y: (h - bh * k) / 2 - minY * k })
  }, [applyCamera])

  const frameNodes = useCallback((nodeIds: string[]) => {
    const { w, h } = sizeRef.current
    const targets = nodeIds.map(id => graphRef.current.nodes.find(n => n.id === id)).filter(Boolean) as FlowNode[]
    if (!targets.length) return
    let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity
    for (const n of targets) {
      minX = Math.min(minX, n.x)
      minY = Math.min(minY, n.y)
      maxX = Math.max(maxX, n.x + n.w)
      maxY = Math.max(maxY, n.y + n.h)
    }
    const padX = w < 520 ? 36 : 104
    const padY = w < 520 ? 44 : 92
    minX -= padX; minY -= padY; maxX += padX; maxY += padY
    const bw = Math.max(160, maxX - minX), bh = Math.max(100, maxY - minY)
    const k = clamp(Math.min((w - 28) / bw, (h - 28) / bh, w < 520 ? 0.86 : 0.92), 0.3, 1.0)
    applyCamera({ k, x: w / 2 - ((minX + maxX) / 2) * k, y: h / 2 - ((minY + maxY) / 2) * k })
  }, [applyCamera])

  const centreSelection = useCallback(() => {
    const sel = selected
    if (sel?.type === 'node') {
      frameNodes([sel.id]); manualCameraRef.current = true; setUserMovedCamera(true); return
    }
    if (sel?.type === 'edge') {
      const e = graphRef.current.edges.find(x => x.id === sel.id)
      if (e) { frameNodes([e.from, e.to]); manualCameraRef.current = true; setUserMovedCamera(true); return }
    }
    if (isWatch && activeFrame?.focusNodes.length) {
      manualCameraRef.current = false; setUserMovedCamera(false)
      frameNodes(activeFrame.focusNodes)
      return
    }
    if (graphRef.current.nodes.length) { fitDrawing(undefined, true); return }
    const { w, h } = sizeRef.current
    manualCameraRef.current = true; setUserMovedCamera(true)
    applyCamera({ k: 1, x: w / 2 - 380, y: h / 2 - 190 })
  }, [selected, isWatch, activeFrame, frameNodes, fitDrawing, applyCamera])

  // Measure canvas area and keep the world centre stable across resizes.
  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const update = () => {
      const rect = el.getBoundingClientRect()
      const w = Math.max(260, Math.floor(rect.width)); const h = Math.max(280, Math.floor(rect.height))
      const prev = sizeRef.current
      setSize({ w, h }); sizeRef.current = { w, h }
      if (!didInitRef.current) { didInitRef.current = true; return }
      if (prev.w && prev.h && (prev.w !== w || prev.h !== h)) {
        if (isWatch && !manualCameraRef.current && activeFrame?.focusNodes.length) {
          frameNodes(activeFrame.focusNodes)
        } else {
          const c = camRef.current
          const worldCx = (prev.w / 2 - c.x) / c.k; const worldCy = (prev.h / 2 - c.y) / c.k
          applyCamera({ k: c.k, x: w / 2 - worldCx * c.k, y: h / 2 - worldCy * c.k })
        }
      }
    }
    update()
    const ro = new ResizeObserver(update); ro.observe(el)
    return () => ro.disconnect()
  }, [applyCamera, frameNodes, isWatch, activeFrame])

  // Reset on lesson/activity switch
  useEffect(() => {
    setWatchIndex(0); setWatchPlaying(false); setWatchWhy(false); setReplayKey(k => k + 1); setSelected(null); setTraceEvents(null); setTraceOpen(false)
    setHistory([]); setFuture([]); setTool('select'); setConnectFrom(null); setConnectFromSide(null); linkDragRef.current = null; setLinkDrag(null)
    manualCameraRef.current = false; setUserMovedCamera(false); didInitRef.current = false
  }, [activity.id, lesson.id])

  // Initial camera once size ready
  useEffect(() => {
    if (didInitRef.current || size.w <= 260) return
    didInitRef.current = true
    manualCameraRef.current = false; setUserMovedCamera(false)
    if (!isWatch) {
      if (graphRef.current.nodes.length) {
        const first = graphRef.current.nodes.find(n => n.id === highlightNodeId) || graphRef.current.nodes[0]
        frameNodes([first.id])
      } else {
        applyCamera({ k: 1, x: size.w / 2 - 380, y: Math.max(30, size.h / 2 - 190) })
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [size.w, size.h, isWatch, activity.id])

  // Auto-play Watch frames
  useEffect(() => {
    if (!isWatch || !watchPlaying) return
    if (watchIndex >= frames.length - 1) { setWatchPlaying(false); return }
    const delay = Math.max(220, (manualStepping ? 1600 : 1050) / watchSpeed)
    const t = window.setTimeout(() => setWatchIndex(i => Math.min(frames.length - 1, i + 1)), delay)
    return () => window.clearTimeout(t)
  }, [isWatch, watchPlaying, watchIndex, frames.length, watchSpeed, manualStepping, replayKey])

  // Auto-frame active Watch nodes (and their decision/branch/return loop together!)
  useEffect(() => {
    if (!isWatch || !activeFrame || !uiPrefs.autoFollow || manualCameraRef.current || size.w <= 260) return
    frameNodes(activeFrame.focusNodes)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isWatch, watchIndex, frames, size.w, size.h, uiPrefs.autoFollow])

  const returnToStepCamera = () => {
    manualCameraRef.current = false
    setUserMovedCamera(false)
    if (activeFrame?.focusNodes.length) frameNodes(activeFrame.focusNodes)
  }

  const commitGraph = (next: FlowGraph) => {
    if (!editable) return
    setHistory(h => [...h.slice(-29), clone(graph)])
    setFuture([])
    onChange(wrapGraph(next))
  }

  const undo = () => {
    if (!editable || !history.length) return
    const prev = history[history.length - 1]
    setFuture(f => [...f, clone(graph)])
    setHistory(h => h.slice(0, -1))
    onChange(wrapGraph(prev))
  }
  const redo = () => {
    if (!editable || !future.length) return
    const next = future[future.length - 1]
    setHistory(h => [...h, clone(graph)])
    setFuture(f => f.slice(0, -1))
    onChange(wrapGraph(next))
  }

  const connectNodes = (fromId: string, toId: string, fromSide?: string, toSide?: string) => {
    if (!editable || fromId === toId) return
    const current = graphRef.current
    const existing = current.edges.find(e => e.from === fromId && e.to === toId)
    if (existing) { setSelected({ type: 'edge', id: existing.id }); setConnectFrom(null); setConnectFromSide(null); setTool('select'); return }
    const existingOut = current.edges.filter(x => x.from === fromId)
    const fromNode = current.nodes.find(x => x.id === fromId)
    const label = fromNode?.type === 'decision' ? (existingOut.some(x => /yes/i.test(x.label || '')) ? (existingOut.some(x => /no/i.test(x.label || '')) ? '' : 'No') : 'Yes') : ''
    const edge: FlowEdge = { id: uid('e'), from: fromId, to: toId, label, ...(fromSide ? { fromSide } : {}), ...(toSide ? { toSide } : {}) }
    commitGraph({ ...current, edges: [...current.edges, edge] })
    setSelected({ type: 'edge', id: edge.id }); setConnectFrom(null); setConnectFromSide(null); setTool('select')
  }

  const nearestPort = (n: FlowNode, wx: number, wy: number): string => {
    let best = 'top'; let bestD = Infinity
    for (const side of ['top', 'right', 'bottom', 'left']) {
      const pt = sidePoint(n, side)
      const d = Math.hypot(wx - pt[0], wy - pt[1])
      if (d < bestD) { bestD = d; best = side }
    }
    return best
  }

  const startPortConnect = (e: React.PointerEvent, n: FlowNode, side: string) => {
    if (!editable) return
    e.stopPropagation(); e.preventDefault()
    const start = sidePoint(n, side)
    const initial = { fromId: n.id, fromSide: side, x: start[0], y: start[1], targetId: null as string | null, targetSide: null as string | null }
    linkDragRef.current = initial; setLinkDrag(initial)
    setSelected({ type: 'node', id: n.id }); onSelectNode?.(n.id)
    let moved = false
    const move = (ev: PointerEvent) => {
      const cur = linkDragRef.current; if (!cur) return
      const r = wrapRef.current?.getBoundingClientRect(); const cam = camRef.current
      if (!r) return
      const wx = (ev.clientX - r.left - cam.x) / cam.k; const wy = (ev.clientY - r.top - cam.y) / cam.k
      if (Math.hypot(ev.clientX - e.clientX, ev.clientY - e.clientY) > 4) moved = true
      const el = document.elementFromPoint(ev.clientX, ev.clientY) as HTMLElement | null
      const targetEl = el?.closest('[data-node-id]') as HTMLElement | null
      const tid = targetEl?.getAttribute('data-node-id') || null
      const tn = tid && tid !== cur.fromId ? graphRef.current.nodes.find(x => x.id === tid) : null
      const ts = tn ? nearestPort(tn, wx, wy) : null
      const snap = tn && ts ? sidePoint(tn, ts) : null
      const next = { ...cur, x: snap ? snap[0] : wx, y: snap ? snap[1] : wy, targetId: tn ? tn.id : null, targetSide: ts }
      linkDragRef.current = next; setLinkDrag(next)
    }
    const finish = (ev: PointerEvent, cancelled: boolean) => {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', onUp); window.removeEventListener('pointercancel', onCancel)
      const cur = linkDragRef.current; linkDragRef.current = null; setLinkDrag(null)
      if (!cur || cancelled) return
      const el = document.elementFromPoint(ev.clientX, ev.clientY) as HTMLElement | null
      const targetEl = el?.closest('[data-node-id]') as HTMLElement | null
      const tid = targetEl?.getAttribute('data-node-id') || cur.targetId
      if (tid && tid !== cur.fromId) {
        const tn = graphRef.current.nodes.find(x => x.id === tid)
        if (tn) {
          let ts = cur.targetSide
          if (!ts) {
            const r = wrapRef.current?.getBoundingClientRect(); const cam = camRef.current
            const wx = r ? (ev.clientX - r.left - cam.x) / cam.k : 0; const wy = r ? (ev.clientY - r.top - cam.y) / cam.k : 0
            ts = nearestPort(tn, wx, wy)
          }
          connectNodes(cur.fromId, tid, cur.fromSide, ts || 'top')
        }
      } else if (!moved) {
        // A simple click on a port starts click-to-connect mode for touch and keyboard users.
        setTool('connect'); setConnectFrom(cur.fromId); setConnectFromSide(cur.fromSide)
      }
    }
    const onUp = (ev: PointerEvent) => finish(ev, false)
    const onCancel = (ev: PointerEvent) => finish(ev, true)
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', onUp); window.addEventListener('pointercancel', onCancel)
  }

  // Undo / redo chords (Cmd+Z, Ctrl+Z, Shift+Z, Ctrl+Y) while working on the chart.
  useEffect(() => {
    if (!editable) return
    const isTypingTarget = (target: EventTarget | null) => {
      const el = target as HTMLElement | null
      if (!el) return false
      const tag = el.tagName
      return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || isTypingTarget(e.target)) return
      const el = e.target as HTMLElement | null
      if (el?.closest('[role="dialog"], .hm-surface, .hm-modal')) return
      const action = undoRedoAction(e)
      if (action) {
        e.preventDefault(); e.stopPropagation()
        if (action === 'undo') undo(); else redo()
        return
      }
      if ((e.key === 'Delete' || e.key === 'Backspace') && selected) {
        e.preventDefault(); e.stopPropagation()
        deleteSelected()
        return
      }
      if (e.key === 'Escape') {
        if (linkDragRef.current) { linkDragRef.current = null; setLinkDrag(null) }
        if (connectFrom) { setConnectFrom(null); setConnectFromSide(null) }
      }
    }
    window.addEventListener('keydown', onKey, true)
    return () => window.removeEventListener('keydown', onKey, true)
  }, [editable, history, future, graph, selected, connectFrom])

  const addShape = (type: string) => {
    if (!editable) return
    const spec = SHAPES.find(s => s.type === type)!
    const { w, h } = sizeRef.current
    const c = camRef.current
    const centreX = (w / 2 - c.x) / c.k; const centreY = (h / 2 - c.y) / c.k
    const baseX = centreX - spec.w / 2, baseY = centreY - spec.h / 2
    const existing = graph.nodes
    const overlaps = (x: number, y: number) => existing.some(n => x < n.x + n.w + 30 && x + spec.w + 30 > n.x && y < n.y + n.h + 30 && y + spec.h + 30 > n.y)
    const spots: [number, number][] = [[0, 0], [1, 0], [0, 1], [-1, 0], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1], [2, 0], [-2, 0], [0, 2], [2, 1], [-2, 1], [2, -1], [-2, -1], [1, 2], [-1, 2], [0, -2], [0, 3]]
    const visLeft = (0 - c.x) / c.k; const visTop = (0 - c.y) / c.k
    const visRight = (w - c.x) / c.k; const visBottom = (h - c.y) / c.k
    // On wide canvases the inspector panel floats over the bottom-right corner; keep new shapes clear of it.
    const inspectorReserve = w >= 760 ? 320 / c.k : 0
    const fitsView = (x: number, y: number) => x >= visLeft + 16 && y >= visTop + 16 && x + spec.w <= visRight - 16 - inspectorReserve && y + spec.h <= visBottom - 16
    let spot: { x: number; y: number } | null = null
    let fallback: { x: number; y: number } | null = null
    for (const [dx, dy] of spots) {
      const x = baseX + dx * 310; const y = baseY + dy * 124
      if (overlaps(x, y)) continue
      if (!fallback) fallback = { x, y }
      if (fitsView(x, y)) { spot = { x, y }; break }
    }
    const chosen = spot || fallback || { x: baseX, y: baseY }
    const node: FlowNode = {
      id: uid('n'), type,
      label: type === 'start' ? 'START' : type === 'end' ? 'END' : type === 'decision' ? 'New decision?' : type === 'input' ? 'INPUT value' : type === 'output' ? 'OUTPUT result' : 'Process step',
      x: Math.round(chosen.x / grid) * grid,
      y: Math.round(chosen.y / grid) * grid,
      w: spec.w, h: spec.h,
    }
    const next = { ...graph, nodes: [...graph.nodes, node] }
    commitGraph(next)
    setSelected({ type: 'node', id: node.id }); onSelectNode?.(node.id); setTool('select')
    // If the new shape could not fit in the current view, pull the camera back so it stays visible.
    if (!spot) requestAnimationFrame(() => fitDrawing(next, true))
  }

  const insertStarter = () => {
    if (!editable || graph.nodes.length) return
    const nodes: FlowNode[] = [
      { id: 'start', type: 'start', label: 'START', x: 330, y: 16, w: 150, h: 54 },
      { id: 'first', type: 'input', label: 'INPUT firstName', x: 290, y: 96, w: 260, h: 60 },
      { id: 'last', type: 'input', label: 'INPUT lastName', x: 290, y: 180, w: 260, h: 60 },
      { id: 'count', type: 'input', label: 'INPUT numChars', x: 290, y: 264, w: 260, h: 60 },
    ]
    const edges: FlowEdge[] = [
      { id: 'e1', from: 'start', to: 'first' }, { id: 'e2', from: 'first', to: 'last' }, { id: 'e3', from: 'last', to: 'count' },
    ]
    const next = { ...graph, nodes, edges }
    commitGraph(next)
    onStarterUsed?.()
    requestAnimationFrame(() => fitDrawing(next, true))
  }

  const deleteSelected = () => {
    if (!editable || !selected) return
    if (selected.type === 'node') {
      const nodes = graph.nodes.filter(n => n.id !== selected.id)
      const edges = graph.edges.filter(e => e.from !== selected.id && e.to !== selected.id)
      commitGraph({ ...graph, nodes, edges })
    } else {
      commitGraph({ ...graph, edges: graph.edges.filter(e => e.id !== selected.id) })
    }
    setSelected(null); onSelectNode?.(null)
  }

  const updateNode = (id: string, patchValue: Partial<FlowNode>) => {
    commitGraph({ ...graph, nodes: graph.nodes.map(n => n.id === id ? { ...n, ...patchValue } : n) })
  }
  const updateEdge = (id: string, patchValue: Partial<FlowEdge>) => {
    commitGraph({ ...graph, edges: graph.edges.map(e => e.id === id ? { ...e, ...patchValue } : e) })
  }

  useEffect(() => {
    if (!traceOpen) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setTraceOpen(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [traceOpen])

  const onShapeClick = (e: React.MouseEvent, n: FlowNode) => {
    e.stopPropagation()
    if (isWatch) { setSelected({ type: 'node', id: n.id }); onSelectNode?.(n.id); return }
    if (!editable) return
    if (tool === 'connect') {
      if (!connectFrom) { setConnectFrom(n.id); setConnectFromSide(null); return }
      if (connectFrom === n.id) { setConnectFrom(null); setConnectFromSide(null); return }
      connectNodes(connectFrom, n.id, connectFromSide || undefined, undefined)
      return
    }
    setSelected({ type: 'node', id: n.id }); onSelectNode?.(n.id)
  }

  const onShapePointerDown = (e: React.PointerEvent, n: FlowNode) => {
    if (!editable || tool === 'connect' || e.button > 0) return
    e.stopPropagation()
    const svg = svgRef.current
    if (!svg) return
    dragRef.current = { id: n.id, startX: e.clientX, startY: e.clientY, nx: n.x, ny: n.y, k: camRef.current.k, before: clone(graph), moved: false }
    try { svg.setPointerCapture(e.pointerId) } catch {}
    setSelected({ type: 'node', id: n.id }); onSelectNode?.(n.id)
  }
  const onShapePointerMove = (e: React.PointerEvent) => {
    const drag = dragRef.current
    if (!drag || !editable) return
    const dx = (e.clientX - drag.startX) / drag.k
    const dy = (e.clientY - drag.startY) / drag.k
    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) drag.moved = true
    if (!drag.moved) return
    const nx = Math.round((drag.nx + dx) / grid) * grid
    const ny = Math.round((drag.ny + dy) / grid) * grid
    const next = { ...graphRef.current, nodes: graphRef.current.nodes.map(n => n.id === drag.id ? { ...n, x: nx, y: ny } : n) }
    onChange(wrapGraph(next))
  }
  const onShapePointerUp = () => {
    const drag = dragRef.current
    if (!drag) return
    dragRef.current = null
    if (!drag.moved) return
    setHistory(h => [...h.slice(-29), drag.before]); setFuture([])
  }

  const onCanvasPointerDown = (e: React.PointerEvent) => {
    if (e.button > 0) return
    const target = e.target as Element
    if (traceOpen && !target.closest('.hm-trace-panel')) setTraceOpen(false)
    if (target.closest('.hmf-node-g') || target.closest('.hmf-edge-g') || target.closest('.hm-flow-inspector') || target.closest('.hm-trace-panel') || target.closest('.hm-flow-empty')) return
    panRef.current = { pointerId: e.pointerId, startX: e.clientX, startY: e.clientY, camX: camRef.current.x, camY: camRef.current.y, moved: false }
    try { svgRef.current?.setPointerCapture(e.pointerId) } catch {}
  }
  const onCanvasPointerMove = (e: React.PointerEvent) => {
    const pan = panRef.current
    if (pan && pan.pointerId === e.pointerId) {
      const dx = e.clientX - pan.startX, dy = e.clientY - pan.startY
      if (Math.abs(dx) > 3 || Math.abs(dy) > 3) {
        pan.moved = true
        manualCameraRef.current = true
        setUserMovedCamera(true)
        setInteracting(true)
      }
      if (pan.moved) applyCamera({ k: camRef.current.k, x: pan.camX + dx, y: pan.camY + dy })
      return
    }
    onShapePointerMove(e)
  }
  const onCanvasPointerUp = (e: React.PointerEvent) => {
    const pan = panRef.current
    if (pan && pan.pointerId === e.pointerId) {
      panRef.current = null; setInteracting(false)
      if (!pan.moved && !isWatch) { setSelected(null); onSelectNode?.(null) }
      return
    }
    onShapePointerUp()
  }
  const onCanvasPointerCancel = () => { panRef.current = null; dragRef.current = null; setInteracting(false) }

  const zoomAt = (factor: number, anchorX?: number, anchorY?: number) => {
    manualCameraRef.current = true; setUserMovedCamera(true)
    const { w, h } = sizeRef.current
    const c = camRef.current
    const ax = anchorX ?? w / 2; const ay = anchorY ?? h / 2
    const nextK = clamp(c.k * factor, 0.16, 2.6)
    const worldX = (ax - c.x) / c.k; const worldY = (ay - c.y) / c.k
    applyCamera({ k: nextK, x: ax - worldX * nextK, y: ay - worldY * nextK })
  }

  const onWheel = (e: React.WheelEvent) => {
    if (!e.ctrlKey && !e.metaKey) return
    e.preventDefault()
    const rect = wrapRef.current?.getBoundingClientRect(); if (!rect) return
    zoomAt(e.deltaY < 0 ? 1.1 : 0.9, e.clientX - rect.left, e.clientY - rect.top)
  }

  const runTrace = (overrides: Partial<typeof traceInput> = {}) => {
    const inp = { ...traceInput, ...overrides }
    setTraceInput(inp)
    const target = inp.target || 'ABCDE'
    const res = traceFlowchart(graph, { firstName: 'Ada', lastName: 'Lovelace', countRaw: inp.countRaw, count2Raw: inp.count2Raw, attempt: inp.attempt, target })
    setTraceEvents(res.events); setTraceIdx(0); setTraceOutputs(res.outputs); setTraceVars(res.variables); setTraceError(res.error || '')
  }

  const selectedNode = selected?.type === 'node' ? graph.nodes.find(n => n.id === selected.id) || null : null
  const selectedEdge = selected?.type === 'edge' ? graph.edges.find(e => e.id === selected.id) || null : null
  const traceEvent = traceEvents && traceEvents.length ? traceEvents[Math.min(traceIdx, traceEvents.length - 1)] : null
  const highlightedNode = traceEvent?.nodeId || (highlightNodeId || null)
  const showGrid = prefs?.gantt?.flowchart_grid !== undefined
  const cameraStyle: React.CSSProperties = {
    transform: `translate(${cam.x}px, ${cam.y}px) scale(${cam.k})`,
    transformOrigin: '0 0',
    transition: reduceMotion || interacting || dragRef.current || panRef.current ? 'none' : 'transform .26s ease',
  }

  const hasLiveState = activeFrame && ((activeFrame.variables && Object.keys(activeFrame.variables).length > 0) || (activeFrame.outputs && activeFrame.outputs.length > 0))
  const exhaustedInput = traceError && /input|count|exhaust|ran out|retry/i.test(traceError)

  return (
    <div className="hm-flow-tool">
      {isWatch && activeFrame && (
        <WatchStepBar
          className="hm-flow-watch-bar"
          index={watchIndex}
          total={frames.length}
          title={activeFrame.title}
          cue={activeFrame.cue}
          pauseFor={activeFrame.pauseFor}
          playing={watchPlaying}
          speed={watchSpeed}
          onSpeed={setWatchSpeed}
          onReplay={() => { setWatchIndex(0); setReplayKey(k => k + 1); setWatchPlaying(false); manualCameraRef.current = false; setUserMovedCamera(false) }}
          onBack={() => { setWatchPlaying(false); setWatchIndex(i => Math.max(0, i - 1)) }}
          onNext={() => { setWatchPlaying(false); setWatchIndex(i => Math.min(frames.length - 1, i + 1)) }}
          onTogglePlay={() => setWatchPlaying(p => !p)}
          whyOpen={watchWhy}
          onToggleWhy={() => setWatchWhy(v => !v)}
          extra={hasLiveState ? (
            <div className="hm-state-strip">
              {Object.entries(activeFrame.variables || {}).map(([k, v]) => (
                <span key={k} className="hm-var-chip"><em>{k}</em> = <b>{String(v)}</b></span>
              ))}
              {(activeFrame.outputs || []).map((out, oi) => (
                <span key={oi} className="hm-out-chip">{out}</span>
              ))}
            </div>
          ) : undefined}
          whyContent={
            <>
              <p>{cleanInlineText(watchStep?.depth?.[depth] || watchStep?.why)}</p>
              {activeFrame.actionLabel && <div className="hm-watch-action"><strong>Now showing:</strong> {activeFrame.actionLabel}</div>}
              {watchStep?.prediction && (
                <details className="hm-predict">
                  <summary>Predict first: {cleanInlineText(watchStep.prediction.prompt)}</summary>
                  <p><strong>{cleanInlineText(watchStep.prediction.answer)}</strong> — {cleanInlineText(watchStep.prediction.explanation)}</p>
                </details>
              )}
            </>
          }
        />
      )}

      {editable && (
        <div className="hm-flow-toolbar" role="toolbar" aria-label="Flowchart tools">
          <div className="hm-flow-palette">
            {SHAPES.map(s => { const Icon = s.icon; return <button key={s.type} type="button" className="btn btn-secondary btn-sm" onClick={() => addShape(s.type)} title={`Add ${s.label}`}><Icon size={13} /> {s.label}</button> })}
          </div>
          <div className="hm-flow-tools">
            <button type="button" className={cls('btn btn-sm', tool === 'select' ? 'btn-primary' : 'btn-secondary')} onClick={() => { setTool('select'); setConnectFrom(null); setConnectFromSide(null) }} title="Select and drag shapes"><Hand size={13} /> Select</button>
            <button type="button" className={cls('btn btn-sm', tool === 'connect' ? 'btn-primary' : 'btn-secondary')} onClick={() => { setTool('connect'); setSelected(null); setConnectFromSide(null) }} title="Click a source shape then a target shape, or drag from any of the four dots on a shape"><Link2 size={13} /> Connect</button>
            <button type="button" className="btn btn-secondary btn-sm hm-icon-only" onClick={undo} disabled={!history.length} title="Undo (⌘Z / Ctrl+Z)" aria-label="Undo"><Undo2 size={13} /></button>
            <button type="button" className="btn btn-secondary btn-sm hm-icon-only" onClick={redo} disabled={!future.length} title="Redo (⇧⌘Z / Ctrl+Shift+Z / Ctrl+Y)" aria-label="Redo"><Redo2 size={13} /></button>
            <button type="button" className="btn btn-secondary btn-sm hm-icon-only" onClick={deleteSelected} disabled={!selected} title="Delete selected" aria-label="Delete selected"><Trash2 size={13} /></button>
            {isTypingFlow && <button type="button" className={cls('btn btn-sm', traceOpen ? 'btn-primary' : 'btn-secondary')} onClick={() => setTraceOpen(v => !v)} title="Trace the flowchart with inputs"><Play size={13} /> Trace</button>}
          </div>
        </div>
      )}
      {editable && tool === 'connect' && (
        <div className="hm-flow-hint"><Link2 size={13} /> {connectFrom ? `Now click the target shape (from “${nodeById.get(connectFrom)?.label || humanizeId(connectFrom)}”).` : 'Click the source shape, then the target shape — or drag from any of the four dots around a shape. Decision branches receive Yes/No labels automatically.'}</div>
      )}

      {/* Reserved camera control strip above the canvas — never overlaps shapes */}
      <div className="hm-flow-camera-row" role="group" aria-label="Flowchart zoom and view">
        <div className="hm-flow-camera-left">
          <span className="hm-flow-camera-label">{isWatch ? 'Drag empty space to pan · ⌘/Ctrl-scroll to zoom' : 'Drag shapes to move · Drag background to pan'}</span>
        </div>
        <div className="hm-flow-camera">
          {isWatch && userMovedCamera && (
            <button type="button" className="hm-camera-return" onClick={returnToStepCamera} title="Re-centre on the active step">
              <CornerUpLeft size={12} /> Return to step
            </button>
          )}
          <button type="button" className="icon-btn" onClick={() => zoomAt(1 / 1.2)} title="Zoom out" aria-label="Zoom out">−</button>
          <button type="button" className="hm-camera-pct" onClick={() => fitDrawing(undefined, true)} title="Fit whole drawing">{Math.round(cam.k * 100)}%</button>
          <button type="button" className="icon-btn" onClick={() => zoomAt(1.2)} title="Zoom in" aria-label="Zoom in">+</button>
          <span className="hm-camera-sep" />
          <button type="button" className="hm-camera-text" onClick={() => fitDrawing(undefined, true)} title="Fit the whole drawing in view"><Maximize size={12} /> Fit</button>
          <button type="button" className="hm-camera-text" onClick={centreSelection} title="Centre the selected shape">Centre</button>
        </div>
      </div>

      <div className="hm-flow-canvas-wrap" ref={wrapRef} onWheel={onWheel}>
        <svg
          ref={svgRef} className="hm-flow-svg" width={size.w} height={size.h} role="img"
          aria-label={`${isWatch ? 'Worked' : 'Editable'} BCS flowchart for ${activity.title}`}
          onPointerDown={onCanvasPointerDown} onPointerMove={onCanvasPointerMove} onPointerUp={onCanvasPointerUp} onPointerCancel={onCanvasPointerCancel}
        >
          <defs>
            <marker id="hmf-arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#5c6773" /></marker>
            <marker id="hmf-arrow-active" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#2563eb" /></marker>
            <pattern id="hmf-grid" width={grid * 2} height={grid * 2} patternUnits="userSpaceOnUse"><path d={`M ${grid * 2} 0 L 0 0 0 ${grid * 2}`} fill="none" stroke="var(--border)" strokeOpacity="0.34" strokeWidth="1" /></pattern>
          </defs>
          <g className="hm-flow-camera-group" style={cameraStyle}>
            {showGrid && <rect x={-3000} y={-3000} width={9000} height={9000} fill="url(#hmf-grid)" pointerEvents="none" />}
            {/* edges */}
            {visibleEdges.map(e => {
              const a = nodeById.get(e.from), b = nodeById.get(e.to)
              if (!a || !b) return null
              const { d, lx, ly } = edgePath(a, b, e)
              const isSel = selected?.type === 'edge' && selected.id === e.id
              const isActiveEdge = isWatch && !!activeFrame?.focusEdges.includes(e.id)
              return (
                <g key={e.id} className={cls('hmf-edge-g', isSel && 'selected', isActiveEdge && 'active')} onClick={(ev) => { ev.stopPropagation(); if (editable) setSelected({ type: 'edge', id: e.id }) }}>
                  <path d={d} className="hmf-edge-hit" />
                  <path d={d} className={cls('hmf-edge', isSel && 'selected', isActiveEdge && 'active')} markerEnd={isActiveEdge ? 'url(#hmf-arrow-active)' : 'url(#hmf-arrow)'} />
                  {e.label && (
                    <g>
                      <rect x={lx - Math.max(16, e.label.length * 4 + 8)} y={ly - 11} width={Math.max(32, e.label.length * 8 + 16)} height={18} rx="3" className="hmf-edge-label-bg" />
                      <text x={lx} y={ly + 2} className="hmf-edge-label" textAnchor="middle">{e.label}</text>
                    </g>
                  )}
                </g>
              )
            })}
            {linkDrag && (() => {
              const a = nodeById.get(linkDrag.fromId)
              if (!a) return null
              const [sx, sy] = sidePoint(a, linkDrag.fromSide)
              return <line x1={sx} y1={sy} x2={linkDrag.x} y2={linkDrag.y} className="hmf-link-preview" markerEnd="url(#hmf-arrow-active)" />
            })()}
            {/* nodes */}
            {visibleNodes.map(n => {
              const isSel = selected?.type === 'node' && selected.id === n.id
              const isHighlight = highlightedNode === n.id || (isWatch && !!activeFrame?.focusNodes.includes(n.id))
              const isDecision = n.type === 'decision'
              const p = shapePath(n)
              const { lines, fontSize, lineHeight } = layoutNodeText(n)
              const startY = n.y + n.h / 2 - ((lines.length - 1) * lineHeight) / 2 + fontSize * 0.34
              return (
                <g key={n.id} data-node-id={n.id} className={cls('hmf-node-g', `type-${n.type}`, isSel && 'selected', isHighlight && 'highlight')} onClick={(ev) => onShapeClick(ev, n)} onPointerDown={(ev) => onShapePointerDown(ev, n)}>
                  {p ? <path d={p} className="hmf-shape" /> : <rect x={n.x} y={n.y} width={n.w} height={n.h} rx="3" className="hmf-shape" />}
                  {lines.map((ln, i) => (
                    <text key={i} x={n.x + n.w / 2} y={startY + i * lineHeight} textAnchor="middle" className="hmf-node-label" style={{ fontSize, fontWeight: isDecision ? 600 : 500 }}>{ln}</text>
                  ))}
                  {isSel && editable && <rect x={n.x - 4} y={n.y - 4} width={n.w + 8} height={n.h + 8} className="hmf-select-ring" rx="3" />}
                  {connectFrom === n.id && <circle cx={n.x + n.w / 2} cy={n.y - 12} r="7" className="hmf-connect-dot" />}
                  {editable && (n.type !== 'end' || Boolean(linkDrag) || Boolean(connectFrom)) && ['top', 'right', 'bottom', 'left'].map(side => {
                    const [px, py] = sidePoint(n, side)
                    const portR = 6.5 / Math.max(0.35, Math.min(1.25, cam.k))
                    const isSnap = linkDrag?.targetId === n.id && linkDrag?.targetSide === side
                    const isSrc = (linkDrag?.fromId === n.id && linkDrag?.fromSide === side) || (connectFrom === n.id && connectFromSide === side)
                    return (
                      <g key={side} className={cls('hmf-port', isSnap && 'snap', isSrc && 'active')} onPointerDown={(ev) => startPortConnect(ev, n, side)} onClick={(ev) => ev.stopPropagation()}>
                        <title>{`Drag from the ${side} dot to connect to another shape`}</title>
                        <circle cx={px} cy={py} r={portR * 2.5} className="hmf-port-hit" />
                        <circle cx={px} cy={py} r={isSnap || isSrc ? portR * 1.35 : portR} className="hmf-port-dot" />
                      </g>
                    )
                  })}
                </g>
              )
            })}
          </g>
        </svg>

        {editable && !graph.nodes.length && (
          <div className="hm-flow-empty">
            <p><strong>Start with START.</strong></p>
            <span>Then add the inputs the program needs. Drag the canvas to pan; pinch or ⌘/Ctrl-scroll to zoom.</span>
            <div className="hm-flow-empty-actions">
              <button type="button" className="btn btn-primary" onClick={() => addShape('start')}><Plus size={14} /> Add START shape</button>
              <button type="button" className="hm-flow-link" onClick={insertStarter}>Insert START + 3 input starter shapes</button>
            </div>
          </div>
        )}

        {selectedNode && (
          <div className="hm-flow-inspector" role="region" aria-label="Selected shape details">
            <div className="hm-flow-inspector-head"><strong>{isWatch ? 'Shape details' : 'Selected shape'}</strong><button type="button" className="icon-btn" onClick={() => { setSelected(null); onSelectNode?.(null) }} aria-label="Close inspector"><X size={14} /></button></div>
            {editable ? (
              <>
                <label><span>Label</span><textarea className="input" rows={2} value={selectedNode.label} onChange={(e) => updateNode(selectedNode.id, { label: e.target.value })} aria-label="Shape label" /></label>
                <label><span>Shape type</span><select className="input input-sm" value={selectedNode.type} onChange={(e) => {
                  const type = e.target.value
                  const spec = SHAPES.find(s => s.type === type)
                  updateNode(selectedNode.id, { type, ...(spec ? { w: spec.w, h: spec.h } : {}) })
                }}><option value="start">Start oval</option><option value="end">End oval</option><option value="input">Input parallelogram</option><option value="output">Output parallelogram</option><option value="process">Process rectangle</option><option value="decision">Decision diamond</option></select></label>
                <div className="hm-flow-inspector-actions"><button type="button" className="btn btn-secondary btn-sm" onClick={() => { setTool('connect'); setSelected(null); setConnectFrom(selectedNode.id) }}><Link2 size={13} /> Connect from here</button><button type="button" className="btn btn-secondary btn-sm" onClick={deleteSelected}><Trash2 size={13} /> Delete</button></div>
              </>
            ) : (
              <p className="card-sub"><strong>{selectedNode.type}:</strong> {selectedNode.label}</p>
            )}
          </div>
        )}
        {selectedEdge && editable && (
          <div className="hm-flow-inspector" role="region" aria-label="Selected connection details">
            <div className="hm-flow-inspector-head"><strong>Selected connection</strong><button type="button" className="icon-btn" onClick={() => setSelected(null)} aria-label="Close inspector"><X size={14} /></button></div>
            <p className="card-sub">{nodeById.get(selectedEdge.from)?.label} → {nodeById.get(selectedEdge.to)?.label}</p>
            <label><span>Branch label (Yes / No / retry)</span><input className="input input-sm" value={selectedEdge.label || ''} onChange={(e) => updateEdge(selectedEdge.id, { label: e.target.value })} placeholder="e.g. Yes or No" /></label>
            <div className="hm-flow-inspector-actions"><button type="button" className="btn btn-secondary btn-sm" onClick={deleteSelected}><Trash2 size={13} /> Delete connection</button></div>
          </div>
        )}

        {traceOpen && !isWatch && isTypingFlow && (
          <div className="hm-trace-panel" role="region" aria-label="Flowchart trace">
            <div className="hm-trace-head">
              <strong><Play size={13} /> Example trace (fixed demo data)</strong>
              <button type="button" className="icon-btn" onClick={() => setTraceOpen(false)} aria-label="Close trace"><X size={14} /></button>
            </div>
            <div className="hm-trace-form">
              <label><span>Count first</span><input className="input input-sm" value={traceInput.countRaw} onChange={(e) => setTraceInput({ ...traceInput, countRaw: e.target.value })} aria-label="First count input" /></label>
              <label><span>Retry count</span><input className="input input-sm" value={traceInput.count2Raw} onChange={(e) => setTraceInput({ ...traceInput, count2Raw: e.target.value })} aria-label="Retry count input" /></label>
              <label><span>Attempt</span><input className="input input-sm" value={traceInput.attempt} onChange={(e) => setTraceInput({ ...traceInput, attempt: e.target.value })} aria-label="Typing attempt" /></label>
              <label><span>Target</span><input className="input input-sm" value={traceInput.target} onChange={(e) => setTraceInput({ ...traceInput, target: e.target.value })} aria-label="Fixed target for trace" /></label>
              <button type="button" className="btn btn-primary btn-sm" onClick={() => runTrace()}><Play size={13} /> Run</button>
            </div>
            <div className="hm-trace-presets">
              {[Number(lesson.facts.min_chars) - 1, Number(lesson.facts.min_chars), Number(lesson.facts.max_chars), Number(lesson.facts.max_chars) + 1].map((v, i) => (
                <button key={i} type="button" className="chip" onClick={() => runTrace({ countRaw: String(v), count2Raw: String(v), attempt: traceInput.attempt })}>{i === 0 ? `${v} below min` : i === 3 ? `${v} above max` : `${v} boundary`}</button>
              ))}
              <button type="button" className="chip" onClick={() => runTrace({ countRaw: 'abc', count2Raw: String(typingMin) })}>abc then valid</button>
              <button type="button" className="chip" onClick={() => runTrace({ countRaw: String(typingMin), count2Raw: String(typingMin), attempt: 'ABXDY', target: 'ABCDE' })}>ABCDE vs ABXDY</button>
            </div>
            {traceError && (
              <div className="hm-callout warn">
                <div>
                  <strong>Trace paused:</strong> {traceError}
                  {exhaustedInput && (
                    <div className="hm-trace-add-input">
                      <button type="button" className="btn btn-secondary btn-sm" onClick={() => runTrace({ count2Raw: String(typingMin) })}>
                        Supply valid retry ({lesson.facts.min_chars}) and rerun
                      </button>
                    </div>
                  )}
                </div>
              </div>
            )}
            {traceEvents && traceEvents.length > 0 && (
              <div className="hm-trace-run">
                <div className="hm-trace-controls">
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setTraceIdx(i => Math.max(0, i - 1))} disabled={traceIdx <= 0}>Back</button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => setTraceIdx(i => Math.min(traceEvents.length - 1, i + 1))} disabled={traceIdx >= traceEvents.length - 1}>Next</button>
                  <span className="card-sub">Step {Math.min(traceIdx + 1, traceEvents.length)} of {traceEvents.length}</span>
                </div>
                {traceEvent && (
                  <div className="hm-trace-current">
                    <div className="hm-trace-shape"><strong>{traceEvent.label}</strong><p>{traceEvent.note}</p></div>
                    <div className="hm-trace-vars">
                      {['firstName', 'lastName', 'numChars', 'target', 'attempt', 'startTime', 'stopTime', 'elapsed', 'position', 'correct'].filter(k => traceVars[k] !== undefined && traceVars[k] !== '' && !(k === 'numChars' && Number.isNaN(traceVars[k]))).map(k => (
                        <span key={k} className="hm-var-chip"><em>{k}</em> = <b>{String(traceVars[k])}</b></span>
                      ))}
                    </div>
                  </div>
                )}
                <div className="hm-trace-history">
                  {traceEvents.slice(0, traceIdx + 1).slice(-5).map((ev, i) => <div key={i} className={cls('hm-trace-line', i === Math.min(traceIdx, 4) && 'current')}>{ev.note}</div>)}
                </div>
                {traceOutputs.length > 0 && <div className="hm-trace-output"><strong>Outputs:</strong> {traceOutputs.join(' · ')}</div>}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
