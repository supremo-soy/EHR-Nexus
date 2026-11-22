// What each AI-assisted feature does, how it can be wrong, and what the user must do.
// Shown next to the feature so the limits are stated where the output is used.
export const AI_NOTICES = {
  ocr: {
    title: 'Read automatically (OCR): check before verifying',
    text: 'The reader can miss or misread values, units, decimal points, reference ranges or names, especially on blurred, tilted, handwritten or multi-page reports. Compare every value with the original page before you verify it.',
  },
  diagnosis: {
    title: 'AI suggestions, not a diagnosis',
    text: 'Suggestions come from patterns in the notes, vitals and lab results entered for this visit. They can be wrong or incomplete, may favour common conditions, miss rare or atypical ones, and cannot examine the patient. The diagnosis is your decision.',
  },
  interactions: {
    title: 'Automatic safety check: no alert does not mean safe',
    text: 'Interaction and allergy checks use a built-in drug reference (including DDInter) that can be incomplete or out of date, and depend on the allergy and medication history recorded. Use your clinical judgment for every prescription.',
  },
  patientUpload: {
    title: 'How your document is read',
    text: 'The clinic uses automatic reading (OCR) to copy results from your document. It can make mistakes, so results are added to your record only when two separate readings agree and the name on the report matches yours, or after a doctor checks them against your original.',
    patient: true,
  },
};

// The clinic-wide statement shown under every notice for staff.
export const AI_PRINCIPLES = [
  ['Assistive only', 'AI output is a suggestion that a doctor reviews before it is used. One exception: lab results that two independent readers agree on, from a report whose patient name matches the record, are verified automatically and are always labelled “Verified automatically”.'],
  ['It can be wrong', 'Automatic reading can misread documents, and suggestions can miss conditions, especially rare ones, unusual presentations, incomplete notes or groups under-represented in the data it was built from.'],
  ['The doctor decides', 'The final diagnosis and every prescription are the signing doctor’s decision and responsibility, including how any lab result, automatically verified or not, is used.'],
  ['Private by design', 'AI runs on the clinic’s own server. No patient data is sent to outside AI companies (Data Privacy Act, RA 10173).'],
  ['Shows its reasons', 'Suggestions list the findings they are based on. A confidence figure is an estimate, not the chance of being right.'],
  ['Checked over time', 'Doctors record whether suggestions were right in AI Feedback Review, so accuracy can be monitored and problems found.'],
  ['Patients are told', 'Patients are informed when automatic reading is used on their documents.'],
];
