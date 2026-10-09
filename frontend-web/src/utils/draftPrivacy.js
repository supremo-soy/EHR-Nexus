// Remove obsolete unscoped clinical drafts; UI preferences remain intact.
export function clearLegacyClinicalDrafts(storage) {
  try {
    storage ||= window.localStorage;
    const keys = [];
    for (let i = 0; i < storage.length; i += 1) {
      const key = storage.key(i);
      if (key?.startsWith('ehr_nexus_draft_')) keys.push(key);
    }
    keys.forEach(key => storage.removeItem(key));
    return true;
  } catch {
    // A blocked browser storage API must never prevent sign-out.
    return false;
  }
}
