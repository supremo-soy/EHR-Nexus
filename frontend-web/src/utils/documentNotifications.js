const destinations={Patient:'/patient/records',Secretary:'/secretary/documents',Doctor:'/dashboard/laboratories',Administrator:'/dashboard/laboratories'};
export const validDocumentId=value=>typeof value==='string'&&/^[A-Za-z0-9:_-]{1,240}$/.test(value);
export function documentNotificationTarget(item,role){
  const path=destinations[role];
  return item?.kind==='uploaded-document'&&path&&item.href===path&&validDocumentId(item.documentId)?{path,id:item.documentId}:null;
}
