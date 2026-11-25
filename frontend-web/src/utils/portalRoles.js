const portalPaths = {Doctor:'/dashboard', Administrator:'/admin', Secretary:'/secretary', Patient:'/patient', ClinicAdmin:'/clinic'};
export function portalForRole(role) {
  return Object.hasOwn(portalPaths, role) ? portalPaths[role] : null;
}
