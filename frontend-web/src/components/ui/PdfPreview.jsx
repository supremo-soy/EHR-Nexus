import {FileText, ExternalLink} from 'lucide-react';
import {inAndroidApp} from '../../utils/appShell';

/*
 * PDF preview. Browsers show the PDF inside the page. The Android app's web view cannot draw
 * PDFs inside a page, so there the preview is an "Open PDF" button: the app hands the file to
 * the phone's PDF viewer.
 */
export default function PdfPreview({src, title, className = '', userAgent}) {
  if (!inAndroidApp(userAgent)) return <iframe title={title} src={src} className={className}/>;
  return <div role="group" aria-label={title} className="flex w-full flex-col items-center justify-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-4 py-6 text-center dark:border-slate-700 dark:bg-slate-900">
    <FileText size={28} aria-hidden="true" className="text-blue-600 dark:text-blue-300"/>
    <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">{title}</p>
    <p className="text-xs text-slate-500 dark:text-slate-400">Opens in your phone's PDF viewer.</p>
    <button type="button" onClick={() => window.open(src, '_blank')}
      className="mt-1 inline-flex min-h-11 items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700">
      <ExternalLink size={16} aria-hidden="true"/>Open PDF
    </button>
  </div>;
}
