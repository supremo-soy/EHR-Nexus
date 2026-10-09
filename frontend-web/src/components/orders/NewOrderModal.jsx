import { useState, useEffect } from 'react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';

export default function NewOrderModal({ isOpen, onClose, onOrderCreated }) {
  const { addToast } = useToast();
  const [patients, setPatients] = useState([]);
  const [loading, setLoading] = useState(false);

  const [formData, setFormData] = useState({
    patientId: '',
    type: 'Laboratory Request',
    details: '',
    priority: 'Routine'
  });

  useEffect(() => {
    if (isOpen) {
      FrontendAPI.getPatients().then(res => setPatients(res)).catch(err => console.error(err));
    }
  }, [isOpen]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.patientId || !formData.details) {
      addToast('Please fill in all required fields.', 'error');
      return;
    }

    setLoading(true);
    try {
      const selectedPatient = patients.find(p => p.id === formData.patientId);
      const submissionData = {
        ...formData,
        patient: selectedPatient ? selectedPatient.name : 'Unknown Patient',
      };

      const result = await FrontendAPI.createOrder(submissionData);
      addToast('Order created successfully!', 'success');
      if (onOrderCreated) {
        onOrderCreated(result.order || result);
      }
      onClose();
      setFormData({
        patientId: '',
        type: 'Laboratory Request',
        details: '',
        priority: 'Routine'
      });
    } catch (error) {
      addToast(error.message || 'Failed to create order.', 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="New Clinical Order">
      <form onSubmit={handleSubmit} className="p-6 space-y-4">
        
        <div>
          <label className="block text-sm font-bold text-slate-700 mb-1">Select Patient *</label>
          <select 
            required
            className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none"
            value={formData.patientId}
            onChange={(e) => setFormData({...formData, patientId: e.target.value})}
          >
            <option value="">-- Select a Patient --</option>
            {patients.map(p => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">Order Type *</label>
            <select 
              required
              className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none"
              value={formData.type}
              onChange={(e) => setFormData({...formData, type: e.target.value})}
            >
              <option value="Laboratory Request">Laboratory Request</option>
              <option value="Imaging">Imaging / Radiology</option>
              <option value="Referral">Specialist Referral</option>
            </select>
            <p className="text-xs text-slate-500 mt-1">Prescriptions are issued when signing a consultation.</p>
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">Priority *</label>
            <select 
              required
              className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none"
              value={formData.priority}
              onChange={(e) => setFormData({...formData, priority: e.target.value})}
            >
              <option value="Routine">Routine</option>
              <option value="Urgent">Urgent</option>
              <option value="STAT">STAT</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm font-bold text-slate-700 mb-1">Order Details / Instructions *</label>
          <textarea 
            required
            rows="3"
            placeholder="e.g. Complete Blood Count (CBC) with differential..."
            className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none"
            value={formData.details}
            onChange={(e) => setFormData({...formData, details: e.target.value})}
          ></textarea>
        </div>

        <div className="flex justify-end gap-3 pt-4 border-t border-slate-100">
          <button 
            type="button" 
            onClick={onClose}
            className="px-5 py-2 text-slate-500 hover:bg-slate-100 rounded-lg font-bold transition-colors"
          >
            Cancel
          </button>
          <button 
            type="submit" 
            disabled={loading}
            className="px-5 py-2 bg-primary text-white rounded-lg hover:bg-primary/90 font-bold transition-all shadow-md shadow-primary/20 disabled:opacity-50"
          >
            {loading ? 'Creating...' : 'Submit Order'}
          </button>
        </div>
      </form>
    </Modal>
  );
}
