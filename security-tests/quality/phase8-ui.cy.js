const api='http://127.0.0.1:5509';
const routes={doctor:'/dashboard/orders',secretary:'/secretary/patients',patient:'/patient/appointments',admin:'/admin/users'};
let axe;
const checks=[];
function settle(){cy.window().then(async w=>{for(let i=0;i<20;i++){await new Promise(r=>w.requestAnimationFrame(()=>w.requestAnimationFrame(r)));const a=w.document.getAnimations().filter(a=>a.playState!=='finished'&&a.effect?.getTiming().iterations!==Infinity);if(!a.length)return;await Promise.all(a.map(a=>a.finished.catch(()=>{})));}throw new Error('Animations did not settle');});}
describe('Phase 8 CSS build migration',()=>{
 before(()=>cy.readFile('security-tests/node_modules/axe-core/axe.min.js',{log:false}).then(s=>{axe=s;}));
 beforeEach(()=>cy.request({method:'POST',url:api+'/__quality/reset',body:{longNames:true},timeout:90000}));
 after(()=>cy.writeFile(`.cache/quality/phase8-${Cypress.expose('phase8Stage')}-accessibility.json`,{scope:'Synthetic browser checks',checks}));
 for(const [role,path] of Object.entries(routes))it(role+' desktop/mobile, light/dark, focus and status contrast',()=>{
  cy.clearAllLocalStorage();cy.clearAllSessionStorage();cy.visit('/');cy.get('#login-email').type(role+'@quality.example.test');cy.get('#login-password').type('Quality-Test-123!',{log:false});cy.get('form button[type="submit"]').click();cy.location('pathname').should('not.eq','/');
  cy.visit(path);cy.get('main h1').should('exist');cy.get('main').should(el=>expect(el.text()).not.match(/\bLoading\b/i));
  for(const width of [1280,390])for(const mode of ['light','dark']){
   cy.viewport(width,900);cy.window().then(w=>{w.localStorage.setItem('theme',mode);w.document.documentElement.classList.toggle('dark',mode==='dark');w.dispatchEvent(new w.Event('ehr-theme-change'));});settle();
   const label=`${role}-${width}-${mode}`;
   cy.document().then(doc=>{expect(doc.documentElement.scrollWidth-doc.documentElement.clientWidth,label+' overflow').lte(1);expect(doc.querySelector('main').scrollWidth-doc.querySelector('main').clientWidth,label+' main overflow').lte(2);});
   cy.get('main button:visible:not(:disabled)').first().focus().then($button=>{const style=getComputedStyle($button[0]);expect(style.outlineStyle,label+' focus outline').not.eq('none');expect(parseFloat(style.outlineWidth),label+' focus width').gte(2);});
   cy.window().then(async w=>{w.eval(axe);const result=await w.axe.run(w.document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}});const violations=result.violations.map(v=>({id:v.id,impact:v.impact,targets:v.nodes.map(n=>n.target)}));checks.push({label,violations,incomplete:result.incomplete.map(v=>v.id)});expect(violations.filter(v=>['serious','critical'].includes(v.impact)),label+' accessibility').deep.eq([]);});
   cy.screenshot(label,{capture:'viewport'});
  }
  if(role==='secretary'){
   cy.contains('button','Register patient').click();cy.get('[role="dialog"]').should('be.visible');cy.focused().should('have.attr','id');cy.screenshot('secretary-registration-dialog',{capture:'viewport'});
   cy.get('[aria-label="Close dialog"]').click();cy.get('[role="dialog"]').should('not.exist');cy.contains('button','Register patient').should('be.focused');
  }
 });
});
