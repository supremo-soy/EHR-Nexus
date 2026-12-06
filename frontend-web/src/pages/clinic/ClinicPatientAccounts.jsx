import { useEffect, useState } from 'react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { adminButton, adminPanel } from '../../utils/adminPresentation';

export default function ClinicPatientAccounts() {
  const { currentUser } = useAuth();
  return <PatientNames key={currentUser?.uid} />;
}

function PatientNames() {
  const [page, setPage] = useState(1);
  const [retry, setRetry] = useState(0);
  const [result, setResult] = useState(null);
  useEffect(() => {
    let active = true;
    FrontendAPI.getClinicPatientNames(page).then(data => {
      if (!Array.isArray(data?.names)) throw new Error('Patient names could not be loaded.');
      if (active) setResult({ page, retry, data });
    }).catch(error => {
      if (active) setResult({ page, retry, error: error.message || 'Patient names could not be loaded.' });
    });
    return () => { active = false; };
  }, [page, retry]);
  const current = result?.page === page && result.retry === retry ? result : null;
  return <div className="mx-auto max-w-4xl space-y-5">
    <h1 className="text-2xl font-bold tracking-tight">Registered patients</h1>
    <section aria-label="Clinic patient accounts" aria-busy={!current} className={adminPanel}>
      {!current ? <p role="status" className="p-5">Loading patient names…</p>
        : current.error ? <p role="alert" className="p-5">{current.error} <button type="button" className={adminButton} onClick={() => setRetry(retry + 1)}>Retry</button></p>
          : current.data.names.length ? <ul className="divide-y divide-slate-100 dark:divide-slate-700">
            {current.data.names.map((name, index) => <li key={index} className="px-5 py-3">{name}</li>)}
          </ul> : <p className="p-5">No registered patients on this page.</p>}
      <footer aria-label="Patient directory pagination" className="flex items-center justify-between gap-3 border-t p-4 dark:border-slate-700">
        <button type="button" className={adminButton} disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
        <span className="text-sm">Page {page}</span>
        <button type="button" className={adminButton} disabled={!current?.data?.hasMore} onClick={() => setPage(page + 1)}>Next</button>
      </footer>
    </section>
  </div>;
}
