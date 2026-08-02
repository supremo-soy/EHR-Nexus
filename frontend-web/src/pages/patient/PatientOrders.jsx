import React, { useState, useEffect } from 'react';
import { FileText, Download, Clock, CheckCircle, FileSignature, Loader2, Pill, TestTube2, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';

export default function PatientOrders() {
  const { currentUser } = useAuth();
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    if (currentUser && currentUser.uid) {
      FrontendAPI.getOrders().then(res => {
        if (isMounted) {
          setOrders(res);
          setLoading(false);
        }
      }).catch(err => {
        console.error("Failed to load orders", err);
        if (isMounted) setLoading(false);
      });
    } else {
      if (isMounted) setLoading(false);
    }
    return () => { isMounted = false; };
  }, [currentUser]);

  if (loading) {
    return (
      <div className="h-full flex flex-col items-center justify-center text-slate-400 min-h-[60vh]">
        <Loader2 className="animate-spin mb-4" size={32} />
        <p className="font-medium">Loading Orders...</p>
      </div>
    );
  }

  const getPriorityColor = (priority) => {
    switch(priority?.toLowerCase()) {
      case 'urgent': return 'text-red-600 bg-red-50 border-red-200';
      case 'routine': return 'text-blue-600 bg-blue-50 border-blue-200';
      default: return 'text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-800/50 border-slate-200 dark:border-slate-700';
    }
  };

  const getStatusIcon = (status) => {
    switch(status?.toLowerCase()) {
      case 'completed': return <CheckCircle2 className="text-emerald-500" size={16} />;
      case 'pending': return <AlertTriangle className="text-amber-500" size={16} />;
      default: return null;
    }
  };

  const handleDownloadPDF = async () => {
    try {
      const html2pdf = (await import('html2pdf.js')).default;
      const element = document.getElementById('pdf-content-orders');
      html2pdf().set({
        margin: 1,
        filename: 'Orders.pdf',
        html2canvas: { scale: 2 },
        jsPDF: { format: 'letter', orientation: 'portrait' }
      }).from(element).save();
    } catch (e) {
      console.error("PDF generation error:", e);
      alert("Failed to load PDF generator. Please check your internet connection and try again.");
    }
  };

  return (
    <div id="pdf-content-orders" className="space-y-6 animate-in fade-in duration-500 max-w-5xl mx-auto">
      <div className="flex justify-between items-end">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
            <FileSignature className="text-primary" />
            Doctor's Orders
          </h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Review active prescriptions, laboratory requests, and treatment orders.</p>
        </div>
        <button onClick={handleDownloadPDF} className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-medium text-sm">
          <Download size={16} /> Download PDF
        </button>
      </div>

      {orders.length === 0 ? (
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 p-12 text-center">
          <FileSignature className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-500 dark:text-slate-400 mb-4" />
          <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-2">No Active Orders</h3>
          <p className="text-slate-500 dark:text-slate-400 max-w-md mx-auto">
            You don't have any pending or completed orders.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {orders.map((order) => (
            <div key={order.id} className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700/60 overflow-hidden hover:shadow-md transition-shadow">
              <div className="p-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/50 flex justify-between items-start">
                <div className="flex items-center gap-3">
                  <div className={`p-2 rounded-xl ${
                    order.type === 'Medication' 
                      ? 'bg-indigo-50 text-indigo-600 dark:bg-indigo-950/40 dark:text-indigo-400' 
                      : 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400'
                  }`}>
                    {order.type === 'Medication' ? <Pill size={20} /> : <TestTube2 size={20} />}
                  </div>
                  <div>
                    <span className="text-sm font-bold text-slate-800 dark:text-slate-100 block">{order.type}</span>
                    <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{order.date}</span>
                  </div>
                </div>
                <div className={`px-2.5 py-1 rounded-full border text-xs font-bold ${getPriorityColor(order.priority)}`}>
                  {order.priority}
                </div>
              </div>
              <div className="p-5">
                <div className="mb-4">
                  <h4 className="text-sm font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Details</h4>
                  <p className="text-slate-800 dark:text-slate-200 font-medium">{order.details}</p>
                  {order.pdfUrl && (
                    <button onClick={() => FrontendAPI.viewDocument(order.pdfUrl)} className="mt-3 inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-300 rounded-lg text-sm font-bold hover:bg-blue-100 dark:hover:bg-blue-900/50 transition-colors">
                      <FileSignature size={14} /> View Prescription PDF
                    </button>
                  )}
                </div>
                
                <div className="flex justify-between items-center pt-4 border-t border-slate-100 dark:border-slate-700">
                  <div className="flex items-center gap-2">
                    {getStatusIcon(order.status)}
                    <span className="text-sm font-semibold capitalize text-slate-700 dark:text-slate-300">{order.status}</span>
                  </div>
                  <div className="text-sm text-slate-500 dark:text-slate-400 font-medium">
                    Dr. {order.doctor || 'Assigned Doctor'}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
