import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import AppErrorBoundary from './components/ui/AppErrorBoundary'
import { initializeTheme } from './hooks/useTheme'
import { startActivityTracking } from './utils/userActivity'

initializeTheme()
// Background refreshes pause after 5 idle minutes (Firestore read quota).
startActivityTracking()

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AppErrorBoundary>
      <App />
    </AppErrorBoundary>
  </StrictMode>,
)
