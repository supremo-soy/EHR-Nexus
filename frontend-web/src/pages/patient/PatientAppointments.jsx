import {reportClientFailure} from '../../services/clientDiagnostics';
import { useState, useEffect, useCallback, useRef } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import PatientAppointmentList from '../../components/appointments/PatientAppointmentList';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import RequestAppointmentModal from '../../components/appointments/RequestAppointmentModal';
import PaymentOperationModal from '../../components/appointments/PaymentOperationModal';
import AppointmentCheckoutModal from '../../components/appointments/AppointmentCheckoutModal';
import { appointmentTime, clinicToday, displayAppointmentDate } from '../../utils/appointmentPresentation';
import { patientAppointment, withinChangeWindow, noticeDays, unpaidRequest } from '../../utils/patientAppointments';
import { isIdle, RESUMED } from '../../utils/userActivity';
import { readView } from '../../utils/viewCache';

export default function PatientAppointments() {
  const { currentUser } = useAuth();
  return <Appointments key={currentUser?.uid} />;
}
function Appointments() {
  const { addToast } = useToast();

  const { currentUser, userProfile } = useAuth();
  // The last list shown opens at once and refreshes in the background (utils/viewCache).
  const [appointments, setAppointments] = useState(() => { const saved = readView('getAppointments', currentUser?.uid); return Array.isArray(saved) ? saved.filter(row => row && typeof row === 'object') : []; });
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [doctorError, setDoctorError] = useState(false);
  const [cancelApt, setCancelApt] = useState(null);
  const [operation,setOperation] = useState(null);
  const [payApt, setPayApt] = useState(null);
  const alive = useRef(true);
  const reads = useRef(0);
  const mutation = useRef(false);
  const previousAppointments=useRef(null);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  // Today in local timezone (YYYY-MM-DD) for past-date restriction
  const todayString = clinicToday();

  // Session-authorized API reads; direct Firestore access is disabled.
  const fetchAppointments = useCallback(async () => {
    const version = ++reads.current;
    setLoading(true);
    setLoadError('');
    try {
      const data = await FrontendAPI.getAppointments();
      if (!Array.isArray(data)) throw new Error('Invalid appointment response');
      if (alive.current && version === reads.current) {
        const rows=data.filter(row=>row&&typeof row==='object');
        if(previousAppointments.current)for(const row of rows){
          const old=previousAppointments.current.get(row.id);
          if(old&&old!==row.status&&['confirmed','cancelled','completed'].includes(row.status))addToast(`Your appointment is now ${row.status}.`,row.status==='confirmed'?'success':'info');
        }
        previousAppointments.current=new Map(rows.map(row=>[row.id,row.status]));setAppointments(rows);
        if (new URLSearchParams(window.location.search).get('checkout') === 'returned') {
          try {
            const id = sessionStorage.getItem('appointmentCheckoutReturn');
            sessionStorage.removeItem('appointmentCheckoutReturn');
            const returned = rows.find(row => row.id === id);
            if (returned) setPayApt(returned);
          } catch { /* The payment dialog can also be opened from the list. */ }
        }
      }
    } catch {
      if (alive.current && version === reads.current) setLoadError('Your appointments could not be loaded. Please try again.');
    } finally {
      if (alive.current && version === reads.current) setLoading(false);
    }
  }, [addToast]);

  const fetchDoctors = useCallback(async () => {
    setDoctorError(false);
    try {
      const data = await FrontendAPI.getDoctors();
      if (!Array.isArray(data)) throw new Error('Invalid doctor response');
      if (alive.current) setDoctors(data.filter(row => row && typeof row === 'object'));
    } catch {
      if (alive.current) setDoctorError(true);
    }
  }, []);
  useEffect(() => {
    if (!currentUser?.uid) return;
    let current=true;
    queueMicrotask(()=>{if(current){fetchDoctors();fetchAppointments();}});
    let last=Date.now();
    const refresh=()=>{if(document.visibilityState==='visible'&&!isIdle()&&Date.now()-last>=60000){last=Date.now();fetchAppointments();}};
    const timer=setInterval(refresh,120000); // Firestore read quota
    window.addEventListener('focus',refresh);window.addEventListener(RESUMED,refresh);
    return()=>{current=false;clearInterval(timer);window.removeEventListener('focus',refresh);window.removeEventListener(RESUMED,refresh);++reads.current;};
  }, [currentUser?.uid, fetchAppointments, fetchDoctors]);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [rescheduleError, setRescheduleError] = useState('');

  const [rescheduleApt, setRescheduleApt] = useState(null);
  const [rescheduleData, setRescheduleData] = useState({ date: '', time: '' });
  const [rescheduleSlots, setRescheduleSlots] = useState([]);
  const [loadingRescheduleSlots, setLoadingRescheduleSlots] = useState(false);
  const [availabilityError, setAvailabilityError] = useState('');
  const [availabilityRetry, setAvailabilityRetry] = useState(0);

  // Fetch dynamic doctor availability for Reschedule modal
  useEffect(() => {
    let isMounted = true;
    setAvailabilityError('');
    setRescheduleSlots([]);
    if (rescheduleApt?.doctorId && rescheduleData.date >= todayString) {
      setLoadingRescheduleSlots(true);
      FrontendAPI.getDoctorAvailability(rescheduleApt.doctorId, rescheduleData.date, {excludeAppointmentId:rescheduleApt.id,durationMinutes:rescheduleApt.durationMinutes || 30})
        .then(slots => {
          if (!isMounted) return;
          if (!Array.isArray(slots) || slots.some(slot => typeof slot !== 'string' || appointmentTime(slot).minutes === 1440)) {
            throw new Error('Invalid availability response');
          }
          const validSlots = [...new Set(slots)];
          setRescheduleSlots(validSlots);
          setRescheduleData(prev => {
            if (prev.time && !validSlots.includes(prev.time)) {
              return { ...prev, time: '' };
            }
            return prev;
          });
        })
        .catch(err => {
          reportClientFailure('PatientAppointments',err);
          if (isMounted) setAvailabilityError(err.status >= 400 && err.status < 500
            ? err.message : 'Available times could not be loaded.');
        })
        .finally(() => {
          if (isMounted) setLoadingRescheduleSlots(false);
        });
    } else {
      setRescheduleSlots([]);
      setLoadingRescheduleSlots(false);
    }
    return () => { isMounted = false; };
  }, [rescheduleApt?.doctorId, rescheduleApt?.id, rescheduleApt?.durationMinutes, rescheduleData.date, todayString, availabilityRetry]);



  const handleCancel = async (apt) => {
    if (mutation.current) return;
    if (!unpaidRequest(apt) && !withinChangeWindow(apt)) {
      addToast('Cancellations must be made at least 48 hours (2 days) before the consultation. Within 48 hours, cancellations are not accepted and the no-show or late cancellation charges apply.', 'error');
      return;
    }

    try {
      mutation.current = true;
      setIsSubmitting(true);
      await FrontendAPI.updateAppointment(apt.id, { status: 'cancelled', expectedRevision: apt.revision ?? 0 });
      if (!alive.current) return;
      setCancelApt(null);
      addToast('Appointment cancelled.', 'info');
      fetchAppointments();
    } catch (err) {
      if (alive.current) addToast(err.message || 'Failed to cancel appointment.', 'error');
    } finally {
      mutation.current = false;
      if (alive.current) setIsSubmitting(false);
    }
  };

  const handleRescheduleClick = (apt) => {
    if (!withinChangeWindow(apt, todayString)) {
      addToast(`This booking requires at least ${noticeDays(apt) * 24} hours of notice.`, 'error');
      return;
    }

    if (apt.paymentStatus === 'paid') {
      if (patientAppointment(apt).statusKey === 'confirmed') setOperation({row:apt,kind:'reschedule'});
      else addToast('The clinic must confirm the visit before it can be rescheduled.', 'info');
      return;
    }
    setRescheduleError('');
    setRescheduleApt(apt);
    const dateVal = patientAppointment(apt).dateKey;
    setRescheduleData({
      date: dateVal,
      time: apt.time || ''
    });
  };
  // Opened from the dashboard's Reschedule button: open the form for that appointment once it has loaded.
  const requestedReschedule = useRef(typeof window === 'undefined' ? null : new URLSearchParams(window.location.search).get('reschedule'));
  useEffect(() => {
    const id = requestedReschedule.current;
    if (!id || !appointments.length) return;
    requestedReschedule.current = null;
    window.history.replaceState(window.history.state, '', window.location.pathname);
    const apt = appointments.find(row => row.id === id);
    if (apt) handleRescheduleClick(apt);
  }, [appointments]); // eslint-disable-line react-hooks/exhaustive-deps


  const handleRescheduleSubmit = async (e) => {
    e.preventDefault();
    if (mutation.current) return;
    setRescheduleError('');
    if (!rescheduleData.date || !rescheduleData.time || loadingRescheduleSlots || !rescheduleSlots.includes(rescheduleData.time)) {
      addToast('Please fill out all fields.', 'error');
      return;
    }

    const formattedDate = rescheduleData.date;

    try {
      mutation.current = true;
      setIsSubmitting(true);
      await FrontendAPI.updateAppointment(rescheduleApt.id, {
        date: formattedDate,
        time: rescheduleData.time,
        expectedRevision: rescheduleApt.revision ?? 0
      });
      if (!alive.current) return;
      addToast('Reschedule request submitted successfully. Pending approval.', 'success');
      setRescheduleApt(null);
      fetchAppointments();
    } catch (err) {
      if (!alive.current) return;
      setRescheduleError(err.message || 'The reschedule could not be confirmed. Refresh your appointments before retrying.');
    } finally {
      mutation.current = false;
      if (alive.current) setIsSubmitting(false);
    }
  };
  return (
    <div>
      <PatientAppointmentList appointments={appointments} today={todayString} loading={loading && !appointments.length} error={loadError} busy={isSubmitting}
        onPay={setPayApt}
        onRefresh={fetchAppointments} onRequest={() => setIsModalOpen(true)}
        onReschedule={handleRescheduleClick} onCancel={row=>row.paymentStatus==='paid'?setOperation({row,kind:'refund'}):setCancelApt(row)} />
      {operation && <PaymentOperationModal {...operation} patient onClose={()=>setOperation(null)} onSaved={()=>{setOperation(null);fetchAppointments();}}/>}
      {payApt && <AppointmentCheckoutModal key={payApt.id} appointmentId={payApt.id} onClose={() => setPayApt(null)} onUpdated={fetchAppointments} />}

      {isModalOpen && <RequestAppointmentModal doctors={doctors} doctorError={doctorError} onRetryDoctors={fetchDoctors}
        patientId={userProfile?.patientId || currentUser?.uid} clinicRecords={userProfile?.clinicRecords} onClose={() => setIsModalOpen(false)}
        onCreated={appointment => { setIsModalOpen(false); fetchAppointments(); if (appointment.status === 'awaiting_payment') setPayApt(appointment); else addToast('Appointment request sent.', 'success'); }} />}

      {/* Reschedule Modal */}
      <Modal isOpen={rescheduleApt !== null} onClose={() => { if (!isSubmitting) setRescheduleApt(null); }} title="Reschedule Appointment" width="max-w-md">
        <form onSubmit={handleRescheduleSubmit} className="p-6 space-y-4">
          {rescheduleError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-800 dark:bg-red-950 dark:text-red-200">{rescheduleError}</p>}
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Rescheduling appointment with <strong className="text-slate-800 dark:text-slate-200">{rescheduleApt?.doctorLabel || 'the clinic'}</strong>.
          </p>
          <div>
            <label htmlFor="reschedule-date" className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">New Date</label>
            <input
              id="reschedule-date"
              type="date"
              min={todayString}
              value={rescheduleData.date}
              onChange={(e) => setRescheduleData({...rescheduleData, date: e.target.value, time: ''})}
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-hidden focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all"
              required
            />
          </div>
          <div>
            <label htmlFor="reschedule-time" className="block text-sm font-bold text-slate-700 dark:text-slate-300 mb-1">
              New Time
              {loadingRescheduleSlots && <span className="ml-2 text-xs font-normal text-blue-500 animate-pulse">Checking availability...</span>}
            </label>
            {availabilityError && <p role="alert" className="mb-2 text-sm text-red-700">{availabilityError} <button type="button" className="underline" onClick={()=>setAvailabilityRetry(value=>value+1)}>Retry times</button></p>}
            <select id="reschedule-time"
              value={rescheduleData.time}
              onChange={(e) => setRescheduleData({...rescheduleData, time: e.target.value})}
              disabled={!rescheduleData.date || loadingRescheduleSlots || Boolean(availabilityError)}
              className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100 rounded-lg outline-hidden focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 transition-all disabled:opacity-50 disabled:bg-slate-100 dark:disabled:bg-slate-850"
              required
            >
              {!rescheduleData.date ? (
                <option value="">Select date first...</option>
              ) : loadingRescheduleSlots ? (
                <option value="">Loading available slots...</option>
              ) : availabilityError ? (
                <option value="">Availability unavailable</option>
              ) : !rescheduleApt?.doctorId ? (
                <option value="">Contact your clinic for available times</option>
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

      <Modal isOpen={cancelApt !== null} onClose={() => { if (!mutation.current) setCancelApt(null); }} title="Cancel appointment?" width="max-w-md">
        <div className="space-y-5 p-6">
          <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">Cancel your appointment with <strong>{cancelApt?.doctorLabel}</strong> on {displayAppointmentDate(cancelApt?.dateKey)} at {cancelApt?.clock.label}? You will need to submit a new request to book another visit.</p>
          <div className="flex flex-wrap justify-end gap-3"><button type="button" disabled={isSubmitting} onClick={() => setCancelApt(null)} className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold dark:border-slate-600">Keep appointment</button><button type="button" disabled={isSubmitting} onClick={() => handleCancel(cancelApt)} className="rounded-xl bg-red-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-red-700 disabled:opacity-50">{isSubmitting?'Cancelling...':'Yes, cancel appointment'}</button></div>
        </div>
      </Modal>

    </div>
  );
}
