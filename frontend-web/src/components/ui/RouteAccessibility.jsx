import {useEffect,useRef} from 'react';
import {useLocation} from 'react-router-dom';

export default function RouteAccessibility(){
 const {pathname}=useLocation(),announcement=useRef(null),previous=useRef(null);
 useEffect(()=>{
  const changed=previous.current!==null&&previous.current!==pathname;
  previous.current=pathname;
  let done=false;
  const ready=()=>{
   const main=document.getElementById('main-content'),heading=main?.querySelector('h1');
   if(done||!heading||!main.getClientRects().length||document.querySelector('[role="dialog"]'))return;
   done=true;
   const title=heading.textContent.trim();document.title=title+' · EHR Nexus';
   if(announcement.current)announcement.current.textContent=title+' page';
   if(changed){heading.tabIndex=-1;heading.focus({preventScroll:true});main.scrollTo?.({top:0});}
  };
  const observer=new MutationObserver(ready);observer.observe(document.getElementById('root')||document.body,{childList:true,subtree:true});
  ready();return()=>observer.disconnect();
 },[pathname]);
 return <><a href="#main-content" className="skip-link" onClick={()=>document.getElementById('main-content')?.focus()}>Skip to main content</a><div ref={announcement} role="status" aria-live="polite" aria-atomic="true" className="sr-only"/></>;
}
