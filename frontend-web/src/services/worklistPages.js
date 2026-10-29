import {BASE_URL, getAuthHeaders, requestJson, checkedJson, auth, ApiError} from './transport';

export async function readPage(path, filters = {}, headers) {
  const owner = auth.currentUser;
  const params = new URLSearchParams({...filters, paging: 'cursor', pageSize: filters.pageSize || 100});
  for (const [key, value] of [...params]) if (value === 'undefined' || value === 'null' || value === '') params.delete(key);
  const result = await checkedJson(await requestJson(`${BASE_URL}/${path}${path.includes('?') ? '&' : '?'}${params}`, {headers: headers || await getAuthHeaders()}));
  if (auth.currentUser !== owner) throw new ApiError('Account changed. Reload records after signing in.', 401);
  // Compatibility with older servers during a coordinated local restart.
  if (Array.isArray(result)) return {items: result, hasMore: false, nextCursor: null};
  if (!Array.isArray(result?.items) || typeof result.hasMore !== 'boolean' || (result.hasMore && typeof result.nextCursor !== 'string')) throw new ApiError('List continuation could not be confirmed. Refresh records.');
  return result;
}

// Existing clinical summaries need complete context. Explicitly fail rather than
// silently use a first page as a complete medication/history/appointment list.
export async function readCompleteList(path, filters = {}, suppliedHeaders) {
  const owner = auth.currentUser;
  const headers = suppliedHeaders || await getAuthHeaders();
  const rows = new Map(), cursors = new Set();
  let cursor;
  for (let page = 0; page < 200; page++) {
    if (auth.currentUser !== owner) throw new ApiError('Account changed. Reload records after signing in.', 401);
    const result = await readPage(path, {...filters, cursor}, headers);
    if (auth.currentUser !== owner) throw new ApiError('Account changed. Reload records after signing in.', 401);
    for (const row of result.items) rows.set(row.id, row);
    if (rows.size > 10000) throw new ApiError('This list is too large for a complete summary. Narrow the filters.');
    if (!result.hasMore) return [...rows.values()];
    if (cursors.has(result.nextCursor) || rows.size > 10000) throw new ApiError('This list is too large for a complete summary. Narrow the filters.');
    cursors.add(result.nextCursor);
    cursor = result.nextCursor;
  }
  throw new ApiError('This list is too large for a complete summary. Narrow the filters.');
}
