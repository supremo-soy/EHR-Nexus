import { useLocation, useNavigate } from 'react-router-dom';
import BrandLogo from './BrandLogo';
export default function MobileNavigation({ items, onSettings, onLogout }) {
  const navigate = useNavigate();
  const location = useLocation();
  return <nav aria-label="Portal navigation" className="lg:hidden p-3 bg-white dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 flex flex-wrap gap-2 items-center">
    <div className="basis-full"><BrandLogo className="w-40" /></div>
    <label className="flex-1 min-w-0 text-sm">Page
      <select aria-label="Portal page" value={location.pathname} onChange={event => navigate(event.target.value)} className="block w-full mt-1 border rounded-lg p-2 bg-white dark:bg-slate-800">
        {!items.some(item => item.path === location.pathname) && <option value={location.pathname}>Current page</option>}
        {items.map(item => <option key={item.path} value={item.path}>{item.label}</option>)}
      </select>
    </label>
    {onSettings && <button type="button" onClick={onSettings} className="px-3 py-2 border rounded-lg">Settings</button>}
    <button type="button" onClick={onLogout} className="px-3 py-2 border rounded-lg">Sign out</button>
  </nav>;
}
