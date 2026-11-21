import {beforeEach,expect,test,vi} from 'vitest';
const mocks=vi.hoisted(()=>({temporary:{name:'synthetic-invitation'},isolated:{name:'isolated-auth'},main:{currentUser:{uid:'already-signed-in'}},initialize:vi.fn(),initializeAuth:vi.fn(),signin:vi.fn(),signout:vi.fn(),remove:vi.fn(),request:vi.fn(),checked:vi.fn(),connect:vi.fn()}));
vi.mock('firebase/app',()=>({initializeApp:mocks.initialize,deleteApp:mocks.remove}));
vi.mock('firebase/auth',()=>({initializeAuth:mocks.initializeAuth,inMemoryPersistence:'synthetic-memory',signInWithEmailAndPassword:mocks.signin,signOut:mocks.signout,connectAuthEmulator:mocks.connect}));
vi.mock('../frontend-web/src/lib/firebase',()=>({default:{options:{projectId:'synthetic-demo'}},auth:mocks.main}));
vi.mock('../frontend-web/src/services/transport',()=>({BASE_URL:'http://127.0.0.1:5509/api/v1',requestJson:mocks.request,checkedJson:mocks.checked}));
import {activateSecretary} from '../frontend-web/src/services/secretaryActivation';
beforeEach(()=>{vi.clearAllMocks();mocks.initialize.mockReturnValue(mocks.temporary);mocks.initializeAuth.mockReturnValue(mocks.isolated);mocks.signout.mockResolvedValue();mocks.remove.mockResolvedValue();mocks.signin.mockResolvedValue({user:{getIdToken:async()=> 'synthetic-isolated-token'}});mocks.request.mockResolvedValue({ok:true});mocks.checked.mockResolvedValue({state:'active'});});
test('activation uses isolated in-memory authentication and sends no password to the application API',async()=>{
 await activateSecretary({email:' invited@example.test ',password:'synthetic-password',invitationId:'synthetic-invitation',token:'synthetic-proof'});
 expect(mocks.initializeAuth).toHaveBeenCalledWith(mocks.temporary,{persistence:'synthetic-memory'});expect(mocks.signin).toHaveBeenCalledWith(mocks.isolated,'invited@example.test','synthetic-password');
 const [url,options]=mocks.request.mock.calls[0];expect(url).toContain('/secretary-invitations/activate');expect(JSON.parse(options.body)).toEqual({invitationId:'synthetic-invitation',token:'synthetic-proof'});expect(options.headers.Authorization).toBe('Bearer synthetic-isolated-token');
 expect(mocks.signout).toHaveBeenCalledWith(mocks.isolated);expect(mocks.remove).toHaveBeenCalledWith(mocks.temporary);expect(mocks.main.currentUser.uid).toBe('already-signed-in');
});
test('failed setup still destroys isolated authentication without signing out the current portal account',async()=>{
 mocks.signin.mockRejectedValueOnce(new Error('synthetic signin failure'));
 await expect(activateSecretary({email:'invited@example.test',password:'synthetic-password'})).rejects.toThrow('synthetic signin failure');
 expect(mocks.request).not.toHaveBeenCalled();expect(mocks.signout).toHaveBeenCalledWith(mocks.isolated);expect(mocks.remove).toHaveBeenCalledWith(mocks.temporary);expect(mocks.main.currentUser.uid).toBe('already-signed-in');
});
test('doctor activation sends PTR and mobile; patient activation sends the birth date',async()=>{
 await activateSecretary({email:'doc@example.test',password:'synthetic-password',invitationId:'i',token:'t',specialty:'IM',prcNumber:'1',ptrNumber:'2',phone:'0917 555 0101'},'doctor');
 expect(JSON.parse(mocks.request.mock.calls[0][1].body)).toEqual({invitationId:'i',token:'t',specialty:'IM',prcNumber:'1',ptrNumber:'2',phone:'0917 555 0101'});
 mocks.request.mockClear();
 await activateSecretary({email:'p@example.test',password:'synthetic-password',invitationId:'i',token:'t',birthDate:'1990-05-01'},'patient');
 expect(JSON.parse(mocks.request.mock.calls[0][1].body)).toEqual({invitationId:'i',token:'t',birthDate:'1990-05-01'});
});
