import { useState, useEffect, useCallback } from 'react';
import { FrontendAPI } from '../../services/api';
import { ShieldAlert, Search, Filter, Download } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';

export default function AuditLogs() {
  const { addToast } = useToast();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filterAction, setFilterAction] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');

  const actions = [
    'All', 'READ_ALL_PATIENTS', 'READ_PATIENT', 'POST:patients.create_patient', 'PUT:patients.update_patient',
    'POST:appointments.create_appointment', 'PUT:appointments.update_appointment', 'FINALIZE_CONSULTATION',
    'RECONCILE_MEDICATION', 'AI_FEEDBACK_REVIEWED', 'REVIEWED_MIGRATION', 'DIRECTORY_ACTIVATED'
  ];


  const fetchLogs = useCallback(async () => {
    setLoading(true);
    try {
      const filters = {
        limit: 100
      };
      if (filterAction !== 'All') filters.action = filterAction;
      const res = await FrontendAPI.adminGetAuditLogs(filters);
      setLogs(res);
    } catch (err) {
      console.error(err);
      addToast('Failed to load audit logs.', 'error');
    } finally {
      setLoading(false);
    }
  }, [filterAction, addToast]);
  useEffect(() => {
    fetchLogs();
  }, [filterAction, fetchLogs]);

  const filteredLogs = logs.filter(log => {
    const userMatch = (log.userId || log.actorId || '').toLowerCase().includes(searchQuery.toLowerCase());
    const actionMatch = (log.action || '').toLowerCase().includes(searchQuery.toLowerCase());
    const detailsRaw = typeof log.details === 'string' ? log.details : JSON.stringify(log.details || '');
    const detailsMatch = detailsRaw.toLowerCase().includes(searchQuery.toLowerCase());
    return userMatch || actionMatch || detailsMatch;
  });

  const exportCSV = () => {
    if (filteredLogs.length === 0) {
      addToast('No logs to export.', 'info');
      return;
    }
    const headers = ['Timestamp', 'Actor ID', 'Role', 'Action', 'Resource', 'Details'];
    const rows = filteredLogs.map(l => [
      l.timestamp || '',
      l.userId || l.actorId || '',
      l.role || '',
      l.action || '',
      l.resource || '',
      typeof l.details === 'string' ? l.details : JSON.stringify(l.details || '')
    ]);

    const csvContent = [headers.join(','), ...rows.map(e => e.map(val => `"${String(val).replace(/^([\s]*[=+\-@])/, "'$1").replace(/"/g, '""')}"`).join(","))].join("\n");

    const encodedUri = URL.createObjectURL(new Blob([csvContent], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `ehr_nexus_audit_logs_${new Date().toISOString().split('T')[0]}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(encodedUri), 1000);
    addToast('Audit logs exported successfully.', 'success');
  };

  return (
    <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-end gap-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-2">
            <ShieldAlert className="text-primary" size={32} />
            Audit Logs
          </h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Monitor system transactions and access activity logs.</p>
        </div>
        <button
          onClick={exportCSV}
          className="flex items-center gap-2 px-4 py-2.5 bg-primary text-white rounded-xl hover:bg-primary/95 transition-all shadow-md shadow-primary/10 font-bold text-sm"
        >
          <Download size={18} />
          Export CSV
        </button>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white dark:bg-slate-800 p-4 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 flex flex-col md:flex-row gap-4 items-center">
        <div className="relative flex-1 w-full">
          <Search className="absolute left-4 top-3 text-slate-400" size={18} />
          <input
            type="text"
            placeholder="Search logs by email, action, details..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl pl-11 pr-4 py-2.5 text-sm text-slate-800 dark:text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-primary/20 transition-all"
          />
        </div>
        <div className="flex gap-3 w-full md:w-auto">
          <div className="relative flex-1 md:flex-none">
            <Filter className="absolute left-3 top-3 text-slate-400" size={16} />
            <select
              value={filterAction}
              onChange={(e) => setFilterAction(e.target.value)}
              className="w-full md:w-56 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl pl-9 pr-4 py-2.5 text-sm text-slate-700 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-primary/20 appearance-none cursor-pointer"
            >
              {actions.map(act => <option key={act} value={act}>{act} Action</option>)}
            </select>
          </div>
        </div>
      </div>

      {/* Logs Table */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700/60 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50 dark:bg-slate-900 border-b border-slate-100 dark:border-slate-700 text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">
                <th className="p-4">Timestamp</th>
                <th className="p-4">User</th>
                <th className="p-4">Role</th>
                <th className="p-4">Action</th>
                <th className="p-4">Resource</th>
                <th className="p-4">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-700 text-sm text-slate-700 dark:text-slate-300">
              {loading ? (
                <tr>
                  <td colSpan="6" className="p-8 text-center text-slate-400">Loading audit logs...</td>
                </tr>
              ) : filteredLogs.length > 0 ? (
                filteredLogs.map(log => (
                  <tr key={log.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-700/20 transition-colors">
                    <td className="p-4 whitespace-nowrap text-xs text-slate-500 dark:text-slate-400 font-mono">
                      {log.timestamp ? new Date(log.timestamp).toLocaleString() : 'N/A'}
                    </td>
                    <td className="p-4 font-medium text-slate-800 dark:text-slate-100">{log.userId || log.actorId || 'Unresolved legacy actor'}</td>
                    <td className="p-4">
                      <span className="px-2 py-0.5 text-xs rounded-full bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 font-semibold">
                        {log.role || 'System'}
                      </span>
                    </td>
                    <td className="p-4">
                      <span className={`px-2 py-1 text-xs rounded-md font-bold ${
                        log.action.includes('CREATE') ? 'bg-green-50 text-green-700 dark:bg-green-950/20 dark:text-green-400' :
                        log.action.includes('UPDATE') ? 'bg-amber-50 text-amber-700 dark:bg-amber-950/20 dark:text-amber-400' :
                        log.action.includes('DELETE') ? 'bg-red-50 text-red-700 dark:bg-red-950/20 dark:text-red-400' :
                        'bg-blue-50 text-blue-700 dark:bg-blue-950/20 dark:text-blue-400'
                      }`}>
                        {log.action}
                      </span>
                    </td>
                    <td className="p-4 text-xs font-mono max-w-xs truncate">{log.resource}</td>
                    <td className="p-4 text-xs text-slate-500 dark:text-slate-400 max-w-sm truncate" title={typeof log.details === 'string' ? log.details : JSON.stringify(log.details || '')}>{typeof log.details === 'string' ? log.details : JSON.stringify(log.details || '')}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan="6" className="p-8 text-center text-slate-400">No audit logs found matching criteria.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
