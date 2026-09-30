import React, { useState } from 'react';
import { Outlet, NavLink, useNavigate, useParams } from 'react-router-dom';
import { 
  ArrowLeft, 
  User, 
  FileText, 
  Activity, 
  FlaskConical, 
  CalendarCheck,
  Stethoscope,
  ChevronRight,
  Moon,
  Sun,
  ClipboardList
} from 'lucide-react';
import Breadcrumbs from '../components/ui/Breadcrumbs';
import { FrontendAPI } from '../services/api';
import { formatClinicalAge, formatDateOfBirth } from '../utils/clinicalFormatters';

export default function WorkspaceLayout() {
  const navigate = useNavigate();
  const { patientId } = useParams();
  const [patient, setPatient] = React.useState(null);
  const [loading, setLoading] = React.useState(true);

  // Dark mode state
  const [isDarkMode, setIsDarkMode] = useState(() => {
    if (typeof window !== 'undefined') {
      return document.documentElement.classList.contains('dark') || localStorage.getItem('theme') === 'dark';
    }
    return false;
  });

  const toggleDarkMode = () => {
    setIsDarkMode(!isDarkMode);
    if (!isDarkMode) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('theme', 'light');
    }
  };

  React.useEffect(() => {
    const isDark = localStorage.getItem('theme') === 'dark' || 
                   (!('theme' in localStorage) && window.matchMedia('(prefers-color-scheme: dark)').matches);
    if (isDark) {
      document.documentElement.classList.add('dark');
      setIsDarkMode(true);
    } else {
      document.documentElement.classList.remove('dark');
      setIsDarkMode(false);
    }
  }, []);

  const [formData, setFormData] = React.useState({
    subjective: '',
    objective: '',
    assessment: '',
    plan: ''
  });

  const [aiData, setAiData] = React.useState(null);

  const [ordersMeds, setOrdersMeds] = React.useState([]);
  const [ordersLabs, setOrdersLabs] = React.useState([]);

  React.useEffect(() => {
    let isMounted = true;
    FrontendAPI.getPatient(patientId)
      .then(res => {
        if (isMounted) {
          setPatient({
            ...res,
            vitals: res.vitals || { bp: '120/80', hr: '72', temp: '36.8°C', weight: '65 kg' },
            allergies: res.allergies || ['None Known']
          });
          setLoading(false);
        }
      })
      .catch(() => {
        if (isMounted) setLoading(false);
      });
    return () => { isMounted = false };
  }, [patientId]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-screen bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
        <div className="text-primary font-bold animate-pulse text-lg">Loading Patient Record...</div>
      </div>
    );
  }

  if (!patient) {
    return (
      <div className="flex flex-col justify-center items-center h-screen bg-[#F8FAFC] dark:bg-slate-900">
        <h2 className="text-2xl font-bold text-slate-800 dark:text-slate-200">Patient Not Found</h2>
        <button onClick={() => navigate('/dashboard/patients')} className="mt-4 text-primary font-bold">Return to Directory</button>
      </div>
    );
  }

  const steps = [
    { path: `/workspace/${patient.id}/overview`, label: 'Overview', icon: User },
    { path: `/workspace/${patient.id}/consultation`, label: 'Clinical Notes (S&O)', icon: FileText },
    { path: `/workspace/${patient.id}/diagnostic-engine`, label: 'Diagnostic Engine', icon: Activity },
    { path: `/workspace/${patient.id}/assessment`, label: 'Assessment & Plan', icon: ClipboardList },
    { path: `/workspace/${patient.id}/orders`, label: 'Orders & Labs', icon: FlaskConical },
    { path: `/workspace/${patient.id}/follow-up`, label: 'Follow-up', icon: CalendarCheck },
  ];

  return (
    <div className="flex h-screen bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      {/* Workflow Sidebar */}
      <aside className="w-72 bg-white dark:bg-slate-800 border-r border-slate-200 dark:border-slate-700/60 flex flex-col shadow-sm z-10 shrink-0">
        <div className="p-4 border-b border-slate-100 dark:border-slate-700 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button 
              onClick={() => navigate('/dashboard')}
              className="p-2 text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:text-slate-100 hover:bg-slate-100 dark:text-slate-400 dark:hover:text-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors"
              title="Back to Dashboard"
            >
              <ArrowLeft size={20} />
            </button>
            <div>
              <h2 className="font-bold text-slate-800 dark:text-slate-200 text-lg flex items-center gap-2">
                <Stethoscope className="text-primary" size={20} />
                Consultation
              </h2>
            </div>
          </div>
          <button 
            onClick={toggleDarkMode}
            className="p-2 text-slate-400 hover:text-slate-600 dark:text-slate-300 dark:hover:text-slate-200 transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700"
            title="Toggle theme"
          >
            {isDarkMode ? <Sun size={20} /> : <Moon size={20} />}
          </button>
        </div>

        {/* Patient Context Card */}
        <div className="p-5 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/40">
          <div className="flex items-start justify-between mb-3">
            <div>
              <h3 className="text-xl font-bold text-slate-900 dark:text-slate-100">{patient.name}</h3>
              <p className="text-sm text-slate-500 dark:text-slate-400">
                {patient.gender ? `${patient.gender} • ` : ''}{formatClinicalAge(patient)}
                {(patient.dob || patient.birthdate || patient.birthDate) && (
                  <span className="text-xs text-slate-400 dark:text-slate-500 block mt-0.5">
                    DOB: {formatDateOfBirth(patient.dob || patient.birthdate || patient.birthDate)}
                  </span>
                )}
              </p>
            </div>
            <div className="w-10 h-10 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-lg">
              {patient.name.split(' ').map(n => n[0]).join('')}
            </div>
          </div>
          
          <div className="grid grid-cols-2 gap-y-2 mt-4 text-sm">
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Blood</span>
              <span className="font-medium text-danger">{patient.bloodType}</span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Allergies</span>
              <span className="font-medium text-orange-600 truncate block" title={formData.allergies || patient.allergies?.join(', ') || 'None Known'}>
                {formData.allergies || patient.allergies?.join(', ') || 'None Known'}
              </span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">BP</span>
              <span className="font-medium text-slate-700 dark:text-slate-300">{formData.bp || patient.vitals?.bp || 'N/A'}</span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Weight</span>
              <span className="font-medium text-slate-700 dark:text-slate-300">{formData.weight || patient.vitals?.weight || 'N/A'}</span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Height</span>
              <span className="font-medium text-slate-700 dark:text-slate-300">{formData.height || patient.vitals?.height || 'N/A'}</span>
            </div>
          </div>
        </div>
        
        {/* Navigation Stepper */}
        <div className="flex-1 overflow-y-auto p-4">
          <p className="text-xs font-bold text-slate-400 dark:text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-4 px-2">Workflow Steps</p>
          <nav className="space-y-1 relative">
            <div className="absolute left-[21px] top-6 bottom-6 w-0.5 bg-slate-100 dark:bg-slate-700 -z-10"></div>
            {steps.map((step) => (
              <NavLink
                key={step.path}
                to={step.path}
                className={({ isActive }) => `
                  group flex items-center gap-3 px-3 py-3 rounded-xl transition-all duration-200
                  ${isActive 
                    ? 'bg-primary/5 text-primary shadow-sm ring-1 ring-primary/20' 
                    : 'text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700/60 hover:text-slate-800 dark:text-slate-100 dark:hover:text-slate-200'}
                `}
              >
                {({ isActive }) => (
                  <>
                    <div className={`
                      flex items-center justify-center w-8 h-8 rounded-full shrink-0
                      ${isActive ? 'bg-primary text-white shadow-md' : 'bg-white dark:bg-slate-800 border-2 border-slate-200 dark:border-slate-700 text-slate-400 dark:text-slate-500 dark:text-slate-400 group-hover:border-slate-300 dark:group-hover:border-slate-650'}
                    `}>
                      <step.icon size={16} />
                    </div>
                    <span className="font-medium flex-1">{step.label}</span>
                    {isActive && <ChevronRight size={18} className="text-primary/50" />}
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </div>
      </aside>

      {/* Main Workspace Area */}
      <main className="flex-1 overflow-y-auto relative bg-[#F8FAFC] dark:bg-slate-900">
        <div className="absolute inset-0 bg-gradient-to-b from-white/60 dark:from-slate-800/10 to-transparent h-64 pointer-events-none"></div>
        <div className="relative z-10 p-8 min-h-full">
          <Breadcrumbs />
          <Outlet context={{ patient, formData, setFormData, aiData, setAiData, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs }} />
        </div>
      </main>
    </div>
  );
}
