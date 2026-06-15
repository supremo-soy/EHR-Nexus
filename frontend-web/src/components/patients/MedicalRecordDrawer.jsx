import React, { useState, useEffect } from 'react';
import Modal from '../ui/Modal';
import { useNavigate } from 'react-router-dom';
import { PlayCircle, Activity, FileText, Pill, AlertCircle, Calendar } from 'lucide-react';
import { FrontendAPI } from '../../services/api';

export default function MedicalRecordDrawer({ isOpen, onClose, patient }) {
  const navigate = useNavigate();
  const [consultations, setConsultations] = useState([]);

  useEffect(() => {
    if (isOpen && patient?.id) {
      FrontendAPI.getConsultations(patient.id).then(res => setConsultations(res)).catch(err => console.error(err));
    }
  }, [isOpen, patient]);

  if (!patient) return null;

  return (
    <Modal isOpen={isOpen} onClose={onClose} position="right" title="Medical Record Overview">
      <div className="flex flex-col h-full bg-slate-50/30">
        
        {/* Header Profile */}
        <div className="p-6 bg-white border-b border-slate-100 flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-2xl shrink-0">
              {patient.name.split(' ').map(n => n[0]).join('')}
            </div>
            <div>
              <h2 className="text-2xl font-bold text-slate-800">{patient.name}</h2>
              <p className="text-slate-500 font-medium mt-1">ID: {patient.id} • {patient.age} yrs • {patient.gender}</p>
            </div>
          </div>
          <button 
            onClick={() => {
              onClose();
              navigate(`/workspace/${patient.id}`);
            }}
            className="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            <PlayCircle size={18} />
            Consult
          </button>
        </div>

        {/* Content Body */}
        <div className="p-6 space-y-6 flex-1 overflow-y-auto">
          
          {/* Quick Vitals */}
          <section>
            <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 mb-3">
              <Activity className="text-primary" size={16} /> Latest Vitals
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="p-3 bg-white border border-slate-200 rounded-xl">
                <p className="text-xs text-slate-500 font-bold mb-1">BP</p>
                <p className="font-bold text-slate-800 text-lg">{patient.vitals?.bp || 'N/A'} <span className="text-xs font-normal text-slate-400">mmHg</span></p>
              </div>
              <div className="p-3 bg-white border border-slate-200 rounded-xl">
                <p className="text-xs text-slate-500 font-bold mb-1">Heart Rate</p>
                <p className="font-bold text-slate-800 text-lg">{patient.vitals?.hr || 'N/A'} <span className="text-xs font-normal text-slate-400">bpm</span></p>
              </div>
              <div className="p-3 bg-white border border-slate-200 rounded-xl">
                <p className="text-xs text-slate-500 font-bold mb-1">Temp</p>
                <p className="font-bold text-slate-800 text-lg">{patient.vitals?.temp || 'N/A'} <span className="text-xs font-normal text-slate-400">°F</span></p>
              </div>
              <div className="p-3 bg-white border border-slate-200 rounded-xl">
                <p className="text-xs text-slate-500 font-bold mb-1">Weight</p>
                <p className="font-bold text-slate-800 text-lg">{patient.vitals?.weight || 'N/A'} <span className="text-xs font-normal text-slate-400">lbs</span></p>
              </div>
            </div>
          </section>

          {/* Active Problems & Allergies */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
            <section>
              <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 mb-3">
                <AlertCircle className="text-danger" size={16} /> Active Problems
              </h3>
              <ul className="space-y-2">
                {patient.activeProblems && patient.activeProblems.length > 0 ? (
                  patient.activeProblems.map((problem, i) => (
                    <li key={i} className="p-3 bg-white border border-slate-200 rounded-xl text-sm font-medium text-slate-700">{problem}</li>
                  ))
                ) : (
                  <li className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-sm font-medium text-slate-500 text-center">No active problems recorded.</li>
                )}
              </ul>
            </section>
            
            <section>
              <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 mb-3">
                <Pill className="text-warning-dark" size={16} /> Allergies
              </h3>
              <ul className="space-y-2">
                {patient.allergies && patient.allergies.length > 0 ? (
                  patient.allergies.map((allergy, i) => (
                    <li key={i} className="p-3 bg-danger/5 border border-danger/20 rounded-xl text-sm font-bold text-danger flex justify-between">
                      {allergy}
                    </li>
                  ))
                ) : (
                  <li className="p-3 bg-slate-50 border border-slate-200 rounded-xl text-sm font-medium text-slate-500 text-center">No known allergies.</li>
                )}
              </ul>
            </section>
          </div>

          {/* Timeline */}
          <section>
            <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 mb-4">
              <Calendar className="text-primary" size={16} /> Recent Encounters
            </h3>
            
            <div className="space-y-4 relative before:absolute before:inset-0 before:ml-5 before:-translate-x-px md:before:mx-auto md:before:translate-x-0 before:h-full before:w-0.5 before:bg-gradient-to-b before:from-transparent before:via-slate-200 before:to-transparent">
              
              {consultations.length > 0 ? consultations.map((cons, idx) => (
                <div key={cons.id} className={`relative flex items-center justify-between md:justify-normal md:odd:flex-row-reverse group ${idx === 0 ? 'is-active' : ''}`}>
                  <div className={`flex items-center justify-center w-10 h-10 rounded-full border-4 border-white ${idx === 0 ? 'bg-primary text-white' : 'bg-slate-200 text-slate-500'} shrink-0 md:order-1 md:group-odd:-translate-x-1/2 md:group-even:translate-x-1/2 shadow-sm relative z-10`}>
                    <FileText size={16} />
                  </div>
                  <div className={`w-[calc(100%-4rem)] md:w-[calc(50%-2.5rem)] p-4 rounded-xl border border-slate-200 bg-white shadow-sm ${idx !== 0 ? 'opacity-70' : ''}`}>
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-bold text-slate-800">Encounter Note</span>
                      <span className={`text-xs font-bold px-2 py-0.5 rounded-md ${idx === 0 ? 'text-primary bg-primary/10' : 'text-slate-500 bg-slate-100'}`}>
                        {new Date(cons.date || cons.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <p className="text-sm text-slate-600 mt-2 line-clamp-2">
                      {cons.soap?.subjective || cons.soap?.objective || cons.soap?.assessment || cons.soap?.plan || 'No details recorded.'}
                    </p>
                  </div>
                </div>
              )) : (
                <div className="text-center py-6">
                  <p className="text-sm text-slate-500">No previous encounters recorded.</p>
                </div>
              )}

            </div>
          </section>

        </div>
      </div>
    </Modal>
  );
}
