import { useState, useEffect } from 'react';
import { jwtDecode } from 'jwt-decode';
import LoginPage from './components/LoginPage';
import DoctorDashboard from './components/DoctorDashboard';
import PatientDashboard from './components/PatientDashboard';
import './index.css';

function App() {
  const [token, setToken] = useState(localStorage.getItem('medlens_token') || null);
  const [role, setRole] = useState(null);
  const [username, setUsername] = useState('');
  const [toasts, setToasts] = useState([]);

  const addToast = (msg, type = 'info') => {
    const id = Date.now();
    setToasts(prev => [...prev, { id, msg, type }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 4500);
  };

  useEffect(() => {
    if (token) {
      try {
        const decoded = jwtDecode(token);
        setRole(decoded.role);
        setUsername(decoded.sub);
      } catch (e) {
        // Invalid token — clear it
        handleLogout();
      }
    } else {
      setRole(null);
      setUsername('');
    }
  }, [token]);

  const handleLogin = (newToken) => {
    localStorage.setItem('medlens_token', newToken);
    setToken(newToken);
  };

  const handleLogout = () => {
    localStorage.removeItem('medlens_token');
    setToken(null);
    setRole(null);
    setUsername('');
  };

  return (
    <>
      {!token && <LoginPage onLogin={handleLogin} />}

      {token && role === 'doctor' && (
        <DoctorDashboard
          token={token}
          username={username}
          onLogout={handleLogout}
          addToast={addToast}
        />
      )}

      {token && role === 'patient' && (
        <PatientDashboard
          token={token}
          username={username}
          onLogout={handleLogout}
          addToast={addToast}
        />
      )}

      {/* Global Toast Notifications */}
      <div className="toast-container">
        {toasts.map(t => (
          <div key={t.id} className={`toast ${t.type}`}>
            {t.type === 'success' && '✅ '}
            {t.type === 'danger' && '🚨 '}
            {t.type === 'warning' && '⚠️ '}
            {t.msg}
          </div>
        ))}
      </div>
    </>
  );
}

export default App;
