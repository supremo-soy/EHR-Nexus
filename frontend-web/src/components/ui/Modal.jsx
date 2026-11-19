import { useEffect, useId, useRef } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import { cn } from '../../lib/utils';

const stack = [];
const backgroundState = new Map();
let bodyOverflow;
function updateBackground() {
  const top = stack.at(-1);
  if (!top) {
    for (const [child, original] of backgroundState) {
      child.inert = original.inert;
      if (original.hidden === null) child.removeAttribute('aria-hidden'); else child.setAttribute('aria-hidden', original.hidden);
    }
    backgroundState.clear();
    document.body.style.overflow = bodyOverflow;
    return;
  }
  for (const child of document.body.children) {
    if (!backgroundState.has(child)) backgroundState.set(child, { inert: child.inert, hidden: child.getAttribute('aria-hidden') });
    const original = backgroundState.get(child);
    const active = child.contains(top) || child.hasAttribute('data-live-region');
    child.inert = active ? original.inert : true;
    if (active && original.hidden === null) child.removeAttribute('aria-hidden');
    else child.setAttribute('aria-hidden', active ? original.hidden : 'true');
  }
  document.body.style.overflow = 'hidden';
}
const focusable = 'button:not([disabled]), summary, a[href], input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex="0"], [contenteditable="true"]';
export default function Modal({ isOpen, onClose, title, children, position = 'center', width = 'max-w-2xl', panelClassName, bodyClassName }) {
  const panel = useRef(null);
  const close = useRef(onClose);
  useEffect(() => { close.current = onClose; }, [onClose]);
  const titleId = useId();
  useEffect(() => {
    if (!isOpen) return;
    const node = panel.current;
    const trigger = document.activeElement;
    if (!stack.length) bodyOverflow = document.body.style.overflow;
    stack.push(node);
    updateBackground();
    const controls = () => [...node.querySelectorAll(focusable)].filter(item => {
      if (item.closest('[hidden], [aria-hidden="true"], [inert]')) return false;
      for (let ancestor = item; ancestor && ancestor !== node; ancestor = ancestor.parentElement) {
        if (ancestor.tagName === 'DETAILS' && !ancestor.open && !ancestor.querySelector(':scope > summary')?.contains(item)) return false;
        const style = window.getComputedStyle(ancestor);
        if (style.display === 'none' || style.visibility === 'hidden') return false;
      }
      return true;
    });
    const items = controls();
    (items.find(item => ['INPUT', 'TEXTAREA', 'SELECT'].includes(item.tagName)) || items[0] || node).focus();
    const keydown = event => {
      if (stack.at(-1) !== node) return;
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close.current(); }
      if (event.key === 'Tab') {
        const items = controls();
        const index = items.indexOf(document.activeElement);
        if (!items.length) { event.preventDefault(); node.focus(); }
        else if (event.shiftKey && index <= 0) { event.preventDefault(); items.at(-1).focus(); }
        else if (!event.shiftKey && (index === -1 || index === items.length - 1)) { event.preventDefault(); items[0].focus(); }
      }
    };
    const focus = event => {
      if (stack.at(-1) === node && !node.contains(event.target)) (controls()[0] || node).focus();
    };
    document.addEventListener('keydown', keydown);
    document.addEventListener('focusin', focus);
    return () => {
      stack.splice(stack.indexOf(node), 1);
      document.removeEventListener('keydown', keydown);
      document.removeEventListener('focusin', focus);
      updateBackground();
      if (trigger?.isConnected && !trigger.closest('[inert]')) trigger.focus();
      else if (!stack.length) document.getElementById('main-content')?.focus({preventScroll:true});
    };
  }, [isOpen]);
  if (!isOpen) return null;
  return createPortal(<div className="fixed inset-0 z-50 flex items-center justify-center">
    <div aria-hidden="true" className="absolute inset-0 bg-slate-900/60" onClick={onClose} />
    <div ref={panel} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}
      className={cn('relative bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 shadow-2xl flex flex-col overflow-hidden',
        position === 'right' ? 'absolute right-0 top-0 bottom-0 w-full sm:w-[600px] lg:w-[800px]' : `ehr-modal w-full ${width} rounded-2xl max-h-[90dvh] mx-4`, panelClassName)}>
      <div className="px-4 sm:px-6 py-3 border-b border-slate-200 dark:border-slate-600 flex shrink-0 justify-between items-center gap-3">
        <h2 id={titleId} className="min-w-0 break-words text-xl font-bold">{title || 'Dialog'}</h2>
        <button type="button" onClick={onClose} aria-label="Close dialog" className="flex min-h-11 min-w-11 shrink-0 items-center justify-center p-2 text-slate-600 dark:text-slate-300 rounded-full hover:bg-slate-100 dark:hover:bg-slate-700"><X size={20} aria-hidden="true" /></button>
      </div>
      <div className={cn('min-h-0 flex-1 overflow-y-auto overscroll-contain', bodyClassName)}>{children}</div>
    </div>
  </div>, document.body);
}
