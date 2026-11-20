# Patient overview module recovery

The screenshot shows a frontend JavaScript module download failure, before the overview component could render. The source file exists and is included in the production build. The exact original network/cache failure could not be reproduced from the screenshot.

Live verification confirmed:

- The user's frontend is listening on IPv6 localhost (`::1:5173`); the backend listens on `127.0.0.1:5000`.
- `http://localhost:5173/src/pages/workspace/WorkspaceOverview.jsx` returned HTTP 200 with JavaScript.
- Every direct import referenced by that transformed module returned HTTP 200.
- Backend health returned HTTP 200.
- Existing services were left running. No new production service was started or existing process stopped. An initial restricted socket probe incorrectly reported closed ports; the elevated listener/HTTP checks corrected that finding.

## Changes

The router now uses a readable recovery screen instead of React Router's default developer exception page. Each workspace leaf route has its own recovery boundary so a failed child page keeps the parent workspace, draft and encounter context mounted. The top-level React fallback also uses this screen instead of exposing exception text and component stacks.

Recovery recognizes module download errors, generic rendering failures and not-found/access failures. It does not refresh automatically. With no unsaved workspace edits, Reload page reloads the current address. With dirty/saving draft state, it instead offers Save draft and reload and Return to clinical notes. Draft conflicts, unrecovered drafts and in-progress saves disable saving. A failed or stale save never triggers reload. Returning to notes retains the current encounter query string.

Reloading the current browser page refreshes its failed module load. The recovery change does not claim to repair an unavailable server, firewall problem or future broken source module by itself; those conditions still require resolving their cause.

## Verification

- 27 frontend checks passed across recovery, clinical drafts, account-bound draft requests and navigation/UI protection.
- Targeted ESLint passed with no warnings or errors.
- Production build passed and includes the overview module.
- Browser verification dynamically loaded the actual WorkspaceOverview component with synthetic data. A simulated child-module failure displayed the new recovery screen while retaining its parent workspace; returning to notes and reopening overview succeeded.
- Captures: `.cache/overview-module-loaded.png` and `.cache/overview-module-recovery.png`.
- The isolated preview used its own dependency cache. Temporary files/server/tab were cleaned up. No live patient records were changed; the signed-in Chrome account was not accessed through automation.

On the existing patient page, use Ctrl+Shift+R once to refresh the app and clear the failed module load. If an unsaved-notes prompt appears, keep the tab open and save/review the draft before reloading.
