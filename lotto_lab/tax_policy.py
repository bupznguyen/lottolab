"""Versioned Tax Policy Layer for LottoLab.

Maintains explicit, auditable lottery personal income tax policies.
Distinguishes historical thresholds (<= 2026-06-30: 10M VND)
from current regulations under Decree 253/2026/ND-CP (>= 2026-07-01: 20M VND).

Tax Semantics:
For lottery winnings under Vietnam tax law, taxable income is the amount
exceeding the threshold on ONE lottery ticket received in ONE drawing.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Dict, Any, Sequence

@dataclass(frozen=True)
class TaxPolicy:
    policy_id: str
    country: str
    effective_from: Optional[str]
    effective_to: Optional[str]
    threshold_vnd: float
    tax_rate: float
    basis: str
    source_name: str
    source_url: str
    verified_at: str
    status: str

# Historical policy (Prior to 01/07/2026)
VI_LOTTERY_PRE_2026_07_01 = TaxPolicy(
    policy_id="VI_LOTTERY_PRE_2026_07_01",
    country="VN",
    effective_from=None,
    effective_to="2026-06-30",
    threshold_vnd=10_000_000.0,
    tax_rate=0.10,
    basis="Per ticket per drawing exceeding statutory threshold (10M VND)",
    source_name="Luật Thuế TNCN & Thông tư 111/2013/TT-BTC",
    source_url="https://thuvienphapluat.vn/van-ban/Thue-Phi-Le-Phi/Thong-tu-111-2013-TT-BTC-huong-dan-Luat-thue-thu-nhap-ca-nhan-va-Nghi-dinh-65-2013-ND-CP-205356.aspx",
    verified_at="2026-06-30",
    status="HISTORICAL"
)

# Current policy (From 01/07/2026 under Decree 253/2026/ND-CP)
VI_LOTTERY_FROM_2026_07_01 = TaxPolicy(
    policy_id="VI_LOTTERY_FROM_2026_07_01",
    country="VN",
    effective_from="2026-07-01",
    effective_to=None,
    threshold_vnd=20_000_000.0,
    tax_rate=0.10,
    basis="Per ticket per drawing exceeding statutory threshold (20M VND)",
    source_name="Nghị định 253/2026/NĐ-CP ngày 30/06/2026",
    source_url="https://vanban.chinhphu.vn/?docid=218684&pageid=27160&typegroupid=4",
    verified_at="2026-07-01",
    status="CURRENT"
)

TAX_POLICIES: Dict[str, TaxPolicy] = {
    VI_LOTTERY_PRE_2026_07_01.policy_id: VI_LOTTERY_PRE_2026_07_01,
    VI_LOTTERY_FROM_2026_07_01.policy_id: VI_LOTTERY_FROM_2026_07_01,
}

def get_tax_policy(payout_date: Optional[str] = None, policy_id: Optional[str] = None) -> TaxPolicy:
    """Retrieves appropriate tax policy based on date or explicit policy ID.
    
    If payout_date is provided (YYYY-MM-DD), selects the policy effective on that date.
    Otherwise defaults to the current active policy (VI_LOTTERY_FROM_2026_07_01).
    """
    if policy_id and policy_id in TAX_POLICIES:
        return TAX_POLICIES[policy_id]

    if payout_date:
        d = str(payout_date)[:10]
        if d <= "2026-06-30":
            return VI_LOTTERY_PRE_2026_07_01
        else:
            return VI_LOTTERY_FROM_2026_07_01

    return VI_LOTTERY_FROM_2026_07_01

def calculate_ticket_lottery_tax(
    prize_components: Sequence[float],
    ticket_id_or_context: Optional[str] = None,
    draw_id_or_context: Optional[str] = None,
    payout_date: Optional[str] = None,
    policy_id: Optional[str] = None,
    policy: Optional[TaxPolicy] = None
) -> Dict[str, Any]:
    """Calculates Personal Income Tax at the TICKET level for a single drawing.
    
    Statutory Rule:
    For lottery winnings, taxable income is the amount exceeding 20,000,000 VND
    (or historical 10,000,000 VND) on ONE lottery ticket received in ONE drawing.
    
    All prize components won by the same ticket in the same drawing are aggregated:
      gross_ticket_winnings = sum(prize_components)
      taxable = max(0, gross_ticket_winnings - threshold)
      tax = taxable * rate
      net = gross_ticket_winnings - tax
    """
    if policy is None:
        policy = get_tax_policy(payout_date=payout_date, policy_id=policy_id)

    components = [float(p) for p in prize_components if float(p) > 0.0]
    gross = sum(components)

    if gross <= 0.0:
        return {
            "ticket_context": ticket_id_or_context or "default_ticket",
            "draw_context": draw_id_or_context or "default_draw",
            "prize_components": components,
            "gross": 0.0,
            "gross_ticket_winnings": 0.0,
            "threshold": policy.threshold_vnd,
            "taxable_amount": 0.0,
            "tax_rate": policy.tax_rate,
            "tax": 0.0,
            "net": 0.0,
            "policy_id": policy.policy_id,
            "legal_basis": policy.basis,
            "assumptions": "No winning prize components on ticket."
        }

    if gross <= policy.threshold_vnd:
        taxable_amount = 0.0
        tax = 0.0
    else:
        taxable_amount = gross - policy.threshold_vnd
        tax = taxable_amount * policy.tax_rate

    net = gross - tax

    assumptions = (
        f"Ticket-level tax calculated under policy {policy.policy_id} ({policy.source_name}). "
        f"Statutory Threshold: {policy.threshold_vnd:,.0f} VND per ticket/draw. "
        f"Tax Rate: {policy.tax_rate*100:.1f}%. "
        f"Legal Basis: {policy.basis}. Informational estimate only; not official tax advice."
    )

    return {
        "ticket_context": ticket_id_or_context or "default_ticket",
        "draw_context": draw_id_or_context or "default_draw",
        "prize_components": components,
        "gross": round(gross, 2),
        "gross_ticket_winnings": round(gross, 2),
        "threshold": policy.threshold_vnd,
        "taxable_amount": round(taxable_amount, 2),
        "tax_rate": policy.tax_rate,
        "tax": round(tax, 2),
        "net": round(net, 2),
        "policy_id": policy.policy_id,
        "legal_basis": policy.basis,
        "assumptions": assumptions
    }

def calculate_single_prize_tax(
    gross_prize_vnd: float,
    ticket_id_or_context: Optional[str] = None,
    draw_id_or_context: Optional[str] = None,
    policy: Optional[TaxPolicy] = None,
    payout_date: Optional[str] = None,
    policy_id: Optional[str] = None
) -> Dict[str, Any]:
    """Convenience helper for calculating tax on a single prize event.
    
    WARNING:
    This calculation is ONLY accurate when the single prize represents the ENTIRE
    taxable winnings for that lottery ticket in that drawing. If a ticket contains
    multiple winning combinations, calculate_ticket_lottery_tax MUST be used.
    """
    return calculate_ticket_lottery_tax(
        prize_components=[gross_prize_vnd],
        ticket_id_or_context=ticket_id_or_context,
        draw_id_or_context=draw_id_or_context,
        payout_date=payout_date,
        policy_id=policy_id,
        policy=policy
    )

# Backward-compatibility alias
calculate_lottery_tax = calculate_single_prize_tax
