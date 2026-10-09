import { useBlocker } from 'react-router-dom';
export default function useDraftNavigation(patientId, dirty, saving) {
  return useBlocker(({ currentLocation, nextLocation }) => {
    const prefix = `/workspace/${patientId}/`;
    return !!(dirty || saving) && !(nextLocation.pathname.startsWith(prefix) && currentLocation.search === nextLocation.search);
  });
}
