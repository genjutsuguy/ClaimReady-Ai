"""ClaimReady AI - OCR & Document Ingestion Service
Extracts page-by-page text from PDFs or image files using PyMuPDF (fitz) with
multimodal Gemini Vision fallback for scanned documents or image inputs.
Classifies documents into TPA-relevant categories.
"""

import os
import io
from pathlib import Path
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

import fitz  # PyMuPDF
from PIL import Image

load_dotenv(override=True)

# Supported classification categories
DOC_TYPES = [
    "discharge_summary",
    "itemized_bill",
    "diagnostic_report",
    "id_card",
    "policy_card",
    "other"
]

def classify_document(doc_name: str, full_text: str) -> str:
    """Classifies a document based on filename and extracted textual cues."""
    fname_lower = Path(doc_name).name.lower()
    text_lower = full_text.lower()

    # 1. Discharge Summary
    if any(k in fname_lower for k in ["discharge", "summary"]):
        return "discharge_summary"
    if any(k in text_lower for k in [
        "discharge summary", "inpatient discharge", "clinical summary",
        "course in hospital", "condition at discharge", "admission date & time"
    ]):
        return "discharge_summary"

    # 2. Itemized Bill / Invoice
    if any(k in fname_lower for k in ["bill", "invoice", "tariff", "receipt"]):
        return "itemized_bill"
    if any(k in text_lower for k in [
        "itemized invoice", "final bill", "hospital bill", "rate (rs.)",
        "total (rs.)", "total claimed amount", "bed charges", "bill no"
    ]):
        return "itemized_bill"

    # 3. Diagnostic / Lab / Radiology Report
    if any(k in fname_lower for k in ["lab", "report", "cbc", "xray", "x-ray", "usg", "mri", "ct", "pathology", "radiology"]):
        return "diagnostic_report"
    if any(k in text_lower for k in [
        "department of clinical", "test report", "biological reference range",
        "observed value", "specimen type", "impression / conclusion", "radiology report"
    ]):
        return "diagnostic_report"

    # 4. Policy Card / Health Insurance Schedule
    if any(k in fname_lower for k in ["policy", "insurance", "tpa", "ecard", "e-card"]):
        return "policy_card"
    if any(k in text_lower for k in [
        "health insurance e-card", "policy schedule", "sum insured",
        "policy validity", "member id", "tpa toll-free", "room rent eligibility"
    ]):
        return "policy_card"

    # 5. Government ID Card
    if any(k in fname_lower for k in ["id", "aadhaar", "voter", "kyc", "pan"]):
        return "id_card"
    if any(k in text_lower for k in [
        "government of india", "aadhaar", "uidai", "proof of identity",
        "election commission of india", "voter id"
    ]):
        return "id_card"

    return "other"


def ocr_image_with_gemini(image_bytes: bytes, mime_type: str = "image/png") -> str:
    """Uses Gemini Multimodal Vision via google-genai to extract text from a scanned page."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return "[SCANNED PAGE: Gemini API Key not configured for visual OCR]"

    try:
        from google import genai
        from google.genai import types

        model_name = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
        client = genai.Client(api_key=api_key)

        response = client.models.generate_content(
            model=model_name,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                "Extract all text from this medical / hospital document image verbatim. "
                "Preserve numbers, table cells, headers, and section names exactly."
            ]
        )
        return response.text or ""
    except Exception as e:
        return f"[SCANNED PAGE OCR FAILED: {str(e)}]"


def process_documents(file_paths: List[str]) -> List[Dict[str, Any]]:
    """Accepts a list of file paths (PDFs, PNG, JPG).
    Extracts page-by-page text using PyMuPDF.
    If a page has < 40 characters or the file is an image, renders it to PNG and falls
    back to Gemini multimodal OCR.
    Classifies each document and returns structured page dictionaries.
    """
    structured_pages: List[Dict[str, Any]] = []

    for file_path_str in file_paths:
        file_path = Path(file_path_str)
        if not file_path.exists():
            continue

        doc_name = file_path.name
        suffix = file_path.suffix.lower()

        # Handle standalone image files
        if suffix in [".png", ".jpg", ".jpeg", ".tiff", ".bmp"]:
            with open(file_path, "rb") as img_f:
                img_bytes = img_f.read()
            mime = "image/png" if suffix == ".png" else "image/jpeg"
            extracted_text = ocr_image_with_gemini(img_bytes, mime_type=mime)
            doc_type = classify_document(doc_name, extracted_text)
            structured_pages.append({
                "doc_name": doc_name,
                "doc_type": doc_type,
                "page": 1,
                "text": extracted_text
            })
            continue

        # Handle PDF documents
        if suffix == ".pdf":
            try:
                doc = fitz.open(file_path)
            except Exception as e:
                structured_pages.append({
                    "doc_name": doc_name,
                    "doc_type": "other",
                    "page": 1,
                    "text": f"[CORRUPT PDF: {str(e)}]"
                })
                continue

            # First pass: collect full document text to classify the document accurately
            doc_full_text = []
            page_texts = []
            for page_idx in range(len(doc)):
                page = doc[page_idx]
                text = page.get_text()

                # If text is very short (< 40 chars), treat as scanned image
                if len(text.strip()) < 40:
                    pix = page.get_pixmap(dpi=200)
                    img_bytes = pix.tobytes("png")
                    text = ocr_image_with_gemini(img_bytes, mime_type="image/png")

                page_texts.append(text)
                doc_full_text.append(text)

            full_doc_str = "\n".join(doc_full_text)
            doc_type = classify_document(doc_name, full_doc_str)

            for page_num, text in enumerate(page_texts, start=1):
                structured_pages.append({
                    "doc_name": doc_name,
                    "doc_type": doc_type,
                    "page": page_num,
                    "text": text
                })

            doc.close()

    return structured_pages


def extract_text_from_pdf(pdf_path: str) -> Dict[str, Any]:
    """Compatibility helper returning full text and per-page structures for a single PDF."""
    pages = process_documents([pdf_path])
    full_text = "\n\n".join(p["text"] for p in pages)
    doc_type = pages[0]["doc_type"] if pages else "other"
    return {
        "pdf_path": pdf_path,
        "doc_type": doc_type,
        "pages": pages,
        "text": full_text
    }
