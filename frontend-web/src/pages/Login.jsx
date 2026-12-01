import {reportClientFailure} from '../services/clientDiagnostics';
import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Building2, Mail, Lock, ArrowRight, Eye, EyeOff, ShieldCheck, LoaderCircle } from 'lucide-react';
import './Login.css';
import BrandLogo from '../components/ui/BrandLogo';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import { recoverPassword } from '../services/sessionAuth';
import { portalForRole } from '../utils/portalRoles';
import { inAndroidApp } from '../utils/appShell';

export default function Login() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { login, currentUser, userRole, loading, signInError } = useAuth();

  const [email, setEmail] = useState('');
  const [remember, setRemember] = useState(false);
  const [message, setMessage] = useState('');
  const [resetting, setResetting] = useState(false);
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  // AuthProvider owns registration and profile verification. Firebase sign-in
  // alone must not race that bootstrap with a second protected profile read.
  useEffect(() => {
    const destination = portalForRole(userRole);
    if (!loading && currentUser && destination) navigate(destination, { replace: true });
  }, [currentUser, userRole, loading, navigate]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setMessage('');

    try {
      await login(email, password, remember);

    } catch (error) {
      reportClientFailure('Login',error);
      let errorMessage;

      // Parse Firebase auth error codes
      if (error.code === 'auth/invalid-credential' || error.code === 'auth/user-not-found' || error.code === 'auth/wrong-password') {
        errorMessage = 'Invalid email or password.';
      } else if (error.code === 'auth/too-many-requests') {
        errorMessage = 'Too many failed login attempts. Please try again later.';
      } else if (error.code === 'auth/invalid-email') {
        errorMessage = 'Please enter a valid email address.';
      } else if (error.code === 'auth/network-request-failed') {
        errorMessage = 'Cannot connect to the sign-in service. Check your connection and try again.';
      } else {
        errorMessage = `System Error: ${error.message}`;
      }

      setMessage(errorMessage);
      addToast(errorMessage, 'error');
    } finally {
      setIsLoading(false);
    }
  };

  const handleRecovery = async () => {
    setResetting(true); setMessage('');
    try { setMessage(await recoverPassword(email)); }
    catch (error) { setMessage(error.code === 'auth/too-many-requests' ? 'Too many reset requests. Please try again later.' : 'Password reset could not be requested. Check your email and connection, then retry.'); }
    finally { setResetting(false); }
  };

  return (
    <main id="main-content" tabIndex={-1} className="login-page">
      <div className="login-shell">
        <aside className="login-story" aria-label="EHR Nexus">
          <div className="login-story-content">
            <BrandLogo onDark className="login-story-logo" />
            <div className="login-story-copy">
              <h2>82235 - FREE ELECTIVE 4</h2>
<p>FREISM - 4B</p>
<p>EHR Nexus — Frontend Deployment</p>
<h3>GROUP MEMBERS</h3>

<div>
  <img src="/freism/tirso.png" alt="Tirso Bontilao Jr." style={{ width: 80, height: 80, objectFit: "cover", borderRadius: 8 }} />
  <p>Tirso Bontilao Jr.</p>

  <img src="/freism/paul.png" alt="Paul Bradleigh Rodriguez" style={{ width: 80, height: 80, objectFit: "cover", borderRadius: 8 }} />
  <p>Paul Bradleigh Rodriguez</p>

  <img src="/freism/jelse.png" alt="Jelse Shouanrose Necild Leyson" style={{ width: 80, height: 80, objectFit: "cover", borderRadius: 8 }} />
  <p>Jelse Shouanrose Necild Leyson</p>

  <img src="/freism/mark.png" alt="Mark Gabriel Hindang" style={{ width: 80, height: 80, objectFit: "cover", borderRadius: 8 }} />
  <p>Mark Gabriel Hindang</p>
</div>
            </div>
          </div>
        </aside>
        <section className="login-card" aria-labelledby="login-title">
          <header className="login-header">
            <div className="login-eyebrow"><span aria-hidden="true" /> EHR NEXUS PORTAL</div>
            <h1 id="login-title">Welcome!</h1>
            <p>Sign in to access your care workspace.</p>
          </header>

          {(message || signInError) && <p role="status" className="login-message">{message || signInError}</p>}
          <form className="login-form" onSubmit={handleLogin} aria-busy={isLoading}>
            <div className="login-field">
              <label htmlFor="login-email">Email address</label>
              <div className="login-input-wrap">
                <Mail size={19} aria-hidden="true" className="login-field-icon" />
                <input id="login-email" name="email" autoComplete="username" type="email" required
                  value={email} onChange={event => setEmail(event.target.value)}
                  placeholder="you@example.com" spellCheck={false} autoCapitalize="none" />
              </div>
            </div>

            <div className="login-field">
              <div className="login-label-row">
                <label htmlFor="login-password">Password</label>
                <button type="button" disabled={resetting || isLoading} onClick={handleRecovery} className="login-recovery">
                  {resetting ? 'Sending reset link?' : 'Forgot password?'}
                </button>
              </div>
              <div className="login-input-wrap">
                <Lock size={19} aria-hidden="true" className="login-field-icon" />
                <input id="login-password" name="password" autoComplete="current-password" type={showPassword ? 'text' : 'password'} required
                  value={password} onChange={event => setPassword(event.target.value)}
                  placeholder="Enter your password" className="login-password-input" />
                <button type="button" className="login-password-toggle" onClick={() => setShowPassword(value => !value)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'} aria-controls="login-password" aria-pressed={showPassword}>
                  {showPassword ? <EyeOff size={19} aria-hidden="true" /> : <Eye size={19} aria-hidden="true" />}
                </button>
              </div>
            </div>

            <div className="login-device-option">
              <label className="login-remember" htmlFor="remember-me">
                <input id="remember-me" name="remember-me" type="checkbox" checked={remember}
                  onChange={event => setRemember(event.target.checked)} aria-describedby="login-device-help" />
                <span>Remember this private device</span>
              </label>
              <p id="login-device-help">Leave unchecked on a shared computer.</p>
            </div>

            <button type="submit" disabled={isLoading || resetting} className="login-submit">
              {isLoading ? <><LoaderCircle size={19} className="animate-spin" aria-hidden="true" /> Signing in?</>
                : <>Sign in <ArrowRight size={19} aria-hidden="true" /></>}
            </button>
          </form>

          {!inAndroidApp() && <div className="login-register">
            <p>Own or manage a clinic?</p>
            <Link to="/clinic/register"><Building2 size={18} aria-hidden="true" /> Register your clinic</Link>
          </div>}

          <div className="login-session-note">
            <ShieldCheck size={18} aria-hidden="true" />
            <p>For your privacy, sessions end after 15 minutes of inactivity.</p>
          </div>
          <footer className="login-footer">
            <span>Authorized access only</span>
            <p>Protecting patient information starts with you.</p>
          </footer>
        </section>
      </div>
    </main>
  );
}
