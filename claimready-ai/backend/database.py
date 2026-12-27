"""ClaimReady AI - SQLite Audit Database
Persists claim audit records, structured extractions, clerk overrides,
and immutable hospital action logs for compliance with Indian DPDP Act 2023
and NABH clinical audit standards.
"""

import sqlite3
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "claimready.db"

def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes SQLite schema for cases and audit logs."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS cases (
        case_id TEXT PRIMARY KEY,
        patient_label TEXT,
        tpa_name TEXT,
        initial_score INTEGER,
        current_score INTEGER,
        status TEXT,
        extracted_json TEXT,
        violations_json TEXT,
        overrides_json TEXT,
        created_at TEXT,
        updated_at TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_id TEXT,
        action TEXT,
        clerk_id TEXT,
        details TEXT,
        timestamp TEXT
    );
    """)

    conn.commit()
    conn.close()

# Initialize immediately on import
init_db()

def get_current_iso_time() -> str:
    return datetime.now(timezone.utc).isoformat()

def save_case(
    case_id: str,
    patient_label: str,
    tpa_name: str,
    initial_score: int,
    current_score: int,
    status: str,
    extracted_data: Dict[str, Any],
    violations_data: Dict[str, Any],
    overrides_data: Optional[Dict[str, Any]] = None,
    clerk_id: str = "SYSTEM"
) -> Dict[str, Any]:
    """Inserts or updates a claim audit record and writes an audit log."""
    now_iso = get_current_iso_time()
    overrides_json_str = json.dumps(overrides_data or {})
    extracted_json_str = json.dumps(extracted_data)
    violations_json_str = json.dumps(violations_data)

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT created_at FROM cases WHERE case_id = ?", (case_id,))
    existing = cursor.fetchone()

    if existing:
        cursor.execute("""
            UPDATE cases SET
                patient_label = ?,
                tpa_name = ?,
                initial_score = ?,
                current_score = ?,
                status = ?,
                extracted_json = ?,
                violations_json = ?,
                overrides_json = ?,
                updated_at = ?
            WHERE case_id = ?
        """, (
            patient_label, tpa_name, initial_score, current_score,
            status, extracted_json_str, violations_json_str,
            overrides_json_str, now_iso, case_id
        ))
    else:
        cursor.execute("""
            INSERT INTO cases (
                case_id, patient_label, tpa_name, initial_score, current_score,
                status, extracted_json, violations_json, overrides_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            case_id, patient_label, tpa_name, initial_score, current_score,
            status, extracted_json_str, violations_json_str,
            overrides_json_str, now_iso, now_iso
        ))

    # Audit log entry
    cursor.execute("""
        INSERT INTO audit_logs (case_id, action, clerk_id, details, timestamp)
        VALUES (?, ?, ?, ?, ?)
    """, (
        case_id,
        "UPDATE_CASE" if existing else "INITIAL_AUDIT",
        clerk_id,
        json.dumps({"initial_score": initial_score, "current_score": current_score, "status": status}),
        now_iso
    ))

    conn.commit()
    conn.close()

    return get_case(case_id)


def get_case(case_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves full case record with parsed JSON structures."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,))
    row = cursor.fetchone()
    conn.close()

    if not row:
        return None

    return {
        "case_id": row["case_id"],
        "patient_label": row["patient_label"],
        "tpa_name": row["tpa_name"],
        "initial_score": row["initial_score"],
        "current_score": row["current_score"],
        "status": row["status"],
        "extracted_data": json.loads(row["extracted_json"]),
        "violations_data": json.loads(row["violations_json"]),
        "overrides_data": json.loads(row["overrides_json"] or "{}"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"]
    }


def list_cases() -> List[Dict[str, Any]]:
    """Returns list of all audited cases."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT case_id, patient_label, tpa_name, initial_score, current_score, status, updated_at FROM cases ORDER BY updated_at DESC")
    rows = cursor.fetchall()
    conn.close()

    return [dict(r) for r in rows]


def record_override(
    case_id: str,
    overrides: Dict[str, Any],
    new_score: int,
    new_violations: Dict[str, Any],
    clerk_id: str = "CLERK_DEFAULT"
) -> Optional[Dict[str, Any]]:
    """Records clerk overrides, updates the score, and logs the human action."""
    now_iso = get_current_iso_time()
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE cases SET
            current_score = ?,
            status = 'REVISED',
            violations_json = ?,
            overrides_json = ?,
            updated_at = ?
        WHERE case_id = ?
    """, (
        new_score,
        json.dumps(new_violations),
        json.dumps(overrides),
        now_iso,
        case_id
    ))

    cursor.execute("""
        INSERT INTO audit_logs (case_id, action, clerk_id, details, timestamp)
        VALUES (?, 'CLERK_OVERRIDE', ?, ?, ?)
    """, (
        case_id,
        clerk_id,
        json.dumps({"new_score": new_score, "applied_overrides": overrides}),
        now_iso
    ))

    conn.commit()
    conn.close()

    return get_case(case_id)


def approve_case(case_id: str, clerk_id: str = "SUPERVISOR") -> Optional[Dict[str, Any]]:
    """Marks case as APPROVED and logs final sign-off."""
    now_iso = get_current_iso_time()
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE cases SET
            status = 'APPROVED',
            updated_at = ?
        WHERE case_id = ?
    """, (now_iso, case_id))

    cursor.execute("""
        INSERT INTO audit_logs (case_id, action, clerk_id, details, timestamp)
        VALUES (?, 'FINAL_APPROVAL', ?, ?, ?)
    """, (
        case_id,
        clerk_id,
        json.dumps({"status": "APPROVED", "signoff_by": clerk_id}),
        now_iso
    ))

    conn.commit()
    conn.close()

    return get_case(case_id)


def get_audit_logs(case_id: str) -> List[Dict[str, Any]]:
    """Returns chronological audit log entries for a case."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_logs WHERE case_id = ? ORDER BY id ASC", (case_id,))
    rows = cursor.fetchall()
    conn.close()

    return [
        {
            "id": r["id"],
            "case_id": r["case_id"],
            "action": r["action"],
            "clerk_id": r["clerk_id"],
            "details": json.loads(r["details"]),
            "timestamp": r["timestamp"]
        }
        for r in rows
    ]
