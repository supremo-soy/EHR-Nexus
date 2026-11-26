import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';

// Width changes smaller than this (a page scrollbar appearing) keep the saved height.
const WIDTH_SLACK = 24;

/**
 * Keeps a list at the tallest height it has reached, so switching tabs, filters or pages
 * never shrinks it and the page below never jumps.
 *
 * Returns [ref, style]; put both on the list's container. The ref is a callback, so it works
 * for containers that appear later or come and go.
 *  - paused: heights seen now are not kept (for example while loading).
 *  - clear:  forget the saved height (an error or empty state should not sit in a tall box).
 *  - rows:   reserve room for this many rows from the start, measured from the first child
 *            marked data-row, so the first switch to a fuller tab does not move the page.
 *  - rowHeight: the row height to assume until a row has been seen (an empty tab shows none).
 * A real change of width (rotating a phone, resizing the window) starts over.
 */
export default function useSteadyHeight({ paused = false, clear = false, rows = 0, rowHeight = 0 } = {}) {
  const [height, setHeight] = useState(0), [layout, setLayout] = useState(0);
  const node = useRef(null), observer = useRef(null), width = useRef(0), seenRow = useRef(0);
  const state = useRef({ paused, clear, rows, rowHeight });

  const measure = useCallback(element => {
    const box = element.getBoundingClientRect();
    const found = element.querySelector(':scope > [data-row]')?.getBoundingClientRect().height;
    if (found) seenRow.current = found;
    const row = seenRow.current || state.current.rowHeight;
    return Math.ceil(Math.max(box.height, state.current.rows * row));
  }, []);
  const keep = useCallback(element => {
    if (state.current.paused || state.current.clear) return;
    const next = measure(element);
    setHeight(previous => (next > previous ? next : previous));
  }, [measure]);

  // Runs before the browser lays out and reports sizes, so the observer never sees a stale pause.
  useLayoutEffect(() => {
    const was = state.current;
    state.current = { paused, clear, rows, rowHeight };
    if (clear) { setHeight(0); return; }
    if (node.current && (was.paused || was.clear || was.rows !== rows || was.rowHeight !== rowHeight) && !paused) keep(node.current);
  }, [paused, clear, rows, rowHeight, keep]);

  // After a new width, React has removed the old floor by now, so this is the natural height.
  useLayoutEffect(() => { if (layout && node.current) keep(node.current); }, [layout, keep]);

  const ref = useCallback(element => {
    observer.current?.disconnect(); observer.current = null; node.current = element;
    if (!element || typeof ResizeObserver === 'undefined') return;
    width.current = Math.round(element.getBoundingClientRect().width);
    observer.current = new ResizeObserver(() => {
      const nextWidth = Math.round(element.getBoundingClientRect().width);
      if (!nextWidth) return; // hidden (for example another tab is open): keep everything as it was
      if (!width.current) width.current = nextWidth;
      if (Math.abs(nextWidth - width.current) > WIDTH_SLACK) {
        // A new layout: drop the old floor, then measure again once React has removed it.
        width.current = nextWidth; seenRow.current = 0;
        setHeight(0); setLayout(count => count + 1);
        return;
      }
      keep(element);
    });
    // The observer reports the first size itself, after the layout effect above has the current settings.
    observer.current.observe(element);
  }, [keep]);
  useEffect(() => () => observer.current?.disconnect(), []);
  return [ref, height && !clear ? { minHeight: height } : undefined];
}
