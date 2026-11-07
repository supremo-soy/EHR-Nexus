# Doctor consultation mobile refactor

Only Android consultation sources and a focused Android test were edited. Web sources were read for reference.

| Web area | Android implementation |
| --- | --- |
| Workspace shell | Persistent patient context and seven-step selector; draft saving before section navigation |
| Overview | Allergy/problem context; expandable medical background and recorded measurements; refreshable signed history; Begin consultation |
| Clinical Notes | Current measurements; optional assessment, cardiovascular, and allergy groups; laboratory report loading and insertion; native styled note editors and seven web macros |
| AI support | Automatically starts the same debounced finding-based `/ai/correlate` analysis used by web, reuses and polls its existing task, shows matching loading/missing/no-match/ranked-result states, and retains the searchable 44-code local ICD-10 reference |
| Assessment & Plan | Styled Assessment and Plan editors and clinician diagnosis |
| Rx & labs | Separate lists and empty states; bottom-sheet medication and laboratory editors; lab edit support; unsigned Rx review preview |
| Summary | Read-only sections, note/order counts, missing-input messages, and navigation to source fields |
| Follow-up | Return intervals resolved using server clinic date; explicit dates retained for the existing signing command; available-slot requirement and Sign & finalize |

## Implementation files

- `WorkspaceEditorScreen.kt`: consultation sections, navigation, context, review blocks, and order sheets.
- `WorkspaceEditorState.kt`: saved navigation, historical consultation/lab loading, lab insertion, relative-date resolution, and prescription defaults.
- `WorkspaceNoteEditor.kt`: Android styled note editor, formatting actions, list insertion, macros, and system keyboard dictation support.
- `WorkspaceCoding.kt`: local coding reference and explicit insertion into Assessment.
- `WorkspaceMacros.kt`: copies of the seven existing web macros.
- `WorkspaceDraft.kt`: reject formatting-only required notes, including nonbreaking spaces.
- `WorkspaceRichNotesTest.kt`: required-note whitespace rejection and preservation of styled notes in the signing command.
- `DiagnosticAnalysisState.kt` and `DiagnosticAnalysisPanel.kt`: automatic web-equivalent finding analysis, task polling, and concise ranked-result presentation.

## Verification

The consultation visual refresh uses Android-only bordered surfaces, theme-based icon accents, a compact step introduction, separated Assessment/Plan/Diagnosis cards, padded review rows, and larger save/finalize actions. The new `ConsultationVisuals.kt` components are scoped to this workspace. Section navigation resets scroll position. No draft keys, API contracts, calculation rules, or signing validations were changed by the visual refresh.

Android debug Kotlin compilation and unit tests passed: 204 tests, zero failures or errors. Whitespace checks passed. The build emits existing warning categories (deprecated icons, unused values, nullable test inputs). No signed encounter was submitted during verification.

## Remaining visual verification and differences

- Phone/emulator visual and interaction verification has not been performed. Check keyboard placement, text selection, bottom sheets, and small-screen scrolling before acceptance.
- Voice input uses the device keyboard's dictation support rather than a separate recorder.
- Relative follow-up selections resolve to explicit dates to preserve the existing Android signing contract; their selected label becomes the specific-date choice.
- The mobile Rx preview is an unsigned order review, not a replica of the printable signed web document.
- Overview displays recorded measurements and expandable signed history rather than the web trend chart; optional overview AI summaries were not added.
- AI Support uses the same server analysis endpoint and current-note inputs as web. The mobile layout differs, and its detailed correction/feedback controls retain the native workflow.

These differences should remain visible during acceptance rather than be treated as verified web parity.
