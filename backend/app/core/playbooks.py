"""Seeded enterprise policy playbooks (including Malaysia PDPA 2010 + 2024 Amendment principles)."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.models import Playbook

BUILTIN_PLAYBOOKS: list[dict] = [
    {
        "id": "corporate_msa",
        "name": "General Corporate MSA",
        "description": "Balanced commercial guardrails for vendor master service agreements and supplier contracts.",
        "jurisdiction": "Global / Malaysia",
        "rules": [
            {
                "clause_key": "payment_terms_days",
                "label": "Payment Terms",
                "rule_type": "max_number",
                "threshold": 30,
                "warn_threshold": 45,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Payment terms shall be Net 30 days from receipt of a valid, undisputed invoice.",
            },
            {
                "clause_key": "auto_renewal_notice_days",
                "label": "Auto-Renewal Cancellation Notice",
                "rule_type": "max_number",
                "threshold": 30,
                "warn_threshold": 60,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Either party may opt out of renewal by providing at least 30 days' written notice prior to term end.",
            },
            {
                "clause_key": "liability_cap_months",
                "label": "Limitation of Liability Cap",
                "rule_type": "min_number",
                "threshold": 12,
                "warn_threshold": 6,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Each party's aggregate liability shall be capped at 12 months' fees paid or payable preceding the claim (excluding confidentiality/IP/data breach).",
            },
            {
                "clause_key": "price_increase_cap_pct",
                "label": "Annual Price Increase Cap",
                "rule_type": "max_number",
                "threshold": 5,
                "warn_threshold": 8,
                "severity_on_fail": "WARN",
                "redline_template": "Renewal fees may increase by no more than 5% or CPI, whichever is lower, with 60 days' advance notice.",
            },
            {
                "clause_key": "termination_for_convenience",
                "label": "Termination for Convenience",
                "rule_type": "require_true",
                "severity_on_fail": "WARN",
                "redline_template": "Customer may terminate for convenience upon 30 days' written notice with a pro-rata refund of prepaid unused fees.",
            },
            {
                "clause_key": "breach_notification_hours",
                "label": "Data Breach Notification Window",
                "rule_type": "max_number",
                "threshold": 72,
                "warn_threshold": 96,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Vendor shall notify Customer in writing within 72 hours of becoming aware of any confirmed or suspected personal data breach.",
            },
            {
                "clause_key": "ip_ownership_customer",
                "label": "Customer Data & Deliverables IP",
                "rule_type": "require_true",
                "severity_on_fail": "BLOCKER",
                "redline_template": "Customer retains sole ownership of all Customer Data, inputs, and custom deliverables produced under this Agreement.",
            },
        ],
    },
    {
        "id": "malaysia_pdpa_vendor",
        "name": "Malaysia PDPA 2024 Vendor Privacy",
        "description": "Data processing & vendor onboarding checks aligned with Malaysia PDPA 2010 and 2024 Amendment requirements.",
        "jurisdiction": "Malaysia (PDPA)",
        "rules": [
            {
                "clause_key": "breach_notification_hours",
                "label": "Mandatory Breach Notification (≤72h)",
                "rule_type": "max_number",
                "threshold": 72,
                "warn_threshold": 72,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Data Processor shall notify Data Controller without undue delay and no later than 72 hours after detecting a personal data breach to support PDPA Commissioner reporting.",
            },
            {
                "clause_key": "dpo_specified",
                "label": "Data Protection Officer (DPO) Contact",
                "rule_type": "require_true",
                "severity_on_fail": "WARN",
                "redline_template": "Vendor shall designate and disclose contact details for its appointed Data Protection Officer (DPO) for privacy escalations.",
            },
            {
                "clause_key": "cross_border_safeguards",
                "label": "Cross-Border Transfer Safeguards",
                "rule_type": "require_true",
                "severity_on_fail": "BLOCKER",
                "redline_template": "No Personal Data shall be transferred outside Malaysia without prior written consent and adequate contractual safeguards.",
            },
            {
                "clause_key": "data_deletion_on_exit",
                "label": "Data Return / Deletion on Termination",
                "rule_type": "require_true",
                "severity_on_fail": "BLOCKER",
                "redline_template": "Within 30 days of termination, Vendor shall return Customer Data in a portable format and permanently delete remaining copies, certifying deletion in writing.",
            },
            {
                "clause_key": "liability_cap_months",
                "label": "Liability Cap (≥12 Months)",
                "rule_type": "min_number",
                "threshold": 12,
                "warn_threshold": 6,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Liability for confidentiality or personal data breaches shall be excluded from general caps or subject to a super-cap of at least 24 months' fees.",
            },
        ],
    },
    {
        "id": "saas_subscription",
        "name": "SaaS / Cloud Subscription",
        "description": "Fast pre-approval checks for SaaS renewals, cloud tools, and annual software licenses.",
        "jurisdiction": "Global",
        "rules": [
            {
                "clause_key": "auto_renewal_notice_days",
                "label": "Auto-Renewal Opt-Out Window",
                "rule_type": "max_number",
                "threshold": 30,
                "warn_threshold": 45,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Auto-renewal requires written reminder 45 days prior and allows opt-out up to 30 days before renewal.",
            },
            {
                "clause_key": "price_increase_cap_pct",
                "label": "Renewal Price Cap",
                "rule_type": "max_number",
                "threshold": 5,
                "warn_threshold": 7,
                "severity_on_fail": "BLOCKER",
                "redline_template": "Subscription fees are locked during the initial term and capped at a maximum 5% increase upon renewal.",
            },
            {
                "clause_key": "sla_uptime_pct",
                "label": "Uptime SLA Guarantee",
                "rule_type": "min_number",
                "threshold": 99.9,
                "warn_threshold": 99.5,
                "severity_on_fail": "WARN",
                "redline_template": "Vendor warrants at least 99.9% monthly uptime availability with tiered service credits for downtime.",
            },
            {
                "clause_key": "data_deletion_on_exit",
                "label": "Post-Exit Data Export & Deletion",
                "rule_type": "require_true",
                "severity_on_fail": "BLOCKER",
                "redline_template": "Customer shall have 30 days post-termination to export all workspace data before certified permanent deletion.",
            },
        ],
    },
    {
        "id": "mutual_nda",
        "name": "Mutual NDA",
        "description": "Standard review rules for mutual non-disclosure agreements before sharing proprietary info.",
        "jurisdiction": "Global / Malaysia",
        "rules": [
            {
                "clause_key": "mutual_confidentiality",
                "label": "Mutual Obligations",
                "rule_type": "require_true",
                "severity_on_fail": "BLOCKER",
                "redline_template": "Confidentiality obligations shall apply equally and mutually to both parties' Confidential Information.",
            },
            {
                "clause_key": "data_deletion_on_exit",
                "label": "Return / Destroy on Request",
                "rule_type": "require_true",
                "severity_on_fail": "WARN",
                "redline_template": "Receiving Party shall return or destroy Confidential Information within 15 business days of written request.",
            },
            {
                "clause_key": "payment_terms_days",
                "label": "No Unexpected Payment Obligations",
                "rule_type": "max_number",
                "threshold": 30,
                "warn_threshold": 45,
                "severity_on_fail": "WARN",
                "redline_template": "Remove payment obligations or ensure Net 30 minimum payment term.",
            },
        ],
    },
]


def seed_builtin_playbooks(db: Session) -> None:
    """Insert missing built-in playbooks without overwriting user customizations."""
    existing_ids = {row[0] for row in db.query(Playbook.id).all()}
    added = 0
    for pb in BUILTIN_PLAYBOOKS:
        if pb["id"] not in existing_ids:
            db.add(
                Playbook(
                    id=pb["id"],
                    name=pb["name"],
                    description=pb["description"],
                    jurisdiction=pb["jurisdiction"],
                    rules_json=json.dumps(pb["rules"]),
                    is_builtin=True,
                )
            )
            added += 1
    if added:
        db.commit()
