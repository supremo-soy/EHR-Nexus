export const documentCategories = {laboratory: 'Laboratory report', imaging: 'Imaging report', other: 'Medical document'};
export function validatePatientDocument(file) {
  if (!file || !/\.(pdf|png|jpe?g|jfif|webp|bmp)$/i.test(file.name || '')) throw new Error('Choose a PDF, PNG, JPG/JFIF, WebP or BMP file.');
  if (file.size > 15 * 1024 * 1024) throw new Error('Choose a file no larger than 15 MB.');
  if (!file.size) throw new Error('This file is empty.');
}
export function documentReviewLabel(row) {
  if (row.replacedBy) return 'Replaced';
  if (row.awaitingDoctorRelease) return 'Results waiting for your doctor';
  if (row.state === 'verified' && row.verificationMethod === 'automatic') return 'Verified automatically';
  const state=row.documentReviewState || (row.state === 'verified' ? 'reviewed' : 'awaiting-review');
  return state === 'replacement-requested' ? 'Replacement requested' : state === 'reviewed' ? 'Reviewed by doctor' : 'Awaiting doctor review';
}
export function documentProcessingLabel(row) {
  const labels={'not-applicable':'Original document available','not-started':'Original available; extraction not started',queued:'Waiting for document reading',reading:'Reading document',extracted:'Document reading complete','partially-extracted':'Some fields need checking',failed:'Document reading failed; original remains available',skipped:'Document reading stopped; original remains available'};
  return labels[row.processingState] || (row.ocrProvenance ? 'Document reading complete' : 'Original available');
}
