import React, { useState, useEffect } from 'react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';

export default function NewAppointmentModal({ isOpen, onClose, onAppointmentCreated }) {
  const { addToast } = useToast();
  const [patients, setPatients] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(false);
  const [availableSlots, setAvailableSlots] = useState([]);

  const [formData, setFormData] = useState({
    patientId: '',
    patientName: '',
    doctorId: '',
    date: '',
    time: '',
    type: 'Routine Follow-up'
  });

  useEffect(() => {
    if (isOpen) {
      FrontendAPI.getPatients().then(res => setPatients(res)).catch(err => console.error(err));
      FrontendAPI.getDoctors().then(res => setDoctors(res)).catch(err => console.error(err));
      
      setFormData(prev => ({
        ...prev,
        date: new Date(new Date().getTime() - (new Date().getTimezoneOffset() * 60000)).toISOString().split('T')[0],
        time: ''
      }));
    }
  }, [isOpen]);

  useEffect(() => {
    if (formData.doctorId && formData.date) {
      FrontendAPI.getDoctorAvailability(formData.doctorId, formData.date)
        .then(slots => {
          setAvailableSlots(slots);
          setFormData(prev => ({ ...prev, time: '' }));
        })
        .catch(err => console.error(err));
    } else {
      setAvailableSlots([]);
    }
  }, [formData.doctorId, formData.date]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.patientId || !formData.date || !formData.time) {
      addToast('Please fill in all required fields.', 'error');
      return;
    }

    setLoading(true);
    try {
      const selectedPatient = patients.find(p => p.id === formData.patientId);
      const selectedDoctor = doctors.find(d => d.id === formData.doctorId);
      
      const submissionData = {
        ...formData,
        patientName: selectedPatient ? selectedPatient.name : 'Unknown Patient',
        doctorName: selectedDoctor ? selectedDoctor.name : 'Unknown Doctor',
        status: 'confirmed'
      };

      const result = await FrontendAPI.createAppointment(submissionData);
      addToast('Appointment created successfully!', 'success');
      if (onAppointmentCreated) {
        onAppointmentCreated(result.appointment || result);
      }
      onClose();
    } catch (error) {
      addToast('Failed to create appointment.', 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="New Appointment">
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

        <div>
          <label className="block text-sm font-bold text-slate-700 mb-1">Select Doctor *</label>
          <select 
            required
            className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none"
            value={formData.doctorId}
            onChange={(e) => setFormData({...formData, doctorId: e.target.value})}
          >
            <option value="">-- Select a Doctor --</option>
            {doctors.map(d => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">Date *</label>
            <input 
              type="date" 
              required
              className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none"
              value={formData.date}
              onChange={(e) => setFormData({...formData, date: e.target.value})}
            />
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 mb-1">Time *</label>
            <select 
              required
              disabled={!formData.doctorId || !formData.date}
              className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none bg-white disabled:bg-slate-100 disabled:text-slate-400"
              value={formData.time}
              onChange={(e) => setFormData({...formData, time: e.target.value})}
            >
              <option value="" disabled>Select time...</option>
              {availableSlots.length > 0 ? (
                availableSlots.map(slot => <option key={slot} value={slot}>{slot}</option>)
              ) : (
                <option value="" disabled>No available slots</option>
              )}
            </select>
          </div>
        </div>

        <div>
          <label className="block text-sm font-bold text-slate-700 mb-1">Appointment Type *</label>
          <select 
            required
            className="w-full px-4 py-2 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none"
            value={formData.type}
            onChange={(e) => setFormData({...formData, type: e.target.value})}
          >
            <option value="Routine Follow-up">Routine Follow-up</option>
            <option value="New Patient Visit">New Patient Visit</option>
            <option value="Consultation">Consultation</option>
            <option value="Telehealth">Telehealth</option>
            <option value="Urgent Care">Urgent Care</option>
          </select>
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
            {loading ? 'Creating...' : 'Book Appointment'}
          </button>
        </div>
      </form>
    </Modal>
  );
}
