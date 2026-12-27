"""ClaimReady AI - FastAPI Main Application Server
Exposes REST endpoints for hospital claims audit, synthetic case intake,
multipart file processing, clerk overrides recalculation, ABDM NHCX FHIR export,
and ReportLab PDF cover sheet generation.
"""

import os
import io
import json
import shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from backend.ocr_service import process_documents
from backend.privacy_masker import mask_claim_documents
from backend.extractor import extract_claim_entities, ClaimExtractionResult
from backend.rules_engine import evaluate_claim_packet, RuleEvaluationResult
from backend.scorer import calculate_readiness_score, ScoringResult
import backend.database as db

app = FastAPI(
    title="ClaimReady AI",
    description="Automated Pre-Submission Insurance Claim Audit Engine for Indian Hospitals",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SYNTHETIC_DIR = PROJECT_ROOT / "data" / "synthetic_cases"
MANIFEST_PATH = SYNTHETIC_DIR / "manifest.json"

# Helper for IST timestamp (+05:30)
def get_ist_timestamp() -> str:
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist).isoformat()


# ----------------------------------------------------------------------
# Request & Response Schemas
# ----------------------------------------------------------------------

class RecalculateRequest(BaseModel):
    clerk_id: str = Field(default="CLERK_01", description="Identifier of the hospital billing clerk")
    clerk_overrides: Dict[str, Any] = Field(
        default_factory=dict,
        description="Dictionary of overrides: name_match_confirmed, attached_xray_confirmed, clinical_duration_override, comorbidities_override, resolved_rules"
    )

class ApprovalRequest(BaseModel):
    clerk_id: str = Field(default="SUPERVISOR_01")
    approval_notes: Optional[str] = Field(default="Audited and approved for cashless submission")


# ----------------------------------------------------------------------
# Core Audit Pipeline Runner
# ----------------------------------------------------------------------

def run_audit_pipeline(
    case_id: str,
    file_paths: List[str],
    tpa_name: str = "General IRDAI",
    clerk_overrides: Optional[Dict[str, Any]] = None,
    clerk_id: str = "SYSTEM"
) -> Dict[str, Any]:
    """Runs OCR -> DPDP PII Masking -> Structured Extraction -> Rules Engine -> Scorer -> SQLite."""
    # 1. OCR & Intake
    pages = process_documents(file_paths)
    if not pages:
        raise HTTPException(status_code=400, detail="No readable content extracted from documents")

    # 2. DPDP Act 2023 Local PII Masking
    masking_result = mask_claim_documents(pages)
    masked_docs = masking_result["masked_documents"]
    name_token_map = masking_result["name_token_map"]
    redaction_counts = masking_result["redaction_counts"]

    # 3. Pydantic Structured Extraction
    extraction: ClaimExtractionResult = extract_claim_entities(masked_docs)

    # 4. Rules Engine Evaluation
    rule_res: RuleEvaluationResult = evaluate_claim_packet(
        extraction=extraction,
        name_token_map=name_token_map,
        tpa_name=tpa_name,
        clerk_overrides=clerk_overrides
    )

    # 5. Readiness Scoring
    scoring: ScoringResult = calculate_readiness_score(rule_res)

    # Determine patient label
    patient_label = "PATIENT_UNKNOWN"
    if extraction.patient_identities:
        token = extraction.patient_identities[0].name_token
        patient_label = name_token_map.get(token, token)

    # 6. Save to SQLite
    saved_case = db.save_case(
        case_id=case_id,
        patient_label=patient_label,
        tpa_name=tpa_name,
        initial_score=scoring.initial_score,
        current_score=scoring.current_score,
        status="READY" if scoring.risk_band == "READY" else "PENDING_REVIEW",
        extracted_data=extraction.model_dump(),
        violations_data=rule_res.model_dump(),
        overrides_data=clerk_overrides or {},
        clerk_id=clerk_id
    )

    return {
        "case_id": case_id,
        "patient_label": patient_label,
        "tpa_name": tpa_name,
        "scoring": scoring.model_dump(),
        "violations": [v.model_dump() for v in rule_res.violations],
        "pre_answered_queries": [q.model_dump() for q in rule_res.pre_answered_queries],
        "extraction": extraction.model_dump(),
        "name_token_map": name_token_map,
        "redaction_counts": redaction_counts,
        "audit_status": saved_case["status"]
    }


# ----------------------------------------------------------------------
# API Endpoints
# ----------------------------------------------------------------------

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "ClaimReady AI Backend",
        "timestamp": get_ist_timestamp()
    }


@app.get("/cases/synthetic")
def list_synthetic_cases():
    """Returns available benchmark cases from manifest.json."""
    if not MANIFEST_PATH.exists():
        raise HTTPException(status_code=404, detail="Synthetic cases manifest not found")
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


@app.post("/analyze/synthetic/{case_id}")
def analyze_synthetic_case(case_id: str, tpa: Optional[str] = None):
    """Executes full audit pipeline on a synthetic case folder."""
    case_folder = SYNTHETIC_DIR / case_id
    if not case_folder.exists() or not case_folder.is_dir():
        raise HTTPException(status_code=404, detail=f"Case folder '{case_id}' not found")

    pdf_files = sorted([str(p) for p in case_folder.glob("*.pdf")])
    if not pdf_files:
        raise HTTPException(status_code=400, detail=f"No PDF claim files in '{case_id}'")

    # Read default TPA from manifest if not provided
    selected_tpa = tpa or "General IRDAI"
    if MANIFEST_PATH.exists():
        with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        for c in manifest.get("cases", []):
            if c.get("case_id") == case_id:
                selected_tpa = tpa or c.get("tpa", "General IRDAI")
                break

    return run_audit_pipeline(
        case_id=case_id,
        file_paths=pdf_files,
        tpa_name=selected_tpa,
        clerk_id="SYSTEM"
    )


@app.post("/analyze/upload")
async def analyze_uploaded_claim(
    tpa_name: str = Form("General IRDAI"),
    files: List[UploadFile] = File(...)
):
    """Accepts multipart uploaded claim documents and audits the dossier."""
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    upload_dir = PROJECT_ROOT / "data" / "uploads" / datetime.now().strftime("%Y%m%d_%H%M%S")
    upload_dir.mkdir(parents=True, exist_ok=True)

    saved_paths = []
    try:
        for uf in files:
            dest_file = upload_dir / uf.filename
            with open(dest_file, "wb") as buffer:
                shutil.copyfileobj(uf.file, buffer)
            saved_paths.append(str(dest_file))

        case_id = f"upload_{upload_dir.name}"
        result = run_audit_pipeline(
            case_id=case_id,
            file_paths=saved_paths,
            tpa_name=tpa_name,
            clerk_id="UPLOAD_USER"
        )
        return result
    finally:
        pass


@app.post("/cases/{case_id}/recalculate")
def recalculate_case_with_overrides(case_id: str, payload: RecalculateRequest):
    """Recomputes rules and readiness score after clerk applies overrides."""
    case_record = db.get_case(case_id)
    if not case_record:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found in database")

    extraction_dict = case_record["extracted_data"]
    extraction = ClaimExtractionResult.model_validate(extraction_dict)
    tpa_name = case_record["tpa_name"]

    # Re-evaluate rules with clerk overrides
    name_token_map = {ident["name_token"]: case_record["patient_label"] for ident in extraction_dict.get("patient_identities", [])}
    rule_res = evaluate_claim_packet(
        extraction=extraction,
        name_token_map=name_token_map,
        tpa_name=tpa_name,
        clerk_overrides=payload.clerk_overrides
    )

    # Re-calculate readiness score
    scoring = calculate_readiness_score(rule_res)

    # Persist overrides to SQLite
    updated = db.record_override(
        case_id=case_id,
        overrides=payload.clerk_overrides,
        new_score=scoring.current_score,
        new_violations=rule_res.model_dump(),
        clerk_id=payload.clerk_id
    )

    return {
        "case_id": case_id,
        "patient_label": case_record["patient_label"],
        "tpa_name": tpa_name,
        "scoring": scoring.model_dump(),
        "violations": [v.model_dump() for v in rule_res.violations],
        "pre_answered_queries": [q.model_dump() for q in rule_res.pre_answered_queries],
        "applied_overrides": payload.clerk_overrides,
        "audit_logs": db.get_audit_logs(case_id)
    }


@app.post("/cases/{case_id}/approve")
def approve_claim(case_id: str, payload: ApprovalRequest):
    """Records final human-in-the-loop clerk approval."""
    case_record = db.get_case(case_id)
    if not case_record:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")

    updated = db.approve_case(case_id, clerk_id=payload.clerk_id)
    return {
        "case_id": case_id,
        "status": updated["status"],
        "approved_by": payload.clerk_id,
        "updated_at": updated["updated_at"],
        "audit_logs": db.get_audit_logs(case_id)
    }


# ----------------------------------------------------------------------
# Export 1: ABDM NHCX-Aligned FHIR R4 ClaimBundle JSON
# ----------------------------------------------------------------------

@app.get("/cases/{case_id}/export/nhcx")
def export_nhcx_fhir_bundle(case_id: str):
    """Exports ABDM NHCX compliant FHIR R4 ClaimBundle JSON."""
    case_record = db.get_case(case_id)
    if not case_record:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")

    ext = case_record["extracted_data"]
    clin = ext.get("clinical_record") or {}
    items = ext.get("billing_items") or []
    tot = ext.get("total_billed_amount") or 0.0

    now_ist = get_ist_timestamp()
    patient_id = f"patient-{case_id}"
    claim_id = f"claim-{case_id}"
    condition_id = f"condition-{case_id}"

    bundle = {
        "resourceType": "Bundle",
        "id": f"nhcx-bundle-{case_id}",
        "meta": {
            "versionId": "1",
            "lastUpdated": now_ist,
            "profile": [
                "https://nrces.in/ndhm/fhir/r4/StructureDefinition/ClaimBundle"
            ]
        },
        "identifier": {
            "system": "https://abdm.gov.in/nhcx/claim-id",
            "value": f"NHCX-{case_id.upper()}"
        },
        "type": "collection",
        "timestamp": now_ist,
        "entry": [
            # 1. Patient Resource
            {
                "fullUrl": f"urn:uuid:{patient_id}",
                "resource": {
                    "resourceType": "Patient",
                    "id": patient_id,
                    "meta": {
                        "profile": ["https://nrces.in/ndhm/fhir/r4/StructureDefinition/Patient"]
                    },
                    "name": [{"text": case_record["patient_label"]}],
                    "gender": "male"
                }
            },
            # 2. Condition Resource
            {
                "fullUrl": f"urn:uuid:{condition_id}",
                "resource": {
                    "resourceType": "Condition",
                    "id": condition_id,
                    "code": {
                        "coding": [
                            {
                                "system": "http://hl7.org/fhir/sid/icd-10",
                                "code": clin.get("icd10_code", "J18.9"),
                                "display": clin.get("primary_diagnosis", "Pneumonia")
                            }
                        ],
                        "text": clin.get("primary_diagnosis", "Pneumonia")
                    },
                    "subject": {"reference": f"urn:uuid:{patient_id}"}
                }
            },
            # 3. Claim Resource
            {
                "fullUrl": f"urn:uuid:{claim_id}",
                "resource": {
                    "resourceType": "Claim",
                    "id": claim_id,
                    "meta": {
                        "profile": ["https://nrces.in/ndhm/fhir/r4/StructureDefinition/Claim"]
                    },
                    "status": "active",
                    "type": {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/claim-type",
                                "code": "institutional"
                            }
                        ]
                    },
                    "use": "claim",
                    "patient": {"reference": f"urn:uuid:{patient_id}"},
                    "insurer": {"display": case_record["tpa_name"]},
                    "total": {
                        "value": tot,
                        "currency": "INR"
                    },
                    "diagnosis": [
                        {
                            "sequence": 1,
                            "diagnosisReference": {"reference": f"urn:uuid:{condition_id}"}
                        }
                    ],
                    "item": [
                        {
                            "sequence": idx,
                            "productOrService": {"text": itm.get("description", "Service")},
                            "unitPrice": {"value": itm.get("amount_inr", 0.0), "currency": "INR"},
                            "net": {"value": itm.get("amount_inr", 0.0), "currency": "INR"}
                        }
                        for idx, itm in enumerate(items, 1)
                    ]
                }
            }
        ]
    }

    return bundle


# ----------------------------------------------------------------------
# Export 2: Downloadable TPA Pre-Submission Cover Sheet PDF
# ----------------------------------------------------------------------

@app.get("/cases/{case_id}/export/cover-sheet")
def export_cover_sheet_pdf(case_id: str):
    """Generates and streams a ReportLab TPA Pre-Submission Audit Cover Sheet PDF."""
    case_record = db.get_case(case_id)
    if not case_record:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")

    ext = case_record["extracted_data"]
    clin = ext.get("clinical_record") or {}
    score_val = case_record["current_score"]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(name="TitleH", fontName="Helvetica-Bold", fontSize=14, leading=17, textColor=colors.HexColor("#1A365D"), alignment=1)
    sub_style = ParagraphStyle(name="SubH", fontName="Helvetica", fontSize=9, leading=12, alignment=1)
    sec_style = ParagraphStyle(name="SecH", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=colors.HexColor("#2B6CB0"), spaceBefore=6, spaceAfter=4)
    cell_style = ParagraphStyle(name="Cell", fontName="Helvetica", fontSize=7.5, leading=9.5)
    cell_bold = ParagraphStyle(name="CellB", fontName="Helvetica-Bold", fontSize=7.5, leading=9.5)

    story = [
        Paragraph("APOLLO SPECTRA SPECIALITY HOSPITALS", title_style),
        Paragraph("TPA PRE-SUBMISSION CLAIM AUDIT COVER SHEET (IRDAI COMPLIANT)", sub_style),
        Spacer(1, 4),
        HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1A365D"), spaceBefore=2, spaceAfter=8)
    ]

    # Meta Block
    status_text = "READY TO SUBMIT (LOW RISK)" if score_val >= 85 else "ACTION REQUIRED (REVIEW PENDING)"
    meta_table_data = [
        [
            Paragraph("<b>Case ID:</b>", cell_bold), Paragraph(case_id, cell_style),
            Paragraph("<b>Claim Readiness Score:</b>", cell_bold), Paragraph(f"<b>{score_val} / 100 ({status_text})</b>", cell_bold)
        ],
        [
            Paragraph("<b>Patient Name:</b>", cell_bold), Paragraph(case_record["patient_label"], cell_style),
            Paragraph("<b>TPA / Sponsor:</b>", cell_bold), Paragraph(case_record["tpa_name"], cell_style)
        ],
        [
            Paragraph("<b>Diagnosis (ICD-10):</b>", cell_bold), Paragraph(f"{clin.get('primary_diagnosis', 'N/A')} ({clin.get('icd10_code', 'N/A')})", cell_style),
            Paragraph("<b>Total Claim Amount:</b>", cell_bold), Paragraph(f"Rs. {ext.get('total_billed_amount', 0):,.2f}", cell_bold)
        ],
        [
            Paragraph("<b>Audit Status:</b>", cell_bold), Paragraph(case_record["status"], cell_style),
            Paragraph("<b>Timestamp:</b>", cell_bold), Paragraph(get_ist_timestamp()[:19].replace("T", " "), cell_style)
        ]
    ]
    meta_table = Table(meta_table_data, colWidths=[110, 150, 130, 130])
    meta_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#CBD5E0")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#EDF2F7")),
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor("#EDF2F7")),
        ('BACKGROUND', (2,0), (2,-1), colors.HexColor("#EDF2F7")),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # Pre-Answered TPA Queries Table
    story.append(Paragraph("PRE-ANSWERED TPA QUERIES & GROUNDED EVIDENCE CITATIONS", sec_style))
    queries_data = [
        [
            Paragraph("<b>Query ID</b>", cell_bold),
            Paragraph("<b>Anticipated TPA Clarification</b>", cell_bold),
            Paragraph("<b>Grounded Pre-Submission Response</b>", cell_bold),
            Paragraph("<b>Status</b>", cell_bold)
        ]
    ]

    for q in case_record["violations_data"].get("pre_answered_queries", []):
        st_color = colors.HexColor("#276749") if "RESOLVED" in q["status"] or q["status"] == "ANSWERED" else colors.HexColor("#C53030")
        queries_data.append([
            Paragraph(q["query_id"], cell_style),
            Paragraph(q["typical_tpa_query"], cell_style),
            Paragraph(f"{q['pre_submission_answer']}<br/><i>Cite: {q.get('evidence_citation', 'LIS/PACS')}</i>", cell_style),
            Paragraph(f"<b>{q['status']}</b>", ParagraphStyle(name="QSt", parent=cell_bold, textColor=st_color))
        ])

    q_table = Table(queries_data, colWidths=[65, 175, 210, 70])
    q_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#1A365D")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#CBD5E0")),
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1A365D")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(q_table)
    story.append(Spacer(1, 14))

    # Signoff Block
    sign_table_data = [
        [
            Paragraph("<b>Audited By:</b> Automated ClaimReady Engine v1.0", cell_style),
            Paragraph("<b>Human-in-the-Loop Sign-off:</b><br/>Authorized Medical Claim Desk Clerk<br/>Apollo Spectra Speciality Hospitals", cell_style)
        ]
    ]
    sign_table = Table(sign_table_data, colWidths=[260, 260])
    story.append(sign_table)

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=claim_{case_id}_coversheet.pdf"}
    )
    import fitz
from pathlib import Path
from fastapi import HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse

SYNTHETIC_CASES_DIR = Path(__file__).resolve().parent.parent / "data" / "synthetic_cases"

@app.get("/cases/{case_id}/documents")
def list_case_documents(case_id: str):
    case_dir = SYNTHETIC_CASES_DIR / Path(case_id).name
    if not case_dir.exists():
        return {"documents": []}
    pdfs = sorted([f.name for f in case_dir.iterdir() if f.suffix.lower() == ".pdf"])
    return {"documents": pdfs}

@app.get("/cases/{case_id}/documents/{filename}")
def get_case_document(case_id: str, filename: str):
    pdf_path = SYNTHETIC_CASES_DIR / Path(case_id).name / Path(filename).name
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Document not found")
    return FileResponse(str(pdf_path), media_type="application/pdf")

@app.get("/cases/{case_id}/locate")
def locate_text_in_pdf(
    case_id: str,
    doc: str = Query(...),
    terms: str = Query(...),
):
    pdf_path = SYNTHETIC_CASES_DIR / Path(case_id).name / Path(doc).name
    if not pdf_path.exists() or pdf_path.suffix.lower() != ".pdf":
        return {"found": False, "page": 1}

    search_list = [t.strip() for t in terms.split(",") if t.strip()]
    try:
        document = fitz.open(str(pdf_path))
        for page_idx in range(len(document)):
            page = document[page_idx]
            pw, ph = page.rect.width, page.rect.height
            for term in search_list:
                rects = page.search_for(term)
                if rects:
                    r = rects[0]
                    for extra in rects[1:3]:
                        if abs(extra.y0 - r.y0) < 28:
                            r |= extra
                    x0 = max(4.0, r.x0 - 10)
                    y0 = max(4.0, r.y0 - 6)
                    x1 = min(pw - 4.0, r.x1 + 50)
                    y1 = min(ph - 4.0, r.y1 + 6)
                    return {
                        "found": True,
                        "page": page_idx + 1,
                        "num_pages": len(document),
                        "matched_term": term,
                        "box": {
                            "left": f"{(x0 / pw) * 100:.2f}%",
                            "top": f"{(y0 / ph) * 100:.2f}%",
                            "width": f"{((x1 - x0) / pw) * 100:.2f}%",
                            "height": f"{((y1 - y0) / ph) * 100:.2f}%",
                        },
                    }
        return {"found": False, "page": 1, "num_pages": len(document)}
    except Exception as exc:
        return {"found": False, "page": 1, "error": str(exc)}

@app.get("/doctor-signoff/{case_id}", response_class=HTMLResponse)
def doctor_mobile_signoff_page(case_id: str, issue: str = "Missing Report / Symptom Duration"):
    safe_case = Path(case_id).name
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Doctor Quick Sign-Off — {safe_case}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #03045E; color: #082f36; padding: 18px; margin: 0; }}
    .card {{ max-width: 440px; margin: 20px auto; background: #fff; border-radius: 16px; padding: 22px; box-shadow: 0 12px 30px rgba(3,4,94,0.25); }}
    .tag {{ display: inline-block; background: #CAF0F8; color: #03045E; font-size: 12px; font-weight: 700; padding: 4px 10px; border-radius: 6px; border: 1px solid #90E0EF; }}
    h2 {{ margin: 10px 0 6px; font-size: 20px; color: #03045E; }}
    p {{ color: #475569; font-size: 14px; line-height: 1.5; }}
    .box {{ background: #F8FAFC; border: 1px solid #CAF0F8; border-radius: 10px; padding: 12px; margin: 14px 0; font-size: 14px; }}
    input {{ width: 100%; box-sizing: border-box; padding: 11px; border: 1px solid #cbd5e1; border-radius: 9px; margin: 6px 0 14px; font-size: 15px; }}
    button {{ width: 100%; padding: 14px; border: 1px solid #90E0EF; border-radius: 11px; background: linear-gradient(135deg, #CAF0F8 0%, #90E0EF 100%); color: #03045E; font-size: 16px; font-weight: 800; cursor: pointer; transition: all 0.15s ease; }}
    button:hover {{ background: linear-gradient(135deg, #90E0EF 0%, #48CAE4 100%); }}
    .done {{ display: none; background: #CAF0F8; color: #03045E; border: 1px solid #90E0EF; padding: 14px; border-radius: 10px; font-weight: 700; text-align: center; margin-top: 12px; }}
  </style>
</head>
<body>
  <div class="card">
    <span class="tag">CLAIMREADY AI · DUTY DOCTOR ATTESTATION</span>
    <h2>Quick Discharge Sign-Off</h2>
    <p>Patient Dossier: <strong>{safe_case}</strong><br>Requested by Discharge Desk to clear IRDAI 3-hour cashless window.</p>
    <div class="box"><strong>Pending Item:</strong><br>{issue}</div>
    <label><strong>Confirm Symptom Onset / Clinical Note:</strong></label>
    <input id="note" value="Acute fever & cough for 4 days; signed diagnostic report verified." />
    <label><strong>Doctor Name / Reg No:</strong></label>
    <input id="doc" value="Dr. A. Mehta (Reg #DMC-49201)" />
    <button id="btn" onclick="submitSignOff()">&#10003; Confirm &amp; Sign Off Now</button>
    <div id="done" class="done">&#10003; Signed &amp; Synced to Discharge Desk! You can close this tab.</div>
  </div>
  <script>
    async function submitSignOff() {{
      const note = document.getElementById('note').value;
      await fetch('/cases/{safe_case}/recalculate', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{
          overrides: {{
            identity_confirmed: true,
            xray_attached: true,
            diagnostic_report_attached: true,
            symptom_onset_duration: note,
            comorbidities_documented: "Verified by Duty Doctor"
          }}
        }})
      }});
      document.getElementById('btn').style.display = 'none';
      document.getElementById('done').style.display = 'block';
    }}
  </script>
</body>
</html>"""

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")

@app.get("/")
def serve_frontend():
    return FileResponse(str(FRONTEND_DIR / "index.html"))
