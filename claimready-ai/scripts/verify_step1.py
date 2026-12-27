#!/usr/bin/env python3
"""
Step 1 Verification Script for ClaimReady AI
Validates folder structure, requirements, TPA rules, PDFs, and manifest.
"""
import json
from pathlib import Path
import fitz  # PyMuPDF

def verify_all():
    print("=" * 60)
    print("ClaimReady AI - Step 1 Verification")
    print("=" * 60)

    root = Path(__file__).resolve().parent.parent

    # 1. Check requirements.txt
    req_file = root / "requirements.txt"
    assert req_file.exists(), "requirements.txt not found!"
    reqs = req_file.read_text(encoding="utf-8").strip().splitlines()
    print(f"Requirements: {len(reqs)} packages defined.")

    # 2. Check backend placeholder stubs
    backend_files = [
        "__init__.py", "main.py", "ocr_service.py", "privacy_masker.py",
        "extractor.py", "rules_engine.py", "scorer.py", "database.py"
    ]
    for bf in backend_files:
        p = root / "backend" / bf
        assert p.exists(), f"Backend stub {bf} missing!"
    print("Backend stubs: All 8 files verified.")

    # 3. Check frontend/app.py
    fe_file = root / "frontend" / "app.py"
    assert fe_file.exists(), "frontend/app.py missing!"
    print("Frontend stub: app.py verified.")

    # 4. Check data/tpa_rules.json
    rules_file = root / "data" / "tpa_rules.json"
    assert rules_file.exists(), "data/tpa_rules.json missing!"
    with open(rules_file, "r", encoding="utf-8") as f:
        rules = json.load(f)
    assert "Medi Assist" in rules["tpas"], "Medi Assist rules missing!"
    assert "Vidal Health" in rules["tpas"], "Vidal Health rules missing!"
    assert "MDIndia" in rules["tpas"], "MDIndia rules missing!"
    assert "General IRDAI" in rules["tpas"], "General IRDAI rules missing!"
    print(f"TPA Rules: Verified 4 TPAs and {len(rules['global_rules'])} global rules.")

    # 5. Check manifest.json
    cases_dir = root / "data" / "synthetic_cases"
    manifest_file = cases_dir / "manifest.json"
    assert manifest_file.exists(), "manifest.json missing!"
    with open(manifest_file, "r", encoding="utf-8") as f:
        manifest = json.load(f)
    assert manifest["total_cases"] == 26, f"Expected 26 cases, got {manifest['total_cases']}"
    print(f"Manifest: {manifest['total_cases']} cases indexed.")

    # 6. Check Hero Demo Case (case_00_mr_sharma)
    hero_dir = cases_dir / "case_00_mr_sharma"
    assert hero_dir.exists(), "case_00_mr_sharma folder missing!"
    expected_hero_files = [
        "policy_and_id.pdf",
        "discharge_summary.pdf",
        "itemized_bill.pdf",
        "lab_cbc_report.pdf"
    ]
    print("\nHero Demo Case (case_00_mr_sharma) Inspection:")
    for hf in expected_hero_files:
        hp = hero_dir / hf
        assert hp.exists(), f"Hero file {hf} missing!"
        doc = fitz.open(hp)
        text = "".join(page.get_text() for page in doc)
        print(f"  [OK] {hf:24s} | {len(doc)} Page(s) | {len(text):5d} Chars")
        # Text sanity checks
        if hf == "policy_and_id.pdf":
            assert "Rakesh Kumar Sharma" in text, "Name missing in policy_and_id.pdf"
            assert "MA-8849201" in text, "Policy # missing in policy_and_id.pdf"
            assert "Medi Assist" in text, "TPA missing in policy_and_id.pdf"
        elif hf == "discharge_summary.pdf":
            assert "R.K. Sharma" in text, "Mismatched name missing in discharge_summary.pdf"
            assert "J18.9" in text, "ICD-10 J18.9 missing in discharge_summary.pdf"
        elif hf == "itemized_bill.pdf":
            assert "68,400" in text, "Bill total Rs. 68,400 missing in itemized_bill.pdf"
            assert "Ceftriaxone" in text, "IV Ceftriaxone missing in itemized_bill.pdf"
            assert "1,200" in text, "Chest X-Ray charge missing in itemized_bill.pdf"
        elif hf == "lab_cbc_report.pdf":
            assert "16,400" in text, "Elevated WBC 16,400 missing in lab_cbc_report.pdf"
        doc.close()

    # 7. Check 25 Benchmark Cases (case_01 - case_25)
    print("\nBenchmark Dataset Cases Inspection:")
    total_case_pdfs = len(expected_hero_files)
    for i in range(1, 26):
        c_id = f"case_{i:02d}"
        c_dir = cases_dir / c_id
        assert c_dir.exists(), f"Benchmark directory {c_id} missing!"
        pdfs = list(c_dir.glob("*.pdf"))
        assert len(pdfs) >= 4, f"Directory {c_id} has fewer than 4 PDFs ({len(pdfs)})"
        total_case_pdfs += len(pdfs)

    print(f"  [OK] All 25 benchmark directories verified (case_01 to case_25).")
    print(f"  [OK] Total PDFs generated across all 26 cases: {total_case_pdfs}")
    print("\n" + "=" * 60)
    print("STEP 1 VERIFICATION COMPLETE: ALL CHECKS PASSED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    verify_all()
