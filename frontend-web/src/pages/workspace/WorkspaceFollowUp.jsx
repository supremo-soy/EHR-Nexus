import React, { useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Calendar as CalendarIcon, Check } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';

export default function WorkspaceFollowUp() {
  const { patient } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  
  const [selectedDate, setSelectedDate] = useState('');

  const handleFinish = () => {
    addToast('Consultation workflow completed successfully.', 'success');
    navigate('/');
  };

  return (
    <div className="max-w-3xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="text-center mb-10">
        <div className="w-20 h-20 bg-success/10 text-success rounded-full flex items-center justify-center mx-auto mb-4">
          <Check size={40} strokeWidth={3} />
        </div>
        <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Orders Finalized</h1>
        <p className="text-slate-500 mt-2 text-lg">Schedule a follow-up appointment or complete the session.</p>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8 max-w-xl mx-auto">
        <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2 mb-6">
          <CalendarIcon className="text-primary" size={24} />
          Schedule Follow-up
        </h2>
        
        <div className="space-y-4">
          <label className="block">
            <span className="text-sm font-bold text-slate-700 block mb-2">Select Date Range</span>
            <select 
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-slate-700 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50"
            >
              <option value="">No Follow-up Required</option>
              <option value="1w">In 1 Week</option>
              <option value="2w">In 2 Weeks</option>
              <option value="1m">In 1 Month</option>
              <option value="3m">In 3 Months</option>
            </select>
          </label>
        </div>

        <div className="mt-8 pt-6 border-t border-slate-100 flex gap-4">
          <button 
            onClick={() => navigate(`/workspace/${patient.id}/orders`)}
            className="px-6 py-3 bg-white border border-slate-200 text-slate-700 rounded-xl hover:bg-slate-50 transition-colors font-bold w-1/3"
          >
            Go Back
          </button>
          <button 
            onClick={handleFinish}
            className="flex-1 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            Complete Session
          </button>
        </div>
      </div>
    </div>
  );
}
