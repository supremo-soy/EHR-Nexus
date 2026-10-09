import { useEffect, useState } from 'react';
import RequestState from './RequestState';

// Keep a failed dataset distinct from an empty successful query. Retrying
// remounts only this page, leaving authentication and its surrounding layout intact.
export default function ResourceBoundary({ operations, children }) {
  const [failure, setFailure] = useState(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const failed = event => { if (operations.includes(event.detail.operation)) setFailure(event.detail.error); };
    window.addEventListener('api-failed', failed);
    return () => window.removeEventListener('api-failed', failed);
  }, [operations]);
  if (failure) return <RequestState error={failure} onRetry={() => { setFailure(null); setAttempt(value => value + 1); }} />;
  return <div key={attempt}>{children}</div>;
}
