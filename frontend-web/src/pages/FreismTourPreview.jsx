import { useEffect, useState } from 'react';

import FreismShowcase from './FreismShowcase';
import NexusScreenStack from './NexusScreenStack';
import ConnectedClinicJourney from './ConnectedClinicJourney';

import './FreismCompactPreview.css';



export default function FreismTourPreview() {
  const [active, setActive] = useState(0);
  useEffect(() => {
    if (['#tour', '#screen-stack', '#connected-visit'].includes(window.location.hash)) document.getElementById(window.location.hash.slice(1))?.scrollIntoView({ behavior: 'instant' });
  }, []);
  return <><FreismShowcase projectTour={<section className="nx-compact-experiences" id="tour" aria-label="EHR Nexus portal previews"><div className="nx-container"><NexusScreenStack active={active} onActiveChange={setActive} /></div></section>} projectDemo={<section className="nx-compact-experiences" aria-label="Connected clinic demo"><div className="nx-container"><ConnectedClinicJourney /></div></section>} /></>;
}
