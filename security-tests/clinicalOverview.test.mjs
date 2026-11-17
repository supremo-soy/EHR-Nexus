import { beforeEach, afterEach, expect, test, vi } from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {MemoryRouter,useLocation} from 'react-router-dom';
const mocks=vi.hoisted(()=>({user:{uid:'private-doctor-a',displayName:'Old name'},sessionBlocked:false,read:vi.fn()}));
vi.mock('../frontend-web/src/context/AuthContext',()=>({useAuth:()=>({currentUser:mocks.user,sessionBlocked:mocks.sessionBlocked,userProfile:{name:'Saved Doctor Name'}})}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getDashboardData:mocks.read}}));
import DoctorDashboard from '../frontend-web/src/pages/DoctorDashboard.jsx';
import PatientVolumeChart from '../frontend-web/src/components/dashboard/PatientVolumeChart.jsx';
import AiInsightsPanel from '../frontend-web/src/components/dashboard/AiInsightsPanel.jsx';
const days=values=>values.map((patients,i)=>({date:'2026-10-'+String(8+i).padStart(2,'0'),name:'Oct '+(8+i),patients}));
const alert=(i,kind='orders')=>({id:'private-item-'+i,href:kind==='results'?'/dashboard/laboratories':'/dashboard/orders',title:kind==='results'?'Result awaiting review':'Pending order',patient:'Sample Patient '+i,message:kind==='results'?'ocr_extracted':'Prescription',time:'2026-10-'+String(10+i).padStart(2,'0')});
const dashboard=()=>({clinicDate:'2026-10-14',timezone:'Asia/Manila',scope:'Your care records',chartMetric:'Unique patients with signed consultations per clinic day',stats:Object.fromEntries(['appointments','consultations','labResults','activePatients'].map((name,i)=>[name,{value:String(i),trend:null,trendValue:null}])),upNext:[],recentPatients:[],alerts:[alert(1,'results'),...Array.from({length:5},(_,i)=>alert(i+2))],chartData:days([0,1,2,0,3,1,0]),previousChartData:days([1,0,1,0,0,0,0])});
let host,root;
function Path(){return React.createElement('p',{id:'path'},useLocation().pathname);}
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.user={uid:'private-doctor-a',displayName:'Old name'};mocks.sessionBlocked=false;mocks.read.mockResolvedValue(dashboard());host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();vi.restoreAllMocks();});
const render=(Component=DoctorDashboard,props={})=>act(async()=>root.render(React.createElement(MemoryRouter,{initialEntries:['/dashboard']},React.createElement(Component,props),React.createElement(Path))));
const button=name=>[...host.querySelectorAll('button,[role="button"]')].find(n=>n.getAttribute('aria-label')===name||n.textContent.trim()===name);
const click=name=>act(async()=>button(name).click());
async function change(selector,value){await act(async()=>{const node=host.querySelector(selector);const proto=node.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(node,value);node.dispatchEvent(new Event(node.tagName==='SELECT'?'change':'input',{bubbles:true}));});}
test('doctor stats have neutral surfaces with the original icon colors and working navigation',async()=>{
  await render();expect(host.textContent).toContain('Saved Doctor Name');expect(host.textContent).not.toContain('Welcome back, Old name');
  const cards=[...host.querySelectorAll('[role="button"]')];expect(cards).toHaveLength(4);
  for(const card of cards){expect(card.className).toContain('bg-white');expect(card.className).not.toContain('gradient');}
  for(const color of ['blue','purple','emerald','amber'])expect(host.querySelector('.text-'+color+'-600')).not.toBeNull();
  await click('Documents Awaiting Review: 2');expect(host.querySelector('#path').textContent).toBe('/dashboard/laboratories');
});
test('chart preserves daily counts and honest summaries across period changes',async()=>{
  await render(PatientVolumeChart,{data:days([0,1,2,0,3,1,0]),previousData:days([1,0,1,0,0,0,0])});
  expect(host.querySelector('[aria-label="Activity summary"]').textContent).toContain('Daily average 1.0');
  expect(host.textContent).toContain('Peak day 3');expect(host.textContent).toContain('same patient may appear on different days');
  const counts=()=>[...host.querySelectorAll('tbody td')].map(cell=>Number(cell.textContent));
  expect(counts()).toEqual([0,1,2,0,3,1,0]);
  await change('select','previous');expect(counts()).toEqual([1,0,1,0,0,0,0]);
  expect(host.querySelector('[aria-label="Activity summary"]').textContent).toContain('Daily average 0.3');
});
test('zero activity is a compact empty state with zero daily counts, not a flat graph',async()=>{
  await render(PatientVolumeChart,{data:days([0,0,0,0,0,0,0])});expect(host.textContent).toContain('No signed visits in this period');expect(host.querySelector('.recharts-responsive-container')).toBeNull();expect(host.querySelectorAll('tbody tr')).toHaveLength(7);
});
test('unavailable chart counts stay unknown instead of silently becoming zero',async()=>{
  await render(PatientVolumeChart,{data:days([1,null,0])});expect(host.textContent).toContain('Not available');expect(host.querySelector('[aria-label="Activity summary"]')).toBeNull();
});
test('review worklist prioritizes results, hides pipeline labels, formats dates and pages four rows',async()=>{
  await render(AiInsightsPanel,{alerts:[...Array.from({length:5},(_,i)=>alert(i)),alert(6,'results')]});
  const links=()=>[...host.querySelectorAll('li a')];expect(links()).toHaveLength(4);expect(links()[0].textContent).toContain('Document awaiting review');
  expect(links()[0].textContent).toContain('Laboratory result');expect(links()[0].textContent).toContain('Oct 16, 2026');
  expect(host.textContent).not.toContain('ocr_extracted');expect(host.textContent).not.toContain('private-item');
  await click('Next worklist page');expect(links()).toHaveLength(2);
  await click('Show documents worklist items');expect(links()).toHaveLength(1);
  await act(async()=>links()[0].click());expect(host.querySelector('#path').textContent).toBe('/dashboard/laboratories');
});
test('worklist category and text filters can be cleared without inventing items',async()=>{
  await render(AiInsightsPanel,{alerts:[alert(1,'results'),alert(2)]});await click('Show orders worklist items');expect(host.querySelectorAll('li')).toHaveLength(1);
  await change('input[type="search"]','missing');expect(host.textContent).toContain('No matching review items');await click('Clear worklist filters');expect(host.querySelectorAll('li')).toHaveLength(2);
});
test('empty worklist is actionable and has no fabricated tasks',async()=>{await render(AiInsightsPanel);expect(host.textContent).toContain('Nothing waiting for review');expect(host.querySelectorAll('li')).toHaveLength(0);expect(host.querySelector('a[href="/dashboard/orders"]')).not.toBeNull();});
test('unrecognized links and identifier-shaped patient labels are not exposed',async()=>{await render(AiInsightsPanel,{alerts:[alert(1,'results'),{...alert(2),href:'https://example.test/private'},{...alert(3),patient:'sAJteNsRp0ZHRWcagdBqw0TRJri2'}]});expect(host.querySelectorAll('li')).toHaveLength(2);expect(host.textContent).toContain('Patient name unavailable');expect(host.textContent).not.toContain('sAJteNsRp0ZHRWcagdBqw0TRJri2');});
test('refresh failures preserve the previously loaded overview and offer retry',async()=>{await render();mocks.read.mockRejectedValueOnce(new Error('Unavailable'));await click('Refresh clinical overview');expect(host.querySelector('[role="alert"]').textContent).toContain('Previously loaded');expect(button('Active Patients: 3')).toBeTruthy();});
test('switching doctors ignores delayed dashboard results for the previous account',async()=>{let finish;mocks.read.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve;}));await render();mocks.user={uid:'private-doctor-b'};const current=dashboard();current.stats.activePatients.value='99';mocks.read.mockResolvedValue(current);await render();await act(async()=>finish(dashboard()));expect(button('Active Patients: 99')).toBeTruthy();expect(button('Active Patients: 3')).toBeUndefined();});

test('an empty overview updates when the same doctor returns to the tab', async () => {
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
  const empty = dashboard();
  empty.stats.activePatients.value = '0';
  mocks.read.mockResolvedValueOnce(empty);
  await render();
  expect(button('Active Patients: 0')).toBeTruthy();
  // Returning to the tab refreshes at most once a minute, to limit database reads.
  const start = Date.now(); const clock = vi.spyOn(Date, 'now');
  clock.mockReturnValue(start + 30_000);
  await act(async () => window.dispatchEvent(new Event('focus')));
  expect(mocks.read).toHaveBeenCalledTimes(1);
  clock.mockReturnValue(start + 61_000);
  await act(async () => window.dispatchEvent(new Event('focus')));
  expect(button('Active Patients: 3')).toBeTruthy();
  expect(mocks.read).toHaveBeenCalledTimes(2);
  clock.mockRestore();
});

test('confirming the existing session refreshes the overview without signing out', async () => {
  vi.spyOn(document, 'hidden', 'get').mockReturnValue(false);
  await render();
  mocks.sessionBlocked = true;
  await render();
  await act(async () => window.dispatchEvent(new Event('focus')));
  expect(mocks.read).toHaveBeenCalledTimes(1);
  mocks.sessionBlocked = false;
  await render();
  expect(mocks.read).toHaveBeenCalledTimes(2);
});
