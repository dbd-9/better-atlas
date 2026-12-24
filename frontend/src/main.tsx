import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import { installUndoManager } from './undo'
import './styles.css'
import './pages.css'
import './accessibility.css'
import './apple-theme.css'

// Cmd/Ctrl+Z and the usual redo chords work in every text field on every device.
installUndoManager()
// The offline service worker is registered when HoldMyHand opens (see HoldMyHand.tsx),
// so the app shell is cached for downloaded lessons without affecting other pages.

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
