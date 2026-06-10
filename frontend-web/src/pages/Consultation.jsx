import React, { useState, useEffect } from 'react';
import { Save, Mic, Activity, Clock, FileText, CheckCircle2, RefreshCw } from 'lucide-react';
import { AIEngineAPI } from '../lib/api';
import { useToast } from '../components/ui/ToastProvider';

export default function Consultation() {
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState('subjective');
  const [aiLoading, setAiLoading] = useState(false);
  const [aiInsights, setAiInsights] = useState([]);
  
  const mockHistory = ["Hypertension", "Diabetes Type 2", "High Cholesterol"];
  const [currentFindings, setCurrentFindings] = useState("Patient complains of mild chest tightness occurring after moderate exertion, lasting for about 5 minutes. No radiation to left arm or jaw. Relieved by rest.");

  const refreshAIAnalysis = async () => {
    setAiLoading(true);
    const result = await AIEngineAPI.correlateDiagnostics(mockHistory, [currentFindings]);
    if (result && result.correlations) {
      setAiInsights(result.correlations);
    }
    setAiLoading(false);
  };

  useEffect(() => {
    refreshAIAnalysis();
  }, []);

  const tabs = [
    { id: 'subjective', label: 'Subjective' },
    { id: 'objective', label: 'Objective' },
    { id: 'assessment', label: 'Assessment' },
    { id: 'plan', label: 'Plan' }
  ];

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-6xl mx-auto">
      <div className="flex justify-between items-center glass-panel p-6">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-slate-800">New Consultation</h1>
            <span className="px-3 py-1 bg-yellow-100 text-yellow-700 text-xs font-bold rounded-full flex items-center gap-1">
              <Clock size={12} /> Draft Saved
            </span>
          </div>
          <p className="text-slate-500 mt-1">Patient: Michael Johnson (ID: 4920-1A)</p>
        </div>
        
        <div className="flex gap-3">
          <button className="flex items-center gap-2 px-4 py-2 bg-slate-100 text-slate-700 rounded-xl hover:bg-slate-200 transition-colors font-medium">
            <Mic size={18} />
            Voice Note
          </button>
          <button className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 transition-colors font-medium shadow-md shadow-primary/20">
            <Save size={18} />
            Save & Complete
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 glass-panel p-0 overflow-hidden flex flex-col h-[700px]">
          <div className="flex border-b border-slate-100 bg-slate-50/50">
            {tabs.map(tab => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex-1 py-4 font-bold text-sm transition-colors border-b-2 ${
                  activeTab === tab.id 
                    ? 'border-primary text-primary bg-white' 
                    : 'border-transparent text-slate-500 hover:bg-slate-50 hover:text-slate-700'
                }`}
              >
                {tab.label.toUpperCase()}
              </button>
            ))}
          </div>

          <div className="flex-1 p-6 flex flex-col bg-white">
            {activeTab === 'subjective' && (
              <div className="flex-1 flex flex-col">
                <label className="font-bold text-slate-700 mb-2">Chief Complaint & History of Present Illness</label>
                <textarea 
                  value={currentFindings}
                  onChange={(e) => setCurrentFindings(e.target.value)}
                  onBlur={refreshAIAnalysis}
                  className="flex-1 p-4 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none resize-none"
                  placeholder="Patient reports..."
                />
              </div>
            )}
            
            {activeTab === 'objective' && (
              <div className="flex-1 flex flex-col gap-4">
                <label className="font-bold text-slate-700">Vitals & Physical Exam</label>
                <div className="grid grid-cols-4 gap-4 mb-4">
                  <div className="flex flex-col">
                    <span className="text-xs text-slate-500 mb-1">Blood Pressure</span>
                    <input type="text" placeholder="120/80" className="p-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none" />
                  </div>
                  <div className="flex flex-col">
                    <span className="text-xs text-slate-500 mb-1">Heart Rate</span>
                    <input type="text" placeholder="72 bpm" className="p-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none" />
                  </div>
                  <div className="flex flex-col">
                    <span className="text-xs text-slate-500 mb-1">Temperature</span>
                    <input type="text" placeholder="98.6 °F" className="p-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none" />
                  </div>
                  <div className="flex flex-col">
                    <span className="text-xs text-slate-500 mb-1">Weight</span>
                    <input type="text" placeholder="185 lbs" className="p-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none" />
                  </div>
                </div>
                <textarea 
                  className="flex-1 p-4 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none resize-none"
                  placeholder="Physical examination findings..."
                />
              </div>
            )}
            
            {activeTab === 'assessment' && (
              <div className="flex-1 flex flex-col">
                <label className="font-bold text-slate-700 mb-2">Diagnosis & Assessment</label>
                <textarea 
                  className="flex-1 p-4 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none resize-none"
                  placeholder="Clinical assessment and primary diagnosis..."
                />
              </div>
            )}
            
            {activeTab === 'plan' && (
              <div className="flex-1 flex flex-col gap-6">
                <div>
                  <label className="font-bold text-slate-700 mb-2 block">Medications & Prescriptions</label>
                  <div className="flex gap-2 mb-2">
                    <input type="text" placeholder="Medication (e.g. Lisinopril)" className="flex-1 p-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none" />
                    <input type="text" placeholder="Dosage (e.g. 10mg daily)" className="flex-1 p-3 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none" />
                    <button className="px-4 py-2 bg-slate-800 text-white rounded-xl hover:bg-slate-700 transition-colors font-medium">Add</button>
                  </div>
                  <div className="p-4 rounded-xl border border-yellow-400/40 bg-yellow-50 flex items-start gap-3 mt-4">
                     <Activity size={20} className="text-yellow-600 mt-0.5" />
                     <div>
                       <h4 className="text-sm font-bold text-slate-800">AI Safety Check Active</h4>
                       <p className="text-xs text-slate-600">Enter medications to run automatic drug-drug interaction and allergy checks.</p>
                     </div>
                  </div>
                </div>
                
                <div className="flex-1 flex flex-col">
                  <label className="font-bold text-slate-700 mb-2 block">General Plan & Orders</label>
                  <textarea 
                    className="flex-1 p-4 bg-slate-50 border border-slate-200 rounded-xl focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none resize-none"
                    placeholder="Dietary instructions, follow-up timelines, lab orders..."
                  />
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="bg-gradient-to-br from-primary to-[#051324] p-6 flex flex-col rounded-2xl shadow-lg border border-primary/20">
          <h2 className="text-xl font-bold text-white mb-6 flex items-center justify-between">
            <span className="flex items-center gap-2"><Activity className="text-accent" /> AI Diagnostics</span>
            {aiLoading && <RefreshCw size={18} className="animate-spin text-accent" />}
          </h2>
          
          <div className="flex-1 overflow-y-auto space-y-4 pr-2">
            {aiInsights.length === 0 && !aiLoading && (
              <p className="text-sm text-slate-400 italic text-center mt-10">No significant correlations detected.</p>
            )}

            {aiInsights.map((insight, idx) => (
              <div key={idx} className="p-4 rounded-xl border border-accent/40 bg-white/5 backdrop-blur-sm relative overflow-hidden">
                <div className="absolute top-0 left-0 w-1 h-full bg-accent"></div>
                <h3 className="font-bold text-white text-sm mb-2 flex items-center gap-1">
                  <CheckCircle2 size={16} className="text-accent" /> {insight.confidence * 100}% Confidence
                </h3>
                <p className="text-xs text-slate-300">{insight.insight}</p>
                <button 
                  onClick={() => addToast('Added insight to clinical notes', 'success')}
                  className="mt-3 text-xs font-bold text-accent hover:text-white transition-colors"
                >
                  Add to Assessment
                </button>
              </div>
            ))}
            
            <div className="p-4 rounded-xl border border-danger/40 bg-white/5 backdrop-blur-sm relative overflow-hidden">
              <div className="absolute top-0 left-0 w-1 h-full bg-danger"></div>
              <h3 className="font-bold text-white text-sm mb-2 flex items-center gap-1">
                <FileText size={16} className="text-danger" /> Historical Trend
              </h3>
              <p className="text-xs text-slate-300 mb-2">Patient's LDL cholesterol has trended upward over the last 3 results.</p>
              <button 
                onClick={() => addToast('Lipid Panel added to Orders', 'success')}
                className="mt-3 text-xs font-bold text-danger hover:text-white transition-colors"
              >
                Recommend Lipid Panel
              </button>
            </div>
          </div>

          <div className="mt-4 pt-4 border-t border-white/10">
             <button 
                onClick={refreshAIAnalysis}
                disabled={aiLoading}
                className="w-full py-2 bg-white/10 text-white rounded-lg text-sm font-bold hover:bg-white/20 transition-colors disabled:opacity-50 flex items-center justify-center gap-2 border border-white/5"
              >
               <RefreshCw size={16} className={aiLoading ? "animate-spin" : ""} /> Refresh Analysis
             </button>
          </div>
        </div>
      </div>
    </div>
  );
}
