import LabReportReview from './LabReportReview';
import {useAuth} from '../../context/AuthContext';
import {useToast} from '../ui/ToastProvider';

export default function LabDetailsModal(props){
  const {userRole}=useAuth();
  const {addToast}=useToast();
  return props.isOpen&&props.lab?<LabReportReview key={`${props.lab.sourceCollection}:${props.lab.id}`} {...props} userRole={userRole} addToast={addToast}/>:null;
}
