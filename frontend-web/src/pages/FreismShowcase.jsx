import { useEffect, useRef } from 'react';
import { ArrowUpRight, ArrowDown, HeartPulse, Layers3, CalendarDays, FileHeart, CodeXml } from 'lucide-react';
import './FreismShowcase.css';
import './FreismCourseEffects.css';

const members = [
  { name: 'Tirso Bontilao Jr.', role: 'Lead Developer', image: 'tirso', number: '01' },
  { name: 'Paul Bradleigh Rodriguez', role: 'Systems Analyst', image: 'paul', number: '02' },
  { name: 'Jelse Shouanrose Necild Leyson', role: 'Documentation Lead', image: 'jelse', number: '03' },
  { name: 'Mark Gabriel Hindang', role: 'Quality Assurance Tester', image: 'mark', number: '04' },
];

const features = [
  { icon: FileHeart, title: 'A clearer patient story.', text: 'Patient records and clinical information come together in one workspace.' },
  { icon: CalendarDays, title: 'Care that stays connected.', text: 'Appointments and everyday clinic workflows are designed around people.' },
  { icon: Layers3, title: 'One shared direction.', text: 'Dedicated portals support doctors, patients, secretaries, and clinic administrators.' },
];

export default function FreismShowcase({ projectTour = null, projectDemo = null }) {
  const showcaseRef = useRef(null);
  const moveCourseLight = event => {
    if (event.pointerType !== 'mouse' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const card = event.currentTarget;
    const box = card.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width;
    const y = (event.clientY - box.top) / box.height;
    card.style.setProperty('--course-rx', `${(.5 - y) * 7}deg`);
    card.style.setProperty('--course-ry', `${(x - .5) * 9}deg`);
    card.style.setProperty('--course-x', `${x * 100}%`);
    card.style.setProperty('--course-y', `${y * 100}%`);
  };
  const settleCourse = event => {
    event.currentTarget.style.setProperty('--course-rx', '0deg');
    event.currentTarget.style.setProperty('--course-ry', '0deg');
  };

  useEffect(() => {
    const root = showcaseRef.current;
    const motionPreference = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (!root || motionPreference.matches || !('IntersectionObserver' in window)) return;

    const cards = [...root.querySelectorAll('.nx-member, .nx-project-heading, .nx-project-intro, .nx-feature')];
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('nx-is-revealed');
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -36px 0px' });

    cards.forEach(card => {
      card.classList.add('nx-reveal-ready');
      observer.observe(card);
    });

    // Immediately reveal everything if reduced motion is enabled mid-visit.
    const revealWithoutMotion = () => {
      if (!motionPreference.matches) return;
      observer.disconnect();
      cards.forEach(card => card.classList.remove('nx-reveal-ready'));
    };
    motionPreference.addEventListener('change', revealWithoutMotion);

    return () => {
      observer.disconnect();
      motionPreference.removeEventListener('change', revealWithoutMotion);
      cards.forEach(card => card.classList.remove('nx-reveal-ready', 'nx-is-revealed'));
    };
  }, []);

  return (
    <div className="nx-showcase" id="top" ref={showcaseRef}>
      <a className="nx-skip" href="#main-content">Skip to content</a>
      <header className="nx-header nx-container">
        <a className="nx-brand" href="#top" aria-label="EHR Nexus home">
          <img src="/brand/ehr-nexus-logo.png" alt="EHR Nexus" width="180" height="60" />
        </a>
      <span className="nx-campus-label">UC BANILAD</span>
      </header>

      <main id="main-content">
        <section className="nx-hero nx-container" aria-labelledby="nx-title">
          <div className="nx-hero-copy">

            <h1 id="nx-title">Better care.<br /><span>Connected.</span></h1>
            <p className="nx-intro">Technology with people at its heart. Meet the team behind <strong>EHR Nexus</strong>, a system that connects patient information, clinic workflows, and care teams.</p>
            <a className="nx-button" href="#team">Meet the people behind it <ArrowDown size={17} aria-hidden="true" /></a>
            <div className="nx-hero-note"><HeartPulse size={17} aria-hidden="true" /><span>Developed by EHR Nexus team.</span></div>
          </div>

          <aside className="nx-course-card" aria-label="Course information" onPointerMove={moveCourseLight} onPointerLeave={settleCourse}><span className="nx-course-ripples" aria-hidden="true"><i /><i /><i /></span>
            <div className="nx-course-middle">
              <span className="nx-course-code" aria-label="82235">{'82235'.split('').map((digit, index) => <span key={index} aria-hidden="true" style={{ '--digit-delay': `${index * 90 + 200}ms` }}>{digit}</span>)}</span>
              <h2>FREE ELECTIVE 4</h2>
              <span className="nx-course-section">FREISM 4B</span>
            </div>
            <svg className="nx-pulse" viewBox="0 0 500 115" fill="none" aria-hidden="true">
              <path pathLength="1000" className="nx-pulse-track" d="M0 64H133L151 45L169 79L190 15L218 104L244 47L260 64H500" />
              <path className="nx-pulse-glow" pathLength="1000" d="M0 64H133L151 45L169 79L190 15L218 104L244 47L260 64H500" />
            </svg>
            <div className="nx-course-bottom"><span>FOUR MINDS.<br />ONE CONNECTED VISION.</span></div>
          </aside>
        </section>

        <section className="nx-team-section" id="team" aria-labelledby="nx-team-title">
          <div className="nx-container">
            <div className="nx-section-heading">
              <div><p className="nx-eyebrow">GROUP MEMBERS</p><h2 id="nx-team-title">The people behind <span>Nexus.</span></h2></div>
              <p>Different perspectives.<br />One commitment to better care.</p>
            </div>
            <div className="nx-members">
              {members.map((member, index) => (
                <article className="nx-member" key={member.image} style={{ '--nx-reveal-delay': (index * 110) + 'ms' }}>
                  <div className="nx-portrait">
                    <img src={`/freism/${member.image}.png`} alt={member.name} width="500" height="650" />
                    <span className="nx-member-index" aria-hidden="true">{member.number}</span>
                    <div className="nx-portrait-bottom"><span>EHR NEXUS</span><span>FREISM / 4B</span></div>
                  </div>
                  <div className="nx-member-info"><span className="nx-member-label">{member.role}</span><h3>{member.name}</h3><span className="nx-member-rule" /></div>
                </article>
              ))}
            </div>
          </div>
        </section>

        {projectTour}

        <section className="nx-project nx-container" id="project" aria-labelledby="nx-project-title">
          <div className="nx-project-heading"><p className="nx-eyebrow">THE PROJECT</p><h2 id="nx-project-title">Connected information.<br /><span>Better care.</span></h2></div>
          <div className="nx-project-details"><p className="nx-project-intro">EHR Nexus is an electronic health record application that brings patient information and clinic workflows together. This cloud-hosted showcase presents the frontend of our capstone project for <strong>82235 FREE ELECTIVE 4.</strong></p>
            <div className="nx-features">{features.map(({ icon: Icon, title, text }, index) => <div className="nx-feature" key={title} style={{ '--nx-reveal-delay': `${160 + index * 110}ms` }}><span className="nx-feature-icon"><Icon size={21} strokeWidth={1.5} aria-hidden="true" /></span><div><h3>{title}</h3><p>{text}</p></div></div>)}</div>
          </div>
        </section>

        {projectDemo}

        <section className="nx-closing nx-container" aria-label="Project source">
          <div><span className="nx-eyebrow">FROM OUR WORKSPACE TO THE WEB.</span><h2>Explore the project.</h2></div>
          <a className="nx-source-link" href="https://github.com/supremo-soy/EHR-Nexus" target="_blank" rel="noreferrer"><CodeXml size={21} aria-hidden="true" /><span>View the source code<span className="nx-source-note">GitHub · opens in a new tab</span></span><ArrowUpRight size={21} aria-hidden="true" /></a>
        </section>
      </main>

      <footer className="nx-footer nx-container"><a className="nx-footer-brand" href="#top">EHR NEXUS<span>Care starts with connection.</span></a><p>Frontend showcase · FREISM 4B<br /><span>82235 FREE ELECTIVE 4</span></p><a className="nx-back-top" href="#top">Back to top <ArrowUpRight size={16} aria-hidden="true" /></a></footer>
    </div>
  );
}
