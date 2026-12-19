import React, {useEffect, useRef, useState} from 'react';
import {createClient} from '@supabase/supabase-js';
import {ArrowRight, CarFront, Eye, EyeOff, GraduationCap, LoaderCircle, LockKeyhole, Mail, ShieldCheck} from 'lucide-react';

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_ANON_KEY;
const client = url && key ? createClient(url, key, {auth: {flowType: 'pkce'}}) : null;
const entry = () => window.location.pathname.split('/')[1];
const resetPath = '/reset-password';
const resetCallback = location.pathname === resetPath && new URLSearchParams(location.search).has('code');
const titles = {
  resend: 'Resend verification email',
  signin: 'Sign in', register: 'Sign up', forgot: 'Reset password', reset: 'Set new password',
};
const go = path => window.history.replaceState(null, '', path);
const emailActions = ['register', 'resend', 'forgot'];

function rateLimit(error, mode) {
  const delay = /(?:after|in|every|for|wait)\s+(\d+)\s+seconds?\b/i.exec(error.message || '');
  const emailQuota = error.code === 'over_email_send_rate_limit' || /email rate limit/i.test(error.message);
  const email = emailQuota || emailActions.includes(mode);
  const message = emailQuota
    ? 'Email sending has reached its limit. Check your inbox and spam for the newest link. If none arrives, contact the school.'
    : email
      ? 'Please wait before requesting another email. Check your inbox and spam for the latest link.'
      : 'Sign-in requests are temporarily limited. Wait before trying again.';
  return {message, seconds: Number(delay?.[1]) || 60, email};
}

export function AuthGate({children, request, Shell}) {
  const [account, setAccount] = useState(null);
  const [checking, setChecking] = useState(Boolean(client));
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState('signin');
  const [role, setRole] = useState(entry() === 'instructor' ? 'instructor' : 'learner');
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState(client ? '' : 'Sign-in is unavailable. Please contact the school.');
  const [retryLogout, setRetryLogout] = useState(null);
  const [message, setMessage] = useState('');
  const [address, setAddress] = useState('');
  const [limits, setLimits] = useState({});
  const [now, setNow] = useState(Date.now);
  const group = emailActions.includes(mode) ? 'email' : mode;
  const limit = limits[group];
  const remaining = Math.max(0, Math.ceil(((limit?.until || 0) - now) / 1000));
  useEffect(() => {
    if (!limit || limit.until <= Date.now()) {
      setNow(Date.now());
      return;
    }
    const timer = setInterval(() => {
      setNow(Date.now());
      if (Date.now() >= limit.until) clearInterval(timer);
    }, 1000);
    return () => clearInterval(timer);
  }, [limit]);

  function pause(action, seconds = 60, message = '') {
    const start = Date.now();
    setNow(start);
    setLimits(previous => ({...previous, [action]: {until: start + seconds * 1000, message}}));
  }
  const admin = entry() === 'admin';
  const expected = useRef(admin ? 'admin' : ['learner', 'instructor'].includes(entry()) ? entry() : '');
  const pending = useRef(false);
  const version = useRef(0);
  const recovery = useRef(resetCallback);

  function change(next) {
    setVisible(false);
    setMode(next);
    setError('');
    setMessage('');
  }

  async function logout(reason = '', scope = 'local') {
    version.current++;
    setAccount(null);
    setChecking(false);
    setBusy(true);
    recovery.current = false;
    go(admin ? '/admin' : '/');
    change('signin');
    setError(reason);
    try {
      const result = await client.auth.signOut({scope});
      if (result.error) throw result.error;
      setRetryLogout(null);
    } catch {
      setRetryLogout(scope);
      setError('Sign-out could not be confirmed. Reconnect and retry before leaving this device.');
    } finally {
      setBusy(false);
    }
  }

  async function verify(session, interactive = false) {
    const current = ++version.current;
    try {
      let profile;
      try {
        profile = await request('/api/me/', session.access_token);
      } catch (e) {
        // The email callback opens at /. Metadata only suggests which school record to check.
        const selected = expected.current || session.user.user_metadata?.signup_role;
        if (current !== version.current || e.status !== 403 || admin ||
            !['instructor', 'learner'].includes(selected)) throw e;
        profile = await request('/api/me/', session.access_token, 'POST', {role: selected});
      }
      if (version.current !== current) return;
      if ((expected.current && profile.role !== expected.current) || (!admin && profile.role === 'admin')) {
        const mismatch = 'This account does not match this sign-in page or role.';
        if (interactive) await logout(mismatch);
        else {
          // Another tab may be using a different sign-in page.
          setAccount(null);
          setError(mismatch);
        }
        return;
      }
      expected.current = profile.role;
      setAccount({...profile, session});
    } catch (e) {
      if (version.current !== current) return;
      if (e.status === 401 || e.status === 403) {
        await logout(e.status === 401 ? 'Your session expired. Sign in again.' :
          admin ? 'This account does not have administrator access.' :
          'Check your role and the email on your school record. If they match, contact the school for access.');
      } else {
        setAccount(null);
        setError('Could not check your account. Check your connection and try again.');
      }
    } finally {
      if (version.current === current) setChecking(false);
    }
  }

  useEffect(() => {
    if (!client) return;
    // Keep Supabase calls outside its auth state callback and discard stale checks.
    let timer;
    const {data: {subscription}} = client.auth.onAuthStateChange((event, session) => {
      if (pending.current && event !== 'SIGNED_OUT') return;
      clearTimeout(timer);
      if (!session) {
        version.current++;
        setAccount(null);
        setChecking(false);
        if (recovery.current || location.pathname === resetPath) {
          recovery.current = false;
          go('/');
          setError('This link is invalid or expired. Request another reset in this browser.');
        }
        return;
      }
      if (event === 'PASSWORD_RECOVERY') recovery.current = true;
      if (recovery.current) {
        version.current++;
        setAccount(null);
        setChecking(false);
        change('reset');
        return;
      }
      version.current++;
      if (event === 'SIGNED_IN') setAccount(previous =>
        previous?.session.user.id === session.user.id ? previous : null);
      const revision = version.current;
      timer = setTimeout(() => {
        if (revision === version.current && !pending.current) verify(session);
      }, 0);
    });
    return () => { clearTimeout(timer); version.current++; subscription.unsubscribe(); };
  }, []);

  useEffect(() => {
    if (!account) return;
    function denied(event) {
      if (event.detail === account.session.access_token) logout('Access ended. Please sign in again.');
    }
    window.addEventListener('drivewise:denied', denied);
    return () => window.removeEventListener('drivewise:denied', denied);
  }, [account]);

  async function submit(event) {
    event.preventDefault();
    if (busy || pending.current || !client || limit?.until > Date.now()) return;
    const form = new FormData(event.currentTarget);
    const email = form.get('email')?.trim();
    const password = form.get('password');
    setBusy(true);
    setError('');
    setMessage('');
    pending.current = true;
    try {
      if (mode === 'resend') {
        const {error} = await client.auth.resend({
          type: 'signup', email, options: {emailRedirectTo: location.origin + '/'},
        });
        if (error) throw error;
        pause('email');
        change('signin');
        setMessage('If verification is pending, check your inbox and spam folder. Open the newest link in this browser.');
      } else if (mode === 'forgot') {
        const {error} = await client.auth.resetPasswordForEmail(email, {redirectTo: location.origin + resetPath});
        if (error) throw error;
        pause('email');
        setMessage('If the account exists, open the reset email in this browser.');
      } else if (mode === 'reset') {
        const {error} = await client.auth.updateUser({password});
        if (error) throw error;
        await logout('', 'global');
        setMessage('Password updated. Sign in with your new password.');
      } else if (mode === 'register') {
        expected.current = role;
        const {data, error} = await client.auth.signUp({
          email, password, options: {emailRedirectTo: location.origin + '/', data: {signup_role: role}},
        });
        if (error) throw error;
        if (data.session) {
          await verify(data.session, true);
        } else {
          pause('email');
          change('signin');
          setMessage('Check your inbox and spam folder. Open the verification link in this browser to finish signing up.');
        }
      } else {
        expected.current = admin ? 'admin' : role;
        const {data, error} = await client.auth.signInWithPassword({email, password});
        if (error) throw error;
        await verify(data.session, true);
      }
    } catch (e) {
      if (e.status === 429) {
        const result = rateLimit(e, mode);
        pause(group, result.seconds, result.message);
        if (result.email && group !== 'email') pause('email', result.seconds, result.message);
      }
      else if (e.code === 'email_not_confirmed') {
        change('resend');
        setError('Verify your email before signing in. You can request another link below.');
      }
      else if (e.code === 'email_address_not_authorized' || /error sending|not authorized to send/i.test(e.message || ''))
        setError('The school email service could not send the link. Please contact the school.');
      else if (mode === 'signin') setError('Sign-in failed. Check your email, password and email verification.');
      else setError(e.message || 'Could not complete this request. Please try again.');
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  if (retryLogout) return <Shell>
    <h2>Sign out</h2>
    <p role="alert">{error}</p>
    <button className="button primary" disabled={busy} onClick={()=>logout('', retryLogout)}>Retry sign out</button>
  </Shell>;
  if (checking) return <div className="loading" role="status"><LoaderCircle className="spin" size={20}/> Checking your session…</div>;
  if (account) return children(account, () => logout());
  const newPassword = mode === 'register' || mode === 'reset';
  return <Shell>
    <h2>{mode === 'signin' ? admin ? 'Admin sign in' : 'Welcome back' : mode === 'register' ? 'Create account' : titles[mode]}</h2>
    <p>{mode === 'register' ? 'Use the email on your school record to sign up.' :
      mode === 'forgot' ? 'Enter your email to request a password reset.' :
      mode === 'resend' ? 'Enter the email you used to create your account.' :
      newPassword ? 'Choose a new password of at least 12 characters.' :
      admin ? 'Sign in to manage your school.' : 'Sign in to your Drivewise account.'}</p>
    <form key={mode} onSubmit={submit}>
      {!admin && (mode === 'signin' || mode === 'register') &&
        <div className={'role-choice ' + role} role="radiogroup" aria-label="Account type">
          {[[ 'learner', GraduationCap, 'Learner' ], [ 'instructor', CarFront, 'Instructor' ]].map(([id, Icon, title]) =>
            <label key={id}>
              <input type="radio" name="role" value={id} disabled={busy} checked={role === id} onChange={()=>{setRole(id); setError('')}}/>
              <Icon size={19}/>{title}
            </label>)}
        </div>}
      {mode !== 'reset' && <div className="auth-field">
        <label htmlFor="email">Email address</label>
        <div className="auth-input"><Mail size={18}/>
          <input id="email" type="email" name="email" value={address} onChange={e=>setAddress(e.target.value)} autoComplete="username" placeholder="you@example.com" required />
        </div>
      </div>}
      {mode !== 'forgot' && mode !== 'resend' && <div className="auth-field">
        <div className="auth-label">
          <label htmlFor="password">{newPassword ? 'New password' : 'Password'}</label>
          {mode === 'signin' && <button type="button" disabled={busy} onClick={()=>change('forgot')}>Forgot password?</button>}
        </div>
        <div className="auth-input"><LockKeyhole size={18}/>
          <input id="password" name="password" type={visible ? 'text' : 'password'}
            minLength={newPassword ? 12 : undefined} autoComplete={newPassword ? 'new-password' : 'current-password'}
            placeholder={newPassword ? 'At least 12 characters' : 'Enter your password'} required />
          <button type="button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={()=>setVisible(!visible)}>
            {visible ? <EyeOff size={18}/> : <Eye size={18}/>}
          </button>
        </div>
      </div>}
      {error && <div className="form-error" role="alert">{error}</div>}
      {message && <p className="auth-message" role="status">{message}</p>}
      {remaining > 0 && <p className="auth-message" role="status">
        {limit.message || 'Please check your inbox before requesting another email.'}
      </p>}
      <button className="button primary" disabled={busy || !client || remaining > 0}>
        {busy ? 'Please wait…' : remaining > 0 ? `Button available in ${remaining}s` : mode === 'forgot' ? 'Send reset link' : titles[mode]}
        {busy ? <LoaderCircle className="spin" size={19}/> : <ArrowRight size={19}/>}
      </button>
    </form>
    {mode === 'signin' ? !admin && <>
      <div className="auth-links">Don’t have an account? <button disabled={busy} onClick={()=>change('register')}>Sign up</button></div>
      <button className="resend" disabled={busy} onClick={()=>change('resend')}>Resend verification email</button>
    </> : <div className="auth-links">
      {mode === 'register' && 'Already have an account? '}
      <button disabled={busy} onClick={()=>mode === 'reset' ? logout() : change('signin')}>{mode === 'register' ? 'Sign in' : 'Back to sign in'}</button>
    </div>}
    <div className="login-note"><ShieldCheck size={15}/> Secure sign-in with Supabase</div>
  </Shell>;
}
