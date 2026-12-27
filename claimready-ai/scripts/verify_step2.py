#!/usr/bin/env python3
"""
Step 2 Verification Script for ClaimReady AI
Executes full Step 2 Pipeline:
  1. Document Intake & Classification (backend/ocr_service.py)
  2. DPDP Act 2023 PII Masking & Deterministic Name Tokenization (backend/privacy_masker.py)
  3. Pydantic Structured Entity Extraction (backend/extractor.py)
Tests against Hero Case: data/synthetic_cases/case_00_mr_sharma/
"""

import sys
import json
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.ocr_service import process_documents
from backend.privacy_masker import mask_claim_documents
from backend.extractor import extract_claim_entities, ClaimExtractionResult

def verify_step2():
    print("=" * 70)
    print("ClaimReady AI - Step 2 Pipeline Verification (Case 00: Mr. Sharma)")
    print("=" * 70)

    hero_case_dir = PROJECT_ROOT / "data" / "synthetic_cases" / "case_00_mr_sharma"
    assert hero_case_dir.exists(), f"Hero case directory missing: {hero_case_dir}"

    pdf_files = sorted([str(p) for p in hero_case_dir.glob("*.pdf")])
    assert len(pdf_files) == 4, f"Expected 4 PDFs in hero case, found {len(pdf_files)}"

    print(f"\n[Step 2.1] Document Intake & OCR ({len(pdf_files)} PDFs)...")
    raw_pages = process_documents(pdf_files)
    assert len(raw_pages) >= 4, f"Expected >= 4 structured pages, got {len(raw_pages)}"

    for p in raw_pages:
        print(f"  -> File: {p['doc_name']:24s} | Type: {p['doc_type']:18s} | Page: {p['page']} | Text chars: {len(p['text']):4d}")

    # Verify classification
    classified_types = {p["doc_type"] for p in raw_pages}
    assert "discharge_summary" in classified_types, "Discharge summary not classified!"
    assert "itemized_bill" in classified_types, "Itemized bill not classified!"
    assert "diagnostic_report" in classified_types, "Diagnostic report not classified!"
    print("  [OK] Document Classification verified.")

    print("\n[Step 2.2] DPDP Act 2023 PII Masking & Name Tokenization...")
    masking_result = mask_claim_documents(raw_pages)
    masked_docs = masking_result["masked_documents"]
    redaction_counts = masking_result["redaction_counts"]
    name_token_map = masking_result["name_token_map"]

    print("  Redaction Summary:")
    for k, v in redaction_counts.items():
        print(f"    - {k:12s}: {v}")
    print("\n  Reversible Name Token Mapping (In-Memory):")
    for token, original_name in name_token_map.items():
        print(f"    - {token:16s} -> {original_name}")

    # Assert distinct name tokenization for name mismatch detection
    assert len(name_token_map) >= 2, f"Expected at least 2 distinct tokens, found {len(name_token_map)}"
    tokens_values = list(name_token_map.values())
    assert any("Rakesh Kumar Sharma" in n for n in tokens_values), "'Rakesh Kumar Sharma' missing from token map"
    assert any("R.K. Sharma" in n for n in tokens_values), "'R.K. Sharma' missing from token map"
    print("  [OK] Proved: 'Rakesh Kumar Sharma' and 'R.K. Sharma' received distinct tokens.")

    # Check Aadhaar masking in text
    all_masked_text = "\n".join(d["text"] for d in masked_docs)
    assert "XXXX-XXXX-9912" in all_masked_text, "Aadhaar number was not masked with expected format!"
    assert "Rakesh Kumar Sharma" not in all_masked_text, "Unmasked name 'Rakesh Kumar Sharma' leaked into text!"
    print("  [OK] Proved: Direct PII (Aadhaar & raw names) redacted from outgoing text.")

    print("\n[Step 2.3] Structured Pydantic Extraction (backend/extractor.py)...")
    extraction: ClaimExtractionResult = extract_claim_entities(masked_docs)

    print("\n--- Extracted Claim Entities (JSON Preview) ---")
    print(json.dumps(extraction.model_dump(), indent=2))
    print("----------------------------------------------")

    # Assertions on Extracted Clinical & Billing Data
    assert extraction.clinical_record is not None, "Clinical record not extracted!"
    assert "pneumonia" in extraction.clinical_record.primary_diagnosis.lower(), f"Diagnosis '{extraction.clinical_record.primary_diagnosis}' does not contain 'Pneumonia'"
    assert extraction.clinical_record.icd10_code == "J18.9", f"Expected ICD-10 J18.9, got {extraction.clinical_record.icd10_code}"

    # Verify symptom_onset_duration is null/missing
    print("\n[Audit Checks]")
    print(f"  1. Symptom Onset Duration: {extraction.clinical_record.symptom_onset_duration}")
    assert extraction.clinical_record.symptom_onset_duration is None, (
        f"Expected symptom_onset_duration to be None, got: {extraction.clinical_record.symptom_onset_duration}"
    )
    print("     [PASS] Correctly detected missing symptom onset duration.")

    # Verify comorbidities_documented is null/empty
    print(f"  2. Comorbidities Documented: {extraction.clinical_record.comorbidities_documented}")
    assert not extraction.clinical_record.comorbidities_documented, (
        f"Expected comorbidities to be None or empty, got: {extraction.clinical_record.comorbidities_documented}"
    )
    print("     [PASS] Correctly detected omitted comorbidities.")

    # Verify Chest X-Ray billed without attached report
    xray_finding = None
    cbc_finding = None
    for r in extraction.diagnostic_reports:
        if "x-ray" in r.test_name.lower():
            xray_finding = r
        elif "complete blood count" in r.test_name.lower() or "cbc" in r.test_name.lower():
            cbc_finding = r

    print(f"  3. Diagnostic Reports Evaluated: {len(extraction.diagnostic_reports)}")
    if cbc_finding:
        print(f"     - CBC Finding: Report Attached = {cbc_finding.report_attached}")
        assert cbc_finding.report_attached is True, "Expected CBC report to be attached (True)!"
        print("     [PASS] CBC report correctly identified as attached.")

    assert xray_finding is not None, "Chest X-Ray not found in diagnostic findings list!"
    print(f"     - Chest X-Ray Finding: Report Attached = {xray_finding.report_attached}")
    assert xray_finding.report_attached is False, (
        f"Expected Chest X-Ray report_attached to be False, got: {xray_finding.report_attached}"
    )
    print("     [PASS] Chest X-Ray correctly flagged as billed without an attached report.")

    # Verify Total Billed Amount is ₹68,400
    print(f"  4. Total Billed Amount: Rs. {extraction.total_billed_amount:,.2f}")
    assert extraction.total_billed_amount == 68400.0, f"Expected 68400.0, got {extraction.total_billed_amount}"
    print("     [PASS] Total billed amount matches Rs. 68,400.")

    print("\n" + "=" * 70)
    print("STEP 2 VERIFICATION COMPLETE: ALL CHECKS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    verify_step2()
