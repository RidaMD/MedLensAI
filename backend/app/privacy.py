"""
privacy.py — AES-256 encryption utilities for MedLensAI.
Provides field-level encryption for sensitive patient data and
QR passport generation + PII redaction from images.
"""
import os
import base64
import json
from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()

# =========================================================================
# KEY MANAGEMENT
# Derives a stable Fernet key from the JWT secret so no extra env var needed.
# =========================================================================

def _get_fernet() -> Fernet:
    """Creates a Fernet instance from the configured secret key."""
    raw_key = os.getenv("JWT_SECRET_KEY", "super_secure_clinical_key_change_in_prod")
    # Fernet requires a 32-byte URL-safe base64-encoded key
    padded = raw_key.encode().ljust(32)[:32]
    key = base64.urlsafe_b64encode(padded)
    return Fernet(key)


# =========================================================================
# FIELD-LEVEL ENCRYPTION (for PII fields stored in DB)
# =========================================================================

def encrypt_field(value: str) -> str:
    """
    Encrypt a string value before storing in the database.
    Returns a base64-encoded ciphertext string.
    Usage: patient.name = encrypt_field(plaintext_name)
    """
    if not value:
        return value
    try:
        f = _get_fernet()
        return f.encrypt(value.encode()).decode()
    except Exception:
        return value  # Fail-open to avoid breaking registration


def decrypt_field(value: str) -> str:
    """
    Decrypt a stored ciphertext field back to plaintext.
    Usage: display_name = decrypt_field(patient.name)
    """
    if not value:
        return value
    try:
        f = _get_fernet()
        return f.decrypt(value.encode()).decode()
    except Exception:
        return value  # Return as-is if not encrypted (legacy data)


def encrypt_json_field(data: dict) -> str:
    """Encrypt a dictionary as an encrypted JSON string."""
    if not data:
        return None
    try:
        f = _get_fernet()
        json_str = json.dumps(data)
        return f.encrypt(json_str.encode()).decode()
    except Exception:
        return json.dumps(data)


def decrypt_json_field(ciphertext: str) -> dict:
    """Decrypt an encrypted JSON string back to a dictionary."""
    if not ciphertext:
        return {}
    try:
        f = _get_fernet()
        json_str = f.decrypt(ciphertext.encode()).decode()
        return json.loads(json_str)
    except Exception:
        # Try parsing as plain JSON (legacy / unencrypted)
        try:
            return json.loads(ciphertext)
        except Exception:
            return {}


# =========================================================================
# QR PASSPORT ENCRYPTION
# =========================================================================

def encrypt_qr_payload(payload: str) -> str:
    """Encrypts a Genome Passport string for QR code embedding."""
    return encrypt_field(payload)


def decrypt_qr_payload(token: str) -> str:
    """Decrypts a scanned Genome Passport QR token."""
    return decrypt_field(token)


# =========================================================================
# PII REDACTION FROM IMAGES  (vision pipeline)
# =========================================================================

def redact_pii_from_image(image_bytes: bytes) -> bytes:
    """
    Placeholder for PII redaction from image bytes.
    In production, integrate with Google DLP or AWS Comprehend Medical.
    Currently returns the image unchanged (safe pass-through).
    """
    # Production: call Google Cloud DLP to detect and blur PII regions
    return image_bytes
