// Actual browser, production auth/session code, real API and emulator persistence.
// Only payment transport is simulated. This is NOT provider/live acceptance.
const api='http://127.0.0.1:5509';
function login(role){
    cy.clearAllLocalStorage();cy.clearAllSessionStorage();
    cy.visit('/');cy.get('#login-email').type(role+'@quality.example.test');
    cy.get('#login-password').type('Quality-Test-123!',{log:false});
    cy.get('form button[type="submit"]').click();cy.location('pathname').should('not.eq','/');
    cy.get('h1').should('exist');
}
function state(){return cy.request(api+'/__quality/state').its('body');}
function open(role,path){login(role);cy.visit(path);}
function requestAs(role,method,path,body,failOnStatusCode=true){
  return cy.request('POST','http://127.0.0.1:19098/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=synthetic-client-key',{email:role+'@quality.example.test',password:'Quality-Test-123!',returnSecureToken:true}).then(response=>{
    const headers={Authorization:'Bearer '+response.body.idToken},sessionKey=crypto.randomUUID();
    return cy.request({method:'POST',url:api+'/api/v1/account/sessions',headers,body:{sessionKey}}).then(()=>
      cy.request({method,url:api+'/api/v1'+path,body,failOnStatusCode,headers:{...headers,'X-Web-Session':sessionKey}}));
  });
}
describe('Connected quality journeys with real emulator identities',()=>{
  beforeEach(()=>{cy.request({method:'POST',url:api+'/__quality/reset',timeout:90000}).its('body').as('fixture');});
  it('doctor invites secretary; captured emulator password setup activates exactly once',()=>{
    open('doctor','/dashboard/staff');
    cy.contains('Loading staff and invitations...').should('not.exist');
    cy.contains('button','Send invitation').should('be.enabled');
    cy.contains('h2','Invite a secretary').closest('form').within(()=>{
      cy.contains('label','First name').find('input').type('Invited');
      cy.contains('label','Last name').find('input').type('Secretary');
      cy.contains('label','Invitation email address').find('input').type('invited@quality.example.test');
      cy.contains('button','Send invitation').click();
    });
    cy.contains('Invitation sent. The secretary will choose their own password.').should('be.visible');
    cy.request(api+'/__quality/mail').its('body.messages').should('have.length',1).then(messages=>{
      const message=messages[0],proof=new URLSearchParams(new URL(message.activation).hash.slice(1));
      const oobCode=new URL(message.link).searchParams.get('oobCode');
      expect(oobCode).to.be.a('string');
      cy.request('POST','http://127.0.0.1:19098/identitytoolkit.googleapis.com/v1/accounts:resetPassword?key=synthetic-client-key',{oobCode,newPassword:'Quality-Test-123!'});
      cy.request('POST','http://127.0.0.1:19098/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=synthetic-client-key',{email:message.recipient,password:'Quality-Test-123!',returnSecureToken:true}).then(response=>{
        const headers={Authorization:'Bearer '+response.body.idToken},body={invitationId:proof.get('invitation'),token:proof.get('token')};
        cy.request({method:'POST',url:api+'/api/v1/doctors/secretary-invitations/activate',headers,body}).its('status').should('eq',200);
        cy.request({method:'POST',url:api+'/api/v1/doctors/secretary-invitations/activate',headers,body}).its('status').should('eq',200);
      });
    });
    state().then(s=>expect(s.users.filter(x=>x.name==='Invited Secretary'&&x.isActive&&x.role==='Secretary')).to.have.length(1));
  });
  it('aged recent-auth clock confirms the password without losing inputs and sign-out revokes the token',()=>{
    open('admin','/admin/users');
    // A stale sign-in must preserve the registered session generation. Age only
    // this guarded fixture's recent-auth clock; actual stale-token denial is
    // also covered by backend/Firestore tests.
    cy.request('POST',api+'/__quality/stale-action');
    let ownerToken;
    cy.intercept('POST','**/api/v1/admin/users',req=>{
      const token=String(req.headers.authorization||req.headers.Authorization).replace(/^Bearer /,'');
      ownerToken=token;
      req.continue();
    }).as('sensitiveWrite');
    cy.contains('button','Create account').click();cy.get('[role="dialog"]').within(()=>{
      cy.contains('label','First name').find('input').type('Synthetic');cy.contains('label','Last name').find('input').type('Confirmed');
      cy.contains('label','Email address').find('input').type('confirmed@quality.example.test');cy.get('select[name="role"]').select('Patient');cy.contains('label','Temporary password').find('input').type('Quality-Test-123!',{log:false});cy.contains('button','Create account').click();
    });
    cy.wait('@sensitiveWrite').its('response.statusCode').should('eq',428);
    cy.get('#privileged-password').type('incorrect-synthetic-password',{log:false});cy.contains('button','Confirm and continue').click();
    cy.contains('[role="alert"]','Your password could not be verified').should('be.visible');
    cy.get('#privileged-password').type('Quality-Test-123!',{log:false});cy.contains('button','Confirm and continue').click();
    cy.wait('@sensitiveWrite').its('response.statusCode').should('eq',201);
    cy.contains('tr','confirmed@quality.example.test').should('contain','Synthetic Confirmed');
    state().then(s=>expect(s.users.filter(user=>user.name==='Synthetic Confirmed')).to.have.length(1));
    cy.intercept('DELETE','**/api/v1/account/sessions/current').as('signOut');cy.contains('button','Logout').click();cy.wait('@signOut').its('response.statusCode').should('eq',200);
    cy.then(()=>cy.request({url:api+'/api/v1/profile',failOnStatusCode:false,headers:{Authorization:'Bearer '+ownerToken}})).its('status').should('eq',401);
  });
  it('patient request -> secretary approval -> verified sandbox callback -> doctor summary/signing -> patient records',function(){
    open('patient','/patient/appointments');
    cy.contains('button',/Request.*appointment|Request.*visit/i).first().click();
    cy.get('#request-clinic').select('General Clinic');cy.get('#request-doctor').select('doctor');
    cy.get('#request-date').type(this.fixture.date);cy.get('input[name="request-time"]').first().check({force:true});
    cy.get('#request-reason').type('Synthetic follow-up consultation');
    cy.contains('button','Review request').click();cy.get('[role="dialog"] input[type="checkbox"]').check();
    cy.contains('button','Request Appointment').click();cy.get('[role="dialog"]').should('not.exist');
    state().then(s=>{expect(s.appointments).to.have.length(1);expect(s.appointments[0].status).eq('pending');cy.wrap(s.appointments[0]).as('booking');});
    open('secretary','/secretary/appointments');cy.contains('button','Approve for payment').click();
    cy.contains('span','Awaiting payment').should('be.visible');
    state().then(s=>{expect(s.appointments[0].status).eq('awaiting_payment');expect(s.appointment_payments).to.have.length(0);});
    open('patient','/patient/appointments');cy.contains('button','View payment').click();
    cy.contains('button','Continue to sandbox checkout').should('be.enabled');
    // Observe the real create-checkout request but prevent leaving the local stack.
    cy.intercept('POST','**/api/v1/payments/checkout',req=>{req.continue(res=>{expect(res.statusCode).eq(200);expect(res.body.data.mode).eq('sandbox');res.body.data.checkoutUrl='invalid-address-for-browser-test';});}).as('checkout');
    cy.contains('button','Continue to sandbox checkout').click();cy.wait('@checkout');
    state().then(s=>{expect(s.appointment_payment_attempts).to.have.length(1);expect(s.appointment_payments).to.have.length(0);});
    cy.get('@booking').then(b=>{cy.request('POST',api+'/__quality/pay',{appointmentId:b.id});cy.request('POST',api+'/__quality/pay',{appointmentId:b.id});});
    cy.contains('button','Refresh status').click();cy.contains('Payment verified. Your appointment is confirmed.').should('be.visible');
    state().then(s=>{expect(s.appointment_payments).to.have.length(1);expect(s.appointments[0].status).eq('confirmed');});
    login('doctor');cy.get('@booking').then(b=>cy.visit('/workspace/p/summary?appointmentId='+b.id));
    cy.get('[aria-label="Edit Clinical notes"]').click();
    cy.get('[role="textbox"][aria-label="Subjective / symptoms"]').type('Synthetic cough improving');
    cy.get('[role="textbox"][aria-label="Subjective / symptoms"]').should('have.text','Synthetic cough improving');
    cy.get('[role="textbox"][aria-label="Objective / examination"]').type('Synthetic examination documented');
    cy.get('[aria-label="Edit Diagnosis, assessment & plan"]').click();
    cy.get('[aria-label="Assessment"][contenteditable="true"]').type('Synthetic assessment');
    cy.get('[aria-label="Care plan"][contenteditable="true"]').type('Synthetic plan with return precautions');
    cy.get('[aria-label="Care plan"][contenteditable="true"]').should('have.text','Synthetic plan with return precautions');
    cy.get('input').filter('[type="text"]').then(inputs=>{const diagnosis=[...inputs].find(x=>x.closest('label')?.textContent.includes('Diagnosis'));expect(diagnosis).to.exist;cy.wrap(diagnosis).type('Synthetic reviewed diagnosis');});
    cy.intercept('PUT','**/api/v1/patients/p/draft').as('saveDraft');
    cy.contains('button','Save draft').click();cy.wait('@saveDraft').its('response.statusCode').should('eq',200);
    cy.reload();cy.contains('button','Restore').click();cy.contains('Synthetic cough improving').should('be.visible');
    cy.contains('a',/Orders & labs/i).click();cy.contains('h2','Laboratory Requests').parent().contains('button','Add New').click();
    cy.get('#WorkspaceOrders-labName').type('Quality signed lab');cy.get('[role="dialog"] button[type="submit"]').click();
    cy.contains('h2','Prescriptions').parent().contains('button','Add New').click();
    cy.get('#WorkspaceOrders-medName').type('Quality test medicine');cy.get('#WorkspaceOrders-medDosage').type('1 mg');
    cy.get('[role="dialog"] button[type="submit"]').click();
    cy.contains('a',/^Summary/).click();cy.contains('Quality signed lab').should('be.visible');
    cy.contains('button',/Continue to follow-up/i).click();
    cy.get('[aria-label="Prescribing review"]').within(()=>{
      cy.get('input[type="checkbox"]').check();
      cy.get('textarea').type('Synthetic prescribing review acknowledges limited coverage; not a clinical prescribing recommendation.');
    });
    cy.intercept({method:'POST',url:'**/api/v1/consultations/complete',times:1},req=>{req.continue(res=>{res.statusCode=502;res.body={message:'Synthetic lost acknowledgement after commit'};});}).as('uncertainSigning');
    cy.get('[aria-label="Complete Session & Finalize"]').click();
    cy.wait('@uncertainSigning');cy.contains('Signing status is unconfirmed').should('be.visible');
    cy.get('[aria-label="Retry saved signing request"]').click();
    cy.location('pathname').should('eq','/dashboard');
    state().then(s=>{expect(s.consultations).to.have.length(1);expect(s.consultations[0].status).eq('Finalized');expect(s.consultations[0].soap.subjective).to.include('Synthetic cough improving');expect(s.appointments[0].status).eq('completed');expect(s.appointments[0].bookingStatus).eq('completed');expect(s.orders.filter(x=>x.details==='Quality signed lab')).to.have.length(1);expect(s.medications).to.have.length(1);});
    open('patient','/patient/history');cy.contains('Synthetic reviewed diagnosis').should('be.visible');
    cy.screenshot('connected-signed-patient-history');
  });
  it('admin creates and disables an account through real Auth/Firestore, and audit reflects the change',()=>{
    open('admin','/admin/users');cy.contains('button','Create account').click();
    cy.get('[role="dialog"]').within(()=>{
      cy.contains('label','First name').find('input').type('Synthetic');cy.contains('label','Last name').find('input').type('Created');
      cy.contains('label','Email address').find('input').type('created@quality.example.test');
      cy.get('select[name="role"]').select('Patient');
      cy.contains('label','Temporary password').find('input').type('Quality-Test-123!',{log:false});
      cy.contains('button','Create account').click();
    });
    cy.get('[role="dialog"]').should('not.exist');
    cy.request('POST','http://127.0.0.1:19098/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=synthetic-client-key',{email:'created@quality.example.test',password:'Quality-Test-123!',returnSecureToken:true}).its('body.idToken').as('oldToken');
    cy.contains('tr','created@quality.example.test').contains('button','Deactivate').click();
    cy.contains('button','Confirm deactivation').click();cy.contains('tr','created@quality.example.test').should('contain','Inactive');
    state().then(s=>{expect(s.users.find(x=>x.name==='Synthetic Created').isActive).eq(false);expect(s.auditLogs.some(x=>x.action==='PATCH:admin.update_user')).eq(true);});
    cy.get('@oldToken').then(token=>cy.request({url:api+'/api/v1/profile',failOnStatusCode:false,headers:{Authorization:'Bearer '+token}}).its('status').should('be.oneOf',[401,403]));
    cy.visit('/admin/audit-logs');cy.contains('td','PATCH / admin.update user').should('be.visible');
  });
  it('denied routes and failed reads do not expose data or pretend a successful empty view',()=>{
    open('patient','/admin/users');cy.location('pathname').should('not.eq','/admin/users');
    cy.intercept('GET','**/api/v1/orders*',{statusCode:503,body:{message:'Synthetic outage'}}).as('unavailable');
    cy.visit('/patient/orders');cy.get('[role="alert"]').should('be.visible');
    cy.contains('No orders yet').should('not.exist');
  });
  it('patient upload links the source/order, actual PDF extraction stays unverified, then doctor correction reaches patient records',()=>{
    open('patient','/patient/records');cy.contains('button','Upload document').click();
    cy.get('input[type="file"]').selectFile('.cache/quality/report.pdf',{force:true});
    cy.get('[aria-label="Link to lab order"]',{timeout:25000}).should('be.enabled');
    cy.get('[aria-label="Link to lab order"] option[value="quality-lab-order"]').should('exist');
    cy.get('[aria-label="Link to lab order"]').select('quality-lab-order');
    cy.contains('button','Submit for doctor review').click();cy.get('[role="dialog"]').should('not.exist');
    state().then(s=>{expect(s.laboratory).to.have.length(1);expect(s.laboratory[0].patientId).eq('p');expect(s.laboratory[0].orderId).eq('quality-lab-order');expect(s.laboratory[0].observationVerificationState).eq('unverified');expect(s.orders[0].resultId).eq(s.laboratory[0].id);cy.wrap(s.laboratory[0].id).as('reportId');});
    cy.request('POST',api+'/__quality/read-documents').its('body.finished').should('have.length',1);
    state().then(s=>{expect(s.laboratory[0].biomarkers).not.to.have.length(0);expect(s.laboratory[0].observationVerificationState).eq('unverified');});
    cy.get('@reportId').then(id=>requestAs('secretary','POST','/laboratory/'+id+'/review',{expectedRevision:2,state:'verified',patientId:'p',biomarkers:[]},false).its('status').should('eq',403));
    open('doctor','/dashboard/laboratories');cy.contains('button','Open document').click();
    cy.contains('button','Review structured results').click();
    cy.get('[aria-label="Observation result 1"]').clear().type('8.4');
    cy.get('[aria-label="Confirm lab source and patient review"]').check();
    cy.intercept('POST','**/api/v1/laboratory/*/review').as('verify');
    cy.contains('button','Verify report').click();cy.wait('@verify').its('response.statusCode').should('eq',200);
    state().then(s=>{expect(s.laboratory[0].state).eq('verified');expect(Number(s.laboratory[0].biomarkers[0].value)).eq(8.4);expect(s.laboratory[0].reviewedBy).eq('doctor');expect(s.laboratory[0].ocrProvenance.parserVersion).to.be.a('string');expect(s.orders[0].status).eq('completed');});
    cy.get('@reportId').then(id=>requestAs('other','GET','/laboratory/'+id,undefined,false).its('status').should('eq',403));
    open('patient','/patient/records');cy.get('[aria-label="My uploaded documents"]').contains('report.pdf').scrollIntoView().should('be.visible');
    cy.screenshot('patient-verified-document');
  });
  it('linked feedback is reviewed through the browser and never becomes training-approved',()=>{
    requestAs('doctor','POST','/ai/feedback',{patientId:'p',condition:'Consider: Quality fixture',action:'accepted',metadata:{taskId:'quality-prediction',predictionId:'quality-prediction-id'}}).its('status').should('eq',201);
    open('admin','/admin/feedback');cy.location('pathname').should('eq','/admin');
    open('doctor','/dashboard/feedback');cy.contains('button','Review outcome').click();
    cy.get('#feedback-outcome').type('Synthetic documented follow-up');cy.get('#feedback-reason').type('Synthetic independent review rationale');cy.contains('button','Save reviewed outcome').click();
    cy.get('[role="dialog"]').should('not.exist');state().then(s=>{expect(s.ai_feedback_logs[0].reviewStatus).eq('clinician-reviewed');expect(s.ai_feedback_logs[0].trainingEligible).eq(false);});
    requestAs('patient','GET','/ai/feedback',undefined,false).its('status').should('eq',403);
  });
  it('patient request -> secretary preparation/release -> owned download, with cross-patient denial',()=>{
    open('patient','/patient/records');cy.contains('h3','Medical Certificate').click();
    cy.get('[aria-label="Document type"]').select('Medical Records');cy.get('[aria-label="Reason for request"]').type('Synthetic records copy for follow-up');
    cy.contains('button','Submit request').click();cy.get('[role="dialog"]').should('not.exist');
    state().then(s=>{expect(s.requests).to.have.length(1);cy.wrap(s.requests[0].id).as('requestId');});
    open('secretary','/secretary/requests');cy.contains('button','Start processing').click();
    cy.contains('button',/^More$/).click();cy.contains('button','Prepare document').click();
    cy.get('[role="dialog"] input[type="file"]').selectFile('.cache/quality/report.pdf');cy.contains('button','Confirm').click();
    cy.get('[role="dialog"]').should('not.exist');cy.contains('button','Release to Patient').click();
    cy.contains('td','Released').should('be.visible');
    state().then(s=>{expect(s.requests[0].status).eq('Released');cy.wrap(s.requests[0].fileUrl).as('releasedUrl');});
    cy.get('@releasedUrl').then(url=>{requestAs('patient','GET',url.replace('/api/v1','')).its('status').should('eq',200);requestAs('other','GET',url.replace('/api/v1',''),undefined,false).its('status').should('eq',403);});
    open('patient','/patient/records');cy.contains('Released').scrollIntoView().should('be.visible');
  });
  it('secretary recovers a missed payment callback using the existing provider session',function(){
    requestAs('patient','POST','/payments/quotes',{doctorId:'doctor',clinicName:'General Clinic',patientId:'p'}).then(response=>{
      const quote=response.body.data;
      return requestAs('patient','POST','/appointments/',{patientId:'p',doctorId:'doctor',date:this.fixture.date,time:'09:00',type:'Consultation',quoteId:quote.id,acceptedPolicyVersion:quote.policyVersion});
    }).then(response=>{
      const booking=response.body.appointment;cy.wrap(booking).as('recoverBooking');
      return requestAs('secretary','PUT','/appointments/'+booking.id,{status:'confirmed',expectedRevision:booking.revision});
    }).then(response=>{
      const booking=response.body.appointment;
      return requestAs('patient','POST','/payments/checkout',{appointmentId:booking.id,quoteId:booking.quoteId,idempotencyKey:crypto.randomUUID()});
    });
    cy.get('@recoverBooking').then(b=>cy.request('POST',api+'/__quality/pay',{appointmentId:b.id,deferCallback:true}));
    state().then(s=>expect(s.appointment_payments).to.have.length(0));
    open('secretary','/secretary/payments');cy.contains('button','Manage payment').click();
    cy.intercept('POST','**/api/v1/payments/reconciliation/check').as('verifyPayment');
    cy.contains('button','Verify with PayMongo').click();
    cy.wait('@verifyPayment').its('response.body.data.checked').should('eq',true);
    cy.contains('[role="dialog"]','Verified payment').should('be.visible');
    state().then(s=>{expect(s.appointment_payments).to.have.length(1);expect(s.appointments[0].status).eq('confirmed');expect(s.appointment_payment_attempts).to.have.length(1);});
    cy.get('@recoverBooking').then(b=>requestAs('patient','POST','/payments/reconciliation/check',{appointmentId:b.id},false).its('status').should('eq',403));
  });
  it('administrator acknowledges a durable local incident without hiding the failure',()=>{
    cy.request('POST',api+'/__quality/monitor',{workerDown:true});
    open('admin','/admin');
    cy.get('[aria-label="Local operations and recovery"]').within(()=>{
      cy.contains('Calculation/document worker heartbeat missing').should('be.visible');cy.contains('button','Acknowledge').click();
      cy.contains('Acknowledged; issue remains active').should('be.visible');
    });
    requestAs('secretary','GET','/admin/operations/alerts',undefined,false).its('status').should('eq',403);
    cy.request('POST',api+'/__quality/monitor',{workerDown:false});
    cy.contains('button','Refresh alerts').click();cy.contains('No active incidents recorded.').should('be.visible');
  });
  it('real identities enforce patient ownership and clinical/admin role boundaries',()=>{
    requestAs('patient','GET','/patients/q',undefined,false).its('status').should('eq',403);
    requestAs('patient','GET','/admin/users',undefined,false).its('status').should('eq',403);
    requestAs('secretary','POST','/consultations/complete',{patientId:'p'},false).its('status').should('eq',403);
    requestAs('admin','POST','/consultations/complete',{patientId:'p'},false).its('status').should('eq',403);
    requestAs('admin','POST','/laboratory/does-not-exist/review',{expectedRevision:0,sourceCompared:true},false).its('status').should('eq',403);
    requestAs('patient','POST','/ai/feedback',{patientId:'p'},false).its('status').should('eq',403);
  });
});
