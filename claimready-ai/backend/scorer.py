"""ClaimReady AI - Deterministic 0-100 Claim Readiness Scorer
Calculates pre-submission claim audit scores, categorizes claims into risk bands,
and estimates discharge authorization Turnaround Time (TAT) in accordance with
IRDAI cashless settlement guidelines.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from backend.rules_engine import RuleViolation, RuleEvaluationResult

PENALTY_WEIGHTS = {
    # Diagnostic reports
    "RULE-DIAG-XRAY": 20,
    "RULE-DIAG-MANDATORY": 20,
    "RULE-BILL-UNATTACHED": 20,
    # Identity mismatches
    "RULE-ID-001": 15,
    "RULE-ID-AGE": 15,
    # Billing & ICD format
    "RULE-ICD-FORMAT": 15,
    "RULE-BILL-MISMATCH": 15,
    # Clinical history gaps
    "RULE-CLIN-DUR": 10,
    "RULE-CLIN-COMORB": 10,
    # Stay duration and pharmacy threshold triggers
    "RULE-STAY-001": 10,
    "RULE-BILL-PHARM": 10,
    "DEFAULT": 10
}

def get_penalty_points(rule_id: str) -> int:
    """Returns weighted penalty deduction for a given rule ID."""
    if rule_id in PENALTY_WEIGHTS:
        return PENALTY_WEIGHTS[rule_id]
    for prefix in ["RULE-BILL-UNATTACHED", "RULE-DIAG", "RULE-ID", "RULE-CLIN", "RULE-BILL", "RULE-STAY"]:
        if rule_id.startswith(prefix) and prefix in PENALTY_WEIGHTS:
            return PENALTY_WEIGHTS[prefix]
    return PENALTY_WEIGHTS["DEFAULT"]


class PenaltyItem(BaseModel):
    rule_id: str
    rule_name: str
    points_deducted: int
    reason: str
    category: str


class ScoringResult(BaseModel):
    initial_score: int = Field(description="Initial raw audit score prior to clerk overrides")
    current_score: int = Field(description="Recalculated audit score including clerk overrides")
    risk_band: str = Field(description="Risk band: READY (85-100), REVIEW_REQUIRED (60-84), HIGH_RISK (0-59)")
    status_label: str = Field(description="User-facing status label")
    penalty_breakdown: List[PenaltyItem] = Field(default_factory=list)
    resolved_penalties: List[PenaltyItem] = Field(default_factory=list)
    estimated_discharge_tat: str = Field(description="Estimated insurer discharge authorization TAT")


def calculate_readiness_score(rule_result: RuleEvaluationResult) -> ScoringResult:
    """Calculates deterministic 0-100 claim readiness score from rule evaluation violations."""
    all_violations = rule_result.violations

    active_penalties: List[PenaltyItem] = []
    resolved_penalties: List[PenaltyItem] = []

    initial_deductions = 0
    current_deductions = 0

    for v in all_violations:
        points = get_penalty_points(v.rule_id)
        p_item = PenaltyItem(
            rule_id=v.rule_id,
            rule_name=v.rule_name,
            points_deducted=points,
            reason=v.description,
            category=v.category
        )
        initial_deductions += points

        if v.is_resolved:
            resolved_penalties.append(p_item)
        else:
            active_penalties.append(p_item)
            current_deductions += points

    initial_score = max(0, min(100, 100 - initial_deductions))
    current_score = max(0, min(100, 100 - current_deductions))

    # Risk band and TAT determination
    if current_score >= 85:
        risk_band = "READY"
        status_label = "Ready to Submit (Zero/Low Query Risk)"
        estimated_tat = "~1.5–2 hrs (IRDAI 3-hr compliant)"
    elif current_score >= 60:
        risk_band = "REVIEW_REQUIRED"
        status_label = "Fix Flagged Gaps Before Submission"
        estimated_tat = "~3.5–5 hrs (Clarification query likely)"
    else:
        risk_band = "HIGH_RISK"
        status_label = "High Query / Rejection Risk"
        estimated_tat = "5–7+ hrs (Query loop likely)"

    return ScoringResult(
        initial_score=initial_score,
        current_score=current_score,
        risk_band=risk_band,
        status_label=status_label,
        penalty_breakdown=active_penalties,
        resolved_penalties=resolved_penalties,
        estimated_discharge_tat=estimated_tat
    )
