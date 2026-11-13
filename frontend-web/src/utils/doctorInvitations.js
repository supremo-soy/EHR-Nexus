const statusPriority = {'awaiting-approval': 0, blocked: 1, 'needs-review': 1, pending: 2, preparing: 3, expired: 4, active: 5, revoked: 6};

export function filterDoctorInvitations(invitations, search, status) {
  const query = search.trim().toLocaleLowerCase();
  return invitations.filter(row => {
    const matchesSearch = !query || [row.name, row.email, row.clinic].some(value => String(value || '').toLocaleLowerCase().includes(query));
    const matchesStatus = status === 'all' || (status === 'attention'
      ? ['awaiting-approval', 'blocked', 'needs-review', 'expired'].includes(row.state) || row.deliveryState === 'unconfirmed'
      : row.state === status);
    return matchesSearch && matchesStatus;
  }).sort((a, b) => (statusPriority[a.state] ?? 1) - (statusPriority[b.state] ?? 1));
}

export function pageDoctorInvitations(invitations, page, pageSize = 5) {
  const pageCount = Math.max(1, Math.ceil(invitations.length / pageSize));
  const currentPage = Math.max(1, Math.min(page, pageCount));
  return {currentPage, pageCount, rows: invitations.slice((currentPage - 1) * pageSize, currentPage * pageSize)};
}
