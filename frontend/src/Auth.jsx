import React, {useEffect, useRef, useState} from 'react';
import {createClient} from '@supabase/supabase-js';
import {ArrowRight, ShieldCheck} from 'lucide-react';

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_ANON_KEY;
const client = url && key ? createClient(url, key, {auth: {flowType: 'pkce'}}) : null;
const entry = () => window.location.pathname.split('/')[1];
const resetPath = '/reset-password';
const resetCallback = location.pathname === resetPath && new URLSearchParams(location.search).has('code');
const titles = {
  signin: 'Sign in', register: 'Create account', forgot: 'Reset password', reset: 'Set new password',
};
const go = path => window.history.replaceState(null, '', path);

export function AuthGate({children, request, Shell}) {
  const [account, setAccount] = useState(null);
  const [checking, setChecking] = useState(Boolean(client));
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState('signin');
  const [role, setRole] = useState(entry() === 'instructor' ? 'instructor' : entry() === 'learner' ? 'learner' : '');
  const [error, setError] = useState(client ? '' : 'Sign-in is unavailable. Please contact the school.');
  const [retryLogout, setRetryLogout] = useState(null);
  const [message, setMessage] = useState('');
  const admin = entry() === 'admin';
  const expected = useRef(admin ? 'admin' : role);
  const pending = useRef(false);
  const version = useRef(0);
  const recovery = useRef(resetCallback);

  function change(next) {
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
      const profile = await request('/api/me/', session.access_token);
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
        await logout(e.status === 401 ? 'Your session expired. Sign in again.' : 'Ask the school to link or activate your verified account.');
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
    if (busy || !client) return;
    const form = new FormData(event.currentTarget);
    const email = form.get('email')?.trim();
    const password = form.get('password');
    setBusy(true);
    setError('');
    setMessage('');
    pending.current = true;
    try {
      if (mode === 'forgot') {
        const {error} = await client.auth.resetPasswordForEmail(email, {redirectTo: location.origin + resetPath});
        if (error) throw error;
        setMessage('If the account exists, open the reset email in this browser.');
      } else if (mode === 'reset') {
        const {error} = await client.auth.updateUser({password});
        if (error) throw error;
        await logout('', 'global');
        setMessage('Password updated. Sign in with your new password.');
      } else if (mode === 'register') {
        const {data, error} = await client.auth.signUp({email, password, options: {emailRedirectTo: location.origin + '/'}});
        if (error) throw error;
        if (data.session) await logout();
        change('signin');
        setMessage('Check your inbox for a verification link. Once verified, ask the school to link your account before signing in.');
      } else {
        expected.current = admin ? 'admin' : role;
        const {data, error} = await client.auth.signInWithPassword({email, password});
        if (error) throw error;
        await verify(data.session, true);
      }
    } catch (e) {
      if (e.status === 429) setError('Too many attempts. Please wait and try again.');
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
  if (checking) return <div className="loading" role="status">Checking your session…</div>;
  if (account) return children(account, () => logout());
  const newPassword = mode === 'register' || mode === 'reset';
  return <Shell>
    <span className="eyebrow">{admin ? 'ADMINISTRATOR' : 'WELCOME TO DRIVEWISE'}</span>
    <h2>{titles[mode]}<span>.</span></h2>
    <p>{mode === 'register' ? 'Use the email on your school record. Your school approves workspace access.' :
      mode === 'forgot' ? 'Enter your email to request a password reset.' :
      newPassword ? 'Choose a new password of at least 12 characters.' :
      admin ? 'Sign in to manage your school.' : 'Choose your role to open your workspace.'}</p>
    <form key={mode} onSubmit={submit}>
      {!admin && mode === 'signin' && <label>I am a<select required disabled={busy} value={role} onChange={e=>setRole(e.target.value)}>
        <option value="">Select your role</option><option value="instructor">Instructor</option><option value="learner">Learner</option>
      </select></label>}
      {mode !== 'reset' && <label>Email address<input type="email" name="email" autoComplete="username" placeholder="you@example.com" required /></label>}
      {mode !== 'forgot' && <label>{newPassword ? 'New password' : 'Password'}<input name="password" type="password"
        minLength={newPassword ? 12 : undefined} autoComplete={newPassword ? 'new-password' : 'current-password'}
        placeholder={newPassword ? 'At least 12 characters' : 'Enter your password'} required /></label>}
      {error && <div className="form-error" role="alert">{error}</div>}
      {message && <p className="auth-message" role="status">{message}</p>}
      <button className="button primary" disabled={busy || !client}>{busy ? 'Please wait…' : mode === 'forgot' ? 'Send reset link' : titles[mode]} <ArrowRight size={16}/></button>
    </form>
    <div className="auth-links">
      {mode === 'signin' ? <>
        <button disabled={busy} onClick={()=>change('forgot')}>Forgot password?</button>
        {!admin && <button disabled={busy} onClick={()=>change('register')}>Create account</button>}
      </> : <button disabled={busy} onClick={()=>mode === 'reset' ? logout() : change('signin')}>Back to sign in</button>}
    </div>
    <div className="login-note"><ShieldCheck size={16}/> Secure sign-in powered by Supabase</div>
  </Shell>;
}
