export const labStateLabel=state=>({verified:'Verified',extracted:'Pending clinical verification',submitted:'Awaiting review','unreviewed-legacy':'Older report · pending review'}[state]||'Pending review');
export const labReportName=lab=>lab.ocrProvenance?.sourceFilename||lab.filename?.replace(/^[a-f0-9]{32}_/i,'')||'Lab report';
