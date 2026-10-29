const api='http://127.0.0.1:5509';
let axeSource;
const evidence=[];
function login(role){cy.clearAllLocalStorage();cy.clearAllSessionStorage();cy.visit('/');cy.get('#login-email').type(role+'@quality.example.test');cy.get('#login-password').type('Quality-Test-123!',{log:false});cy.get('form button[type="submit"]').click();cy.location('pathname').should('not.eq','/');cy.get('h1').should('exist');}
function theme(mode){cy.window().then(async w=>{
 w.localStorage.setItem('theme',mode);w.document.documentElement.classList.toggle('dark',mode==='dark');w.dispatchEvent(new w.Event('ehr-theme-change'));
 // Wait for cascaded transitions too: child animations can start when a parent finishes.
 for(let round=0;round<20;round++){
  await new Promise(resolve=>w.requestAnimationFrame(()=>w.requestAnimationFrame(resolve)));
  w.getComputedStyle(w.document.body).color;w.document.querySelectorAll('button,a').forEach(el=>w.getComputedStyle(el).color);
  const animations=w.document.getAnimations().filter(a=>a.playState!=='finished'&&a.effect?.getTiming().iterations!==Infinity);
  if(!animations.length)return;
  await Promise.all(animations.map(a=>a.finished.catch(()=>{})));
 }
 throw new Error('Theme transitions did not settle before the accessibility audit');
});}
function layout(label){cy.document().then(doc=>{const width=doc.documentElement.clientWidth;const overflow=doc.documentElement.scrollWidth-width;expect(overflow,label+' page overflow').lte(1);const main=doc.querySelector('main');expect(main.scrollWidth-main.clientWidth,label+' main overflow').lte(2);});}
function audit(label){cy.window().then(async w=>{w.eval(axeSource);const result=await w.axe.run(w.document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}});const violations=result.violations.map(v=>({id:v.id,impact:v.impact,help:v.help,targets:v.nodes.map(n=>n.target),details:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}));evidence.push({label,violations,incomplete:result.incomplete.map(v=>v.id)});});}
const routes={
 doctor:['/dashboard','/dashboard/patients','/dashboard/consultations','/dashboard/orders','/dashboard/laboratories','/dashboard/appointments','/dashboard/requests','/dashboard/feedback','/dashboard/staff',...['overview','consultation','diagnostic-engine','assessment','orders','summary','follow-up'].map(s=>'/workspace/p/'+s)],
 patient:['/patient','/patient/appointments','/patient/orders','/patient/history','/patient/records','/patient/diagnosis','/patient/medications'],
 secretary:['/secretary','/secretary/patients','/secretary/appointments','/secretary/documents','/secretary/payments','/secretary/requests'],
 admin:['/admin','/admin/users','/admin/requests','/admin/feedback','/admin/audit-logs','/admin/payments'],
};
describe('Phase 4 accessible portal surfaces',()=>{
 before(()=>cy.readFile('security-tests/node_modules/axe-core/axe.min.js',{log:false}).then(s=>{axeSource=s;}));
 beforeEach(()=>cy.request({method:'POST',url:api+'/__quality/reset',body:{longNames:true},timeout:90000}));
 after(()=>{cy.writeFile('.cache/quality/phase4-accessibility.json',{scope:'Automated synthetic browser audit; manual screen-reader/device/usability acceptance pending',checks:evidence});cy.then(()=>expect(evidence.flatMap(check=>check.violations.filter(v=>['serious','critical'].includes(v.impact)).map(v=>({label:check.label,...v}))),'Serious/critical audit findings').deep.eq([]));});
 for(const [role,paths] of Object.entries(routes))it(role+' routes in both themes',()=>{
  login(role);cy.viewport(1280,800);
  for(const path of paths){cy.visit(path);cy.get('main h1').should('exist');
   cy.get('main').should(el=>expect(el.text()).not.match(/\bLoading\b/i));
   for(const mode of ['light','dark']){theme(mode);audit(role+' '+path+' '+mode);}
  }
 });
 for(const [role,path] of [['doctor','/workspace/p/summary'],['patient','/patient/appointments'],['secretary','/secretary/patients'],['admin','/admin/users']])it(role+' responsive and large-text layout',()=>{
  login(role);cy.visit(path);cy.get('main h1').should('exist');
  for(const width of [360,390,768,1280,1920]){cy.viewport(width,900);for(const mode of ['light','dark']){theme(mode);layout(role+' '+width+' '+mode);}}
  cy.viewport(640,450);cy.document().then(d=>{d.documentElement.dataset.textSize='larger';});layout(role+' 1280 at 200% equivalent CSS viewport and large text');
 });
 it('registration dialog keyboard focus, validation, dismiss and trigger restore',()=>{
  login('secretary');cy.visit('/secretary/patients');cy.viewport(390,844);
  cy.contains('button','Register patient').as('trigger').focus().click();cy.get('[role="dialog"]').should('be.visible');
  cy.focused().should('have.attr','id');audit('patient registration mobile');
  cy.get('[role="dialog"]').find('button[type="submit"]').click();cy.get('[role="dialog"] input:invalid').should('exist');
  cy.get('[role="dialog"] input').first().type('Synthetic name after validation');cy.get('[role="dialog"] input').first().should('have.value','Synthetic name after validation');
  cy.get('[aria-label="Close dialog"]').focus();cy.document().then(d=>d.dispatchEvent(new KeyboardEvent('keydown',{key:'Tab',shiftKey:true,bubbles:true,cancelable:true})));
  cy.focused().should('not.have.attr','aria-label','Close dialog');
  cy.document().then(d=>d.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true})));
  cy.get('[role="dialog"]').should('not.exist');cy.get('@trigger').should('be.focused');
 });
});
