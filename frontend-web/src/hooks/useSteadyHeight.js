import { useEffect, useRef, useState } from 'react';

/**
 * Keeps a list at the tallest height it has reached on this screen, so switching tabs,
 * filters or pages never shrinks it and the page below never jumps.
 * Returns [ref, style]; put both on the list's container.
 */
export default function useSteadyHeight() {
  const ref = useRef(null);
  const [height, setHeight] = useState(0);
  useEffect(() => {
    const node = ref.current;
    if (!node || typeof ResizeObserver === 'undefined') return undefined;
    const observer = new ResizeObserver(([entry]) => {
      const next = Math.ceil(entry.target.getBoundingClientRect().height);
      setHeight(previous => (next > previous ? next : previous));
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  return [ref, height ? { minHeight: height } : undefined];
}
