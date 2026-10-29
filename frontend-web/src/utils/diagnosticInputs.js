// Mirrors clinical_core.input_validation acceptance limits; the server remains authoritative.
export function diagnosticInputIssues(current = {}) {
  const issues = [];
  if (current.vitals != null && (typeof current.vitals !== 'object' || Array.isArray(current.vitals))) return [{field:'vitals',message:'Vitals must be an object.'}];
  const data = {...current.vitals, ...current};
  const first = keys => keys.map(key=>data[key]).find(value=>value != null && value !== '');
  const number = (input, units, low, high) => {
    let value = input;
    if (value && typeof value === 'object') {
      if (!units.includes(value.unit)) return NaN;
      value = value.value;
    }
    if (typeof value === 'string') {
      const match = value.match(/^\s*([+-]?\d+(?:\.\d+)?)\s*([^\d]*)$/);
      if (!match || !['',...units].includes(match[2].trim())) return NaN;
      value = Number(match[1]);
    }
    return typeof value === 'number' && Number.isFinite(value) && value >= low && value <= high ? value : NaN;
  };
  for (const [keys,units,low,high,label] of [
    [['hr','heart_rate'],['bpm','/min','beats/min'],1,300,'Heart rate'],
    [['rr','respiration_rate','respiration'],['bpm','/min','breaths/min'],1,100,'Respiratory rate'],
    [['spo2','oxygen_saturation'],['%'],1,100,'Oxygen saturation'],
    [['weight'],['kg'],0.1,500,'Weight'],
    [['height'],['cm'],20,250,'Height'],
  ]) {
    const value = first(keys);
    if (value !== undefined && Number.isNaN(number(value,units,low,high))) issues.push({field:keys[0],message:`${label}: enter ${low}–${high} ${units.at(-1)}, or leave blank if not measured.`});
  }
  const bp = first(['systolic','bp','blood_pressure']);
  if (bp !== undefined) {
    const parts = typeof bp === 'string' && bp.includes('/') ? bp.split('/') : [bp];
    if (parts.length > 2 || Number.isNaN(number(parts[0],['mmHg'],1,350)) || (parts.length === 2 && Number.isNaN(number(parts[1],['mmHg'],1,250)))) issues.push({field:'bp',message:'Blood pressure: use systolic/diastolic in mmHg (for example 120/80); systolic 1–350 and diastolic 1–250.'});
  }
  const temp = first(['temp','temperature']);
  if (temp !== undefined) {
    const unit = String(temp && typeof temp === 'object' ? temp.unit : typeof temp === 'string' && /[CF]$/i.test(temp.trim()) ? temp.trim().slice(-1) : data.temperatureUnit || 'C').toUpperCase();
    const raw = number(temp,['C','F','c','f','°C','°F'],1,150);
    const celsius = ['F','°F'].includes(unit) ? (raw-32)*5/9 : ['C','°C'].includes(unit) ? raw : NaN;
    if (!Number.isFinite(celsius) || celsius < 25 || celsius > 45) issues.push({field:'temp',message:'Temperature: enter 25–45 °C or 77–113 °F and select the matching unit, or leave blank if not measured.'});
  }
  for (const key of ['supplementalOxygen','scale2Authorized','hypercapnicRespiratoryFailure','isPregnant']) {
    if (data[key] != null && typeof data[key] !== 'boolean') issues.push({field:key,message:`${key}: choose Yes, No, or Not recorded.`});
  }
  if (data.spo2Scale != null && ![1,2].includes(data.spo2Scale)) issues.push({field:'spo2Scale',message:'SpO2 scale: choose 1, 2, or Not recorded.'});
  if (![undefined,null,'','A','C','V','P','U','alert','new confusion','voice','pain','unresponsive'].includes(data.consciousness)) issues.push({field:'consciousness',message:'Consciousness: choose an ACVPU value or Not recorded.'});
  return issues;
}

// Keep native controls consistent with workflow and server acceptance rules.
export function measurementConstraints(key, temperatureUnit = 'C') {
  const ranges = {hr:[1,300],rr:[1,100],spo2:[1,100],weight:[0.1,500],height:[20,250],temp:temperatureUnit === 'F' ? [77,113] : [25,45]};
  return ranges[key] ? {min:ranges[key][0],max:ranges[key][1],step:['hr','rr','spo2'].includes(key)?1:0.1} : {};
}
