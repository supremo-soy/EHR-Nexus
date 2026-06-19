import React, { useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Pill, Microscope, FileSignature, Plus, Trash2 } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';

export default function WorkspaceOrders() {
  const { patient, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();

  const handleAddMedication = () => {
    const name = window.prompt("Enter Medication Name:");
    if (name) {
      setOrdersMeds([...ordersMeds, { id: Date.now(), name, dosage: '', frequency: 'As directed', duration: '30 days' }]);
    }
  };

  const handleAddLab = () => {
    const name = window.prompt("Enter Lab Request Name:");
    if (name) {
      setOrdersLabs([...ordersLabs, { id: Date.now(), name, priority: 'Routine' }]);
    }
  };

  const handleComplete = () => {
    addToast('Orders signed and routed successfully.', 'success');
    navigate(`/workspace/${patient.id}/follow-up`);
  };

  const removeMed = (id) => setOrdersMeds(ordersMeds.filter(m => m.id !== id));
  const removeLab = (id) => setOrdersLabs(ordersLabs.filter(l => l.id !== id));

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Clinical Orders</h1>
          <p className="text-slate-500 mt-1">Review and finalize prescriptions and laboratory requests.</p>
        </div>
        <button 
          onClick={handleComplete}
          className="flex items-center gap-2 px-6 py-3 bg-success text-white rounded-xl hover:bg-success/90 transition-all shadow-md shadow-success/20 font-bold"
        >
          <FileSignature size={20} />
          Sign & Proceed
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Medications */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 flex flex-col">
          <div className="p-6 border-b border-slate-100 flex justify-between items-center">
            <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2">
              <Pill className="text-primary" size={24} />
              Prescriptions
            </h2>
            <button 
              onClick={handleAddMedication}
              className="text-primary hover:bg-primary/10 p-2 rounded-lg transition-colors flex items-center gap-1 text-sm font-bold"
            >
              <Plus size={16} /> Add New
            </button>
          </div>
          
          <div className="p-6 flex-1">
            {ordersMeds.length === 0 ? (
              <div className="text-center text-slate-400 py-8 italic">No medications ordered.</div>
            ) : (
              <ul className="space-y-4">
                {ordersMeds.map(med => (
                  <li key={med.id} className="flex justify-between items-start p-4 rounded-xl border border-slate-100 bg-slate-50 group hover:border-primary/30 transition-colors">
                    <div>
                      <h4 className="font-bold text-slate-800 text-lg">{med.name} <span className="text-slate-500 text-base font-normal">{med.dosage}</span></h4>
                      <p className="text-sm text-slate-600 mt-1">Sig: {med.frequency} for {med.duration}</p>
                    </div>
                    <button 
                      onClick={() => removeMed(med.id)}
                      className="text-slate-400 hover:text-danger p-2 transition-colors rounded-lg hover:bg-danger/10 opacity-0 group-hover:opacity-100"
                    >
                      <Trash2 size={18} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Labs */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-200 flex flex-col">
          <div className="p-6 border-b border-slate-100 flex justify-between items-center">
            <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2">
              <Microscope className="text-purple-600" size={24} />
              Laboratory Requests
            </h2>
            <button 
              onClick={handleAddLab}
              className="text-purple-600 hover:bg-purple-600/10 p-2 rounded-lg transition-colors flex items-center gap-1 text-sm font-bold"
            >
              <Plus size={16} /> Add New
            </button>
          </div>
          
          <div className="p-6 flex-1">
            {ordersLabs.length === 0 ? (
              <div className="text-center text-slate-400 py-8 italic">No labs ordered.</div>
            ) : (
              <ul className="space-y-4">
                {ordersLabs.map(lab => (
                  <li key={lab.id} className="flex justify-between items-center p-4 rounded-xl border border-slate-100 bg-slate-50 group hover:border-purple-300 transition-colors">
                    <div>
                      <h4 className="font-bold text-slate-800">{lab.name}</h4>
                      <div className="flex gap-2 mt-2">
                        <span className={`px-2 py-0.5 rounded text-xs font-bold ${
                          lab.priority === 'Stat' ? 'bg-danger/10 text-danger' : 'bg-slate-200 text-slate-600'
                        }`}>
                          {lab.priority}
                        </span>
                      </div>
                    </div>
                    <button 
                      onClick={() => removeLab(lab.id)}
                      className="text-slate-400 hover:text-danger p-2 transition-colors rounded-lg hover:bg-danger/10 opacity-0 group-hover:opacity-100"
                    >
                      <Trash2 size={18} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
