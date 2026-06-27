import React, { useState, useEffect } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Pill, Microscope, FileSignature, Plus, Trash2, ShieldAlert } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';

export default function WorkspaceOrders() {
  const { patient, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();

  // Modal Open/Close States
  const [isMedModalOpen, setIsMedModalOpen] = useState(false);
  const [isLabModalOpen, setIsLabModalOpen] = useState(false);
  const [activeMeds, setActiveMeds] = useState([]);
  const [allergyConflicts, setAllergyConflicts] = useState([]);

  useEffect(() => {
    import('../../services/api').then(({ FrontendAPI }) => {
      FrontendAPI.getMedications(patient.id).then(res => {
        setActiveMeds(res.filter(m => m.status === 'Active').map(m => m.name));
      }).catch(err => console.error(err));
    });
  }, [patient.id]);

  useEffect(() => {
    if (ordersMeds.length === 0) {
      setAllergyConflicts([]);
      return;
    }
    const newMedNames = ordersMeds.map(m => m.name);
    import('../../services/api').then(({ FrontendAPI }) => {
      FrontendAPI.checkMedications(newMedNames, activeMeds, patient.allergies || [])
        .then(res => {
          setAllergyConflicts(res.conflicts || []);
        })
        .catch(err => console.error(err));
    });
  }, [ordersMeds, activeMeds, patient.allergies]);

  // Form Field States
  const [medName, setMedName] = useState('');
  const [medDosage, setMedDosage] = useState('');
  const [medFrequency, setMedFrequency] = useState('Once daily');
  const [medDuration, setMedDuration] = useState('30 days');

  const [labName, setLabName] = useState('');
  const [labPriority, setLabPriority] = useState('Routine');

  const handleOpenMedModal = () => {
    setMedName('');
    setMedDosage('');
    setMedFrequency('Once daily');
    setMedDuration('30 days');
    setIsMedModalOpen(true);
  };

  const handleSaveMedication = (e) => {
    e.preventDefault();
    if (!medName.trim()) {
      addToast('Medication name is required.', 'error');
      return;
    }
    setOrdersMeds([...ordersMeds, { 
      id: Date.now(), 
      name: medName, 
      dosage: medDosage, 
      frequency: medFrequency, 
      duration: medDuration 
    }]);
    setIsMedModalOpen(false);
    addToast(`${medName} added to pending orders.`, 'success');
  };

  const handleOpenLabModal = () => {
    setLabName('');
    setLabPriority('Routine');
    setIsLabModalOpen(true);
  };

  const handleSaveLab = (e) => {
    e.preventDefault();
    if (!labName.trim()) {
      addToast('Lab request name is required.', 'error');
      return;
    }
    setOrdersLabs([...ordersLabs, { 
      id: Date.now(), 
      name: labName, 
      priority: labPriority 
    }]);
    setIsLabModalOpen(false);
    addToast(`${labName} added to pending lab requests.`, 'success');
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
              onClick={handleOpenMedModal}
              className="text-primary hover:bg-primary/10 p-2 rounded-lg transition-colors flex items-center gap-1 text-sm font-bold"
            >
              <Plus size={16} /> Add New
            </button>
          </div>
          
          {allergyConflicts.length > 0 && (
            <div className="mx-6 mt-4 p-4 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl space-y-2 animate-pulse">
              <h4 className="font-bold flex items-center gap-2 text-sm">
                <ShieldAlert size={16} className="text-rose-500" />
                Allergy & Interaction Warnings:
              </h4>
              <ul className="list-disc pl-5 text-xs space-y-1">
                {allergyConflicts.map((c, idx) => <li key={idx}>{c}</li>)}
              </ul>
            </div>
          )}
          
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
              onClick={handleOpenLabModal}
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

      {/* Medication Order Modal */}
      <Modal isOpen={isMedModalOpen} onClose={() => setIsMedModalOpen(false)} title="Add Prescription Order" width="max-w-md">
        <form onSubmit={handleSaveMedication} className="p-6 space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Medication Name</label>
            <input 
              type="text" 
              value={medName} 
              onChange={(e) => setMedName(e.target.value)} 
              placeholder="e.g. Amoxicillin, Lisinopril" 
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary/20"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Dosage / Strength</label>
            <input 
              type="text" 
              value={medDosage} 
              onChange={(e) => setMedDosage(e.target.value)} 
              placeholder="e.g. 500mg, 10ml" 
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Frequency</label>
              <select 
                value={medFrequency} 
                onChange={(e) => setMedFrequency(e.target.value)} 
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary/20"
              >
                <option value="Once daily">Once daily</option>
                <option value="Twice daily">Twice daily</option>
                <option value="Three times daily">Three times daily</option>
                <option value="Four times daily">Four times daily</option>
                <option value="Every 4 hours">Every 4 hours</option>
                <option value="Every 6 hours">Every 6 hours</option>
                <option value="Every 8 hours">Every 8 hours</option>
                <option value="As needed (PRN)">As needed (PRN)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Duration</label>
              <select 
                value={medDuration} 
                onChange={(e) => setMedDuration(e.target.value)} 
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary/20"
              >
                <option value="5 days">5 days</option>
                <option value="7 days">7 days</option>
                <option value="10 days">10 days</option>
                <option value="14 days">14 days</option>
                <option value="30 days">30 days</option>
                <option value="60 days">60 days</option>
                <option value="90 days">90 days</option>
                <option value="Ongoing">Ongoing</option>
              </select>
            </div>
          </div>
          <div className="pt-4 border-t border-slate-100 flex gap-3">
            <button 
              type="button" 
              onClick={() => setIsMedModalOpen(false)}
              className="w-1/2 py-2.5 border border-slate-200 text-slate-700 font-bold rounded-xl hover:bg-slate-50 transition-colors"
            >
              Cancel
            </button>
            <button 
              type="submit" 
              className="w-1/2 py-2.5 bg-primary text-white font-bold rounded-xl hover:bg-primary/90 transition-colors shadow-md shadow-primary/10"
            >
              Add Order
            </button>
          </div>
        </form>
      </Modal>

      {/* Lab Order Modal */}
      <Modal isOpen={isLabModalOpen} onClose={() => setIsLabModalOpen(false)} title="Order Laboratory Request" width="max-w-md">
        <form onSubmit={handleSaveLab} className="p-6 space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Laboratory Test Name</label>
            <input 
              type="text" 
              value={labName} 
              onChange={(e) => setLabName(e.target.value)} 
              placeholder="e.g. CBC, Lipid Panel, HbA1c" 
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-4 py-2.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary/20"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-500 uppercase tracking-wider mb-1">Priority</label>
            <select 
              value={labPriority} 
              onChange={(e) => setLabPriority(e.target.value)} 
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2.5 text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary/20"
            >
              <option value="Routine">Routine</option>
              <option value="Stat">Stat (Urgent)</option>
            </select>
          </div>
          <div className="pt-4 border-t border-slate-100 flex gap-3">
            <button 
              type="button" 
              onClick={() => setIsLabModalOpen(false)}
              className="w-1/2 py-2.5 border border-slate-200 text-slate-700 font-bold rounded-xl hover:bg-slate-50 transition-colors"
            >
              Cancel
            </button>
            <button 
              type="submit" 
              className="w-1/2 py-2.5 bg-purple-600 text-white font-bold rounded-xl hover:bg-purple-700 transition-colors shadow-md shadow-purple-600/10"
            >
              Add Order
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

