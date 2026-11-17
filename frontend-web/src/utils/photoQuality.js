// Upload-time photo check for lab reports. Advisory only: the person can
// always continue. Thresholds were calibrated against automatic-reading
// results on generated report photos (security-tests/quality). Below them,
// the reader accepted little or nothing.
export const PHOTO_LIMITS = Object.freeze({minSide: 700, sharpness: 0.45, brightness: 85, contrast: 8});
const SAMPLE_WIDTH = 1000;
const TILE = 32;

export const PHOTO_PROBLEMS = Object.freeze({
  blurry: 'The photo looks blurry. Choose a sharper photo of the report.',
  dark: 'The photo is too dark. Choose a brighter photo of the report.',
  faint: 'The text looks faint. Choose a photo with clearer text, without glare or shadows.',
  small: 'The photo is too small to read reliably. Choose a larger photo where the report fills the picture.',
});

// gray: luminance values (0-255), row-major, width*height, already scaled to SAMPLE_WIDTH.
export function photoMetrics(gray, width, height) {
  let sum = 0;
  for (let i = 0; i < gray.length; i++) sum += gray[i];
  const brightness = sum / gray.length;
  let squares = 0;
  for (let i = 0; i < gray.length; i++) squares += (gray[i] - brightness) ** 2;
  const contrast = Math.sqrt(squares / gray.length);
  // Mean absolute Laplacian per tile; sharpness uses the 10% most detailed
  // tiles so blank margins do not dilute it, then divides by contrast so a
  // dim but sharp photo is not mistaken for a blurry one.
  const tiles = [];
  for (let ty = 1; ty + TILE < height - 1; ty += TILE) {
    for (let tx = 1; tx + TILE < width - 1; tx += TILE) {
      let total = 0;
      for (let y = ty; y < ty + TILE; y++) {
        const row = y * width;
        for (let x = tx; x < tx + TILE; x++) {
          const i = row + x;
          total += Math.abs(gray[i - 1] + gray[i + 1] + gray[i - width] + gray[i + width] - 4 * gray[i]);
        }
      }
      tiles.push(total / (TILE * TILE));
    }
  }
  tiles.sort((a, b) => b - a);
  const top = tiles.slice(0, Math.max(1, Math.floor(tiles.length / 10)));
  const detail = top.length ? top.reduce((a, b) => a + b, 0) / top.length : 0;
  return {brightness, contrast, sharpness: contrast > 0 ? detail / contrast : 0};
}

export function photoProblems(metrics, {width, height}) {
  const problems = [];
  if (Math.min(width, height) < PHOTO_LIMITS.minSide) problems.push('small');
  if (metrics.brightness < PHOTO_LIMITS.brightness) problems.push('dark');
  if (metrics.contrast < PHOTO_LIMITS.contrast) problems.push('faint');
  else if (metrics.sharpness < PHOTO_LIMITS.sharpness) problems.push('blurry');
  return problems.map(code => ({code, message: PHOTO_PROBLEMS[code]}));
}

export function isPhoto(file) {
  return Boolean(file) && (/^image\//.test(file.type || '') || /\.(png|jpe?g|jfif|webp|bmp)$/i.test(file.name || ''));
}

// Returns {problems:[...]} for photos, or null for PDFs and when the browser
// cannot decode the image. A failed check never blocks the upload.
export async function checkPhotoQuality(file) {
  if (!isPhoto(file) || typeof createImageBitmap !== 'function') return null;
  let bitmap;
  try {
    bitmap = await createImageBitmap(file, {imageOrientation: 'from-image'});
    const width = SAMPLE_WIDTH, height = Math.max(TILE + 2, Math.round(bitmap.height * SAMPLE_WIDTH / bitmap.width));
    const canvas = typeof OffscreenCanvas === 'function' ? new OffscreenCanvas(width, height) : Object.assign(document.createElement('canvas'), {width, height});
    const context = canvas.getContext('2d', {willReadFrequently: true});
    if (!context) return null;
    context.imageSmoothingQuality = 'high';
    context.drawImage(bitmap, 0, 0, width, height);
    const {data} = context.getImageData(0, 0, width, height);
    const gray = new Float32Array(width * height);
    for (let i = 0, p = 0; i < gray.length; i++, p += 4) gray[i] = 0.299 * data[p] + 0.587 * data[p + 1] + 0.114 * data[p + 2];
    const metrics = photoMetrics(gray, width, height);
    return {metrics, problems: photoProblems(metrics, {width: bitmap.width, height: bitmap.height})};
  } catch {
    return null;
  } finally {
    bitmap?.close?.();
  }
}
