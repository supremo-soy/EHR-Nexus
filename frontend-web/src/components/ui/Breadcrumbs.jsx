import React from 'react';
import { useLocation, Link } from 'react-router-dom';
import { ChevronRight, Home } from 'lucide-react';

const PATH_LABELS = {
  'dashboard': 'Dashboard',
  'patients': 'Patients',
  'consultations': 'Consultations',
  'orders': 'Orders',
  'laboratories': 'Laboratories',
  'appointments': 'Appointments',
  'workspace': 'Patient Workspace',
  'overview': 'Overview',
  'consultation': 'Clinical Notes (S&O)',
  'diagnostic-engine': 'AI Support',
  'assessment': 'Assessment & Plan',
  'summary': 'Summary',
  'follow-up': 'Follow-Up & Referrals',
  'medications': 'Medications',
  'records': 'Medical Records',
  'diagnosis': 'Diagnosis',
  'history': 'Visit History',
  'patient': 'Patient Portal',
  'secretary': 'Secretary Portal',
  'admin': 'Admin Portal',
  'users': 'User Management',
  'audit-logs': 'Audit Logs',
  'settings': 'System Settings',
  'requests': 'Requests',
};

export default function Breadcrumbs() {
  const location = useLocation();
  const rawSegments = location.pathname.split('/').filter(Boolean);

  if (rawSegments.length <= 1) return null;

  // Filter out raw Firestore / Firebase UIDs (e.g. following 'workspace')
  const validIndices = [];
  rawSegments.forEach((segment, idx) => {
    if (idx > 0 && rawSegments[idx - 1] === 'workspace') {
      // Omit the raw patient ID segment from the breadcrumb trail
      return;
    }
    validIndices.push(idx);
  });

  const crumbs = validIndices.map((origIdx, displayIdx) => {
    const segment = rawSegments[origIdx];
    const path = segment === 'workspace' && rawSegments[1]
      ? `/workspace/${rawSegments[1]}/overview${location.search}`
      : '/' + rawSegments.slice(0, origIdx + 1).join('/');
    const label = PATH_LABELS[segment] || segment.replace(/-/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    const isLast = displayIdx === validIndices.length - 1;

    return { path, label, isLast, segment };
  });

  return (
    <nav className="flex items-center gap-1.5 text-sm mb-4 px-1 py-2" aria-label="Breadcrumb">
      <Link 
        to="/" aria-label="Home"
        className="text-slate-400 dark:text-slate-500 hover:text-primary transition-colors"
      >
        <Home size={15} aria-hidden="true" />
      </Link>
      {crumbs.map((crumb, i) => (
        <React.Fragment key={i}>
          <ChevronRight size={14} className="text-slate-300 dark:text-slate-600" />
          {crumb.isLast ? (
            <span aria-current="page" className="font-semibold text-slate-700 dark:text-slate-200 truncate max-w-[200px]">
              {crumb.label}
            </span>
          ) : (
            <Link 
              to={crumb.path}
              className="text-slate-400 dark:text-slate-500 hover:text-primary transition-colors truncate max-w-[160px]"
            >
              {crumb.label}
            </Link>
          )}
        </React.Fragment>
      ))}
    </nav>
  );
}
