export function proposedMedications(medications) {
  return (medications || []).map(({ name, dosage, frequency, duration, genericName, ingredients, sig, quantity }) => ({
    name, dosage, frequency, duration, ...(genericName ? { genericName } : {}), ...(ingredients ? { ingredients } : {}), ...(sig !== undefined ? {sig} : {}), ...(quantity !== undefined ? {quantity} : {})
  }));
}

export function completionPatientUpdate(patient, formData) {
  const update = {};
  const vitals = Object.fromEntries(['bp', 'hr', 'temp', 'weight', 'height', 'rr', 'spo2', 'supplementalOxygen', 'consciousness', 'spo2Scale', 'scale2Authorized', 'hypercapnicRespiratoryFailure']
    .filter(key => formData[key] !== undefined && formData[key] !== '').map(key => [key, formData[key]]));
  if (vitals.temp !== undefined) vitals.temperatureUnit = formData.temperatureUnit || 'C';
  if (Object.keys(vitals).length) update.vitals = vitals;
  if (typeof formData.allergies === 'string') update.allergies = formData.allergies.split(',').map(s => s.trim()).filter(Boolean);
  if (typeof formData.problems === 'string') update.activeProblems = formData.problems.split(',').map(s => s.trim()).filter(Boolean);
  for (const key of ['allergyDetails', 'allergyStatus', 'cardiovascularInputs', 'sexAtBirth', 'isPregnant']) {
    if (formData[key] !== undefined) update[key] = formData[key];
  }
  return update;
}

export function diagnosticScoreLabel(item) {
  if (item.source === 'clinician-selection') return 'Clinician selection; no AI probability';
  if (item.rankingScore == null) return 'Ranking unavailable';
  const groups = item.evidence?.independentGroups;
  const total = item.evidence?.ruleGroupCount;
  if (Array.isArray(groups) && Number.isInteger(total) && total > 0 && groups.length <= total) {
    const percentage = new Intl.NumberFormat('en', {style: 'percent', maximumFractionDigits: 1}).format(groups.length / total);
    return `${percentage} evidence match (${groups.length} of ${total} finding groups). Evidence coverage only.`;
  }
  return `Ranking score ${item.rankingScore}; not a probability`;
}
