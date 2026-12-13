import { Navigate } from 'react-router-dom';
import AppLoader from './ui/AppLoader';
import AppSkeleton from './ui/AppSkeleton';
import { wasSignedIn } from '../utils/viewCache';
import { useAuth } from '../context/AuthContext';
import { portalForRole } from '../utils/portalRoles';

export default function ProtectedRoute({ children, allowedRoles }) {
  const { currentUser, userRole, loading } = useAuth();

  if (loading) {
    return wasSignedIn() ? <AppSkeleton /> : <AppLoader message="Checking your sign-in..." />;
  }

  if (!currentUser || !portalForRole(userRole)) {
    return <Navigate to="/" replace />;
  }

  // If a specific role is required and it doesn't match
  if (allowedRoles && userRole && !allowedRoles.includes(userRole)) {
    return <Navigate to={portalForRole(userRole)} replace />;
  }

  return children;
}
