import React from 'react';
import { FileSignature, Filter, Plus } from 'lucide-react';

export default function Orders() {
  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-6xl mx-auto">
      <div className="flex justify-between items-center glass-panel p-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-3">
            <FileSignature className="text-primary" />
            Clinical Orders
          </h1>
          <p className="text-slate-500 mt-1">Manage active treatment plans and prescriptions</p>
        </div>
        
        <div className="flex gap-3">
          <button className="flex items-center gap-2 px-4 py-2 bg-slate-100 text-slate-700 rounded-xl hover:bg-slate-200 transition-colors font-medium">
            <Filter size={18} />
            Filter
          </button>
          <button className="flex items-center gap-2 px-4 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 transition-colors font-medium shadow-md shadow-primary/20">
            <Plus size={18} />
            New Order
          </button>
        </div>
      </div>

      <div className="glass-panel p-12 text-center flex flex-col items-center justify-center">
        <div className="w-16 h-16 bg-slate-50 rounded-full flex items-center justify-center mb-4">
          <FileSignature className="text-slate-400" size={32} />
        </div>
        <h3 className="text-lg font-bold text-slate-700 mb-2">No Active Orders</h3>
        <p className="text-slate-500 max-w-md">
          There are currently no active clinical orders or treatment plans. You can create a new order directly or generate one from an ongoing consultation.
        </p>
      </div>
    </div>
  );
}
