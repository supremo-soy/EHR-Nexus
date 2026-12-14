import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { prepareTarget } from './services/firebaseTarget'
import AppErrorBoundary from './components/ui/AppErrorBoundary'
import { initializeTheme } from './hooks/useTheme'
import { startActivityTracking } from './utils/userActivity'

initializeTheme()
// Background refreshes pause after 5 idle minutes (Firestore read quota).
startActivityTracking()
// Program files (not patient data) are kept on the device for a fast start: see public/sw.js.
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => {}); });
}

async function start() {
  await prepareTarget()
  const { default: App } = await import('./App.jsx')
  createRoot(document.getElementById('root')).render(
  <StrictMode>
    <AppErrorBoundary>
      <App />
    </AppErrorBoundary>
  </StrictMode>,
)

}
start().catch(() => {
  document.getElementById('root').textContent = 'Workspace unavailable. Please reload to try again.'
})
