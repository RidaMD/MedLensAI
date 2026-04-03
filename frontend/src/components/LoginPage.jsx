import { useState } from 'react';

const API = 'http://localhost:8000';

export default function LoginPage({ onLogin }) {
  const [role, setRole] = useState('doctor');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [showRegister, setShowRegister] = useState(false);
  // Registration state
  const [regData, setRegData] = useState({ username: '', email: '', password: '', name: '', blood_type: '', allergies: '', cyp2c19_status: 'Normal Metabolizer' });
  const [regLoading, setRegLoading] = useState(false);
  const [regError, setRegError] = useState('');
  const [regSuccess, setRegSuccess] = useState('');

  const handleLogin = async (e) => {
    e.preventDefault();
    if (!username || !password) { setError('Please enter credentials.'); return; }
    setLoading(true);
    setError('');
    try {
      const form = new URLSearchParams();
      form.append('username', username);
      form.append('password', password);
      const res = await fetch(`${API}/api/token`, { method: 'POST', body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Login failed');
      onLogin(data.access_token);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const switchRole = (r) => {
    setRole(r);
    setUsername('');
    setPassword('');
    setError('');
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setRegLoading(true); setRegError(''); setRegSuccess('');
    try {
      const res = await fetch(`${API}/api/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(regData)
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Registration failed');
      setRegSuccess('Account created! You can now log in with your email.');
      setRegData({ username: '', email: '', password: '', name: '', blood_type: '', allergies: '', cyp2c19_status: 'Normal Metabolizer' });
    } catch (err) { setRegError(err.message); }
    finally { setRegLoading(false); }
  };

  return (
    <div className="login-page">
      {/* Floating DNA blobs */}
      <div style={{ position: 'absolute', inset: 0, overflow: 'hidden', pointerEvents: 'none' }}>
        {[...Array(6)].map((_, i) => (
          <div key={i} style={{
            position: 'absolute',
            width: `${150 + i * 60}px`, height: `${150 + i * 60}px`,
            borderRadius: '50%',
            background: i % 2 === 0
              ? 'radial-gradient(circle, rgba(56,189,248,0.04) 0%, transparent 70%)'
              : 'radial-gradient(circle, rgba(167,139,250,0.03) 0%, transparent 70%)',
            left: `${(i * 17 + 5) % 90}%`,
            top: `${(i * 23 + 10) % 85}%`,
            animation: `glow-pulse ${3 + i * 0.7}s ease-in-out infinite alternate`,
          }} />
        ))}
      </div>

      <div className="login-card">
        <div className="login-logo">
          <div className="login-logo-icon">🧬</div>
          <h1>MedLensAI</h1>
          <p>Clinical Pharmacogenomics Intelligence Platform</p>
        </div>

        <div className="role-toggle">
          <button className={role === 'doctor' ? 'active' : ''} onClick={() => switchRole('doctor')}>
            🩺 Doctor Portal
          </button>
          <button className={role === 'patient' ? 'active' : ''} onClick={() => switchRole('patient')}>
            🧬 Patient Portal
          </button>
        </div>

        {!showRegister ? (
          <form className="login-form" onSubmit={handleLogin}>
            <div className="input-group">
              <label className="input-label">{role === 'doctor' ? 'Username' : 'Email Address'}</label>
              <input id="login-username" type={role === 'patient' ? 'email' : 'text'}
                placeholder={role === 'doctor' ? 'Enter username' : 'Enter email'}
                value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" />
            </div>
            <div className="input-group">
              <label className="input-label">Password</label>
              <input id="login-password" type="password" placeholder="Enter password"
                value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" />
            </div>
            {error && <div className="login-error">⚠️ {error}</div>}
            <button id="login-submit" type="submit" className="btn btn-primary btn-lg btn-block" disabled={loading}>
              {loading ? <><span className="spinner spinner-sm" /> Authenticating...</> : `Sign In →`}
            </button>
            {role === 'patient' && (
              <button type="button" className="btn btn-ghost btn-block btn-sm" style={{ marginTop: '0.25rem' }} onClick={() => setShowRegister(true)}>
                New patient? Create account
              </button>
            )}
          </form>
        ) : (
          <form className="login-form" onSubmit={handleRegister}>
            <h3 style={{ marginBottom: '0.5rem', color: 'var(--accent-primary)' }}>Create Patient Account</h3>
            {[{ label: 'Full Name', key: 'name', placeholder: 'Your legal name' },
              { label: 'Patient ID (username)', key: 'username', placeholder: 'Unique patient ID' },
              { label: 'Email', key: 'email', placeholder: 'Email address', type: 'email' },
              { label: 'Password', key: 'password', placeholder: 'Strong password', type: 'password' },
              { label: 'Blood Type', key: 'blood_type', placeholder: 'e.g. O+, A-, B+' },
              { label: 'Known Allergies', key: 'allergies', placeholder: 'e.g. Penicillin or None' },
            ].map(f => (
              <div key={f.key} className="input-group">
                <label className="input-label">{f.label}</label>
                <input type={f.type || 'text'} placeholder={f.placeholder} value={regData[f.key]}
                  onChange={e => setRegData(p => ({ ...p, [f.key]: e.target.value }))} />
              </div>
            ))}
            <div className="input-group">
              <label className="input-label">CYP2C19 Status (if known)</label>
              <select value={regData.cyp2c19_status} onChange={e => setRegData(p => ({ ...p, cyp2c19_status: e.target.value }))}>
                <option>Normal Metabolizer</option>
                <option>Poor Metabolizer</option>
                <option>Intermediate Metabolizer</option>
                <option>Rapid Metabolizer</option>
                <option>Ultra-rapid Metabolizer</option>
              </select>
            </div>
            {regError && <div className="login-error">⚠️ {regError}</div>}
            {regSuccess && <div className="alert-card success" style={{ marginTop: 0 }}><p>✅ {regSuccess}</p></div>}
            <button type="submit" className="btn btn-primary btn-block" disabled={regLoading}>
              {regLoading ? <><span className="spinner spinner-sm" /> Creating account...</> : 'Create Account'}
            </button>
            <button type="button" className="btn btn-ghost btn-block btn-sm" onClick={() => setShowRegister(false)}>← Back to Login</button>
          </form>
        )}

        <div className="login-footer">
          <p>🔒 All patient data is AES-256 encrypted at rest · HIPAA Compliant</p>
        </div>
      </div>
    </div>
  );
}
