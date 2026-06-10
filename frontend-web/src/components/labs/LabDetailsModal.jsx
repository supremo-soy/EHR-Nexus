import React from 'react';
import Modal from '../ui/Modal';
import { FileText, Download, Printer, Share2, CheckCircle2, AlertTriangle, FlaskConical } from 'lucide-react';

export default function LabDetailsModal({ isOpen, onClose, lab }) {
  if (!lab) return null;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={`Lab Report: ${lab.test}`} width="max-w-5xl">
      <div className="flex flex-col md:flex-row h-full max-h-[80vh]">
        
        {/* Left Side: Document Preview (Mock) */}
        <div className="w-full md:w-1/2 bg-slate-100 p-6 flex flex-col items-center justify-center border-r border-slate-200">
          <div className="w-full max-w-sm aspect-[1/1.4] bg-white shadow-md border border-slate-200 rounded p-8 flex flex-col relative overflow-hidden">
            {/* Mock PDF Content */}
            <div className="absolute top-0 left-0 w-full h-2 bg-primary/20"></div>
            <div className="flex justify-between items-start mb-8 border-b pb-4">
              <div>
                <h4 className="font-bold text-slate-800 text-lg">Central City Lab</h4>
                <p className="text-xs text-slate-500">123 Health Ave, Medical District</p>
              </div>
              <div className="text-right">
                <p className="text-xs font-bold text-slate-700">Report #{lab.id}</p>
                <p className="text-xs text-slate-500">Date: Oct 12, 2026</p>
              </div>
            </div>
            
            <div className="mb-6">
              <p className="text-sm font-bold text-slate-800">Patient: {lab.patient}</p>
              <p className="text-xs text-slate-600">Test: {lab.test}</p>
            </div>

            <div className="space-y-3 flex-1 opacity-70 blur-[0.5px]">
              <div className="h-3 w-full bg-slate-200 rounded"></div>
              <div className="h-3 w-5/6 bg-slate-200 rounded"></div>
              <div className="h-3 w-4/6 bg-slate-200 rounded"></div>
              <div className="h-3 w-full bg-slate-200 rounded mt-6"></div>
              <div className="h-3 w-full bg-slate-200 rounded"></div>
              <div className="h-3 w-3/4 bg-slate-200 rounded"></div>
            </div>

            <div className="mt-8 pt-4 border-t border-slate-200 flex justify-between">
              <div className="w-24 h-8 bg-slate-100 rounded"></div>
              <div className="w-16 h-8 bg-slate-100 rounded"></div>
            </div>
          </div>

          {/* Action Bar */}
          <div className="flex gap-3 mt-6">
            <button className="p-2 bg-white rounded-lg shadow-sm border border-slate-200 text-slate-600 hover:text-primary transition-colors">
              <Download size={18} />
            </button>
            <button className="p-2 bg-white rounded-lg shadow-sm border border-slate-200 text-slate-600 hover:text-primary transition-colors">
              <Printer size={18} />
            </button>
            <button className="p-2 bg-white rounded-lg shadow-sm border border-slate-200 text-slate-600 hover:text-primary transition-colors">
              <Share2 size={18} />
            </button>
          </div>
        </div>

        {/* Right Side: OCR Extracted Data & Clinical Interpretation */}
        <div className="w-full md:w-1/2 bg-white p-6 md:p-8 flex flex-col overflow-y-auto">
          
          <div className="mb-8">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-primary/10 text-primary text-xs font-bold mb-3">
              <FlaskConical size={14} /> OCR Processed Data
            </div>
            <h2 className="text-2xl font-bold text-slate-800">{lab.test} Results</h2>
            <p className="text-slate-500 text-sm mt-1">Extracted values and automated interpretations.</p>
          </div>

          {/* Extracted Values */}
          <div className="space-y-4 mb-8">
            <h3 className="text-sm font-bold text-slate-800 uppercase tracking-wider border-b border-slate-100 pb-2">Key Biomarkers</h3>
            
            <div className="bg-slate-50 rounded-xl border border-slate-200 overflow-hidden">
              <div className="flex justify-between items-center p-3 border-b border-slate-200 bg-white">
                <div>
                  <p className="font-bold text-slate-800 text-sm">Hemoglobin</p>
                  <p className="text-xs text-slate-500">Ref: 13.8 - 17.2 g/dL</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-slate-800">14.5</span>
                  <span className="text-xs text-success bg-success/10 px-2 py-0.5 rounded font-bold">Normal</span>
                </div>
              </div>

              <div className="flex justify-between items-center p-3 border-b border-slate-200 bg-white">
                <div>
                  <p className="font-bold text-slate-800 text-sm">White Blood Cells</p>
                  <p className="text-xs text-slate-500">Ref: 4.5 - 11.0 10^9/L</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-slate-800">6.8</span>
                  <span className="text-xs text-success bg-success/10 px-2 py-0.5 rounded font-bold">Normal</span>
                </div>
              </div>

              <div className="flex justify-between items-center p-3 bg-danger/5">
                <div>
                  <p className="font-bold text-danger text-sm flex items-center gap-1"><AlertTriangle size={14}/> LDL Cholesterol</p>
                  <p className="text-xs text-slate-500">Ref: &lt; 100 mg/dL</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-danger">142</span>
                  <span className="text-xs text-danger bg-danger/10 px-2 py-0.5 rounded font-bold">High</span>
                </div>
              </div>
            </div>
          </div>

          {/* AI Impression */}
          <div className="bg-primary/5 border border-primary/20 rounded-xl p-5 mb-auto">
            <h3 className="text-sm font-bold text-primary flex items-center gap-2 mb-2">
              <CheckCircle2 size={16} /> Clinical Engine Impression
            </h3>
            <p className="text-sm text-slate-700 leading-relaxed">
              Overall results are within normal limits with the exception of elevated LDL Cholesterol. Recommend reviewing lipid profile and discussing dietary changes or statin therapy during next consultation.
            </p>
          </div>

          {/* Action Button */}
          <button 
            onClick={onClose}
            className="w-full mt-6 py-3 bg-slate-800 text-white font-bold rounded-xl shadow-md hover:bg-slate-700 transition-colors"
          >
            Acknowledge & Close
          </button>

        </div>
      </div>
    </Modal>
  );
}
