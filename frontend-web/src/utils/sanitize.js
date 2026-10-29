import DOMPurify from 'dompurify';

/**
 * Sanitizes untrusted HTML strings to prevent Stored XSS attacks.
 * Strips script tags, malicious event handlers (onload, onerror), and unverified iframe embeds.
 * Handles both browser environments (window present) and test/SSR runtimes.
 *
 * @param {string} dirty - The raw HTML string to sanitize
 * @returns {string} Safe HTML string
 */
export function sanitizeHtml(dirty) {
  if (!dirty) return '';
  const text = String(dirty);

  try {
    if (typeof window !== 'undefined') {
      const purifier = typeof DOMPurify === 'function' ? DOMPurify(window) : DOMPurify;
      if (purifier && typeof purifier.sanitize === 'function') {
        return purifier.sanitize(text, { USE_PROFILES: { html: true } });
      }
    }
    if (typeof DOMPurify?.sanitize === 'function') {
      return DOMPurify.sanitize(text, { USE_PROFILES: { html: true } });
    }
  } catch { /* Sanitization failure must never make untrusted HTML executable. */ }
  return text.replace(/[&<>"']/g,character=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[character]));
}

export default sanitizeHtml;
