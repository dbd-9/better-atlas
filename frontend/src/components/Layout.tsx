import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import {
  BookOpen, Calendar, ClipboardCheck, Code2, Command, Compass, Dices, FileQuestion, FileSearch, Flame, FlaskConical, GanttChartSquare, GraduationCap, HandHeart, LayoutDashboard, Library,
  Layers, Menu, MessageCircle, Moon, PanelLeftClose, PanelLeftOpen, Search, Settings, Sparkles, Sun, TrendingUp, Upload, Wifi, WifiOff,
  Wrench, ClipboardList, X, Zap, ArrowRight,
} from 'lucide-react'
import SessionCoachBar from './SessionCoachBar'
import { get, patch } from '../api'
import { useTheme } from '../theme'
import { cls, countdownParts, formatDateWithDay, formatTime, plural } from '../utils'
import { shortcutLabel } from '../platform'
import { UNIT_META, useActiveUnit, type ActiveUnit } from '../unitContext'
import UploadModal from './UploadModal'
import { Modal } from './ui'
import { useToast } from './toast'
import type { AIInfo } from './ProviderForm'
import RewardHost from '../game/RewardHost'
import { CoinChip, SessionChip } from '../game/Chips'
import { FxLayer } from '../game/fx'
import { refreshGame, streakMessage, useGame } from '../game/game'
import './unit-tabs.css'

const UNIT_NAV_PATHS = new Set(['/', '/learn', '/practice', '/review', '/grades'])

const SHARED_NAV = [
  { to: '/schedule', label: 'Schedule', icon: Calendar },
  { to: '/session', label: 'Guided Session', icon: Compass },
  { to: '/gambling', label: 'Gambling', icon: Dices },
  { to: '/holdmyhand', label: 'HoldMyHand', icon: HandHeart },
  { to: '/gantt', label: 'Gantt Studio', icon: GanttChartSquare },
  { to: '/library', label: 'Library', icon: Library, badgeKey: 'pending' },
  { to: '/tutor', label: 'Tutor', icon: Sparkles },
]

const PAGE_TITLES: Record<string, string> = {
  '/': 'Overview', '/schedule': 'Schedule & Calendar', '/session': 'Guided Session', '/library': 'Library', '/learn': 'Learn', '/practice': 'Practice',
  '/review': 'Post-exam review', '/tutor': 'Tutor', '/holdmyhand': 'HoldMyHand', '/gantt': 'Gantt Studio', '/grades': 'Grades', '/settings': 'Settings', '/gambling': 'Gambling', '/mock': 'Timed mock',
}

interface CmdItem { label: string; sub?: string; to: string; unit?: ActiveUnit; icon: React.ComponentType<{ className?: string }>; keywords?: string }

const CMDS: CmdItem[] = [
  { label: 'Switch to Unit 3 workspace', sub: 'Planning & Management (31770H)', to: '/', unit: 'unit3', icon: ClipboardList, keywords: 'unit 3 u3 tab switch project management' },
  { label: 'Switch to Unit 4 workspace', sub: 'Software Design & Development (31771H)', to: '/', unit: 'unit4', icon: Code2, keywords: 'unit 4 u4 tab switch software design' },
  { label: 'Overview', sub: 'Active unit plan, score and countdown', to: '/', icon: LayoutDashboard, keywords: 'home today dashboard' },
  { label: 'Schedule & Calendar', sub: 'Day-by-day calendar, time-slotted schedule & session planner', to: '/schedule', icon: Calendar, keywords: 'calendar schedule plan time minutes' },
  { label: 'Guided Session', sub: 'Step-by-step study coach with live timer & checklist', to: '/session', icon: Compass, keywords: 'guided session coach timer handholding' },
  { label: 'HoldMyHand', sub: 'Guided walkthrough of the Unit 4 & Unit 3 exams', to: '/holdmyhand', icon: HandHeart, keywords: 'tutorial walkthrough guide exam pid code hold my hand' },
  { label: 'Gambling', sub: 'Seven games, bets on yourself and the coin shop', to: '/gambling', icon: Dices, keywords: 'arcade casino roulette blackjack plinko mines crash reels climb coins gamble slots shop bet sound treats' },
  { label: 'Gantt Studio', sub: 'Microsoft Project-style scheduling, resources & costs', to: '/gantt', icon: GanttChartSquare, keywords: 'gantt project scheduling resources cost budget mpp xml timeline' },
  { label: 'Library', sub: 'Files, ZIPs and universal textbooks', to: '/library', icon: Library, keywords: 'upload files sources' },
  { label: 'Learn · Unit 4', sub: 'Unit 4 modules and examiner insights', to: '/learn?unit=unit4', unit: 'unit4', icon: GraduationCap, keywords: 'lessons revision unit 4' },
  { label: 'Learn · Unit 3', sub: 'Unit 3 modules and examiner insights', to: '/learn?unit=unit3', unit: 'unit3', icon: GraduationCap, keywords: 'lessons revision unit 3' },
  { label: 'Practice · Flowchart builder', sub: 'Build and check a BCS flowchart', to: '/practice?tab=flowchart', unit: 'unit4', icon: Layers, keywords: 'flowchart unit 4' },
  { label: 'Practice · Test Plan lab', sub: 'Normal, abnormal, extreme tests', to: '/practice?tab=testplan', unit: 'unit4', icon: ClipboardCheck, keywords: 'test plan unit 4' },
  { label: 'Practice · Python lab', sub: 'Mini IDE with scenario checks', to: '/practice?tab=python', unit: 'unit4', icon: Code2, keywords: 'python code ide unit 4' },
  { label: 'Practice · Exam papers (Unit 4)', sub: '15 past-paper scenarios + generated papers', to: '/practice?tab=exam&unit=unit4', unit: 'unit4', icon: FileQuestion, keywords: 'exam paper scenario generated questions' },
  { label: 'Practice · Unit 3 PID workspace', sub: 'Project Initiation Document · 22 marks', to: '/practice?tab=unit3&task=u3-pid', unit: 'unit3', icon: ClipboardList, keywords: 'unit 3 pid part a' },
  { label: 'Practice · Unit 3 Gantt & cost', sub: 'Planning, resources & cost · 14 marks', to: '/practice?tab=unit3&task=u3-plans', unit: 'unit3', icon: ClipboardList, keywords: 'unit 3 gantt cost part a' },
  { label: 'Practice · Unit 3 Checkpoint report', sub: 'Progress & issues log · 8 marks', to: '/practice?tab=unit3&task=u3-checkpoint', unit: 'unit3', icon: ClipboardList, keywords: 'unit 3 checkpoint part b' },
  { label: 'Practice · Unit 3 Sponsor email', sub: 'Evaluation & recommendations · 22 marks', to: '/practice?tab=unit3&task=u3-email', unit: 'unit3', icon: ClipboardList, keywords: 'unit 3 sponsor email part b' },
  { label: 'Practice · Traps', sub: 'Examiner-report quick questions', to: '/practice?tab=traps', icon: Zap, keywords: 'quiz traps' },
  { label: 'Practice · Flashcards', sub: 'Active recall with spacing', to: '/practice?tab=flashcards', icon: BookOpen, keywords: 'cards recall' },
  { label: 'Post-exam review', sub: 'Past papers, mistakes and how to fix them', to: '/review', icon: FileSearch, keywords: 'flowchart mistakes past exam upload pdf' },
  { label: 'Tutor', sub: 'Ask across your units & Inbox textbooks', to: '/tutor', icon: MessageCircle, keywords: 'chat ai ask' },
  { label: 'Grades', sub: 'Marks, boundaries and what-if', to: '/grades', icon: TrendingUp, keywords: 'marks scores targets' },
  { label: 'Settings · AI & mode', sub: 'API key, model, effort, offline/online', to: '/settings#ai', icon: Sparkles, keywords: 'online offline api key effort deepseek model' },
  { label: 'Settings', sub: 'Exam dates, plan, appearance, AI', to: '/settings', icon: Settings, keywords: 'theme api exam dates' },
]

export default function Layout() {
  const location = useLocation()
  const navigate = useNavigate()
  const { resolved, toggle } = useTheme()
  const { activeUnit, unitMeta, switchUnit } = useActiveUnit()
  const { toast } = useToast()
  const game = useGame()
  useEffect(() => { refreshGame() }, [])
  const [mobileOpen, setMobileOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem('atlas-sidebar-collapsed') === '1' } catch { return false }
  })
  const [uploadOpen, setUploadOpen] = useState(false)
  const [cmdOpen, setCmdOpen] = useState(false)
  const [pending, setPending] = useState(0)
  const [allSessions, setAllSessions] = useState<any[]>([])
  const [ai, setAi] = useState<AIInfo | null>(null)
  const [switchingMode, setSwitchingMode] = useState(false)
  const mainRef = useRef<HTMLDivElement>(null)

  const pageKey = '/' + (location.pathname.split('/')[1] || '')
  const pageTitle = PAGE_TITLES[pageKey] || 'Atlas'
  const isUnitPage = UNIT_NAV_PATHS.has(pageKey)

  const unitNav = useMemo(() => ([
    { key: 'overview', to: '/', matchPath: '/', label: 'Overview', icon: LayoutDashboard, end: true },
    { key: 'learn', to: `/learn?unit=${activeUnit}`, matchPath: '/learn', label: 'Learn', icon: GraduationCap },
    { key: 'practice', to: `/practice?unit=${activeUnit}`, matchPath: '/practice', label: 'Practice', icon: Wrench },
    { key: 'review', to: `/review?unit=${activeUnit}`, matchPath: '/review', label: 'Post-exam review', icon: FileSearch },
    { key: 'grades', to: `/grades?unit=${activeUnit}`, matchPath: '/grades', label: 'Grades', icon: TrendingUp },
  ]), [activeUnit])

  const session = useMemo(() => {
    const now = Date.now()
    const upcoming = allSessions
      .filter((x: any) => new Date(x.end_iso).getTime() >= now)
      .sort((a: any, b: any) => a.start_iso.localeCompare(b.start_iso))
    return upcoming.find((x: any) => x.unit_id === activeUnit) || upcoming[0] || null
  }, [allSessions, activeUnit])

  useEffect(() => {
    setMobileOpen(false)
    window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior })
  }, [location.pathname, location.search])

  useEffect(() => {
    try { localStorage.setItem('atlas-sidebar-collapsed', collapsed ? '1' : '0') } catch {}
  }, [collapsed])

  const refreshSidebar = useCallback(() => {
    get('/library/overview').then((d) => setPending(d?.storage?.pending_sort || 0)).catch(() => {})
    get('/settings').then((s) => {
      setAllSessions(s.sessions || [])
      setAi(s.ai || null)
    }).catch(() => {})
  }, [])

  useEffect(() => {
    refreshSidebar()
    const onLib = () => refreshSidebar()
    const onAi = ({ detail }: CustomEvent<AIInfo>) => setAi(detail)
    const onUpload = () => setUploadOpen(true)
    window.addEventListener('atlas:library-updated', onLib)
    window.addEventListener('atlas:ai-updated', onAi)
    window.addEventListener('atlas:open-upload', onUpload)
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCmdOpen((v) => !v)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('atlas:library-updated', onLib)
      window.removeEventListener('atlas:ai-updated', onAi)
      window.removeEventListener('atlas:open-upload', onUpload)
      window.removeEventListener('keydown', onKey)
    }
  }, [refreshSidebar])

  const toggleMode = async () => {
    if (!ai || switchingMode) return
    const next = ai.mode === 'offline' ? 'online' : 'offline'
    setSwitchingMode(true)
    try {
      const s = await patch('/settings', { ai_mode: next })
      window.dispatchEvent(new CustomEvent('atlas:ai-updated', { detail: s.ai }))
      if (next === 'offline') toast('Offline mode on — no AI or web requests')
      else if (s.ai.configured) toast('Online mode on — AI and web are available')
      else toast('Online mode on — add your API key in Settings → AI', 'info')
    } catch (e: any) {
      toast(e.message || 'Could not switch mode', 'error')
    } finally {
      setSwitchingMode(false)
    }
  }

  const modeLabel = !ai ? 'Mode' : ai.mode === 'offline' ? 'Offline' : ai.configured ? 'Online' : ai.providers?.find(p => p.id === ai.provider)?.cli ? 'Online · set up' : 'Online · no key'
  const modeTitle = !ai ? 'AI mode'
    : ai.mode === 'offline' ? 'Offline mode is on — click to switch to Online (AI + web)'
      : ai.configured ? `Online · ${ai.model_label} · effort ${ai.effort}. Click for Offline mode.`
        : 'Online mode needs an API key — click to switch to Offline, or add a key in Settings → AI'

  return (
    <div className={cls('app-shell', collapsed && 'sidebar-collapsed')}>
      <div className="ambient" aria-hidden />
      {mobileOpen && <div className="sidebar-scrim" onClick={() => setMobileOpen(false)} />}
      <aside className={cls('sidebar', mobileOpen && 'open')}>
        <div className="sidebar-brand">
          <div className="brand-mark" aria-hidden>
            <img src="/atlas-icon-v2.png" alt="" />
          </div>
          <div className="brand-text">
            <div className="brand-name">Atlas</div>
            <div className="brand-sub">BTEC Computing · U3 &amp; U4</div>
          </div>
        </div>

        {/* Two dedicated unit tabs */}
        <div className="unit-switcher" role="tablist" aria-label="Choose unit">
          {(['unit3', 'unit4'] as ActiveUnit[]).map((u) => {
            const active = activeUnit === u
            const meta = UNIT_META[u]
            return (
              <button
                key={u}
                type="button"
                role="tab"
                aria-selected={active}
                className={cls('unit-switch-tab', u, active && 'active')}
                onClick={() => switchUnit(u)}
                title={`${meta.short} · ${meta.fullTitle}`}
              >
                {active && (
                  <motion.span
                    layoutId="sidebar-unit-pill"
                    className="unit-switch-pill"
                    transition={{ type: 'spring', bounce: 0.14, duration: 0.34 }}
                  />
                )}
                <span className={cls('unit-switch-dot', u)} />
                <span>{meta.short}</span>
              </button>
            )
          })}
        </div>

        {/* Compact toggle when sidebar is collapsed */}
        <div className="unit-switcher-compact" role="group" aria-label="Choose unit">
          {(['unit3', 'unit4'] as ActiveUnit[]).map((u) => (
            <button
              key={u}
              type="button"
              className={cls('unit-compact-btn', u, activeUnit === u && 'active')}
              onClick={() => switchUnit(u)}
              title={`${UNIT_META[u].short} · ${UNIT_META[u].title}`}
              aria-pressed={activeUnit === u}
            >
              {UNIT_META[u].micro}
            </button>
          ))}
        </div>

        <div className="sidebar-scroll">
          <div className={cls('sidebar-unit-head', activeUnit)}>
            <span className={cls('unit-switch-dot', activeUnit)} />
            <span>{unitMeta.short} · {unitMeta.title}</span>
          </div>

          <nav className="nav-list" aria-label={`${unitMeta.short} navigation`}>
            {unitNav.map((item) => {
              const Icon = item.icon
              const isActive = item.end ? pageKey === '/' : pageKey === item.matchPath
              return (
                <NavLink
                  key={item.key}
                  to={item.to}
                  title={`${unitMeta.short} · ${item.label}`}
                  className={cls('nav-item', isActive && 'active', activeUnit === 'unit3' ? 'unit-accent-3' : 'unit-accent-4')}
                >
                  {isActive && <motion.span layoutId="nav-active" className="nav-active-bg" transition={{ type: 'spring', bounce: 0.12, duration: 0.42 }} />}
                  <Icon className="nav-icon" />
                  <span className="label">{item.label}</span>
                </NavLink>
              )
            })}
          </nav>

          <div className="sidebar-divider" aria-hidden />
          <div className="sidebar-label">Shared</div>
          <nav className="nav-list" aria-label="Shared tools">
            {SHARED_NAV.map((item) => {
              const Icon = item.icon
              const badge = item.badgeKey === 'pending' && pending > 0 ? pending : null
              const isActive = pageKey === item.to
              return (
                <NavLink key={item.to} to={item.to} title={item.label} className={cls('nav-item', isActive && 'active')}>
                  {isActive && <motion.span layoutId="nav-active" className="nav-active-bg" transition={{ type: 'spring', bounce: 0.12, duration: 0.42 }} />}
                  <Icon className="nav-icon" />
                  <span className="label">{item.label}</span>
                  {badge && <span className="nav-count">{badge}</span>}
                </NavLink>
              )
            })}
          </nav>

        </div>

        {session && (
          <button className="sidebar-exam" onClick={() => navigate('/grades')} style={{ textAlign: 'left' }} title={`${session.label} · ${session.date}`}>
            <div className="sidebar-exam-top">
              <span className="sidebar-exam-label">Next session</span>
              <span className="sidebar-exam-days">
                {(() => {
                  const c = countdownParts(session.start_iso)
                  return c.days > 0 ? `${c.days}d ${c.hours}h` : c.hours > 0 ? `${c.hours}h ${c.mins}m` : 'Now'
                })()}
              </span>
            </div>
            <div className="sidebar-exam-title">{session.label}</div>
            <div className="sidebar-exam-meta">{formatDateWithDay(session.date)} · {formatTime(session.start_time)}{session.room && ' · ' + session.room}</div>
          </button>
        )}

        <div className="sidebar-footer">
          <NavLink to="/settings" className={({ isActive }) => cls('icon-btn', isActive && 'active')} title="Settings" aria-label="Settings">
            <Settings />
          </NavLink>
          <button className="icon-btn" onClick={toggle} title={resolved === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} aria-label="Toggle theme">
            {resolved === 'dark' ? <Sun /> : <Moon />}
          </button>
          <div style={{ flex: 1 }} className="sidebar-footer-spacer" />
          <button className="btn btn-primary btn-sm sidebar-upload-btn" onClick={() => setUploadOpen(true)} title="Upload to Library">
            <Upload /> <span className="sidebar-upload-label">Upload</span>
          </button>
        </div>
      </aside>

      <div className="main-area" ref={mainRef}>
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-btn mobile-menu-btn" onClick={() => setMobileOpen(true)} aria-label="Open menu"><Menu /></button>
            <button
              className="icon-btn sidebar-collapse-btn"
              onClick={() => setCollapsed((v) => !v)}
              title={collapsed ? 'Expand sidebar' : 'Minimise sidebar'}
              aria-label={collapsed ? 'Expand sidebar' : 'Minimise sidebar'}
              aria-pressed={collapsed}
            >
              {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
            </button>
            <div className="topbar-crumb">
              Atlas <span style={{ opacity: 0.35 }}>/</span>{' '}
              {isUnitPage && (
                <span className="topbar-unit-crumb-wrap">
                  <span className={cls('topbar-unit-pill', activeUnit)}>
                    <span className={cls('unit-switch-dot', activeUnit)} />
                    {unitMeta.short}
                  </span>{' '}
                  <span style={{ opacity: 0.35 }}>/</span>{' '}
                </span>
              )}
              <strong>{pageTitle}</strong>
            </div>
            <div className="topbar-unit-switch" role="group" aria-label="Switch unit">
              {(['unit3', 'unit4'] as ActiveUnit[]).map((u) => (
                <button
                  key={u}
                  type="button"
                  className={cls('topbar-unit-btn', u, activeUnit === u && 'active')}
                  onClick={() => switchUnit(u)}
                  aria-pressed={activeUnit === u}
                  title={UNIT_META[u].short}
                >
                  <span className={cls('unit-switch-dot', u)} />
                  <span>{UNIT_META[u].micro}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="topbar-right">
            <button className="cmdk-btn" onClick={() => setCmdOpen(true)} title={`Command menu (${shortcutLabel('K')})`}>
              <Search style={{ width: 14, height: 14 }} />
              <span className="cmdk-label">Jump to…</span>
              <kbd>{shortcutLabel('K')}</kbd>
            </button>
            {game && <SessionChip game={game} />}
            {game && <CoinChip game={game} />}
            {game && (
              <NavLink to="/" className={cls('streak-chip', game.streak.safe_today && 'safe')} title={streakMessage(game)} aria-label={`${plural(game.streak.days, 'day')} streak, ${game.today_xp} XP today. ${streakMessage(game)}`}>
                <Flame /> {game.streak.days} <small>· {game.goal_done ? game.today_xp : `${game.today_xp}/${game.goal_xp}`} XP</small>
              </NavLink>
            )}
            <button className={cls('mode-chip', ai?.mode === 'offline' ? 'offline' : ai?.configured ? 'online' : 'needs-key')} onClick={toggleMode} title={modeTitle} disabled={!ai || switchingMode} aria-label={modeTitle}>
              {ai?.mode === 'offline' ? <WifiOff /> : <Wifi />}
              <span>{modeLabel}</span>
            </button>
            <button className="icon-btn" onClick={() => setUploadOpen(true)} title="Upload to Library" aria-label="Upload"><Upload /></button>
            <button className="icon-btn" onClick={toggle} title="Toggle light/dark" aria-label="Toggle theme">{resolved === 'dark' ? <Sun /> : <Moon />}</button>
          </div>
        </header>

        <SessionCoachBar />

        <motion.main
          key={location.pathname}
          className="page-transition"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.26, ease: [0.22, 1, 0.36, 1] }}
        >
          <Outlet context={{ openUpload: () => setUploadOpen(true) }} />
        </motion.main>
      </div>

      <FxLayer />
      <RewardHost />
      <UploadModal open={uploadOpen} onClose={() => setUploadOpen(false)} onUploaded={refreshSidebar} />
      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} />
    </div>
  )
}

function CommandPalette({ open, onClose }: { open: boolean; onClose: () => void }) {
  const navigate = useNavigate()
  const { setActiveUnit, switchUnit } = useActiveUnit()
  const [q, setQ] = useState('')
  const [idx, setIdx] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (open) {
      setQ('')
      setIdx(0)
      window.setTimeout(() => inputRef.current?.focus(), 60)
    }
  }, [open])

  const list = useMemo(() => {
    const needle = q.trim().toLowerCase()
    if (!needle) return CMDS
    return CMDS.filter((c) => `${c.label} ${c.sub || ''} ${c.keywords || ''}`.toLowerCase().includes(needle))
  }, [q])

  useEffect(() => { setIdx(0) }, [q])

  const go = (item: CmdItem) => {
    onClose()
    if (item.label.startsWith('Switch to ') && item.unit) {
      switchUnit(item.unit)
      return
    }
    if (item.unit) setActiveUnit(item.unit)
    navigate(item.to)
  }

  return (
    <Modal open={open} onClose={onClose} className="cmdk-modal">
      <div className="cmdk-search">
        <Search />
        <input
          ref={inputRef} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Jump to a page or tool…"
          onKeyDown={(e) => {
            if (e.key === 'ArrowDown') { e.preventDefault(); setIdx((i) => Math.min(list.length - 1, i + 1)) }
            if (e.key === 'ArrowUp') { e.preventDefault(); setIdx((i) => Math.max(0, i - 1)) }
            if (e.key === 'Enter' && list[idx]) { e.preventDefault(); go(list[idx]) }
            if (e.key === 'Escape') onClose()
          }}
        />
        <button className="icon-btn" onClick={onClose}><X /></button>
      </div>
      <div className="cmdk-list">
        {list.length === 0 && <div className="cmdk-empty">No matches for “{q}”</div>}
        {list.map((c, i) => {
          const Icon = c.icon
          return (
            <button key={c.label} className={cls('cmdk-item', i === idx && 'active')} onMouseEnter={() => setIdx(i)} onClick={() => go(c)}>
              <span className="cmdk-icon"><Icon /></span>
              <span className="cmdk-text"><strong>{c.label}</strong>{c.sub && <small>{c.sub}</small>}</span>
              <ArrowRight className="cmdk-arrow" />
            </button>
          )
        })}
      </div>
      <div className="cmdk-foot"><span><kbd>↑</kbd><kbd>↓</kbd> navigate</span><span><kbd>↵</kbd> open</span><span><kbd>esc</kbd> close</span></div>
    </Modal>
  )
}
