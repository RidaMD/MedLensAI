import { useState, useEffect } from 'react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine, BarChart, Bar, RadarChart,
  Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Cell, Legend
} from 'recharts';

const API = 'http://localhost:8000';

// ─── Helpers ───────────────────────────────────────────────────────────────
const effColor = (score) => {
  if (!score && score !== 0) return 'var(--text-dim)';
  if (score >= 80) return 'var(--success)';
  if (score >= 50) return 'var(--warning)';
  return 'var(--danger)';
};

const DangerBadge = ({ level }) => {
  const map = {
    DANGER:  { cls: 'badge-danger',  icon: '🚨', label: 'DANGER' },
    CAUTION: { cls: 'badge-warning', icon: '⚠️', label: 'CAUTION' },
    SAFE:    { cls: 'badge-success', icon: '✅', label: 'SAFE' },
  };
  const m = map[level] || map.SAFE;
  return <span className={`badge ${m.cls}`}>{m.icon} {m.label}</span>;
};

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={{
      background: 'rgba(12, 20, 40, 0.95)', border: '1px solid rgba(56,189,248,0.2)',
      borderRadius: 10, padding: '0.75rem 1rem', fontSize: '0.82rem'
    }}>
      <p style={{ fontWeight: 700, color: '#f0f6ff', marginBottom: 4 }}>{label}</p>
      {payload.map(p => (
        <p key={p.name} style={{ color: p.color, margin: '2px 0' }}>
          {p.name}: <strong>{p.value}{typeof p.value === 'number' && p.value <= 100 ? '%' : ''}</strong>
        </p>
      ))}
    </div>
  );
};

// ─── Drug-Phenotype Efficiency Chart ─────────────────────────────────────────
const METABOLIZER_SCORES = {
  'Normal Metabolizer':        { drugEff: 88, genomicRisk: 10, description: 'Drug metabolizes at expected rate' },
  'Rapid Metabolizer':         { drugEff: 55, genomicRisk: 40, description: 'Drug clears faster — may under-dose' },
  'Ultra-rapid Metabolizer':   { drugEff: 30, genomicRisk: 72, description: 'Extremely fast clearance — high toxicity risk if prodrug' },
  'Intermediate Metabolizer':  { drugEff: 65, genomicRisk: 35, description: 'Reduced enzyme activity — partial effect' },
  'Poor Metabolizer':          { drugEff: 20, genomicRisk: 85, description: 'Minimal conversion — drug likely ineffective or toxic' },
};

const DrugPhenotypeChart = ({ drugName, phenotypes }) => {
  if (!drugName || !phenotypes?.length) return null;
  const patientStatus = phenotypes[0]?.status || 'Normal Metabolizer';
  const data = Object.entries(METABOLIZER_SCORES).map(([status, vals]) => ({
    status: status.replace(' Metabolizer', ''),
    efficiency: vals.drugEff,
    genomicRisk: vals.genomicRisk,
    isPatient: status === patientStatus,
  }));

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '0.75rem' }}>
        <h3>Drug–Phenotype Efficiency: {drugName}</h3>
        <span className="badge badge-purple">🧬 {patientStatus}</span>
      </div>
      <p className="text-sm text-muted" style={{ marginBottom: '1rem' }}>
        How effectively <strong>{drugName}</strong> works across genetic metabolizer types.
        Patient's actual phenotype is highlighted in orange.
      </p>
      <ResponsiveContainer width="100%" height={240}>
        <BarChart data={data} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
          <XAxis dataKey="status" tick={{ fill: '#94a3b8', fontSize: 10 }} />
          <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} unit="%" />
          <Tooltip content={<CustomTooltip />} />
          <Legend wrapperStyle={{ fontSize: '0.78rem', color: '#94a3b8' }} />
          <Bar dataKey="efficiency" name="Drug Effectiveness" radius={[4,4,0,0]}>
            {data.map((entry, i) => (
              <Cell key={i} fill={entry.isPatient ? '#fbbf24' : entry.efficiency >= 70 ? '#10b981' : entry.efficiency >= 45 ? '#38bdf8' : '#f43f5e'} />
            ))}
          </Bar>
          <Bar dataKey="genomicRisk" name="Genomic Risk" fill="rgba(244,63,94,0.45)" radius={[4,4,0,0]} />
        </BarChart>
      </ResponsiveContainer>
      <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.5rem', fontSize: '0.74rem', color: 'var(--text-dim)' }}>
        <span style={{ color: '#fbbf24' }}>■</span> Patient's phenotype
        <span style={{ color: '#10b981', marginLeft: '0.5rem' }}>■</span> Optimal
        <span style={{ color: '#f43f5e', marginLeft: '0.5rem' }}>■</span> Poor response
      </div>
    </div>
  );
};

// ─── Body Impact Combination Chart ───────────────────────────────────────────
const SYSTEM_IMPACT_MAP = {
  // drug → { organ system impact scores 0-100 (higher = more stressed) }
  default: { Cardiac: 20, Hepatic: 25, Renal: 15, CNS: 15, Hematologic: 10, GI: 20 },
  clopidogrel: { Cardiac: 35, Hepatic: 40, Renal: 10, CNS: 5, Hematologic: 75, GI: 30 },
  ticagrelor:  { Cardiac: 30, Hepatic: 20, Renal: 15, CNS: 10, Hematologic: 65, GI: 35 },
  warfarin:    { Cardiac: 20, Hepatic: 45, Renal: 20, CNS: 10, Hematologic: 90, GI: 25 },
  metformin:   { Cardiac: 10, Hepatic: 35, Renal: 50, CNS: 5,  Hematologic: 10, GI: 55 },
  omeprazole:  { Cardiac: 5,  Hepatic: 30, Renal: 10, CNS: 10, Hematologic: 5,  GI: 20 },
  lisinopril:  { Cardiac: 25, Hepatic: 15, Renal: 45, CNS: 10, Hematologic: 10, GI: 10 },
  amlodipine:  { Cardiac: 40, Hepatic: 30, Renal: 10, CNS: 5,  Hematologic: 5,  GI: 10 },
  simvastatin: { Cardiac: 10, Hepatic: 55, Renal: 15, CNS: 5,  Hematologic: 10, GI: 20 },
  aspirin:     { Cardiac: 20, Hepatic: 20, Renal: 20, CNS: 5,  Hematologic: 50, GI: 45 },
  codeine:     { Cardiac: 15, Hepatic: 35, Renal: 10, CNS: 70, Hematologic: 5,  GI: 40 },
};

const ORGAN_COLORS = {
  Cardiac: '#f43f5e', Hepatic: '#fbbf24', Renal: '#38bdf8',
  CNS: '#a78bfa', Hematologic: '#fb923c', GI: '#34d399'
};

const BodyImpactChart = ({ prescribedDrug, history }) => {
  // Combine top 5 current meds + the drug being prescribed
  const topMeds = history.slice(-5).map(h => h.drug_name.toLowerCase());
  if (prescribedDrug) topMeds.push(prescribedDrug.toLowerCase());
  const uniqueMeds = [...new Set(topMeds)].slice(0, 6);

  // Build radar data: one point per organ system
  const organs = ['Cardiac', 'Hepatic', 'Renal', 'CNS', 'Hematologic', 'GI'];
  const radarData = organs.map(organ => {
    const point = { organ };
    uniqueMeds.forEach(med => {
      const impacts = SYSTEM_IMPACT_MAP[med] || SYSTEM_IMPACT_MAP.default;
      point[med] = impacts[organ];
    });
    // Combined (average weighted)
    const vals = uniqueMeds.map(m => (SYSTEM_IMPACT_MAP[m] || SYSTEM_IMPACT_MAP.default)[organ]);
    point['Combined'] = Math.min(100, Math.round(vals.reduce((a, b) => a + b, 0) / vals.length * 1.3));
    return point;
  });

  const RADAR_COLORS = ['#38bdf8','#10b981','#fbbf24','#f43f5e','#a78bfa','#fb923c'];

  return (
    <div>
      <h3 style={{ marginBottom: '0.5rem' }}>Overall Body Impact — Drug Combination Analysis</h3>
      <p className="text-sm text-muted" style={{ marginBottom: '1rem' }}>
        Organ system stress from combining top medications + <strong style={{ color: 'var(--accent-primary)' }}>{prescribedDrug}</strong>.
        Higher score = higher stress on that system.
      </p>
      <ResponsiveContainer width="100%" height={280}>
        <RadarChart data={radarData}>
          <PolarGrid stroke="rgba(255,255,255,0.08)" />
          <PolarAngleAxis dataKey="organ" tick={{ fill: '#94a3b8', fontSize: 11 }} />
          <PolarRadiusAxis angle={30} domain={[0, 100]} tick={{ fill: '#475569', fontSize: 9 }} />
          {uniqueMeds.map((med, i) => (
            <Radar key={med} name={med.charAt(0).toUpperCase() + med.slice(1)} dataKey={med}
              stroke={RADAR_COLORS[i % RADAR_COLORS.length]}
              fill={RADAR_COLORS[i % RADAR_COLORS.length]} fillOpacity={0.08} strokeWidth={1.5} />
          ))}
          <Radar name="Combined Load" dataKey="Combined" stroke="#f43f5e"
            fill="#f43f5e" fillOpacity={0.15} strokeWidth={2.5} strokeDasharray="5 3" />
          <Legend wrapperStyle={{ fontSize: '0.75rem', color: '#94a3b8' }} />
          <Tooltip content={<CustomTooltip />} />
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
};

// ─── Main Component ─────────────────────────────────────────────────────────
export default function DoctorDashboard({ token, username, onLogout, addToast }) {
  const [tab, setTab] = useState('overview');

  // Patient lookup
  const [patientId, setPatientId] = useState('');
  const [patientData, setPatientData] = useState(null);
  const [patientHistory, setPatientHistory] = useState([]);
  const [loadingPatient, setLoadingPatient] = useState(false);
  const [patientError, setPatientError] = useState('');

  // Drug analysis
  const [drugName, setDrugName] = useState('');
  const [analysisResult, setAnalysisResult] = useState(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);

  // Add medication
  const [showAddMed, setShowAddMed] = useState(false);
  const [newMed, setNewMed] = useState({ drug_name: '', dosage: '', side_effects: '', remarks: '', visit_date: '', reason_for_switch: '' });
  const [efficiencyResult, setEfficiencyResult] = useState(null);
  const [scoringLoading, setScoringLoading] = useState(false);

  // Lab upload
  const [labLoading, setLabLoading] = useState(false);

  // Stats
  const [stats, setStats] = useState(null);

  const authHeaders = { 'Authorization': `Bearer ${token}` };

  useEffect(() => {
    fetch(`${API}/api/stats`, { headers: authHeaders })
      .then(r => r.json()).then(setStats).catch(() => {});
  }, []);

  const fetchPatient = async () => {
    if (!patientId.trim()) { setPatientError('Enter a Patient ID.'); return; }
    setLoadingPatient(true); setPatientError(''); setPatientData(null); setPatientHistory([]); setAnalysisResult(null);
    try {
      const [profileRes, histRes] = await Promise.all([
        fetch(`${API}/api/doctor/patient/${patientId}`, { headers: authHeaders }),
        fetch(`${API}/api/doctor/patient/${patientId}/history`, { headers: authHeaders }),
      ]);
      if (!profileRes.ok) { const d = await profileRes.json(); throw new Error(d.detail); }
      setPatientData(await profileRes.json());
      setPatientHistory(histRes.ok ? await histRes.json() : []);
      addToast(`Patient ${patientId} loaded`, 'success');
    } catch (e) { setPatientError(e.message || 'Patient not found.'); }
    finally { setLoadingPatient(false); }
  };

  const runAnalysis = async () => {
    if (!patientData || !drugName.trim()) { addToast('Load a patient and enter drug name', 'warning'); return; }
    setAnalysisLoading(true); setAnalysisResult(null);
    try {
      const res = await fetch(`${API}/api/doctor/analyze-drug`, {
        method: 'POST',
        headers: { ...authHeaders, 'Content-Type': 'application/json' },
        body: JSON.stringify({ patient_id: patientData.patient_id, drug_name: drugName })
      });
      const data = await res.json();
      setAnalysisResult(data);
      if (data.danger_level === 'DANGER') addToast('⚠️ DANGER flag on prescribed drug!', 'danger');
    } catch (e) { addToast('Analysis failed: ' + e.message, 'danger'); }
    finally { setAnalysisLoading(false); }
  };

  const addMedication = async () => {
    try {
      const res = await fetch(`${API}/api/doctor/patient/history`, {
        method: 'POST',
        headers: { ...authHeaders, 'Content-Type': 'application/json' },
        body: JSON.stringify({ 
          ...newMed, 
          patient_id: patientData.patient_id,
          efficiency_score: efficiencyResult?.score ?? null
        })
      });
      if (!res.ok) throw new Error('Failed');
      addToast('Medication record saved with AI-calculated efficiency', 'success');
      setShowAddMed(false);
      setNewMed({ drug_name: '', dosage: '', side_effects: '', remarks: '', visit_date: '', reason_for_switch: '' });
      setEfficiencyResult(null);
      
      // Refresh history
      const histRes = await fetch(`${API}/api/doctor/patient/${patientData.patient_id}/history`, { headers: authHeaders });
      setPatientHistory(histRes.ok ? await histRes.json() : []);
    } catch (e) { addToast('Error adding record', 'danger'); }
  };

  const previewEfficiency = async () => {
    if (!newMed.drug_name || !patientData) return;
    setScoringLoading(true);
    try {
      const res = await fetch(`${API}/api/doctor/score-efficiency`, {
        method: 'POST',
        headers: { ...authHeaders, 'Content-Type': 'application/json' },
        body: JSON.stringify({
          drug_name: newMed.drug_name,
          patient_id: patientData.patient_id,
          side_effects: newMed.side_effects,
          remarks: newMed.remarks,
          reason_for_switch: newMed.reason_for_switch
        })
      });
      const data = await res.json();
      setEfficiencyResult(data);
    } catch (e) { console.error("Scoring failed", e); }
    finally { setScoringLoading(false); }
  };

  // Auto-preview efficiency when relevant fields change
  useEffect(() => {
    const timer = setTimeout(() => {
      if (showAddMed && newMed.drug_name) previewEfficiency();
    }, 1000);
    return () => clearTimeout(timer);
  }, [newMed.drug_name, newMed.side_effects, newMed.remarks, newMed.reason_for_switch, showAddMed]);

  const handleLabUpload = async (e) => {
    if (!patientData) { addToast('Load a patient first', 'warning'); return; }
    const file = e.target.files[0]; if (!file) return;
    setLabLoading(true);
    const fd = new FormData(); fd.append('file', file);
    try {
      const res = await fetch(`${API}/api/doctor/lab-upload/${patientData.patient_id}`, {
        method: 'POST', headers: authHeaders, body: fd
      });
      const data = await res.json();
      addToast('Lab report processed & benchmarks updated', 'success');
      // Re-fetch patient
      const pr = await fetch(`${API}/api/doctor/patient/${patientData.patient_id}`, { headers: authHeaders });
      setPatientData(await pr.json());
    } catch (e) { addToast('Lab upload failed', 'danger'); }
    finally { setLabLoading(false); e.target.value = ''; }
  };

  // Graph data
  const chartData = patientHistory
    .filter(h => h.efficiency_score != null)
    .map(h => ({ name: h.drug_name, score: parseFloat(h.efficiency_score.toFixed(1)), date: h.visit_date }));

  // ── SIDEBAR TABS
  const navItems = [
    { id: 'overview', icon: '📊', label: 'Overview' },
    { id: 'patient',  icon: '🔍', label: 'Patient Lookup' },
    { id: 'prescribe', icon: '💊', label: 'Prescribe & Analyze' },
    { id: 'history',  icon: '📋', label: 'History & Graph' },
    { id: 'lab',      icon: '🧪', label: 'Lab Upload' },
  ];

  return (
    <div className="app-layout">
      {/* SIDEBAR */}
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div className="sidebar-logo-icon">🧬</div>
          <div>
            <span className="sidebar-logo-text">MedLensAI</span>
            <span className="sidebar-logo-sub">Doctor Portal</span>
          </div>
        </div>

        <span className="sidebar-section-label">Navigation</span>
        {navItems.map(n => (
          <button key={n.id} className={`nav-item ${tab === n.id ? 'active' : ''}`} onClick={() => setTab(n.id)}>
            <span className="nav-icon">{n.icon}</span> {n.label}
          </button>
        ))}

        <div className="sidebar-bottom">
          {patientData && (
            <div style={{ padding: '0.75rem', marginBottom: '0.75rem', background: 'rgba(56,189,248,0.08)', borderRadius: 10, border: '1px solid rgba(56,189,248,0.2)', fontSize: '0.8rem' }}>
              <div style={{ color: 'var(--text-secondary)', marginBottom: 2 }}>Active Patient</div>
              <div style={{ fontWeight: 700, color: 'var(--accent-primary)' }}>{patientData.name}</div>
              <div style={{ color: 'var(--text-dim)' }}>{patientData.patient_id}</div>
            </div>
          )}
          <div className="sidebar-user">
            <div className="user-avatar">{username[0]?.toUpperCase() || 'D'}</div>
            <div>
              <div className="user-name">{username}</div>
              <div className="user-role">🩺 Doctor</div>
            </div>
          </div>
          <button className="btn btn-ghost btn-block btn-sm" onClick={onLogout}>← Log Off</button>
        </div>
      </aside>

      {/* MAIN */}
      <main className="main-content">

        {/* ══════════ OVERVIEW ══════════ */}
        {tab === 'overview' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">Welcome, Dr. {username} 👋</div>
                <div className="page-header-sub">MedLensAI Clinical Intelligence Dashboard</div>
              </div>
              <span className="badge badge-success">🟢 System Online</span>
            </div>
            <div className="page-content">
              <div className="stats-row">
                {[
                  { icon: '📋', label: 'PGx Rules', value: stats?.total_pgx_rules ?? '—', sub: 'CPIC pharmacogenomics' },
                  { icon: '⚠️', label: 'DDI Rules', value: stats?.total_ddi_rules ?? '—', sub: 'Drug interaction pairs' },
                  { icon: '👤', label: 'Patients', value: stats?.total_patients ?? '—', sub: 'Registered in medlens_db' },
                  { icon: '💊', label: 'Medications', value: stats?.total_medications_tracked ?? '—', sub: 'History records' },
                ].map((s, i) => (
                  <div className="stat-card" key={i} style={{ animationDelay: `${i * 0.08}s` }}>
                    <span className="stat-icon">{s.icon}</span>
                    <span className="stat-label">{s.label}</span>
                    <span className="stat-value">{s.value}</span>
                    <span className="stat-sub">{s.sub}</span>
                  </div>
                ))}
              </div>

              <div className="two-col">
                <div className="glass-panel">
                  <h3 className="mb-2">Quick Actions</h3>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                    {[
                      { label: '🔍 Lookup Patient', action: () => setTab('patient') },
                      { label: '💊 Analyze Drug Safety', action: () => setTab('prescribe') },
                      { label: '📋 View Medication History', action: () => setTab('history') },
                      { label: '🧪 Upload Lab Report', action: () => setTab('lab') },
                    ].map((a, i) => (
                      <button key={i} className="btn btn-secondary btn-block" onClick={a.action} style={{ justifyContent: 'flex-start' }}>
                        {a.label}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="glass-panel">
                  <h3 className="mb-2">How It Works</h3>
                  <ol style={{ paddingLeft: '1.2rem', display: 'flex', flexDirection: 'column', gap: '0.6rem', fontSize: '0.87rem', color: 'var(--text-secondary)' }}>
                    <li>Search for a patient using their <strong style={{ color: 'var(--text-primary)' }}>Patient ID</strong></li>
                    <li>View their complete <strong style={{ color: 'var(--text-primary)' }}>medication history</strong> and efficiency graph</li>
                    <li>Enter a drug name to run <strong style={{ color: 'var(--text-primary)' }}>full AI analysis</strong> (DDI + PGx + long-term effects)</li>
                    <li>Review <strong style={{ color: 'var(--danger)' }}>danger flags</strong> and <strong style={{ color: 'var(--success)' }}>cost-optimized alternatives</strong></li>
                    <li>Upload patient lab PDFs to extract <strong style={{ color: 'var(--accent-primary)' }}>phenotype benchmarks</strong></li>
                  </ol>
                </div>
              </div>
            </div>
          </>
        )}

        {/* ══════════ PATIENT LOOKUP ══════════ */}
        {tab === 'patient' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">🔍 Patient Lookup</div>
                <div className="page-header-sub">Search medlens_db by Patient ID</div>
              </div>
            </div>
            <div className="page-content">
              <div className="glass-panel">
                <div className="section-title">Patient Search</div>
                <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'flex-end' }}>
                  <div className="input-group" style={{ flex: 1 }}>
                    <label className="input-label">Patient ID</label>
                    <input id="patient-id-search" placeholder="Enter Patient ID" value={patientId}
                      onChange={e => setPatientId(e.target.value)}
                      onKeyDown={e => e.key === 'Enter' && fetchPatient()} />
                  </div>
                  <button id="search-patient-btn" className="btn btn-primary" onClick={fetchPatient} disabled={loadingPatient}>
                    {loadingPatient ? <><span className="spinner spinner-sm" /> Searching...</> : '🔍 Search'}
                  </button>
                </div>
                {patientError && <div className="alert-card danger" style={{ marginTop: '1rem' }}><p>⚠️ {patientError}</p></div>}
              </div>

              {patientData && (
                <div className="glass-panel" style={{ animation: 'fadeUp 0.4s ease-out' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.5rem' }}>
                    <div>
                      <h2 style={{ marginBottom: 4 }}>{patientData.name}</h2>
                      <span className="badge badge-info" style={{ fontFamily: 'var(--text-mono)' }}>{patientData.patient_id}</span>
                      {' '}
                      <span className={`badge ${patientData.is_admitted ? 'badge-success' : 'badge-danger'}`}>
                        {patientData.is_admitted ? '● Admitted' : '○ Outpatient'}
                      </span>
                    </div>
                    <div style={{ display: 'flex', gap: '0.5rem' }}>
                      <button className="btn btn-secondary btn-sm" onClick={() => setTab('prescribe')}>💊 Prescribe Drug</button>
                      <button className="btn btn-secondary btn-sm" onClick={() => setTab('history')}>📋 View History</button>
                    </div>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem', marginBottom: '1.5rem' }}>
                    {[
                      { label: 'Blood Type', value: patientData.blood_type, icon: '🩸' },
                      { label: 'Allergies', value: patientData.allergies?.join(', ') || 'None', icon: '⚠️' },
                      { label: 'Clinic', value: patientData.clinic_id, icon: '🏥' },
                    ].map((info, i) => (
                      <div key={i} style={{ background: 'rgba(6,11,24,0.5)', borderRadius: 10, padding: '0.9rem 1rem', border: '1px solid var(--glass-border)' }}>
                        <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.06em' }}>{info.icon} {info.label}</div>
                        <div style={{ fontWeight: 600, fontSize: '0.92rem' }}>{info.value || '—'}</div>
                      </div>
                    ))}
                  </div>

                  {patientData.phenotypes?.length > 0 && (
                    <>
                      <div className="section-title">Pharmacogenomic Profile</div>
                      <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
                        {patientData.phenotypes.map((p, i) => (
                          <div key={i} style={{ background: 'rgba(167,139,250,0.08)', border: '1px solid rgba(167,139,250,0.25)', borderRadius: 8, padding: '0.5rem 0.85rem' }}>
                            <span style={{ fontSize: '0.72rem', color: 'var(--accent-purple)' }}>{p.gene}</span>
                            <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>{p.status}</div>
                          </div>
                        ))}
                      </div>
                    </>
                  )}

                  {patientData.additional_info && (
                    <div style={{ marginTop: '1rem', padding: '0.75rem 1rem', background: 'rgba(6,11,24,0.4)', borderRadius: 8, border: '1px solid var(--glass-border)', fontSize: '0.85rem', color: 'var(--text-secondary)' }}>
                      📝 {patientData.additional_info}
                    </div>
                  )}
                </div>
              )}
            </div>
          </>
        )}

        {/* ══════════ PRESCRIBE & ANALYZE ══════════ */}
        {tab === 'prescribe' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">💊 Drug Prescription Analysis</div>
                <div className="page-header-sub">AI-powered DDI + PGx + Long-term effects analysis</div>
              </div>
              {patientData && <span className="badge badge-info">Patient: {patientData.patient_id}</span>}
            </div>
            <div className="page-content">
              {!patientData && (
                <div className="alert-card info">
                  <p>⚠️ <strong>No patient loaded.</strong> Go to Patient Lookup first to load a patient, then return here for drug analysis.</p>
                  <button className="btn btn-secondary btn-sm mt-1" onClick={() => setTab('patient')}>→ Go to Patient Lookup</button>
                </div>
              )}

              <div className="glass-panel">
                <div className="section-title">Drug Checker</div>
                <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
                  <div className="input-group" style={{ flex: '0 0 260px' }}>
                    <label className="input-label">Drug to Prescribe</label>
                    <input id="drug-name-input" placeholder="Enter drug name" value={drugName}
                      onChange={e => setDrugName(e.target.value)}
                      onKeyDown={e => e.key === 'Enter' && runAnalysis()} />
                  </div>
                  <button id="analyze-drug-btn" className="btn btn-primary" onClick={runAnalysis} disabled={analysisLoading || !patientData}>
                    {analysisLoading ? <><span className="spinner spinner-sm" /> Analyzing...</> : '⚡ Run Full Analysis'}
                  </button>
                </div>
              </div>

              {/* Drug-Phenotype Chart — shows immediately when drug name entered + patient loaded */}
              {patientData && drugName && (
                <div className="glass-panel" style={{ animation: 'fadeUp 0.4s ease-out' }}>
                  <DrugPhenotypeChart drugName={drugName} phenotypes={patientData.phenotypes} />
                </div>
              )}

              {/* Body Impact Radar — shows when we have history */}
              {patientData && drugName && patientHistory.length > 0 && (
                <div className="glass-panel" style={{ animation: 'fadeUp 0.5s ease-out' }}>
                  <BodyImpactChart prescribedDrug={drugName} history={patientHistory} />
                </div>
              )}

              {analysisResult && (
                <div className="glass-panel analysis-panel" style={{ animation: 'slideInRight 0.4s ease-out' }}>
                  <div className="analysis-header">
                    <div>
                      <h2 style={{ marginBottom: 4 }}>{analysisResult.drug_name}</h2>
                      <div className="text-muted text-sm">Patient: <span className="text-mono">{analysisResult.patient_id}</span></div>
                    </div>
                    <div className={`danger-flag ${analysisResult.danger_level}`}>
                      {analysisResult.danger_level === 'DANGER' && '🚨'}
                      {analysisResult.danger_level === 'CAUTION' && '⚠️'}
                      {analysisResult.danger_level === 'SAFE' && '✅'}
                      {' '}<DangerBadge level={analysisResult.danger_level} />
                    </div>
                  </div>

                  {analysisResult.ai_analysis?.danger_reason && (
                    <div className={`alert-card ${analysisResult.danger_level === 'DANGER' ? 'danger' : analysisResult.danger_level === 'CAUTION' ? 'warning' : 'success'}`}>
                      <strong>{analysisResult.ai_analysis.danger_reason}</strong>
                    </div>
                  )}

                  <div className="two-col" style={{ marginTop: '1rem' }}>
                    <div className="analysis-section">
                      <div className="analysis-section-title">🧬 Drug–Phenotype Interaction</div>
                      <p>{analysisResult.ai_analysis?.drug_phenotype_interaction || analysisResult.pgx_flag || 'No PGx contraindications found.'}</p>
                    </div>
                    <div className="analysis-section">
                      <div className="analysis-section-title">⚡ Drug–Drug Interactions</div>
                      {analysisResult.ddi_conflicts?.length > 0 ? (
                        analysisResult.ddi_conflicts.map((d, i) => (
                          <div key={i} style={{ marginBottom: '0.5rem' }}>
                            <span className={`badge ${d.severity === 'High' ? 'badge-danger' : 'badge-warning'}`}>{d.severity}</span>
                            {' '}<strong>{d.drug}</strong>
                            <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: 2 }}>{d.effect}</p>
                          </div>
                        ))
                      ) : <p>{analysisResult.ai_analysis?.drug_drug_interaction || 'No DDI conflicts found.'}</p>}
                    </div>
                    <div className="analysis-section">
                      <div className="analysis-section-title">⏳ Long-term Effects</div>
                      <p>{analysisResult.ai_analysis?.long_term_effects || 'Consult clinical pharmacist for monitoring plan.'}</p>
                    </div>
                    <div className="analysis-section">
                      <div className="analysis-section-title">⚙️ Other Complications</div>
                      <p>{analysisResult.ai_analysis?.other_complications || 'Standard monitoring protocol applies.'}</p>
                    </div>
                  </div>

                  {analysisResult.ai_analysis?.clinical_summary && (
                    <div className="analysis-section" style={{ marginTop: '0.5rem', background: 'rgba(56,189,248,0.05)', borderColor: 'rgba(56,189,248,0.2)' }}>
                      <div className="analysis-section-title">🏥 Clinical Summary (ER-Ready Brief)</div>
                      <p style={{ fontStyle: 'italic' }}>{analysisResult.ai_analysis.clinical_summary}</p>
                    </div>
                  )}

                  {analysisResult.alternatives?.length > 0 && (
                    <div style={{ marginTop: '1rem' }}>
                      <div className="section-title">💡 Cost-Optimized Alternatives</div>
                      <div className="alt-drugs-grid">
                        {analysisResult.alternatives.map((a, i) => (
                          <div key={i} className="alt-drug-card">
                            <div className="alt-drug-name">{a.name}</div>
                            <div className="alt-drug-bypass">{a.bypass}</div>
                            <div className="alt-drug-cost">
                              {a.cost} {a.generic_available && <span style={{ fontSize: '0.72rem', color: 'var(--text-dim)' }}>· Generic ✓</span>}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </>
        )}

        {/* ══════════ HISTORY & GRAPH ══════════ */}
        {tab === 'history' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">📋 Medication History</div>
                <div className="page-header-sub">Tabular history + treatment efficiency analytics</div>
              </div>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                {patientData && (
                  <button className="btn btn-primary btn-sm" onClick={() => setShowAddMed(true)}>+ Add Medication</button>
                )}
              </div>
            </div>
            <div className="page-content">
              {!patientData ? (
                <div className="alert-card info">
                  <p>⚠️ No patient loaded. Go to Patient Lookup first.</p>
                  <button className="btn btn-secondary btn-sm mt-1" onClick={() => setTab('patient')}>→ Patient Lookup</button>
                </div>
              ) : (
                <>
                  {/* Efficiency Chart */}
                  {chartData.length > 0 && (
                    <div className="glass-panel">
                      <h3 className="mb-2">📈 Medication Efficiency Trend — {patientData.name}</h3>
                      <p className="text-sm text-muted mb-2">Treatment effectiveness score (0–100) across visits. Higher = better patient outcome.</p>
                      <ResponsiveContainer width="100%" height={260}>
                        <LineChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 30 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" />
                          <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 11 }} angle={-20} textAnchor="end" />
                          <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} unit="%" />
                          <Tooltip content={<CustomTooltip />} />
                          <ReferenceLine y={80} stroke="rgba(16,185,129,0.4)" strokeDasharray="4 4" label={{ value: 'Target 80%', fill: '#10b981', fontSize: 10 }} />
                          <ReferenceLine y={50} stroke="rgba(245,158,11,0.3)" strokeDasharray="4 4" />
                          <Line
                            type="monotone" dataKey="score" name="Efficiency"
                            stroke="var(--accent-primary)" strokeWidth={2.5}
                            dot={{ fill: 'var(--accent-primary)', r: 5, strokeWidth: 2, stroke: '#060b18' }}
                            activeDot={{ r: 7 }}
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  )}

                  {/* Data Table */}
                  <div className="glass-panel">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
                      <h3>Medication Records</h3>
                      <span className="badge badge-info">{patientHistory.length} records</span>
                    </div>
                    {patientHistory.length === 0 ? (
                      <div className="empty-state">
                        <div className="empty-state-icon">💊</div>
                        <p>No medication history found for this patient.</p>
                        <button className="btn btn-primary btn-sm" onClick={() => setShowAddMed(true)}>+ Add First Record</button>
                      </div>
                    ) : (
                      <div className="table-wrapper">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Drug</th>
                              <th>Dosage</th>
                              <th>Visit Date</th>
                              <th>Side Effects</th>
                              <th>Efficiency</th>
                              <th>Remarks</th>
                              <th>Switch Reason</th>
                            </tr>
                          </thead>
                          <tbody>
                            {patientHistory.map((h, i) => (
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
                                      <span className="eff-label" style={{ color: effColor(h.efficiency_score) }}>
                                        {h.efficiency_score}%
                                      </span>
                                    </div>
                                  ) : <span className="text-dim">—</span>}
                                </td>
                                <td><span className="text-sm text-muted">{h.remarks || '—'}</span></td>
                                <td>
                                  {h.reason_for_switch
                                    ? <span className="badge badge-warning" style={{ fontSize: '0.68rem' }}>{h.reason_for_switch}</span>
                                    : <span className="text-dim">—</span>}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>

                  {/* Timeline */}
                  <div className="glass-panel">
                    <h3 className="mb-2">🕐 Medication Timeline</h3>
                    <div className="timeline">
                      {[...patientHistory].reverse().map((h, i) => (
                        <div className="timeline-item" key={h.id} style={{ animationDelay: `${i * 0.05}s` }}>
                          <div className="timeline-dot" style={{ background: effColor(h.efficiency_score) }} />
                          <div className="timeline-card">
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                              <div>
                                <span className="timeline-date">{h.visit_date || h.date_recorded}</span>
                                <div className="timeline-drug">{h.drug_name} {h.dosage && <span style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontWeight: 400 }}>— {h.dosage}</span>}</div>
                              </div>
                              {h.efficiency_score != null && (
                                <span className="badge" style={{
                                  background: 'rgba(6,11,24,0.6)', border: `1px solid ${effColor(h.efficiency_score)}`,
                                  color: effColor(h.efficiency_score), fontFamily: 'var(--text-mono)'
                                }}>
                                  {h.efficiency_score}% eff.
                                </span>
                              )}
                            </div>
                            {h.side_effects && <div className="timeline-meta">⚠️ Side effects: {h.side_effects}</div>}
                            {h.remarks && <div className="timeline-meta" style={{ marginTop: 4, fontStyle: 'italic' }}>💬 "{h.remarks}"</div>}
                            {h.reason_for_switch && (
                              <div style={{ marginTop: 6 }}>
                                <span className="badge badge-warning" style={{ fontSize: '0.7rem' }}>↩ {h.reason_for_switch}</span>
                              </div>
                            )}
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

        {/* ══════════ LAB UPLOAD ══════════ */}
        {tab === 'lab' && (
          <>
            <div className="page-header">
              <div>
                <div className="page-header-title">🧪 Lab Report Upload</div>
                <div className="page-header-sub">AI extracts phenotype benchmarks from uploaded PDFs</div>
              </div>
              {patientData && <span className="badge badge-info">Patient: {patientData.patient_id}</span>}
            </div>
            <div className="page-content">
              {!patientData ? (
                <div className="alert-card info">
                  <p>⚠️ Load a patient first from Patient Lookup.</p>
                  <button className="btn btn-secondary btn-sm mt-1" onClick={() => setTab('patient')}>→ Patient Lookup</button>
                </div>
              ) : (
                <div className="two-col">
                  <div className="glass-panel">
                    <h3 className="mb-2">Upload Lab Report</h3>
                    <p className="text-sm text-muted mb-2">
                      Upload a PDF or DOCX lab report. Gemini AI will extract blood type, phenotypes, biomarkers, and update the patient's genomic profile automatically.
                    </p>
                    <label style={{
                      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                      border: '2px dashed var(--glass-border)', borderRadius: 12, padding: '2.5rem 1rem',
                      cursor: 'pointer', transition: 'border-color 0.2s', textAlign: 'center'
                    }}
                    onDragOver={e => e.preventDefault()}
                    >
                      {labLoading ? (
                        <><div className="spinner" /><p className="text-sm text-muted mt-2">Processing with Gemini AI...</p></>
                      ) : (
                        <>
                          <span style={{ fontSize: '3rem' }}>📋</span>
                          <p style={{ fontWeight: 600, marginTop: '0.75rem' }}>Click to upload lab report</p>
                          <p className="text-sm text-muted mt-1">PDF, DOCX, or TXT · Max 10MB</p>
                          <input type="file" onChange={handleLabUpload} style={{ display: 'none' }} accept=".pdf,.docx,.txt" />
                        </>
                      )}
                    </label>
                  </div>
                  <div className="glass-panel">
                    <h3 className="mb-2">Current Benchmarks — {patientData.name}</h3>
                    {patientData.phenotype_benchmark && Object.keys(patientData.phenotype_benchmark).length > 0 ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                        {Object.entries(patientData.phenotype_benchmark).map(([k, v]) => (
                          <div key={k} style={{ display: 'flex', justifyContent: 'space-between', padding: '0.5rem 0.75rem', background: 'rgba(6,11,24,0.4)', borderRadius: 8 }}>
                            <span className="text-sm text-muted" style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
                            <span className="text-sm text-mono">{v}</span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="empty-state">
                        <div className="empty-state-icon">🧬</div>
                        <p>No lab benchmarks found. Upload a report to extract data.</p>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </>
        )}
      </main>

      {/* ADD MEDICATION MODAL */}
      {showAddMed && (
        <div className="modal-overlay" onClick={e => e.target === e.currentTarget && setShowAddMed(false)}>
          <div className="modal-box">
            <div className="modal-header">
              <h3>Add Medication Record — {patientData?.name}</h3>
              <button className="modal-close" onClick={() => setShowAddMed(false)}>✕</button>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
              {[
                { label: 'Drug Name *', key: 'drug_name', placeholder: 'e.g. Ticagrelor' },
                { label: 'Dosage', key: 'dosage', placeholder: 'e.g. 90mg twice daily' },
                { label: 'Visit Date', key: 'visit_date', placeholder: 'YYYY-MM-DD' },
                { label: 'Side Effects', key: 'side_effects', placeholder: 'None / describe effects' },
                { label: 'Reason for Switch', key: 'reason_for_switch', placeholder: 'Why changed to this drug?' },
              ].map(f => (
                <div key={f.key} className="input-group">
                  <label className="input-label">{f.label}</label>
                  <input placeholder={f.placeholder} value={newMed[f.key]} onChange={e => setNewMed(p => ({ ...p, [f.key]: e.target.value }))} />
                </div>
              ))}
            </div>

            <div className="input-group mt-2">
              <label className="input-label">Remarks (Encrypted)</label>
              <textarea placeholder="Clinical observations, patient response, notes..." value={newMed.remarks} onChange={e => setNewMed(p => ({ ...p, remarks: e.target.value }))} />
            </div>

            {/* AI Efficiency Breakdown */}
            {newMed.drug_name && (
              <div className="glass-panel" style={{ marginTop: '1rem', border: '1px solid rgba(56,189,248,0.2)', background: 'rgba(56,189,248,0.03)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.8rem' }}>
                  <h4 style={{ color: 'var(--accent-primary)' }}>🤖 AI Efficiency Analysis</h4>
                  {scoringLoading ? <span className="spinner spinner-xs" /> : (
                    <span className="badge" style={{ 
                      background: effColor(efficiencyResult?.score), 
                      color: '#fff', 
                      fontSize: '1rem',
                      padding: '0.4rem 0.8rem'
                    }}>
                      {efficiencyResult?.score ? `${efficiencyResult.score}%` : '--%'}
                    </span>
                  )}
                </div>
                
                {efficiencyResult ? (
                  <div style={{ fontSize: '0.82rem' }}>
                    <p style={{ color: 'var(--text-primary)', marginBottom: '0.6rem', fontStyle: 'italic' }}>
                      "{efficiencyResult.rationale}"
                    </p>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '0.5rem' }}>
                      {Object.entries(efficiencyResult.breakdown || {}).map(([key, val]) => (
                        <div key={key} style={{ background: 'rgba(0,0,0,0.2)', padding: '0.4rem', borderRadius: 4, textAlign: 'center' }}>
                          <div style={{ color: 'var(--text-dim)', fontSize: '0.65rem', textTransform: 'uppercase' }}>{key.replace(/_/g, ' ')}</div>
                          <div style={{ color: val < 0 ? 'var(--danger)' : val > 0 ? 'var(--success)' : 'var(--text-dim)' }}>
                            {val > 0 ? `+${val}` : val}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <p className="text-sm text-dim">Fill in drug name and remarks to calculate efficacy...</p>
                )}
              </div>
            )}

            <div style={{ display: 'flex', gap: '0.75rem', marginTop: '1.5rem' }}>
              <button className="btn btn-primary" onClick={addMedication} disabled={!newMed.drug_name || scoringLoading}>💾 Save Record</button>
              <button className="btn btn-ghost" onClick={() => { setShowAddMed(false); setEfficiencyResult(null); }}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
