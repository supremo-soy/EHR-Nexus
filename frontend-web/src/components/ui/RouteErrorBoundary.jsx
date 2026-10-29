import { useLocation, useNavigate, useOutletContext, useRouteError } from 'react-router-dom';
import PageRecovery from './PageRecovery';
import { reloadCurrentPage } from '../../utils/pageRecovery';

export default function RouteErrorBoundary({ onReload = reloadCurrentPage }) {
  const error = useRouteError();
  const context = useOutletContext();
  const navigate = useNavigate();
  const location = useLocation();
  const draft = context?.draft;
  const workspace = Boolean(context?.patient?.id);
  return <PageRecovery error={error} fullPage={!workspace} onReload={onReload}
    hasUnsavedEdits={Boolean(draft?.dirty || draft?.saving)} draftSaving={draft?.saving}
    saveDraft={draft?.saveDraft} canSave={Boolean(draft?.ready && !draft?.conflict && !draft?.recoverableDraft && draft?.saveDraft)}
    returnLabel={workspace ? 'Return to clinical notes' : 'Return home'}
    onReturn={() => navigate(workspace ? `/workspace/${encodeURIComponent(context.patient.id)}/consultation${location.search}` : '/')} />;
}
