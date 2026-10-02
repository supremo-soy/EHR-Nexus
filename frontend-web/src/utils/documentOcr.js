/**
 * EHR Nexus - Smart Document & Photo OCR Engine
 * Extracts text from PDF documents, image files (.png, .jpg, .jpeg, .webp), and plain text.
 */

import { createWorker } from 'tesseract.js';

/**
 * Extract text from an uploaded image file using Tesseract OCR.
 * @param {File|Blob} imageFile 
 * @param {Function} onProgress Optional progress callback ({ progress: 0-100, status: string })
 * @returns {Promise<string>} Extracted text
 */
export async function extractTextFromImage(imageFile, onProgress = null) {
  const worker = await createWorker('eng', 1, {
    logger: m => {
      if (onProgress && m.status === 'recognizing text') {
        onProgress({
          progress: Math.round((m.progress || 0) * 100),
          status: 'Recognizing text from image...'
        });
      } else if (onProgress && m.status) {
        onProgress({
          progress: 10,
          status: `Initializing OCR engine (${m.status})...`
        });
      }
    }
  });

  try {
    const ret = await worker.recognize(imageFile);
    await worker.terminate();
    return ret.data.text || '';
  } catch (err) {
    console.error('Image OCR error:', err);
    try { await worker.terminate(); } catch (e) {}
    const errMsg = (err && (err.message || err.error || (typeof err === 'string' ? err : ''))) || 'Image format or data could not be parsed by OCR engine';
    throw new Error(`Failed to read image document: ${errMsg}`);
  }
}

/**
 * Extract text from a PDF file using PDF.js
 * @param {File|Blob} pdfFile 
 * @param {Function} onProgress Optional progress callback
 * @returns {Promise<string>} Extracted text
 */
export async function extractTextFromPdf(pdfFile, onProgress = null) {
  try {
    if (onProgress) onProgress({ progress: 20, status: 'Loading PDF document...' });
    
    const pdfjsLib = await import('pdfjs-dist');
    // Set standard worker source if available or use legacy mode
    if (!pdfjsLib.GlobalWorkerOptions.workerSrc) {
      pdfjsLib.GlobalWorkerOptions.workerSrc = `https://cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjsLib.version || '4.0.379'}/pdf.worker.min.mjs`;
    }

    const arrayBuffer = await pdfFile.arrayBuffer();
    const loadingTask = pdfjsLib.getDocument({ data: arrayBuffer });
    const pdf = await loadingTask.promise;
    
    let fullText = '';
    const numPages = pdf.numPages;

    for (let pageNum = 1; pageNum <= numPages; pageNum++) {
      if (onProgress) {
        onProgress({
          progress: Math.round(20 + ((pageNum / numPages) * 75)),
          status: `Extracting page ${pageNum} of ${numPages}...`
        });
      }
      const page = await pdf.getPage(pageNum);
      const textContent = await page.getTextContent();
      const pageText = textContent.items.map(item => item.str).join(' ');
      fullText += `--- Page ${pageNum} ---\n` + pageText + '\n\n';
    }

    if (onProgress) onProgress({ progress: 100, status: 'Extraction complete!' });
    return fullText.trim();
  } catch (err) {
    console.warn('PDF.js extraction failed, falling back to text stream reading:', err);
    // Fallback: try basic text reading
    return await extractTextFromTextFile(pdfFile);
  }
}

/**
 * Extract text from plain text or CSV file.
 * @param {File|Blob} textFile 
 * @returns {Promise<string>}
 */
export async function extractTextFromTextFile(textFile) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = (e) => resolve(e.target.result || '');
    reader.onerror = (e) => reject(new Error('Failed to read text file'));
    reader.readAsText(textFile);
  });
}

/**
 * Master parser that automatically detects file type and extracts clinical text.
 * @param {File} file 
 * @param {Function} onProgress Optional progress callback
 * @returns {Promise<string>} Extracted text
 */
export async function parseDocumentFile(file, onProgress = null) {
  if (!file) throw new Error('No file provided');

  const fileType = (file.type || '').toLowerCase();
  const fileName = (file.name || '').toLowerCase();

  // 1. PDF Document
  if (fileType === 'application/pdf' || fileName.endsWith('.pdf')) {
    return await extractTextFromPdf(file, onProgress);
  }

  // 2. Image formats (.png, .jpg, .jpeg, .webp, .bmp, .tiff)
  if (fileType.startsWith('image/') || /\.(png|jpe?g|webp|bmp|tiff)$/i.test(fileName)) {
    return await extractTextFromImage(file, onProgress);
  }

  // 3. Plain Text / CSV / Log
  return await extractTextFromTextFile(file);
}
