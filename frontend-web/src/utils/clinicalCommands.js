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
  return item.rankingScore == null ? 'Ranking unavailable' : `Ranking score ${item.rankingScore}; not a probability`;
}
