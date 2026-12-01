from datetime import date
from typing import Optional

from app.rules import (
    COMPENSATION_PER_DAY,
    DEADLINE_DAYS,
    RBI_CMS_PORTAL_URL,
    BankComplaintStatus,
    TxnType,
    evaluate,
)

LABELS = {
    TxnType.P2P: "UPI payment to a person",
    TxnType.MERCHANT: "UPI payment to a merchant",
    TxnType.IMPS: "IMPS transfer",
    TxnType.ATM: "ATM cash not dispensed",
}

BANK_STATUS_LABELS = {
    BankComplaintStatus.WAITING: "Waiting for bank response",
    BankComplaintStatus.RESPONDED: "Bank responded",
    BankComplaintStatus.UNSATISFACTORY: "Response unsatisfactory / claim rejected",
    BankComplaintStatus.RESOLVED: "Issue resolved",
    BankComplaintStatus.NO_RESPONSE: "No response received within 30 days",
}


def _fmt(d: date) -> str:
    return d.strftime("%d %b %Y")


def build_letter(
    txn_type: TxnType,
    txn_date: date,
    check_date: date,
    amount: int,
    reference_id: str,
    bank: str,
    name: str,
    mobile: str,
) -> str:
    o = evaluate(txn_type, txn_date, check_date)
    label = LABELS[txn_type]
    return f"""Subject: Complaint about a failed payment and delayed reversal ({label})

To,
The Nodal Officer / Customer Care
{bank}

Transaction reference ID: {reference_id}
Amount debited: Rs {amount}
Transaction type: {label}

Timeline
- Transaction date: {_fmt(txn_date)}
- RBI reversal deadline: {_fmt(o.deadline)}
- Status checked on: {_fmt(check_date)}
- Days past deadline: {o.days_late}

The payment failed, but the amount was debited from my account and has not been reversed.

I request you to:
1. Reverse the debited amount of Rs {amount} immediately.
2. Pay compensation of Rs {o.compensation_rupees} for the delay, at Rs {COMPENSATION_PER_DAY} per day beyond the deadline, as per RBI circular DPSS.CO.PD No.629/02.01.014/2019-20.
3. Send me the complaint reference number.

Name: {name}
Mobile: {mobile}
"""


def build_rbi_ombudsman_complaint(
    txn_type: TxnType,
    txn_date: date,
    check_date: date,
    amount: int,
    reference_id: str,
    bank: str,
    name: str,
    mobile: str,
    bank_complaint_date: date,
    bank_complaint_ref: str,
    bank_status: BankComplaintStatus,
    bank_response: Optional[str] = None,
    escalation_date: Optional[date] = None,
    customer_email: Optional[str] = None,
) -> dict:
    """Build a formal RBI Integrated Ombudsman Scheme complaint letter and claim summary."""
    if bank_complaint_date < txn_date:
        raise ValueError("bank_complaint_date cannot be before txn_date")

    esc_date = escalation_date or date.today()
    if esc_date < bank_complaint_date:
        raise ValueError("escalation_date cannot be before bank_complaint_date")

    o = evaluate(txn_type, txn_date, check_date)
    label = LABELS[txn_type]
    tat_days = DEADLINE_DAYS[txn_type]
    days_since_complaint = (esc_date - bank_complaint_date).days
    total_claim = amount + o.compensation_rupees
    status_label = BANK_STATUS_LABELS[bank_status]
    cleaned_response = (bank_response or "").strip()

    if bank_status == BankComplaintStatus.UNSATISFACTORY:
        escalation_reason = (
            f"The regulated entity provided an unsatisfactory reply / rejected the grievance "
            f"following the complaint submitted on {_fmt(bank_complaint_date)}."
        )
    else:
        escalation_reason = (
            f"No satisfactory resolution or response was received from the regulated entity within "
            f"30 days of filing the written complaint on {_fmt(bank_complaint_date)} ({days_since_complaint} day(s) elapsed)."
        )

    response_section = (
        cleaned_response
        if cleaned_response
        else "No satisfactory written resolution has been provided by the bank as of the date of this escalation."
    )
    email_line = f"\nEmail Address: {customer_email.strip()}" if customer_email and customer_email.strip() else ""

    letter = f"""Subject: Escalation Complaint under Reserve Bank - Integrated Ombudsman Scheme, 2021 (RB-IOS) | Failed {label} | UTR: {reference_id}

To,
The RBI Ombudsman
Centralised Receipt and Processing Centre (CRPC)
Reserve Bank of India (RBI Complaint Management System: {RBI_CMS_PORTAL_URL})

Respected Sir / Madam,

I am submitting this escalation complaint under the Reserve Bank - Integrated Ombudsman Scheme, 2021 regarding an unresolved failed payment debit and non-payment of statutory delay compensation by {bank}.

1. CUSTOMER (COMPLAINANT) DETAILS
- Account Holder Name: {name}
- Registered Mobile Number: {mobile}{email_line}

2. REGULATED ENTITY & PRIOR BANK COMPLAINT DETAILS
- Bank / Payment App Name: {bank}
- Bank Complaint Submission Date: {_fmt(bank_complaint_date)}
- Bank Complaint Reference Number: {bank_complaint_ref}
- Current Bank Complaint Status: {status_label}
- Reason for RBI Escalation: {escalation_reason}

3. FAILED TRANSACTION DETAILS
- Payment Type: {label} (Applicable RBI TAT: T+{tat_days} day(s))
- Transaction Reference / UTR Number: {reference_id}
- Transaction Date: {_fmt(txn_date)}
- Amount Debited: Rs {amount}
- Status Checked On: {_fmt(check_date)}
- RBI Auto-Reversal Deadline: {_fmt(o.deadline)}
- Days Past RBI Deadline (as of {_fmt(check_date)}): {o.days_late} day(s)
- Incident Summary: The payment failed, but Rs {amount} was debited from my account and has not been reversed within the timeline mandated by RBI Circular DPSS.CO.PD No.629/02.01.014/2019-20.

4. BANK RESPONSE SUMMARY
{response_section}

5. CHRONOLOGY / TIMELINE OF EVENTS
- {_fmt(txn_date)}: Failed {label.lower()} debited Rs {amount} (UTR / Ref: {reference_id}).
- {_fmt(o.deadline)}: RBI T+{tat_days} auto-reversal deadline expired without credit.
- {_fmt(check_date)}: Transaction status verified as unreversed ({o.days_late} day(s) past deadline).
- {_fmt(bank_complaint_date)}: Formal grievance lodged with {bank} (Complaint Ref: {bank_complaint_ref}).
- {_fmt(esc_date)}: Escalation prepared for RBI Ombudsman ({days_since_complaint} day(s) after bank complaint submission).

6. RELIEF & REFUND AMOUNT REQUESTED
- Principal Failed Transaction Refund: Rs {amount}
- Delay Compensation (@ Rs {COMPENSATION_PER_DAY}/day for {o.days_late} day(s) past deadline): Rs {o.compensation_rupees}
- Total Amount Requested (as calculated on {_fmt(check_date)}): Rs {total_claim}
- Additional Prayer: Continuing delay compensation of Rs {COMPENSATION_PER_DAY} per day until the date of actual credit, in accordance with RBI Circular DPSS.CO.PD No.629/02.01.014/2019-20, along with formal closure confirmation.

7. SUPPORTING DOCUMENTS TO ATTACH ON RBI CMS PORTAL
1. Failed payment screenshot / payment app receipt displaying UTR {reference_id}.
2. Bank account statement / passbook extract confirming debit of Rs {amount} and non-reversal.
3. Bank / UPI SMS alert (if available).
4. Copy of formal complaint sent to {bank} on {_fmt(bank_complaint_date)} (Ref: {bank_complaint_ref}).
5. Copy of bank's response / email correspondence (if received).

8. DECLARATION
I declare that the facts stated above are true to the best of my knowledge, that I first raised this complaint with {bank} on {_fmt(bank_complaint_date)}, and that the subject matter is not pending before any court, tribunal, arbitrator, or other forum.

Yours faithfully,
{name}
Mobile: {mobile}
Date: {_fmt(esc_date)}
"""
    return {
        "letter": letter,
        "principal_rupees": amount,
        "compensation_rupees": o.compensation_rupees,
        "total_claim_rupees": total_claim,
        "days_late": o.days_late,
        "deadline": o.deadline.isoformat(),
        "days_since_bank_complaint": days_since_complaint,
    }
