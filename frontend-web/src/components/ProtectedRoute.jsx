import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { portalForRole } from '../utils/portalRoles';

export default function ProtectedRoute({ children, allowedRoles }) {
  const { currentUser, userRole, loading } = useAuth();

  if (loading) {
    return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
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
