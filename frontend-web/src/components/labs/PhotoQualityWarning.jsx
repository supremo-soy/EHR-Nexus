import {AlertTriangle} from 'lucide-react';

// Advisory warning shown before a poor photo is uploaded. Never blocks for good:
// the person can choose a different photo or knowingly continue.
export default function PhotoQualityWarning({problems,accepted,disabled,onChooseAnother,onAccept,fileName}){
  return <div role="alert" aria-label="Photo quality warning" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-100">
    <p className="flex items-start gap-2 font-semibold"><AlertTriangle size={16} className="mt-1 shrink-0" aria-hidden="true"/>{fileName?`${fileName} may be hard to read`:'This photo may be hard to read'}</p>
    <ul className="mt-2 list-disc space-y-1 pl-6">{problems.map(problem=><li key={problem.code}>{problem.message}</li>)}</ul>
    <p className="mt-2 text-xs">Clear photos let the lab results be entered automatically. Unclear ones need the clinic to type the results by hand.</p>
    {accepted?<p className="mt-3 text-xs font-semibold">You chose to use this photo anyway.</p>:onAccept&&
    <div className="mt-3 flex flex-wrap gap-2">
      {onChooseAnother&&<button type="button" disabled={disabled} onClick={onChooseAnother} className="min-h-10 rounded-lg bg-amber-600 px-4 text-sm font-semibold text-white hover:bg-amber-700 disabled:opacity-50">Choose another photo</button>}
      <button type="button" disabled={disabled} onClick={onAccept} className="min-h-10 rounded-lg border border-amber-300 px-4 text-sm font-semibold hover:bg-amber-100 disabled:opacity-50 dark:border-amber-700 dark:hover:bg-amber-900">Use this photo anyway</button>
    </div>}
  </div>;
}
