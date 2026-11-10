import base from './cypress.config.mjs';
import {fileURLToPath} from 'node:url';
import {writeFileSync} from 'node:fs';
export default {...base,retries:{runMode:1,openMode:0},e2e:{...base.e2e,specPattern:fileURLToPath(new URL('ui.cy.js',import.meta.url)),
 setupNodeEvents(on){on('after:run',r=>writeFileSync(fileURLToPath(new URL('../../.cache/quality/phase4-ui-run.json',import.meta.url)),JSON.stringify({schemaVersion:2,scope:'Synthetic browser accessibility/layout; not human screen-reader or usability acceptance',checkedAt:new Date().toISOString(),passed:r.totalPassed,failed:r.totalFailed,pending:r.totalPending,skipped:r.totalSkipped,durationMs:r.totalDuration,retriedTests:(r.runs||[]).flatMap(run=>run.tests||[]).filter(test=>(test.attempts?.length||0)>1).map(test=>({title:test.title,attempts:test.attempts.length}))},null,2)+'\n'));}}};
