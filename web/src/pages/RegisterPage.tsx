import { FormEvent, useState } from 'react';
import { MIN_PASSWORD_LENGTH, registerUser } from '../api/auth';

export default function RegisterPage() {
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [message, setMessage] = useState('');
  const [passwordError, setPasswordError] = useState('');

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setMessage('');
    setPasswordError('');
    if (password.length < MIN_PASSWORD_LENGTH) {
      setPasswordError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters long.`);
      return;
    }
    try {
      await registerUser({ username, email, password });
      setMessage('Registration successful');
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Registration failed';
      if (errorMessage.startsWith('Password must be at least')) {
        setPasswordError(errorMessage);
      } else {
        setMessage(errorMessage);
      }
    }
  }

  return (
    <section className="auth-layout">
      <div className="auth-card">
        <div className="page-heading">
          <span className="eyebrow">Get started</span>
          <h1>Create your account</h1>
          <p>Set up an account to sync your preferences across your devices.</p>
        </div>
        <form className="form-stack" onSubmit={onSubmit}>
          <label className="form-field">
            <span>Username</span>
            <input
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Choose a username"
            />
          </label>
          <label className="form-field">
            <span>Email</span>
            <input
              inputMode="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <label className="form-field">
            <span>Password</span>
            <input
              type="password"
              autoComplete="new-password"
              minLength={MIN_PASSWORD_LENGTH}
              maxLength={1024}
              aria-invalid={passwordError ? 'true' : undefined}
              aria-describedby={passwordError ? 'password-error' : undefined}
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                setPasswordError('');
              }}
              placeholder="Create a password"
            />
            <small className="field-hint">Use at least {MIN_PASSWORD_LENGTH} characters.</small>
            {passwordError && <p className="field-error" id="password-error" role="alert">{passwordError}</p>}
          </label>
          <button className="button button-primary button-wide" type="submit">Create account</button>
          {message && <p className="notice notice-info" role="status">{message}</p>}
        </form>
      </div>
    </section>
  );
}
