import React, {useEffect, useRef, useState} from 'react';
import {createClient} from '@supabase/supabase-js';
import {ArrowRight, CarFront, Eye, EyeOff, GraduationCap, LoaderCircle, LockKeyhole, Mail, ShieldCheck, UserRound} from 'lucide-react';

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_ANON_KEY;
const client = url && key ? createClient(url, key, {auth: {flowType: 'pkce'}}) : null;
const entry = () => window.location.pathname.split('/')[1];
const resetPath = '/reset-password';
const resetCallback = location.pathname === resetPath && new URLSearchParams(location.search).has('code');
const titles = {signin: 'Sign in', register: 'Create account', forgot: 'Reset password', reset: 'Set new password'};
const schoolSessionKey = 'firstgear.school.session';
const go = path => window.history.replaceState(null, '', path);
const emailActions = ['forgot'];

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
  const [school] = useState(() => !['admin', 'reset-password', 'existing'].includes(entry()));
  const [checking, setChecking] = useState(() => school ? Boolean(sessionStorage.getItem(schoolSessionKey)) : Boolean(client));
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState(entry() === 'register' ? 'register' : 'signin');
  const [role, setRole] = useState(entry() === 'instructor' ? 'instructor' : 'learner');
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState(school || client ? '' : 'Sign-in is unavailable. Please contact the school.');
  const [retryLogout, setRetryLogout] = useState(null);
  const [message, setMessage] = useState('');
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
    if (school && next !== mode) go(next === 'register' ? '/register' : '/');
    setVisible(false);
    setMode(next);
    setError('');
    setMessage('');
  }

  async function logout(reason = '', scope = 'local') {
    if (school) {
      const token = sessionStorage.getItem(schoolSessionKey);
      sessionStorage.removeItem(schoolSessionKey);
      version.current++;
      setAccount(null);
      setChecking(false);
      change('signin');
      go('/');
      setError(reason);
      if (token && !reason) {
        setBusy(true);
        try { await request('/api/auth/sign-out/', token, 'POST', {}); }
        catch (e) {
          if (e.status !== 401) setError('Signed out locally. Server sign-out could not be confirmed.');
        } finally { setBusy(false); }
      }
      return;
    }
    version.current++;
    setAccount(null);
    setChecking(false);
    setBusy(true);
    recovery.current = false;
    go(admin ? '/admin' : '/existing');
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
        // Existing Supabase users must still match a verified school record.
        const selected = expected.current || session.user?.user_metadata?.signup_role;
        if (current !== version.current || e.status !== 403 || admin || school ||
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
    if (school) {
      const token = sessionStorage.getItem(schoolSessionKey);
      if (token) verify({access_token:token, direct:true}, true);
      return () => { version.current++; };
    }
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
    window.addEventListener('firstgear:denied', denied);
    return () => window.removeEventListener('firstgear:denied', denied);
  }, [account]);

  async function submit(event) {
    event.preventDefault();
    if (busy || pending.current || (!school && !client) || limit?.until > Date.now()) return;
    const form = new FormData(event.currentTarget);
    const email = form.get('email')?.trim();
    const password = form.get('password');
    setBusy(true);
    setError('');
    setMessage('');
    pending.current = true;
    try {
      if (school) {
        const registering = mode === 'register';
        const payload = {role, email, password};
        if (registering) payload.name = form.get('name').trim();
        const {access_token, ...profile} = await request(
          registering ? '/api/auth/register/' : '/api/auth/sign-in/', null, 'POST', payload);
        sessionStorage.setItem(schoolSessionKey, access_token);
        expected.current = profile.role;
        setAccount({...profile,session:{access_token,direct:true}});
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
      else if (school) setError([400,403,409].includes(e.status) ? e.message : 'Could not connect. Please try again.');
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
  const registering = mode === 'register';
  const newPassword = mode === 'reset' || registering;
  return <Shell>
    <h2>{mode === 'signin' ? admin ? 'Admin sign in' : 'Welcome back' : titles[mode]}</h2>
    <p>{mode === 'forgot' ? 'Enter your email to request a password reset.' :
      registering ? 'Choose your role and create your own password.' :
      newPassword ? 'Choose a new password of at least 12 characters.' :
      admin ? 'Sign in to manage your school.' : school ? 'Sign in with your First Gear email and password.' : 'Sign in with your existing Supabase account.'}</p>
    <form key={mode + ':' + role} autoComplete="off" onSubmit={submit}>
      {!admin && (mode === 'signin' || registering) &&
        <div className="role-choice" role="radiogroup" aria-label="Account type">
          {[[ 'learner', GraduationCap, 'Learner' ], [ 'instructor', CarFront, 'Instructor' ]].map(([id, Icon, title]) =>
            <label key={id}>
              <input type="radio" name="role" value={id} disabled={busy} checked={role === id} onChange={()=>{setRole(id); change(mode)}}/>
              <Icon size={19}/>{title}
            </label>)}
        </div>}
      {registering && <div className="auth-field">
        <label htmlFor="name">Full name</label>
        <div className="auth-input"><UserRound size={18}/>
          <input id="name" type="text" name="name" maxLength={150} autoComplete="off" placeholder="Enter your full name" required />
        </div>
      </div>}
      {mode !== 'reset' && <div className="auth-field">
        <label htmlFor="email">Email address</label>
        <div className="auth-input"><Mail size={18}/>
          <input id="email" type="email" name="email" autoComplete="off" placeholder="Enter your email" required />
        </div>
      </div>}
      {mode !== 'forgot' && <div className="auth-field">
        <div className="auth-label">
          <label htmlFor="password">{registering ? 'Create password' : newPassword ? 'New password' : 'Password'}</label>
          {!school && mode === 'signin' && <button type="button" disabled={busy} onClick={()=>change('forgot')}>Forgot password?</button>}
        </div>
        <div className="auth-input"><LockKeyhole size={18}/>
          <input id="password" name="password" type={visible ? 'text' : 'password'}
            minLength={newPassword ? 12 : undefined} maxLength={school ? 256 : undefined} autoComplete={newPassword ? 'new-password' : 'off'}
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
      <button className="button primary" disabled={busy || (!school && !client) || remaining > 0}>
        {busy ? 'Please wait…' : remaining > 0 ? `Button available in ${remaining}s` : mode === 'forgot' ? 'Send reset link' : titles[mode]}
        {busy ? <LoaderCircle className="spin" size={19}/> : <ArrowRight size={19}/>}
      </button>
    </form>
    {school && <div className="auth-links">
      {registering ? 'Already have an account?' : 'New to First Gear?'}
      <button type="button" disabled={busy} onClick={()=>change(registering ? 'signin' : 'register')}>
        {registering ? 'Sign in' : 'Create account'}
      </button>
    </div>}
    {!school && mode !== 'signin' && <div className="auth-links">
      <button disabled={busy} onClick={()=>mode === 'reset' ? logout() : change('signin')}>Back to sign in</button>
    </div>}
    <div className="login-note"><ShieldCheck size={15}/> {school ? 'School sign-in' : 'Secure sign-in with Supabase'}</div>
  </Shell>;
}
