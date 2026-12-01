import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import FreismLocalEntry from './pages/FreismLocalEntry.jsx'
import AppErrorBoundary from './components/ui/AppErrorBoundary'

// This public FREISM entry is independent of the authenticated clinical app.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AppErrorBoundary>
      <FreismLocalEntry />
    </AppErrorBoundary>
  </StrictMode>,
)
