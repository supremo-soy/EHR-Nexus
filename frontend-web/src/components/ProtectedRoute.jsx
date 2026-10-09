import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children, allowedRoles }) {
  const { currentUser, userRole, loading } = useAuth();

  if (loading) {
    return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  if (!currentUser || !['Doctor', 'Healthcare Worker', 'Administrator', 'Secretary', 'Patient'].includes(userRole)) {
    return <Navigate to="/" replace />;
  }

  // If a specific role is required and it doesn't match
  if (allowedRoles && userRole && !allowedRoles.includes(userRole)) {
    // Redirect to the appropriate portal based on their actual role
    if (userRole === 'Patient') {
      return <Navigate to="/patient" replace />;
    } else if (userRole === 'Administrator') {
      return <Navigate to="/admin" replace />;
    } else if (userRole === 'Secretary') {
      return <Navigate to="/secretary" replace />;
    } else {
      return <Navigate to="/dashboard" replace />;
    }
  }

  return children;
}
