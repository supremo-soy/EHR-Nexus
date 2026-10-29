import { useBlocker } from 'react-router-dom';
export default function useDraftNavigation(patientId, dirty, saving, hasUnsavedChanges, hasPendingWrites) {
  return useBlocker(({ currentLocation, nextLocation }) => {
    const prefix = `/workspace/${patientId}/`;
    const unsaved = hasUnsavedChanges ? hasUnsavedChanges() : dirty;
    const writing = hasPendingWrites ? hasPendingWrites() : saving;
    return !!(unsaved || writing) && !(nextLocation.pathname.startsWith(prefix) && currentLocation.search === nextLocation.search);
  });
}
