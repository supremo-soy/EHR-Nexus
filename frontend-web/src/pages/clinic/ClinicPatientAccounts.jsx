import { useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import LoadingRows from '../../components/ui/LoadingRows';
import Modal from '../../components/ui/Modal';
import PagedList from '../../components/ui/PagedList';
import RecordRow from '../../components/ui/RecordRow';
import { adminButton } from '../../utils/adminPresentation';
import { Notices } from './ClinicStaff';

const primary = 'inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
const muted = 'text-xs text-slate-500 dark:text-slate-400';
const accessOf = row => row.invitationPending ? ['Setup pending', 'waiting'] : row.isActive ? ['Active', 'done'] : ['Inactive', 'neutral'];
const filters = [['active', 'Active'], ['pending', 'Setup pending'], ['inactive', 'Inactive']].map(([value, label]) => ({ value, label, matches: row => accessOf(row)[0] === label }));

export default function ClinicPatientAccounts() {
  const { currentUser } = useAuth();
  return <PatientAccounts key={currentUser?.uid} />;
}

/** The clinic's patient accounts: name, email and access. Patient records and clinical information are not shown. */
function PatientAccounts() {
  const { data, loading, busy, error, notice, load, perform } = useClinicLoad(async () => {
    const result = await FrontendAPI.getClinicPatientAccounts();
    if (!Array.isArray(result?.accounts)) throw new Error('Patient accounts could not be loaded. Refresh to try again.');
    return result;
  });
  const [changing, setChanging] = useState(null);
  const confirm = async () => {
    const target = changing;
    if (await perform(async () => {
      const result = await FrontendAPI.updateClinicPatientAccess(target.id, { isActive: !target.isActive, expectedRevision: target.accessRevision ?? 0 });
      if (result?.data?.isActive !== !target.isActive) throw new Error('The access change was not confirmed. Refresh before trying again.');
    }, target.isActive ? `${target.name || 'The patient'} can no longer sign in.` : `${target.name || 'The patient'} can sign in again.`)) setChanging(null);
  };
  const rows = data?.accounts || [];
  return <div className="space-y-5">
    <header className="flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Patients</h1>
      <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Patient accounts at your clinic. Records and clinical information stay with the doctors.</p></div>
      <button type="button" className={adminButton} disabled={busy || loading} onClick={load}><RefreshCw size={15} className={loading ? 'animate-spin' : ''} aria-hidden="true" />Refresh</button></header>
    <Notices error={error} notice={notice} />
    {loading && !data && <><p role="status" className="text-sm">Loading patients…</p><LoadingRows /></>}
    {data && <PagedList key="patients" columns={['Patient', '', 'Access', 'Action']} label="Clinic patient accounts" rows={rows} filters={filters} placeholder="Search name or email"
      empty="No patient accounts at this clinic yet." searchText={row => [row.name, row.email]}>{row => { const [label, tone] = accessOf(row);
        return <RecordRow key={row.id} title={row.name || 'Name not recorded'} detail={row.email || 'Email not recorded'} label={label} tone={tone}>
          {row.invitationPending ? <span className={muted}>Awaiting setup</span>
            : row.otherClinics ? <span className={muted}>Also at another clinic</span>
            : row.isActive ? <button type="button" disabled={busy} className={adminButton + ' text-rose-600 dark:text-rose-300'} onClick={() => setChanging(row)}>Deactivate</button>
              : row.canReactivate ? <button type="button" disabled={busy} className={adminButton} onClick={() => setChanging(row)}>Activate</button>
                : <span className={muted}>Restored by EHR Nexus</span>}
        </RecordRow>; }}</PagedList>}
    <p className={muted}>Accounts only. Patient records and clinical information are not shown here.</p>
    <Modal isOpen={Boolean(changing)} onClose={() => { if (!busy) setChanging(null); }} title={changing?.isActive ? 'Deactivate patient account' : 'Activate patient account'} width="max-w-lg"><div className="space-y-4 p-5">
      <p className="text-sm">{changing?.isActive ? 'Stop' : 'Allow'} sign-in for <strong>{changing?.name || changing?.email || 'this patient'}</strong>?</p>
      <p className={muted}>The patient's records are kept. {changing?.isActive ? 'Open sessions are signed out. You can activate the account again later.' : 'The patient can sign in again.'}</p>
      <div className="flex justify-end gap-2"><button type="button" className={adminButton} disabled={busy} onClick={() => setChanging(null)}>Keep current access</button>
        <button type="button" className={primary} disabled={busy} onClick={confirm}>{busy ? 'Updating…' : changing?.isActive ? 'Confirm deactivation' : 'Confirm activation'}</button></div></div></Modal>
  </div>;
}
