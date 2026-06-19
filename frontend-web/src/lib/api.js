const API_BASE_URL = 'http://localhost:5000/api';

export const AIEngineAPI = {
  async correlateDiagnostics(history, currentFindings) {
    try {
      const response = await fetch(`${API_BASE_URL}/ai/correlate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ history, current_findings: currentFindings })
      });
      return await response.json();
    } catch (error) {
      console.error("AI API Error:", error);
      return { status: 'error', correlations: [] };
    }
  },

  async checkMedications(newMeds, currentMeds, allergies) {
    try {
      const response = await fetch(`${API_BASE_URL}/ai/medication-check`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          new_medications: newMeds, 
          current_medications: currentMeds, 
          allergies 
        })
      });
      return await response.json();
    } catch (error) {
      console.error("AI API Error:", error);
      return { status: 'error', conflicts: [] };
    }
  }
};
