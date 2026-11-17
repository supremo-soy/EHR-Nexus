import {afterEach,beforeEach,expect,test,vi} from 'vitest';
import React,{act} from '../frontend-web/node_modules/react/index.js';
import {createRoot} from '../frontend-web/node_modules/react-dom/client.js';
import {photoMetrics,photoProblems,isPhoto,PHOTO_LIMITS} from '../frontend-web/src/utils/photoQuality.js';

const mocks=vi.hoisted(()=>({quality:vi.fn(),orders:vi.fn(),upload:vi.fn(),submit:vi.fn()}));
vi.mock('../frontend-web/src/utils/photoQuality.js',async original=>({...await original(),checkPhotoQuality:mocks.quality}));
vi.mock('../frontend-web/src/services/api',()=>({FrontendAPI:{getOrders:mocks.orders,uploadFile:mocks.upload,submitPatientDocument:mocks.submit,getUploadScan:vi.fn(),getUploadPreview:vi.fn()}}));
import PatientDocumentUpload from '../frontend-web/src/components/labs/PatientDocumentUpload.jsx';

// Synthetic "printed text": dark strokes on a light page, then optional box blur.
function page({width=1000,height=600,ink=20,paper=240,blur=0}={}){
  let gray=new Float32Array(width*height).fill(paper);
  for(let line=40;line<height-40;line+=40)for(let x=60;x<width-60;x++)if(x%14<8)for(let y=line;y<line+14;y++)if((x+y)%5<3)gray[y*width+x]=ink;
  for(let pass=0;pass<blur;pass++){const next=new Float32Array(gray);for(let y=1;y<height-1;y++)for(let x=1;x<width-1;x++){let s=0;for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++)s+=gray[(y+dy)*width+x+dx];next[y*width+x]=s/9;}gray=next;}
  return {gray,width,height};
}
const problems=(options,size={width:3000,height:4000})=>{const p=page(options);return photoProblems(photoMetrics(p.gray,p.width,p.height),size).map(item=>item.code);};

test('a sharp, well-lit page passes and a blurred copy of it is flagged',()=>{
  expect(problems()).toEqual([]);
  expect(problems({blur:6})).toEqual(['blurry']);
});
test('dark, faint and small photos are flagged with plain guidance to choose a clearer photo',()=>{
  expect(problems({ink:5,paper:60})).toContain('dark');
  expect(problems({ink:228,paper:240})).toEqual(['faint']);
  expect(problems({},{width:640,height:480})).toEqual(['small']);
  const [problem]=photoProblems({brightness:200,contrast:30,sharpness:0.1},{width:3000,height:4000});
  expect(problem.message).toMatch(/blurry.*choose a sharper photo/i);
  expect(PHOTO_LIMITS.sharpness).toBeGreaterThan(0);
});
test('only images are checked; PDFs are not photos',()=>{
  expect(isPhoto(new File(['x'],'report.jpg',{type:'image/jpeg'}))).toBe(true);
  expect(isPhoto(new File(['x'],'report.pdf',{type:'application/pdf'}))).toBe(false);
});

let host,root;
beforeEach(()=>{globalThis.React=React;globalThis.IS_REACT_ACT_ENVIRONMENT=true;vi.clearAllMocks();mocks.orders.mockResolvedValue([]);host=document.createElement('div');document.body.append(host);root=createRoot(host);});
afterEach(async()=>{await act(async()=>root.unmount());host.remove();});
const button=label=>[...document.querySelectorAll('button')].find(node=>node.textContent.trim()===label);
const choose=name=>act(async()=>{const node=document.querySelector('[aria-label="Choose patient document"]');Object.defineProperty(node,'files',{configurable:true,value:[new File(['synthetic'],name,{type:'image/jpeg'})]});node.dispatchEvent(new Event('change',{bubbles:true}));});

test('a blurry photo pauses submission until the person chooses another photo or continues',async()=>{
  mocks.quality.mockResolvedValue({problems:[{code:'blurry',message:'The photo looks blurry. Choose a sharper photo of the report.'}]});
  await act(async()=>root.render(React.createElement(PatientDocumentUpload,{onClose:vi.fn(),onSuccess:vi.fn()})));
  await choose('blurry.jpg');
  const warning=document.querySelector('[aria-label="Photo quality warning"]');
  expect(warning.textContent).toContain('This photo may be hard to read');
  expect(warning.textContent).toContain('The photo looks blurry');
  expect(button('Submit for doctor review').disabled).toBe(true);
  expect(button('Choose another photo')).toBeDefined();
  await act(async()=>button('Use this photo anyway').click());
  expect(button('Submit for doctor review').disabled).toBe(false);
  expect(document.body.textContent).toContain('You chose to use this photo anyway.');
});
test('a clear photo shows no warning and choosing a new file clears an old warning',async()=>{
  mocks.quality.mockResolvedValueOnce({problems:[{code:'dark',message:'The photo is too dark. Choose a brighter photo of the report.'}]}).mockResolvedValueOnce({problems:[]});
  await act(async()=>root.render(React.createElement(PatientDocumentUpload,{onClose:vi.fn(),onSuccess:vi.fn()})));
  await choose('dark.jpg');
  expect(document.querySelector('[aria-label="Photo quality warning"]')).not.toBeNull();
  await choose('clear.jpg');
  expect(document.querySelector('[aria-label="Photo quality warning"]')).toBeNull();
  expect(button('Submit for doctor review').disabled).toBe(false);
});
