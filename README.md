# ClaimReady AI

**Live Demo:** [https://claim-ready-ai.vercel.app](https://claim-ready-ai.vercel.app)  
**Repository:** [https://github.com/Ashmitaman/ClaimReady-Ai](https://github.com/Ashmitaman/ClaimReady-Ai)

ClaimReady AI is a full-stack health insurance claims audit prototype built for hospitals, insurers, and TPAs. It automates document intake, OCR extraction, privacy masking, rule-based compliance evaluation, ABDM NHCX FHIR export, and ReportLab PDF cover-sheet generation.

---

## Features

- **Document Intake & Multipart Processing:** Accepts discharge summaries, itemized bills, policy/ID documents, and diagnostic reports.
- **OCR & Extraction Pipeline:** Extracts structured clinical and billing data using PyMuPDF (`pymupdf`) and Google Gemini (`google-genai`).
- **Privacy Masking:** Automatically masks sensitive patient identifiers before downstream processing.
- **Rules Engine & Scoring:** Evaluates claim packets with fuzzy matching (`rapidfuzz`), computes readiness scores, and supports clerk override recalculations.
- **ABDM NHCX FHIR Export:** Generates standards-aligned export payloads for healthcare claims exchange.
- **PDF Cover Sheet Generation:** Produces audit-ready PDF cover sheets via ReportLab.
- **Interactive Frontend:** Clean web interface served alongside the FastAPI backend.

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic
- **AI & Document Processing:** Google Gemini API (`google-genai`), PyMuPDF (`fitz`/`pymupdf`), RapidFuzz, ReportLab
- **Frontend:** Vanilla HTML, CSS, JavaScript
- **Deployment:** Vercel (Serverless FastAPI via `pyproject.toml`)

---

## Project Structure

```text
ClaimReady-AI/
└── claimready-ai/
    ├── backend/
    │   ├── main.py              # FastAPI entrypoint & REST endpoints
    │   ├── database.py          # Database setup & claim persistence
    │   ├── extractor.py         # Structured data extraction
    │   ├── ocr_service.py       # PDF/document OCR pipeline (PyMuPDF)
    │   ├── privacy_masker.py    # PII masking
    │   ├── rules_engine.py      # Claim evaluation & fuzzy matching (RapidFuzz)
    │   └── scorer.py            # Readiness scoring
    ├── frontend/
    │   ├── index.html           # Web UI
    │   ├── app.py               # Frontend helper
    │   └── static/              # CSS & JavaScript assets
    ├── scripts/                 # Synthetic data generation & verification scripts
    ├── data/                    # Sample/uploaded claim documents
    ├── pyproject.toml           # Vercel entrypoint & Python dependencies
    └── requirements.txt         # Local Python dependencies
