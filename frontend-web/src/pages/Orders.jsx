import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileSignature, Filter, Plus, Search, CheckCircle2, Clock, AlertTriangle, ChevronUp, ChevronDown, User, Loader2, UploadCloud, Eye, FileText } from 'lucide-react';
import { useToast } from '../components/ui/ToastProvider';
import NewOrderModal from '../components/orders/NewOrderModal';
import UploadLabModal from '../components/labs/UploadLabModal';
import Skeleton from '../components/ui/Skeleton';
import EmptyState from '../components/ui/EmptyState';

export default function Orders() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [activeTab, setActiveTab] = useState('pending');
  const [isNewOrderOpen, setIsNewOrderOpen] = useState(false);
  const [selectedOrderForUpload, setSelectedOrderForUpload] = useState(null);

  // Search, Filter, Sort state
  const [searchQuery, setSearchQuery] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('All');
  const [typeFilter, setTypeFilter] = useState('All');
  const [isFilterMenuOpen, setIsFilterMenuOpen] = useState(false);
  const [sortField, setSortField] = useState('date');
  const [sortDirection, setSortDirection] = useState('desc');

  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);

  React.useEffect(() => {
    let isMounted = true;
    import('../services/api').then(({ FrontendAPI }) => {
      FrontendAPI.getOrders().then(res => {
        if (isMounted) {
          setOrders(res);
          setLoading(false);
        }
      });
    });
    return () => { isMounted = false };
  }, []);

  const handleSignOrder = async (id) => {
    try {
      const { FrontendAPI } = await import('../services/api');
      await FrontendAPI.updateOrder(id, { status: 'completed' });
      setOrders(prev => prev.map(o => o.id === id ? { ...o, status: 'completed' } : o));
      addToast(`Order ${id} successfully signed and routed.`, 'success');
    } catch (err) {
      addToast(`Failed to sign order ${id}.`, 'error');
    }
  };

  const handleSort = (field) => {
    if (sortField === field) {
      setSortDirection(sortDirection === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortDirection('asc');
    }
  };

  let processedOrders = orders.filter(o => {
    const matchesTab = activeTab === 'all' || o.status === activeTab;
    
    const query = searchQuery.toLowerCase();
    const matchesSearch = 
      String(o.patient || '').toLowerCase().includes(query) ||
      String(o.id || '').toLowerCase().includes(query) ||
      String(o.details || '').toLowerCase().includes(query);
      
    const matchesPriority = priorityFilter === 'All' || o.priority === priorityFilter;
    const matchesType = typeFilter === 'All' || o.type === typeFilter;
    
    return matchesTab && matchesSearch && matchesPriority && matchesType;
  });

  processedOrders.sort((a, b) => {
    const aVal = String(a[sortField] || '').toLowerCase();
    const bVal = String(b[sortField] || '').toLowerCase();
    if (aVal < bVal) return sortDirection === 'asc' ? -1 : 1;
    if (aVal > bVal) return sortDirection === 'asc' ? 1 : -1;
    return 0;
  });

  if (loading) {
    return (
      <div className="space-y-6 max-w-7xl mx-auto">
        <Skeleton.StatCard count={3} />
        <Skeleton.Table rows={6} cols={6} />
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-in fade-in duration-500 max-w-7xl mx-auto">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-3">
            Clinical Orders
          </h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Manage, review, and sign active treatment plans and prescriptions.</p>
        </div>
        
        <div className="flex gap-3">
          <button 
            onClick={() => setIsNewOrderOpen(true)}
            className="flex items-center gap-2 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            <Plus size={20} />
            New Order
          </button>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
        <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50/50 flex flex-col md:flex-row justify-between items-center gap-4">
          <div className="flex space-x-1 bg-slate-200/50 p-1 rounded-xl w-full md:w-max">
            {['pending', 'completed', 'all'].map((tab) => (
              <button
                key={tab}
                onClick={() => setActiveTab(tab)}
                className={`px-6 py-2 rounded-lg text-sm font-bold capitalize transition-all ${
                  activeTab === tab 
                    ? 'bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100 shadow-sm' 
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:text-slate-200'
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
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-all" 
              />
            </div>
            
            <div className="relative">
              <button 
                onClick={() => setIsFilterMenuOpen(!isFilterMenuOpen)}
                className="p-2 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 rounded-lg hover:bg-slate-50 dark:bg-slate-800/50 transition-colors shadow-sm relative"
              >
                <Filter size={18} />
                {(priorityFilter !== 'All' || typeFilter !== 'All') && (
                  <span className="w-2 h-2 rounded-full bg-primary absolute top-1 right-1"></span>
                )}
              </button>

              {isFilterMenuOpen && (
                <div className="absolute right-0 top-full mt-2 w-64 bg-white dark:bg-slate-800 rounded-xl shadow-xl border border-slate-100 dark:border-slate-700/60 p-4 z-10 animate-in fade-in slide-in-from-top-2">
                  <div className="mb-4">
                    <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Priority</label>
                    <select 
                      value={priorityFilter}
                      onChange={(e) => setPriorityFilter(e.target.value)}
                      className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-lg py-2 px-3 text-sm outline-none"
                    >
                      <option value="All">All Priorities</option>
                      <option value="Urgent">Urgent</option>
                      <option value="Routine">Routine</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-2">Type</label>
                    <select 
                      value={typeFilter}
                      onChange={(e) => setTypeFilter(e.target.value)}
                      className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-lg py-2 px-3 text-sm outline-none"
                    >
                      <option value="All">All Types</option>
                      <option value="Medication">Medication</option>
                      <option value="Laboratory">Laboratory</option>
                      <option value="Imaging">Imaging</option>
                    </select>
                  </div>
                  <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700/60 flex justify-end">
                    <button 
                      onClick={() => { setPriorityFilter('All'); setTypeFilter('All'); }}
                      className="text-xs font-semibold text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:text-slate-100"
                    >
                      Clear Filters
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse min-w-[800px]">
            <thead>
              <tr className="bg-white dark:bg-slate-800 border-b border-slate-100 dark:border-slate-700/60 text-slate-500 dark:text-slate-400 text-xs uppercase tracking-wider">
                <th className="p-4 font-bold">Order ID</th>
                <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50" onClick={() => handleSort('patient')}>
                  <div className="flex items-center gap-1">Patient {sortField === 'patient' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                </th>
                <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50" onClick={() => handleSort('type')}>
                  <div className="flex items-center gap-1">Type & Details {sortField === 'type' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                </th>
                <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50" onClick={() => handleSort('date')}>
                  <div className="flex items-center gap-1">Date {sortField === 'date' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                </th>
                <th className="p-4 font-bold cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50" onClick={() => handleSort('priority')}>
                  <div className="flex items-center gap-1">Priority {sortField === 'priority' && (sortDirection === 'asc' ? <ChevronUp size={14}/> : <ChevronDown size={14}/>)}</div>
                </th>
                <th className="p-4 font-bold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {processedOrders.length > 0 ? (
                processedOrders.map((order) => (
                  <tr key={order.id} className="hover:bg-slate-50/80 transition-colors group">
                    <td className="p-4 font-medium text-slate-700 dark:text-slate-200 text-sm">{String(order.id).slice(0, 8)}</td>
                    <td className="p-4 font-bold text-slate-800 dark:text-slate-100">{order.patient}</td>
                    <td className="p-4">
                      <div className="flex flex-col">
                        <span className="font-bold text-slate-700 dark:text-slate-200 text-sm">{order.type}</span>
                        <span className="text-slate-500 dark:text-slate-400 text-xs mt-0.5 max-w-[250px] truncate" title={order.details}>{order.details}</span>
                      </div>
                    </td>
                    <td className="p-4 text-slate-600 dark:text-slate-300 text-sm">{order.date}</td>
                    <td className="p-4">
                      <span className={`px-2.5 py-1 rounded-md text-xs font-bold w-max flex items-center gap-1 ${
                        order.priority === 'Urgent' ? 'bg-danger/10 text-danger' : 'bg-slate-100 text-slate-600 dark:text-slate-300'
                      }`}>
                        {order.priority === 'Urgent' && <AlertTriangle size={12} />}
                        {order.priority}
                      </span>
                    </td>
                    <td className="p-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <button 
                          onClick={() => order.patientId ? navigate(`/workspace/${order.patientId}`) : addToast('Patient ID missing', 'error')}
                          className="p-2 text-slate-400 hover:text-primary hover:bg-primary/5 rounded-lg transition-colors"
                          title="View Patient Chart"
                        >
                          <User size={18} />
                        </button>

                        {/* If an uploaded document exists (e.g. lab result or prescription PDF), show View Document button */}
                        {(order.resultUrl || order.pdfUrl) && (
                          <button 
                            onClick={() => {
                              const fileUrl = order.resultUrl || order.pdfUrl;
                              import('../services/api').then(({ FrontendAPI }) => FrontendAPI.viewDocument(fileUrl));
                            }}
                            className="p-2 text-primary hover:bg-primary/10 rounded-lg transition-colors"
                            title={order.resultUrl ? "View Uploaded Lab Result" : "View Prescription PDF"}
                          >
                            <Eye size={18} />
                          </button>
                        )}

                        {/* Action based on Order Type */}
                        {(order.type === 'Laboratory Request' || order.type === 'Laboratory' || order.type === 'Lab' || order.type === 'Lab Test') ? (
                          order.resultUrl ? (
                            <span className="inline-flex items-center gap-1 text-emerald-600 font-bold text-xs px-2.5 py-1.5 bg-emerald-50 dark:bg-emerald-950/40 rounded-lg border border-emerald-200 dark:border-emerald-800/40">
                              <CheckCircle2 size={13} /> Result Attached
                            </span>
                          ) : (
                            <button 
                              onClick={() => setSelectedOrderForUpload(order)}
                              className="px-3 py-1.5 bg-purple-600 hover:bg-purple-700 text-white rounded-lg text-xs font-bold transition-colors flex items-center gap-1.5 shadow-sm shadow-purple-600/20"
                              title="Attach lab report document"
                            >
                              <UploadCloud size={13} /> Attach Result
                            </button>
                          )
                        ) : order.status === 'pending' ? (
                          <button 
                            onClick={() => handleSignOrder(order.id)}
                            className="px-4 py-2 bg-primary/10 text-primary hover:bg-primary hover:text-white rounded-lg text-sm font-bold transition-colors shadow-sm"
                          >
                            Sign
                          </button>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-success font-bold text-sm px-4 py-2">
                            <CheckCircle2 size={16} /> Signed
                          </span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="6">
                    <EmptyState 
                      type="orders"
                      title={`No ${activeTab.charAt(0).toUpperCase() + activeTab.slice(1)} Orders`}
                      description={`There are currently no clinical orders marked as ${activeTab}.`}
                    />
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <NewOrderModal 
        isOpen={isNewOrderOpen}
        onClose={() => setIsNewOrderOpen(false)}
        onOrderCreated={(newOrder) => {
          setOrders(prev => [newOrder, ...prev]);
        }}
      />

      <UploadLabModal
        isOpen={Boolean(selectedOrderForUpload)}
        onClose={() => setSelectedOrderForUpload(null)}
        order={selectedOrderForUpload}
        onSuccess={(updatedOrder) => {
          setOrders(prev => prev.map(o => o.id === updatedOrder.id ? { ...o, ...updatedOrder } : o));
        }}
        uploaderRole="doctor"
      />
    </div>
  );
}


