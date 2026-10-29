import {useEffect,useRef,useState} from 'react';
import {useInRouterContext,useLocation} from 'react-router-dom';
import {useAuth} from '../../context/AuthContext';
import {FrontendAPI} from '../../services/api';
import {validDocumentId} from '../../utils/documentNotifications';

export default function DocumentNotification(props){
  const connected=useInRouterContext();
  return connected?<ConnectedNotification {...props}/>:null;
}
function ConnectedNotification({onOpen}){
  const {currentUser}=useAuth();
  const location=useLocation(),notice=location.state?.uploadedDocument;
  const valid=notice?.ownerId===currentUser?.uid&&validDocumentId(notice?.id);
  const [result,setResult]=useState(null),[retry,setRetry]=useState(0);
  const reportId=notice?.id;
  const readKey=JSON.stringify([notice?.ownerId,reportId,notice?.notificationId,location.key,retry]);
  const status=result?.key===readKey?result.status:'loading';
  const callback=useRef(onOpen);
  useEffect(()=>{callback.current=onOpen;},[onOpen]);
  useEffect(()=>{
    if(!valid)return;
    let active=true;
    FrontendAPI.getLabResult(reportId).then(response=>{
      if(!active)return;
      if(response?.lab?.id!==reportId||!response.lab.fileUrl)throw new Error('Unavailable document');
      callback.current(response.lab);setResult({key:readKey,status:'opened'});
    }).catch(()=>{if(active)setResult({key:readKey,status:'error'});});
    return()=>{active=false;};
  },[valid,reportId,readKey]);
  if(!valid||!status)return null;
  return <div role={status==='error'?'alert':'status'} className="rounded-xl border border-slate-200 p-3 text-xs leading-5 text-slate-600 dark:border-slate-700 dark:text-slate-300">{status==='loading'?'Opening your document update…':status==='opened'?'Loaded the latest document update.':'This document update could not be opened. It may be unavailable to this account.'}{status==='error'&&<button type="button" className="ml-2 min-h-9 font-semibold underline" onClick={()=>setRetry(value=>value+1)}>Retry document update</button>}</div>;
}
