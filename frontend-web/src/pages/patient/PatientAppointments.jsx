import { useState, useEffect, useCallback } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { Calendar as CalendarIcon, Clock, Plus, CheckCircle, XCircle, Lock } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { clinicDateKey, formatDoctorName } from '../../utils/clinicalFormatters';
import { collection, onSnapshot, query, where } from 'firebase/firestore';
import { db } from '../../lib/firebase';

export default function PatientAppointments() {
  const { addToast } = useToast();

  const { currentUser, userProfile } = useAuth();
  const patientIdsKey = JSON.stringify(userProfile?.patientIds || [currentUser?.uid]);
  const [appointments, setAppointments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [, setLoading] = useState(true);

  // Today in local timezone (YYYY-MM-DD) for past-date restriction
  const todayString = clinicDateKey();

  // Real-time Firestore sync with status change notifications
  const fetchAppointments = useCallback(async () => {
    setLoading(true);
    try {
      const data = await FrontendAPI.getAppointments();
      setAppointments(data);
    } catch (err) {
      console.error(err);
      addToast('Failed to load appointments', 'error');
    } finally {
      setLoading(false);
    }
  }, [addToast]);

  const fetchDoctors = useCallback(async () => {
    try {
      const data = await FrontendAPI.getDoctors();
      setDoctors(data);
    } catch (err) {
      console.error("Failed to load doctors", err);
    }
  }, []);
  useEffect(() => {
    if (!currentUser?.uid) return;

    fetchDoctors();

    const linkedIds = JSON.parse(patientIdsKey).filter(Boolean);
    // Keep Firestore dependency reads bounded; the API returns all linked IDs.
    if (linkedIds.length > 10) {
      fetchAppointments();
      return;
    }

    setLoading(true);
    let isInitialLoad = true;
    let prevAppointmentsMap = new Map();

    const q = query(
      collection(db, 'appointments'),
      where('patientId', 'in', linkedIds)
    );

    const unsubscribe = onSnapshot(q, (snapshot) => {
      const liveList = snapshot.docs.map(doc => ({
        id: doc.id,
        ...doc.data()
      }));

      // Sort by date descending
      liveList.sort((a, b) => new Date(b.date) - new Date(a.date));

      if (!isInitialLoad) {
        // Detect transitions and notify patient
        snapshot.docChanges().forEach((change) => {
          if (change.type === 'modified') {
            const updated = { id: change.doc.id, ...change.doc.data() };
            const oldStatus = prevAppointmentsMap.get(updated.id)?.status?.toLowerCase();
            const newStatus = updated.status?.toLowerCase();

            if (oldStatus && newStatus && oldStatus !== newStatus) {
              const docName = formatDoctorName(updated.doctor || updated.doctorName);
              if (newStatus === 'confirmed' || newStatus === 'approved') {
                addToast(`Your appointment with ${docName || 'the doctor'} has been confirmed!`, 'success');
              } else if (newStatus === 'cancelled') {
                addToast(`Your appointment with ${docName || 'the doctor'} was cancelled.`, 'info');
              } else if (newStatus === 'completed') {
                addToast(`Your consultation with ${docName || 'the doctor'} has been completed.`, 'info');
              }
            }
          }
        });
      }

      // Update map of previous states
      const newMap = new Map();
      liveList.forEach(apt => newMap.set(apt.id, apt));
      prevAppointmentsMap = newMap;
      isInitialLoad = false;

      setAppointments(liveList);
      setLoading(false);
    }, (err) => {
      console.error("Firestore onSnapshot error, falling back to API:", err);
      // Graceful fallback to REST API
      fetchAppointments();
    });

    return () => unsubscribe();
  }, [currentUser?.uid, patientIdsKey, fetchAppointments, fetchDoctors, addToast]);



  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isTermsOpen, setIsTermsOpen] = useState(false);
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [selectedClinic, setSelectedClinic] = useState('');
  const [formData, setFormData] = useState({
    doctorId: '',
    doctorName: '',
    doctorSpecialty: '',
    date: '',
    time: '',
    reason: ''
  });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [requestError, setRequestError] = useState('');
  const [rescheduleError, setRescheduleError] = useState('');
  const [availableSlots, setAvailableSlots] = useState([]);
  const [loadingSlots, setLoadingSlots] = useState(false);

  const clinics = [...new Set(doctors.flatMap(d => {
    if (d.affiliations && d.affiliations.length > 0) {
      return d.affiliations.map(a => a.name);
    }
    return [d.clinic || 'General Clinic'];
  }))];

  const filteredDoctors = selectedClinic ? doctors.filter(d => {
    if (d.affiliations && d.affiliations.length > 0) {
      return d.affiliations.some(a => a.name === selectedClinic);
    }
    return (d.clinic || 'General Clinic') === selectedClinic;
  }) : [];

  // Fetch dynamic doctor availability for Request Appointment modal
  useEffect(() => {
    let isMounted = true;
    if (formData.doctorId && formData.date) {
      setLoadingSlots(true);
      FrontendAPI.getDoctorAvailability(formData.doctorId, formData.date)
        .then(slots => {
          if (!isMounted) return;
          const validSlots = Array.isArray(slots) ? slots : [];
          setAvailableSlots(validSlots);
          // If current time is no longer available in newly fetched slots, reset it
          setFormData(prev => {
            if (prev.time && !validSlots.includes(prev.time)) {
              return { ...prev, time: '' };
            }
            return prev;
          });
        })
        .catch(err => {
          console.error("Failed to load doctor availability", err);
          if (isMounted) setAvailableSlots([]);
        })
        .finally(() => {
          if (isMounted) setLoadingSlots(false);
        });
    } else {
      setAvailableSlots([]);
      setLoadingSlots(false);
    }
    return () => { isMounted = false; };
  }, [formData.doctorId, formData.date]);

  const isFormValid = Boolean(
    selectedClinic &&
    formData.doctorId &&
    formData.date &&
    formData.time &&
    !loadingSlots && availableSlots.includes(formData.time) &&
    acceptedTerms
  );

  const handleCloseModal = () => {
    if (isSubmitting) return;
    setIsModalOpen(false);
    setRequestError('');
    setAcceptedTerms(false);
    setAvailableSlots([]);
  };

  const [rescheduleApt, setRescheduleApt] = useState(null);
  const [rescheduleData, setRescheduleData] = useState({ date: '', time: '' });
  const [rescheduleSlots, setRescheduleSlots] = useState([]);
  const [loadingRescheduleSlots, setLoadingRescheduleSlots] = useState(false);

  // Fetch dynamic doctor availability for Reschedule modal
  useEffect(() => {
    let isMounted = true;
    if (rescheduleApt?.doctorId && rescheduleData.date) {
      setLoadingRescheduleSlots(true);
      FrontendAPI.getDoctorAvailability(rescheduleApt.doctorId, rescheduleData.date)
        .then(slots => {
          if (!isMounted) return;
          const validSlots = Array.isArray(slots) ? slots : [];
          setRescheduleSlots(validSlots);
          setRescheduleData(prev => {
            if (prev.time && !validSlots.includes(prev.time)) {
              return { ...prev, time: '' };
            }
            return prev;
          });
        })
        .catch(err => {
          console.error("Failed to load reschedule availability", err);
          if (isMounted) setRescheduleSlots([]);
        })
        .finally(() => {
          if (isMounted) setLoadingRescheduleSlots(false);
        });
    } else {
      setRescheduleSlots([]);
      setLoadingRescheduleSlots(false);
    }
    return () => { isMounted = false; };
  }, [rescheduleApt?.doctorId, rescheduleData.date]);

  const getDaysUntilAppointment = (dateStr) => {
    try {
      const appointmentDate = new Date(dateStr);
      const today = new Date();
      appointmentDate.setHours(0,0,0,0);
      today.setHours(0,0,0,0);
      const diffTime = appointmentDate.getTime() - today.getTime();
      return Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    } catch {
      return 0;
    }
  };

  const handleRequestSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    setRequestError('');
    if (!isFormValid) {
      addToast('Please fill out all required fields and accept the terms & conditions.', 'error');
      return;
    }

    const newAppointment = {
      patientId: userProfile?.patientId || currentUser.uid,
      patientName: currentUser.displayName || currentUser.email.split('@')[0],
      patientEmail: currentUser.email,
      doctorId: formData.doctorId,
      doctor: formatDoctorName(formData.doctorName), // Used as doctorName in backend
      // Clinic and specialty filter doctor selection; they are not booking fields.
      date: formData.date,
      time: formData.time,
      type: 'Online',
      reason: formData.reason,
      status: 'pending'
    };

    try {
      setIsSubmitting(true);
      await FrontendAPI.createAppointment(newAppointment);
      setIsModalOpen(false);
      setSelectedClinic('');
      setFormData({ doctorId: '', doctorName: '', doctorSpecialty: '', date: '', time: '', reason: '' });
      setAvailableSlots([]);
      setAcceptedTerms(false);
      addToast('Appointment request submitted successfully!', 'success');
      fetchAppointments();
    } catch (err) {
      setRequestError(err.message || 'The appointment request could not be confirmed. Refresh your appointments before retrying.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCancel = async (apt) => {
    const appointmentDate = new Date(apt.date);
    const today = new Date();
    appointmentDate.setHours(0,0,0,0);
    today.setHours(0,0,0,0);

    const diffTime = appointmentDate.getTime() - today.getTime();
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));

    if (diffDays < 3) {
      addToast('Cancellations are only allowed up to 3 days before the appointment.', 'error');
      return;
    }

    try {
      await FrontendAPI.updateAppointment(apt.id, { status: 'cancelled', ...(apt.revision !== undefined ? { expectedRevision: apt.revision } : {}) });
      addToast('Appointment cancelled.', 'info');
      fetchAppointments();
    } catch (err) {
      addToast(err.message || 'Failed to cancel appointment.', 'error');
    }
  };

  const handleRescheduleClick = (apt) => {
    const appointmentDate = new Date(apt.date);
    const today = new Date();
    appointmentDate.setHours(0,0,0,0);
    today.setHours(0,0,0,0);

    const diffTime = appointmentDate.getTime() - today.getTime();
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));

    if (diffDays < 3) {
      addToast('Rescheduling is only allowed up to 3 days before the appointment.', 'error');
      return;
    }

    setRescheduleError('');
    setRescheduleApt(apt);
    let dateVal = '';
    try {
      const parsedDate = new Date(apt.date);
      if (!isNaN(parsedDate.getTime())) {
        dateVal = parsedDate.toISOString().split('T')[0];
      }
    } catch { /* Error handling must not interrupt dialog cleanup. */ }

    setRescheduleData({
      date: dateVal,
      time: apt.time || ''
    });
  };

  const handleRescheduleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;
    setRescheduleError('');
    if (!rescheduleData.date || !rescheduleData.time || loadingRescheduleSlots || !rescheduleSlots.includes(rescheduleData.time)) {
      addToast('Please fill out all fields.', 'error');
      return;
    }

    const formattedDate = rescheduleData.date;

    try {
      setIsSubmitting(true);
      await FrontendAPI.updateAppointment(rescheduleApt.id, {
        date: formattedDate,
        time: rescheduleData.time,
        ...(rescheduleApt.revision !== undefined ? { expectedRevision: rescheduleApt.revision } : {})
      });
      addToast('Reschedule request submitted successfully. Pending approval.', 'success');
      setRescheduleApt(null);
      fetchAppointments();
    } catch (err) {
      setRescheduleError(err.message || 'The reschedule could not be confirmed. Refresh your appointments before retrying.');
    } finally {
      setIsSubmitting(false);
    }
  };
  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">My Appointments</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Manage your upcoming visits and view past history.</p>
        </div>
        <button
          onClick={() => {
            setAcceptedTerms(false);
            setIsModalOpen(true);
          }}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-xl hover:bg-blue-700 transition-colors shadow-sm font-medium"
        >
          <Plus size={18} />
          Request New Appointment
        </button>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 overflow-hidden">
        <div className="p-6 border-b border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/50">
          <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Upcoming Appointments</h2>
        </div>
        <div className="divide-y divide-slate-100 dark:divide-slate-700">
          {appointments.length === 0 && (
            <div className="p-8 text-center text-slate-500 dark:text-slate-400">No upcoming appointments found.</div>
          )}
          {appointments.map((apt) => (
            <div key={apt.id} className="p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="flex items-start gap-4">
                <div className="w-12 h-12 rounded-xl bg-blue-50 dark:bg-blue-950/40 flex items-center justify-center text-blue-600 dark:text-blue-400 flex-shrink-0">
                  <CalendarIcon size={24} />
                </div>
                <div>
                  <h3 className="font-bold text-slate-800 dark:text-slate-100">{formatDoctorName(apt.doctor)}</h3>
                  <p className="text-sm text-slate-500 dark:text-slate-400">{apt.specialty}</p>
                  <div className="flex items-center gap-4 mt-2 text-sm font-medium text-slate-600 dark:text-slate-300">
                    <span className="flex items-center gap-1.5"><CalendarIcon size={14} className="text-slate-400 dark:text-slate-500 dark:text-slate-400" /> {new Date(apt.date).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })}</span>
                    <span className="flex items-center gap-1.5"><Clock size={14} className="text-slate-400 dark:text-slate-500 dark:text-slate-400" /> {apt.time}</span>
                  </div>
                </div>
              </div>
              <div className="flex flex-col items-end gap-3">
                <span className={`px-3 py-1 rounded-full text-xs font-bold flex items-center gap-1.5 ${
                  apt.status && (apt.status.toLowerCase() === 'confirmed' || apt.status.toLowerCase() === 'approved')
                    ? 'bg-green-100 text-green-700 dark:bg-green-950/40 dark:text-green-400'
                    : apt.status && apt.status.toLowerCase() === 'completed'
                    ? 'bg-blue-100 text-blue-700 dark:bg-blue-950/40 dark:text-blue-400'
                    : apt.status && apt.status.toLowerCase() === 'cancelled'
                    ? 'bg-slate-100 text-slate-700 dark:bg-slate-900/50 dark:text-slate-400'
                    : 'bg-yellow-100 text-yellow-700 dark:bg-yellow-950/40 dark:text-yellow-400'
                }`}>
                  {apt.status && (apt.status.toLowerCase() === 'confirmed' || apt.status.toLowerCase() === 'approved') && <CheckCircle size={14} />}
                  {apt.status && apt.status.toLowerCase() === 'completed' && <CheckCircle size={14} />}
                  {apt.status && apt.status.toLowerCase() === 'cancelled' && <XCircle size={14} />}
                  {apt.status && apt.status.toLowerCase() === 'pending' && <Clock size={14} />}
                  {apt.status || 'Pending'}
                </span>
                {apt.status && apt.status.toLowerCase() !== 'completed' && apt.status.toLowerCase() !== 'cancelled' && (
                  <div className="flex items-center gap-2">
                    {getDaysUntilAppointment(apt.date) >= 3 ? (
                      <>
                        <button onClick={() => handleRescheduleClick(apt)} className="px-3 py-1.5 text-sm font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors">Reschedule</button>
                        <button onClick={() => handleCancel(apt)} className="px-3 py-1.5 text-sm font-medium text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/20 rounded-lg transition-colors">Cancel</button>
                      </>
                    ) : (
                      <span className="text-xs text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/30 px-2.5 py-1 rounded-lg border border-amber-200/60 dark:border-amber-800/40 font-medium flex items-center gap-1.5" title="Cancellations and rescheduling are only permitted at least 3 days in advance per clinic policy.">
                        <Lock size={12} /> Modification locked (&lt; 3 days)
                      </span>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      <Modal isOpen={isModalOpen} onClose={handleCloseModal} title="Request New Appointment" width="max-w-lg">
        <form onSubmit={handleRequestSubmit} className="p-6 space-y-4">
          {requestError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200">{requestError}</p>}
          <div>
            <label htmlFor="request-clinic" className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">Select Clinic</label>
            <select
              id="request-clinic"
              value={selectedClinic}
              onChange={(e) => {
                setSelectedClinic(e.target.value);
                setFormData({...formData, doctorId: '', doctorName: '', time: ''});
              }}
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all"
              required
            >
              <option value="">Choose a clinic...</option>
              {clinics.map((clinic, idx) => (
                <option key={idx} value={clinic}>{clinic}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="request-doctor" className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">Select Doctor</label>
            <select
              id="request-doctor"
              value={formData.doctorId}
              onChange={(e) => {
                const selectedDoc = doctors.find(d => d.id === e.target.value);
                setFormData({
                  ...formData,
                  doctorId: e.target.value,
                  doctorName: selectedDoc ? formatDoctorName(selectedDoc.name) : '',
                  doctorSpecialty: selectedDoc?.specialty || 'General Practice',
                  time: ''
                });
              }}
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all"
              required
              disabled={!selectedClinic}
            >
              <option value="">Choose a doctor...</option>
              {filteredDoctors.map(doc => (
                <option key={doc.id} value={doc.id}>
                  {formatDoctorName(doc.name)} — {doc.specialty || 'General Practice'}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="request-date" className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">Preferred Date</label>
              <input
                id="request-date"
                type="date"
                min={todayString}
                value={formData.date}
                onChange={(e) => setFormData({...formData, date: e.target.value, time: ''})}
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all"
                required
              />
            </div>
            <div>
              <label htmlFor="request-time" className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">
                Preferred Time
                {loadingSlots && <span className="ml-2 text-xs font-normal text-blue-500 animate-pulse">Checking availability...</span>}
              </label>
              <select
                id="request-time"
                value={formData.time}
                onChange={(e) => setFormData({...formData, time: e.target.value})}
                disabled={!formData.doctorId || !formData.date || loadingSlots}
                className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all disabled:opacity-50 disabled:bg-slate-100 dark:disabled:bg-slate-850"
                required
              >
                {!formData.doctorId || !formData.date ? (
                  <option value="">Select doctor & date first...</option>
                ) : loadingSlots ? (
                  <option value="">Loading available slots...</option>
                ) : availableSlots.length === 0 ? (
                  <option value="">No slots available for this date</option>
                ) : (
                  <>
                    <option value="">Choose a time slot ({availableSlots.length} available)...</option>
                    {availableSlots.map((slot) => (
                      <option key={slot} value={slot}>{slot}</option>
                    ))}
                  </>
                )}
              </select>
            </div>
          </div>
          <div>
            <label htmlFor="request-reason" className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">Reason for Visit (Optional)</label>
            <textarea
              id="request-reason"
              value={formData.reason}
              onChange={(e) => setFormData({...formData, reason: e.target.value})}
              rows="3"
              maxLength={20000}
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all"
              placeholder="Briefly describe your symptoms or reason for visit..."
            ></textarea>
          </div>

          <div className="bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 p-4 rounded-xl space-y-3">
            <div className="flex justify-between items-center">
              <span className="font-bold text-slate-700 dark:text-slate-300 text-sm">Consultation Fee</span>
              <span className="font-bold text-blue-600 dark:text-blue-400">₱500.00</span>
            </div>
            <div className="pt-3 border-t border-slate-200 dark:border-slate-700">
              <label className="flex items-start gap-3 cursor-pointer group">
                <input
                  type="checkbox"
                  checked={acceptedTerms}
                  onChange={(e) => setAcceptedTerms(e.target.checked)}
                  required
                  className="mt-0.5 w-4 h-4 text-blue-600 rounded border-slate-300 focus:ring-blue-500 dark:bg-slate-900 dark:border-slate-600 cursor-pointer"
                />
                <span className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed group-hover:text-slate-800 dark:group-hover:text-slate-300 transition-colors">
                  I accept the <button type="button" onClick={(e) => { e.preventDefault(); setIsTermsOpen(true); }} className="font-semibold text-blue-600 dark:text-blue-400 hover:underline outline-none">Terms & Conditions</button>.
                </span>
              </label>
            </div>
          </div>

          <div className="pt-4 flex justify-end gap-3">
            <button type="button" onClick={handleCloseModal} className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors">
              Cancel
            </button>
            <button
              type="submit"
              disabled={!isFormValid || isSubmitting}
              className={`px-4 py-2 font-bold rounded-lg transition-all flex items-center justify-center gap-2 ${
                !isFormValid || isSubmitting
                  ? 'bg-slate-200 dark:bg-slate-700 text-slate-400 dark:text-slate-500 cursor-not-allowed opacity-60 shadow-none'
                  : 'bg-blue-600 hover:bg-blue-700 text-white shadow-sm hover:shadow active:scale-[0.98]'
              }`}
              title={!isFormValid ? "Please complete all required fields and accept terms to proceed" : ""}
            >
              {isSubmitting ? 'Requesting...' : 'Request Appointment'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Reschedule Modal */}
      <Modal isOpen={rescheduleApt !== null} onClose={() => { if (!isSubmitting) setRescheduleApt(null); }} title="Reschedule Appointment" width="max-w-md">
        <form onSubmit={handleRescheduleSubmit} className="p-6 space-y-4">
          {rescheduleError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200">{rescheduleError}</p>}
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Rescheduling appointment with <strong className="text-slate-800 dark:text-slate-200">{formatDoctorName(rescheduleApt?.doctor)}</strong>.
          </p>
          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">New Date</label>
            <input
              type="date"
              min={todayString}
              value={rescheduleData.date}
              onChange={(e) => setRescheduleData({...rescheduleData, date: e.target.value, time: ''})}
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">
              New Time
              {loadingRescheduleSlots && <span className="ml-2 text-xs font-normal text-blue-500 animate-pulse">Checking availability...</span>}
            </label>
            <select
              value={rescheduleData.time}
              onChange={(e) => setRescheduleData({...rescheduleData, time: e.target.value})}
              disabled={!rescheduleData.date || loadingRescheduleSlots}
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all disabled:opacity-50 disabled:bg-slate-100 dark:disabled:bg-slate-850"
              required
            >
              {!rescheduleData.date ? (
                <option value="">Select date first...</option>
              ) : loadingRescheduleSlots ? (
                <option value="">Loading available slots...</option>
              ) : rescheduleSlots.length === 0 ? (
                <option value="">No available slots for this date</option>
              ) : (
                <>
                  <option value="">Choose a time slot ({rescheduleSlots.length} available)...</option>
                  {rescheduleSlots.map((slot) => (
                    <option key={slot} value={slot}>{slot}</option>
                  ))}
                </>
              )}
            </select>
          </div>

          <div className="pt-4 flex justify-end gap-3">
            <button type="button" disabled={isSubmitting} onClick={() => setRescheduleApt(null)} className="px-4 py-2 font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors">
              Cancel
            </button>
            <button
              type="submit"
              disabled={!rescheduleData.date || !rescheduleData.time || loadingRescheduleSlots || !rescheduleSlots.includes(rescheduleData.time) || isSubmitting}
              className="px-4 py-2 font-bold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isSubmitting ? 'Submitting...' : 'Submit Request'}
            </button>
          </div>
        </form>
      </Modal>

      <Modal isOpen={isTermsOpen} onClose={() => setIsTermsOpen(false)} title="Terms & Conditions" width="max-w-md">
        <div className="p-6 text-slate-700 dark:text-slate-300 space-y-4 text-sm">
          <p>By proceeding with this appointment, you agree to the following clinic policies:</p>
          <ul className="list-disc pl-5 space-y-3 font-medium">
            <li><strong>No Show, No Refund:</strong> If you miss your scheduled appointment without prior cancellation, your payment will be completely forfeited.</li>
            <li><strong>Cancellation Policy:</strong> Cancellations are only allowed up to <strong>3 days before</strong> your appointment time.</li>
            <li><strong>Refund Policy:</strong> In the event of an allowed cancellation, you will receive a <strong>50% refund</strong> of your payment. The remaining half covers administrative booking fees.</li>
          </ul>
          <div className="pt-4 mt-6 border-t border-slate-100 dark:border-slate-700/60 flex justify-end">
            <button type="button" onClick={() => setIsTermsOpen(false)} className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-bold transition-colors">
              I Understand
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
