import React from 'react';
import { sanitizeHtml } from '../../utils/sanitize';

export default function PatientTimeline({ events }) {
  return (
    <div className="relative border-l-2 border-slate-200 ml-4 my-6">
      {events.map((event, index) => (
        <div key={index} className="mb-8 ml-8 relative group">
          <span className={`
            absolute -left-10 w-4 h-4 rounded-full border-4 border-white shadow-sm
            ${event.type === 'consultation' ? 'bg-primary' : 
              event.type === 'lab' ? 'bg-purple-500' : 
              event.type === 'alert' ? 'bg-danger' : 'bg-slate-400'}
          `}></span>
          
          <div className="bg-white p-5 rounded-xl shadow-sm border border-slate-100 transition-all hover:shadow-md hover:border-slate-200">
            <div className="flex justify-between items-center mb-2">
              <span className={`text-xs font-bold uppercase tracking-wider px-2 py-1 rounded-md
                ${event.type === 'consultation' ? 'bg-primary/10 text-primary' : 
                  event.type === 'lab' ? 'bg-purple-500/10 text-purple-600' : 
                  event.type === 'alert' ? 'bg-danger/10 text-danger' : 'bg-slate-100 text-slate-600'}
              `}>
                {event.category}
              </span>
              <span className="text-sm font-medium text-slate-400">{event.date}</span>
            </div>
            <h4 className="font-bold text-slate-800 text-lg">{event.title}</h4>
            {event.description && <p className="text-slate-600 mt-2 text-sm leading-relaxed">{event.description}</p>}
            
            {event.soap && (
              <div className="mt-4 space-y-3 bg-slate-50 p-4 rounded-lg border border-slate-100 text-sm">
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
              </div>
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
