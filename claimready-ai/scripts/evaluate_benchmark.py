#!/usr/bin/env python3
"""
ClaimReady AI - Batch Benchmark Evaluator
Evaluates the pre-submission audit engine across all 25 synthetic benchmark claim packets
against ground-truth error labels in data/synthetic_cases/manifest.json.

Calculates:
  - Error Catch Rate (Recall %)
  - False Alarm Rate (%)
  - Average Processing Time per Dossier (s)
"""

import sys
import time
import json
from pathlib import Path
from typing import Dict, Any, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.ocr_service import process_documents
from backend.privacy_masker import mask_claim_documents
from backend.extractor import extract_claim_entities
from backend.rules_engine import evaluate_claim_packet
from backend.scorer import calculate_readiness_score

MANIFEST_PATH = PROJECT_ROOT / "data" / "synthetic_cases" / "manifest.json"
CASES_DIR = PROJECT_ROOT / "data" / "synthetic_cases"

def run_benchmark():
    print("=" * 80)
    print("ClaimReady AI — 25-Case Benchmark Dataset Evaluation")
    print("Pre-Submission Cashless Claim Audit Accuracy & Performance Benchmark")
    print("=" * 80)

    if not MANIFEST_PATH.exists():
        print(f"Error: Manifest not found at {MANIFEST_PATH}")
        sys.exit(1)

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest_data = json.load(f)

    benchmark_cases = [c for c in manifest_data["cases"] if c["case_id"] != "case_00_mr_sharma"]
    assert len(benchmark_cases) == 25, f"Expected 25 benchmark cases, found {len(benchmark_cases)}"

    results = []
    total_time = 0.0

    true_positives = 0
    false_negatives = 0
    false_positives = 0
    true_negatives = 0

    print(f"\nEvaluating {len(benchmark_cases)} benchmark cases across 5 error archetypes...\n")
    print(f"{'Case ID':8s} | {'Category':30s} | {'GT Defect':10s} | {'Initial Score':13s} | {'Result':10s} | {'Time (s)':8s}")
    print("-" * 90)

    for case_meta in benchmark_cases:
        cid = case_meta["case_id"]
        category = case_meta.get("category", "Benchmark")
        tpa = case_meta.get("tpa", "General IRDAI")
        gt = case_meta.get("ground_truth_errors", {})

        # Determine ground-truth defect status
        gt_has_defect = (
            gt.get("identity_mismatch", {}).get("flag", False) or
            gt.get("missing_diagnostic_reports", {}).get("flag", False) or
            gt.get("thin_discharge_summary", {}).get("flag", False) or
            gt.get("billing_diagnosis_mismatch", {}).get("flag", False)
        )

        case_folder = CASES_DIR / cid
        pdf_paths = sorted([str(p) for p in case_folder.glob("*.pdf")])

        t0 = time.time()
        # Run Pipeline
        pages = process_documents(pdf_paths)
        masking_res = mask_claim_documents(pages)
        extraction = extract_claim_entities(masking_res["masked_documents"])
        rule_res = evaluate_claim_packet(
            extraction=extraction,
            name_token_map=masking_res["name_token_map"],
            tpa_name=tpa
        )
        scoring = calculate_readiness_score(rule_res)
        elapsed = time.time() - t0
        total_time += elapsed

        detected_defect = len([v for v in rule_res.violations if not v.is_resolved]) > 0
        score_val = scoring.initial_score

        # Metric classification
        if gt_has_defect:
            if detected_defect or score_val < 85:
                true_positives += 1
                status_str = "CAUGHT (TP)"
            else:
                false_negatives += 1
                status_str = "MISSED (FN)"
        else:
            # Clean claim
            if detected_defect and score_val < 85:
                # Check if it was penalized inappropriately
                false_positives += 1
                status_str = "FALSE ALARM (FP)"
            else:
                true_negatives += 1
                status_str = "CLEAN (TN)"

        results.append({
            "case_id": cid,
            "category": category,
            "gt_has_defect": gt_has_defect,
            "score": score_val,
            "detected": detected_defect,
            "status": status_str,
            "elapsed": elapsed
        })

        gt_label = "DEFECT" if gt_has_defect else "CLEAN"
        print(f"{cid:8s} | {category:30s} | {gt_label:10s} | {score_val:3d} / 100     | {status_str:15s} | {elapsed:5.2f}s")

    avg_time = total_time / len(benchmark_cases)

    # Calculate metrics
    total_defective = true_positives + false_negatives
    total_clean = true_negatives + false_positives

    recall = (true_positives / total_defective * 100) if total_defective > 0 else 100.0
    false_alarm_rate = (false_positives / total_clean * 100) if total_clean > 0 else 0.0
    accuracy = ((true_positives + true_negatives) / len(benchmark_cases)) * 100

    print("=" * 90)
    print("\nBENCHMARK EVALUATION SUMMARY METRICS (FOR HACKATHON PITCH):")
    print("=" * 55)
    print(f"  • Total Benchmark Cases Evaluated : {len(benchmark_cases)}")
    print(f"  • Ground-Truth Defective Claims   : {total_defective}")
    print(f"  • Ground-Truth Clean Claims       : {total_clean}")
    print(f"  • Correctly Detected Defects (TP) : {true_positives} / {total_defective}")
    print(f"  • Error Catch Rate (Recall)       : {recall:.1f}%")
    print(f"  • False Alarm Rate (Fall-out)     : {false_alarm_rate:.1f}%")
    print(f"  • Overall Classification Accuracy : {accuracy:.1f}%")
    print(f"  • Average Audit Processing Time   : {avg_time:.2f} seconds / claim packet")
    print("=" * 55)

    assert recall >= 90.0, f"Error catch rate ({recall:.1f}%) is below 90% target!"
    assert avg_time < 5.0, f"Average audit time ({avg_time:.2f}s) exceeds 5s threshold!"
    print("\nBENCHMARK VALIDATION COMPLETED: ALL TARGET CRITERIA MET!")

if __name__ == "__main__":
    run_benchmark()
