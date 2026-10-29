export function isModuleLoadError(error) {
  return /dynamically imported module|loading chunk [\w-]+ failed|importing a module script failed|failed to load module script|unable to preload css/i.test(String(error?.message || ''));
}

export function pageRecoveryCopy(error) {
  if (error?.status === 404) return { title: 'Page not found', message: 'This address does not match an available page. Return home to continue.' };
  if (error?.status === 403) return { title: 'Page access unavailable', message: 'Your account could not open this page. Return home to check your session.' };
  if (isModuleLoadError(error)) return { title: "This page couldn't load", message: 'Check that EHR Nexus is running and your connection is available, then reload this page.' };
  return { title: 'This page is temporarily unavailable', message: 'The page could not open correctly. You can reload it or return to another page.' };
}

export const reloadCurrentPage = () => window.location.reload();
