#!/usr/bin/env python3
"""
Step 3 Verification Script for ClaimReady AI
Tests:
  1. FastAPI Server Health & Synthetic Case Listing.
  2. End-to-end audit of case_00_mr_sharma (Medi Assist TPA).
  3. Verification that initial score is <= 65 with 3 expected flags:
     - Name mismatch (Identity)
     - Missing Chest X-Ray report (Diagnostic)
     - Thin clinical history (Clinical)
  4. Clerk recalculation simulation raising score to >= 90 (READY).
  5. Final human-in-the-loop clerk approval.
  6. SQLite case storage and immutable audit logs.
  7. ABDM NHCX FHIR R4 ClaimBundle JSON export.
  8. ReportLab TPA Pre-Submission Cover Sheet PDF generation.
"""

import sys
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.main import (
    health_check,
    list_synthetic_cases,
    analyze_synthetic_case,
    recalculate_case_with_overrides,
    approve_claim,
    export_nhcx_fhir_bundle,
    export_cover_sheet_pdf,
    RecalculateRequest,
    ApprovalRequest
)
import backend.database as db

def verify_step3():
    print("=" * 70)
    print("ClaimReady AI - Step 3 Pipeline Verification (End-to-End)")
    print("=" * 70)

    # 1. Health check
    print("\n[Check 1] FastAPI Server Health...")
    health = health_check()
    assert health["status"] == "healthy", f"Health check failed: {health}"
    print(f"  [OK] Health check passed: {health['status']} | Timestamp: {health['timestamp']}")

    # 2. List synthetic cases
    print("\n[Check 2] List Synthetic Cases...")
    cases_manifest = list_synthetic_cases()
    assert cases_manifest["total_cases"] == 26, f"Expected 26 cases, got {cases_manifest['total_cases']}"
    print(f"  [OK] Manifest indexed {cases_manifest['total_cases']} cases across 5 categories.")

    # 3. Analyze case_00_mr_sharma
    print("\n[Check 3] Analyze Hero Demo Case (case_00_mr_sharma)...")
    initial_audit = analyze_synthetic_case("case_00_mr_sharma", tpa="Medi Assist")

    scoring = initial_audit["scoring"]
    initial_score = scoring["initial_score"]
    current_score = scoring["current_score"]
    violations = initial_audit["violations"]
    queries = initial_audit["pre_answered_queries"]

    print(f"  -> Initial Readiness Score: {initial_score} / 100")
    print(f"  -> Risk Band: {scoring['risk_band']} ({scoring['status_label']})")
    print(f"  -> Active Violations: {len([v for v in violations if not v['is_resolved']])}")

    # Assert initial score <= 65
    assert initial_score <= 65, f"Expected initial score <= 65, got {initial_score}"
    print("  [OK] Verified: Initial Readiness Score <= 65.")

    # Verify 3 expected core flags:
    # (a) Name mismatch
    name_violation = next((v for v in violations if v["category"] == "IDENTITY"), None)
    assert name_violation is not None, "Expected cross-document identity mismatch violation!"
    print(f"  [OK] Flag 1 (Identity): {name_violation['rule_name']} (Severity: {name_violation['severity']})")

    # (b) Missing Chest X-Ray diagnostic report
    xray_violation = next((v for v in violations if "x-ray" in v["rule_name"].lower() or "diag" in v["category"].lower()), None)
    assert xray_violation is not None, "Expected missing Chest X-Ray diagnostic violation!"
    print(f"  [OK] Flag 2 (Diagnostic): {xray_violation['rule_name']}")

    # (c) Thin clinical history
    clinical_violation = next((v for v in violations if v["category"] == "CLINICAL"), None)
    assert clinical_violation is not None, "Expected thin clinical history violation!"
    print(f"  [OK] Flag 3 (Clinical): {clinical_violation['rule_name']}")

    # Verify grounded pre-answered queries
    print(f"\n  Pre-Answered TPA Queries ({len(queries)} generated):")
    for q in queries:
        print(f"    - [{q['query_id']}] Status: {q['status']:18s} | Query: {q['typical_tpa_query'][:45]}...")
    cbc_q = next((q for q in queries if q["status"] == "ANSWERED"), None)
    assert cbc_q is not None, "Expected at least one factually answered query with evidence citation!"
    print(f"    [PASS] Grounded answer verified: '{cbc_q['pre_submission_answer']}'")

    # 4. Clerk Recalculation Flow (Score Rise to >= 90)
    print("\n[Check 4] Simulate Clerk Overrides & Recalculation...")
    clerk_overrides = {
        "name_match_confirmed": True,
        "attached_xray_confirmed": True,
        "clinical_duration_override": "Patient presented with fever and productive cough since 4 days prior to admission",
        "comorbidities_override": ["Non-diabetic", "Normotensive", "Nil known chronic comorbidities"],
        "indoor_notes_attached": True,
        "pharmacy_breakup_attached": True,
        "resolved_rules": ["RULE-ID-001", "RULE-DIAG-XRAY", "RULE-CLIN-DUR", "RULE-CLIN-COMORB", "RULE-STAY-001", "RULE-BILL-PHARM"]
    }

    recalc_req = RecalculateRequest(
        clerk_id="CLERK_MEENAKSHI",
        clerk_overrides=clerk_overrides
    )
    recalc_data = recalculate_case_with_overrides("case_00_mr_sharma", recalc_req)

    new_score = recalc_data["scoring"]["current_score"]
    new_risk_band = recalc_data["scoring"]["risk_band"]
    print(f"  -> Recalculated Score: {new_score} / 100")
    print(f"  -> Updated Risk Band: {new_risk_band} ({recalc_data['scoring']['status_label']})")
    print(f"  -> Estimated Discharge TAT: {recalc_data['scoring']['estimated_discharge_tat']}")

    assert new_score >= 90, f"Expected score >= 90 after clerk overrides, got {new_score}"
    assert new_risk_band == "READY", f"Expected risk band 'READY', got {new_risk_band}"
    print("  [OK] Verified: Score rose to >= 90 and achieved 'READY' status.")

    # 5. Clerk Final Approval
    print("\n[Check 5] Final Clerk Approval Sign-off...")
    appr_req = ApprovalRequest(
        clerk_id="SUPERVISOR_DR_RAMAN",
        approval_notes="All discrepancies reconciled. Approved for Medi Assist portal submission."
    )
    appr_data = approve_claim("case_00_mr_sharma", appr_req)
    assert appr_data["status"] == "APPROVED", "Status is not APPROVED"
    print(f"  [OK] Case marked as APPROVED by {appr_data['approved_by']}.")

    # 6. SQLite Database & Audit Logs Check
    print("\n[Check 6] Verify SQLite Persistence & Audit Logs...")
    case_db = db.get_case("case_00_mr_sharma")
    assert case_db is not None, "Case not found in SQLite database!"
    assert case_db["current_score"] == new_score, "Database score mismatch!"
    logs = db.get_audit_logs("case_00_mr_sharma")
    assert len(logs) >= 3, f"Expected >= 3 audit log entries, found {len(logs)}"
    for log in logs:
        print(f"  -> Log #{log['id']}: Action={log['action']:16s} | By={log['clerk_id']:20s} | Time={log['timestamp']}")
    print("  [OK] Verified SQLite case persistence and immutable audit logs.")

    # 7. ABDM NHCX FHIR R4 ClaimBundle JSON Export
    print("\n[Check 7] Export ABDM NHCX FHIR R4 ClaimBundle JSON...")
    bundle = export_nhcx_fhir_bundle("case_00_mr_sharma")

    assert bundle["resourceType"] == "Bundle", "Expected resourceType Bundle"
    assert bundle["type"] == "collection", "Expected type collection"
    assert "https://nrces.in/ndhm/fhir/r4/StructureDefinition/ClaimBundle" in bundle["meta"]["profile"], "Profile missing"
    assert "+05:30" in bundle["timestamp"], f"Expected IST timestamp with +05:30, got {bundle['timestamp']}"

    resource_types = [e["resource"]["resourceType"] for e in bundle["entry"]]
    assert "Patient" in resource_types, "Patient missing from bundle"
    assert "Condition" in resource_types, "Condition missing from bundle"
    assert "Claim" in resource_types, "Claim missing from bundle"

    # Check Condition ICD-10
    cond_entry = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Condition")
    assert cond_entry["code"]["coding"][0]["code"] == "J18.9", "Condition ICD-10 J18.9 mismatch"

    # Check Claim Total
    claim_entry = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Claim")
    assert claim_entry["total"]["value"] == 68400.0, "Claim total mismatch"
    assert len(claim_entry["item"]) >= 10, "Line items missing from claim"

    print(f"  [OK] Validated NHCX FHIR R4 ClaimBundle: {len(bundle['entry'])} resources, IST timestamp, ICD-10 J18.9, Total Rs. 68,400.")

    # 8. ReportLab Cover Sheet PDF Generation
    print("\n[Check 8] Export TPA Pre-Submission Cover Sheet PDF...")
    pdf_res = export_cover_sheet_pdf("case_00_mr_sharma")
    pdf_bytes = pdf_res.body
    assert len(pdf_bytes) > 1000, f"PDF bytes unexpectedly small ({len(pdf_bytes)} bytes)"
    assert pdf_bytes.startswith(b"%PDF"), "Output does not start with %PDF header"
    print(f"  [OK] Validated Cover Sheet PDF: Size={len(pdf_bytes)} bytes, starts with %PDF header.")

    print("\n" + "=" * 70)
    print("STEP 3 VERIFICATION COMPLETE: ALL CHECKS PASSED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    verify_step3()
