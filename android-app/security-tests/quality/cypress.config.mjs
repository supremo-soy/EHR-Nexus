import {fileURLToPath} from 'node:url';
import {writeFileSync} from 'node:fs';
export default {
  video:false,numTestsKeptInMemory:0,experimentalMemoryManagement:true,
  screenshotsFolder:fileURLToPath(new URL('../../.cache/quality/screenshots',import.meta.url)),
  e2e:{baseUrl:'http://127.0.0.1:5189',supportFile:false,
    setupNodeEvents(on){on('after:run',results=>writeFileSync(fileURLToPath(new URL('../../.cache/quality/journeys-report.json',import.meta.url)),JSON.stringify({schemaVersion:1,evidence:'local synthetic actual API/Auth/Firestore; provider transport simulated',checkedAt:new Date().toISOString(),browser:results.browserName,totalTests:results.totalTests,totalPassed:results.totalPassed,totalFailed:results.totalFailed,totalPending:results.totalPending,totalSkipped:results.totalSkipped,durationMs:results.totalDuration},null,2)+'\n'));},
    specPattern:fileURLToPath(new URL('journeys.cy.js',import.meta.url)),
    defaultCommandTimeout:15000,requestTimeout:15000,viewportWidth:1280,viewportHeight:800},
};
