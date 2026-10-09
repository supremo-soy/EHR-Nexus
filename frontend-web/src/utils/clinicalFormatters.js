/**
 * Clinical Age and Date Formatting Utilities for EHR Nexus.
 * Follows standard pediatric and adult medical documentation guidelines:
 * - Neonates / infants under 31 days: displayed in days (e.g., "14 days")
 * - Infants and toddlers under 24 months: displayed in months (e.g., "8 months")
 * - Patients 2 years and older: displayed in years (e.g., "28 years")
 */

/**
 * Calculates and formats a patient's exact clinical age dynamically from their Date of Birth,
 * with graceful fallback to their stored numeric age.
 *
 * @param {Object|string|number} patientOrDob - The patient object, DOB string, or numeric age
 * @param {number|string} [fallbackAge] - Optional fallback age if patientOrDob has no DOB
 * @returns {string} Formatted clinical age string (e.g., "12 days", "7 months", "34 years")
 */
export function formatClinicalAge(patientOrDob, fallbackAge) {
  let dob = null;
  let ageNum = fallbackAge;

  if (patientOrDob && typeof patientOrDob === 'object') {
    dob = patientOrDob.dob || patientOrDob.birthDate || patientOrDob.birth_date;
    if (!dob && ['unknown', 'legacy-unverified', 'invalid-dob'].includes(patientOrDob.ageProvenance)) return 'Age unverified';
    if (patientOrDob.age !== undefined && patientOrDob.age !== null && patientOrDob.age !== '') {
      ageNum = patientOrDob.age;
    }
  } else if (typeof patientOrDob === 'string' && patientOrDob.trim()) {
    if (patientOrDob.includes('-') || patientOrDob.includes('/')) {
      dob = patientOrDob;
    } else if (!isNaN(Number(patientOrDob))) {
      ageNum = Number(patientOrDob);
    }
  } else if (typeof patientOrDob === 'number') {
    ageNum = patientOrDob;
  }

  if (dob) {
    const birthDate = new Date(dob);
    if (!isNaN(birthDate.getTime())) {
      const today = new Date();
      const diffTime = today.getTime() - birthDate.getTime();

      if (diffTime >= 0) {
        const diffDays = Math.floor(diffTime / (1000 * 60 * 60 * 24));

        // 1. Neonate / infant under 31 days -> days
        if (diffDays < 31) {
          if (diffDays === 0) return '0 days (Newborn)';
          return `${diffDays} day${diffDays === 1 ? '' : 's'}`;
        }

        // 2. Infant / toddler under 24 months -> months
        let months = (today.getFullYear() - birthDate.getFullYear()) * 12 + (today.getMonth() - birthDate.getMonth());
        if (today.getDate() < birthDate.getDate()) {
          months--;
        }

        if (months < 24) {
          const m = Math.max(1, months);
          return `${m} month${m === 1 ? '' : 's'}`;
        }

        // 3. Child / Adult (2 years and older) -> years
        let years = today.getFullYear() - birthDate.getFullYear();
        const mDiff = today.getMonth() - birthDate.getMonth();
        if (mDiff < 0 || (mDiff === 0 && today.getDate() < birthDate.getDate())) {
          years--;
        }
        return `${years} year${years === 1 ? '' : 's'}`;
      }
    }
  }

  // Fallback to numeric age if DOB is not provided
  if (ageNum !== undefined && ageNum !== null && ageNum !== '') {
    const parsed = Number(ageNum);
    if (!isNaN(parsed)) {
      if (parsed === 0) return '< 1 year';
      return `${parsed} year${parsed === 1 ? '' : 's'}`;
    }
    return `${ageNum} yrs`;
  }

  return 'Unknown age';
}

/**
 * Formats a Date of Birth string into a localized, human-readable date.
 *
 * @param {string|Date} dob - The DOB to format
 * @returns {string} Formatted date (e.g., "May 14, 1998")
 */
export function formatDateOfBirth(dob) {
  if (!dob) return '';
  try {
    const d = new Date(dob);
    if (isNaN(d.getTime())) return String(dob);
    return d.toLocaleDateString('en-PH', { timeZone: 'Asia/Manila', year: 'numeric', month: 'short', day: 'numeric' });
  } catch {
    return String(dob);
  }
}

/**
 * Safely formats a doctor's name by prefixing "Dr." if not already present.
 * Standardizes prefixes, removes redundant whitespace, and avoids duplicate "Dr. Dr." prefixes.
 *
 * @param {string} name - The doctor's name (e.g., "John Doe", "Dr. Jane Smith", "Doctor Carlos")
 * @returns {string} Formatted doctor name (e.g., "Dr. John Doe", "Dr. Jane Smith")
 */
export function formatDoctorName(name) {
  if (!name) return '';
  const trimmed = String(name).trim();
  if (!trimmed) return '';
  if (/^(?:dr\.?|doctor)\s+/i.test(trimmed)) {
    return trimmed.replace(/^(?:dr\.?|doctor)\s+/i, 'Dr. ');
  }
  return `Dr. ${trimmed}`;
}


export function clinicDateKey(value = new Date()) {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Manila', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date(value));
  const part = type => parts.find(item => item.type === type).value;
  return `${part('year')}-${part('month')}-${part('day')}`;
}
export function formatClinicDateTime(value) {
  if (!value) return 'Date not recorded';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Date not recorded' : date.toLocaleString('en-PH', { timeZone: 'Asia/Manila' }) + ' (Asia/Manila)';
}
