import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileSignature, Filter, Plus, Search, CheckCircle2, Clock, AlertTriangle } from 'lucide-react';
import { useToast } from '../components/ui/ToastProvider';

export default function Orders() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState('pending');

  const [orders, setOrders] = useState([
    { id: 'ORD-8921', patient: 'Michael Johnson', type: 'Prescription', details: 'Lisinopril 10mg daily', status: 'pending', priority: 'Routine', date: 'Oct 12, 2026' },
    { id: 'ORD-8922', patient: 'Sarah Smith', type: 'Lab Request', details: 'Comprehensive Metabolic Panel', status: 'pending', priority: 'Urgent', date: 'Oct 12, 2026' },
    { id: 'ORD-8910', patient: 'David Lee', type: 'Referral', details: 'Cardiology Consult', status: 'completed', priority: 'Routine', date: 'Oct 11, 2026' },
    { id: 'ORD-8905', patient: 'Emily Chen', type: 'Prescription', details: 'Amoxicillin 500mg TID', status: 'completed', priority: 'Routine', date: 'Oct 10, 2026' }
  ]);

  const handleSignOrder = (id) => {
    setOrders(prev => prev.map(o => o.id === id ? { ...o, status: 'completed' } : o));
    addToast(`Order ${id} successfully signed and routed.`, 'success');
  };

  const filteredOrders = orders.filter(o => activeTab === 'all' || o.status === activeTab);

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight flex items-center gap-3">
            Clinical Orders
          </h1>
          <p className="text-slate-500 mt-1">Manage, review, and sign active treatment plans and prescriptions.</p>
        </div>
        
        <div className="flex gap-3">
          <button 
            onClick={() => addToast('Opening New Order template...', 'info')}
            className="flex items-center gap-2 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            <Plus size={20} />
            New Order
          </button>
        </div>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
        <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex flex-col md:flex-row justify-between items-center gap-4">
          <div className="flex space-x-1 bg-slate-200/50 p-1 rounded-xl w-full md:w-max">
            {['pending', 'completed', 'all'].map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`px-6 py-2 rounded-lg text-sm font-bold capitalize transition-all ${
                  activeTab === tab 
                    ? 'bg-white text-slate-800 shadow-sm' 
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                {tab}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-3 w-full md:w-auto">
            <div className="relative w-full md:w-64">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <input 
                type="text" 
                placeholder="Search orders..." 
                className="w-full pl-9 pr-4 py-2 bg-white border border-slate-200 rounded-lg text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-all" 
              />
            </div>
            <button 
              onClick={() => addToast('Filters panel opened.', 'info')}
              className="p-2 border border-slate-200 text-slate-600 rounded-lg hover:bg-slate-50 transition-colors shadow-sm"
            >
              <Filter size={18} />
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse min-w-[800px]">
            <thead>
              <tr className="bg-white border-b border-slate-100 text-slate-500 text-xs uppercase tracking-wider">
                <th className="p-4 font-bold">Order ID</th>
                <th className="p-4 font-bold">Patient</th>
                <th className="p-4 font-bold">Type & Details</th>
                <th className="p-4 font-bold">Date</th>
                <th className="p-4 font-bold">Priority</th>
                <th className="p-4 font-bold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredOrders.length > 0 ? (
                filteredOrders.map((order) => (
                  <tr key={order.id} className="hover:bg-slate-50/80 transition-colors group">
                    <td className="p-4 font-medium text-slate-700 text-sm">{order.id}</td>
                    <td className="p-4 font-bold text-slate-800">{order.patient}</td>
                    <td className="p-4">
                      <div className="flex flex-col">
                        <span className="font-bold text-slate-700 text-sm">{order.type}</span>
                        <span className="text-slate-500 text-xs mt-0.5">{order.details}</span>
                      </div>
                    </td>
                    <td className="p-4 text-slate-600 text-sm">{order.date}</td>
                    <td className="p-4">
                      <span className={`px-2.5 py-1 rounded-md text-xs font-bold w-max flex items-center gap-1 ${
                        order.priority === 'Urgent' ? 'bg-danger/10 text-danger' : 'bg-slate-100 text-slate-600'
                      }`}>
                        {order.priority === 'Urgent' && <AlertTriangle size={12} />}
                        {order.priority}
                      </span>
                    </td>
                    <td className="p-4 text-right">
                      {order.status === 'pending' ? (
                        <button 
                          onClick={() => handleSignOrder(order.id)}
                          className="px-4 py-2 bg-primary/10 text-primary hover:bg-primary hover:text-white rounded-lg text-sm font-bold transition-colors"
                        >
                          Review & Sign
                        </button>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-success font-bold text-sm">
                          <CheckCircle2 size={16} /> Signed
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="6" className="p-12 text-center flex flex-col items-center justify-center text-slate-500">
                    <FileSignature size={32} className="text-slate-300 mb-3" />
                    <p className="font-bold text-slate-700">No {activeTab} orders found.</p>
                    <p className="text-sm mt-1">All caught up!</p>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}


