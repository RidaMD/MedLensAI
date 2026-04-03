import { useState, useEffect } from 'react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine
} from 'recharts';

const API = 'http://localhost:8000';

const effColor = (score) => {
  if (!score && score !== 0) return 'var(--text-dim)';
  if (score >= 80) return 'var(--success)';
  if (score >= 50) return 'var(--warning)';
  return 'var(--danger)';
};

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{ background: 'rgba(12,20,40,0.95)', border: '1px solid rgba(56,189,248,0.2)', borderRadius: 10, padding: '0.75rem 1rem', fontSize: '0.82rem' }}>
      <p style={{ fontWeight: 700, color: '#f0f6ff', marginBottom: 4 }}>{label}</p>
      {payload.map(p => (
        <p key={p.name} style={{ color: p.color }}>Efficiency: <strong>{p.value}%</strong></p>
      ))}
    </div>
  );
};

export default function PatientDashboard({ token, username, onLogout, addToast }) {
  const [tab, setTab] = useState('overview');
  const [profile, setProfile] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  // AI Bot
  const [botMessages, setBotMessages] = useState([
    { role: 'ai', text: "Hello! I'm your MedLens Health Assistant. I can explain your medications, answer health questions, and let you know if anything in your profile needs attention. How can I help you today?" }
  ]);
  const [botInput, setBotInput] = useState('');
  const [botLoading, setBotLoading] = useState(false);

  // Lab upload
  const [labLoading, setLabLoading] = useState(false);
  const [labFindings, setLabFindings] = useState(null);

  const authHeaders = { 'Authorization': `Bearer ${token}` };

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [profileRes, histRes] = await Promise.all([
        fetch(`${API}/api/patient/me`, { headers: authHeaders }),
        fetch(`${API}/api/patient/history`, { headers: authHeaders }),
      ]);
      if (profileRes.ok) setProfile(await profileRes.json());
      if (histRes.ok) setHistory(await histRes.json());
    } catch (e) {
      addToast('Failed to load profile data', 'danger');
    }
    setLoading(false);
  };

  const sendBotMessage = async () => {
    if (!botInput.trim() || botLoading) return;
    const userMsg = botInput.trim();
    setBotInput('');
    setBotMessages(prev => [...prev, { role: 'user', text: userMsg }]);
    setBotLoading(true);

    try {
      const res = await fetch(`${API}/api/patient/ai-explain`, {
        method: 'POST',
        headers: { ...authHeaders, 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: userMsg })
      });
      const data = await res.json();
      setBotMessages(prev => [...prev, { role: 'ai', text: data.message, isDanger: data.is_danger_flag, flagMsg: data.flag_message }]);
      if (data.is_danger_flag) addToast('⚠️ Health risk detected — see AI message', 'danger');
    } catch (e) {
      setBotMessages(prev => [...prev, { role: 'ai', text: 'I apologize — I had trouble connecting to the health intelligence system. Please try again in a moment.' }]);
    }
    setBotLoading(false);
  };

  const handleLabUpload = async (e) => {
    const file = e.target.files[0]; if (!file) return;
    setLabLoading(true);
    const fd = new FormData(); fd.append('file', file);
    try {
      const res = await fetch(`${API}/api/lab-upload`, { method: 'POST', headers: authHeaders, body: fd });
      const data = await res.json();
      setLabFindings(data.ai_findings);
      addToast('Lab report processed & profile updated', 'success');
      loadData(); // Refresh profile
    } catch (e) { addToast('Lab upload failed', 'danger'); }
    finally { setLabLoading(false); e.target.value = ''; }
  };

  const chartData = history
    .filter(h => h.efficiency_score != null)
    .map(h => ({ name: h.drug_name, score: parseFloat(h.efficiency_score.toFixed(1)) }));

  const navItems = [
    { id: 'overview', icon: '🏠', label: 'My Health' },
    { id: 'history', icon: '📋', label: 'Medication History' },
    { id: 'bot', icon: '🤖', label: 'AI Health Assistant' },
    { id: 'lab', icon: '🧪', label: 'Lab Upload' },
  ];

  if (loading) return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
      <div style={{ textAlign: 'center' }}>
        <div className="spinner" style={{ marginBottom: '1rem' }} />
        <p className="text-muted">Loading your health profile...</p>
      </div>
    </div>
  );

  return (
    <div className="app-layout">
      {/* SIDEBAR */}
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div className="sidebar-logo-icon">🧬</div>
          <div>
            <span className="sidebar-logo-text">MedLensAI</span>
            <span className="sidebar-logo-sub">Patient Portal</span>
          </div>
        </div>

        <span className="sidebar-section-label">Navigation</span>
        {navItems.map(n => (
          <button key={n.id} className={`nav-item ${tab === n.id ? 'active' : ''}`} onClick={() => setTab(n.id)}>
            <span className="nav-icon">{n.icon}</span> {n.label}
          </button>
        ))}

        <div className="sidebar-bottom">
          {profile && (
            <div style={{ padding: '0.75rem', marginBottom: '0.75rem', background: 'rgba(16,185,129,0.08)', borderRadius: 10, border: '1px solid rgba(16,185,129,0.2)', fontSize: '0.8rem' }}>
              <div style={{ color: 'var(--text-dim)', marginBottom: 2 }}>Blood Type</div>
              <div style={{ fontWeight: 700, color: 'var(--success)', fontSize: '1.1rem' }}>{profile.blood_type || '—'}</div>
              {profile.cyp2c19_status && (
                <div style={{ color: 'var(--text-secondary)', fontSize: '0.72rem', marginTop: 4 }}>{profile.cyp2c19_status}</div>
              )}
            </div>
          )}
          <div className="sidebar-user">
            <div className="user-avatar">{username[0]?.toUpperCase() || 'P'}</div>
            <div>
              <div className="user-name">{profile?.name || username}</div>
              <div className="user-role">🧬 Patient</div>
            </div>
          </div>
          <button className="btn btn-ghost btn-block btn-sm" onClick={onLogout}>← Log Off</button>
        </div>
      </aside>

      {/* MAIN */}
      <main className="main-content">

        {/* ══════════ MY HEALTH OVERVIEW ══════════ */}
        {tab === 'overview' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">My Health Overview</div>
                <div className="page-header-sub">Your personal genomic & medication profile</div>
              </div>
              <span className="badge badge-success">🔒 Data Encrypted</span>
            </div>
            <div className="page-content">
              {profile && (
                <>
                  <div className="stats-row" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
                    {[
                      { icon: '🩸', label: 'Blood Type', value: profile.blood_type || '—', sub: 'ABO / Rh system', color: 'var(--danger)' },
                      { icon: '⚠️', label: 'Allergies', value: profile.allergies ? profile.allergies.split(',').length : 0, sub: profile.allergies || 'None recorded', color: 'var(--warning)' },
                      { icon: '🧬', label: 'CYP2C19 Status', value: profile.cyp2c19_status?.split(' ')[0] || '—', sub: profile.cyp2c19_status || '', color: 'var(--accent-purple)' },
                    ].map((s, i) => (
                      <div className="stat-card" key={i} style={{ animationDelay: `${i * 0.08}s` }}>
                        <span className="stat-icon">{s.icon}</span>
                        <span className="stat-label">{s.label}</span>
                        <span className="stat-value" style={{ color: s.color, fontSize: '1.3rem' }}>{s.value}</span>
                        <span className="stat-sub">{s.sub}</span>
                      </div>
                    ))}
                  </div>

                  {/* Phenotypic Profile */}
                  {profile.phenotypes?.length > 0 && (
                    <div className="glass-panel">
                      <div className="section-title">🧬 Pharmacogenomic Profile</div>
                      <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                        {profile.phenotypes.map((p, i) => (
                          <div key={i} style={{ background: 'rgba(167,139,250,0.08)', border: '1px solid rgba(167,139,250,0.25)', borderRadius: 10, padding: '0.75rem 1rem', minWidth: 160 }}>
                            <div style={{ fontSize: '0.72rem', color: 'var(--accent-purple)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>{p.gene}</div>
                            <div style={{ fontWeight: 700, marginTop: 2 }}>{p.status}</div>
                            <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginTop: 4 }}>
                              {p.status === 'Poor Metabolizer' ? '⚠️ Some drugs may not work as expected' :
                               p.status === 'Rapid Metabolizer' ? '⚡ Drugs may clear faster than normal' :
                               '✓ Standard drug metabolism'}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Allergies & Restrictions */}
                  <div className="two-col">
                    <div className="glass-panel">
                      <div className="section-title">⚠️ Allergies</div>
                      {profile.allergies ? (
                        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                          {profile.allergies.split(',').map((a, i) => (
                            <span key={i} className="badge badge-danger">{a.trim()}</span>
                          ))}
                        </div>
                      ) : <p className="text-muted text-sm">No allergies recorded.</p>}
                    </div>
                    <div className="glass-panel">
                      <div className="section-title">🚫 Restrictions</div>
                      {profile.restrictions ? (
                        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                          {profile.restrictions.split(',').map((r, i) => (
                            <span key={i} className="badge badge-warning">{r.trim()}</span>
                          ))}
                        </div>
                      ) : <p className="text-muted text-sm">No restrictions recorded.</p>}
                    </div>
                  </div>

                  {/* Lab Benchmarks */}
                  {profile.phenotype_benchmark && Object.keys(profile.phenotype_benchmark).length > 0 && (
                    <div className="glass-panel">
                      <div className="section-title">🔬 Lab Benchmarks (AI Extracted)</div>
                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '0.6rem' }}>
                        {Object.entries(profile.phenotype_benchmark).map(([k, v]) => (
                          <div key={k} style={{ background: 'rgba(6,11,24,0.5)', borderRadius: 8, padding: '0.65rem 0.9rem', border: '1px solid var(--glass-border)' }}>
                            <div style={{ fontSize: '0.71rem', color: 'var(--text-dim)', textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</div>
                            <div style={{ fontFamily: 'var(--text-mono)', fontWeight: 600, fontSize: '0.9rem', marginTop: 2 }}>{v}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {profile.additional_info && (
                    <div className="glass-panel">
                      <div className="section-title">📝 Clinical Notes</div>
                      <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', lineHeight: 1.7 }}>{profile.additional_info}</p>
                    </div>
                  )}
                </>
              )}
            </div>
          </>
        )}

        {/* ══════════ MEDICATION HISTORY ══════════ */}
        {tab === 'history' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">📋 Medication History</div>
                <div className="page-header-sub">Your complete treatment journey & effectiveness scores</div>
              </div>
              <span className="badge badge-info">{history.length} records</span>
            </div>
            <div className="page-content">
              {history.length === 0 ? (
                <div className="glass-panel">
                  <div className="empty-state">
                    <div className="empty-state-icon">💊</div>
                    <p>No medication records yet. Your doctor will add them after your visits.</p>
                  </div>
                </div>
              ) : (
                <>
                  {/* Efficiency Chart */}
                  {chartData.length > 0 && (
                    <div className="glass-panel">
                      <h3 className="mb-2">📈 My Treatment Effectiveness Over Time</h3>
                      <p className="text-sm text-muted mb-2">
                        This shows how well each of your medications has been working (0 = not effective, 100 = very effective).
                        The green dashed line is your target.
                      </p>
                      <ResponsiveContainer width="100%" height={240}>
                        <LineChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 30 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                          <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} angle={-20} textAnchor="end" />
                          <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} unit="%" />
                          <Tooltip content={<CustomTooltip />} />
                          <ReferenceLine y={80} stroke="rgba(16,185,129,0.5)" strokeDasharray="4 4" label={{ value: 'Target', fill: '#10b981', fontSize: 10 }} />
                          <Line type="monotone" dataKey="score" name="Effectiveness"
                            stroke="var(--accent-teal)" strokeWidth={2.5}
                            dot={{ fill: 'var(--accent-teal)', r: 5, strokeWidth: 2, stroke: '#060b18' }}
                            activeDot={{ r: 7 }} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  )}

                  {/* Table */}
                  <div className="glass-panel">
                    <h3 className="mb-2">Medication Records</h3>
                    <div className="table-wrapper">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Medication</th>
                            <th>Dosage</th>
                            <th>Date</th>
                            <th>Side Effects</th>
                            <th>Effectiveness</th>
                            <th>Doctor's Notes</th>
                          </tr>
                        </thead>
                        <tbody>
                          {history.map(h => (
                            <tr key={h.id}>
                              <td><strong>{h.drug_name}</strong></td>
                              <td><span className="text-mono text-sm">{h.dosage || '—'}</span></td>
                              <td><span className="text-mono text-sm text-muted">{h.visit_date || h.date_recorded || '—'}</span></td>
                              <td><span className="text-sm">{h.side_effects || <span className="text-dim">None</span>}</span></td>
                              <td>
                                {h.efficiency_score != null ? (
                                  <div className="eff-bar-wrap">
                                    <div className="eff-bar-bg">
                                      <div className="eff-bar-fill" style={{ width: `${h.efficiency_score}%`, background: effColor(h.efficiency_score) }} />
                                    </div>
                                    <span className="eff-label" style={{ color: effColor(h.efficiency_score) }}>{h.efficiency_score}%</span>
                                  </div>
                                ) : <span className="text-dim">—</span>}
                              </td>
                              <td><span className="text-sm text-muted" style={{ fontStyle: h.remarks ? 'italic' : 'normal' }}>{h.remarks || '—'}</span></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  {/* Timeline */}
                  <div className="glass-panel">
                    <h3 className="mb-2">🕐 My Treatment Timeline</h3>
                    <div className="timeline">
                      {[...history].reverse().map((h, i) => (
                        <div className="timeline-item" key={h.id} style={{ animationDelay: `${i * 0.05}s` }}>
                          <div className="timeline-dot" style={{ background: effColor(h.efficiency_score) }} />
                          <div className="timeline-card">
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                              <div>
                                <span className="timeline-date">{h.visit_date || h.date_recorded}</span>
                                <div className="timeline-drug">{h.drug_name} {h.dosage && <span style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontWeight: 400 }}>— {h.dosage}</span>}</div>
                              </div>
                              {h.efficiency_score != null && (
                                <span className="badge" style={{ background: 'rgba(6,11,24,0.6)', border: `1px solid ${effColor(h.efficiency_score)}`, color: effColor(h.efficiency_score), fontFamily: 'var(--text-mono)' }}>
                                  {h.efficiency_score}% effective
                                </span>
                              )}
                            </div>
                            {h.side_effects && <div className="timeline-meta">⚠️ Side effects: {h.side_effects}</div>}
                            {h.remarks && <div className="timeline-meta" style={{ marginTop: 4, fontStyle: 'italic' }}>💬 "{h.remarks}"</div>}
                            {h.reason_for_switch && <div style={{ marginTop: 6 }}><span className="badge badge-warning" style={{ fontSize: '0.7rem' }}>↩ {h.reason_for_switch}</span></div>}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              )}
            </div>
          </>
        )}

        {/* ══════════ AI HEALTH BOT ══════════ */}
        {tab === 'bot' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">🤖 AI Health Assistant</div>
                <div className="page-header-sub">Personalized health explanations based on your profile</div>
              </div>
              <span className="badge badge-purple">Powered by Gemini AI</span>
            </div>
            <div className="page-content">
              <div className="two-col" style={{ alignItems: 'start' }}>
                <div className="glass-panel" style={{ minHeight: 500, display: 'flex', flexDirection: 'column' }}>
                  <div className="section-title">Chat with Your Health Assistant</div>

                  <div className="bot-messages" style={{ flex: 1 }}>
                    {botMessages.map((msg, i) => (
                      <div key={i}>
                        {msg.role === 'ai' && (
                          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'flex-start' }}>
                            <div style={{ width: 32, height: 32, borderRadius: '50%', background: 'linear-gradient(135deg, #38bdf8, #2dd4bf)', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0, fontSize: '0.9rem' }}>🤖</div>
                            <div>
                              <div className={`bot-msg ai${msg.isDanger ? ' danger-flag' : ''}`}>
                                <p>{msg.text}</p>
                              </div>
                              {msg.isDanger && msg.flagMsg && (
                                <div className="alert-card danger" style={{ maxWidth: '85%', marginTop: '0.4rem', padding: '0.65rem 1rem' }}>
                                  <strong>🚨 {msg.flagMsg}</strong>
                                </div>
                              )}
                            </div>
                          </div>
                        )}
                        {msg.role === 'user' && (
                          <div className="bot-msg user">{msg.text}</div>
                        )}
                      </div>
                    ))}
                    {botLoading && (
                      <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                        <div style={{ width: 32, height: 32, borderRadius: '50%', background: 'linear-gradient(135deg, #38bdf8, #2dd4bf)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '0.9rem' }}>🤖</div>
                        <div className="bot-msg ai" style={{ padding: '0.75rem' }}>
                          <div style={{ display: 'flex', gap: '4px' }}>
                            {[0, 1, 2].map(i => (
                              <div key={i} style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--accent-primary)', animation: `spin 1.2s ${i * 0.2}s ease-in-out infinite` }} />
                            ))}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>

                  <div className="bot-input-row" style={{ marginTop: '1rem' }}>
                    <input
                      id="bot-input"
                      placeholder="Ask about your medications, side effects, recovery..."
                      value={botInput}
                      onChange={e => setBotInput(e.target.value)}
                      onKeyDown={e => e.key === 'Enter' && sendBotMessage()}
                    />
                    <button className="btn btn-primary" onClick={sendBotMessage} disabled={botLoading || !botInput.trim()}>Send</button>
                  </div>

                  {/* Suggested questions */}
                  <div style={{ marginTop: '0.75rem', display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                    {[
                      'How is my medication helping me?',
                      'What are my drug side effects?',
                      'Is my health at risk?',
                      'Explain my genetic profile',
                    ].map((q, i) => (
                      <button key={i} className="btn btn-ghost btn-sm" style={{ fontSize: '0.75rem' }}
                        onClick={() => { setBotInput(q); }}>
                        {q}
                      </button>
                    ))}
                  </div>
                </div>

                <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                  <div className="glass-panel">
                    <div className="section-title">⚠️ Important Notice</div>
                    <p className="text-sm text-muted" style={{ lineHeight: 1.75 }}>
                      This AI assistant explains your health data in simple terms. It is <strong style={{ color: 'var(--text-primary)' }}>NOT a substitute</strong> for professional medical advice.
                      Always consult your doctor before making any changes to your medication.
                    </p>
                  </div>
                  {profile && (
                    <div className="glass-panel">
                      <div className="section-title">Your Profile Context (AI uses this)</div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', fontSize: '0.82rem' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid var(--glass-border)' }}>
                          <span className="text-muted">Blood Type</span><span className="text-mono">{profile.blood_type || '—'}</span>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid var(--glass-border)' }}>
                          <span className="text-muted">Phenotype</span><span className="text-mono" style={{ fontSize: '0.75rem' }}>{profile.cyp2c19_status || '—'}</span>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0', borderBottom: '1px solid var(--glass-border)' }}>
                          <span className="text-muted">Medications</span><span>{history.length} records</span>
                        </div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0.4rem 0' }}>
                          <span className="text-muted">Allergies</span><span>{profile.allergies || 'None'}</span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </>
        )}

        {/* ══════════ LAB UPLOAD ══════════ */}
        {tab === 'lab' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">🧪 Upload Lab Report</div>
                <div className="page-header-sub">AI extracts your health benchmarks and updates your encrypted profile</div>
              </div>
            </div>
            <div className="page-content">
              <div className="two-col">
                <div className="glass-panel">
                  <div className="section-title">Upload Your Report</div>
                  <p className="text-sm text-muted mb-2">
                    Upload a lab test result (PDF, DOCX, or text). Our AI will extract key values like blood type, genetic markers, and biomarkers — all stored with AES-256 encryption.
                  </p>
                  <label style={{
                    display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                    border: '2px dashed var(--glass-border)', borderRadius: 12, padding: '2.5rem 1rem',
                    cursor: 'pointer', transition: 'border-color 0.2s', textAlign: 'center', minHeight: 200
                  }}>
                    {labLoading ? (
                      <><div className="spinner" /><p className="text-sm text-muted mt-2">Processing with Gemini AI...</p></>
                    ) : (
                      <>
                        <span style={{ fontSize: '3rem' }}>📋</span>
                        <p style={{ fontWeight: 600, marginTop: '0.75rem' }}>Click to upload your lab report</p>
                        <p className="text-sm text-muted mt-1">PDF, DOCX, or TXT · Encrypted before storage</p>
                        <p className="text-xs text-dim mt-1">🔒 Your data is encrypted immediately on upload</p>
                        <input type="file" onChange={handleLabUpload} style={{ display: 'none' }} accept=".pdf,.docx,.txt" />
                      </>
                    )}
                  </label>

                  {labFindings && (
                    <div className="alert-card success" style={{ marginTop: '1rem' }}>
                      <strong>✅ Lab report processed!</strong>
                      <p className="text-sm mt-1">Your profile has been updated with the extracted data below.</p>
                    </div>
                  )}
                </div>

                <div className="glass-panel">
                  <div className="section-title">
                    {labFindings ? '🔬 Newly Extracted Data' : '🔬 Current Lab Benchmarks'}
                  </div>
                  {(labFindings || profile?.phenotype_benchmark) && Object.keys(labFindings || profile?.phenotype_benchmark || {}).length > 0 ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      {Object.entries(labFindings || profile.phenotype_benchmark).map(([k, v]) => (
                        <div key={k} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.6rem 0.85rem', background: 'rgba(6,11,24,0.5)', borderRadius: 8, border: '1px solid var(--glass-border)' }}>
                          <span className="text-sm text-muted" style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
                          <span className="text-sm text-mono" style={{ color: 'var(--accent-teal)' }}>{v}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="empty-state">
                      <div className="empty-state-icon">🧬</div>
                      <p>No lab data yet. Upload a report to get started.</p>
                    </div>
                  )}

                  <div style={{ marginTop: '1rem', padding: '0.75rem 1rem', background: 'rgba(56,189,248,0.06)', borderRadius: 8, border: '1px solid rgba(56,189,248,0.15)', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    🔒 All extracted values are encrypted with AES-256 before being stored in the database. Your data is private.
                  </div>
                </div>
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
