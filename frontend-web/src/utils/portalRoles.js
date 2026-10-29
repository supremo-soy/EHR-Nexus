const portalPaths = {Doctor:'/dashboard', Administrator:'/admin', Secretary:'/secretary', Patient:'/patient'};
export function portalForRole(role) {
  return Object.hasOwn(portalPaths, role) ? portalPaths[role] : null;
}
