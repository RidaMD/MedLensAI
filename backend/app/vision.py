import os
import io
import json

# Initialize Gemini
GEMINI_API_KEY = os.environ.get("GEMINI_VISION_API_KEY")

def _get_model(model_name: str = "gemini-1.5-flash"):
    """Lazy-initialize Gemini client to avoid import errors when key is missing."""
    import google.generativeai as genai
    genai.configure(api_key=GEMINI_API_KEY)
    return genai.GenerativeModel(model_name)

def extract_drug_from_image(image_bytes: bytes) -> str:
    """
    Feeds a raw photograph into Gemini Vision API.
    Returns the extracted drug name (lowercase).
    Falls back to 'clopidogrel' demo if no API key.
    """
    if not GEMINI_API_KEY:
        print("[VISION AI FALLBACK] No API Key found. Using demo drug: clopidogrel.")
        return "clopidogrel"
        
    try:
        from PIL import Image
        # Redact PII before processing
        safe_image_bytes = redact_pii_from_image(image_bytes)
        img = Image.open(io.BytesIO(safe_image_bytes))
        model = _get_model()
        
        prompt = (
            "You are an expert clinical pharmacist scanning a prescription pill bottle. "
            "Please read the exact drug or medication written on this bottle. "
            "Respond ONLY with the name of the active drug (e.g., 'Clopidogrel', 'Codeine', 'Amoxicillin'). "
            "Do not include dosage, brand name, or any conversational text. Just the single root drug name."
        )
        
        response = model.generate_content([prompt, img])
        extracted_drug = response.text.strip().replace("'", "").replace('"', '').lower()
        print(f"[VISION AI] Extracted drug: {extracted_drug}")
        return extracted_drug

    except Exception as e:
        print(f"[VISION AI FATAL] Failed to parse image: {str(e)}")
        raise HTTPException_safe(f"Vision AI failed: {str(e)}")

def parse_lab_document(document_text: str) -> dict:
    """
    Consumes raw hospital lab report text and uses Gemini to extract
    structured clinical data compatible with the patient DB schema.
    """
    if not GEMINI_API_KEY:
        print("[VISION AI FALLBACK] Skipping AI Lab sync due to missing key.")
        return {"blood_type": "O-Positive", "allergies": "None", "cyp2c19_status": "Poor Metabolizer"}

    try:
        model = _get_model()
        
        prompt = (
            "You are a clinical database builder. Analyze the following raw hospital lab report text. "
            "Extract any definitive findings regarding Blood Type, Allergies, and specifically CYP2C19 metabolizer status. "
            "Return EXACTLY in this JSON format with no extra text: "
            '{"blood_type": "string or Unknown", "allergies": "string of listed allergies or None", "cyp2c19_status": "Normal Metabolizer or Poor Metabolizer or Ultra-Rapid Metabolizer"} '
            "If the document doesn't mention a field, use 'Unknown' or 'None' as appropriate."
            f"\n\n--- DOCUMENT TEXT ---\n{document_text}"
        )
        
        response = model.generate_content(prompt)
        # Strip markdown code fences if present
        text = response.text.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        return json.loads(text.strip())
        
    except json.JSONDecodeError as e:
        print(f"[VISION AI] JSON parse failed: {str(e)}")
        return {"blood_type": "Unknown", "allergies": "None", "cyp2c19_status": "Normal Metabolizer"}
    except Exception as e:
        print(f"[VISION AI FATAL] Failed to parse lab doc: {str(e)}")
        raise

def HTTPException_safe(msg: str):
    """Returns a RuntimeError since vision.py shouldn't import FastAPI."""
    return RuntimeError(msg)
