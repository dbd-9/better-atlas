import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'

export type ActiveUnit = 'unit3' | 'unit4'

export interface UnitMeta {
  id: ActiveUnit
  short: string
  micro: string
  code: string
  title: string
  fullTitle: string
  color: 'purple' | 'blue'
  maxMarks: number
  distinctionTarget: number
}

export const UNIT_META: Record<ActiveUnit, UnitMeta> = {
  unit3: {
    id: 'unit3',
    short: 'Unit 3',
    micro: 'U3',
    code: '31770H',
    title: 'Project Mgmt',
    fullTitle: 'Planning & Management of Computing Projects',
    color: 'purple',
    maxMarks: 66,
    distinctionTarget: 46,
  },
  unit4: {
    id: 'unit4',
    short: 'Unit 4',
    micro: 'U4',
    code: '31771H',
    title: 'Software Design',
    fullTitle: 'Software Design & Development Project',
    color: 'blue',
    maxMarks: 68,
    distinctionTarget: 55,
  },
}

const STORAGE_KEY = 'atlas-active-unit'

function readInitialUnit(): ActiveUnit {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'unit3' || saved === 'unit4') return saved
  } catch {}
  return 'unit4'
}

interface UnitContextValue {
  activeUnit: ActiveUnit
  unitMeta: UnitMeta
  setActiveUnit: (unit: ActiveUnit) => void
  switchUnit: (unit: ActiveUnit) => void
}

const UnitContext = createContext<UnitContextValue | null>(null)

const U4_PRACTICE_TABS = new Set(['writing', 'flowchart', 'testplan', 'python'])

export function UnitProvider({ children }: { children: React.ReactNode }) {
  const location = useLocation()
  const navigate = useNavigate()
  const [activeUnit, setActiveUnitState] = useState<ActiveUnit>(readInitialUnit)

  const setActiveUnit = useCallback((unit: ActiveUnit) => {
    setActiveUnitState(unit)
    try { localStorage.setItem(STORAGE_KEY, unit) } catch {}
  }, [])

  // Auto-sync activeUnit when URL unambiguously targets Unit 3 or Unit 4
  useEffect(() => {
    const params = new URLSearchParams(location.search)
    const unitParam = params.get('unit')
    const filterParam = params.get('filter')
    const tabParam = params.get('tab')
    const path = location.pathname

    let detected: ActiveUnit | null = null
    if (unitParam === 'unit3' || unitParam === 'unit4') {
      detected = unitParam
    } else if (path === '/library' && (filterParam === 'unit3' || filterParam === 'unit4')) {
      detected = filterParam
    } else if (path === '/practice' && (tabParam === 'unit3' || tabParam === 'costing')) {
      detected = 'unit3'
    } else if (path === '/practice' && tabParam && U4_PRACTICE_TABS.has(tabParam)) {
      detected = 'unit4'
    } else if (path.startsWith('/learn/u3-')) {
      detected = 'unit3'
    } else if (path.startsWith('/learn/u4-')) {
      detected = 'unit4'
    }

    if (detected && detected !== activeUnit) {
      setActiveUnit(detected)
    }
  }, [location.pathname, location.search, activeUnit, setActiveUnit])

  const switchUnit = useCallback((nextUnit: ActiveUnit) => {
    setActiveUnit(nextUnit)
    const path = location.pathname
    const params = new URLSearchParams(location.search)
    const tab = params.get('tab')

    if (path === '/') {
      return
    }
    if (path === '/learn' || path.startsWith('/learn/')) {
      const next = new URLSearchParams()
      if (path === '/learn' && tab === 'insights') next.set('tab', 'insights')
      next.set('unit', nextUnit)
      navigate(`/learn?${next.toString()}`)
      return
    }
    if (path === '/practice') {
      if (tab === 'traps' || tab === 'flashcards') {
        navigate(`/practice?tab=${tab}&unit=${nextUnit}`)
      } else {
        navigate(`/practice?unit=${nextUnit}`)
      }
      return
    }
    if (path === '/review' || path.startsWith('/review/')) {
      navigate(`/review?unit=${nextUnit}`)
      return
    }
    if (path === '/grades') {
      navigate(`/grades?unit=${nextUnit}`)
      return
    }
    if (path === '/library') {
      navigate(`/library?filter=${nextUnit}`)
      return
    }
  }, [location.pathname, location.search, navigate, setActiveUnit])

  const value = useMemo<UnitContextValue>(() => ({
    activeUnit,
    unitMeta: UNIT_META[activeUnit],
    setActiveUnit,
    switchUnit,
  }), [activeUnit, setActiveUnit, switchUnit])

  return <UnitContext.Provider value={value}>{children}</UnitContext.Provider>
}

export function useActiveUnit(): UnitContextValue {
  const ctx = useContext(UnitContext)
  if (!ctx) throw new Error('useActiveUnit must be used inside UnitProvider')
  return ctx
}
