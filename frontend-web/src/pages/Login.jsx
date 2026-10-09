import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Mail, Lock, ArrowRight, Eye, EyeOff, ShieldCheck, LoaderCircle } from 'lucide-react';
import './Login.css';
import BrandLogo from '../components/ui/BrandLogo';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import { recoverPassword } from '../services/sessionAuth';
import { profileSignInError } from '../services/signInErrors';
import { FrontendAPI } from '../services/api';

export default function Login() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { login, setUserRole, signInError } = useAuth();

  const [email, setEmail] = useState('');
  const [remember, setRemember] = useState(false);
  const [message, setMessage] = useState('');
  const [resetting, setResetting] = useState(false);
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setIsLoading(true);
    setMessage('');

    try {
      await login(email, password, remember);

      // Fetch user profile to determine role securely
      let role = 'Patient';
      try {
        const profile = await FrontendAPI.getProfile();
        role = profile?.role || 'Patient';
      } catch (profileErr) {
        throw new Error(profileSignInError(profileErr), { cause: profileErr });
      }

      if (setUserRole) setUserRole(role);

      if (role === 'Patient') {
        addToast('Successfully logged in to Patient Portal.', 'success');
        navigate('/patient');
      } else if (role === 'Administrator') {
        addToast(`Successfully logged in as System Administrator.`, 'success');
        navigate('/admin');
      } else if (role === 'Secretary') {
        addToast(`Successfully logged in as Medical Secretary.`, 'success');
        navigate('/secretary');
      } else if (role === 'Healthcare Worker' || role === 'Doctor') {
        addToast(`Successfully logged in as ${role}.`, 'success');
        navigate('/dashboard');
      } else {
        addToast('Successfully logged in.', 'success');
        navigate('/dashboard');
      }
    } catch (error) {
      console.error(error);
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
    <main className="login-page">
      <div className="login-shell">
        <section className="login-card" aria-labelledby="login-title">
          <header className="login-header">
            <BrandLogo className="login-logo" />
            <div className="login-eyebrow"><span aria-hidden="true" /> EHR NEXUS PORTAL</div>
            <h1 id="login-title">Welcome back</h1>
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

          <div className="login-session-note">
            <ShieldCheck size={18} aria-hidden="true" />
            <p>For your privacy, sessions end after 15 minutes of inactivity.</p>
          </div>
        </section>
        <footer className="login-footer">
          <span>Authorized access only</span>
          <p>Protecting patient information starts with you.</p>
        </footer>
      </div>
    </main>
  );
}
