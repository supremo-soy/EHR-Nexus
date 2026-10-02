import React, { useState, useEffect } from 'react';
import { useOutletContext, useNavigate } from 'react-router-dom';
import { PlayCircle, AlertTriangle, FileText, Calendar } from 'lucide-react';
import PatientTimeline from '../../components/ui/PatientTimeline';
import VitalsChart from '../../components/dashboard/VitalsChart';
import ClinicalSummary from '../../components/workspace/ClinicalSummary';
import { FrontendAPI } from '../../services/api';

export default function WorkspaceOverview() {
  const { patient } = useOutletContext();
  const navigate = useNavigate();
  const [consultations, setConsultations] = useState([]);

  const parseVitalsFromConsultations = (conlist) => {
    if (!conlist || conlist.length === 0) return [];
    const validPoints = [];
    conlist.forEach(c => {
      const objText = c.soap?.objective || '';
      const bpMatch = objText.match(/(?:bp|blood pressure|pressure)[:\s]*(\d+\/\d+)/i);
      const hrMatch = objText.match(/(?:hr|heart rate|pulse)[:\s]*(\d+)/i);
      const sugarMatch = objText.match(/(?:sugar|glucose)[:\s]*(\d+)/i);
      const tempMatch = objText.match(/(?:temp|temperature)[:\s]*(\d+(?:\.\d+)?)/i);

      let systolic = null;
      let diastolic = null;
      if (bpMatch) {
        const [sys, dia] = bpMatch[1].split('/').map(Number);
        if (sys && dia) {
          systolic = sys;
          diastolic = dia;
        }
      }

      const hr = hrMatch ? parseInt(hrMatch[1], 10) : null;
      const sugar = sugarMatch ? parseInt(sugarMatch[1], 10) : null;
      const temp = tempMatch ? parseFloat(tempMatch[1]) : null;

      if (systolic !== null || hr !== null || sugar !== null || temp !== null) {
        validPoints.push({
          date: c.date || (c.created_at ? new Date(c.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : 'Recent'),
          systolic,
          diastolic,
          hr,
          sugar,
          temp
        });
      }
    });
    return validPoints.reverse();
  };

  useEffect(() => {
    let isMounted = true;
    if (patient?.id) {
      FrontendAPI.getConsultations(patient.id).then(res => {
        if (isMounted) setConsultations(res);
      }).catch(console.error);
    }
    return () => { isMounted = false; };
  }, [patient?.id]);

  const timelineEvents = [
    ...consultations.map(c => ({
      type: 'consultation',
      category: 'Consultation',
      date: c.created_at ? new Date(c.created_at).toLocaleDateString() : 'Recent',
      title: 'Clinical Encounter',
      description: '',
      soap: c.soap,
      doctor: 'Dr. Connor'
    })),
    {
      type: 'consultation',
      category: 'Registration',
      date: patient.created_at ? new Date(patient.created_at).toLocaleDateString() : 'Recently',
      title: 'Patient Registered',
      description: 'Initial registration into the EHR Nexus system.',
      doctor: 'Admin'
    }
  ];

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 max-w-5xl mx-auto">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Patient Overview</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Review clinical history before beginning the consultation.</p>
        </div>
        <button 
          onClick={() => navigate(`/workspace/${patient.id}/consultation`)}
          className="flex items-center gap-2 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
        >
          <PlayCircle size={20} />
          Begin Consultation
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Timeline */}
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 p-6">
            <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2 mb-2">
              <Calendar className="text-secondary" size={24} />
              Clinical History
            </h2>
            <PatientTimeline events={timelineEvents} patient={patient} />
          </div>
          
          <VitalsChart vitalsHistory={parseVitalsFromConsultations(consultations)} />
        </div>

        {/* Right Column: Quick Insights */}
        <div className="space-y-6">
          <div className="bg-danger/5 border border-danger/20 rounded-2xl p-6">
            <h3 className="text-danger font-bold flex items-center gap-2 mb-4">
              <AlertTriangle size={20} />
              Active Warnings
            </h3>
            <ul className="space-y-3">
              {patient.allergies && patient.allergies.length > 0 && patient.allergies[0] !== 'None Known' && patient.allergies[0] !== '' && patient.allergies.map((allergy, idx) => (
                <li key={`allergy-${idx}`} className="flex gap-2 text-sm text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 p-3 rounded-lg border border-danger/10 shadow-sm">
                  <span className="font-bold text-danger">•</span>
                  Allergic to {allergy}
                </li>
              ))}
              {patient.chronicDiseases && patient.chronicDiseases.length > 0 && patient.chronicDiseases.map((disease, idx) => (
                <li key={`disease-${idx}`} className="flex gap-2 text-sm text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 p-3 rounded-lg border border-warning/20 shadow-sm">
                  <span className="font-bold text-warning-600 dark:text-warning-500">•</span>
                  Chronic: {disease}
                </li>
              ))}
              {(!patient.allergies || patient.allergies.length === 0 || patient.allergies[0] === 'None Known' || patient.allergies[0] === '') && (!patient.chronicDiseases || patient.chronicDiseases.length === 0) && (
                <li className="flex gap-2 text-sm text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 p-3 rounded-lg border border-slate-100 dark:border-slate-700/60 shadow-sm">
                  <span className="font-bold text-success">•</span>
                  No known allergies or active warnings
                </li>
              )}
            </ul>
          </div>

          <ClinicalSummary patientId={patient.id} />
        </div>
      </div>
    </div>
  );
}
