import LabReportReview from './LabReportReview';
import DoctorLabReview from './DoctorLabReview';
import {useAuth} from '../../context/AuthContext';
import {useToast} from '../ui/ToastProvider';

export default function LabDetailsModal(props){
  const {userRole}=useAuth();
  const {addToast}=useToast();
  if(!props.isOpen||!props.lab)return null;
  const lab=props.lab;
  const legacy=lab.sourceCollection==='laboratories'||String(lab.id||'').startsWith('legacy:');
  const laboratory=!lab.documentCategory||lab.documentCategory==='laboratory';
  // Doctors review laboratory originals side by side with the results; other roles,
  // older-format records and non-laboratory documents keep the general review screen.
  if(userRole==='Doctor'&&laboratory&&!legacy&&lab.fileUrl)
    return <DoctorLabReview key={`doctor:${lab.id}`} lab={lab} onClose={props.onClose} onReviewed={props.onReviewed} patients={props.patients} addToast={addToast}/>;
  return <LabReportReview key={`${lab.sourceCollection}:${lab.id}`} {...props} userRole={userRole} addToast={addToast}/>;
}
