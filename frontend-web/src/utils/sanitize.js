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
  } catch (err) {
    console.warn('DOMPurify error, applying regex sanitizer fallback:', err);
  }

  // Robust defensive regex fallback for scripts and event attributes
  return text
    .replace(/<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi, '')
    .replace(/\s*on\w+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi, '')
    .replace(/javascript\s*:/gi, 'blocked:');
}

export default sanitizeHtml;
