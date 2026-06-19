import React from 'react';
import { Outlet, NavLink, useNavigate, useParams } from 'react-router-dom';
import { 
  ArrowLeft, 
  User, 
  FileText, 
  Activity, 
  FlaskConical, 
  CalendarCheck,
  Stethoscope,
  ChevronRight
} from 'lucide-react';

export default function WorkspaceLayout() {
  const navigate = useNavigate();
  const { patientId } = useParams();
  const [patient, setPatient] = React.useState(null);
  const [loading, setLoading] = React.useState(true);

  const [formData, setFormData] = React.useState({
    subjective: '',
    objective: '',
    assessment: '',
    plan: ''
  });

  const [ordersMeds, setOrdersMeds] = React.useState([]);
  const [ordersLabs, setOrdersLabs] = React.useState([]);

  React.useEffect(() => {
    let isMounted = true;
    import('../services/api').then(({ FrontendAPI }) => {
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
    });
    return () => { isMounted = false };
  }, [patientId]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-screen bg-[#F8FAFC]">
        <div className="text-primary font-bold animate-pulse">Loading Patient Record...</div>
      </div>
    );
  }

  if (!patient) {
    return (
      <div className="flex flex-col justify-center items-center h-screen bg-[#F8FAFC]">
        <h2 className="text-2xl font-bold text-slate-800">Patient Not Found</h2>
        <button onClick={() => navigate('/dashboard/patients')} className="mt-4 text-primary font-bold">Return to Directory</button>
      </div>
    );
  }

  const steps = [
    { path: `/workspace/${patient.id}/overview`, label: 'Overview', icon: User },
    { path: `/workspace/${patient.id}/consultation`, label: 'Consultation (SOAP)', icon: FileText },
    { path: `/workspace/${patient.id}/diagnostic-engine`, label: 'Diagnostic Engine', icon: Activity },
    { path: `/workspace/${patient.id}/orders`, label: 'Orders & Labs', icon: FlaskConical },
    { path: `/workspace/${patient.id}/follow-up`, label: 'Follow-up', icon: CalendarCheck },
  ];

  return (
    <div className="flex h-screen bg-[#F8FAFC]">
      {/* Workflow Sidebar */}
      <aside className="w-72 bg-white border-r border-slate-200 flex flex-col shadow-sm z-10 shrink-0">
        <div className="p-4 border-b border-slate-100 flex items-center gap-3">
          <button 
            onClick={() => navigate('/dashboard')}
            className="p-2 text-slate-500 hover:text-slate-800 hover:bg-slate-100 rounded-lg transition-colors"
            title="Back to Dashboard"
          >
            <ArrowLeft size={20} />
          </button>
          <div>
            <h2 className="font-bold text-slate-800 text-lg flex items-center gap-2">
              <Stethoscope className="text-primary" size={20} />
              Consultation
            </h2>
          </div>
        </div>

        {/* Patient Context Card */}
        <div className="p-5 border-b border-slate-100 bg-slate-50/50">
          <div className="flex items-start justify-between mb-3">
            <div>
              <h3 className="text-xl font-bold text-slate-900">{patient.name}</h3>
              <p className="text-sm text-slate-500">{patient.id} • {patient.gender}, {patient.age}y</p>
            </div>
            <div className="w-10 h-10 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-lg">
              {patient.name.split(' ').map(n => n[0]).join('')}
            </div>
          </div>
          
          <div className="grid grid-cols-2 gap-y-2 mt-4 text-sm">
            <div>
              <span className="text-slate-500 text-xs block uppercase tracking-wider font-semibold">Blood</span>
              <span className="font-medium text-danger">{patient.bloodType}</span>
            </div>
            <div>
              <span className="text-slate-500 text-xs block uppercase tracking-wider font-semibold">Allergies</span>
              <span className="font-medium text-orange-600 truncate block" title={formData.allergies || patient.allergies?.join(', ') || 'None Known'}>
                {formData.allergies || patient.allergies?.join(', ') || 'None Known'}
              </span>
            </div>
            <div>
              <span className="text-slate-500 text-xs block uppercase tracking-wider font-semibold">BP</span>
              <span className="font-medium text-slate-700">{formData.bp || patient.vitals?.bp || 'N/A'}</span>
            </div>
            <div>
              <span className="text-slate-500 text-xs block uppercase tracking-wider font-semibold">Weight</span>
              <span className="font-medium text-slate-700">{formData.weight || patient.vitals?.weight || 'N/A'}</span>
            </div>
          </div>
        </div>
        
        {/* Navigation Stepper */}
        <div className="flex-1 overflow-y-auto p-4">
          <p className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-4 px-2">Workflow Steps</p>
          <nav className="space-y-1 relative">
            <div className="absolute left-[21px] top-6 bottom-6 w-0.5 bg-slate-100 -z-10"></div>
            {steps.map((step) => (
              <NavLink
                key={step.path}
                to={step.path}
                className={({ isActive }) => `
                  group flex items-center gap-3 px-3 py-3 rounded-xl transition-all duration-200
                  ${isActive 
                    ? 'bg-primary/5 text-primary shadow-sm ring-1 ring-primary/20' 
                    : 'text-slate-500 hover:bg-slate-50 hover:text-slate-800'}
                `}
              >
                {({ isActive }) => (
                  <>
                    <div className={`
                      flex items-center justify-center w-8 h-8 rounded-full shrink-0
                      ${isActive ? 'bg-primary text-white shadow-md' : 'bg-white border-2 border-slate-200 text-slate-400 group-hover:border-slate-300'}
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
      <main className="flex-1 overflow-y-auto relative bg-[#F8FAFC]">
        <div className="absolute inset-0 bg-gradient-to-b from-white/60 to-transparent h-64 pointer-events-none"></div>
        <div className="relative z-10 p-8 min-h-full">
          <Outlet context={{ patient, formData, setFormData, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs }} />
        </div>
      </main>
    </div>
  );
}
