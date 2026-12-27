#!/usr/bin/env python3
"""
ClaimReady AI - Synthetic Hospital Claim PDF Generator
Generates realistic multi-PDF Indian hospital claim dossiers for pre-submission audit testing:
- Hero Demo Case (case_00_mr_sharma)
- Benchmark Dataset (case_01 through case_25 across 5 error archetypes)
- Ground-truth manifest.json
"""

import os
import json
import random
from pathlib import Path
from typing import List, Dict, Any, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

# ----------------------------------------------------------------------
# PDF Styling & Layout Helpers
# ----------------------------------------------------------------------

PRIMARY_COLOR = colors.HexColor("#1A365D")    # Deep Navy
SECONDARY_COLOR = colors.HexColor("#2B6CB0")  # Slate Blue
ACCENT_COLOR = colors.HexColor("#C53030")     # Crimson alert
LIGHT_BG = colors.HexColor("#EDF2F7")         # Soft gray table alt
BORDER_COLOR = colors.HexColor("#CBD5E0")     # Light border gray
TEXT_DARK = colors.HexColor("#2D3748")        # Dark slate text

def build_styles():
    styles = getSampleStyleSheet()
    
    styles.add(ParagraphStyle(
        name="HospitalHeader",
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        textColor=PRIMARY_COLOR,
        alignment=1 # Center
    ))
    styles.add(ParagraphStyle(
        name="HospitalSubHeader",
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=TEXT_DARK,
        alignment=1 # Center
    ))
    styles.add(ParagraphStyle(
        name="DocTitle",
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=SECONDARY_COLOR,
        alignment=1, # Center
        spaceAfter=6
    ))
    styles.add(ParagraphStyle(
        name="SectionHeader",
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=12,
        textColor=PRIMARY_COLOR,
        spaceBefore=5,
        spaceAfter=3
    ))
    styles.add(ParagraphStyle(
        name="MetaLabel",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=TEXT_DARK
    ))
    styles.add(ParagraphStyle(
        name="MetaValue",
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=TEXT_DARK
    ))
    styles.add(ParagraphStyle(
        name="BodyTextCustom",
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=TEXT_DARK
    ))
    styles.add(ParagraphStyle(
        name="BodyBoldCustom",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=TEXT_DARK
    ))
    styles.add(ParagraphStyle(
        name="TableCell",
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=TEXT_DARK
    ))
    styles.add(ParagraphStyle(
        name="TableCellBold",
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=TEXT_DARK
    ))
    styles.add(ParagraphStyle(
        name="SignText",
        fontName="Helvetica-Oblique",
        fontSize=8,
        leading=10,
        textColor=TEXT_DARK,
        alignment=2 # Right
    ))
    return styles

STYLES = build_styles()

def get_header_flowables(hospital_name: str, hospital_sub: str, doc_title: str):
    return [
        Paragraph(hospital_name.upper(), STYLES["HospitalHeader"]),
        Spacer(1, 2),
        Paragraph(hospital_sub, STYLES["HospitalSubHeader"]),
        Spacer(1, 4),
        HRFlowable(width="100%", thickness=1.5, color=PRIMARY_COLOR, spaceBefore=2, spaceAfter=6),
        Paragraph(doc_title, STYLES["DocTitle"]),
        Spacer(1, 4)
    ]

# ----------------------------------------------------------------------
# 1. Discharge Summary Generator
# ----------------------------------------------------------------------

def generate_discharge_summary_pdf(
    file_path: Path,
    hospital: Dict[str, str],
    patient: Dict[str, Any],
    clinical: Dict[str, Any]
):
    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    story = []
    story.extend(get_header_flowables(hospital["name"], hospital["address"], "INPATIENT DISCHARGE SUMMARY"))

    # Patient Demographic & Admission Block
    meta_data = [
        [
            Paragraph("<b>Patient Name:</b>", STYLES["MetaLabel"]),
            Paragraph(patient["name"], STYLES["MetaValue"]),
            Paragraph("<b>UHID / Reg No:</b>", STYLES["MetaLabel"]),
            Paragraph(patient.get("uhid", "UHID-8849201"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Age / Gender:</b>", STYLES["MetaLabel"]),
            Paragraph(f"{patient['age']} Yrs / {patient['gender']}", STYLES["MetaValue"]),
            Paragraph("<b>IPD No:</b>", STYLES["MetaLabel"]),
            Paragraph(patient.get("ipd_no", "IPD-2024-9182"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Admission Date:</b>", STYLES["MetaLabel"]),
            Paragraph(clinical.get("admission_date", "10-Nov-2024 10:30 AM"), STYLES["MetaValue"]),
            Paragraph("<b>Room / Bed:</b>", STYLES["MetaLabel"]),
            Paragraph(patient.get("room_type", "Twin Sharing - Ward 3B"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Discharge Date:</b>", STYLES["MetaLabel"]),
            Paragraph(clinical.get("discharge_date", "14-Nov-2024 04:00 PM"), STYLES["MetaValue"]),
            Paragraph("<b>Primary Consultant:</b>", STYLES["MetaLabel"]),
            Paragraph(hospital.get("doctor_name", "Dr. Arvind Swaminathan, MD"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>TPA / Insurer:</b>", STYLES["MetaLabel"]),
            Paragraph(patient.get("tpa", "Medi Assist Insurance TPA"), STYLES["MetaValue"]),
            Paragraph("<b>Policy / Card No:</b>", STYLES["MetaLabel"]),
            Paragraph(patient.get("policy_no", "MA-8849201"), STYLES["MetaValue"]),
        ]
    ]
    meta_table = Table(meta_data, colWidths=[105, 155, 110, 150])
    meta_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, LIGHT_BG),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_BG),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_BG),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # Diagnosis Block
    story.append(Paragraph("FINAL DIAGNOSIS & ICD-10 CODE", STYLES["SectionHeader"]))
    diag_text = f"<b>Primary Diagnosis:</b> {clinical['diagnosis']}<br/><b>ICD-10 Code:</b> {clinical['icd10']}"
    if clinical.get("secondary_diagnosis"):
        diag_text += f"<br/><b>Secondary Diagnosis:</b> {clinical['secondary_diagnosis']}"
    story.append(Paragraph(diag_text, STYLES["BodyTextCustom"]))
    story.append(Spacer(1, 6))

    # Clinical History / Presenting Complaints
    story.append(Paragraph("PRESENTING COMPLAINTS & CLINICAL HISTORY", STYLES["SectionHeader"]))
    story.append(Paragraph(clinical.get("clinical_history", "Patient admitted with acute complaints."), STYLES["BodyTextCustom"]))
    story.append(Spacer(1, 6))

    # Past Medical History / Comorbidities
    story.append(Paragraph("PAST MEDICAL HISTORY & COMORBIDITIES", STYLES["SectionHeader"]))
    story.append(Paragraph(clinical.get("past_history", "No prior comorbidity history provided."), STYLES["BodyTextCustom"]))
    story.append(Spacer(1, 6))

    # Physical Examination on Admission
    story.append(Paragraph("PHYSICAL EXAMINATION & VITALS ON ADMISSION", STYLES["SectionHeader"]))
    vitals_text = clinical.get(
        "vitals",
        "Pulse: 88 bpm | BP: 124/82 mmHg | SpO2: 95% on room air | Temp: 100.4 F | Resp Rate: 22/min"
    )
    story.append(Paragraph(vitals_text, STYLES["BodyTextCustom"]))
    story.append(Spacer(1, 6))

    # Hospital Course & Treatment
    story.append(Paragraph("COURSE IN HOSPITAL & TREATMENT ADMINISTERED", STYLES["SectionHeader"]))
    story.append(Paragraph(clinical.get("hospital_course", "Patient received IV antibiotics and supportive care with steady clinical recovery."), STYLES["BodyTextCustom"]))
    story.append(Spacer(1, 6))

    # Condition at Discharge & Discharge Advice
    story.append(Paragraph("CONDITION AT DISCHARGE & DISCHARGE MEDICATION ADVICE", STYLES["SectionHeader"]))
    advice_text = clinical.get(
        "discharge_advice",
        "Patient hemodynamically stable, afebrile, and ambulatory at discharge.<br/>"
        "1. Tab Augmentin 625mg PO TDS x 5 days<br/>"
        "2. Tab Paracetamol 650mg PO SOS<br/>"
        "3. Review in OPD after 5 days with repeat chest evaluation."
    )
    story.append(Paragraph(advice_text, STYLES["BodyTextCustom"]))
    story.append(Spacer(1, 14))

    # Doctor Signoff
    sign_block = [
        [
            Paragraph("Prepared By: Clinical Resident", STYLES["TableCell"]),
            Paragraph(f"<b>{hospital.get('doctor_name', 'Dr. Arvind Swaminathan')}</b><br/>MD (Internal Medicine), Reg No: MCI-48192<br/>Attending Physician", STYLES["SignText"])
        ]
    ]
    sign_table = Table(sign_block, colWidths=[200, 320])
    sign_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(sign_table)

    doc.build(story)

# ----------------------------------------------------------------------
# 2. Itemized Final Bill Generator
# ----------------------------------------------------------------------

def generate_itemized_bill_pdf(
    file_path: Path,
    hospital: Dict[str, str],
    patient: Dict[str, Any],
    billing: Dict[str, Any]
):
    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    story = []
    story.extend(get_header_flowables(hospital["name"], hospital["address"], "FINAL ITEMIZED INVOICE / HOSPITAL BILL"))

    # Invoice Meta Header
    meta_data = [
        [
            Paragraph("<b>Bill No:</b>", STYLES["MetaLabel"]),
            Paragraph(billing.get("bill_no", "INV-2024-88910"), STYLES["MetaValue"]),
            Paragraph("<b>Bill Date:</b>", STYLES["MetaLabel"]),
            Paragraph(billing.get("bill_date", "14-Nov-2024"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Patient Name:</b>", STYLES["MetaLabel"]),
            Paragraph(patient["name"], STYLES["MetaValue"]),
            Paragraph("<b>UHID / IPD:</b>", STYLES["MetaLabel"]),
            Paragraph(f"{patient.get('uhid', 'UHID-8849201')} / {patient.get('ipd_no', 'IPD-9182')}", STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Age / Gender:</b>", STYLES["MetaLabel"]),
            Paragraph(f"{patient['age']} Y / {patient['gender']}", STYLES["MetaValue"]),
            Paragraph("<b>Admission/Discharge:</b>", STYLES["MetaLabel"]),
            Paragraph(f"{billing.get('admission_date', '10-Nov-2024')} to {billing.get('discharge_date', '14-Nov-2024')}", STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>TPA / Sponsor:</b>", STYLES["MetaLabel"]),
            Paragraph(patient.get("tpa", "Medi Assist Insurance TPA"), STYLES["MetaValue"]),
            Paragraph("<b>Payment Mode:</b>", STYLES["MetaLabel"]),
            Paragraph("Cashless Insurance Claim", STYLES["MetaValue"]),
        ]
    ]
    meta_table = Table(meta_data, colWidths=[100, 160, 110, 150])
    meta_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, LIGHT_BG),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_BG),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_BG),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # Billing Line Items Table
    bill_rows = [
        [
            Paragraph("<b>#</b>", STYLES["TableCellBold"]),
            Paragraph("<b>Item Description / Service Code</b>", STYLES["TableCellBold"]),
            Paragraph("<b>Category</b>", STYLES["TableCellBold"]),
            Paragraph("<b>Qty</b>", STYLES["TableCellBold"]),
            Paragraph("<b>Rate (Rs.)</b>", STYLES["TableCellBold"]),
            Paragraph("<b>Total (Rs.)</b>", STYLES["TableCellBold"]),
        ]
    ]

    items = billing["items"]
    grand_total = 0
    pharmacy_total = 0

    for idx, item in enumerate(items, 1):
        amt = item["qty"] * item["rate"]
        grand_total += amt
        if item.get("category", "").lower() in ["pharmacy", "medicines", "drugs"]:
            pharmacy_total += amt
            
        bill_rows.append([
            Paragraph(str(idx), STYLES["TableCell"]),
            Paragraph(item["name"], STYLES["TableCell"]),
            Paragraph(item.get("category", "General"), STYLES["TableCell"]),
            Paragraph(str(item["qty"]), STYLES["TableCell"]),
            Paragraph(f"{item['rate']:,.2f}", STYLES["TableCell"]),
            Paragraph(f"{amt:,.2f}", STYLES["TableCellBold"]),
        ])

    # Summary Totals
    bill_rows.append([
        Paragraph("", STYLES["TableCell"]),
        Paragraph("<b>TOTAL CLAIMED AMOUNT</b>", STYLES["TableCellBold"]),
        Paragraph("", STYLES["TableCell"]),
        Paragraph("", STYLES["TableCell"]),
        Paragraph("", STYLES["TableCell"]),
        Paragraph(f"<b>Rs. {grand_total:,.2f}</b>", STYLES["TableCellBold"]),
    ])

    bill_table = Table(bill_rows, colWidths=[25, 230, 95, 35, 65, 70])
    ts = [
        ('BOX', (0,0), (-1,-1), 1, PRIMARY_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('BACKGROUND', (0,0), (-1,0), PRIMARY_COLOR),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('BACKGROUND', (0,-1), (-1,-1), LIGHT_BG),
    ]
    # Invert text color of header row cells
    bill_table.setStyle(TableStyle(ts))
    story.append(bill_table)
    story.append(Spacer(1, 10))

    # Notes & Authorizations
    summary_notes = (
        f"<b>Category Summary:</b> Pharmacy Total: Rs. {pharmacy_total:,.2f} | "
        f"Hospital Services & Bed Charges: Rs. {(grand_total - pharmacy_total):,.2f}<br/>"
        "<i>Certified that the charges billed are strictly in accordance with hospital tariff agreement. "
        "No duplicate billing or unrendered services included.</i>"
    )
    story.append(Paragraph(summary_notes, STYLES["BodyTextCustom"]))
    story.append(Spacer(1, 18))

    # Signatures
    sign_block = [
        [
            Paragraph("Prepared by: Billing Desk Executive", STYLES["TableCell"]),
            Paragraph("Authorized Medical Superintendent / TPA Helpdesk<br/><b>Apollo Spectra Care Hospitals</b>", STYLES["SignText"])
        ]
    ]
    sign_table = Table(sign_block, colWidths=[200, 320])
    sign_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(sign_table)

    doc.build(story)

# ----------------------------------------------------------------------
# 3. Diagnostic Report Generator (CBC / Radiology / Pathology)
# ----------------------------------------------------------------------

def generate_diagnostic_report_pdf(
    file_path: Path,
    hospital: Dict[str, str],
    patient: Dict[str, Any],
    report: Dict[str, Any]
):
    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    story = []
    dept_name = report.get("department", "DEPARTMENT OF CLINICAL PATHOLOGY & LABORATORY MEDICINE")
    story.extend(get_header_flowables(hospital["name"], hospital["address"], dept_name))

    # Patient & Specimen Info Block
    meta_data = [
        [
            Paragraph("<b>Patient Name:</b>", STYLES["MetaLabel"]),
            Paragraph(patient["name"], STYLES["MetaValue"]),
            Paragraph("<b>Lab Sample ID:</b>", STYLES["MetaLabel"]),
            Paragraph(report.get("sample_id", "LAB-2024-55102"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Age / Gender:</b>", STYLES["MetaLabel"]),
            Paragraph(f"{patient['age']} Y / {patient['gender']}", STYLES["MetaValue"]),
            Paragraph("<b>Collection Date/Time:</b>", STYLES["MetaLabel"]),
            Paragraph(report.get("collected_at", "10-Nov-2024 11:15 AM"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>UHID / IPD:</b>", STYLES["MetaLabel"]),
            Paragraph(f"{patient.get('uhid', 'UHID-8849201')} / {patient.get('ipd_no', 'IPD-9182')}", STYLES["MetaValue"]),
            Paragraph("<b>Reporting Date/Time:</b>", STYLES["MetaLabel"]),
            Paragraph(report.get("reported_at", "10-Nov-2024 02:30 PM"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Referring Consultant:</b>", STYLES["MetaLabel"]),
            Paragraph(hospital.get("doctor_name", "Dr. Arvind Swaminathan, MD"), STYLES["MetaValue"]),
            Paragraph("<b>Specimen Type:</b>", STYLES["MetaLabel"]),
            Paragraph(report.get("specimen", "EDTA Whole Blood"), STYLES["MetaValue"]),
        ]
    ]
    meta_table = Table(meta_data, colWidths=[105, 155, 110, 150])
    meta_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, BORDER_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, LIGHT_BG),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_BG),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_BG),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # Test Title
    story.append(Paragraph(f"<b>TEST REPORT: {report['test_name'].upper()}</b>", STYLES["SectionHeader"]))
    story.append(Spacer(1, 4))

    # Test Results Table or Text Body
    if "results" in report and report["results"]:
        results_rows = [
            [
                Paragraph("<b>Investigation / Parameter</b>", STYLES["TableCellBold"]),
                Paragraph("<b>Observed Value</b>", STYLES["TableCellBold"]),
                Paragraph("<b>Biological Reference Range</b>", STYLES["TableCellBold"]),
                Paragraph("<b>Units</b>", STYLES["TableCellBold"]),
                Paragraph("<b>Status / Flag</b>", STYLES["TableCellBold"]),
            ]
        ]
        for row in report["results"]:
            flag_style = STYLES["TableCellBold"] if row.get("flag") in ["HIGH", "LOW", "ABNORMAL"] else STYLES["TableCell"]
            results_rows.append([
                Paragraph(row["parameter"], STYLES["TableCell"]),
                Paragraph(str(row["value"]), flag_style),
                Paragraph(row.get("ref_range", "-"), STYLES["TableCell"]),
                Paragraph(row.get("units", "-"), STYLES["TableCell"]),
                Paragraph(row.get("flag", "NORMAL"), flag_style),
            ])
        res_table = Table(results_rows, colWidths=[180, 80, 130, 60, 70])
        res_table.setStyle(TableStyle([
            ('BOX', (0,0), (-1,-1), 1, PRIMARY_COLOR),
            ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
            ('BACKGROUND', (0,0), (-1,0), PRIMARY_COLOR),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('TOPPADDING', (0,0), (-1,-1), 3),
            ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ]))
        story.append(res_table)
        story.append(Spacer(1, 8))

    if "narrative_findings" in report:
        story.append(Paragraph("<b>CLINICAL FINDINGS & OBSERVATIONS:</b>", STYLES["SectionHeader"]))
        story.append(Paragraph(report["narrative_findings"], STYLES["BodyTextCustom"]))
        story.append(Spacer(1, 6))

    if "impression" in report:
        story.append(Paragraph("<b>IMPRESSION / CONCLUSION:</b>", STYLES["SectionHeader"]))
        story.append(Paragraph(f"<b>{report['impression']}</b>", STYLES["BodyBoldCustom"]))
        story.append(Spacer(1, 10))

    # Pathologist / Radiologist Sign
    sign_block = [
        [
            Paragraph("Verified by: Medical Lab Technologist", STYLES["TableCell"]),
            Paragraph(f"<b>{report.get('consultant_name', 'Dr. Meera Nambiar, MD')}</b><br/>Consultant Pathologist & HOD<br/>Reg No: KMC-39182", STYLES["SignText"])
        ]
    ]
    sign_table = Table(sign_block, colWidths=[200, 320])
    sign_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(sign_table)

    doc.build(story)

# ----------------------------------------------------------------------
# 4. Policy Schedule & Government KYC ID Card Generator
# ----------------------------------------------------------------------

def generate_policy_and_id_pdf(
    file_path: Path,
    patient: Dict[str, Any],
    policy: Dict[str, Any]
):
    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    story = []
    
    # Section A: Insurance TPA e-Health Card
    story.append(Paragraph(f"{policy.get('insurer_name', 'NATIONAL INSURANCE COMPANY LTD').upper()}", STYLES["HospitalHeader"]))
    story.append(Paragraph(f"Managed by TPA: {policy.get('tpa', 'Medi Assist Insurance TPA Pvt Ltd')}", STYLES["HospitalSubHeader"]))
    story.append(Spacer(1, 4))
    story.append(HRFlowable(width="100%", thickness=1.5, color=PRIMARY_COLOR, spaceBefore=2, spaceAfter=6))
    story.append(Paragraph("HEALTH INSURANCE E-CARD / POLICY SCHEDULE", STYLES["DocTitle"]))
    story.append(Spacer(1, 6))

    tpa_card_data = [
        [
            Paragraph("<b>Insured Member Name:</b>", STYLES["MetaLabel"]),
            Paragraph(patient["policy_name"], STYLES["MetaValue"]),
            Paragraph("<b>Policy Number:</b>", STYLES["MetaLabel"]),
            Paragraph(policy.get("policy_no", "MA-8849201"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Age / Gender:</b>", STYLES["MetaLabel"]),
            Paragraph(f"{patient['age']} Yrs / {patient['gender']}", STYLES["MetaValue"]),
            Paragraph("<b>Member ID / UHID:</b>", STYLES["MetaLabel"]),
            Paragraph(policy.get("member_id", "MA-MEM-99214"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Sum Insured:</b>", STYLES["MetaLabel"]),
            Paragraph(f"Rs. {policy.get('sum_insured', 500000):,}", STYLES["MetaValue"]),
            Paragraph("<b>Policy Validity:</b>", STYLES["MetaLabel"]),
            Paragraph(policy.get("validity", "01-Jan-2024 to 31-Dec-2024"), STYLES["MetaValue"]),
        ],
        [
            Paragraph("<b>Room Rent Eligibility:</b>", STYLES["MetaLabel"]),
            Paragraph(policy.get("room_capping", "1% of SI (Normal) / 2% of SI (ICU)"), STYLES["MetaValue"]),
            Paragraph("<b>TPA Toll-Free:</b>", STYLES["MetaLabel"]),
            Paragraph("1800-425-9444 / cashless@tpa.com", STYLES["MetaValue"]),
        ]
    ]
    tpa_table = Table(tpa_card_data, colWidths=[120, 140, 110, 150])
    tpa_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, SECONDARY_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, LIGHT_BG),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_BG),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_BG),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(tpa_table)
    story.append(Spacer(1, 24))

    # Section B: Government of India Aadhaar / KYC Document
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER_COLOR, spaceBefore=4, spaceAfter=14))
    story.append(Paragraph("GOVERNMENT OF INDIA - PROOF OF IDENTITY (AADHAAR / KYC)", STYLES["DocTitle"]))
    story.append(Spacer(1, 6))

    kyc_data = [
        [
            Paragraph("<b>[ GOVT OF INDIA / UIDAI ]</b><br/><br/><i>Photo Verification:</i><br/>[ VERIFIED PHOTO ]", STYLES["TableCellBold"]),
            Paragraph(
                f"<b>Name:</b> {patient.get('id_name', patient['policy_name'])}<br/>"
                f"<b>Year of Birth / Age:</b> {patient.get('id_age', patient['age'])} Years<br/>"
                f"<b>Gender:</b> {patient['gender']}<br/>"
                f"<b>Aadhaar / ID No:</b> {patient.get('aadhaar_no', 'XXXX-XXXX-4819')}<br/>"
                f"<b>Address:</b> 42/B, Sector 14, Urban Estate, New Delhi - 110001",
                STYLES["BodyTextCustom"]
            )
        ]
    ]
    kyc_table = Table(kyc_data, colWidths=[160, 360])
    kyc_table.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1, PRIMARY_COLOR),
        ('INNERGRID', (0,0), (-1,-1), 0.5, BORDER_COLOR),
        ('BACKGROUND', (0,0), (0,0), LIGHT_BG),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(kyc_table)
    story.append(Spacer(1, 14))

    declaration_text = (
        "<b>KYC & Insurance Verification Declaration:</b><br/>"
        "I hereby verify that the attached policy document and identity proof belong to the bona fide patient "
        "hospitalized. Any name variations or discrepancies must be vetted prior to cashless submission."
    )
    story.append(Paragraph(declaration_text, STYLES["BodyTextCustom"]))

    doc.build(story)

# ----------------------------------------------------------------------
# 5. Core Generator Logic (Hero Case & 25 Benchmark Cases)
# ----------------------------------------------------------------------

DEFAULT_HOSPITAL = {
    "name": "Apollo Spectra Speciality Hospitals",
    "address": "Plot No. 12, Outer Ring Road, Bellandur, Bengaluru - 560103 | NABH Accredited",
    "doctor_name": "Dr. Arvind Swaminathan, MD (Internal Medicine)"
}

def generate_hero_case(base_dir: Path) -> Dict[str, Any]:
    case_dir = base_dir / "case_00_mr_sharma"
    case_dir.mkdir(parents=True, exist_ok=True)

    patient_policy_name = "Rakesh Kumar Sharma"
    patient_hospital_name = "R.K. Sharma" # deliberate name mismatch!
    age = 58
    gender = "Male"
    policy_no = "MA-8849201"
    tpa = "Medi Assist"

    # a) policy_and_id.pdf
    policy_pdf_path = case_dir / "policy_and_id.pdf"
    generate_policy_and_id_pdf(
        policy_pdf_path,
        patient={
            "policy_name": patient_policy_name,
            "id_name": patient_policy_name,
            "age": age,
            "gender": gender,
            "aadhaar_no": "XXXX-XXXX-9912"
        },
        policy={
            "insurer_name": "New India Assurance Co. Ltd",
            "tpa": "Medi Assist Insurance TPA Pvt Ltd",
            "policy_no": policy_no,
            "member_id": "MA-MEM-8849201",
            "sum_insured": 500000,
            "validity": "01-Jan-2024 to 31-Dec-2024",
            "room_capping": "Rs. 5,000 / day (1% of SI)"
        }
    )

    # b) discharge_summary.pdf (deliberate name mismatch "R.K. Sharma" and intentionally thin history)
    discharge_pdf_path = case_dir / "discharge_summary.pdf"
    generate_discharge_summary_pdf(
        discharge_pdf_path,
        hospital=DEFAULT_HOSPITAL,
        patient={
            "name": patient_hospital_name,
            "age": age,
            "gender": gender,
            "uhid": "UHID-MA-88492",
            "ipd_no": "IPD-2024-4412",
            "room_type": "Twin Sharing Room (Ward 4B)",
            "tpa": tpa,
            "policy_no": policy_no
        },
        clinical={
            "diagnosis": "Community-Acquired Pneumonia",
            "icd10": "J18.9",
            "admission_date": "10-Nov-2024 10:30 AM",
            "discharge_date": "14-Nov-2024 02:00 PM",
            # Intentionally thin clinical history: omits symptom onset duration and comorbidities
            "clinical_history": "Patient presented with complaints of fever and cough. Admitted for evaluation and management.",
            "past_history": "Not recorded / Nil documented.",
            "vitals": "Pulse: 92/min | BP: 130/84 mmHg | SpO2: 94% on RA | Temp: 101.2 F | RR: 24/min",
            "hospital_course": "Patient admitted to ward. Treated with IV antibiotics, bronchodilators, and antipyretics. Symptoms improved. Discharged in stable condition.",
            "discharge_advice": "1. Tab Augmentin 625mg TDS x 5 days<br/>2. Tab Paracetamol 650mg SOS<br/>3. Review in OPD after 5 days."
        }
    )

    # c) itemized_bill.pdf (Total ₹68,400 including Room Rent (4 days), IV Ceftriaxone, CBC Lab Test, Chest X-Ray PA View ₹1,200)
    bill_pdf_path = case_dir / "itemized_bill.pdf"
    bill_items = [
        {"name": "Room Rent - Twin Sharing (4 days)", "category": "Bed Charges", "qty": 4, "rate": 4500.0},          # 18,000
        {"name": "Nursing Care & Monitoring (4 days)", "category": "Nursing", "qty": 4, "rate": 1500.0},               # 6,000
        {"name": "Consultant Physician Visits (4 days)", "category": "Doctor Fees", "qty": 4, "rate": 1500.0},        # 6,000
        {"name": "Inj. Ceftriaxone 1g IV (Vials)", "category": "Pharmacy", "qty": 8, "rate": 850.0},                   # 6,800
        {"name": "IV Infusions & Supportive Pharmacy", "category": "Pharmacy", "qty": 1, "rate": 3200.0},              # 3,200
        {"name": "Complete Blood Count (CBC) Automated", "category": "Laboratory", "qty": 1, "rate": 800.0},           # 800
        {"name": "Chest X-Ray PA View Digital", "category": "Radiology", "qty": 1, "rate": 1200.0},                    # 1,200
        {"name": "Nebulization & Respiratory Therapy", "category": "Hospital Services", "qty": 6, "rate": 700.0},     # 4,200
        {"name": "Hospital Consumables, PPE & Syringes", "category": "Consumables", "qty": 1, "rate": 3400.0},         # 3,400
        {"name": "High Dependency Care & Continuous Monitoring", "category": "Hospital Services", "qty": 4, "rate": 4700.0} # 18,800
    ] # Total = 18000 + 6000 + 6000 + 6800 + 3200 + 800 + 1200 + 4200 + 3400 + 18800 = 68,400
    generate_itemized_bill_pdf(
        bill_pdf_path,
        hospital=DEFAULT_HOSPITAL,
        patient={
            "name": patient_hospital_name,
            "age": age,
            "gender": gender,
            "uhid": "UHID-MA-88492",
            "ipd_no": "IPD-2024-4412",
            "tpa": tpa
        },
        billing={
            "bill_no": "BILL-2024-99104",
            "bill_date": "14-Nov-2024",
            "admission_date": "10-Nov-2024",
            "discharge_date": "14-Nov-2024",
            "items": bill_items
        }
    )

    # d) lab_cbc_report.pdf (Elevated WBC 16,400/µL; Chest X-Ray report intentionally omitted!)
    cbc_pdf_path = case_dir / "lab_cbc_report.pdf"
    generate_diagnostic_report_pdf(
        cbc_pdf_path,
        hospital=DEFAULT_HOSPITAL,
        patient={
            "name": patient_hospital_name,
            "age": age,
            "gender": gender,
            "uhid": "UHID-MA-88492",
            "ipd_no": "IPD-2024-4412"
        },
        report={
            "department": "DEPARTMENT OF CLINICAL PATHOLOGY",
            "sample_id": "CBC-2024-4891",
            "collected_at": "10-Nov-2024 11:00 AM",
            "reported_at": "10-Nov-2024 02:15 PM",
            "test_name": "Complete Blood Count (CBC) with Differential",
            "specimen": "EDTA Whole Blood",
            "results": [
                {"parameter": "Total Leukocyte Count (WBC)", "value": "16,400", "ref_range": "4,000 - 11,000", "units": "/µL", "flag": "HIGH"},
                {"parameter": "Neutrophils", "value": "84", "ref_range": "40 - 70", "units": "%", "flag": "HIGH"},
                {"parameter": "Lymphocytes", "value": "12", "ref_range": "20 - 40", "units": "%", "flag": "LOW"},
                {"parameter": "Eosinophils", "value": "2", "ref_range": "1 - 6", "units": "%", "flag": "NORMAL"},
                {"parameter": "Monocytes", "value": "2", "ref_range": "2 - 8", "units": "%", "flag": "NORMAL"},
                {"parameter": "Hemoglobin", "value": "13.8", "ref_range": "13.0 - 17.0", "units": "g/dL", "flag": "NORMAL"},
                {"parameter": "Platelet Count", "value": "2,40,000", "ref_range": "1,50,000 - 4,50,000", "units": "/µL", "flag": "NORMAL"}
            ],
            "narrative_findings": "Marked neutrophilic leukocytosis suggestive of acute bacterial lower respiratory tract infection.",
            "impression": "Leukocytosis with neutrophilia (16,400/µL). Clinical correlation with Chest Radiograph recommended.",
            "consultant_name": "Dr. Meera Nambiar, MD (Pathology)"
        }
    )

    return {
        "case_id": "case_00_mr_sharma",
        "folder": "data/synthetic_cases/case_00_mr_sharma",
        "patient_name": "Rakesh Kumar Sharma",
        "hospital_registered_name": "R.K. Sharma",
        "age": 58,
        "gender": "Male",
        "tpa": "Medi Assist",
        "diagnosis": "Community-Acquired Pneumonia",
        "icd10": "J18.9",
        "admission_date": "10-Nov-2024",
        "discharge_date": "14-Nov-2024",
        "stay_days": 4,
        "total_billed_amount": 68400.0,
        "pharmacy_amount": 10000.0,
        "files": [
            "policy_and_id.pdf",
            "discharge_summary.pdf",
            "itemized_bill.pdf",
            "lab_cbc_report.pdf"
        ],
        "category": "Hero Demo Case (Multi-Defect)",
        "ground_truth_errors": {
            "identity_mismatch": {
                "flag": True,
                "policy_name": "Rakesh Kumar Sharma",
                "discharge_name": "R.K. Sharma",
                "details": "Name abbreviation mismatch between KYC/Policy (Rakesh Kumar Sharma) and Hospital Discharge/Bill (R.K. Sharma)."
            },
            "missing_diagnostic_reports": {
                "flag": True,
                "missing_tests": ["Chest X-Ray PA View Digital"],
                "details": "Chest X-Ray PA View (Rs. 1,200) billed on final invoice and mandated by Medi Assist for J18.9 Pneumonia, but corresponding radiology report PDF is missing."
            },
            "thin_discharge_summary": {
                "flag": True,
                "missing_fields": ["symptom_onset_duration", "past_comorbidities"],
                "details": "Discharge summary omits symptom onset duration (how many days fever/cough lasted prior to admission) and lists comorbidities as 'Not recorded'."
            },
            "billing_diagnosis_mismatch": {
                "flag": False,
                "mismatched_items": []
            },
            "los_over_3_days_query_risk": {
                "flag": True,
                "stay_days": 4,
                "details": "Inpatient stay is 4 days (> 3 days threshold); triggers TPA requirement for indoor case papers and daily doctor progress notes."
            },
            "pharmacy_over_5k_query_risk": {
                "flag": True,
                "pharmacy_amount": 10000.0,
                "details": "Pharmacy charges total Rs. 10,000 (> Rs. 5,000 threshold); triggers requirement for batch-level itemized pharmacy bill and prescription charts."
            },
            "overall_risk_rating": "HIGH"
        }
    }

# ----------------------------------------------------------------------
# 6. Benchmark Dataset Definitions (25 Cases across 5 Archetypes)
# ----------------------------------------------------------------------

BENCHMARK_SPECS = [
    # ---------------- Category 1: Clean Claims (case_01 - case_05) ----------------
    {
        "id": "case_01",
        "category": "Clean Claim",
        "name": "Anita Desai",
        "id_name": "Anita Desai",
        "age": 32,
        "gender": "Female",
        "tpa": "Vidal Health",
        "diagnosis": "Acute Appendicitis",
        "icd10": "K35.80",
        "stay_days": 2,
        "admission_date": "04-Oct-2024",
        "discharge_date": "06-Oct-2024",
        "pharmacy_amt": 3800.0,
        "total_bill": 52000.0,
        "history": "Patient presented with severe periumbilical and right iliac fossa pain for 2 days associated with nausea and low-grade fever. No history of prior abdominal surgeries.",
        "past_history": "No known comorbidities. Non-diabetic, normotensive.",
        "tests": [
            {"type": "lab", "name": "Complete Blood Count", "file": "lab_cbc_report.pdf"},
            {"type": "radio", "name": "USG Whole Abdomen", "file": "radiology_usg_report.pdf", "impression": "Features suggestive of acute appendicitis with dilated non-compressible appendix (8.4 mm)."}
        ],
        "bill_items": [
            {"name": "Room Rent - Single Private (2 days)", "category": "Bed Charges", "qty": 2, "rate": 5000.0},
            {"name": "Laparoscopic Appendectomy OT Charges", "category": "OT & Surgeon", "qty": 1, "rate": 28000.0},
            {"name": "Anaesthesia Charges", "category": "Professional Fees", "qty": 1, "rate": 6000.0},
            {"name": "USG Whole Abdomen", "category": "Radiology", "qty": 1, "rate": 2200.0},
            {"name": "Complete Blood Count (CBC)", "category": "Laboratory", "qty": 1, "rate": 800.0},
            {"name": "IV Antibiotics & Post-op Pharmacy", "category": "Pharmacy", "qty": 1, "rate": 3800.0},
            {"name": "Consumables & Surgical Disposables", "category": "Consumables", "qty": 1, "rate": 1200.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "LOW"}
    },
    {
        "id": "case_02",
        "category": "Clean Claim",
        "name": "Sunil Kumar Verma",
        "id_name": "Sunil Kumar Verma",
        "age": 42,
        "gender": "Male",
        "tpa": "Medi Assist",
        "diagnosis": "Dengue Fever with Thrombocytopenia",
        "icd10": "A90",
        "stay_days": 3,
        "admission_date": "12-Oct-2024",
        "discharge_date": "15-Oct-2024",
        "pharmacy_amt": 3200.0,
        "total_bill": 36500.0,
        "history": "High grade fever with retro-orbital pain and myalgia for 4 days. Platelet count dropped to 48,000/µL at admission.",
        "past_history": "Hypertensive on Tab Telmisartan 40mg once daily for 3 years. No history of CAD or DM.",
        "tests": [
            {"type": "lab", "name": "Dengue NS1 Antigen & IgM ELISA", "file": "dengue_serology_report.pdf"},
            {"type": "lab", "name": "Daily Serial CBC & Platelet Count", "file": "serial_cbc_report.pdf"}
        ],
        "bill_items": [
            {"name": "Room Rent - Twin Sharing (3 days)", "category": "Bed Charges", "qty": 3, "rate": 4000.0},
            {"name": "Physician Consultant Visits", "category": "Doctor Fees", "qty": 3, "rate": 1500.0},
            {"name": "Dengue Serology (NS1 + IgM)", "category": "Laboratory", "qty": 1, "rate": 2500.0},
            {"name": "Serial CBC Monitoring (3 tests)", "category": "Laboratory", "qty": 3, "rate": 800.0},
            {"name": "IV Fluids, Antipyretics & Pharmacy", "category": "Pharmacy", "qty": 1, "rate": 3200.0},
            {"name": "Hospital Nursing & Bedside Monitoring", "category": "Nursing", "qty": 3, "rate": 1000.0},
            {"name": "Biomedical & Consumable Charges", "category": "Consumables", "qty": 1, "rate": 1900.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "LOW"}
    },
    {
        "id": "case_03",
        "category": "Clean Claim",
        "name": "Pooja Ramesh Iyer",
        "id_name": "Pooja Ramesh Iyer",
        "age": 27,
        "gender": "Female",
        "tpa": "MDIndia",
        "diagnosis": "Acute Gastroenteritis with Moderate Dehydration",
        "icd10": "A09",
        "stay_days": 2,
        "admission_date": "18-Oct-2024",
        "discharge_date": "20-Oct-2024",
        "pharmacy_amt": 2600.0,
        "total_bill": 24800.0,
        "history": "Watery loose stools (6-8 episodes/day) and vomiting for 24 hours following outside food consumption.",
        "past_history": "Nil known medical illnesses. No prior drug allergies.",
        "tests": [
            {"type": "lab", "name": "Serum Electrolytes & Renal Panel", "file": "serum_electrolytes_report.pdf"},
            {"type": "lab", "name": "Stool Routine & Microscopy", "file": "stool_routine_report.pdf"}
        ],
        "bill_items": [
            {"name": "Semi-Private Ward Charges (2 days)", "category": "Bed Charges", "qty": 2, "rate": 3500.0},
            {"name": "Duty Medical Officer & Nursing Care", "category": "Nursing", "qty": 2, "rate": 1200.0},
            {"name": "Specialist Gastroenterologist Consultation", "category": "Doctor Fees", "qty": 2, "rate": 1500.0},
            {"name": "Serum Electrolytes & Creatinine", "category": "Laboratory", "qty": 1, "rate": 1800.0},
            {"name": "Stool Routine Examination", "category": "Laboratory", "qty": 1, "rate": 600.0},
            {"name": "IV Fluids (RL/DNS) & Antiemetics", "category": "Pharmacy", "qty": 1, "rate": 2600.0},
            {"name": "IV Cannula & Infusion Sets", "category": "Consumables", "qty": 1, "rate": 900.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "LOW"}
    },
    {
        "id": "case_04",
        "category": "Clean Claim",
        "name": "Mohammad Rafiq Khan",
        "id_name": "Mohammad Rafiq Khan",
        "age": 61,
        "gender": "Male",
        "tpa": "General IRDAI",
        "diagnosis": "Type 2 Diabetes Mellitus with Cellulitis Left Foot",
        "icd10": "E11.621",
        "stay_days": 3,
        "admission_date": "22-Oct-2024",
        "discharge_date": "25-Oct-2024",
        "pharmacy_amt": 4800.0,
        "total_bill": 41200.0,
        "history": "Erythema, swelling and local warmth over left dorsum of foot for 4 days following a minor scratch. Fasting sugars uncontrolled.",
        "past_history": "Known Type 2 Diabetes for 10 years on Oral Hypoglycemic Agents (Metformin + Glimepiride). Known Hypertensive for 5 years.",
        "tests": [
            {"type": "lab", "name": "Fasting/PP Blood Glucose & HbA1c", "file": "glycemic_profile_report.pdf"},
            {"type": "lab", "name": "Wound Swab Culture & Sensitivity", "file": "pus_culture_report.pdf"}
        ],
        "bill_items": [
            {"name": "Room Rent - Twin Sharing (3 days)", "category": "Bed Charges", "qty": 3, "rate": 4200.0},
            {"name": "Endocrinologist & Surgeon Consultations", "category": "Doctor Fees", "qty": 3, "rate": 1800.0},
            {"name": "Wound Debridement & Dressing Procedure", "category": "OT & Surgeon", "qty": 1, "rate": 8500.0},
            {"name": "HbA1c & Fasting Blood Sugar", "category": "Laboratory", "qty": 1, "rate": 1500.0},
            {"name": "Pus Culture & Antibiotic Sensitivity", "category": "Laboratory", "qty": 1, "rate": 1600.0},
            {"name": "IV Antibiotics & Insulin Therapy", "category": "Pharmacy", "qty": 1, "rate": 4800.0},
            {"name": "Specialized Collagen Dressings & Consumables", "category": "Consumables", "qty": 1, "rate": 2200.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "LOW"}
    },
    {
        "id": "case_05",
        "category": "Clean Claim",
        "name": "Vikram Singh Rathore",
        "id_name": "Vikram Singh Rathore",
        "age": 49,
        "gender": "Male",
        "tpa": "Medi Assist",
        "diagnosis": "Right Inguinal Hernia (Reducible)",
        "icd10": "K40.90",
        "stay_days": 2,
        "admission_date": "28-Oct-2024",
        "discharge_date": "30-Oct-2024",
        "pharmacy_amt": 2800.0,
        "total_bill": 58000.0,
        "history": "Painful reducible swelling in right groin for 3 weeks, aggravated on coughing and lifting heavy objects.",
        "past_history": "No prior medical illnesses. Non-smoker, non-alcoholic.",
        "tests": [
            {"type": "radio", "name": "USG Inguinoscrotal Region", "file": "usg_groin_report.pdf", "impression": "Right indirect inguinal hernia containing viable omentum."}
        ],
        "bill_items": [
            {"name": "Room Rent - Private Deluxe (2 days)", "category": "Bed Charges", "qty": 2, "rate": 6000.0},
            {"name": "Laparoscopic TEP Hernioplasty Charges", "category": "OT & Surgeon", "qty": 1, "rate": 32000.0},
            {"name": "Polypropylene Mesh Implant Charges", "category": "Implants", "qty": 1, "rate": 6500.0},
            {"name": "USG Groin Digital Examination", "category": "Radiology", "qty": 1, "rate": 2200.0},
            {"name": "Post-Op Analgesics & Antibiotics", "category": "Pharmacy", "qty": 1, "rate": 2800.0},
            {"name": "Surgical Disposables & Drapes", "category": "Consumables", "qty": 1, "rate": 2500.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "LOW"}
    },

    # ---------------- Category 2: Name / Age / Identity Mismatch (case_06 - case_10) ----------------
    {
        "id": "case_06",
        "category": "Identity Discrepancy",
        "name": "Suresh C. Patel",
        "id_name": "Suresh Chandra Patel",
        "age": 47,
        "gender": "Male",
        "tpa": "Medi Assist",
        "diagnosis": "Acute Bronchitis",
        "icd10": "J20.9",
        "stay_days": 2,
        "admission_date": "01-Nov-2024",
        "discharge_date": "03-Nov-2024",
        "pharmacy_amt": 2900.0,
        "total_bill": 26000.0,
        "history": "Productive cough and chest tightness for 3 days.",
        "past_history": "Nil significant.",
        "tests": [{"type": "lab", "name": "CBC with ESR", "file": "cbc_report.pdf"}],
        "bill_items": [
            {"name": "Ward Bed Charges (2 days)", "category": "Bed Charges", "qty": 2, "rate": 3500.0},
            {"name": "Physician Consultation", "category": "Doctor Fees", "qty": 2, "rate": 1500.0},
            {"name": "CBC with ESR", "category": "Laboratory", "qty": 1, "rate": 800.0},
            {"name": "Bronchodilators & Antibiotics", "category": "Pharmacy", "qty": 1, "rate": 2900.0}
        ],
        "errors": {"identity": True, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "MEDIUM",
                   "details": "Name on Policy is 'Suresh Chandra Patel' but Hospital Discharge and Bill use abbreviated 'Suresh C. Patel'."}
    },
    {
        "id": "case_07",
        "category": "Identity Discrepancy",
        "name": "Kavita Rao",
        "id_name": "Kavita Rao",
        "age": 54, # Hospital registered age 54, but ID card age is 45!
        "id_age": 45,
        "gender": "Female",
        "tpa": "Vidal Health",
        "diagnosis": "Severe Urinary Tract Infection (Pyelonephritis)",
        "icd10": "N10",
        "stay_days": 3,
        "admission_date": "05-Nov-2024",
        "discharge_date": "08-Nov-2024",
        "pharmacy_amt": 3400.0,
        "total_bill": 34000.0,
        "history": "Flank pain, dysuria, and high-grade chills for 3 days.",
        "past_history": "Known Type 2 Diabetes for 6 years.",
        "tests": [{"type": "lab", "name": "Urine Routine & Culture", "file": "urine_culture_report.pdf"}],
        "bill_items": [
            {"name": "Twin Sharing Room (3 days)", "category": "Bed Charges", "qty": 3, "rate": 4000.0},
            {"name": "Urine Culture & Sensitivity", "category": "Laboratory", "qty": 1, "rate": 1400.0},
            {"name": "IV Antibiotics & Supportive Care", "category": "Pharmacy", "qty": 1, "rate": 3400.0}
        ],
        "errors": {"identity": True, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "HIGH",
                   "details": "Age mismatch: KYC Aadhaar Card states age 45, whereas Hospital Discharge Summary states age 54 (9-year gap)."}
    },
    {
        "id": "case_08",
        "category": "Identity Discrepancy",
        "name": "Babulal Mukesh",
        "id_name": "Mukesh Babulal Shah",
        "age": 52,
        "gender": "Male",
        "tpa": "MDIndia",
        "diagnosis": "Acute Peptic Ulcer with Gastritis",
        "icd10": "K27.9",
        "stay_days": 2,
        "admission_date": "08-Nov-2024",
        "discharge_date": "10-Nov-2024",
        "pharmacy_amt": 2800.0,
        "total_bill": 29000.0,
        "history": "Epigastric burning pain and nausea for 5 days.",
        "past_history": "History of chronic NSAID intake for joint pain.",
        "tests": [{"type": "lab", "name": "H. Pylori Antigen Test", "file": "hpylori_report.pdf"}],
        "bill_items": [
            {"name": "Hospital Bed (2 days)", "category": "Bed Charges", "qty": 2, "rate": 4000.0},
            {"name": "H. Pylori Serology", "category": "Laboratory", "qty": 1, "rate": 1800.0},
            {"name": "IV Pantoprazole & Mucosal Protectants", "category": "Pharmacy", "qty": 1, "rate": 2800.0}
        ],
        "errors": {"identity": True, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "HIGH",
                   "details": "First/Middle/Last name permutation: Policy states 'Mukesh Babulal Shah', hospital admitted as 'Babulal Mukesh'."}
    },
    {
        "id": "case_09",
        "category": "Identity Discrepancy",
        "name": "Lakshmi Narayanan",
        "id_name": "Lakshmi Narayanan",
        "age": 39,
        "gender": "Female", # Policy states Male, hospital says Female
        "policy_gender": "Male",
        "tpa": "General IRDAI",
        "diagnosis": "Ovarian Cyst Torsion",
        "icd10": "N83.0",
        "stay_days": 2,
        "admission_date": "11-Nov-2024",
        "discharge_date": "13-Nov-2024",
        "pharmacy_amt": 3100.0,
        "total_bill": 48000.0,
        "history": "Acute lower quadrant pelvic pain for 18 hours.",
        "past_history": "Nil.",
        "tests": [{"type": "radio", "name": "Pelvic Ultrasound", "file": "pelvic_usg_report.pdf", "impression": "Left ovarian cyst torsion."}],
        "bill_items": [
            {"name": "Private Bed Charges (2 days)", "category": "Bed Charges", "qty": 2, "rate": 5000.0},
            {"name": "Emergency Laparoscopy OT", "category": "OT & Surgeon", "qty": 1, "rate": 25000.0},
            {"name": "Pelvic Ultrasound Doppler", "category": "Radiology", "qty": 1, "rate": 2400.0}
        ],
        "errors": {"identity": True, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "HIGH",
                   "details": "Gender mismatch: Policy record has Gender as 'Male', whereas patient hospitalized for gynecological procedure with Gender 'Female'."}
    },
    {
        "id": "case_10",
        "category": "Identity Discrepancy",
        "name": "Priyanka Chowdhary",
        "id_name": "Priyanka Choudhary",
        "age": 29,
        "gender": "Female",
        "tpa": "Medi Assist",
        "diagnosis": "Acute Sinusitis with High Pyrexia",
        "icd10": "J01.90",
        "stay_days": 2,
        "admission_date": "13-Nov-2024",
        "discharge_date": "15-Nov-2024",
        "pharmacy_amt": 2200.0,
        "total_bill": 21500.0,
        "history": "Facial pressure, purulent nasal discharge, and fever for 4 days.",
        "past_history": "Allergic rhinitis.",
        "tests": [{"type": "lab", "name": "CBC & ESR", "file": "cbc_report.pdf"}],
        "bill_items": [
            {"name": "Twin Sharing Bed (2 days)", "category": "Bed Charges", "qty": 2, "rate": 3500.0},
            {"name": "ENT Consultant Evaluation", "category": "Doctor Fees", "qty": 2, "rate": 1500.0},
            {"name": "Nasal Decongestants & Antibiotics", "category": "Pharmacy", "qty": 1, "rate": 2200.0}
        ],
        "errors": {"identity": True, "missing_doc": False, "thin_hist": False, "mismatch": False, "risk": "MEDIUM",
                   "details": "Surname orthographic mismatch: 'Chowdhary' on hospital summary vs 'Choudhary' on Aadhaar KYC."}
    },

    # ---------------- Category 3: Missing Billed Diagnostic Reports (case_11 - case_15) ----------------
    {
        "id": "case_11",
        "category": "Missing Diagnostic Report",
        "name": "Harishankar Tiwari",
        "id_name": "Harishankar Tiwari",
        "age": 62,
        "gender": "Male",
        "tpa": "Medi Assist",
        "diagnosis": "Acute Coronary Syndrome - Unstable Angina",
        "icd10": "I20.0",
        "stay_days": 3,
        "admission_date": "14-Nov-2024",
        "discharge_date": "17-Nov-2024",
        "pharmacy_amt": 4200.0,
        "total_bill": 64000.0,
        "history": "Retro-sternal chest discomfort on exertion radiating to left arm for 3 days.",
        "past_history": "Hypertensive for 8 years, Dyslipidemia.",
        "tests": [
            {"type": "lab", "name": "Serial ECG Tracing", "file": "ecg_tracing_report.pdf"}
            # Troponin-I is billed at Rs. 3,500 but PDF report is omitted!
        ],
        "bill_items": [
            {"name": "ICU Bed Charges (2 days)", "category": "Bed Charges", "qty": 2, "rate": 8000.0},
            {"name": "Stepdown Ward (1 day)", "category": "Bed Charges", "qty": 1, "rate": 4500.0},
            {"name": "Quantitative Troponin-I Cardiac Biomarker", "category": "Laboratory", "qty": 1, "rate": 3500.0},
            {"name": "12-Lead Electrocardiogram (ECG)", "category": "Diagnostics", "qty": 2, "rate": 600.0},
            {"name": "2D Echocardiogram with Doppler", "category": "Cardiology", "qty": 1, "rate": 3800.0},
            {"name": "Antiplatelets, Statins & Heparin Infusion", "category": "Pharmacy", "qty": 1, "rate": 4200.0}
        ],
        "errors": {"identity": False, "missing_doc": True, "thin_hist": False, "mismatch": False, "risk": "CRITICAL",
                   "missing_tests": ["Quantitative Troponin-I Cardiac Biomarker"],
                   "details": "Quantitative Troponin-I test billed at Rs. 3,500, but no diagnostic lab report PDF is included."}
    },
    {
        "id": "case_12",
        "category": "Missing Diagnostic Report",
        "name": "Manju Bhargava",
        "id_name": "Manju Bhargava",
        "age": 48,
        "gender": "Female",
        "tpa": "Vidal Health",
        "diagnosis": "Acute Cholecystitis with Cholelithiasis",
        "icd10": "K81.0",
        "stay_days": 2,
        "admission_date": "16-Nov-2024",
        "discharge_date": "18-Nov-2024",
        "pharmacy_amt": 3500.0,
        "total_bill": 54000.0,
        "history": "Severe right upper quadrant biliary pain and vomiting for 24 hours.",
        "past_history": "History of recurrent dyspepsia.",
        "tests": [
            {"type": "lab", "name": "Liver Function Tests (LFT)", "file": "lft_report.pdf"}
            # USG Whole Abdomen billed at Rs. 2,200 is omitted!
        ],
        "bill_items": [
            {"name": "Private Room (2 days)", "category": "Bed Charges", "qty": 2, "rate": 5000.0},
            {"name": "Laparoscopic Cholecystectomy Surgery", "category": "OT & Surgeon", "qty": 1, "rate": 30000.0},
            {"name": "USG Whole Abdomen & Pelvis", "category": "Radiology", "qty": 1, "rate": 2200.0},
            {"name": "Liver Function Tests", "category": "Laboratory", "qty": 1, "rate": 1600.0},
            {"name": "IV Antibiotics & Analgesics", "category": "Pharmacy", "qty": 1, "rate": 3500.0}
        ],
        "errors": {"identity": False, "missing_doc": True, "thin_hist": False, "mismatch": False, "risk": "HIGH",
                   "missing_tests": ["USG Whole Abdomen & Pelvis"],
                   "details": "USG Whole Abdomen (Rs. 2,200) billed on final invoice, but ultrasound radiology report PDF is missing."}
    },
    {
        "id": "case_13",
        "category": "Missing Diagnostic Report",
        "name": "Devendra Yadav",
        "id_name": "Devendra Yadav",
        "age": 35,
        "gender": "Male",
        "tpa": "MDIndia",
        "diagnosis": "Closed Head Injury - Cerebral Concussion",
        "icd10": "S06.0",
        "stay_days": 2,
        "admission_date": "19-Nov-2024",
        "discharge_date": "21-Nov-2024",
        "pharmacy_amt": 3100.0,
        "total_bill": 38000.0,
        "history": "Road traffic accident (fall from two wheeler) with brief loss of consciousness and vomiting.",
        "past_history": "Nil.",
        "tests": [
            {"type": "lab", "name": "Routine Hematology & Coagulation", "file": "coagulation_profile.pdf"}
            # NCCT Head billed at Rs. 6,500 is omitted!
        ],
        "bill_items": [
            {"name": "Twin Sharing Bed (2 days)", "category": "Bed Charges", "qty": 2, "rate": 4500.0},
            {"name": "Neuro-trauma Observation & Monitoring", "category": "Doctor Fees", "qty": 2, "rate": 2000.0},
            {"name": "NCCT Brain / Head Scan (Plain)", "category": "Radiology", "qty": 1, "rate": 6500.0},
            {"name": "Antiedema Measures (Inj. Mannitol)", "category": "Pharmacy", "qty": 1, "rate": 3100.0}
        ],
        "errors": {"identity": False, "missing_doc": True, "thin_hist": False, "mismatch": False, "risk": "CRITICAL",
                   "missing_tests": ["NCCT Brain / Head Scan (Plain)"],
                   "details": "NCCT Head scan billed at Rs. 6,500 to rule out intracranial bleed, but the CT radiologist report PDF is missing."}
    },
    {
        "id": "case_14",
        "category": "Missing Diagnostic Report",
        "name": "Simran Kaur",
        "id_name": "Simran Kaur",
        "age": 28,
        "gender": "Female",
        "tpa": "General IRDAI",
        "diagnosis": "Right Knee Anterior Cruciate Ligament (ACL) Tear",
        "icd10": "S83.5",
        "stay_days": 2,
        "admission_date": "21-Nov-2024",
        "discharge_date": "23-Nov-2024",
        "pharmacy_amt": 2800.0,
        "total_bill": 62000.0,
        "history": "Twisting injury to right knee during sports activity with acute swelling and inability to bear weight.",
        "past_history": "Nil.",
        "tests": [
            {"type": "lab", "name": "Pre-operative Blood Work", "file": "preop_labs.pdf"}
            # MRI Knee Joint billed at Rs. 7,500 is omitted!
        ],
        "bill_items": [
            {"name": "Single Deluxe Room (2 days)", "category": "Bed Charges", "qty": 2, "rate": 6000.0},
            {"name": "Arthroscopic ACL Reconstruction Surgery", "category": "OT & Surgeon", "qty": 1, "rate": 35000.0},
            {"name": "Endobutton & Bioabsorbable Screw Implant", "category": "Implants", "qty": 1, "rate": 8500.0},
            {"name": "MRI Right Knee Joint Dedicated Protocol", "category": "Radiology", "qty": 1, "rate": 7500.0},
            {"name": "Post-Op Pharmacy & Knee Brace", "category": "Pharmacy", "qty": 1, "rate": 2800.0}
        ],
        "errors": {"identity": False, "missing_doc": True, "thin_hist": False, "mismatch": False, "risk": "CRITICAL",
                   "missing_tests": ["MRI Right Knee Joint Dedicated Protocol"],
                   "details": "MRI Knee Joint billed at Rs. 7,500 justifying ACL reconstruction is missing from the claim packet."}
    },
    {
        "id": "case_15",
        "category": "Missing Diagnostic Report",
        "name": "Gaurav Malhotra",
        "id_name": "Gaurav Malhotra",
        "age": 44,
        "gender": "Male",
        "tpa": "Medi Assist",
        "diagnosis": "Right Ureteric Calculus with Acute Renal Colic",
        "icd10": "N20.1",
        "stay_days": 2,
        "admission_date": "24-Nov-2024",
        "discharge_date": "26-Nov-2024",
        "pharmacy_amt": 3200.0,
        "total_bill": 49000.0,
        "history": "Acute spasmodic right flank pain radiating to groin for 12 hours with microscopic hematuria.",
        "past_history": "History of renal calculi 2 years ago.",
        "tests": [
            {"type": "lab", "name": "Renal Function & Urine Analysis", "file": "rft_urine_report.pdf"}
            # NCCT KUB billed at Rs. 4,800 is omitted!
        ],
        "bill_items": [
            {"name": "Twin Sharing Room (2 days)", "category": "Bed Charges", "qty": 2, "rate": 4500.0},
            {"name": "Ureteroscopic Laser Lithotripsy (URSL)", "category": "OT & Surgeon", "qty": 1, "rate": 28000.0},
            {"name": "DJ Stent Placement", "category": "Implants", "qty": 1, "rate": 5500.0},
            {"name": "Non-Contrast CT (NCCT) KUB Region", "category": "Radiology", "qty": 1, "rate": 4800.0},
            {"name": "Analgesics, Antispasmodics & IV Fluids", "category": "Pharmacy", "qty": 1, "rate": 3200.0}
        ],
        "errors": {"identity": False, "missing_doc": True, "thin_hist": False, "mismatch": False, "risk": "CRITICAL",
                   "missing_tests": ["Non-Contrast CT (NCCT) KUB Region"],
                   "details": "NCCT KUB (Rs. 4,800) confirming calculus size and location is billed on the invoice but the PDF scan report is missing."}
    },

    # ---------------- Category 4: Thin Discharge Summary (case_16 - case_20) ----------------
    {
        "id": "case_16",
        "category": "Thin Clinical Documentation",
        "name": "Nandini Sengupta",
        "id_name": "Nandini Sengupta",
        "age": 51,
        "gender": "Female",
        "tpa": "Medi Assist",
        "diagnosis": "Community-Acquired Pneumonia",
        "icd10": "J18.9",
        "stay_days": 3,
        "admission_date": "26-Nov-2024",
        "discharge_date": "29-Nov-2024",
        "pharmacy_amt": 3800.0,
        "total_bill": 42000.0,
        # Intentionally thin history: NO onset duration, NO comorbidities
        "history": "Patient came with cough and breathlessness. Evaluated and managed with antibiotics.",
        "past_history": "Not specified.",
        "tests": [
            {"type": "lab", "name": "CBC with Diff", "file": "cbc_report.pdf"},
            {"type": "radio", "name": "Chest X-Ray PA View", "file": "chest_xray_report.pdf", "impression": "Right lower lobe bronchopneumonic consolidation."}
        ],
        "bill_items": [
            {"name": "Twin Sharing Room (3 days)", "category": "Bed Charges", "qty": 3, "rate": 4000.0},
            {"name": "Consultant Pulmonologist Visits", "category": "Doctor Fees", "qty": 3, "rate": 1500.0},
            {"name": "Digital Chest X-Ray", "category": "Radiology", "qty": 1, "rate": 1200.0},
            {"name": "CBC Automated", "category": "Laboratory", "qty": 1, "rate": 800.0},
            {"name": "IV Antibiotics & Inhalers", "category": "Pharmacy", "qty": 1, "rate": 3800.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": True, "mismatch": False, "risk": "HIGH",
                   "missing_fields": ["symptom_onset_duration", "past_comorbidities"],
                   "details": "Discharge summary completely omits symptom onset duration and leaves comorbidities as 'Not specified'."}
    },
    {
        "id": "case_17",
        "category": "Thin Clinical Documentation",
        "name": "Ashok Kumar Aggarwal",
        "id_name": "Ashok Kumar Aggarwal",
        "age": 66,
        "gender": "Male",
        "tpa": "Vidal Health",
        "diagnosis": "Essential Hypertension with Hypertensive Urgency",
        "icd10": "I10",
        "stay_days": 2,
        "admission_date": "28-Nov-2024",
        "discharge_date": "30-Nov-2024",
        "pharmacy_amt": 2600.0,
        "total_bill": 27000.0,
        # Thin history: NO vitals on admission, NO comorbidity details
        "history": "Admitted with high blood pressure and headache.",
        "past_history": "History of high BP.",
        "vitals": "Vitals: Stable.",
        "tests": [{"type": "lab", "name": "Serum Electrolytes & ECG", "file": "cardiac_workup.pdf"}],
        "bill_items": [
            {"name": "High Dependency Unit (2 days)", "category": "Bed Charges", "qty": 2, "rate": 6000.0},
            {"name": "Cardiologist Management", "category": "Doctor Fees", "qty": 2, "rate": 2000.0},
            {"name": "IV Antihypertensives (Nitroglycerin/Labetalol)", "category": "Pharmacy", "qty": 1, "rate": 2600.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": True, "mismatch": False, "risk": "HIGH",
                   "missing_fields": ["vitals_on_admission", "symptom_onset_duration"],
                   "details": "Admission vitals documented merely as 'Stable' without numeric BP values to medically justify HDU admission."}
    },
    {
        "id": "case_18",
        "category": "Thin Clinical Documentation",
        "name": "Bhavna Trivedi",
        "id_name": "Bhavna Trivedi",
        "age": 37,
        "gender": "Female",
        "tpa": "MDIndia",
        "diagnosis": "Acute Viral Hepatitis (Unspecified)",
        "icd10": "B19.9",
        "stay_days": 3,
        "admission_date": "01-Dec-2024",
        "discharge_date": "04-Dec-2024",
        "pharmacy_amt": 3100.0,
        "total_bill": 32000.0,
        "history": "Complaints of jaundice, anorexia, and mild abdominal discomfort.",
        "past_history": "Nil documented.",
        "tests": [{"type": "lab", "name": "Viral Markers & LFT Panel", "file": "viral_hepatitis_panel.pdf"}],
        "bill_items": [
            {"name": "Twin Sharing Ward (3 days)", "category": "Bed Charges", "qty": 3, "rate": 4000.0},
            {"name": "Physician Visits (3 days)", "category": "Doctor Fees", "qty": 3, "rate": 1500.0},
            {"name": "LFT & Hepatitis Serology", "category": "Laboratory", "qty": 1, "rate": 3200.0},
            {"name": "Supportive Hepatoprotective Medications", "category": "Pharmacy", "qty": 1, "rate": 3100.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": True, "mismatch": False, "risk": "MEDIUM",
                   "missing_fields": ["symptom_onset_duration"],
                   "details": "Duration of icterus and presenting symptoms omitted from clinical summary."}
    },
    {
        "id": "case_19",
        "category": "Thin Clinical Documentation",
        "name": "Kishore Chhabra",
        "id_name": "Kishore Chhabra",
        "age": 59,
        "gender": "Male",
        "tpa": "General IRDAI",
        "diagnosis": "Chronic Kidney Disease - Stage 3 with Fluid Overload",
        "icd10": "N18.3",
        "stay_days": 3,
        "admission_date": "03-Dec-2024",
        "discharge_date": "06-Dec-2024",
        "pharmacy_amt": 4200.0,
        "total_bill": 43500.0,
        "history": "Bilateral pedal edema and breathlessness on lying down.",
        "past_history": "Patient has kidney disease.",
        "tests": [{"type": "lab", "name": "Renal Panel, eGFR & Urine Protein", "file": "nephrology_labs.pdf"}],
        "bill_items": [
            {"name": "Inpatient Ward Bed (3 days)", "category": "Bed Charges", "qty": 3, "rate": 4500.0},
            {"name": "Nephrologist Consultations", "category": "Doctor Fees", "qty": 3, "rate": 2000.0},
            {"name": "Renal Function & Electrolytes", "category": "Laboratory", "qty": 1, "rate": 2200.0},
            {"name": "IV Diuretics & Phosphate Binders", "category": "Pharmacy", "qty": 1, "rate": 4200.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": True, "mismatch": False, "risk": "HIGH",
                   "missing_fields": ["past_comorbidities", "symptom_onset_duration"],
                   "details": "Lacks chronicity duration, underlying etiology (Diabetic vs Hypertensive nephropathy), and baseline creatinine status."}
    },
    {
        "id": "case_20",
        "category": "Thin Clinical Documentation",
        "name": "Farida Begum",
        "id_name": "Farida Begum",
        "age": 46,
        "gender": "Female",
        "tpa": "Medi Assist",
        "diagnosis": "Bronchial Asthma with Acute Exacerbation",
        "icd10": "J45.901",
        "stay_days": 2,
        "admission_date": "05-Dec-2024",
        "discharge_date": "07-Dec-2024",
        "pharmacy_amt": 3500.0,
        "total_bill": 28500.0,
        "history": "Admitted with wheezing and respiratory distress.",
        "past_history": "Asthmatic.",
        "tests": [{"type": "lab", "name": "Arterial Blood Gas (ABG) & CBC", "file": "abg_report.pdf"}],
        "bill_items": [
            {"name": "Ward Bed Charges (2 days)", "category": "Bed Charges", "qty": 2, "rate": 3800.0},
            {"name": "Nebulization & Inhalation Charges", "category": "Hospital Services", "qty": 1, "rate": 2400.0},
            {"name": "IV Corticosteroids & Bronchodilators", "category": "Pharmacy", "qty": 1, "rate": 3500.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": True, "mismatch": False, "risk": "MEDIUM",
                   "missing_fields": ["symptom_onset_duration", "trigger_factor"],
                   "details": "Lacks trigger factors, baseline PEFR/SpO2 readings, and history of past hospitalizations/ICU admissions."}
    },

    # ---------------- Category 5: Diagnosis - Bill / ICD-10 Mismatch (case_21 - case_25) ----------------
    {
        "id": "case_21",
        "category": "Billing-Diagnosis Inconsistency",
        "name": "Manish Gupta",
        "id_name": "Manish Gupta",
        "age": 36,
        "gender": "Male",
        "tpa": "Medi Assist",
        "diagnosis": "Acute Gastroenteritis with Dehydration",
        "icd10": "A09",
        "stay_days": 2,
        "admission_date": "07-Dec-2024",
        "discharge_date": "09-Dec-2024",
        "pharmacy_amt": 2500.0,
        "total_bill": 42000.0,
        "history": "Vomiting and loose stools for 24 hours.",
        "past_history": "Nil.",
        "tests": [{"type": "lab", "name": "Stool Routine & Electrolytes", "file": "stool_electrolytes.pdf"}],
        # Mismatch: Orthopedic Arthroscopy Shaver Blade & Anchor billed for Gastroenteritis!
        "bill_items": [
            {"name": "Ward Bed (2 days)", "category": "Bed Charges", "qty": 2, "rate": 3500.0},
            {"name": "Gastroenterology Consultation", "category": "Doctor Fees", "qty": 2, "rate": 1500.0},
            {"name": "Ortho Arthroscopy Shaver Blade & Suture Anchor", "category": "Surgical Implants", "qty": 1, "rate": 14000.0},
            {"name": "IV Fluids & Antiemetics", "category": "Pharmacy", "qty": 1, "rate": 2500.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": True, "risk": "CRITICAL",
                   "incompatible_items": ["Ortho Arthroscopy Shaver Blade & Suture Anchor"],
                   "details": "Severe billing anomaly: Arthroscopy surgical hardware (Rs. 14,000) billed under medical admission for Acute Gastroenteritis (ICD-10 A09)."}
    },
    {
        "id": "case_22",
        "category": "Billing-Diagnosis Inconsistency",
        "name": "Rajendra Prasad Joshi",
        "id_name": "Rajendra Prasad Joshi",
        "age": 43,
        "gender": "Male",
        "tpa": "Vidal Health",
        "diagnosis": "Pyrexia of Unknown Origin (PUO) / Viral Fever",
        "icd10": "R50.9",
        "stay_days": 3,
        "admission_date": "09-Dec-2024",
        "discharge_date": "12-Dec-2024",
        "pharmacy_amt": 3200.0,
        "total_bill": 68000.0,
        "history": "Unexplained continuous fever for 6 days with chills.",
        "past_history": "No known chronic illnesses.",
        "tests": [{"type": "lab", "name": "Fever Diagnostic Profile", "file": "fever_profile.pdf"}],
        # Mismatch: Cardiac Pacemaker Lead / Catheter billed under PUO admission!
        "bill_items": [
            {"name": "Twin Sharing Room (3 days)", "category": "Bed Charges", "qty": 3, "rate": 4000.0},
            {"name": "Fever Workup (Blood Culture, Malarial Ag, Typhidot)", "category": "Laboratory", "qty": 1, "rate": 3800.0},
            {"name": "Cardiology Pacemaker Lead & Introducer Sheath", "category": "Cardiology Consumables", "qty": 1, "rate": 32000.0},
            {"name": "Antipyretics & Supportive IV Infusions", "category": "Pharmacy", "qty": 1, "rate": 3200.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": True, "risk": "CRITICAL",
                   "incompatible_items": ["Cardiology Pacemaker Lead & Introducer Sheath"],
                   "details": "Major billing inconsistency: Cardiac Pacemaker hardware (Rs. 32,000) billed for Pyrexia of Unknown Origin (R50.9) with no cardiac diagnosis."}
    },
    {
        "id": "case_23",
        "category": "Billing-Diagnosis Inconsistency",
        "name": "Shailaja Nambisan",
        "id_name": "Shailaja Nambisan",
        "age": 67,
        "gender": "Female",
        "tpa": "MDIndia",
        "diagnosis": "Senile Nuclear Cataract Right Eye",
        "icd10": "H26.9",
        "stay_days": 1,
        "admission_date": "12-Dec-2024",
        "discharge_date": "13-Dec-2024",
        "pharmacy_amt": 1800.0,
        "total_bill": 48500.0,
        "history": "Progressive painless blurring of vision in right eye for 6 months.",
        "past_history": "Hypertension on medication.",
        "tests": [{"type": "lab", "name": "Ophthalmic Biometry & IOL Master", "file": "biometry_report.pdf"}],
        # Mismatch: Laparoscopic Trocar & Clip Applicator billed for Cataract!
        "bill_items": [
            {"name": "Day Care / Short Stay Room", "category": "Bed Charges", "qty": 1, "rate": 3000.0},
            {"name": "Phacoemulsification with Foldable IOL Surgery", "category": "OT & Surgeon", "qty": 1, "rate": 22000.0},
            {"name": "Laparoscopic Trocar & Titanium Clip Applicator", "category": "Laparoscopic Consumables", "qty": 1, "rate": 18500.0},
            {"name": "Post-Op Eye Drops & Ophthalmic Antibiotics", "category": "Pharmacy", "qty": 1, "rate": 1800.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": True, "risk": "CRITICAL",
                   "incompatible_items": ["Laparoscopic Trocar & Titanium Clip Applicator"],
                   "details": "Abdominal laparoscopic consumables (Rs. 18,500) billed under ophthalmic cataract surgery (H26.9)."}
    },
    {
        "id": "case_24",
        "category": "Billing-Diagnosis Inconsistency",
        "name": "Kailash Chand Saxena",
        "id_name": "Kailash Chand Saxena",
        "age": 55,
        "gender": "Male",
        "tpa": "General IRDAI",
        "diagnosis": "Acute Urinary Tract Infection (UTI)",
        "icd10": "N39.0",
        "stay_days": 2,
        "admission_date": "14-Dec-2024",
        "discharge_date": "16-Dec-2024",
        "pharmacy_amt": 2800.0,
        "total_bill": 47000.0,
        "history": "Dysuria, burning micturition, and suprapubic pain for 3 days.",
        "past_history": "Type 2 Diabetes Mellitus.",
        "tests": [{"type": "lab", "name": "Urine Routine & Culture", "file": "urine_exam.pdf"}],
        # Mismatch: Orthopedic Dynamic Hip Screw (DHS) Plate billed for UTI!
        "bill_items": [
            {"name": "Inpatient Ward Bed (2 days)", "category": "Bed Charges", "qty": 2, "rate": 3800.0},
            {"name": "Orthopedic Dynamic Hip Screw (DHS) Plate & Barrel", "category": "Ortho Implants", "qty": 1, "rate": 24000.0},
            {"name": "Physician & Urologist Consultations", "category": "Doctor Fees", "qty": 2, "rate": 1500.0},
            {"name": "IV Antibiotics (Ceftriaxone) & Infusions", "category": "Pharmacy", "qty": 1, "rate": 2800.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": True, "risk": "CRITICAL",
                   "incompatible_items": ["Orthopedic Dynamic Hip Screw (DHS) Plate & Barrel"],
                   "details": "Orthopedic trauma implant (DHS plate, Rs. 24,000) billed under medical admission for Urinary Tract Infection (N39.0)."}
    },
    {
        "id": "case_25",
        "category": "Billing-Diagnosis Inconsistency",
        "name": "Tanvi Bhatnagar",
        "id_name": "Tanvi Bhatnagar",
        "age": 31,
        "gender": "Female",
        "tpa": "Medi Assist",
        "diagnosis": "Acute Severe Migraine Headache",
        "icd10": "G43.909",
        "stay_days": 2,
        "admission_date": "16-Dec-2024",
        "discharge_date": "18-Dec-2024",
        "pharmacy_amt": 3400.0,
        "total_bill": 39000.0,
        "history": "Unilateral throbbing headache with photophobia and nausea for 36 hours.",
        "past_history": "History of recurrent migraines.",
        "tests": [{"type": "radio", "name": "MRI Brain Screening", "file": "mri_brain_screening.pdf", "impression": "Normal brain parenchyma. No acute intracranial pathology."}],
        # Mismatch: Coronary Angiography Contrast & Sheath billed for Migraine!
        "bill_items": [
            {"name": "Private Bed Charges (2 days)", "category": "Bed Charges", "qty": 2, "rate": 4500.0},
            {"name": "Coronary Angiography Contrast Dye & Radial Sheath", "category": "Cath Lab Consumables", "qty": 1, "rate": 16000.0},
            {"name": "MRI Brain Screening Plain", "category": "Radiology", "qty": 1, "rate": 5500.0},
            {"name": "Triptans, Analgesics & IV Fluids", "category": "Pharmacy", "qty": 1, "rate": 3400.0}
        ],
        "errors": {"identity": False, "missing_doc": False, "thin_hist": False, "mismatch": True, "risk": "CRITICAL",
                   "incompatible_items": ["Coronary Angiography Contrast Dye & Radial Sheath"],
                   "details": "Cardiac catheterization consumable (Rs. 16,000) billed for neurological admission of Acute Migraine (G43.909)."}
    }
]

def generate_benchmark_case(spec: Dict[str, Any], base_dir: Path) -> Dict[str, Any]:
    case_dir = base_dir / spec["id"]
    case_dir.mkdir(parents=True, exist_ok=True)

    files_generated = []

    # 1. Policy & ID PDF
    policy_file = "policy_and_id.pdf"
    policy_pdf_path = case_dir / policy_file
    generate_policy_and_id_pdf(
        policy_pdf_path,
        patient={
            "policy_name": spec.get("id_name", spec["name"]),
            "id_name": spec.get("id_name", spec["name"]),
            "age": spec.get("id_age", spec["age"]),
            "gender": spec.get("policy_gender", spec["gender"]),
            "aadhaar_no": f"XXXX-XXXX-{random.randint(1000, 9999)}"
        },
        policy={
            "insurer_name": "Star Health & Allied Insurance Co Ltd",
            "tpa": f"{spec['tpa']} Insurance TPA",
            "policy_no": f"POL-{spec['tpa'][:3].upper()}-{random.randint(100000, 999999)}",
            "member_id": f"MEM-{random.randint(10000, 99999)}",
            "sum_insured": 500000,
            "validity": "01-Jan-2024 to 31-Dec-2024",
            "room_capping": "1% of SI"
        }
    )
    files_generated.append(policy_file)

    # 2. Discharge Summary PDF
    summary_file = "discharge_summary.pdf"
    summary_pdf_path = case_dir / summary_file
    generate_discharge_summary_pdf(
        summary_pdf_path,
        hospital=DEFAULT_HOSPITAL,
        patient={
            "name": spec["name"],
            "age": spec["age"],
            "gender": spec["gender"],
            "uhid": f"UHID-{spec['id'].upper()}-8819",
            "ipd_no": f"IPD-2024-{random.randint(1000, 9999)}",
            "room_type": "Inpatient Ward / Private",
            "tpa": spec["tpa"],
            "policy_no": f"POL-{spec['tpa'][:3].upper()}-99182"
        },
        clinical={
            "diagnosis": spec["diagnosis"],
            "icd10": spec["icd10"],
            "admission_date": f"{spec['admission_date']} 10:00 AM",
            "discharge_date": f"{spec['discharge_date']} 03:00 PM",
            "clinical_history": spec["history"],
            "past_history": spec["past_history"],
            "vitals": spec.get("vitals", "Pulse: 80 bpm | BP: 120/80 mmHg | SpO2: 98% on RA | Temp: 98.6 F"),
            "hospital_course": "Patient underwent designated clinical management and responded favorably. Discharged stable.",
            "discharge_advice": "Follow medications as advised. Review in OPD as indicated."
        }
    )
    files_generated.append(summary_file)

    # 3. Itemized Bill PDF
    bill_file = "itemized_bill.pdf"
    bill_pdf_path = case_dir / bill_file
    generate_itemized_bill_pdf(
        bill_pdf_path,
        hospital=DEFAULT_HOSPITAL,
        patient={
            "name": spec["name"],
            "age": spec["age"],
            "gender": spec["gender"],
            "uhid": f"UHID-{spec['id'].upper()}-8819",
            "ipd_no": f"IPD-2024-9182",
            "tpa": spec["tpa"]
        },
        billing={
            "bill_no": f"BILL-2024-{random.randint(50000, 99999)}",
            "bill_date": spec["discharge_date"],
            "admission_date": spec["admission_date"],
            "discharge_date": spec["discharge_date"],
            "items": spec["bill_items"]
        }
    )
    files_generated.append(bill_file)

    # 4. Diagnostic Reports (if any)
    for test in spec.get("tests", []):
        test_file = test["file"]
        test_pdf_path = case_dir / test_file
        generate_diagnostic_report_pdf(
            test_pdf_path,
            hospital=DEFAULT_HOSPITAL,
            patient={
                "name": spec["name"],
                "age": spec["age"],
                "gender": spec["gender"],
                "uhid": f"UHID-{spec['id'].upper()}-8819",
                "ipd_no": f"IPD-2024-9182"
            },
            report={
                "department": "DEPARTMENT OF CLINICAL INVESTIGATIONS",
                "sample_id": f"SAMP-{random.randint(10000, 99999)}",
                "collected_at": f"{spec['admission_date']} 11:30 AM",
                "reported_at": f"{spec['admission_date']} 04:00 PM",
                "test_name": test["name"],
                "narrative_findings": test.get("impression", "All test parameters and values within acceptable physiological limits."),
                "impression": test.get("impression", "Normal report findings consistent with clinical presentation.")
            }
        )
        files_generated.append(test_file)

    err = spec["errors"]
    return {
        "case_id": spec["id"],
        "folder": f"data/synthetic_cases/{spec['id']}",
        "patient_name": spec["name"],
        "hospital_registered_name": spec["name"],
        "age": spec["age"],
        "gender": spec["gender"],
        "tpa": spec["tpa"],
        "diagnosis": spec["diagnosis"],
        "icd10": spec["icd10"],
        "admission_date": spec["admission_date"],
        "discharge_date": spec["discharge_date"],
        "stay_days": spec["stay_days"],
        "total_billed_amount": spec["total_bill"],
        "pharmacy_amount": spec["pharmacy_amt"],
        "files": files_generated,
        "category": spec["category"],
        "ground_truth_errors": {
            "identity_mismatch": {
                "flag": err.get("identity", False),
                "policy_name": spec.get("id_name", spec["name"]),
                "discharge_name": spec["name"],
                "details": err.get("details", "") if err.get("identity") else ""
            },
            "missing_diagnostic_reports": {
                "flag": err.get("missing_doc", False),
                "missing_tests": err.get("missing_tests", []),
                "details": err.get("details", "") if err.get("missing_doc") else ""
            },
            "thin_discharge_summary": {
                "flag": err.get("thin_hist", False),
                "missing_fields": err.get("missing_fields", []),
                "details": err.get("details", "") if err.get("thin_hist") else ""
            },
            "billing_diagnosis_mismatch": {
                "flag": err.get("mismatch", False),
                "incompatible_items": err.get("incompatible_items", []),
                "details": err.get("details", "") if err.get("mismatch") else ""
            },
            "los_over_3_days_query_risk": {
                "flag": spec["stay_days"] > 3,
                "stay_days": spec["stay_days"],
                "details": "Length of stay > 3 days triggers indoor case paper review." if spec["stay_days"] > 3 else ""
            },
            "pharmacy_over_5k_query_risk": {
                "flag": spec["pharmacy_amt"] > 5000.0,
                "pharmacy_amount": spec["pharmacy_amt"],
                "details": "Pharmacy charges > Rs. 5,000 trigger itemized breakup scrutiny." if spec["pharmacy_amt"] > 5000.0 else ""
            },
            "overall_risk_rating": err.get("risk", "LOW")
        }
    }

def main():
    print("=" * 70)
    print("ClaimReady AI - Synthetic Hospital Claim PDF & Manifest Generator")
    print("=" * 70)

    # Anchor paths relative to claimready-ai root
    script_path = Path(__file__).resolve()
    claimready_root = script_path.parent.parent
    synthetic_cases_dir = claimready_root / "data" / "synthetic_cases"
    synthetic_cases_dir.mkdir(parents=True, exist_ok=True)

    manifest_entries = []

    # 1. Generate Hero Demo Case (case_00_mr_sharma)
    print("\n[1/3] Generating Hero Demo Case (case_00_mr_sharma)...")
    hero_meta = generate_hero_case(synthetic_cases_dir)
    manifest_entries.append(hero_meta)
    print(f"  -> Generated {len(hero_meta['files'])} PDFs in {hero_meta['folder']}")

    # 2. Generate 25 Benchmark Cases (case_01 - case_25)
    print("\n[2/3] Generating 25 Benchmark Dataset Cases...")
    for idx, spec in enumerate(BENCHMARK_SPECS, 1):
        meta = generate_benchmark_case(spec, synthetic_cases_dir)
        manifest_entries.append(meta)
        print(f"  -> [{idx:02d}/25] {meta['case_id']}: {meta['diagnosis']} ({meta['category']}) -> {len(meta['files'])} PDFs")

    # 3. Save Manifest.json
    manifest_path = synthetic_cases_dir / "manifest.json"
    manifest_data = {
        "version": "1.0.0",
        "description": "Ground-truth error manifest for ClaimReady AI synthetic claim dossiers",
        "total_cases": len(manifest_entries),
        "categories_breakdown": {
            "Hero Demo Multi-Defect": 1,
            "Clean Claims": 5,
            "Identity Discrepancies": 5,
            "Missing Diagnostic Reports": 5,
            "Thin Clinical Documentation": 5,
            "Billing-Diagnosis Inconsistencies": 5
        },
        "cases": manifest_entries
    }

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2)

    print("\n[3/3] Manifest successfully written!")
    print(f"  -> Saved {len(manifest_entries)} cases to {manifest_path}")
    print("\nGenerator completed successfully.")

if __name__ == "__main__":
    main()
