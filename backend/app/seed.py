"""
seed.py — Populates medlens_db with realistic demo data for MedLensAI.
Run: python seed.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import engine, SessionLocal
from models import Base, DoctorAuth, Patient, Phenotype, PastMedication, Rule, DDIRule, AlternativeDrug, DrugWarning
from auth import get_password_hash
from privacy import encrypt_field, encrypt_json_field

def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    print("[SEED] Clearing existing data...")
    db.query(DDIRule).delete()
    db.query(AlternativeDrug).delete()
    db.query(Rule).delete()
    db.query(DrugWarning).delete()
    db.query(PastMedication).delete()
    db.query(Phenotype).delete()
    db.query(Patient).delete()
    db.query(DoctorAuth).delete()
    db.commit()

    # =========================================================================
    # DOCTORS
    # =========================================================================
    print("[SEED] Creating doctor accounts...")
    doctors = [
        DoctorAuth(username="admin", hashed_password=get_password_hash("admin")),
        DoctorAuth(username="dr_patel", hashed_password=get_password_hash("doctor123")),
        DoctorAuth(username="dr_smith", hashed_password=get_password_hash("doctor123")),
    ]
    db.add_all(doctors)
    db.commit()

    # =========================================================================
    # PATIENTS (encrypted PII)
    # =========================================================================
    print("[SEED] Creating patient records...")
    patients = [
        Patient(
            patient_id="P001",
            email="rida.patient@medlens.com",
            hashed_password=get_password_hash("patient123"),
            name=encrypt_field("Rida Mirza"),
            blood_type=encrypt_field("O+"),
            allergies=[encrypt_field("Penicillin"), encrypt_field("Sulfonamides")],
            restrictions=["Avoid NSAIDs"],
            additional_info="Diagnosed with GERD. Regular cardiology follow-up.",
            clinic_id="CARDIOLOGY_WARD",
            phenotype_benchmark=encrypt_json_field({
                "cyp2c19_status": "Poor Metabolizer",
                "blood_type": "O+",
                "hemoglobin": "11.2 g/dL",
                "glucose_fasting": "92 mg/dL",
                "notes": "Reduced CYP2C19 enzyme activity detected."
            })
        ),
        Patient(
            patient_id="P002",
            email="john.doe@medlens.com",
            hashed_password=get_password_hash("patient123"),
            name=encrypt_field("John Doe"),
            blood_type=encrypt_field("A+"),
            allergies=[encrypt_field("Aspirin")],
            restrictions=[],
            additional_info="Type 2 Diabetes, Hypertension.",
            clinic_id="GENERAL_WARD",
            phenotype_benchmark=encrypt_json_field({
                "cyp2c19_status": "Rapid Metabolizer",
                "blood_type": "A+",
                "hemoglobin": "14.1 g/dL",
                "glucose_fasting": "145 mg/dL",
                "HbA1c": "7.8%"
            })
        ),
        Patient(
            patient_id="P003",
            email="sarah.khan@medlens.com",
            hashed_password=get_password_hash("patient123"),
            name=encrypt_field("Sarah Khan"),
            blood_type=encrypt_field("B-"),
            allergies=[],
            restrictions=["No blood thinners"],
            additional_info="Post-cardiac surgery patient. Monthly monitoring.",
            clinic_id="CARDIOLOGY_WARD",
        ),
    ]
    db.add_all(patients)
    db.commit()

    # =========================================================================
    # PHENOTYPES
    # =========================================================================
    print("[SEED] Adding phenotype data...")
    phenotypes = [
        Phenotype(patient_id="P001", gene="CYP2C19", metabolizer_status="Poor Metabolizer"),
        Phenotype(patient_id="P001", gene="CYP2D6", metabolizer_status="Intermediate Metabolizer"),
        Phenotype(patient_id="P002", gene="CYP2C19", metabolizer_status="Rapid Metabolizer"),
        Phenotype(patient_id="P002", gene="TPMT", metabolizer_status="High Activity"),
        Phenotype(patient_id="P003", gene="CYP2C19", metabolizer_status="Normal Metabolizer"),
        Phenotype(patient_id="P003", gene="VKORC1", metabolizer_status="High Sensitivity"),
    ]
    db.add_all(phenotypes)
    db.commit()

    # =========================================================================
    # MEDICATION HISTORY (with efficiency scores for graph)
    # =========================================================================
    print("[SEED] Adding medication history with efficiency scores...")
    medications = [
        # P001 - Rida's full medication journey
        PastMedication(patient_id="P001", drug_name="Clopidogrel", dosage="75mg/day",
            side_effects="Mild GI discomfort", date_recorded="2024-01-15", visit_date="2024-01-15",
            remarks=encrypt_field("Patient responded poorly. CYP2C19 poor metabolizer confirmed. Drug not converting to active form."),
            efficiency_score=22.0, reason_for_switch="Genetic incompatibility - CYP2C19 Poor Metabolizer"),
        PastMedication(patient_id="P001", drug_name="Ticagrelor", dosage="90mg twice daily",
            side_effects="Shortness of breath (mild)", date_recorded="2024-03-20", visit_date="2024-03-20",
            remarks=encrypt_field("Significant improvement. Bypasses CYP2C19 pathway. Patient tolerating well."),
            efficiency_score=71.0),
        PastMedication(patient_id="P001", drug_name="Ticagrelor", dosage="90mg twice daily",
            side_effects="None reported", date_recorded="2024-06-10", visit_date="2024-06-10",
            remarks=encrypt_field("Excellent response. Platelet function normalized. Continue current regimen."),
            efficiency_score=88.0),
        PastMedication(patient_id="P001", drug_name="Omeprazole", dosage="20mg/day",
            side_effects="None", date_recorded="2024-08-05", visit_date="2024-08-05",
            remarks=encrypt_field("Added for GERD management alongside antiplatelet therapy."),
            efficiency_score=92.0),
        PastMedication(patient_id="P001", drug_name="Ticagrelor", dosage="90mg twice daily",
            side_effects="None", date_recorded="2025-01-12", visit_date="2025-01-12",
            remarks=encrypt_field("12-month follow-up. Stable cardiac markers. Excellent adherence reported."),
            efficiency_score=95.0),

        # P002 - John's history
        PastMedication(patient_id="P002", drug_name="Metformin", dosage="500mg twice daily",
            side_effects="Nausea initially", date_recorded="2023-06-01", visit_date="2023-06-01",
            remarks=encrypt_field("Started for T2D management. Patient adjusted well after 2 weeks."),
            efficiency_score=65.0),
        PastMedication(patient_id="P002", drug_name="Metformin", dosage="1000mg twice daily",
            side_effects="None", date_recorded="2023-10-15", visit_date="2023-10-15",
            remarks=encrypt_field("Dose increased. HbA1c improved from 8.9% to 7.8%. Good response."),
            efficiency_score=78.0),
        PastMedication(patient_id="P002", drug_name="Lisinopril", dosage="10mg/day",
            side_effects="Dry cough", date_recorded="2024-02-20", visit_date="2024-02-20",
            remarks=encrypt_field("Added for hypertension. BP control improved but dry cough noted."),
            efficiency_score=70.0),
        PastMedication(patient_id="P002", drug_name="Amlodipine", dosage="5mg/day",
            side_effects="Ankle edema (mild)", date_recorded="2024-07-08", visit_date="2024-07-08",
            remarks=encrypt_field("Switched from Lisinopril due to cough side effect. Good BP control."),
            efficiency_score=82.0, reason_for_switch="Lisinopril-induced cough"),
        
        # P003 - Sarah's history
        PastMedication(patient_id="P003", drug_name="Warfarin", dosage="5mg/day",
            side_effects="Bruising easily", date_recorded="2023-09-10", visit_date="2023-09-10",
            remarks=encrypt_field("Post-surgery anticoagulation. VKORC1 high sensitivity — requires lower dose monitoring."),
            efficiency_score=55.0),
        PastMedication(patient_id="P003", drug_name="Warfarin", dosage="2.5mg/day",
            side_effects="None", date_recorded="2024-01-25", visit_date="2024-01-25",
            remarks=encrypt_field("Dose reduced based on VKORC1 genotype. INR now in therapeutic range."),
            efficiency_score=80.0),
        PastMedication(patient_id="P003", drug_name="Warfarin", dosage="2.5mg/day",
            side_effects="None", date_recorded="2024-06-30", visit_date="2024-06-30",
            remarks=encrypt_field("Stable INR 2.1-2.8. Therapeutic range maintained. Continue current dose."),
            efficiency_score=89.0),
    ]
    db.add_all(medications)
    db.commit()

    # =========================================================================
    # PGx RULES (CPIC)
    # =========================================================================
    print("[SEED] Adding PGx rules...")
    rules = [
        Rule(drug_name="clopidogrel", gene="CYP2C19", phenotype_target="Poor Metabolizer",
            implication="Reduced conversion to active metabolite (~80% less antiplatelet effect). Risk of cardiovascular events.",
            recommendation="Consider Prasugrel or Ticagrelor as alternatives. Do NOT prescribe.",
            severity="High", source="CPIC",
            guideline_summary="CPIC Level A: Strong recommendation to avoid clopidogrel in CYP2C19 Poor Metabolizers."),
        Rule(drug_name="clopidogrel", gene="CYP2C19", phenotype_target="Intermediate Metabolizer",
            implication="Reduced but not absent conversion. Subtherapeutic antiplatelet effect possible.",
            recommendation="Consider alternative antiplatelet therapy or increased monitoring.",
            severity="Warning", source="CPIC",
            guideline_summary="CPIC Level B: Consider alternative therapy."),
        Rule(drug_name="warfarin", gene="VKORC1", phenotype_target="High Sensitivity",
            implication="Increased sensitivity to warfarin. Risk of over-anticoagulation and bleeding.",
            recommendation="Start with 25-50% lower dose. Increase INR monitoring frequency.",
            severity="Warning", source="CPIC"),
        Rule(drug_name="simvastatin", gene="SLCO1B1", phenotype_target="Poor Function",
            implication="Markedly increased myopathy risk. Muscle damage possible.",
            recommendation="Use maximum 20mg/day or switch to pravastatin/rosuvastatin.",
            severity="High", source="CPIC"),
        Rule(drug_name="codeine", gene="CYP2D6", phenotype_target="Poor Metabolizer",
            implication="Minimal conversion to morphine (active form). Inadequate pain relief.",
            recommendation="Use alternative opioids such as tramadol or non-opioid analgesics.",
            severity="Warning", source="CPIC"),
        Rule(drug_name="codeine", gene="CYP2D6", phenotype_target="Ultra-rapid Metabolizer",
            implication="Rapid conversion to morphine. Risk of opioid toxicity and respiratory depression.",
            recommendation="CONTRAINDICATED. Use non-opioid alternatives immediately.",
            severity="High", source="CPIC"),
        Rule(drug_name="azathioprine", gene="TPMT", phenotype_target="Low Activity",
            implication="Accumulation of toxic metabolites. Severe bone marrow suppression risk.",
            recommendation="Reduce dose by 10-fold or use alternative immunosuppressant.",
            severity="High", source="CPIC"),
    ]
    db.add_all(rules)
    db.commit()

    # =========================================================================
    # DDI RULES
    # =========================================================================
    print("[SEED] Adding DDI rules...")
    ddi_rules = [
        DDIRule(drug_a="warfarin", drug_b="aspirin", severity="High",
            mechanism="Additive anticoagulation + GI mucosal damage",
            clinical_effect="Significantly increased bleeding risk. GI hemorrhage possible.",
            recommendation="Avoid combination. If necessary, use PPI cover and close INR monitoring.",
            long_term_effects="Chronic use increases risk of major bleeding events by 3-4x."),
        DDIRule(drug_a="metformin", drug_b="alcohol", severity="Warning",
            mechanism="Inhibits gluconeogenesis; combined lactate accumulation risk",
            clinical_effect="Lactic acidosis risk, especially in heavy alcohol users.",
            recommendation="Advise patient to limit or avoid alcohol. Monitor lactate levels.",
            long_term_effects="Chronic alcohol use with metformin may precipitate B12 deficiency."),
        DDIRule(drug_a="lisinopril", drug_b="spironolactone", severity="Warning",
            mechanism="Both raise serum potassium levels independently",
            clinical_effect="Hyperkalemia risk. Cardiac arrhythmias possible.",
            recommendation="Monitor serum potassium weekly if combination unavoidable.",
            long_term_effects="Chronic hyperkalemia may cause cardiac conduction abnormalities."),
        DDIRule(drug_a="simvastatin", drug_b="amlodipine", severity="Warning",
            mechanism="Amlodipine inhibits CYP3A4, increasing simvastatin exposure by ~80%",
            clinical_effect="Increased myopathy and rhabdomyolysis risk.",
            recommendation="Limit simvastatin to 20mg/day when combined with amlodipine.",
            long_term_effects="Long-term combined use significantly increases myopathy risk."),
        DDIRule(drug_a="clopidogrel", drug_b="omeprazole", severity="Warning",
            mechanism="Omeprazole inhibits CYP2C19, reducing clopidogrel activation",
            clinical_effect="Reduced antiplatelet effect. Cardiovascular risk increases.",
            recommendation="Use pantoprazole instead. Does not inhibit CYP2C19.",
            long_term_effects="Chronic co-prescribing may negate antiplatelet benefits."),
        DDIRule(drug_a="fluoxetine", drug_b="tramadol", severity="High",
            mechanism="Serotonin syndrome via dual serotonin pathway activation",
            clinical_effect="Serotonin syndrome: agitation, hyperthermia, neuromuscular abnormalities.",
            recommendation="CONTRAINDICATED. Use alternative pain management strategy.",
            long_term_effects="Potentially fatal. Avoid even at low doses."),
        DDIRule(drug_a="ticagrelor", drug_b="aspirin", severity="Warning",
            mechanism="Additive antiplatelet inhibition",
            clinical_effect="Increased bleeding without additional cardiovascular benefit at high aspirin doses.",
            recommendation="Limit aspirin to 75-100mg/day when combined with ticagrelor.",
            long_term_effects="Chronic dual antiplatelet with high-dose aspirin triples bleeding risk."),
    ]
    db.add_all(ddi_rules)
    db.commit()

    # =========================================================================
    # ALTERNATIVE DRUGS
    # =========================================================================
    print("[SEED] Adding drug alternatives...")
    alternatives = [
        AlternativeDrug(original_drug="clopidogrel", safe_alternative="Ticagrelor",
            metabolic_bypass="Does not require CYP2C19 activation", cost_indicator="$$", generic_available=True),
        AlternativeDrug(original_drug="clopidogrel", safe_alternative="Prasugrel",
            metabolic_bypass="Hepatic esterases — bypasses CYP2C19", cost_indicator="$$", generic_available=True),
        AlternativeDrug(original_drug="simvastatin", safe_alternative="Rosuvastatin",
            metabolic_bypass="CYP2C9 metabolism — not CYP3A4 dependent", cost_indicator="$", generic_available=True),
        AlternativeDrug(original_drug="simvastatin", safe_alternative="Pravastatin",
            metabolic_bypass="Non-CYP mediated, renal excretion", cost_indicator="$", generic_available=True),
        AlternativeDrug(original_drug="codeine", safe_alternative="Tramadol",
            metabolic_bypass="Dual mechanism: opioid + SNRI. Less CYP2D6 dependent", cost_indicator="$", generic_available=True),
        AlternativeDrug(original_drug="warfarin", safe_alternative="Apixaban",
            metabolic_bypass="Direct Factor Xa inhibitor. No genetic monitoring required.", cost_indicator="$$$", generic_available=False),
        AlternativeDrug(original_drug="warfarin", safe_alternative="Rivaroxaban",
            metabolic_bypass="Direct Factor Xa inhibitor. Fixed dosing.", cost_indicator="$$$", generic_available=False),
        AlternativeDrug(original_drug="omeprazole", safe_alternative="Pantoprazole",
            metabolic_bypass="CYP2C19 substrate but less inhibitory impact on clopidogrel pathway", cost_indicator="$", generic_available=True),
    ]
    db.add_all(alternatives)
    db.commit()

    # =========================================================================
    # DRUG WARNINGS
    # =========================================================================
    print("[SEED] Adding FDA drug warnings...")
    warnings = [
        DrugWarning(drug_name="clopidogrel", adverse_events_count=48200,
            top_reaction="Hemorrhage", safety_alert="Black Box: CYP2C19 Poor Metabolizers have reduced effectiveness", last_updated="2024-12-01"),
        DrugWarning(drug_name="warfarin", adverse_events_count=89100,
            top_reaction="Bleeding complications", safety_alert="Narrow therapeutic index. Requires regular INR monitoring.", last_updated="2024-11-15"),
        DrugWarning(drug_name="metformin", adverse_events_count=12300,
            top_reaction="Lactic acidosis", safety_alert="Contraindicated in severe renal impairment (eGFR < 30)", last_updated="2024-10-20"),
        DrugWarning(drug_name="simvastatin", adverse_events_count=31200,
            top_reaction="Myopathy / Rhabdomyolysis", safety_alert="80mg dose no longer recommended due to myopathy risk.", last_updated="2024-09-08"),
    ]
    db.add_all(warnings)
    db.commit()

    db.close()
    print("\n✅ MedLensAI Database Seeded Successfully!")
    print("=" * 50)
    print("DEMO CREDENTIALS:")
    print("  Doctor:  admin / admin  (or dr_patel / doctor123)")
    print("  Patient: rida.patient@medlens.com / patient123  → P001")
    print("  Patient: john.doe@medlens.com  / patient123  → P002")
    print("  Patient: sarah.khan@medlens.com / patient123  → P003")
    print("=" * 50)

if __name__ == "__main__":
    seed()
