"""ClaimReady AI - DPDP Act 2023 Compliant PII Privacy Masker
Runs 100% locally before any text is transmitted to external LLM services.
Redacts Aadhaar numbers, Indian mobile numbers, emails, and street addresses.
Performs deterministic cross-document patient name tokenization:
- Maps identical normalized names to the same token (PATIENT_NAME_1)
- Maps variant or abbreviated names to distinct tokens (PATIENT_NAME_2)
- Maintains an in-memory reversible mapping for downstream rule evaluation.
"""

import re
from typing import List, Dict, Any, Tuple, Optional

# Regex Patterns for PII
AADHAAR_PATTERN = re.compile(r'\b(?:\d{4}[ -]?\d{4}[ -]?(\d{4})|[X\d]{4}[ -]?[X\d]{4}[ -]?(\d{4}))\b')
PHONE_PATTERN = re.compile(r'(?:\+91[\s-]?)?[6789]\d{9}\b')
EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')
ADDRESS_LINE_PATTERN = re.compile(
    r'(?:Address:\s*)([^\n]+(?:\n\s*[^\n]+)?)',
    re.IGNORECASE
)
STREET_PIN_PATTERN = re.compile(
    r'\b(?:\d{1,4}[A-Za-z]?[/,-]?\s*(?:Sector|Street|Road|Nagar|Urban Estate|Plot|Lane|Block|Avenue|Colony|Enclave)[^,\n]+(?:,[^,\n]+)*,\s*(?:[A-Za-z\s]+)?\s*-\s*\d{6})\b',
    re.IGNORECASE
)

# Patient Name Header Patterns
NAME_HEADER_PATTERNS = [
    re.compile(r'(?:Patient Name|Insured Member Name|Name of Patient|Patient)\s*[:\-]\s*([A-Za-z. ]+)', re.IGNORECASE),
    re.compile(r'(?:Name)\s*[:\-]\s*([A-Za-z. ]+)', re.IGNORECASE)
]

TITLES_TO_STRIP = ["mr.", "mr", "mrs.", "mrs", "ms.", "ms", "dr.", "dr", "master", "baby", "smt.", "smt", "shri", "shri."]


def clean_name_string(raw_name: str) -> str:
    """Strips leading titles, trailing labels, and whitespace from a candidate name."""
    s = raw_name.strip()
    # Strip everything after a newline, pipe, slash, or common table column delimiter
    s = re.split(r'[\n\r|\t,/]', s)[0].strip()
    # Remove metadata labels that might follow on the same line (e.g. UHID, Age, IPD)
    s = re.split(r'(?:UHID|Age|IPD|Reg|Gender|Room|Sex|Bed)\b', s, flags=re.IGNORECASE)[0].strip()

    tokens = s.split()
    if tokens and tokens[0].lower() in TITLES_TO_STRIP:
        tokens = tokens[1:]
    return " ".join(tokens).strip()


def normalize_name_key(name: str) -> str:
    """Normalizes a name string for equality grouping (e.g. casing and whitespace)."""
    return re.sub(r'\s+', ' ', name.strip().lower())


def discover_patient_names_across_docs(documents: List[Dict[str, Any]]) -> List[str]:
    """Scans all documents to identify patient name mentions from key headers."""
    discovered_names = []
    seen = set()

    for doc in documents:
        text = doc.get("text", "")
        for pat in NAME_HEADER_PATTERNS:
            for match in pat.finditer(text):
                candidate = clean_name_string(match.group(1))
                if len(candidate) >= 3 and not any(kw in candidate.lower() for kw in ["hospital", "doctor", "tpa", "bill", "report", "verified"]):
                    norm = normalize_name_key(candidate)
                    if norm not in seen:
                        seen.add(norm)
                        discovered_names.append(candidate)
    return discovered_names


def build_name_token_mapping(names_list: List[str]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Builds deterministic token mapping:
    - raw_to_token: maps raw name string -> 'PATIENT_NAME_X'
    - token_to_raw: reversible in-memory map
    Different string representations (e.g. 'Rakesh Kumar Sharma' vs 'R.K. Sharma')
    get distinct tokens.
    """
    raw_to_token = {}
    token_to_raw = {}
    norm_to_token = {}
    token_counter = 1

    # Sort names by length descending so longer strings get processed first
    for raw_name in sorted(names_list, key=len, reverse=True):
        norm = normalize_name_key(raw_name)
        if norm not in norm_to_token:
            token = f"PATIENT_NAME_{token_counter}"
            norm_to_token[norm] = token
            token_to_raw[token] = raw_name
            token_counter += 1
        raw_to_token[raw_name] = norm_to_token[norm]

    return raw_to_token, token_to_raw


def mask_text_content(
    text: str,
    raw_to_token: Dict[str, str]
) -> Tuple[str, Dict[str, int]]:
    """Applies PII redaction and name tokenization to a single text string."""
    counts = {
        "aadhaar": 0,
        "phone": 0,
        "email": 0,
        "address": 0,
        "names": 0
    }

    # 1. Mask Aadhaar numbers -> XXXX-XXXX-<last4>
    def mask_aadhaar(m):
        counts["aadhaar"] += 1
        last4 = m.group(1) or m.group(2)
        return f"XXXX-XXXX-{last4}"
    masked = AADHAAR_PATTERN.sub(mask_aadhaar, text)

    # 2. Mask Phone numbers
    def mask_phone(m):
        counts["phone"] += 1
        return "[MASKED_PHONE]"
    masked = PHONE_PATTERN.sub(mask_phone, masked)

    # 3. Mask Email addresses
    def mask_email(m):
        counts["email"] += 1
        return "[MASKED_EMAIL]"
    masked = EMAIL_PATTERN.sub(mask_email, masked)

    # 4. Mask Street Addresses
    def mask_address(m):
        counts["address"] += 1
        return "[MASKED_ADDRESS]"
    masked = STREET_PIN_PATTERN.sub(mask_address, masked)

    def mask_addr_line(m):
        counts["address"] += 1
        return "Address: [MASKED_ADDRESS]"
    masked = ADDRESS_LINE_PATTERN.sub(mask_addr_line, masked)

    # 5. Deterministic Name Token Replacement
    # Sort keys descending to avoid partial replacements (e.g. "Rakesh Kumar Sharma" before "Sharma")
    for raw_name, token in sorted(raw_to_token.items(), key=lambda x: len(x[0]), reverse=True):
        pattern = re.compile(r'\b' + re.escape(raw_name) + r'\b', re.IGNORECASE)
        matches = len(pattern.findall(masked))
        if matches > 0:
            counts["names"] += matches
            masked = pattern.sub(token, masked)

    return masked, counts


def mask_claim_documents(documents: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Main entrypoint for DPDP Act 2023 PII Masking:
    - Scans all page documents to discover candidate patient names.
    - Creates deterministic name tokens for distinct names across files.
    - Redacts sensitive identifiers (Aadhaar, Phone, Email, Address).
    - Returns masked document structures, redaction summary counts, and the reversible name_token_map.
    """
    candidate_names = discover_patient_names_across_docs(documents)
    raw_to_token, name_token_map = build_name_token_mapping(candidate_names)

    total_counts = {
        "aadhaar": 0,
        "phone": 0,
        "email": 0,
        "address": 0,
        "names": 0
    }

    masked_documents = []
    for doc in documents:
        orig_text = doc.get("text", "")
        masked_txt, counts = mask_text_content(orig_text, raw_to_token)

        for k in total_counts:
            total_counts[k] += counts[k]

        masked_doc = dict(doc)
        masked_doc["text"] = masked_txt
        masked_doc["is_masked"] = True
        masked_documents.append(masked_doc)

    return {
        "masked_documents": masked_documents,
        "redaction_counts": total_counts,
        "name_token_map": name_token_map
    }


def mask_pii(text: str) -> Dict[str, Any]:
    """Compatibility helper for single-text string masking."""
    dummy_docs = [{"doc_name": "input.txt", "doc_type": "other", "page": 1, "text": text}]
    result = mask_claim_documents(dummy_docs)
    return {
        "masked_text": result["masked_documents"][0]["text"],
        "redaction_counts": result["redaction_counts"],
        "name_token_map": result["name_token_map"]
    }
