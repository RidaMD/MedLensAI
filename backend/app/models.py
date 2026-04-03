from sqlalchemy import Column, String, Integer, JSON, ForeignKey, Boolean, Text, Float
from sqlalchemy.orm import relationship
from database import Base

class DoctorAuth(Base):
    """Secure Silo purely for Hospital IT provisioned providers."""
    __tablename__ = "doctor_credentials"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)

class Patient(Base):
    """Patient Demographics and Public Registration mapping."""
    __tablename__ = "patients"
    patient_id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=False)          # AES encrypted at rest
    age = Column(Integer, nullable=True)
    blood_type = Column(String, nullable=True)      # AES encrypted at rest
    allergies = Column(JSON, nullable=True)         # AES encrypted JSON
    restrictions = Column(JSON, nullable=True)
    additional_info = Column(Text, nullable=True)
    clinic_id = Column(String, default="GENERAL_WARD")
    is_admitted = Column(Boolean, default=True)
    phenotype_benchmark = Column(JSON, nullable=True)  # Encrypted AI-extracted lab benchmarks

    phenotypes = relationship("Phenotype", back_populates="patient", cascade="all, delete-orphan")
    past_medications = relationship("PastMedication", back_populates="patient", cascade="all, delete-orphan")

class PastMedication(Base):
    """Full medication history with efficiency scoring for graph analytics."""
    __tablename__ = "past_medications"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    patient_id = Column(String, ForeignKey("patients.patient_id"))
    drug_name = Column(String, nullable=False)
    side_effects = Column(String, nullable=True)
    date_recorded = Column(String, nullable=True)
    visit_date = Column(String, nullable=True)          # Clinical visit date
    reason_for_switch = Column(String, nullable=True)   # Why medication was changed
    remarks = Column(Text, nullable=True)               # AES encrypted doctor remarks
    efficiency_score = Column(Float, nullable=True)     # 0-100 treatment effectiveness score
    dosage = Column(String, nullable=True)              # Dosage information

    patient = relationship("Patient", back_populates="past_medications")

class Phenotype(Base):
    __tablename__ = "phenotypes"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    patient_id = Column(String, ForeignKey("patients.patient_id"))
    gene = Column(String, index=True)
    metabolizer_status = Column(String)

    patient = relationship("Patient", back_populates="phenotypes")

class AuditLog(Base):
    """HIPAA Security Requirement: Immutable access logs."""
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(String, nullable=False)
    doctor_id = Column(String, index=True)
    patient_id = Column(String, index=True)
    action = Column(String)
    resource_accessed = Column(String)

class AlternativeDrug(Base):
    """Decision Support: Safe pathway alternatives."""
    __tablename__ = "alternative_drugs"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    original_drug = Column(String, index=True)
    safe_alternative = Column(String)
    metabolic_bypass = Column(String)
    cost_indicator = Column(String, default="$")
    generic_available = Column(Boolean, default=True)

class Rule(Base):
    """Pharmacogenomics (PGx) rules."""
    __tablename__ = "cpic_rules"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    drug_name = Column(String, index=True)
    gene = Column(String)
    phenotype_target = Column(String)
    implication = Column(String)
    recommendation = Column(String)
    severity = Column(String)
    source = Column(String, default="CPIC")
    guideline_summary = Column(String, nullable=True)
    is_cost_optimized = Column(Boolean, default=False)

class DrugWarning(Base):
    """Real-time safety warnings from OpenFDA."""
    __tablename__ = "drug_warnings"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    drug_name = Column(String, unique=True, index=True)
    adverse_events_count = Column(Integer)
    top_reaction = Column(String)
    safety_alert = Column(String)
    last_updated = Column(String)

class DDIRule(Base):
    """Drug-Drug Interaction rules."""
    __tablename__ = "ddi_rules"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    drug_a = Column(String, index=True, nullable=False)
    drug_b = Column(String, index=True, nullable=False)
    severity = Column(String, nullable=False)
    mechanism = Column(String, nullable=True)
    clinical_effect = Column(String, nullable=True)
    recommendation = Column(String, nullable=True)
    long_term_effects = Column(Text, nullable=True)   # Long-term complication notes
