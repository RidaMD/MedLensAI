from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, File, UploadFile, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import timedelta, datetime
from typing import Optional
from apscheduler.schedulers.background import BackgroundScheduler
from database import engine, get_db
from privacy import (
    encrypt_field, decrypt_field, encrypt_json_field, decrypt_json_field,
    encrypt_qr_payload, decrypt_qr_payload, redact_pii_from_image
)

# --- EMERGENCY & AUDIT SESSION STATES ---
is_emergency_mode = False

def log_clinical_access(db: Session, doctor_id: str, patient_id: str, action: str, resource: str):
    """Immutable HIPAA Audit Logging."""
    import models
    new_log = models.AuditLog(
        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        doctor_id=doctor_id,
        patient_id=patient_id,
        action=action,
        resource_accessed=resource
    )
    db.add(new_log)
    db.commit()

from models import Patient, Phenotype, Rule, DoctorAuth, Base, PastMedication, DDIRule, AlternativeDrug
from auth import verify_password, get_password_hash, create_access_token, get_current_user, get_current_doctor, ACCESS_TOKEN_EXPIRE_MINUTES
import scraper
import langchain_helper
from scraper import sync_cpic_rules
import vision

# =========================================================================
# LIFESPAN: Ensures DB tables always exist and scheduler boots cleanly
# =========================================================================
@asynccontextmanager
async def lifespan(application: FastAPI):
    print("[BOOT] MedLensAI Clinical Schema Initializing...")
    Base.metadata.create_all(bind=engine)

    scheduler = BackgroundScheduler()
    scheduler.add_job(sync_cpic_rules, 'interval', hours=24)
    scheduler.start()
    print("[SYSTEM] 24-Hour Clinical Pulse is ACTIVE.")
    
    yield
    scheduler.shutdown()

app = FastAPI(title="MedLensAI Clinical Intelligence", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =========================================================================
# AUTH & REGISTRATION
# =========================================================================

class RegisterPatientRequest(BaseModel):
    username: str
    email: str
    password: str
    name: str = "Anonymous Patient"
    blood_type: str = "Unknown"
    allergies: str = "None"
    cyp2c19_status: str = "Normal Metabolizer"

@app.post("/api/register")
def register_patient(request: RegisterPatientRequest, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.patient_id == request.username).first()
    if patient:
        raise HTTPException(status_code=400, detail="Patient ID already active.")
    
    new_patient = Patient(
        patient_id=request.username,
        email=request.email,
        hashed_password=get_password_hash(request.password),
        name=encrypt_field(request.name),
        blood_type=encrypt_field(request.blood_type),
        allergies=[encrypt_field(request.allergies)] if request.allergies != "None" else []
    )
    db.add(new_patient)
    db.commit()

    if request.cyp2c19_status and request.cyp2c19_status != "Normal Metabolizer":
        db.add(Phenotype(patient_id=request.username, gene="CYP2C19", metabolizer_status=request.cyp2c19_status))
        db.commit()

    return {"message": "Patient registered and data encrypted successfully."}

@app.post("/api/token")
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # Check doctor silo first
    doctor = db.query(DoctorAuth).filter(DoctorAuth.username == form_data.username).first()
    if doctor and verify_password(form_data.password, doctor.hashed_password):
        token = create_access_token({"sub": doctor.username, "role": "doctor"}, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
        return {"access_token": token, "token_type": "bearer"}
        
    # Fallback: patient email login
    patient = db.query(Patient).filter(Patient.email == form_data.username).first()
    if patient and verify_password(form_data.password, patient.hashed_password):
        token = create_access_token({"sub": patient.patient_id, "role": "patient"}, timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
        return {"access_token": token, "token_type": "bearer"}
        
    raise HTTPException(status_code=400, detail="Credentials invalid or revoked.")

# =========================================================================
# DOCTOR — PATIENT LOOKUP & DATA ACCESS
# =========================================================================

@app.get("/api/doctor/patient/{patient_id}")
def doctor_get_patient(
    patient_id: str, 
    db: Session = Depends(get_db), 
    current_doctor: DoctorAuth = Depends(get_current_doctor)
):
    """Doctor fetches full patient profile from medlens_db by patient ID."""
    log_clinical_access(db, current_doctor.username, patient_id, "VIEW_PROFILE", "patient_demographics")
    
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail=f"Patient '{patient_id}' not found in medlens_db.")
    
    phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == patient_id).all()
    
    # Decrypt sensitive fields before returning
    return {
        "patient_id": patient.patient_id,
        "name": decrypt_field(patient.name),
        "blood_type": decrypt_field(patient.blood_type) if patient.blood_type else "Unknown",
        "allergies": [decrypt_field(a) for a in patient.allergies] if patient.allergies else [],
        "restrictions": patient.restrictions or [],
        "additional_info": patient.additional_info or "",
        "clinic_id": patient.clinic_id,
        "is_admitted": patient.is_admitted,
        "phenotypes": [{"gene": p.gene, "status": p.metabolizer_status} for p in phenotypes],
        "phenotype_benchmark": decrypt_json_field(patient.phenotype_benchmark) if patient.phenotype_benchmark else {}
    }

@app.get("/api/doctor/patient/{patient_id}/history")
def doctor_get_patient_history(
    patient_id: str,
    db: Session = Depends(get_db),
    current_doctor: DoctorAuth = Depends(get_current_doctor)
):
    """Doctor fetches full medication history with efficiency scores for graph analytics."""
    log_clinical_access(db, current_doctor.username, patient_id, "VIEW_HISTORY", "medication_history")
    
    history = db.query(PastMedication).filter(
        PastMedication.patient_id == patient_id
    ).order_by(PastMedication.id.asc()).all()
    
    return [{
        "id": h.id,
        "drug_name": h.drug_name,
        "side_effects": h.side_effects or "",
        "date_recorded": h.date_recorded or "",
        "visit_date": h.visit_date or h.date_recorded or "",
        "reason_for_switch": h.reason_for_switch or "",
        "remarks": decrypt_field(h.remarks) if h.remarks else "",
        "efficiency_score": h.efficiency_score,
        "dosage": h.dosage or ""
    } for h in history]

class AddMedHistoryRequest(BaseModel):
    patient_id: str
    drug_name: str
    side_effects: Optional[str] = ""
    visit_date: Optional[str] = ""
    remarks: Optional[str] = ""
    efficiency_score: Optional[float] = None
    dosage: Optional[str] = ""
    reason_for_switch: Optional[str] = ""

@app.post("/api/doctor/patient/history")
def doctor_add_medication_history(
    req: AddMedHistoryRequest,
    db: Session = Depends(get_db),
    current_doctor: DoctorAuth = Depends(get_current_doctor)
):
    """Doctor adds a medication record to patient history.
    Efficiency score is AUTO-CALCULATED from clinical signals if not supplied.
    """
    log_clinical_access(db, current_doctor.username, req.patient_id, "ADD_MEDICATION", req.drug_name)

    patient = db.query(Patient).filter(Patient.patient_id == req.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")

    # ── Auto-calculate efficiency when doctor doesn't supply a score ──
    score_result = None
    final_score = req.efficiency_score
    if final_score is None:
        # Collect patient phenotype for PGx signal
        phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == req.patient_id).all()
        pgx_flag = phenotypes[0].metabolizer_status if phenotypes else None

        # Collect DDI conflicts against new drug
        existing_meds = db.query(PastMedication).filter(
            PastMedication.patient_id == req.patient_id
        ).all()
        ddi_conflicts = []
        for med in existing_meds:
            interaction = db.query(DDIRule).filter(
                ((DDIRule.drug_a == med.drug_name.lower()) & (DDIRule.drug_b == req.drug_name.lower())) |
                ((DDIRule.drug_b == med.drug_name.lower()) & (DDIRule.drug_a == req.drug_name.lower()))
            ).first()
            if interaction:
                ddi_conflicts.append({
                    'drug': med.drug_name,
                    'severity': interaction.severity,
                    'effect': interaction.clinical_effect or ''
                })

        score_result = langchain_helper.calculate_efficiency_score(
            drug_name=req.drug_name,
            side_effects=req.side_effects or '',
            remarks=req.remarks or '',
            reason_for_switch=req.reason_for_switch or '',
            pgx_flag=pgx_flag,
            ddi_conflicts=ddi_conflicts
        )
        final_score = score_result['score']

    med = PastMedication(
        patient_id=req.patient_id,
        drug_name=req.drug_name,
        side_effects=req.side_effects,
        date_recorded=req.visit_date or datetime.now().strftime("%Y-%m-%d"),
        visit_date=req.visit_date or datetime.now().strftime("%Y-%m-%d"),
        remarks=encrypt_field(req.remarks) if req.remarks else None,
        efficiency_score=final_score,
        dosage=req.dosage,
        reason_for_switch=req.reason_for_switch
    )
    db.add(med)
    db.commit()

    response = {"status": "success", "id": med.id, "efficiency_score": final_score}
    if score_result:
        response["score_breakdown"] = score_result["breakdown"]
        response["score_rationale"] = score_result["rationale"]
        response["score_method"]    = score_result["method"]
    return response


# ── Standalone efficiency scorer (for UI preview before saving) ────────────
class ScoreRequest(BaseModel):
    drug_name: str
    patient_id: str
    side_effects: Optional[str] = ""
    remarks: Optional[str] = ""
    reason_for_switch: Optional[str] = ""

@app.post("/api/doctor/score-efficiency")
def score_efficiency(
    req: ScoreRequest,
    db: Session = Depends(get_db),
    current_doctor: DoctorAuth = Depends(get_current_doctor)
):
    """
    Real-time efficiency score preview.
    Call this as the doctor fills in the medication form — before saving.
    Returns score + full breakdown so the doctor understands the logic.
    """
    phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == req.patient_id).all()
    pgx_flag = phenotypes[0].metabolizer_status if phenotypes else None

    existing_meds = db.query(PastMedication).filter(
        PastMedication.patient_id == req.patient_id
    ).all()
    ddi_conflicts = []
    for med in existing_meds:
        interaction = db.query(DDIRule).filter(
            ((DDIRule.drug_a == med.drug_name.lower()) & (DDIRule.drug_b == req.drug_name.lower())) |
            ((DDIRule.drug_b == med.drug_name.lower()) & (DDIRule.drug_a == req.drug_name.lower()))
        ).first()
        if interaction:
            ddi_conflicts.append({
                'drug': med.drug_name,
                'severity': interaction.severity,
                'effect': interaction.clinical_effect or ''
            })

    result = langchain_helper.calculate_efficiency_score(
        drug_name=req.drug_name,
        side_effects=req.side_effects or '',
        remarks=req.remarks or '',
        reason_for_switch=req.reason_for_switch or '',
        pgx_flag=pgx_flag,
        ddi_conflicts=ddi_conflicts
    )
    return {
        **result,
        "pgx_flag": pgx_flag,
        "ddi_conflicts_found": len(ddi_conflicts)
    }


@app.post("/api/doctor/patient/{patient_id}/rescore")
def rescore_patient_history(
    patient_id: str,
    db: Session = Depends(get_db),
    current_doctor: DoctorAuth = Depends(get_current_doctor)
):
    """
    Re-calculates efficiency scores for ALL past medications of a patient.
    Useful after new PGx data is loaded from a lab report.
    """
    log_clinical_access(db, current_doctor.username, patient_id, "RESCORE_HISTORY", "all_medications")

    phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == patient_id).all()
    pgx_flag = phenotypes[0].metabolizer_status if phenotypes else None

    history = db.query(PastMedication).filter(
        PastMedication.patient_id == patient_id
    ).all()

    updated = []
    for med in history:
        # Build DDI context: conflicts with other drugs in history (excluding self)
        ddi_conflicts = []
        for other in history:
            if other.id == med.id:
                continue
            interaction = db.query(DDIRule).filter(
                ((DDIRule.drug_a == other.drug_name.lower()) & (DDIRule.drug_b == med.drug_name.lower())) |
                ((DDIRule.drug_b == other.drug_name.lower()) & (DDIRule.drug_a == med.drug_name.lower()))
            ).first()
            if interaction:
                ddi_conflicts.append({
                    'drug': other.drug_name,
                    'severity': interaction.severity,
                    'effect': interaction.clinical_effect or ''
                })

        remarks_plain = decrypt_field(med.remarks) if med.remarks else ''
        result = langchain_helper.calculate_efficiency_score(
            drug_name=med.drug_name,
            side_effects=med.side_effects or '',
            remarks=remarks_plain,
            reason_for_switch=med.reason_for_switch or '',
            pgx_flag=pgx_flag,
            ddi_conflicts=ddi_conflicts
        )
        med.efficiency_score = result['score']
        updated.append({"drug": med.drug_name, "new_score": result['score'], "rationale": result['rationale']})

    db.commit()
    return {"status": "rescored", "patient_id": patient_id, "records_updated": len(updated), "details": updated}

# =========================================================================
# DOCTOR — FULL AI DRUG ANALYSIS ENGINE
# =========================================================================

class DrugAnalysisRequest(BaseModel):
    patient_id: str
    drug_name: str

@app.post("/api/doctor/analyze-drug")
def analyze_drug(
    req: DrugAnalysisRequest,
    db: Session = Depends(get_db),
    current_doctor: DoctorAuth = Depends(get_current_doctor)
):
    """
    Comprehensive drug prescription analysis:
    DDI + PGx + Long effects + Danger flag + Cost-optimized alternatives.
    """
    log_clinical_access(db, current_doctor.username, req.patient_id, "DRUG_ANALYSIS", req.drug_name)
    
    # 1. Fetch patient phenotypes
    phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == req.patient_id).all()
    phenotype_list = [{"gene": p.gene, "status": p.metabolizer_status} for p in phenotypes]

    # 2. PGx Genetic Check
    pgx_flag = None
    pgx_severity = "SAFE"
    for pheno in phenotypes:
        rule = db.query(Rule).filter(
            Rule.gene == pheno.gene,
            Rule.drug_name == req.drug_name.lower(),
            Rule.phenotype_target == pheno.metabolizer_status
        ).first()
        if rule:
            pgx_flag = rule.implication
            pgx_severity = rule.severity
            break

    # 3. DDI Check against current medications
    history = db.query(PastMedication).filter(PastMedication.patient_id == req.patient_id).all()
    ddi_conflicts = []
    for med in history:
        interaction = db.query(DDIRule).filter(
            ((DDIRule.drug_a == med.drug_name.lower()) & (DDIRule.drug_b == req.drug_name.lower())) |
            ((DDIRule.drug_b == med.drug_name.lower()) & (DDIRule.drug_a == req.drug_name.lower()))
        ).first()
        if interaction:
            ddi_conflicts.append({
                "drug": med.drug_name,
                "severity": interaction.severity,
                "effect": interaction.clinical_effect or "Interaction detected",
                "mechanism": interaction.mechanism or "",
                "recommendation": interaction.recommendation or ""
            })

    # 4. Fetch alternatives with cost info
    alternatives_db = db.query(AlternativeDrug).filter(
        AlternativeDrug.original_drug == req.drug_name.lower()
    ).all()
    alternatives = [{
        "name": a.safe_alternative,
        "cost": a.cost_indicator,
        "bypass": a.metabolic_bypass or "Standard pathway",
        "generic_available": a.generic_available
    } for a in alternatives_db]

    # 5. Run AI analysis
    med_history_list = [{"drug_name": m.drug_name, "efficiency_score": m.efficiency_score} for m in history]
    ai_analysis = langchain_helper.analyze_complete_drug_profile(
        drug_name=req.drug_name,
        patient_id=req.patient_id,
        pgx_flag=pgx_flag,
        ddi_conflicts=ddi_conflicts,
        phenotypes=phenotype_list,
        medication_history=med_history_list,
        alternatives=alternatives,
        db=db
    )

    return {
        "drug_name": req.drug_name,
        "patient_id": req.patient_id,
        "pgx_flag": pgx_flag,
        "pgx_severity": pgx_severity,
        "ddi_conflicts": ddi_conflicts,
        "alternatives": alternatives,
        "ai_analysis": ai_analysis,
        "danger_level": ai_analysis.get("danger_level", "SAFE")
    }

# =========================================================================
# DOCTOR — LAB REPORT UPLOAD FOR SPECIFIC PATIENT
# =========================================================================

@app.post("/api/doctor/lab-upload/{patient_id}")
async def doctor_lab_upload(
    patient_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_doctor: DoctorAuth = Depends(get_current_doctor)
):
    """Doctor uploads lab report PDF for a specific patient. AI extracts phenotype benchmarks."""
    log_clinical_access(db, current_doctor.username, patient_id, "LAB_UPLOAD", file.filename)
    
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    
    try:
        file_bytes = await file.read()
        filename = file.filename.lower()
        raw_text = ""
        import io
        
        if filename.endswith(".pdf"):
            import PyPDF2
            pdf = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            for page in pdf.pages:
                raw_text += page.extract_text() + "\n"
        elif filename.endswith(".docx"):
            import docx
            doc = docx.Document(io.BytesIO(file_bytes))
            for para in doc.paragraphs:
                raw_text += para.text + "\n"
        else:
            raw_text = file_bytes.decode('utf-8', errors='ignore')

        benchmark_json = vision.parse_lab_document(raw_text[:8000])
        
        # Encrypt and store benchmarks
        patient.phenotype_benchmark = encrypt_json_field(benchmark_json)
        
        # Update phenotype if found
        if benchmark_json.get("cyp2c19_status"):
            pheno = db.query(Phenotype).filter(
                Phenotype.patient_id == patient_id, Phenotype.gene == "CYP2C19"
            ).first()
            if pheno:
                pheno.metabolizer_status = benchmark_json["cyp2c19_status"]
            else:
                db.add(Phenotype(patient_id=patient_id, gene="CYP2C19", metabolizer_status=benchmark_json["cyp2c19_status"]))
        
        if benchmark_json.get("blood_type"):
            patient.blood_type = encrypt_field(benchmark_json["blood_type"])
        if benchmark_json.get("allergies"):
            patient.allergies = [encrypt_field(benchmark_json["allergies"])]
            
        db.commit()
        return {"status": "success", "ai_findings": benchmark_json}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lab upload failed: {str(e)}")

# =========================================================================
# PATIENT — AI HEALTH BOT
# =========================================================================

class AiBotRequest(BaseModel):
    question: str
    language: str = "English"

@app.post("/api/patient/ai-explain")
def patient_ai_bot(
    req: AiBotRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Patient AI bot: calm health explainer + danger flag detection."""
    if current_user["role"] != "patient":
        raise HTTPException(403, "Patient access only.")
    
    patient = current_user["user"]
    history = db.query(PastMedication).filter(
        PastMedication.patient_id == patient.patient_id
    ).order_by(PastMedication.id.desc()).limit(10).all()
    
    phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == patient.patient_id).all()
    
    lab_findings = decrypt_json_field(patient.phenotype_benchmark) if patient.phenotype_benchmark else {}
    
    med_history_list = [{
        "drug_name": m.drug_name,
        "efficiency_score": m.efficiency_score,
        "side_effects": m.side_effects
    } for m in history]
    
    phenotype_list = [{"gene": p.gene, "status": p.metabolizer_status} for p in phenotypes]
    
    response = langchain_helper.patient_ai_bot_response(
        patient_name=decrypt_field(patient.name),
        question=req.question,
        medication_history=med_history_list,
        phenotypes=phenotype_list,
        blood_type=decrypt_field(patient.blood_type) if patient.blood_type else "Unknown",
        allergies=", ".join([decrypt_field(a) for a in patient.allergies]) if patient.allergies else "None",
        lab_findings=lab_findings
    )
    
    return response

# =========================================================================
# GENE-DRUG CHECK (Legacy — kept for backward compatibility)
# =========================================================================

class DrugCheckRequest(BaseModel):
    patient_id: str
    drug_name: str

@app.post("/api/check-drug")
def check_drug_safety(
    req: DrugCheckRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """Legacy gene-drug safety check. Use /api/doctor/analyze-drug for full analysis."""
    if current_user["role"] != "doctor":
        raise HTTPException(403, "Provider Access Restricted")

    log_clinical_access(db, current_user["sub"], req.patient_id, "PRESCRIBE_CHECK", req.drug_name)

    rule = db.query(Rule).join(Phenotype, Rule.gene == Phenotype.gene).filter(
        Phenotype.patient_id == req.patient_id,
        Rule.drug_name == req.drug_name.lower(),
        Rule.phenotype_target == Phenotype.metabolizer_status
    ).first()

    history = db.query(PastMedication).filter(PastMedication.patient_id == req.patient_id).all()
    ddi_conflict = None
    for med in history:
        ddi = db.query(DDIRule).filter(
            ((DDIRule.drug_a == med.drug_name.lower()) & (DDIRule.drug_b == req.drug_name.lower())) |
            ((DDIRule.drug_b == med.drug_name.lower()) & (DDIRule.drug_a == req.drug_name.lower()))
        ).first()
        if ddi:
            ddi_conflict = ddi
            break

    alternatives = db.query(AlternativeDrug).filter(AlternativeDrug.original_drug == req.drug_name.lower()).all()

    if rule:
        return {
            "safe": False, "severity": rule.severity,
            "message": f"GENETIC BLOCK: {rule.implication}",
            "recommendation": rule.recommendation,
            "alternatives": [a.safe_alternative for a in alternatives]
        }
    if ddi_conflict:
        return {
            "safe": False, "severity": ddi_conflict.severity,
            "message": f"INTERACTION BLOCK: {ddi_conflict.clinical_effect}",
            "recommendation": ddi_conflict.recommendation,
            "alternatives": [a.safe_alternative for a in alternatives]
        }

    return {"safe": True, "message": "Clinical clear for both Genetics and Interaction protocols."}

# =========================================================================
# PASSPORT
# =========================================================================

@app.get("/api/passport/generate")
def generate_passport(db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "patient":
        raise HTTPException(403)
    patient = current_user["user"]
    phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == current_user["sub"]).all()
    payload = f"ID:{patient.patient_id}|DNA:{','.join([p.metabolizer_status for p in phenotypes])}"
    return {"qr_token": encrypt_qr_payload(payload)}

@app.post("/api/passport/decrypt")
def decrypt_passport(req: dict, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "doctor":
        raise HTTPException(403)
    return {"raw_data": decrypt_qr_payload(req["token"])}

# =========================================================================
# DDI CHECK
# =========================================================================

class DDICheckRequest(BaseModel):
    drug_a: str
    drug_b: str

@app.post("/api/check-ddi")
def check_ddi(request: DDICheckRequest, db: Session = Depends(get_db), current_doctor: DoctorAuth = Depends(get_current_doctor)):
    drug_a = request.drug_a.lower().strip()
    drug_b = request.drug_b.lower().strip()
    
    interaction = db.query(DDIRule).filter(
        ((DDIRule.drug_a == drug_a) & (DDIRule.drug_b == drug_b)) |
        ((DDIRule.drug_a == drug_b) & (DDIRule.drug_b == drug_a))
    ).first()
    
    if interaction:
        return {
            "interaction_found": True,
            "drug_a": drug_a, "drug_b": drug_b,
            "severity": interaction.severity,
            "mechanism": interaction.mechanism,
            "clinical_effect": interaction.clinical_effect,
            "recommendation": interaction.recommendation
        }
    return {"interaction_found": False, "drug_a": drug_a, "drug_b": drug_b,
            "message": f"No known DDI found between {drug_a.title()} and {drug_b.title()}."}

# =========================================================================
# DASHBOARD STATS
# =========================================================================

@app.get("/api/stats")
def get_stats(db: Session = Depends(get_db), current_doctor: DoctorAuth = Depends(get_current_doctor)):
    return {
        "total_pgx_rules": db.query(Rule).count(),
        "total_ddi_rules": db.query(DDIRule).count(),
        "total_patients": db.query(Patient).count(),
        "total_medications_tracked": db.query(PastMedication).count(),
    }

# =========================================================================
# PATIENT — PROFILE & HISTORY (self-access)
# =========================================================================

@app.get("/api/patient/me")
def get_patient_profile(db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "patient":
        raise HTTPException(status_code=403, detail="Unauthorized")
    
    patient = current_user["user"]
    pheno = db.query(Phenotype).filter(Phenotype.patient_id == patient.patient_id, Phenotype.gene == "CYP2C19").first()
    all_phenotypes = db.query(Phenotype).filter(Phenotype.patient_id == patient.patient_id).all()
    
    return {
        "name": decrypt_field(patient.name),
        "patient_id": patient.patient_id,
        "blood_type": decrypt_field(patient.blood_type) if patient.blood_type else "Unknown",
        "allergies": ", ".join([decrypt_field(a) for a in patient.allergies]) if patient.allergies else "None",
        "restrictions": ", ".join(patient.restrictions) if patient.restrictions else "",
        "additional_info": patient.additional_info or "",
        "cyp2c19_status": pheno.metabolizer_status if pheno else "Normal Metabolizer",
        "phenotypes": [{"gene": p.gene, "status": p.metabolizer_status} for p in all_phenotypes],
        "phenotype_benchmark": decrypt_json_field(patient.phenotype_benchmark) if patient.phenotype_benchmark else {}
    }

class ProfileUpdateRequest(BaseModel):
    blood_type: str = None
    allergies: str = None
    restrictions: str = None
    additional_info: str = None
    cyp2c19_status: str = None

@app.put("/api/patient/me")
def update_patient_profile(data: ProfileUpdateRequest, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    patient = current_user["user"]
    if data.blood_type is not None:
        patient.blood_type = encrypt_field(data.blood_type)
    if data.additional_info is not None:
        patient.additional_info = data.additional_info
    if data.restrictions is not None:
        patient.restrictions = [data.restrictions] if data.restrictions else []
    if data.allergies is not None:
        patient.allergies = [encrypt_field(data.allergies)] if data.allergies and data.allergies != "None" else []
    if data.cyp2c19_status is not None:
        pheno = db.query(Phenotype).filter(Phenotype.patient_id == patient.patient_id, Phenotype.gene == "CYP2C19").first()
        if pheno:
            pheno.metabolizer_status = data.cyp2c19_status
        else:
            db.add(Phenotype(patient_id=patient.patient_id, gene="CYP2C19", metabolizer_status=data.cyp2c19_status))
    db.commit()
    return {"status": "success"}

@app.get("/api/patient/history")
def get_patient_history(db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    patient = current_user["user"]
    history = db.query(PastMedication).filter(PastMedication.patient_id == patient.patient_id).order_by(PastMedication.id.asc()).all()
    return [{
        "id": h.id,
        "drug_name": h.drug_name,
        "side_effects": h.side_effects or "",
        "date_recorded": h.date_recorded or "",
        "visit_date": h.visit_date or h.date_recorded or "",
        "reason_for_switch": h.reason_for_switch or "",
        "remarks": decrypt_field(h.remarks) if h.remarks else "",
        "efficiency_score": h.efficiency_score,
        "dosage": h.dosage or ""
    } for h in history]

class HistoryRequest(BaseModel):
    drug_name: str
    side_effects: str = ""
    date_recorded: str = ""
    efficiency_score: Optional[float] = None
    remarks: str = ""

@app.post("/api/patient/history")
def add_patient_history(req: HistoryRequest, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    patient = current_user["user"]
    med = PastMedication(
        patient_id=patient.patient_id,
        drug_name=req.drug_name,
        side_effects=req.side_effects,
        date_recorded=req.date_recorded or datetime.now().strftime("%Y-%m-%d"),
        visit_date=req.date_recorded or datetime.now().strftime("%Y-%m-%d"),
        remarks=encrypt_field(req.remarks) if req.remarks else None,
        efficiency_score=req.efficiency_score
    )
    db.add(med)
    db.commit()
    return {"status": "success"}

@app.delete("/api/patient/history/{item_id}")
def delete_patient_history(item_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    patient = current_user["user"]
    med = db.query(PastMedication).filter(PastMedication.id == item_id, PastMedication.patient_id == patient.patient_id).first()
    if not med:
        raise HTTPException(status_code=404, detail="Record not found.")
    db.delete(med)
    db.commit()
    return {"status": "deleted"}

# =========================================================================
# PATIENT — LAB UPLOAD (self-upload)
# =========================================================================

@app.post("/api/lab-upload")
async def lab_upload(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    """Patient uploads their own lab report. AI extracts and encrypts phenotype data."""
    try:
        file_bytes = await file.read()
        filename = file.filename.lower()
        raw_text = ""
        import io

        if filename.endswith(".pdf"):
            import PyPDF2
            pdf = PyPDF2.PdfReader(io.BytesIO(file_bytes))
            for page in pdf.pages:
                raw_text += page.extract_text() + "\n"
        elif filename.endswith(".docx"):
            import docx
            doc = docx.Document(io.BytesIO(file_bytes))
            for para in doc.paragraphs:
                raw_text += para.text + "\n"
        else:
            raw_text = file_bytes.decode('utf-8', errors='ignore')

        benchmark_json = vision.parse_lab_document(raw_text[:8000])
        patient = current_user["user"]
        
        # Encrypt and store benchmark
        patient.phenotype_benchmark = encrypt_json_field(benchmark_json)
        
        if benchmark_json.get("cyp2c19_status"):
            pheno = db.query(Phenotype).filter(
                Phenotype.patient_id == patient.patient_id, Phenotype.gene == "CYP2C19"
            ).first()
            if pheno:
                pheno.metabolizer_status = benchmark_json["cyp2c19_status"]
            else:
                db.add(Phenotype(patient_id=patient.patient_id, gene="CYP2C19", metabolizer_status=benchmark_json["cyp2c19_status"]))
        
        if benchmark_json.get("blood_type"):
            patient.blood_type = encrypt_field(benchmark_json["blood_type"])
        
        db.commit()
        return {"status": "success", "ai_findings": benchmark_json}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Document failure: {str(e)}")

# =========================================================================
# VISION SCAN
# =========================================================================

@app.post("/api/vision-scan")
async def vision_scan(file: UploadFile = File(...), db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "patient":
        raise HTTPException(status_code=403, detail="Only Patients can use the safety net scanner.")
    try:
        image_bytes = await file.read()
        extracted_drug = vision.extract_drug_from_image(image_bytes)
        patient_id = current_user["user"].patient_id
        rule = db.query(Rule).filter(Rule.drug_name == extracted_drug).first()
        if not rule:
            return {"drugAnalyzed": extracted_drug, "safe": True, "message": f"AI identified {extracted_drug.title()}. No known genetic dangers found.", "action": "Clear for Consumption"}
        conflict = db.query(Phenotype).filter(
            Phenotype.patient_id == patient_id,
            Phenotype.gene == rule.gene,
            Phenotype.metabolizer_status == rule.phenotype_target
        ).first()
        if conflict:
            return {
                "drugAnalyzed": extracted_drug, "safe": False,
                "message": f"AI identified {extracted_drug.title()}. DANGER: Your {conflict.gene} genotype marks you as a {conflict.metabolizer_status}. {rule.implication}",
                "action": "Do NOT consume! Call your Doctor immediately."
            }
        return {"drugAnalyzed": extracted_drug, "safe": True, "message": f"AI identified {extracted_drug.title()}. Safe for your genetic profile.", "action": "Clear for Consumption"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# =========================================================================
# MISC
# =========================================================================

@app.get("/api/emergency/status")
def get_emergency_status():
    return {"active": is_emergency_mode}

@app.post("/api/force-sync")
def trigger_agentic_scraper(db: Session = Depends(get_db), current_doctor: dict = Depends(get_current_doctor)):
    try:
        result = sync_cpic_rules()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class ExplainRequest(BaseModel):
    drug_name: str
    clinical_warning: str
    language: str = "English"

@app.post("/api/explain-drug")
def explain_drug(req: ExplainRequest):
    return {"explanation": langchain_helper.simplify_drug_explanation(req.drug_name, req.clinical_warning, req.language)}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
