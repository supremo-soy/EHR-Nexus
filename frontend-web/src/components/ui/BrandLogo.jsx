import { useId } from 'react';

const BRAND_LOGO_URL = '/brand/ehr-nexus-logo.png?v=transparent-20261009';

export default function BrandLogo({ className = '', onDark = false }) {
  const filterId = `brand-night-${useId().replace(/:/g, '')}`;
  return <><svg aria-hidden="true" width="0" height="0" className="absolute pointer-events-none"><defs><filter id={filterId} colorInterpolationFilters="sRGB"><feColorMatrix type="matrix" values="0.1 0 0 0 0.9 -0.9 1 0 0 0.9 -0.9 0 1 0 0.9 0 0 0 1 0" /></filter></defs></svg><img src={BRAND_LOGO_URL} alt="EHR Nexus" width={2170} height={725}
    draggable={false} decoding="async"
    style={{ '--brand-night-filter': `url(#${filterId})` }}
    className={`block h-auto max-w-full object-contain ${onDark ? '[filter:var(--brand-night-filter)]' : 'dark:[filter:var(--brand-night-filter)]'} ${className}`} /></>;
}
