import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { ThemeProvider, useTheme } from './theme'
import { UnitProvider } from './unitContext'
import { ToastProvider } from './components/toast'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Library from './pages/Library'
import Learn from './pages/Learn'
import Lesson from './pages/Lesson'
import Practice from './pages/Practice'
import ReviewHome from './pages/ReviewHome'
import ReviewDetail from './pages/ReviewDetail'
import Tutor from './pages/Tutor'
import Grades from './pages/Grades'
import Settings from './pages/Settings'
import HoldMyHand from './pages/HoldMyHand'
import Gambling from './pages/Gambling'
import Mock from './pages/Mock'
import Schedule from './pages/Schedule'
import GuidedSession from './pages/GuidedSession'
import { GuidedSessionProvider } from './sessionContext'

import { get } from './api'
import { ErrorState, Spinner } from './components/ui'
import Setup from './setup/Setup'
import type { SettingsData } from './setup/types'

function Startup({ reopen = false }: { reopen?: boolean }) {
  const [settings, setSettings] = useState<SettingsData | null>(null)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const { setPref } = useTheme()
  const navigate = useNavigate()
  useEffect(() => {
    const controller = new AbortController()
    setError('')
    get<SettingsData>('/settings', controller.signal).then(data => {
      if (controller.signal.aborted) return
      // A device's own preference takes priority. On a new browser use the saved default.
      try {
        if (!localStorage.getItem('atlas-theme')) setPref(data.theme, false)
      } catch { setPref(data.theme, false) }
      setSettings(data)
    }).catch(e => { if (!controller.signal.aborted) setError(e.message) })
    return () => controller.abort()
  }, [attempt])
  if (error) return <div className="setup-stage"><ErrorState message={error} onRetry={() => setAttempt(n => n + 1)} /></div>
  if (!settings) return <div className="setup-stage"><Spinner size={28} /></div>
  if (!settings.setup_complete || reopen) return <Setup settings={settings} onFinish={() => {
    setSettings({ ...settings, setup_complete: true })
    navigate('/', { replace: true })
  }} />
  return <Layout />
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <BrowserRouter>
          <UnitProvider>
            <GuidedSessionProvider>
              <Routes>
              <Route path="/setup" element={<Startup key="reopen" reopen />} />
              <Route element={<Startup key="default" />}>
                <Route path="/" element={<Dashboard />} />
                <Route path="/library" element={<Library />} />
                <Route path="/learn" element={<Learn />} />
                <Route path="/learn/:lessonId" element={<Lesson />} />
                <Route path="/practice" element={<Practice />} />
                <Route path="/review" element={<ReviewHome />} />
                <Route path="/review/:reviewId" element={<ReviewDetail />} />
                <Route path="/tutor" element={<Tutor />} />
                <Route path="/holdmyhand" element={<HoldMyHand />} />
                <Route path="/grades" element={<Grades />} />
                <Route path="/gambling" element={<Gambling />} />
                <Route path="/mock" element={<Mock />} />
                <Route path="/schedule" element={<Schedule />} />
                <Route path="/session" element={<GuidedSession />} />
                <Route path="/arcade" element={<Navigate to="/gambling" replace />} />
                <Route path="/settings" element={<Settings />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
              </Routes>
            </GuidedSessionProvider>
          </UnitProvider>
        </BrowserRouter>
      </ToastProvider>
    </ThemeProvider>
  )
}
