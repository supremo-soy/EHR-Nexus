
import { sanitizeHtml } from '../../utils/sanitize';

export default function PatientTimeline({ events }) {
  return (
    <div className="relative border-l-2 border-slate-200 ml-2 my-5 dark:border-slate-700">
      {events.map((event, index) => (
        <div key={event.id || index} className="mb-5 last:mb-0 ml-5 relative group">
          <span className={`
            absolute -left-7 top-1 w-3 h-3 rounded-full border-2 border-white dark:border-slate-800
            ${event.type === 'consultation' ? 'bg-primary' : 
              event.type === 'lab' ? 'bg-purple-500' : 
              event.type === 'alert' ? 'bg-danger' : 'bg-slate-400'}
          `}></span>
          
          <div className="bg-white p-4 rounded-xl border border-slate-200 dark:border-slate-700 dark:bg-slate-800">
            <div className="flex flex-wrap gap-2 justify-between items-center mb-2">
              <span className={`text-xs font-bold uppercase tracking-wider px-2 py-1 rounded-md
                ${event.type === 'consultation' ? 'bg-primary/10 text-primary' : 
                  event.type === 'lab' ? 'bg-purple-500/10 text-purple-600' : 
                  event.type === 'alert' ? 'bg-danger/10 text-danger' : 'bg-slate-100 text-slate-600'}
              `}>
                {event.category}
              </span>
              <span className="text-sm font-medium text-slate-400">{event.date}</span>
            </div>
            <h3 className="font-semibold text-slate-800 text-base dark:text-slate-100">{event.title}</h3>
            {event.description && <p className="text-slate-600 mt-2 text-sm leading-relaxed">{event.description}</p>}
            
            {event.soap && (
              <details className="mt-3 rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm dark:border-slate-700 dark:bg-slate-900"><summary className="cursor-pointer text-xs font-semibold text-blue-600 dark:text-blue-300">View signed clinical notes</summary><div className="mt-3 space-y-3 [&_span]:dark:text-slate-200 [&_.prose]:dark:text-slate-300">
                {event.soap.subjective && (
                  <div>
                    <span className="font-bold text-slate-700">Subjective:</span>
                    <div className="text-slate-600 mt-0.5 prose prose-sm max-w-none" dangerouslySetInnerHTML={{ __html: sanitizeHtml(event.soap.subjective) }} />
                  </div>
                )}
                {event.soap.objective && (
                  <div>
                    <span className="font-bold text-slate-700">Objective:</span>
                    <div className="text-slate-600 mt-0.5 prose prose-sm max-w-none" dangerouslySetInnerHTML={{ __html: sanitizeHtml(event.soap.objective) }} />
                  </div>
                )}
                {event.soap.assessment && (
                  <div>
                    <span className="font-bold text-slate-700">Assessment:</span>
                    <div className="text-slate-600 mt-0.5 prose prose-sm max-w-none" dangerouslySetInnerHTML={{ __html: sanitizeHtml(event.soap.assessment) }} />
                  </div>
                )}
                {event.soap.plan && (
                  <div>
                    <span className="font-bold text-slate-700">Plan:</span>
                    <div className="text-slate-600 mt-0.5 prose prose-sm max-w-none" dangerouslySetInnerHTML={{ __html: sanitizeHtml(event.soap.plan) }} />
                  </div>
                )}
              </div></details>
            )}
            {event.doctor && (
              <div className="mt-4 pt-3 border-t border-slate-50 flex items-center gap-2">
                <div className="w-6 h-6 rounded-full bg-slate-200 flex items-center justify-center text-xs font-bold text-slate-500">
                  {String(event.doctor).trim().split(/\s+/).map(n => n[0]).filter(Boolean).join('')}
                </div>
                <span className="text-xs font-medium text-slate-500">{event.doctor}</span>
              </div>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
