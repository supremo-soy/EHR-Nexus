import RecordRequestQueue from '../../components/records/RecordRequestQueue';
import { useAuth } from '../../context/AuthContext';
export default function DocumentApprovals() { const { userRole } = useAuth(); return <RecordRequestQueue doctor={userRole === 'Doctor'} />; }
