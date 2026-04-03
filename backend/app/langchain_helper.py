"""
langchain_helper.py — Gemini AI-powered clinical intelligence for MedLensAI.
Provides: drug analysis, patient-friendly explanations, AI health bot.
"""
import os
import json
from langchain_google_genai import ChatGoogleGenerativeAI
try:
    from langchain_core.prompts import PromptTemplate
except ImportError:
    from langchain.prompts import PromptTemplate
from sqlalchemy.orm import Session
from dotenv import load_dotenv

load_dotenv()


def _get_llm():
    api_key = os.getenv("GEMINI_VISION_API_KEY")
    if not api_key:
        return None
    return ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=api_key)


# =========================================================================
# DOCTOR — COMPLETE DRUG ANALYSIS ENGINE
# =========================================================================

def analyze_complete_drug_profile(
    drug_name: str,
    patient_id: str,
    pgx_flag: str,
    ddi_conflicts: list,
    phenotypes: list,
    medication_history: list,
    alternatives: list,
    db: Session = None
) -> dict:
    """
    Full-spectrum drug analysis for Doctor Dashboard:
    - DDI risks with current medications
    - Drug-Phenotype (PGx) genetic interactions
    - Long-term effects and complications
    - Overall danger flag level
    - Cost-optimized alternatives
    """
    llm = _get_llm()
    if not llm:
        return _fallback_drug_analysis(drug_name, pgx_flag, ddi_conflicts)

    # Build context
    phenotype_ctx = ", ".join([f"{p['gene']}={p['status']}" for p in phenotypes]) or "No phenotype data"
    ddi_ctx = "; ".join([f"{d['drug']} ({d['severity']}): {d['effect']}" for d in ddi_conflicts]) or "No DDI conflicts found"
    history_ctx = ", ".join([m['drug_name'] for m in medication_history[-5:]]) or "No history"
    alt_ctx = "\n".join([f"- {a['name']} [{a['cost']}] — {a['bypass']}" for a in alternatives]) or "No alternatives in formulary"
    pgx_ctx = pgx_flag or "No PGx contraindications found"

    prompt = PromptTemplate(
        input_variables=["drug", "pgx", "ddi", "phenotypes", "history", "alts"],
        template=(
            "You are a Senior Clinical Pharmacogenomics AI at a major hospital. Analyze prescribing {drug} for this patient.\n\n"
            "GENETIC PROFILE: {phenotypes}\n"
            "PGx FLAG: {pgx}\n"
            "DRUG-DRUG INTERACTIONS (current meds: {history}): {ddi}\n"
            "FORMULARY ALTERNATIVES: {alts}\n\n"
            "Provide a JSON response with EXACTLY this structure:\n"
            "{{\n"
            "  \"danger_level\": \"SAFE|CAUTION|DANGER\",\n"
            "  \"danger_reason\": \"one-line summary\",\n"
            "  \"drug_phenotype_interaction\": \"2-3 sentences on genetic metabolism risk\",\n"
            "  \"drug_drug_interaction\": \"2-3 sentences on DDI risk\",\n"
            "  \"long_term_effects\": \"2-3 sentences on chronic use risks\",\n"
            "  \"other_complications\": \"1-2 sentences on other risks\",\n"
            "  \"recommended_alternative\": \"best alternative name or null\",\n"
            "  \"clinical_summary\": \"4-sentence ER-ready clinical brief\"\n"
            "}}\n"
            "Return ONLY valid JSON, no markdown, no explanation."
        )
    )

    try:
        response = llm.invoke(prompt.format(
            drug=drug_name, pgx=pgx_ctx, ddi=ddi_ctx,
            phenotypes=phenotype_ctx, history=history_ctx, alts=alt_ctx
        ))
        # Parse JSON from response
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        return json.loads(content)
    except Exception as e:
        return _fallback_drug_analysis(drug_name, pgx_flag, ddi_conflicts)


def _fallback_drug_analysis(drug_name: str, pgx_flag: str, ddi_conflicts: list) -> dict:
    """Rule-based fallback when AI is unavailable."""
    danger = "DANGER" if (pgx_flag or ddi_conflicts) else "SAFE"
    return {
        "danger_level": danger,
        "danger_reason": pgx_flag or (ddi_conflicts[0]['effect'] if ddi_conflicts else "No known contraindications"),
        "drug_phenotype_interaction": pgx_flag or "No genetic contraindications detected in current rule set.",
        "drug_drug_interaction": "; ".join([d['effect'] for d in ddi_conflicts]) if ddi_conflicts else "No DDI conflicts found.",
        "long_term_effects": "Consult clinical pharmacist for long-term monitoring plan.",
        "other_complications": "Standard monitoring protocol applies.",
        "recommended_alternative": None,
        "clinical_summary": f"{'CONTRAINDICATED' if danger == 'DANGER' else 'CLEAR'}: {drug_name}. {pgx_flag or 'No PGx block.'}"
    }


# =========================================================================
# PATIENT — AI HEALTH BOT (calm, reassuring, 8th-grade level)
# =========================================================================

def patient_ai_bot_response(
    patient_name: str,
    question: str,
    medication_history: list,
    phenotypes: list,
    blood_type: str,
    allergies: str,
    lab_findings: dict = None
) -> dict:
    """
    Patient-facing AI health bot:
    - Explains medications in a calm, reassuring tone
    - Flags dangerous health situations
    - Recommends consulting a doctor when needed
    Returns: { message, is_danger_flag, flag_message }
    """
    llm = _get_llm()

    history_ctx = ", ".join([
        f"{m['drug_name']} (eff: {m.get('efficiency_score', 'N/A')}%)" 
        for m in medication_history[-5:]
    ]) or "No medication history recorded"
    
    phenotype_ctx = ", ".join([f"{p['gene']}={p['status']}" for p in phenotypes]) or "Standard metabolizer profile"
    
    lab_ctx = ""
    if lab_findings:
        lab_ctx = f"Recent lab findings: {json.dumps(lab_findings)}"

    if not llm:
        return {
            "message": f"Hello {patient_name}! Based on your health profile, your medications are {history_ctx}. Please consult your doctor for personalized advice.",
            "is_danger_flag": False,
            "flag_message": None
        }

    prompt = PromptTemplate(
        input_variables=["name", "question", "history", "phenotypes", "blood_type", "allergies", "lab"],
        template=(
            "You are MedLens AI, a caring medical assistant speaking directly to a patient named {name}.\n\n"
            "PATIENT HEALTH PROFILE:\n"
            "- Medications: {history}\n"
            "- Genetic profile: {phenotypes}\n"
            "- Blood type: {blood_type}\n"
            "- Allergies: {allergies}\n"
            "- {lab}\n\n"
            "PATIENT QUESTION: {question}\n\n"
            "Respond with a JSON object:\n"
            "{{\n"
            "  \"message\": \"Your calm, reassuring explanation (3-4 sentences, 8th grade level). "
            "Explain how their medication helps them recover. Be warm and supportive. "
            "NEVER use scary medical jargon without explaining it.\",\n"
            "  \"is_danger_flag\": true/false (true only if their profile shows a serious health risk),\n"
            "  \"flag_message\": \"If danger, one urgent sentence telling them to see a doctor. Otherwise null.\"\n"
            "}}\n"
            "Return ONLY valid JSON."
        )
    )

    try:
        response = llm.invoke(prompt.format(
            name=patient_name,
            question=question,
            history=history_ctx,
            phenotypes=phenotype_ctx,
            blood_type=blood_type or "Unknown",
            allergies=allergies or "None",
            lab=lab_ctx
        ))
        content = response.content.strip()
        if content.startswith("```"):
            content = content.split("```")[1]
            if content.startswith("json"):
                content = content[4:]
        return json.loads(content)
    except Exception as e:
        return {
            "message": f"Hello {patient_name}! Your medications are designed to help your body heal and stay balanced. Your genetic profile and health data are being monitored carefully. Always follow your doctor's advice and take medications as prescribed.",
            "is_danger_flag": False,
            "flag_message": None
        }


# =========================================================================
# SHARED — PATIENT-FRIENDLY DRUG EXPLAINER
# =========================================================================

def simplify_drug_explanation(drug_name: str, clinical_warning: str, language: str = "English") -> str:
    """
    Explains clinical drug risks at 8th-grade level in the requested language.
    Used in both patient and doctor portals.
    """
    llm = _get_llm()
    if not llm:
        return "Please talk to your doctor immediately about this medication."

    try:
        prompt = PromptTemplate(
            input_variables=["drug", "warning", "lang"],
            template=(
                "Explain the following medication risk for {drug} in {lang}.\n\n"
                "CLINICAL RISK: {warning}\n\n"
                "Constraint: Use extremely simple, 8th-grade reading level. "
                "Keep it under 3 short sentences. Be firm but calm. "
                "If it's a dangerous interaction, tell them exactly that but do NOT panic them."
            )
        )
        response = llm.invoke(prompt.format(drug=drug_name, warning=clinical_warning, lang=language))
        return response.content
    except Exception:
        return "This medication may interact with your genetics. Consult your physician before taking it."


# =========================================================================
# DOCTOR — CLINICAL INTELLIGENCE BRIEF (existing function, enhanced)
# =========================================================================

def get_clinical_intelligence(drug_name: str, clinical_warning: str, db: Session) -> str:
    """Cognitive RAG Agent: Synthesizes genetics, FDA alerts, and Metabolic Alternatives."""
    llm = _get_llm()
    if not llm:
        return "Clinical Support Offline."

    try:
        from scraper import fetch_open_fda_warnings
        fda_data = fetch_open_fda_warnings(drug_name, db)
        fda_context = f"FDA alerts: {fda_data.adverse_events_count} reports ({fda_data.top_reaction})." if fda_data else "No current FDA alerts."
    except Exception:
        fda_context = "FDA data unavailable."

    try:
        from models import AlternativeDrug
        alts = db.query(AlternativeDrug).filter(AlternativeDrug.original_drug == drug_name.lower()).all()
        alt_context = "\n".join([f"- {a.safe_alternative} (Bypass: {a.metabolic_bypass}) [{a.cost_indicator}]" for a in alts])
    except Exception:
        alt_context = "No alternatives found."

    try:
        prompt = PromptTemplate(
            input_variables=["drug", "warning", "fda", "alts"],
            template=(
                "You are a Clinical Pharmacogenomics Consultant.\n\n"
                "CASE: Patient is high-risk for {drug}.\n"
                "PGx FLAG: {warning}\n"
                "FDA SIGNALS: {fda}\n"
                "AVAILABLE ALTERNATIVES IN FORMULARY: {alts}\n\n"
                "Task: Provide a 4-sentence clinical brief. "
                "1. Confirm the toxicity mechanism. "
                "2. Explicitly recommend one of the alternatives provided. "
                "3. Mention cost-indicator if available. "
                "4. Keep it concise for a busy ER doctor."
            )
        )
        return llm.invoke(prompt.format(drug=drug_name, warning=clinical_warning, fda=fda_context, alts=alt_context)).content
    except Exception as e:
        return f"Intelligence Error: {str(e)}"


# =========================================================================
# EFFICIENCY SCORE ENGINE
# =========================================================================
# Score is 0–100 and represents the CLINICAL EFFECTIVENESS of a past
# medication visit. It is derived from a weighted combination of:
#
#   Signal                          Weight   Notes
#   ─────────────────────────────────────────────────────
#   Side effect severity             -30      None=0, Mild=-10, Moderate=-20, Severe=-30
#   Reason for switch                -15 to 0  Switched away = penalty
#   PGx phenotype compatibility      -25      Poor match = strong penalty
#   DDI conflicts at time of use     -15 per  Each conflict lowers score
#   Doctor remarks sentiment         ±15      Positive/negative language
#   Duration on therapy (implicit)   +5       Bonus if no switch needed
#   Base score                       80       Starts optimistic, subtracts evidence
#
# When Gemini is available, these signals are sent to the LLM for a more
# nuanced interpretation. The rule engine is the deterministic fallback.
# =========================================================================

# Side-effect severity keywords
_SEVERE_EFFECTS  = {'hemorrhage','rhabdomyolysis','anaphylaxis','seizure','cardiac arrest','stroke','respiratory',
                    'toxic','death','fatal','coma','renal failure','liver failure','serotonin syndrome'}
_MODERATE_EFFECTS = {'nausea','vomiting','dizziness','edema','rash','fever','fatigue','hypotension','hypertension',
                     'palpitation','insomnia','confusion','chest pain','dyspnea','diarrhea'}
_MILD_EFFECTS    = {'dry cough','headache','mild','slight','occasional','minimal','bruising','discomfort'}

# Switch-reason penalty keywords
_SWITCH_PENALTY_KEYWORDS = {
    'incompatib': -15, 'fail': -15, 'ineffective': -15, 'danger': -15, 'toxicity': -15,
    'side effect': -12, 'adverse': -12, 'interaction': -10, 'allerg': -10,
    'poor response': -12, 'not working': -12, 'subtherapeutic': -12,
    'dose adjust': -5, 'monitor': -3,
}

def _rule_based_efficiency(
    drug_name: str,
    side_effects: str,
    remarks: str,
    reason_for_switch: str,
    pgx_flag: str,        # e.g. "Poor Metabolizer" or None
    ddi_conflicts: list,  # list of conflict dicts
) -> dict:
    """
    Deterministic rule-based efficiency scorer.
    Used as fallback when Gemini is unavailable.
    Returns { score: int, breakdown: dict, rationale: str }
    """
    score = 80  # optimistic baseline
    breakdown = {'base': 80}

    # 1. Side effect penalty
    se = (side_effects or '').lower()
    if not se or se in ('none', 'none reported', 'no side effects', '-'):
        se_penalty = 0
    elif any(w in se for w in _SEVERE_EFFECTS):
        se_penalty = -30
    elif any(w in se for w in _MODERATE_EFFECTS):
        se_penalty = -20
    elif any(w in se for w in _MILD_EFFECTS):
        se_penalty = -10
    else:
        se_penalty = -8   # unknown side effect → light penalty
    score += se_penalty
    breakdown['side_effects'] = se_penalty

    # 2. Reason for switch penalty
    rs = (reason_for_switch or '').lower()
    rs_penalty = 0
    if rs:
        for keyword, penalty in _SWITCH_PENALTY_KEYWORDS.items():
            if keyword in rs:
                rs_penalty = min(rs_penalty, penalty)  # take worst
        if not rs_penalty:
            rs_penalty = -5  # generic switch without clear reason
    breakdown['reason_for_switch'] = rs_penalty
    score += rs_penalty

    # 3. PGx phenotype compatibility
    pgx_lower = (pgx_flag or '').lower()
    if 'poor metabolizer' in pgx_lower:
        pgx_penalty = -25
    elif 'ultra-rapid' in pgx_lower:
        pgx_penalty = -20
    elif 'intermediate' in pgx_lower:
        pgx_penalty = -10
    elif 'rapid metabolizer' in pgx_lower:
        pgx_penalty = -8
    else:
        pgx_penalty = 0
    breakdown['pgx_compatibility'] = pgx_penalty
    score += pgx_penalty

    # 4. DDI conflict penalty
    ddi_penalty = 0
    for conflict in (ddi_conflicts or []):
        sev = (conflict.get('severity', '') or '').lower()
        if 'high' in sev:
            ddi_penalty -= 15
        elif 'warning' in sev or 'moderate' in sev:
            ddi_penalty -= 8
        else:
            ddi_penalty -= 4
    breakdown['ddi_conflicts'] = ddi_penalty
    score += ddi_penalty

    # 5. Remarks sentiment bonus/penalty
    rm = (remarks or '').lower()
    rm_delta = 0
    positive_words = ['excellent','stable','improved','normalised','normalized','good response',
                      'tolerating well','effective','therapeutic','well controlled','no complaints']
    negative_words  = ['poorly','failed','worsened','deteriorat','complications','not responding',
                       'toxic','dangerous','emergency','hospitali']
    if any(w in rm for w in positive_words):
        rm_delta = +15
    elif any(w in rm for w in negative_words):
        rm_delta = -15
    breakdown['remarks_sentiment'] = rm_delta
    score += rm_delta

    # 6. No-switch bonus (drug was not switched away from)
    if not reason_for_switch:
        breakdown['continuity_bonus'] = 5
        score += 5

    score = max(0, min(100, round(score)))

    # Build rationale
    rationale_parts = []
    if se_penalty < 0:
        rationale_parts.append(f"Side effects penalised ({se_penalty}pts: \"{side_effects}\")")
    if rs_penalty < 0:
        rationale_parts.append(f"Switch reason penalised ({rs_penalty}pts: \"{reason_for_switch}\")")
    if pgx_penalty < 0:
        rationale_parts.append(f"Phenotype mismatch penalised ({pgx_penalty}pts)")
    if ddi_penalty < 0:
        rationale_parts.append(f"DDI conflicts penalised ({ddi_penalty}pts)")
    if rm_delta > 0:
        rationale_parts.append("Positive clinical remarks (+15pts)")
    elif rm_delta < 0:
        rationale_parts.append("Negative clinical remarks (-15pts)")
    rationale_parts.append(f"Final score: {score}/100")

    return {
        'score': score,
        'breakdown': breakdown,
        'rationale': ' | '.join(rationale_parts) if rationale_parts else 'No adverse signals — high baseline score.'
    }


def calculate_efficiency_score(
    drug_name: str,
    side_effects: str,
    remarks: str,
    reason_for_switch: str,
    pgx_flag: str,
    ddi_conflicts: list,
) -> dict:
    """
    PUBLIC API: Calculate drug efficiency score (0–100) from clinical signals.

    METHODOLOGY:
    1. Gemini AI interprets clinical language from remarks, side effects,
       switch reasons, phenotype compatibility, and DDI conflicts.
    2. Rule-based engine runs in parallel as cross-check / fallback.
    3. Returns score + full breakdown + rationale text.

    Args:
        drug_name:          Name of the medication
        side_effects:       Reported side effects text
        remarks:            Doctor's clinical remarks
        reason_for_switch:  Why this drug was switched (if applicable)
        pgx_flag:           Phenotype status (e.g. 'Poor Metabolizer')
        ddi_conflicts:      List of DDI dicts with 'severity' key

    Returns:
        { score: int(0-100), breakdown: dict, rationale: str, method: str }
    """
    rule_result = _rule_based_efficiency(
        drug_name, side_effects, remarks, reason_for_switch, pgx_flag, ddi_conflicts
    )

    llm = _get_llm()
    if not llm:
        return {**rule_result, 'method': 'rule_based'}

    ddi_text = '; '.join([
        f"{c.get('drug','?')} ({c.get('severity','?')}): {c.get('effect','?')}"
        for c in (ddi_conflicts or [])
    ]) or 'None'

    prompt_text = (
        "You are a clinical pharmacist scoring medication effectiveness. "
        "Score this drug visit on a scale of 0-100 where:\n"
        "  100 = perfect response, no issues, patient is stable\n"
        "   75 = good response with minor issues\n"
        "   50 = partial response or notable side effects\n"
        "   25 = poor response or significant problems\n"
        "    0 = dangerous failure, patient harmed\n\n"
        f"DRUG: {drug_name}\n"
        f"SIDE EFFECTS REPORTED: {side_effects or 'None'}\n"
        f"DOCTOR REMARKS: {remarks or 'None'}\n"
        f"REASON SWITCHED AWAY: {reason_for_switch or 'N/A — drug was continued'}\n"
        f"GENETIC PHENOTYPE MATCH: {pgx_flag or 'Normal Metabolizer'}\n"
        f"DDI CONFLICTS AT TIME: {ddi_text}\n"
        f"RULE ENGINE PRE-SCORE: {rule_result['score']}/100\n\n"
        "Respond with ONLY a JSON object:\n"
        '{"score": <integer 0-100>, "rationale": "<2 concise sentences explaining the score>"}'
    )

    try:
        response = llm.invoke(prompt_text)
        content = response.content.strip()
        if content.startswith('```'):
            content = content.split('```')[1]
            if content.startswith('json'):
                content = content[4:]
        ai_result = json.loads(content)
        ai_score  = max(0, min(100, int(ai_result.get('score', rule_result['score']))))

        # Blend: 60% AI, 40% rule engine for robustness
        blended = round(0.60 * ai_score + 0.40 * rule_result['score'])

        return {
            'score':     blended,
            'breakdown': rule_result['breakdown'],
            'rationale': ai_result.get('rationale', rule_result['rationale']),
            'ai_score':  ai_score,
            'rule_score': rule_result['score'],
            'method':    'ai_blended'
        }
    except Exception:
        return {**rule_result, 'method': 'rule_based'}
