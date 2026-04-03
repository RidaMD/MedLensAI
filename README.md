# MedLensAI
**Pharmacogenomics (PGx) Clinical Decision Support System**

MedLensAI is a cutting-edge clinical decision support tool designed to eliminate medical errors by ensuring medications align securely with a patient's genetic profile.

## Key Features
*   **Agentic AI Engine**: Autonomously scrapes **CPIC**, **PharmGKB**, and **OpenFDA** to keep local drug safety rules 100% up-to-date.
*   **Doctor's Portal**: A robust prescribing dashboard evaluating Drug-Drug and Drug-Gene interactions.
*   **Cost-Optimization**: Recommends the safest, most cost-effective generic alternatives based on metabolic pathways.
*   **The Genome Passport**: An encrypted QR Code acting as a disaster-proof offline medical tag.
*   **Patient Safety Net**: Real-time SMS notifications via Twilio whenever a medical provider accesses their records (Offline PWA Sync enabled).

## Phased Development Strategy
1. **Phase 1 (The Core MVP)**: PostgreSQL, FastAPI, React rules engine.
2. **Phase 2 (Offline & Passport)**: PWA offline caching, encrypted QR payload generation.
3. **Phase 3 (The Safety Net)**: Agentic AI web-scraper, LLM Vision OCR, SMS Text triggers.
4. **Phase 4 (The "Wow" Phase)**: The UI polish—sliding Alternative Drug Carousels, interactive Medication Timelines, and Voice-to-Text Transcriptions.

## Tech Stack
*   **Frontend**: React (Vite) configured as an Offline Progressive Web App (PWA).
*   **Backend**: Python (FastAPI, SQLAlchemy, Langchain).
*   **Database**: PostgreSQL.
