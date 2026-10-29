import PatientDocumentUpload from './PatientDocumentUpload';
import {useAuth} from '../../context/AuthContext';

// Staff must supply the assigned patient; patients use their server-linked identity.
export default function UploadLabModal({isOpen,onClose,order,onSuccess}) {
  const {userRole}=useAuth();
  if(!isOpen||!order)return null;
  const patient=userRole&&userRole!=='Patient'?{id:order.patientId,name:order.patient||'Assigned patient'}:null;
  return <PatientDocumentUpload order={order} patient={patient} onClose={onClose} onSuccess={response=>{
    onSuccess?.(response.order||{...order,status:'submitted',resultId:response.lab.id,
      resultUrl:response.lab.fileUrl,resultFilename:response.lab.filename,resultNotes:response.lab.notes});
    onClose();
  }}/>;
}
