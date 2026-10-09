import { useState, useEffect } from 'react';
import Modal from '../ui/Modal';
import { useToast } from '../ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import { X, Plus } from 'lucide-react';
import { updateProfile as updateFirebaseAuthProfile } from 'firebase/auth';
import { auth } from '../../lib/firebase';
import { FrontendAPI } from '../../services/api';

export default function PatientProfileModal({ isOpen, onClose, userProfile, currentUser }) {
  const { addToast } = useToast();
  const { setUserProfile } = useAuth();
  const [activeTab, setActiveTab] = useState('PERSONAL');
  const [formData, setFormData] = useState({});
  const [chronicDiseases, setChronicDiseases] = useState([]);
  const [diseaseInput, setDiseaseInput] = useState('');

  useEffect(() => {
    if (userProfile || currentUser) {
      // Parse name if we only have full name
      const nameParts = (userProfile?.name || currentUser?.displayName || '').split(' ');
      const fName = userProfile?.firstName || nameParts[0] || '';
      const lName = userProfile?.lastName || (nameParts.length > 1 ? nameParts[nameParts.length - 1] : '');
      const mName = userProfile?.middleName || (nameParts.length > 2 ? nameParts.slice(1, -1).join(' ') : '');

      setFormData({
        firstName: fName,
        middleName: mName,
        lastName: lName,
        suffixName: userProfile?.suffixName || '',
        birthdate: userProfile?.dob || userProfile?.birthdate || '',
        civilStatus: userProfile?.civilStatus || '',
        gender: userProfile?.gender?.toLowerCase() || 'unknown',
        mobileNumber: userProfile?.contactNumber ?? userProfile?.mobileNumber ?? userProfile?.phone ?? '',
        email: currentUser?.email || '',
        bloodType: userProfile?.bloodType || '',
        allergies: (userProfile?.allergies && Array.isArray(userProfile.allergies)) ? userProfile.allergies.join(', ') : (userProfile?.allergies || ''),
        occupation: userProfile?.occupation || '',
        guardianName: userProfile?.guardianName || '',
        isPregnant: userProfile?.isPregnant === true ? 'Yes' : userProfile?.isPregnant === false ? 'No' : 'Unknown'
      });

      let diseases = userProfile?.chronicConditions ?? userProfile?.chronicDiseases ?? [];
      if (typeof diseases === 'string') {
        diseases = diseases.split(',').map(d => d.trim()).filter(Boolean);
      }
      setChronicDiseases(diseases);
    }
  }, [userProfile, currentUser]);

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleAddDisease = (e) => {
    e.preventDefault();
    if (diseaseInput.trim() && !chronicDiseases.includes(diseaseInput.trim())) {
      setChronicDiseases([...chronicDiseases, diseaseInput.trim()]);
      setDiseaseInput('');
    }
  };

  const handleRemoveDisease = (diseaseToRemove) => {
    setChronicDiseases(chronicDiseases.filter(d => d !== diseaseToRemove));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const updatedProfile = {
      ...formData,
      isPregnant: formData.isPregnant === 'Yes' ? true : formData.isPregnant === 'No' ? false : null,
      name: `${formData.firstName} ${formData.middleName ? formData.middleName + ' ' : ''}${formData.lastName}`.trim(),
      chronicDiseases: chronicDiseases
    };

    try {
      const res = await FrontendAPI.updateProfile(updatedProfile);

      // Update Firebase Auth displayName
      if (auth.currentUser) {
        await updateFirebaseAuthProfile(auth.currentUser, {
          displayName: updatedProfile.name
        });
      }

      if (res && res.profile) {
        setUserProfile(res.profile);
      }

      addToast('Profile updated successfully', 'success');
      onClose();
    } catch (err) {
      console.error(err);
      addToast('Failed to update profile', 'error');
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Edit Patient Profile" width="max-w-2xl">
      <div className="flex border-b border-slate-200 dark:border-slate-700">
        {['PERSONAL', 'CONTACT', 'OTHERS'].map(tab => (
          <button
            key={tab}
            type="button"
            className={`flex-1 py-4 text-sm font-bold text-center transition-colors ${
              activeTab === tab
                ? 'border-b-2 border-primary text-primary'
                : 'text-slate-500 hover:text-slate-700 dark:hover:text-slate-300'
            }`}
            onClick={() => setActiveTab(tab)}
          >
            {tab}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="p-6 max-h-[70vh] overflow-y-auto">
        {activeTab === 'PERSONAL' && (
          <div className="space-y-4 animate-in fade-in duration-300">
            <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 text-center mb-6">Personal Information</h3>
            <div className="grid grid-cols-1 gap-4">
              <div>
                <label htmlFor="profile-firstName" className="block text-xs text-slate-500 mb-1">First Name</label>
                <input type="text" name="firstName" id="profile-firstName" value={formData.firstName || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-middleName" className="block text-xs text-slate-500 mb-1">Middle Name</label>
                <input type="text" name="middleName" id="profile-middleName" value={formData.middleName || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-lastName" className="block text-xs text-slate-500 mb-1">Last Name</label>
                <input type="text" name="lastName" id="profile-lastName" value={formData.lastName || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-suffixName" className="block text-xs text-slate-500 mb-1">Suffix Name (optional)</label>
                <input type="text" name="suffixName" id="profile-suffixName" value={formData.suffixName || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-birthdate" className="block text-xs text-slate-500 mb-1">Select Birthdate</label>
                <input type="date" name="birthdate" id="profile-birthdate" value={formData.birthdate || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-civilStatus" className="block text-xs text-slate-500 mb-1">Civil Status</label>
                <select name="civilStatus" id="profile-civilStatus" value={formData.civilStatus || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100">
                  <option value="">Not recorded</option>
                  <option value="Single">Single</option>
                  <option value="Married">Married</option>
                  <option value="Widowed">Widowed</option>
                  <option value="Divorced">Divorced</option>
                </select>
              </div>
              <div className="flex flex-wrap items-center gap-6 mt-2">
                <span className="text-sm text-slate-700 dark:text-slate-200">Gender:</span>
                <label><input type="radio" name="gender" value="unknown" checked={formData.gender === 'unknown'} onChange={handleChange} /> Not recorded</label>
                <label><input type="radio" name="gender" value="other" checked={formData.gender === 'other'} onChange={handleChange} /> Other</label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" name="gender" value="male" checked={formData.gender === 'male'} onChange={handleChange} className="w-4 h-4 text-primary accent-primary" />
                  <span className="text-sm text-slate-700 dark:text-slate-200">Male</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" name="gender" value="female" checked={formData.gender === 'female'} onChange={handleChange} className="w-4 h-4 text-primary accent-primary" />
                  <span className="text-sm text-slate-700 dark:text-slate-200">Female</span>
                </label>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'CONTACT' && (
          <div className="space-y-4 animate-in fade-in duration-300">
            <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 text-center mb-6">Contact Information</h3>
            <p className="text-sm text-slate-500 dark:text-slate-400 mb-4 text-center">The following information will ONLY be used for the sole purpose of contacting the patient and will not be disclosed to any other party.</p>
            <div className="grid grid-cols-1 gap-4">
              <div>
                <label htmlFor="profile-mobileNumber" className="block text-xs text-slate-500 mb-1">Mobile Number</label>
                <input type="tel" name="mobileNumber" id="profile-mobileNumber" value={formData.mobileNumber || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-email" className="block text-xs text-slate-500 mb-1">Email Address</label>
                <input type="email" name="email" id="profile-email" value={formData.email || ''} readOnly className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none bg-slate-50 dark:bg-slate-900 text-slate-500 cursor-not-allowed" />
              </div>
            </div>
          </div>
        )}

        {activeTab === 'OTHERS' && (
          <div className="space-y-4 animate-in fade-in duration-300">
            <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 text-center mb-6">Other Information</h3>
            <p className="text-sm text-slate-500 dark:text-slate-400 mb-4 text-center">The following fields are optional and not required to finish setting up the patient's record.</p>
            <div className="grid grid-cols-1 gap-4">
              <div>
                <label htmlFor="profile-bloodType" className="block text-xs text-slate-500 mb-1">Blood Type</label>
                <select name="bloodType" id="profile-bloodType" value={formData.bloodType || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100">
                  <option value="">Select Blood Type</option>
                  <option value="A+">A+</option>
                  <option value="A-">A-</option>
                  <option value="B+">B+</option>
                  <option value="B-">B-</option>
                  <option value="AB+">AB+</option>
                  <option value="AB-">AB-</option>
                  <option value="O+">O+</option>
                  <option value="O-">O-</option>
                </select>
              </div>
              <div>
                <label htmlFor="profile-allergies" className="block text-xs text-slate-500 mb-1">Allergies (comma separated)</label>
                <input type="text" name="allergies" id="profile-allergies" value={formData.allergies || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-disease" className="block text-xs text-slate-500 mb-1">Chronic Disease</label>
                <div className="flex items-center gap-2 mb-2">
                  <input
                    type="text"
                    id="profile-disease" value={diseaseInput}
                    onChange={(e) => setDiseaseInput(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleAddDisease(e)}
                    placeholder="Type and press Enter to add"
                    className="flex-1 px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100"
                  />
                  <button type="button" aria-label="Add chronic condition" onClick={handleAddDisease} className="p-2 bg-primary/10 text-primary rounded-lg hover:bg-primary/20">
                    <Plus size={20} />
                  </button>
                </div>
                <div className="flex flex-wrap gap-2">
                  {chronicDiseases.map((d, i) => (
                    <span key={i} className="flex items-center gap-1 px-3 py-1 bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-full text-sm font-medium">
                      {d}
                      <button type="button" aria-label={`Remove ${d}`} onClick={() => handleRemoveDisease(d)} className="text-slate-400 hover:text-danger ml-1">
                        <X size={14} />
                      </button>
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <label htmlFor="profile-occupation" className="block text-xs text-slate-500 mb-1">Occupation</label>
                <input type="text" name="occupation" id="profile-occupation" value={formData.occupation || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
              </div>
              <div>
                <label htmlFor="profile-guardianName" className="block text-xs text-slate-500 mb-1">Parent / Guardian's Name</label>
                <input type="text" name="guardianName" id="profile-guardianName" value={formData.guardianName || ''} onChange={handleChange} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100" />
                <p className="text-xs text-slate-400 mt-1 italic text-right">if pediatric, geriatric, PWD</p>
              </div>
              <div className="flex flex-wrap items-center gap-6 mt-2 border-t border-slate-100 dark:border-slate-700 pt-4">
                <span className="text-sm text-slate-700 dark:text-slate-200">Is patient pregnant?</span>
                <label><input type="radio" name="isPregnant" value="Unknown" checked={formData.isPregnant === 'Unknown'} onChange={handleChange} /> Not recorded</label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" name="isPregnant" value="Yes" checked={formData.isPregnant === 'Yes'} onChange={handleChange} className="w-4 h-4 text-primary accent-primary" />
                  <span className="text-sm text-slate-700 dark:text-slate-200">Yes</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="radio" name="isPregnant" value="No" checked={formData.isPregnant === 'No'} onChange={handleChange} className="w-4 h-4 text-primary accent-primary" />
                  <span className="text-sm text-slate-700 dark:text-slate-200">No</span>
                </label>
              </div>
            </div>
          </div>
        )}

        <div className="mt-8">
          <button type="submit" className="w-full py-3 bg-[#4c9a2a] text-white font-bold rounded-xl hover:bg-[#3d7a22] transition-colors">
            SAVE CHANGES
          </button>
        </div>
      </form>
    </Modal>
  );
}
