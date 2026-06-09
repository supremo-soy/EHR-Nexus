const mockChartData = [
  { name: 'Mon', patients: 12 },
  { name: 'Tue', patients: 19 },
  { name: 'Wed', patients: 15 },
  { name: 'Thu', patients: 22 },
  { name: 'Fri', patients: 18 },
  { name: 'Sat', patients: 8 },
  { name: 'Sun', patients: 5 },
];

const mockAppointments = [
  { id: 1, patient: 'Michael Johnson', time: '09:00 AM', type: 'Follow-up', status: 'confirmed' },
  { id: 2, patient: 'Sarah Connor', time: '10:30 AM', type: 'Initial Consult', status: 'pending' },
  { id: 3, patient: 'Robert Chen', time: '01:00 PM', type: 'Lab Review', status: 'confirmed' },
  { id: 4, patient: 'Emily Davis', time: '02:45 PM', type: 'Follow-up', status: 'cancelled' },
];

const mockLabs = [
  { id: 'LAB-2026-001', patient: 'Michael Johnson', test: 'Complete Blood Count', date: '2026-10-12', status: 'ready', type: 'pdf' },
  { id: 'LAB-2026-002', patient: 'Sarah Connor', test: 'Lipid Profile', date: '2026-10-12', status: 'processing', type: 'image' },
  { id: 'LAB-2026-003', patient: 'James Wilson', test: 'Chest X-Ray', date: '2026-10-11', status: 'duplicate', type: 'image' },
];

const mockAlerts = [
  { id: 1, type: 'critical', title: 'Critical Lab Value', patient: 'James Wilson (ID: 8492)', message: 'Elevated Creatinine (2.4 mg/dL) correlated with History of Hypertension. Potential CKD progression.', time: '10m ago' },
  { id: 2, type: 'warning', title: 'Drug Interaction Risk', patient: 'Maria Garcia (ID: 3310)', message: 'Pending order for Warfarin conflicts with existing Ibuprofen prescription.', time: '1h ago' },
  { id: 3, type: 'info', title: 'Result Ready', patient: 'Robert Chen (ID: 9921)', message: 'Lipid Profile results available. Values within normal range.', time: '2h ago' },
];

const mockDashboardStats = {
  appointments: { value: "12", trend: "up", trendValue: "+ 14%" },
  consultations: { value: "4", trend: "up", trendValue: "+ 5%" },
  labResults: { value: "7", trend: "up", trendValue: "+ 2" },
  activePatients: { value: "1,248", trend: "up", trendValue: "+ 1.2%" }
};

const delay = (ms) => new Promise(resolve => setTimeout(resolve, ms));

export const FrontendAPI = {
  getDashboardData: async () => {
    await delay(600);
    return {
      stats: mockDashboardStats,
      chartData: mockChartData,
      alerts: mockAlerts
    };
  },
  
  getAppointments: async () => {
    await delay(800);
    return mockAppointments;
  },
  
  getLaboratoryResults: async () => {
    await delay(700);
    return mockLabs;
  }
};
