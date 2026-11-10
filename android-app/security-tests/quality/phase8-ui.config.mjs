import base from './cypress.config.mjs';
import {fileURLToPath} from 'node:url';
import {writeFileSync} from 'node:fs';
const stage=process.env.EHR_PHASE8_STAGE==='before'?'before':'after';
export default {...base,retries:0,expose:{phase8Stage:stage},
 screenshotsFolder:fileURLToPath(new URL(`../../.cache/quality/phase8/${stage}/screenshots`,import.meta.url)),
 e2e:{...base.e2e,specPattern:fileURLToPath(new URL('phase8-ui.cy.js',import.meta.url)),
 setupNodeEvents(on){on('after:run',r=>writeFileSync(fileURLToPath(new URL(`../../.cache/quality/phase8-${stage}-ui.json`,import.meta.url)),JSON.stringify({schemaVersion:1,scope:'Synthetic four-role browser CSS migration checks; human/device acceptance separate',stage,passed:r.totalPassed,failed:r.totalFailed,skipped:r.totalSkipped,pending:r.totalPending,durationMs:r.totalDuration},null,2)+'\n'));}}};
