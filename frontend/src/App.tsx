import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { ThemeProvider, useTheme } from './theme'
import { PreferencesProvider, usePreferences } from './preferences'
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
import GanttStudioPage from './pages/GanttStudioPage'

import { ErrorState, Spinner } from './components/ui'
import Setup from './setup/Setup'
import type { SettingsData } from './setup/types'

function StandaloneStartup() {
  const { settings, loading, error, reload } = usePreferences()
  const { setPref } = useTheme()
  const navigate = useNavigate()
  useEffect(() => {
    if (settings) {
      try {
        if (!localStorage.getItem('atlas-theme')) setPref((settings as any).theme || 'system', false)
      } catch { setPref((settings as any).theme || 'system', false) }
    }
  }, [settings, setPref])
  if (error && !settings) return <div className="setup-stage"><ErrorState message={error} onRetry={reload} /></div>
  if (!settings) return <div className="setup-stage"><Spinner size={28} /></div>
  if (!settings.setup_complete) return <Setup settings={settings as unknown as SettingsData} onFinish={() => { reload(); navigate('/holdmyhand', { replace: true }) }} />
  return <HoldMyHand />
}

function Startup({ reopen = false }: { reopen?: boolean }) {
  const { settings, loading, error, reload } = usePreferences()
  const [done, setDone] = useState(false)
  const { setPref } = useTheme()
  const navigate = useNavigate()
  useEffect(() => {
    if (settings && !done) {
      try {
        if (!localStorage.getItem('atlas-theme')) setPref((settings as any).theme || 'system', false)
      } catch { setPref((settings as any).theme || 'system', false) }
    }
  }, [settings, done, setPref])
  if (error && !settings) return <div className="setup-stage"><ErrorState message={error} onRetry={reload} /></div>
  if (loading && !settings) return <div className="setup-stage"><Spinner size={28} /></div>
  if (!settings) return <div className="setup-stage"><Spinner size={28} /></div>
  if ((!settings.setup_complete && !done) || (reopen && !done)) return <Setup settings={settings as unknown as SettingsData} onFinish={() => {
    setDone(true)
    reload()
    navigate('/', { replace: true })
  }} />
  return <Layout />
}

export default function App() {
  return (
    <ThemeProvider>
      <PreferencesProvider>
        <ToastProvider>
          <BrowserRouter>
            <UnitProvider>
              <GuidedSessionProvider>
              <Routes>
                <Route path="/setup" element={<Startup key="reopen" reopen />} />
                <Route path="/holdmyhand" element={<StandaloneStartup />} />
                <Route element={<Startup key="default" />}>
                  <Route path="/" element={<Dashboard />} />
                  <Route path="/library" element={<Library />} />
                  <Route path="/learn" element={<Learn />} />
                  <Route path="/learn/:lessonId" element={<Lesson />} />
                  <Route path="/practice" element={<Practice />} />
                  <Route path="/review" element={<ReviewHome />} />
                  <Route path="/review/:reviewId" element={<ReviewDetail />} />
                  <Route path="/tutor" element={<Tutor />} />
                  <Route path="/gantt" element={<GanttStudioPage />} />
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
      </PreferencesProvider>
    </ThemeProvider>
  )
}
