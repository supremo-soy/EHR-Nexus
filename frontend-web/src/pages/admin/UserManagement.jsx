import React, { useState, useEffect } from 'react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../../components/ui/ToastProvider';
import { Search, Plus, Filter, Shield, User, MoreVertical } from 'lucide-react';
import Modal from '../../components/ui/Modal';

export default function UserManagement() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const { addToast } = useToast();
  
  const [isInviteModalOpen, setIsInviteModalOpen] = useState(false);
  const [isInviting, setIsInviting] = useState(false);

  useEffect(() => {
    fetchUsers();
  }, []);

  const fetchUsers = () => {
    setLoading(true);
    FrontendAPI.adminGetUsers()
      .then(data => {
        setUsers(data);
      })
      .catch(err => {
        addToast('Failed to fetch users', 'error');
        console.error(err);
      })
      .finally(() => {
        setLoading(false);
      });
  };

  const handleToggleStatus = async (uid, currentStatus) => {
    try {
      await FrontendAPI.adminUpdateUser(uid, { isActive: !currentStatus });
      addToast(`User ${!currentStatus ? 'activated' : 'deactivated'} successfully`, 'success');
      fetchUsers(); // Refresh list
    } catch (err) {
      addToast('Failed to update user status', 'error');
    }
  };

  const handleInviteUser = async (e) => {
    e.preventDefault();
    setIsInviting(true);
    const formData = new FormData(e.target);
    const userData = {
      f_name: formData.get('f_name'),
      m_name: formData.get('m_name'),
      l_name: formData.get('l_name'),
      email: formData.get('email'),
      role: formData.get('role'),
      password: formData.get('password') // In a real app, this would be an invitation flow
    };

    try {
      await FrontendAPI.adminCreateUser(userData);
      addToast('User created successfully', 'success');
      setIsInviteModalOpen(false);
      fetchUsers();
    } catch (err) {
      addToast(err.message || 'Failed to create user', 'error');
    } finally {
      setIsInviting(false);
    }
  };

  const filteredUsers = users.filter(user => 
    (user.name || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    (user.email || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    (user.role || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">User Management</h1>
          <p className="text-slate-500 dark:text-slate-400">Manage hospital staff accounts, roles, and system access.</p>
        </div>
        <button 
          onClick={() => setIsInviteModalOpen(true)}
          className="flex items-center gap-2 px-5 py-2.5 bg-blue-600 text-white font-bold rounded-xl shadow-md shadow-blue-500/20 hover:bg-blue-700 transition-colors"
        >
          <Plus size={18} /> Invite Staff
        </button>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden">
        <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 flex flex-col sm:flex-row gap-4 justify-between bg-slate-50 dark:bg-slate-800/50">
          <div className="relative w-full max-w-md">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
            <input 
              type="text" 
              placeholder="Search by name, email, or role..." 
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100 transition-all text-sm"
            />
          </div>
          <button className="flex items-center gap-2 px-4 py-2 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:bg-slate-800/50 text-sm font-bold">
            <Filter size={16} /> Filters
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-white dark:bg-slate-800 border-b border-slate-100 dark:border-slate-700/60 text-slate-500 dark:text-slate-400 text-xs uppercase tracking-wider">
                <th className="p-4 font-bold">User</th>
                <th className="p-4 font-bold">Role</th>
                <th className="p-4 font-bold">Status</th>
                <th className="p-4 font-bold">Joined</th>
                <th className="p-4 font-bold text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr><td colSpan="5" className="p-8 text-center text-slate-500 dark:text-slate-400">Loading users...</td></tr>
              ) : filteredUsers.length === 0 ? (
                <tr><td colSpan="5" className="p-8 text-center text-slate-500 dark:text-slate-400">No users found.</td></tr>
              ) : (
                filteredUsers.map(user => (
                  <tr key={user.id} className="hover:bg-slate-50 dark:bg-slate-800/50 transition-colors">
                    <td className="p-4">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-full bg-slate-100 flex items-center justify-center text-slate-500 dark:text-slate-400 font-bold shrink-0">
                          {user.name ? user.name.charAt(0).toUpperCase() : <User size={18} />}
                        </div>
                        <div>
                          <p className="font-bold text-slate-800 dark:text-slate-100">{user.name || 'Unnamed User'}</p>
                          <p className="text-sm text-slate-500 dark:text-slate-400">{user.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="p-4">
                      <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold ${
                        user.role === 'Administrator' ? 'bg-purple-100 text-purple-700' :
                        user.role === 'Doctor' ? 'bg-blue-100 text-blue-700' :
                        user.role === 'Secretary' ? 'bg-amber-100 text-amber-700' :
                        user.role === 'Patient' ? 'bg-emerald-100 text-emerald-700' :
                        'bg-slate-100 text-slate-700 dark:text-slate-200'
                      }`}>
                        {user.role === 'Administrator' && <Shield size={12} />}
                        {user.role || 'Patient'}
                      </span>
                    </td>
                    <td className="p-4">
                      <span className={`inline-flex items-center gap-1.5 text-sm font-bold ${user.isActive !== false ? 'text-emerald-600' : 'text-slate-400'}`}>
                        <div className={`w-2 h-2 rounded-full ${user.isActive !== false ? 'bg-emerald-500' : 'bg-slate-300'}`}></div>
                        {user.isActive !== false ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td className="p-4 text-sm text-slate-500 dark:text-slate-400">
                      {user.createdAt ? new Date(user.createdAt).toLocaleDateString() : 'N/A'}
                    </td>
                    <td className="p-4 text-right">
                      <div className="flex justify-end gap-2">
                        <button 
                          onClick={() => handleToggleStatus(user.id, user.isActive !== false)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                            user.isActive !== false 
                              ? 'bg-red-50 text-red-600 hover:bg-red-100' 
                              : 'bg-emerald-50 text-emerald-600 hover:bg-emerald-100'
                          }`}
                        >
                          {user.isActive !== false ? 'Deactivate' : 'Activate'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Modal isOpen={isInviteModalOpen} onClose={() => setIsInviteModalOpen(false)} title="Create Staff Account" width="max-w-md">
        <form onSubmit={handleInviteUser} className="p-6 space-y-4">
          <div className="flex gap-2">
            <div className="flex-1">
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">First Name *</label>
              <input required type="text" name="f_name" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500" placeholder="Jane" />
            </div>
            <div className="w-1/4">
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">M.I.</label>
              <input type="text" name="m_name" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500" placeholder="A." />
            </div>
            <div className="flex-1">
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Last Name *</label>
              <input required type="text" name="l_name" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500" placeholder="Doe" />
            </div>
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Email Address</label>
            <input required type="email" name="email" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500" placeholder="jane.doe@ehrnexus.com" />
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Temporary Password</label>
            <input required type="text" name="password" minLength={6} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500" placeholder="minimum 6 characters" />
          </div>
          <div>
            <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Role</label>
            <select name="role" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-blue-500 bg-white dark:bg-slate-800">
              <option value="Patient">Patient</option>
              <option value="Doctor">Doctor</option>
              <option value="Secretary">Medical Secretary</option>
              <option value="Healthcare Worker">Healthcare Worker (Nurse/Tech)</option>
              <option value="Administrator">System Administrator</option>
            </select>
          </div>
          
          <div className="pt-4 flex gap-3">
            <button type="button" onClick={() => setIsInviteModalOpen(false)} className="flex-1 px-4 py-2 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 font-bold rounded-xl hover:bg-slate-50 dark:bg-slate-800/50 transition-colors">
              Cancel
            </button>
            <button type="submit" disabled={isInviting} className="flex-1 px-4 py-2 bg-blue-600 text-white font-bold rounded-xl hover:bg-blue-700 transition-colors disabled:opacity-50">
              {isInviting ? 'Creating...' : 'Create Account'}
            </button>
          </div>
        </form>
      </Modal>

    </div>
  );
}
