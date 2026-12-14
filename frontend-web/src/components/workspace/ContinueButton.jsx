import { ArrowRight, LoaderCircle } from 'lucide-react';

/**
 * The main "continue" button of a consultation step. It sinks a little when pressed, and while its
 * save-and-continue runs it shows a spinner and says what comes next, so the click is never silent.
 */
export default function ContinueButton({ label, busyLabel, busy, disabled, onClick }) {
  return <button type="button" onClick={onClick} disabled={disabled} aria-busy={busy || undefined}
    className="flex items-center gap-2 rounded-xl bg-primary px-6 py-2 font-bold text-white shadow-md transition-all duration-150 hover:bg-primary/90 active:scale-95 disabled:cursor-wait motion-reduce:transition-none motion-reduce:active:scale-100">
    {busy ? <>
      <LoaderCircle size={18} aria-hidden="true" className="animate-spin motion-reduce:animate-none" />
      <span role="status">{busyLabel}</span>
    </> : <>{label}<ArrowRight size={18} aria-hidden="true" /></>}
  </button>;
}
