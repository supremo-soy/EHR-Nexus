import React from 'react';
import { User, Activity, FileText, AlertCircle, PlusCircle, Download } from 'lucide-react';
import { cn } from '../lib/utils';

export default function PatientRecord() {
  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      
      <div className="glass-panel p-8 flex flex-col md:flex-row gap-8 items-start">
        <div className="w-24 h-24 rounded-full bg-slate-200 border-4 border-white shadow-md flex-shrink-0 flex items-center justify-center text-4xl font-bold text-slate-400">
          MJ
        </div>
        
        <div className="flex-1 w-full">
          <div className="flex justify-between items-start">
            <div>
              <h1 className="text-3xl font-bold text-slate-800">Michael Johnson</h1>
              <p className="text-slate-500 font-medium">Patient ID: 4920-1A • Male, 45 yrs</p>
            </div>
            <div className="flex gap-2">
              <button className="px-4 py-2 bg-primary text-white rounded-xl shadow-sm hover:bg-primary/90 transition-colors font-medium text-sm flex items-center gap-2">
                <FileText size={16} /> New Consultation
              </button>
            </div>
          </div>
          
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-6 pt-6 border-t border-slate-100">
            <div>
              <p className="text-xs text-slate-400 font-medium">Blood Type</p>
              <p className="font-bold text-slate-700">O Positive</p>
            </div>
            <div>
              <p className="text-xs text-slate-400 font-medium">Height / Weight</p>
              <p className="font-bold text-slate-700">180 cm / 78 kg</p>
            </div>
            <div>
              <p className="text-xs text-slate-400 font-medium">Contact</p>
              <p className="font-bold text-slate-700">+1 555-0198</p>
            </div>
            <div>
              <p className="text-xs text-slate-400 font-medium">Emergency</p>
              <p className="font-bold text-slate-700">Sarah J. (Wife)</p>
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="space-y-6">
          <div className="glass-panel p-6">
            <h3 className="font-bold text-slate-800 flex items-center gap-2 mb-4">
              <AlertCircle className="text-danger" size={20} />
              Medical Alerts & Allergies
            </h3>
            <div className="space-y-2">
              <div className="px-3 py-2 bg-danger/10 text-danger border border-danger/20 rounded-lg text-sm font-medium">
                Allergic to Penicillin
              </div>
              <div className="px-3 py-2 bg-warning/10 text-warning-dark border border-warning/20 rounded-lg text-sm font-medium text-yellow-700">
                Asthma
              </div>
            </div>
          </div>
          
          <div className="glass-panel p-6">
            <h3 className="font-bold text-slate-800 mb-4">Active Medications</h3>
            <ul className="space-y-3">
              <li className="flex justify-between items-center text-sm border-b border-slate-100 pb-2">
                <div>
                  <p className="font-bold text-slate-700">Lisinopril 10mg</p>
                  <p className="text-slate-500 text-xs">1 tablet daily</p>
                </div>
                <span className="text-xs font-bold px-2 py-1 bg-green-100 text-green-700 rounded-md">Active</span>
              </li>
              <li className="flex justify-between items-center text-sm border-b border-slate-100 pb-2">
                <div>
                  <p className="font-bold text-slate-700">Atorvastatin 20mg</p>
                  <p className="text-slate-500 text-xs">1 tablet at bedtime</p>
                </div>
                <span className="text-xs font-bold px-2 py-1 bg-green-100 text-green-700 rounded-md">Active</span>
              </li>
            </ul>
          </div>
        </div>

        <div className="lg:col-span-2 glass-panel p-6">
          <div className="flex justify-between items-center mb-6">
            <h3 className="font-bold text-slate-800 text-xl">Clinical Timeline</h3>
            <div className="flex gap-2">
              <button className="p-2 hover:bg-slate-100 rounded-lg transition-colors text-slate-500">
                <Download size={18} />
              </button>
            </div>
          </div>
          
          <div className="relative pl-8 space-y-8 before:absolute before:inset-0 before:ml-4 before:-translate-x-px md:before:mx-auto md:before:translate-x-0 before:h-full before:w-0.5 before:bg-gradient-to-b before:from-transparent before:via-slate-200 before:to-transparent">
            
            <div className="relative">
              <div className="absolute -left-[38px] top-1 w-5 h-5 rounded-full bg-white border-4 border-primary shadow-sm z-10" />
              <div className="bg-slate-50 p-4 rounded-xl border border-slate-100">
                <div className="flex justify-between mb-2">
                  <span className="font-bold text-slate-700">Follow-up Consultation</span>
                  <span className="text-xs font-medium text-slate-400">Oct 12, 2026</span>
                </div>
                <p className="text-sm text-slate-600 mb-3">Patient reports improved breathing. BP is stable at 120/80. Maintained current medication regimen.</p>
                <div className="flex gap-2">
                  <span className="text-xs px-2 py-1 bg-primary/10 text-primary rounded-md">Dr. Connor</span>
                  <span className="text-xs px-2 py-1 bg-slate-200 text-slate-600 rounded-md">SOAP Note</span>
                </div>
              </div>
            </div>

            <div className="relative">
              <div className="absolute -left-[38px] top-1 w-5 h-5 rounded-full bg-white border-4 border-secondary shadow-sm z-10" />
              <div className="bg-slate-50 p-4 rounded-xl border border-slate-100">
                <div className="flex justify-between mb-2">
                  <span className="font-bold text-slate-700">Laboratory Results: CBC</span>
                  <span className="text-xs font-medium text-slate-400">Sep 28, 2026</span>
                </div>
                <p className="text-sm text-slate-600 mb-3">Results within normal parameters. Slight elevation in LDL cholesterol.</p>
                <button className="text-sm text-secondary font-medium hover:underline flex items-center gap-1">
                  <FileText size={14} /> View PDF Report
                </button>
              </div>
            </div>

          </div>
        </div>
      </div>
    </div>
  );
}
