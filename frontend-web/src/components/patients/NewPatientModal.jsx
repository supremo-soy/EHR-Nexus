import React, { useState } from 'react';
import Modal from '../ui/Modal';
import { User, Phone, MapPin, Shield, CheckCircle2 } from 'lucide-react';
import { useToast } from '../ui/ToastProvider';
import { FrontendAPI } from '../../services/api';

export default function NewPatientModal({ isOpen, onClose, onPatientCreated }) {
  const { addToast } = useToast();
  const [formData, setFormData] = useState({
    firstName: '', middleName: '', lastName: '', dob: '', gender: '', phone: '', email: '', address: '', provider: '', policy: ''
  });
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleChange = (e) => setFormData(prev => ({ ...prev, [e.target.name]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      // Calculate age from dob
      const birthDate = new Date(formData.dob);
      const age = new Date().getFullYear() - birthDate.getFullYear();
      
      const payload = {
        f_name: formData.firstName,
        m_name: formData.middleName,
        l_name: formData.lastName,
        age: isNaN(age) ? 0 : age,
        gender: formData.gender,
        contactNumber: formData.phone,
        email: formData.email,
        address: formData.address,
        insuranceProvider: formData.provider,
        policyNumber: formData.policy,
        status: 'Active'
      };
      
      const result = await FrontendAPI.createPatient(payload);
      addToast('New patient registered successfully.', 'success');
      if (onPatientCreated) {
        onPatientCreated(result?.patient || { ...payload, id: `PAT-${Date.now()}` });
      } else {
        window.location.reload();
      }
      onClose();
    } catch (error) {
      addToast('Failed to register patient.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Register New Patient" width="max-w-3xl">
      <form onSubmit={handleSubmit} className="p-6 space-y-8">
        
        {/* Basic Info */}
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 border-b border-slate-100 pb-2">
            <User className="text-primary" size={16} /> Personal Information
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">First Name *</label>
              <input required name="firstName" value={formData.firstName} onChange={handleChange} type="text" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="John" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Middle Name</label>
              <input name="middleName" value={formData.middleName} onChange={handleChange} type="text" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="O." />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Last Name *</label>
              <input required name="lastName" value={formData.lastName} onChange={handleChange} type="text" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="Doe" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Date of Birth *</label>
              <input required name="dob" value={formData.dob} onChange={handleChange} type="date" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Gender *</label>
              <select required name="gender" value={formData.gender} onChange={handleChange} className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none">
                <option value="">Select gender</option>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
        </div>

        {/* Contact Info */}
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 border-b border-slate-100 pb-2">
            <Phone className="text-primary" size={16} /> Contact Details
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Phone Number *</label>
              <input required name="phone" value={formData.phone} onChange={handleChange} type="tel" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="(555) 000-0000" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Email Address</label>
              <input name="email" value={formData.email} onChange={handleChange} type="email" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="john.doe@example.com" />
            </div>
            <div className="md:col-span-2">
              <label className="block text-sm font-medium text-slate-700 mb-1">Home Address</label>
              <div className="relative">
                <MapPin className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
                <input name="address" value={formData.address} onChange={handleChange} type="text" className="w-full pl-9 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="123 Main St, City, State, ZIP" />
              </div>
            </div>
          </div>
        </div>

        {/* Insurance */}
        <div className="space-y-4">
          <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider flex items-center gap-2 border-b border-slate-100 pb-2">
            <Shield className="text-primary" size={16} /> Insurance Information
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Provider</label>
              <input name="provider" value={formData.provider} onChange={handleChange} type="text" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="e.g. BlueCross" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1">Policy Number</label>
              <input name="policy" value={formData.policy} onChange={handleChange} type="text" className="w-full px-4 py-2 bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-primary/20 outline-none" placeholder="Policy ID" />
            </div>
          </div>
        </div>

        {/* Footer actions */}
        <div className="pt-6 border-t border-slate-100 flex justify-end gap-3">
          <button 
            type="button" 
            onClick={onClose}
            disabled={isSubmitting}
            className="px-6 py-2.5 rounded-xl font-bold text-slate-600 hover:bg-slate-100 transition-colors disabled:opacity-50"
          >
            Cancel
          </button>
          <button 
            type="submit" 
            disabled={isSubmitting}
            className="flex items-center gap-2 px-6 py-2.5 rounded-xl font-bold bg-primary text-white hover:bg-primary/90 shadow-md shadow-primary/20 transition-all disabled:opacity-50"
          >
            <CheckCircle2 size={18} />
            {isSubmitting ? 'Registering...' : 'Register Patient'}
          </button>
        </div>

      </form>
    </Modal>
  );
}
