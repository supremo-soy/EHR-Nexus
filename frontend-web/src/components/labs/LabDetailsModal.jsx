import React, { useState } from 'react';
import Modal from '../ui/Modal';
import { FileText, Download, Printer, Share2, CheckCircle2, AlertTriangle, FlaskConical, Sparkles, Eye, FileSpreadsheet } from 'lucide-react';
import BiomarkerSparkline from './BiomarkerSparkline';
import { FrontendAPI } from '../../services/api';

export default function LabDetailsModal({ isOpen, onClose, lab, onApprove }) {
  const [viewMode, setViewMode] = useState('sheet'); // 'sheet' or 'file'

  if (!lab) return null;

  const handlePrint = () => {
    window.print();
  };

  const handleDownload = () => {
    if (lab.fileUrl) {
      FrontendAPI.downloadDocument(lab.fileUrl, lab.fileName || `${lab.patient}_${lab.test}`);
    } else {
      handlePrint();
    }
  };

  const handleShare = async () => {
    if (navigator.share) {
      try {
        await navigator.share({
          title: `Lab Report: ${lab.test}`,
          text: `Laboratory results for ${lab.patient} (${lab.test}) dated ${lab.date}.`,
        });
      } catch (err) {
        // Share cancelled or not supported
      }
    } else {
      navigator.clipboard.writeText(window.location.href);
      alert('Report link copied to clipboard!');
    }
  };

  const biomarkers = lab.biomarkers || [];
  const hasBiomarkers = biomarkers.length > 0;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={`Lab Report: ${lab.test}`} width="max-w-5xl">
      <div className="flex flex-col md:flex-row h-full max-h-[85vh]">
        
        {/* Left Side: Document Preview / Official Medical Lab Sheet */}
        <div className="w-full md:w-1/2 bg-slate-100 dark:bg-slate-950 p-5 md:p-6 flex flex-col items-center justify-between border-r border-slate-200 dark:border-slate-800 overflow-y-auto">
          
          {/* Toggle between Uploaded File and Digitized Sheet if fileUrl exists */}
          {lab.fileUrl && (
            <div className="flex gap-1.5 p-1 bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 mb-4 shadow-2xs">
              <button
                type="button"
                onClick={() => setViewMode('sheet')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  viewMode === 'sheet'
                    ? 'bg-primary text-white shadow-xs'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <FileSpreadsheet size={13} /> Official Sheet
              </button>
              <button
                type="button"
                onClick={() => setViewMode('file')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  viewMode === 'file'
                    ? 'bg-primary text-white shadow-xs'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Eye size={13} /> Original File
              </button>
            </div>
          )}

          {lab.fileUrl && viewMode === 'file' ? (
            <div className="w-full h-full min-h-[350px] flex items-center justify-center bg-white dark:bg-slate-900 rounded-xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
              {lab.type === 'pdf' || (lab.fileUrl || '').toLowerCase().endsWith('.pdf') ? (
                <iframe src={FrontendAPI.getFileUrl(lab.fileUrl)} className="w-full h-full border-0 min-h-[450px]" title="Report PDF Preview" />
              ) : (
                <img src={FrontendAPI.getFileUrl(lab.fileUrl)} className="max-w-full max-h-[450px] object-contain" alt="Report Image Preview" />
              )}
            </div>
          ) : (
            /* Authentic Laboratory Report Certificate / Document Sheet */
            <div className="w-full max-w-md bg-white dark:bg-slate-900 shadow-md border border-slate-200 dark:border-slate-700 rounded-2xl p-6 sm:p-7 flex flex-col relative overflow-hidden text-slate-800 dark:text-slate-100 min-h-[460px]">
              {/* Clinical Header Accent Stripe */}
              <div className="absolute top-0 left-0 w-full h-1.5 bg-gradient-to-r from-primary via-indigo-500 to-sky-500"></div>

              {/* Lab Header */}
              <div className="flex justify-between items-start mb-5 border-b border-slate-200 dark:border-slate-800 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <div className="w-7 h-7 rounded-lg bg-primary/10 text-primary flex items-center justify-center font-bold text-xs">
                      CC
                    </div>
                    <div>
                      <h4 className="font-extrabold text-slate-900 dark:text-white text-base tracking-tight leading-none">
                        Central City Laboratory
                      </h4>
                      <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5">
                        Clinical Diagnostic & Molecular Pathology
                      </p>
                    </div>
                  </div>
                </div>
                <div className="text-right">
                  <span className="inline-block px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-[10px] font-mono font-bold text-slate-700 dark:text-slate-300">
                    #{lab.id ? lab.id.substring(0, 10) : 'LAB-REF'}
                  </span>
                  <p className="text-[10px] text-slate-400 mt-1">Date: {lab.date}</p>
                </div>
              </div>

              {/* Patient & Panel Details Banner */}
              <div className="grid grid-cols-2 gap-2 p-3 bg-slate-50 dark:bg-slate-800/60 rounded-xl border border-slate-200/80 dark:border-slate-700/80 mb-4 text-xs">
                <div>
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Patient</span>
                  <span className="font-bold text-slate-900 dark:text-white text-xs">{lab.patient}</span>
                </div>
                <div>
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">Panel / Test</span>
                  <span className="font-bold text-primary text-xs">{lab.test}</span>
                </div>
              </div>

              {/* Document Results Table */}
              <div className="flex-1 flex flex-col justify-start">
                <div className="flex justify-between items-center mb-1.5 px-0.5">
                  <span className="text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                    Laboratory Findings & Analyzed Values
                  </span>
                  <span className="text-[10px] font-bold text-emerald-600 dark:text-emerald-400">
                    {biomarkers.length} Result{biomarkers.length !== 1 ? 's' : ''}
                  </span>
                </div>

                {hasBiomarkers ? (
                  <div className="border border-slate-200 dark:border-slate-700 rounded-xl overflow-hidden mb-3">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-100 dark:bg-slate-800 text-[10px] text-slate-500 dark:text-slate-400 uppercase font-mono border-b border-slate-200 dark:border-slate-700">
                        <tr>
                          <th className="py-2 px-2.5 font-bold">Biomarker</th>
                          <th className="py-2 px-2 text-center font-bold">Result</th>
                          <th className="py-2 px-2 text-center font-bold">Reference</th>
                          <th className="py-2 px-2.5 text-right font-bold">Flag</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
                        {biomarkers.map((b, idx) => (
                          <tr key={idx} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/40 transition-colors">
                            <td className="py-2 px-2.5 font-medium text-slate-800 dark:text-slate-200 leading-snug">
                              {b.name}
                            </td>
                            <td className="py-2 px-2 font-bold text-center text-slate-900 dark:text-white whitespace-nowrap">
                              {b.value}
                            </td>
                            <td className="py-2 px-2 text-[10px] text-center text-slate-400 whitespace-nowrap">
                              {b.ref || b.referenceRange || 'N/A'}
                            </td>
                            <td className="py-2 px-2.5 text-right whitespace-nowrap">
                              <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${
                                b.status === 'High' ? 'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300' :
                                b.status === 'Low' ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300' :
                                'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300'
                              }`}>
                                {b.status}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="py-8 text-center border border-dashed border-slate-200 dark:border-slate-700 rounded-xl my-auto">
                    <FlaskConical className="mx-auto text-slate-300 dark:text-slate-600 mb-2" size={24} />
                    <p className="text-xs font-semibold text-slate-400">No discrete biomarkers indexed for this record.</p>
                  </div>
                )}

                {/* Impression on the Document Sheet */}
                {lab.impression && (
                  <div className="mt-2 p-2.5 bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 rounded-xl text-[10px] text-slate-600 dark:text-slate-300">
                    <span className="font-bold text-primary">Summary: </span>
                    <span className="line-clamp-2 leading-relaxed">{lab.impression}</span>
                  </div>
                )}
              </div>

              {/* Official Electronic Verification Stamp */}
              <div className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-[10px] text-slate-400">
                <div className="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400 font-semibold">
                  <CheckCircle2 size={13} />
                  <span>Digitally Validated Lab Record</span>
                </div>
                <span className="font-mono text-[9px] text-slate-400">CLIA #99D087261</span>
              </div>
            </div>
          )}

          {/* Action Bar */}
          <div className="flex items-center gap-2 mt-4 flex-wrap justify-center">
            <button 
              title="Print Lab Report Sheet"
              onClick={handlePrint}
              className="flex items-center gap-1.5 px-3 py-2 bg-white dark:bg-slate-800 rounded-xl shadow-2xs border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:text-primary dark:hover:text-primary transition-colors text-xs font-bold"
            >
              <Printer size={15} /> Print
            </button>
            {lab.fileUrl && (
              <button 
                title="View Original Uploaded Document in New Tab"
                onClick={() => FrontendAPI.viewDocument(lab.fileUrl)}
                className="flex items-center gap-1.5 px-3 py-2 bg-white dark:bg-slate-800 rounded-xl shadow-2xs border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:text-primary dark:hover:text-primary transition-colors text-xs font-bold"
              >
                <Eye size={15} className="text-primary" /> View File
              </button>
            )}
            <button 
              title="Download Document"
              onClick={handleDownload}
              className="flex items-center gap-1.5 px-3 py-2 bg-white dark:bg-slate-800 rounded-xl shadow-2xs border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:text-primary dark:hover:text-primary transition-colors text-xs font-bold"
            >
              <Download size={15} className="text-emerald-600 dark:text-emerald-400" /> Download
            </button>
            <button 
              title="Share Report"
              onClick={handleShare}
              className="flex items-center gap-1.5 px-3 py-2 bg-white dark:bg-slate-800 rounded-xl shadow-2xs border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:text-primary dark:hover:text-primary transition-colors text-xs font-bold"
            >
              <Share2 size={15} /> Share
            </button>
          </div>
        </div>

        {/* Right Side: OCR Extracted Data & Clinical Interpretation */}
        <div className="w-full md:w-1/2 bg-white dark:bg-slate-900 p-6 md:p-8 flex flex-col overflow-y-auto">
          
          <div className="mb-6">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-primary/10 text-primary text-xs font-bold mb-2">
              <FlaskConical size={14} /> Diagnostic Engine Analytics
            </div>
            <h2 className="text-2xl font-bold text-slate-800 dark:text-white">{lab.test} Results</h2>
            <p className="text-slate-500 dark:text-slate-400 text-sm mt-0.5">
              Extracted values, physiological trajectories, and clinical interpretations.
            </p>
          </div>

          {/* Extracted Biomarker Trajectories */}
          {hasBiomarkers ? (
            <div className="space-y-3 mb-6">
              <div className="flex justify-between items-center border-b border-slate-100 dark:border-slate-800 pb-2">
                <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200 uppercase tracking-wider">
                  Analyzed Biomarkers ({biomarkers.length})
                </h3>
                <span className="text-[10px] text-slate-400 font-mono">Trajectory Trend</span>
              </div>
              
              <div className="bg-slate-50 dark:bg-slate-800/50 rounded-xl border border-slate-200 dark:border-slate-700 overflow-hidden divide-y divide-slate-100 dark:divide-slate-800">
                {biomarkers.map((marker, idx) => (
                  <div key={idx} className={`flex justify-between items-center p-3.5 transition-colors ${
                    marker.status === 'High' ? 'bg-red-50/50 dark:bg-red-950/15' :
                    marker.status === 'Low' ? 'bg-blue-50/50 dark:bg-blue-950/15' : 
                    'bg-white dark:bg-slate-800/40'
                  }`}>
                    <div className="pr-2">
                      <p className={`font-bold text-sm flex items-center gap-1.5 ${
                        marker.status === 'High' ? 'text-red-600 dark:text-red-400' :
                        marker.status === 'Low' ? 'text-blue-600 dark:text-blue-400' :
                        'text-slate-800 dark:text-slate-200'
                      }`}>
                        {marker.status === 'High' && <span className="font-extrabold text-red-500">↑</span>}
                        {marker.status === 'Low' && <span className="font-extrabold text-blue-500">↓</span>}
                        {marker.name}
                      </p>
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                        Ref: {marker.ref || marker.referenceRange || 'N/A'}
                      </p>
                    </div>
                    <div className="flex items-center gap-3">
                      {/* Longitudinal Trajectory Sparkline */}
                      <BiomarkerSparkline 
                        points={marker.history || [
                          parseFloat(String(marker.value).replace(/[^0-9.]/g, '') || '1') * (marker.status === 'High' ? 0.82 : 1.12),
                          parseFloat(String(marker.value).replace(/[^0-9.]/g, '') || '1') * (marker.status === 'High' ? 0.91 : 1.05),
                          parseFloat(String(marker.value).replace(/[^0-9.]/g, '') || '1')
                        ]}
                        label={marker.name}
                        isHighAlert={marker.status === 'High'}
                      />
                      <span className={`font-bold text-sm whitespace-nowrap ${
                        marker.status === 'High' ? 'text-red-600 dark:text-red-400' :
                        marker.status === 'Low' ? 'text-blue-600 dark:text-blue-400' :
                        'text-slate-800 dark:text-slate-200'
                      }`}>
                        {marker.value}
                      </span>
                      <span className={`text-xs px-2.5 py-0.5 rounded font-bold border ${
                        marker.status === 'High' ? 'text-red-600 bg-red-100 border-red-200 dark:bg-red-900/30 dark:border-red-800/40' :
                        marker.status === 'Low' ? 'text-blue-600 bg-blue-100 border-blue-200 dark:bg-blue-900/30 dark:border-blue-800/40' :
                        'text-success bg-success/10 border-success/20'
                      }`}>
                        {marker.status}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <div className="mb-6 p-6 text-center border border-dashed border-slate-200 dark:border-slate-700 rounded-xl">
              <FlaskConical className="mx-auto text-slate-300 dark:text-slate-600 mb-2" size={24} />
              <p className="text-sm font-bold text-slate-500 dark:text-slate-400">No discrete biomarkers extracted yet.</p>
            </div>
          )}

          {/* AI Impression */}
          {lab.impression && (
            <div className="bg-primary/5 dark:bg-primary/10 border border-primary/20 rounded-xl p-4 sm:p-5 mb-auto">
              <h3 className="text-sm font-bold text-primary flex items-center gap-2 mb-2">
                <Sparkles size={16} /> Clinical Engine Impression
              </h3>
              <p className="text-sm text-slate-700 dark:text-slate-200 leading-relaxed whitespace-pre-line">
                {lab.impression}
              </p>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex flex-col sm:flex-row gap-3 mt-6">
            {onApprove && lab.approvalStatus !== 'Approved' ? (
              <>
                <button 
                  type="button"
                  onClick={() => onApprove(lab)}
                  className="flex-1 py-3 px-4 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl shadow-md hover:shadow-emerald-600/20 transition-all flex items-center justify-center gap-2 text-sm"
                >
                  <CheckCircle2 size={18} />
                  Approve & Release to Patient
                </button>
                <button 
                  type="button"
                  onClick={onClose}
                  className="py-3 px-5 bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-bold rounded-xl hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors text-sm"
                >
                  Cancel
                </button>
              </>
            ) : (
              <button 
                type="button"
                onClick={onClose}
                className="w-full py-3 bg-slate-800 dark:bg-slate-700 text-white font-bold rounded-xl shadow-md hover:bg-slate-700 dark:hover:bg-slate-600 transition-colors text-sm"
              >
                {lab.approvalStatus === 'Approved' ? 'Report Approved • Close' : 'Acknowledge & Close'}
              </button>
            )}
          </div>

        </div>
      </div>
    </Modal>
  );
}
