// The engine lists its three best suggestions first. Anything after them is there for
// another reason: a dangerous condition that also fits, or a result that meets a
// diagnostic criterion by itself.
export const isExtraSuggestion = item => Boolean(item && (item.beyondTop ?? item.cantMiss));

export const suggestionNote = item => {
  if (item?.cantMiss) return 'Dangerous condition: rule out';
  if (item?.resultEstablished) return 'A recorded result meets a diagnostic criterion';
  return '';
};

// Shown above every list of suggestions: the list is never complete.
export const NOT_LISTED_REMINDER = 'A disease not listed here has not been ruled out. Use your own judgment, especially for emergencies.';
