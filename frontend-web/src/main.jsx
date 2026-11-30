import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import FreismShowcase from './pages/FreismShowcase.jsx'
import AppErrorBoundary from './components/ui/AppErrorBoundary'

// This public FREISM entry is independent of the authenticated clinical app.
createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AppErrorBoundary>
      <FreismShowcase />
    </AppErrorBoundary>
  </StrictMode>,
)
