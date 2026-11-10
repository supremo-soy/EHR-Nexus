import {defineConfig} from '../../frontend-web/node_modules/vite/dist/node/index.js';
import react from '../../frontend-web/node_modules/@vitejs/plugin-react/dist/index.js';
import tailwindcss from '../../frontend-web/node_modules/@tailwindcss/vite/dist/index.mjs';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=fileURLToPath(new URL('../../frontend-web/',import.meta.url));
export default defineConfig({
  root, plugins:[react(),tailwindcss()], envDir:false,
  define:{'import.meta.env.VITE_API_URL':JSON.stringify('/api/v1')},
  cacheDir:path.resolve(root,'../.cache/quality/vite'),
  resolve:{dedupe:['firebase','@firebase/app','@firebase/auth','@firebase/firestore','@firebase/component','@firebase/util'],alias:[
    {find:'firebase/app',replacement:path.join(root,'node_modules/firebase/app/dist/index.mjs')},
    {find:'firebase/auth',replacement:path.join(root,'node_modules/firebase/auth/dist/index.mjs')},
    {find:'firebase/firestore',replacement:path.join(root,'node_modules/firebase/firestore/dist/index.mjs')},
    {find:/^(?:\.\.\/)+lib\/firebase(?:Store)?(?:\.js)?$/,replacement:path.resolve(root,'../security-tests/quality/firebase.js')}
  ]},
  server:{host:'127.0.0.1',port:5189,strictPort:true,fs:{allow:[path.dirname(root)]},proxy:{'/api':{target:'http://127.0.0.1:5509'}}},
});
