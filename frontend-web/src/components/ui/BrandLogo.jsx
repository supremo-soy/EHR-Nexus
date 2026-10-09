const BRAND_LOGO_URL = '/brand/ehr-nexus-logo.png?v=transparent-20261009';

export default function BrandLogo({ className = '' }) {
  return <img src={BRAND_LOGO_URL} alt="EHR Nexus" width={2170} height={725}
    draggable={false} decoding="async"
    className={`block h-auto max-w-full object-contain dark:bg-white dark:rounded-lg ${className}`} />;
}
