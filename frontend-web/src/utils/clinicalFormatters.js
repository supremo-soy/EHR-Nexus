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
export function formatClinicalAge(patientOrDob, fallbackAge, options = {}) {
  let dob = null;
  let ageNum = fallbackAge;

  if (patientOrDob && typeof patientOrDob === 'object') {
    dob = patientOrDob.birthdate || patientOrDob.dob || patientOrDob.birthDate || patientOrDob.birth_date;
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

        // 2. Infant / toddler under 24 months -> months (with remaining days)
        let months = (today.getFullYear() - birthDate.getFullYear()) * 12 + (today.getMonth() - birthDate.getMonth());
        if (today.getDate() < birthDate.getDate()) {
          months--;
        }

        if (months < 24) {
          const m = Math.max(1, months);
          const anchorDate = new Date(today.getFullYear(), today.getMonth() - (today.getDate() < birthDate.getDate() ? 1 : 0), birthDate.getDate());
          const daysRem = Math.max(0, Math.floor((today.getTime() - anchorDate.getTime()) / (1000 * 60 * 60 * 24)));
          
          if (!options.hideDays && daysRem > 0) {
            return `${m} month${m === 1 ? '' : 's'} (${daysRem} day${daysRem === 1 ? '' : 's'})`;
          }
          return `${m} month${m === 1 ? '' : 's'}`;
        }

        // 3. Child / Adult (2 years and older) -> years with elapsed days since last birthday
        let years = today.getFullYear() - birthDate.getFullYear();
        const mDiff = today.getMonth() - birthDate.getMonth();
        if (mDiff < 0 || (mDiff === 0 && today.getDate() < birthDate.getDate())) {
          years--;
        }

        let lastBirthday = new Date(today.getFullYear(), birthDate.getMonth(), birthDate.getDate());
        if (today < lastBirthday) {
          lastBirthday = new Date(today.getFullYear() - 1, birthDate.getMonth(), birthDate.getDate());
        }
        const daysSinceBirthday = Math.max(0, Math.floor((today.getTime() - lastBirthday.getTime()) / (1000 * 60 * 60 * 24)));

        if (!options.hideDays) {
          return `${years} year${years === 1 ? '' : 's'} (${daysSinceBirthday} day${daysSinceBirthday === 1 ? '' : 's'})`;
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
    return d.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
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

