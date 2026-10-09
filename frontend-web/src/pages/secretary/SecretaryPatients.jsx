import { useState, useEffect, useCallback } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import { Users, Search, UserPlus, Mail, Phone, Calendar as CalendarIcon, Edit, ChevronRight } from 'lucide-react';
import Modal from '../../components/ui/Modal';
import { FrontendAPI } from '../../services/api';

export default function SecretaryPatients() {
  const { addToast } = useToast();

  const [patients, setPatients] = useState([]);
  const [, setLoading] = useState(true);

  const fetchPatients = useCallback(async () => {
    setLoading(true);
    try {
      const data = await FrontendAPI.getPatients();
      setPatients(data);
    } catch (err) {
      console.error(err);
      addToast('Failed to load patients', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);
  useEffect(() => {
    fetchPatients();
  }, [fetchPatients]);


  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleRegister = async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    
    // Calculate age
    const birthDate = new Date(formData.get('dob'));
    const age = new Date().getFullYear() - birthDate.getFullYear();

    const newPatient = {
      name: `${formData.get('firstName')} ${formData.get('lastName')}`,
      dob: formData.get('dob'),
      age: isNaN(age) ? 0 : age,
      contactNumber: formData.get('phone'),
      email: formData.get('email'),
      status: 'Active'
    };
    
    try {
      setIsSubmitting(true);
      await FrontendAPI.createPatient(newPatient);
      addToast(`Patient ${newPatient.name} registered successfully.`, 'success');
      setIsModalOpen(false);
      fetchPatients();
    } catch {
      addToast('Failed to register patient.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleEdit = async (e) => {
    e.preventDefault();
    const formData = new FormData(e.target);
    
    // Calculate age if dob is provided
    const dobValue = formData.get('dob');
    let age = selectedPatient.age;
    if (dobValue) {
      const birthDate = new Date(dobValue);
      age = new Date().getFullYear() - birthDate.getFullYear();
      age = isNaN(age) ? 0 : age;
    }

    const updatedData = {
      name: formData.get('name'),
      dob: dobValue || selectedPatient.dob,
      age: age,
      contactNumber: formData.get('phone'),
      email: formData.get('email'),
      status: formData.get('status')
    };

    try {
      setIsSubmitting(true);
      await FrontendAPI.updatePatient(selectedPatient.id, updatedData);
      setIsEditModalOpen(false);
      addToast(`Patient ${selectedPatient.name} updated successfully.`, 'success');
      fetchPatients();
    } catch {
      addToast('Failed to update patient.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const openEditModal = (patient) => {
    setSelectedPatient(patient);
    setIsEditModalOpen(true);
  };

  const handleViewDetails = (patient) => {
    addToast(`Loading full medical record for ${patient.name}...`, 'info');
  };

  const filteredPatients = patients.filter(p => 
    p.name.toLowerCase().includes(searchQuery.toLowerCase()) || 
    p.id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Patient Management</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Register new patients, update records, and manage profiles.</p>
        </div>
        <button 
          onClick={() => setIsModalOpen(true)}
          className="flex items-center gap-2 px-4 py-2 bg-teal-600 text-white rounded-xl hover:bg-teal-700 transition-colors shadow-sm font-medium"
        >
          <UserPlus size={18} />
          Register Patient
        </button>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 overflow-hidden">
        <div className="p-6 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50 dark:bg-slate-800/50 flex items-center justify-between">
          <div className="flex items-center gap-2 text-lg font-bold text-slate-800 dark:text-slate-100">
            <Users className="text-teal-600" size={20} />
            Patient Directory
          </div>
          <div className="relative w-72">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
            <input 
              type="text" 
              placeholder="Search by name or ID..." 
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-600/10 text-sm" 
            />
          </div>
        </div>

        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="bg-white dark:bg-slate-800 border-b border-slate-100 dark:border-slate-700/60 text-xs text-slate-400 uppercase tracking-wider">
              <th className="p-4 font-bold">Patient</th>
              <th className="p-4 font-bold">Contact Info</th>
              <th className="p-4 font-bold">Date of Birth</th>
              <th className="p-4 font-bold">Last Visit</th>
              <th className="p-4 font-bold">Status</th>
              <th className="p-4 font-bold text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filteredPatients.length === 0 ? (
              <tr>
                <td colSpan="6" className="p-8 text-center text-slate-500 dark:text-slate-400">No patients found.</td>
              </tr>
            ) : filteredPatients.map((patient) => (
              <tr key={patient.id} className="hover:bg-slate-50 dark:bg-slate-800/50 transition-colors group cursor-pointer" onClick={() => handleViewDetails(patient)}>
                <td className="p-4">
                  <div className="flex flex-col">
                    <span className="font-bold text-slate-800 dark:text-slate-100">{patient.name}</span>
                    <span className="text-xs text-slate-500 dark:text-slate-400">ID: {patient.id}</span>
                  </div>
                </td>
                <td className="p-4">
                  <div className="flex flex-col gap-1">
                    <span className="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300"><Mail size={12} className="text-slate-400" /> {patient.email || 'N/A'}</span>
                    <span className="flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300"><Phone size={12} className="text-slate-400" /> {patient.contactNumber || patient.phone || 'N/A'}</span>
                  </div>
                </td>
                <td className="p-4">
                  <span className="text-sm text-slate-600 dark:text-slate-300 flex items-center gap-1.5"><CalendarIcon size={14} className="text-slate-400"/> {patient.dob || 'Unknown'}</span>
                </td>
                <td className="p-4 text-sm text-slate-600 dark:text-slate-300">{patient.lastVisit || 'New'}</td>
                <td className="p-4">
                  <span className={`inline-flex px-2 py-1 rounded-md text-xs font-bold ${
                    patient.status === 'Active' ? 'bg-green-100 text-green-700' : 'bg-slate-100 text-slate-600 dark:text-slate-300'
                  }`}>
                    {patient.status}
                  </span>
                </td>
                <td className="p-4 text-right">
                  <button 
                    onClick={(e) => { e.stopPropagation(); openEditModal(patient); }} 
                    className="p-2 text-slate-400 hover:text-teal-600 hover:bg-teal-50 rounded-lg transition-colors"
                    title="Edit Patient"
                  >
                    <Edit size={16} />
                  </button>
                  <button 
                    onClick={(e) => { e.stopPropagation(); handleViewDetails(patient); }} 
                    className="p-2 text-slate-400 hover:text-teal-600 hover:bg-teal-50 rounded-lg transition-colors ml-1"
                    title="View Profile"
                  >
                    <ChevronRight size={16} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} title="Register New Patient" width="max-w-xl">
        <form onSubmit={handleRegister} className="p-6 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">First Name</label>
              <input type="text" name="firstName" required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Last Name</label>
              <input type="text" name="lastName" required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Date of Birth</label>
              <input type="date" name="dob" required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Phone Number</label>
              <input type="tel" name="phone" required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Email Address</label>
            <input type="email" name="email" required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
          </div>
          <div className="pt-4 flex justify-end gap-3">
            <button type="button" onClick={() => setIsModalOpen(false)} className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 rounded-lg transition-colors">
              Cancel
            </button>
            <button type="submit" disabled={isSubmitting} className="px-4 py-2 font-bold text-white bg-teal-600 hover:bg-teal-700 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed">
              {isSubmitting ? 'Registering...' : 'Register Patient'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={isEditModalOpen} onClose={() => setIsEditModalOpen(false)} title="Edit Patient Information" width="max-w-xl">
        {selectedPatient && (
          <form onSubmit={handleEdit} className="p-6 space-y-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Full Name</label>
              <input type="text" name="name" defaultValue={selectedPatient.name} required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Date of Birth</label>
                <input type="date" name="dob" defaultValue={selectedPatient.dob} required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
              </div>
              <div>
                <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Phone Number</label>
                <input type="tel" name="phone" defaultValue={selectedPatient.contactNumber || selectedPatient.phone} required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
              </div>
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Email Address</label>
              <input type="email" name="email" defaultValue={selectedPatient.email} required className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Status</label>
              <select name="status" defaultValue={selectedPatient.status} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20">
                <option value="Active">Active</option>
                <option value="Inactive">Inactive</option>
              </select>
            </div>
            <div className="pt-4 flex justify-end gap-3">
              <button type="button" onClick={() => setIsEditModalOpen(false)} className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 rounded-lg transition-colors">
                Cancel
              </button>
              <button type="submit" disabled={isSubmitting} className="px-4 py-2 font-bold text-white bg-teal-600 hover:bg-teal-700 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed">
                {isSubmitting ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
