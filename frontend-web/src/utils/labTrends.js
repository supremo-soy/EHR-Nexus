export function compatibleLabTrend(labs, patientId, observation) {
  if (!patientId || !observation?.unit) return [];
  return labs.filter(lab => lab.patientId === patientId && lab.state === 'verified')
    .flatMap(lab => (lab.biomarkers || []).filter(bm => bm.name === observation.name && bm.unit === observation.unit && bm.value !== null && String(bm.value).trim() !== '')
      .map(bm => ({ date: lab.collectedAt || lab.reportedAt || lab.date, value: Number(bm.value) })))
    .filter(point => point.date && Number.isFinite(Date.parse(point.date)) && Number.isFinite(point.value))
    .sort((a, b) => new Date(a.date) - new Date(b.date)).map(point => point.value);
}
