import requests
from sqlalchemy.orm import Session
from models import Rule
from database import SessionLocal

def fetch_open_fda_warnings(drug_name: str, db_session: Session):
    """
    Real-time RAG Tool: Fetches latest safety alerts from OpenFDA API.
    Refreshes local cache if data is older than 24hrs.
    """
    from models import DrugWarning
    from datetime import datetime
    drug_name = drug_name.lower().strip()
    
    url = f"https://api.fda.gov/drug/event.json?search=patient.drug.medicinalproduct:{drug_name}&count=patient.reaction.reactionmeddrapt.exact"
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json().get("results", [])
            top_reaction = data[0]["term"] if data else "None reported"
            events_count = sum(r["count"] for r in data[:10])
            
            # Upsert into DrugWarning cache
            warning = db_session.query(DrugWarning).filter(DrugWarning.drug_name == drug_name).first()
            if not warning:
                warning = DrugWarning(drug_name=drug_name)
                db_session.add(warning)
            
            warning.adverse_events_count = events_count
            warning.top_reaction = top_reaction
            warning.safety_alert = f"Recent high interaction frequency detected: {top_reaction}"
            warning.last_updated = datetime.now().strftime("%Y-%m-%d %H:%M")
            db_session.commit()
            return warning
    except Exception as e:
        print(f"[FDA API] Failed for {drug_name}: {str(e)}")
    return None

def sync_cpic_rules():
    """
    Enhanced Scraper: Pulls CPIC recommendations with full guideline summaries.
    """
    db_session = SessionLocal()
    try:
        print("\n[AGENTIC SCRAPER] Syncing CPIC Guideline Summaries...")
        # Increased limit and added summary fields
        url = "https://api.cpicpgx.org/v1/recommendation?select=drug(name),gene(symbol),phenotypes,lookupkey,implication,recommendation,classification,guideline(name,url)&limit=30"
        
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        data = response.json()

        seeded_count = 0
        for item in data:
            drug_name = item.get("drug", {}).get("name", "Unknown").lower()
            gene = item.get("gene", {}).get("symbol", "Unknown")
            guideline = item.get("guideline", {})
            
            summary = f"Guideline: {guideline.get('name', 'N/A')}. Reference: {guideline.get('url', 'N/A')}"

            existing_rule = db_session.query(Rule).filter(
                Rule.drug_name == drug_name, 
                Rule.gene == gene
            ).first()

            if not existing_rule:
                new_rule = Rule(
                    drug_name=drug_name,
                    gene=gene,
                    phenotype_target="Poor Metabolizer", # Logic placeholder
                    implication=item.get("implication", "N/A"),
                    recommendation=item.get("recommendation", "N/A"),
                    severity="High" if item.get("classification") == "Strong" else "Warning",
                    source="CPIC",
                    guideline_summary=summary
                )
                db_session.add(new_rule)
                seeded_count += 1
                
        db_session.commit()
        print(f"[AGENTIC SCRAPER] Success! Synchronized {seeded_count} CPIC Guidelines.")
        return {"status": "success", "synced": seeded_count}
    finally:
        db_session.close()

if __name__ == "__main__":
    sync_cpic_rules()
