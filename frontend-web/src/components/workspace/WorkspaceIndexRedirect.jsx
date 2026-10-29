import { Navigate, useLocation } from 'react-router-dom';

export default function WorkspaceIndexRedirect() {
  const location = useLocation();
  return <Navigate to={{ pathname: 'overview', search: location.search }} replace/>;
}
