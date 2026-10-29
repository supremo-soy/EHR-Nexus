import RequestState from '../ui/RequestState';
import { useState, useEffect, useCallback } from 'react';
import { FrontendAPI } from '../../services/api';
import { Sparkles, RefreshCw, ChevronDown, ChevronUp, FileText } from 'lucide-react';

export default function ClinicalSummary({ patientId }) {
  const [summaries, setSummaries] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [expandedIndex, setExpandedIndex] = useState(null);


  const fetchSummary = useCallback(async () => {
    if (!patientId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await FrontendAPI.summarizeNotes(patientId);
      setSummaries(data);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [patientId]);
  useEffect(() => {
    fetchSummary();
  }, [patientId, fetchSummary]);

  return (
    <div className="bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 transition-all duration-300">
      <div className="flex justify-between items-center mb-6">
        <div>
          <h3 className="font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
            <Sparkles className="text-primary animate-pulse" size={20} />
            AI Clinical Note Summaries
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Timeline of summarized past clinical encounters</p>
        </div>
        <button
          onClick={fetchSummary}
          disabled={loading}
          className="p-2 text-slate-400 hover:text-primary hover:bg-slate-50 dark:hover:bg-slate-700 rounded-lg transition-all disabled:opacity-50"
          aria-label="Regenerate summaries" title="Regenerate Summaries"
        >
          <RefreshCw size={16} className={loading ? 'animate-spin text-primary' : ''} />
        </button>
      </div>

      {error ? <RequestState error={error} onRetry={fetchSummary} /> : loading ? (
        <div className="space-y-3 py-4">
          <div className="h-16 bg-slate-50 dark:bg-slate-700/50 rounded-xl animate-pulse"></div>
          <div className="h-16 bg-slate-50 dark:bg-slate-700/50 rounded-xl animate-pulse"></div>
        </div>
      ) : summaries.length > 0 ? (
        <div className="relative border-l border-slate-100 dark:border-slate-700 pl-4 space-y-4">
          {summaries.map((summary, index) => {
            const isExpanded = expandedIndex === index;
            return (
              <div key={index} className="relative group">
                {/* Timeline Dot */}
                <div className="absolute -left-[21px] top-1.5 w-2.5 h-2.5 rounded-full bg-primary border-2 border-white dark:border-slate-800 group-hover:scale-125 transition-transform"></div>

                <div className="bg-slate-50 dark:bg-slate-700/30 hover:bg-slate-100/50 dark:hover:bg-slate-700/50 border border-slate-100 dark:border-slate-700/40 rounded-xl p-4 transition-all">
                  <div className="flex justify-between items-start gap-4">
                    <div>
                      <span className="text-xs font-bold text-primary bg-primary/5 dark:bg-primary/10 px-2 py-0.5 rounded-full">
                        {summary.date}
                      </span>
                      <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 mt-2">
                        Encounter Summary
                      </p>
                    </div>
                    <button
                      aria-label={isExpanded ? 'Collapse summary' : 'Expand summary'} aria-expanded={isExpanded} onClick={() => setExpandedIndex(isExpanded ? null : index)}
                      className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
                    >
                      {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                    </button>
                  </div>

                  <p className={`text-xs text-slate-600 dark:text-slate-300 mt-1 leading-relaxed ${isExpanded ? '' : 'line-clamp-2'}`}>
                    {summary.summary}
                  </p>

                  <div className="flex justify-between items-center mt-3 pt-2 border-t border-slate-200/50 dark:border-slate-700/50 text-[10px] text-slate-400 dark:text-slate-500">
                    <span className="flex items-center gap-1 font-medium">
                      <FileText size={12} />
                      AI Summarized
                    </span>
                    <span>By: {summary.doctor}</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="text-center py-8 text-slate-400 text-sm border border-dashed border-slate-200 dark:border-slate-700 rounded-xl">
          No clinical summaries available
        </div>
      )}
    </div>
  );
}
