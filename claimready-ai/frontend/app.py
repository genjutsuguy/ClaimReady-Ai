"""ClaimReady AI - Streamlit Hospital Billing Clerk Dashboard
Pre-Submission Cashless Claim Auditor & Query Prevention Engine.
IRDAI 3-Hour Discharge Compliance Platform.
"""

import os
import json
import requests
import streamlit as st
from datetime import datetime

# Configure Streamlit
st.set_page_config(
    page_title="ClaimReady AI — Pre-Submission Auditor",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed"
)

API_BASE_URL = os.getenv("API_URL", "http://localhost:8000")

# ----------------------------------------------------------------------
# Custom CSS for Hospital-Grade Interface
# ----------------------------------------------------------------------
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #1A365D 0%, #2B6CB0 100%);
        padding: 1.2rem 1.8rem;
        border-radius: 10px;
        color: white;
        margin-bottom: 1rem;
        box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);
    }
    .main-header h1 {
        font-size: 1.8rem;
        font-weight: 700;
        margin: 0;
        color: white;
    }
    .main-header p {
        font-size: 0.95rem;
        color: #E2E8F0;
        margin: 0.2rem 0 0 0;
    }
    .score-card {
        padding: 1.2rem;
        border-radius: 10px;
        text-align: center;
        margin-bottom: 1rem;
        box-shadow: 0 2px 4px rgba(0,0,0,0.08);
    }
    .score-ready {
        background-color: #F0FDF4;
        border: 2px solid #22C55E;
        color: #166534;
    }
    .score-review {
        background-color: #FFFBEB;
        border: 2px solid #F59E0B;
        color: #92400E;
    }
    .score-risk {
        background-color: #FEF2F2;
        border: 2px solid #EF4444;
        color: #991B1B;
    }
    .score-number {
        font-size: 3.2rem;
        font-weight: 800;
        line-height: 1;
        margin: 0.3rem 0;
    }
    .violation-card {
        background-color: #FFFFFF;
        border-left: 4px solid #EF4444;
        border-radius: 4px;
        padding: 0.6rem 0.8rem;
        margin-bottom: 0.5rem;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .violation-resolved {
        border-left-color: #22C55E;
        background-color: #F8FAFC;
    }
    .privacy-card {
        background: #F8FAFC;
        border: 1px solid #CBD5E1;
        border-radius: 8px;
        padding: 0.8rem;
        margin-bottom: 1rem;
    }
</style>
""", unsafe_allow_html=True)

# ----------------------------------------------------------------------
# API Helper Functions
# ----------------------------------------------------------------------

def check_backend_health():
    try:
        r = requests.get(f"{API_BASE_URL}/health", timeout=2)
        if r.status_code == 200:
            return True, r.json().get("timestamp", "")
    except Exception:
        pass
    return False, ""

def fetch_synthetic_cases():
    try:
        r = requests.get(f"{API_BASE_URL}/cases/synthetic", timeout=3)
        if r.status_code == 200:
            return r.json().get("cases", [])
    except Exception:
        pass
    return []

def analyze_synthetic_case(case_id: str, tpa: str = "Medi Assist"):
    r = requests.post(f"{API_BASE_URL}/analyze/synthetic/{case_id}", params={"tpa": tpa}, timeout=30)
    if r.status_code == 200:
        return r.json()
    st.error(f"Analysis failed: {r.text}")
    return None

def recalculate_claim(case_id: str, clerk_id: str, overrides: dict):
    r = requests.post(
        f"{API_BASE_URL}/cases/{case_id}/recalculate",
        json={"clerk_id": clerk_id, "clerk_overrides": overrides},
        timeout=15
    )
    if r.status_code == 200:
        return r.json()
    st.error(f"Recalculation failed: {r.text}")
    return None

def approve_claim(case_id: str, clerk_id: str, notes: str):
    r = requests.post(
        f"{API_BASE_URL}/cases/{case_id}/approve",
        json={"clerk_id": clerk_id, "approval_notes": notes},
        timeout=10
    )
    if r.status_code == 200:
        return r.json()
    st.error(f"Approval failed: {r.text}")
    return None

def fetch_cover_sheet_pdf(case_id: str):
    r = requests.get(f"{API_BASE_URL}/cases/{case_id}/export/cover-sheet", timeout=15)
    if r.status_code == 200:
        return r.content
    return None

def fetch_nhcx_bundle_json(case_id: str):
    r = requests.get(f"{API_BASE_URL}/cases/{case_id}/export/nhcx", timeout=15)
    if r.status_code == 200:
        return r.text
    return None

# ----------------------------------------------------------------------
# Session State Initialization
# ----------------------------------------------------------------------
if "current_case" not in st.session_state:
    st.session_state.current_case = None
if "approval_status" not in st.session_state:
    st.session_state.approval_status = "PENDING_REVIEW"
if "clerk_id" not in st.session_state:
    st.session_state.clerk_id = "CLERK_MEENAKSHI"

# ----------------------------------------------------------------------
# Top Header Bar
# ----------------------------------------------------------------------
is_healthy, server_time = check_backend_health()
status_badge = "🟢 FastAPI Backend Online" if is_healthy else "🔴 Backend Offline (Start on port 8000)"

st.markdown(f"""
<div class="main-header">
    <div style="display: flex; justify-content: space-between; align-items: center;">
        <div>
            <h1>🏥 ClaimReady AI — Pre-Submission Cashless Claim Auditor</h1>
            <p>Automated query prevention for Indian Hospitals • Medi Assist, Vidal Health, MDIndia & IRDAI compliance</p>
        </div>
        <div style="text-align: right;">
            <div style="font-weight: 600; font-size: 0.85rem; background: rgba(255,255,255,0.18); padding: 4px 10px; border-radius: 6px;">
                {status_badge}
            </div>
            <div style="font-size: 0.75rem; color: #CBD5E1; margin-top: 3px;">
                Target: &lt; 3 Hours IRDAI Cashless Settlement Mandate
            </div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ----------------------------------------------------------------------
# Main 3-Column Hospital Dashboard
# ----------------------------------------------------------------------
col1, col2, col3 = st.columns([1.1, 1.6, 1.3], gap="medium")

# ======================================================================
# COLUMN 1: Case Intake & One-Click Demo
# ======================================================================
with col1:
    st.markdown("### 📥 Claim Intake & Selection")
    
    # 1. Hero Demo Action Button
    st.markdown("#### ⚡ Quick Demo")
    if st.button("⚡ Load Hero Demo: Mr. Sharma (Pneumonia)", type="primary", use_container_width=True):
        with st.spinner("Auditing Hero Demo dossier (4 PDFs)..."):
            res = analyze_synthetic_case("case_00_mr_sharma", tpa="Medi Assist")
            if res:
                st.session_state.current_case = res
                st.session_state.approval_status = res.get("audit_status", "PENDING_REVIEW")
                st.success("Loaded Hero Demo: Mr. Sharma!")
                st.rerun()

    st.markdown("---")

    # 2. Benchmark Case Selector
    st.markdown("#### 📋 25 Benchmark Cases")
    synthetic_cases = fetch_synthetic_cases()
    if synthetic_cases:
        case_options = {
            f"{c['case_id']}: {c['patient_name']} — {c['diagnosis']} ({c.get('category', 'Benchmark')})": c['case_id']
            for c in synthetic_cases
        }
        selected_label = st.selectbox("Select Benchmark Case", list(case_options.keys()))
        selected_case_id = case_options[selected_label]
        
        tpa_choice = st.selectbox("Target TPA Rulebook", ["Medi Assist", "Vidal Health", "MDIndia", "General IRDAI"], index=0)

        if st.button("📂 Load Selected Case", use_container_width=True):
            with st.spinner(f"Auditing {selected_case_id}..."):
                res = analyze_synthetic_case(selected_case_id, tpa=tpa_choice)
                if res:
                    st.session_state.current_case = res
                    st.session_state.approval_status = res.get("audit_status", "PENDING_REVIEW")
                    st.success(f"Loaded {selected_case_id}!")
                    st.rerun()
    else:
        st.info("Loading benchmark case manifest...")

    st.markdown("---")

    # 3. Custom Multi-File Uploader
    st.markdown("#### 📤 Upload Hospital Dossier")
    uploaded_files = st.file_uploader(
        "Upload Discharge Summary, Bill, Reports, IDs",
        type=["pdf", "png", "jpg", "jpeg"],
        accept_multiple_files=True
    )
    upload_tpa = st.selectbox("Insurer / TPA", ["Medi Assist", "Vidal Health", "MDIndia", "General IRDAI"], key="upload_tpa")

    if st.button("🔍 Audit Uploaded Files", use_container_width=True):
        if uploaded_files:
            with st.spinner("Processing OCR & DPDP privacy masking..."):
                files_payload = [("files", (f.name, f.getvalue(), f.type)) for f in uploaded_files]
                try:
                    r = requests.post(
                        f"{API_BASE_URL}/analyze/upload",
                        data={"tpa_name": upload_tpa},
                        files=files_payload,
                        timeout=45
                    )
                    if r.status_code == 200:
                        st.session_state.current_case = r.json()
                        st.session_state.approval_status = "PENDING_REVIEW"
                        st.success("Uploaded claim audited successfully!")
                        st.rerun()
                    else:
                        st.error(f"Audit failed: {r.text}")
                except Exception as e:
                    st.error(f"Upload error: {str(e)}")
        else:
            st.warning("Please upload at least one PDF or image document.")


# ======================================================================
# COLUMN 2: Readiness Score, Flagged Gaps & Interactive Fixes
# ======================================================================
with col2:
    st.markdown("### 📊 Claim Readiness Audit & Fixes")

    case = st.session_state.current_case

    if not case:
        st.info("👈 Please load the **Hero Demo** or select a benchmark case from Column 1 to view pre-submission audit results.")
    else:
        scoring = case["scoring"]
        current_score = scoring["current_score"]
        initial_score = scoring["initial_score"]
        risk_band = scoring["risk_band"]
        stat_label = scoring["status_label"]
        tat_estimate = scoring["estimated_discharge_tat"]
        case_id = case["case_id"]

        # Color-coded Score Card
        card_class = "score-ready" if current_score >= 85 else ("score-review" if current_score >= 60 else "score-risk")
        badge_icon = "✅" if current_score >= 85 else ("⚠️" if current_score >= 60 else "🛑")

        st.markdown(f"""
        <div class="score-card {card_class}">
            <div style="font-size: 0.85rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px;">
                Pre-Submission Claim Readiness Score
            </div>
            <div class="score-number">{current_score} <span style="font-size: 1.4rem; font-weight: 500;">/ 100</span></div>
            <div style="font-size: 1.05rem; font-weight: 700;">{badge_icon} {risk_band}: {stat_label}</div>
            <div style="font-size: 0.85rem; margin-top: 4px;">
                <b>Estimated Insurer Discharge TAT:</b> {tat_estimate}
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Tabs for Violations & Interactive Fixes
        tab_fixes, tab_queries, tab_summary = st.tabs(["🔧 Flagged Gaps & Interactive Fixes", "💬 Grounded TPA Queries", "📄 Clinical Summary"])

        with tab_fixes:
            st.markdown("#### 🚨 Flagged Query Risks & Discrepancies")
            violations = case.get("violations", [])
            active_violations = [v for v in violations if not v.get("is_resolved")]
            resolved_violations = [v for v in violations if v.get("is_resolved")]

            if active_violations:
                for v in active_violations:
                    st.markdown(f"""
                    <div class="violation-card">
                        <div style="display: flex; justify-content: space-between;">
                            <b>[{v['category']}] {v['rule_name']}</b>
                            <span style="color: #DC2626; font-weight: 700;">-{v.get('severity', 'HIGH')}</span>
                        </div>
                        <div style="font-size: 0.85rem; color: #475569; margin: 2px 0;">{v['description']}</div>
                        <div style="font-size: 0.75rem; color: #64748B;"><i>Citation: {v.get('citation', 'Document Dossier')}</i></div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.success("🎉 All flagged query risks have been resolved! Claim is ready for submission.")

            if resolved_violations:
                with st.expander(f"Resolved Issues ({len(resolved_violations)})"):
                    for rv in resolved_violations:
                        st.markdown(f"""
                        <div class="violation-card violation-resolved">
                            <b>✅ {rv['rule_name']}</b><br/>
                            <span style="font-size: 0.8rem; color: #15803D;">{rv.get('resolution_note', 'Resolved by clerk')}</span>
                        </div>
                        """, unsafe_allow_html=True)

            # Interactive Fix Form
            st.markdown("#### ✍️ Billing Clerk Interactive Resolution Form")
            st.markdown("<small>Resolve flagged issues in real-time to recalculate the score before TPA submission:</small>", unsafe_allow_html=True)

            with st.form(key="clerk_fix_form"):
                fix_identity = st.checkbox(
                    "Resolve Name Mismatch: Confirm 'Rakesh Kumar Sharma' and 'R.K. Sharma' are identical (KYC Affidavit Verified)",
                    value=True
                )
                fix_xray = st.checkbox(
                    "Resolve Missing Report: Confirm signed Chest X-Ray PA View report attached from digital PACS",
                    value=True
                )
                fix_duration = st.text_input(
                    "Doctor's Stated Symptom Duration Addendum:",
                    value="Patient presented with cough and high fever for 4 days prior to admission"
                )
                fix_comorbidities = st.text_area(
                    "Documented Comorbidities / Past Medical History:",
                    value="Normotensive, Non-diabetic, Nil known chronic comorbidities"
                )
                fix_indoor = st.checkbox(
                    "Inpatient Stay > 3 Days: Indoor case sheets and day-wise progress charts attached",
                    value=True
                )
                fix_pharmacy = st.checkbox(
                    "Pharmacy > ₹5,000: Itemized batch voucher and doctor prescriptions attached",
                    value=True
                )

                submit_recalc = st.form_submit_button("🔄 Recalculate Readiness Score", type="primary", use_container_width=True)

            if submit_recalc:
                with st.spinner("Applying clerk overrides and re-evaluating rulebook..."):
                    resolved_rules_list = []
                    if fix_identity: resolved_rules_list.append("RULE-ID-001")
                    if fix_xray: resolved_rules_list.append("RULE-DIAG-XRAY")
                    if fix_indoor: resolved_rules_list.append("RULE-STAY-001")
                    if fix_pharmacy: resolved_rules_list.append("RULE-BILL-PHARM")

                    overrides_payload = {
                        "name_match_confirmed": fix_identity,
                        "attached_xray_confirmed": fix_xray,
                        "clinical_duration_override": fix_duration,
                        "comorbidities_override": [c.strip() for c in fix_comorbidities.split(",") if c.strip()],
                        "indoor_notes_attached": fix_indoor,
                        "pharmacy_breakup_attached": fix_pharmacy,
                        "resolved_rules": resolved_rules_list
                    }

                    recalc_res = recalculate_claim(case_id, st.session_state.clerk_id, overrides_payload)
                    if recalc_res:
                        # Update current case with recalculated scoring and violations
                        st.session_state.current_case["scoring"] = recalc_res["scoring"]
                        st.session_state.current_case["violations"] = recalc_res["violations"]
                        st.session_state.current_case["pre_answered_queries"] = recalc_res["pre_answered_queries"]
                        st.success(f"Score updated to {recalc_res['scoring']['current_score']} / 100!")
                        st.rerun()

        with tab_queries:
            st.markdown("#### 💬 Anticipated TPA Queries & Grounded Answers")
            st.markdown("<small>Pre-answering queries with verbatim clinical quotes cuts discharge TAT from 5+ hours to under 2 hours:</small>", unsafe_allow_html=True)
            queries = case.get("pre_answered_queries", [])
            for q in queries:
                q_icon = "🟢" if "RESOLVED" in q["status"] or q["status"] == "ANSWERED" else "🔴"
                with st.expander(f"{q_icon} {q['query_id']}: {q['typical_tpa_query'][:60]}..."):
                    st.markdown(f"**TPA Clarification:** {q['typical_tpa_query']}")
                    st.markdown(f"**Pre-Submission Answer:** {q['pre_submission_answer']}")
                    if q.get("evidence_citation"):
                        st.markdown(f"**Verbatim Evidence Citation:** `{q['evidence_citation']}`")
                    if q.get("prompt_for_clerk") and q["status"] == "NEEDS_CLERK_INPUT":
                        st.warning(f"**Clerk Action Required:** {q['prompt_for_clerk']}")

        with tab_summary:
            ext = case.get("extraction", {})
            clin = ext.get("clinical_record", {})
            st.markdown(f"**Primary Diagnosis:** {clin.get('primary_diagnosis', 'N/A')}")
            st.markdown(f"**ICD-10 Code:** `{clin.get('icd10_code', 'N/A')}`")
            st.markdown(f"**Admission:** {clin.get('admission_date', 'N/A')} to {clin.get('discharge_date', 'N/A')} ({clin.get('length_of_stay_days', 'N/A')} days)")
            st.markdown(f"**Total Billed Amount:** Rs. {ext.get('total_billed_amount', 0):,.2f}")
            st.markdown("**Billed Line Items:**")
            items = ext.get("billing_items", [])
            if items:
                st.dataframe(
                    [{"Description": i["description"], "Category": i["category"], "Amount (Rs.)": f"{i['amount_inr']:,.2f}"} for i in items],
                    use_container_width=True
                )


# ======================================================================
# COLUMN 3: DPDP Privacy Shield, Approval & Exports
# ======================================================================
with col3:
    st.markdown("### 🛡️ Privacy, Approval & Exports")

    case = st.session_state.current_case

    # DPDP Privacy Shield Card
    st.markdown("""
    <div class="privacy-card">
        <div style="font-weight: 700; font-size: 0.9rem; color: #1E293B;">
            🛡️ DPDP Act 2023 Local Privacy Shield
        </div>
        <div style="font-size: 0.8rem; color: #64748B; margin-top: 2px;">
            Patient PII redacted 100% locally before cloud LLM ingestion.
        </div>
    </div>
    """, unsafe_allow_html=True)

    if case:
        redactions = case.get("redaction_counts", {})
        r_cols = st.columns(3)
        r_cols[0].metric("Aadhaar Redacted", redactions.get("aadhaar", 0))
        r_cols[1].metric("Addresses Redacted", redactions.get("address", 0))
        r_cols[2].metric("Names Tokenized", redactions.get("names", 0))

        token_map = case.get("name_token_map", {})
        if token_map:
            with st.expander("View Reversible In-Memory Token Map"):
                for t, orig in token_map.items():
                    st.code(f"{t} -> {orig}")

        st.markdown("---")

        # Mandatory Human-in-the-Loop Sign-off Form
        st.markdown("#### ✍️ Human-in-the-Loop Verification")
        st.session_state.clerk_id = st.text_input("Billing Desk Clerk ID:", value=st.session_state.clerk_id)
        
        confirm_check = st.checkbox(
            "I certify I have cross-verified all clinical facts, tariff rates, and diagnostic attachments with the treating team."
        )

        approval_disabled = (not confirm_check) or (st.session_state.approval_status == "APPROVED")
        btn_label = "✅ Claim Approved & Locked" if st.session_state.approval_status == "APPROVED" else "🔒 Approve & Lock Claim Dossier"

        if st.button(btn_label, disabled=approval_disabled, type="primary", use_container_width=True):
            appr = approve_claim(case["case_id"], st.session_state.clerk_id, "Verified by medical claim desk clerk")
            if appr:
                st.session_state.approval_status = "APPROVED"
                st.success("Claim approved and locked for submission!")
                st.rerun()

        st.markdown("---")

        # Pre-Submission Export Actions
        st.markdown("#### 📦 Pre-Submission Export Actions")
        current_score = case["scoring"]["current_score"]
        can_export = (current_score >= 85) or (st.session_state.approval_status == "APPROVED")

        if can_export:
            # 1. Download Cover Sheet PDF
            cover_pdf = fetch_cover_sheet_pdf(case["case_id"])
            if cover_pdf:
                st.download_button(
                    label="📄 Download TPA Cover Sheet (PDF)",
                    data=cover_pdf,
                    file_name=f"tpa_coversheet_{case['case_id']}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )

            # 2. Download ABDM NHCX FHIR ClaimBundle JSON
            nhcx_json = fetch_nhcx_bundle_json(case["case_id"])
            if nhcx_json:
                st.download_button(
                    label="🌐 Download ABDM NHCX ClaimBundle (JSON)",
                    data=nhcx_json,
                    file_name=f"nhcx_bundle_{case['case_id']}.json",
                    mime="application/json",
                    use_container_width=True
                )
        else:
            st.warning("⚠️ Exports are locked until Claim Readiness Score is $\ge 85$ or human clerk sign-off is completed.")

        # Expandable SQLite Audit Trail
        with st.expander("🕒 Immutable SQLite Audit Trail"):
            try:
                import backend.database as db
                logs = db.get_audit_logs(case["case_id"])
                if logs:
                    for l in logs:
                        st.markdown(f"**[{l['timestamp'][:19].replace('T', ' ')}]** `{l['action']}` by `{l['clerk_id']}`")
                        st.caption(f"{l['details']}")
                else:
                    st.caption("No audit logs recorded yet.")
            except Exception as e:
                st.caption(f"Audit log fetch: {str(e)}")

    else:
        st.info("Privacy shielding and export triggers will activate once a claim dossier is loaded.")
