from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from typing import Optional


class TxnType(str, Enum):
    P2P = "p2p"
    MERCHANT = "merchant"
    IMPS = "imps"
    ATM = "atm"


class BankComplaintStatus(str, Enum):
    WAITING = "waiting"
    RESPONDED = "responded"
    UNSATISFACTORY = "unsatisfactory"
    RESOLVED = "resolved"
    NO_RESPONSE = "no_response"


DEADLINE_DAYS = {
    TxnType.P2P: 1,
    TxnType.MERCHANT: 5,
    TxnType.IMPS: 1,
    TxnType.ATM: 5,
}
COMPENSATION_PER_DAY = 100  # rupees, per day beyond the deadline
RBI_WAITING_DAYS = 30
RBI_CMS_PORTAL_URL = "https://cms.rbi.org.in"
RBI_SCHEME_NOTE = (
    "Eligibility is subject to the Reserve Bank - Integrated Ombudsman Scheme, 2021 (RB-IOS) "
    "requirements, including having filed a prior written complaint with the bank, filing within "
    "the prescribed time limit (1 year from the bank's reply, or 1 year and 30 days if no reply "
    "is received), and the dispute not being pending before another court, tribunal, or arbitrator."
)


@dataclass(frozen=True)
class Outcome:
    deadline: date
    days_late: int
    compensation_rupees: int
    is_overdue: bool


@dataclass(frozen=True)
class OmbudsmanEligibility:
    eligible: bool
    reason_code: str
    days_elapsed: int
    days_remaining: int
    waiting_days: int
    eligible_from: Optional[date]
    headline: str
    message: str
    scheme_note: str = RBI_SCHEME_NOTE


def evaluate(txn_type: TxnType, txn_date: date, check_date: date) -> Outcome:
    if check_date < txn_date:
        raise ValueError("check_date cannot be before txn_date")
    deadline = txn_date + timedelta(days=DEADLINE_DAYS[txn_type])
    days_late = max(0, (check_date - deadline).days)
    return Outcome(
        deadline=deadline,
        days_late=days_late,
        compensation_rupees=days_late * COMPENSATION_PER_DAY,
        is_overdue=days_late > 0,
    )


def evaluate_ombudsman_eligibility(
    complaint_submitted: bool,
    bank_complaint_date: Optional[date],
    status: BankComplaintStatus,
    evaluation_date: Optional[date] = None,
) -> OmbudsmanEligibility:
    """Evaluate RBI Ombudsman escalation eligibility under the 30-day / reply rules."""
    eval_date = evaluation_date or date.today()

    if status == BankComplaintStatus.RESOLVED:
        elapsed = (eval_date - bank_complaint_date).days if bank_complaint_date and eval_date >= bank_complaint_date else 0
        return OmbudsmanEligibility(
            eligible=False,
            reason_code="resolved",
            days_elapsed=elapsed,
            days_remaining=0,
            waiting_days=RBI_WAITING_DAYS,
            eligible_from=bank_complaint_date + timedelta(days=RBI_WAITING_DAYS) if bank_complaint_date else None,
            headline="Issue marked as resolved",
            message="Because your bank resolved the issue, escalation to the RBI Ombudsman is not required.",
        )

    if not complaint_submitted:
        return OmbudsmanEligibility(
            eligible=False,
            reason_code="not_submitted",
            days_elapsed=0,
            days_remaining=RBI_WAITING_DAYS,
            waiting_days=RBI_WAITING_DAYS,
            eligible_from=None,
            headline="Submit your complaint to the bank first",
            message="Under the RBI Ombudsman Scheme, you must first submit a written complaint to your bank and record the submission before escalating.",
        )

    if bank_complaint_date is None:
        return OmbudsmanEligibility(
            eligible=False,
            reason_code="missing_date",
            days_elapsed=0,
            days_remaining=RBI_WAITING_DAYS,
            waiting_days=RBI_WAITING_DAYS,
            eligible_from=None,
            headline="Enter your bank complaint submission date",
            message="Provide the date you submitted the complaint to your bank to verify the 30-day waiting period and prepare the escalation timeline.",
        )

    if eval_date < bank_complaint_date:
        raise ValueError("evaluation_date cannot be before bank_complaint_date")

    days_elapsed = (eval_date - bank_complaint_date).days
    eligible_from = bank_complaint_date + timedelta(days=RBI_WAITING_DAYS)
    days_remaining = max(0, RBI_WAITING_DAYS - days_elapsed)

    if status == BankComplaintStatus.UNSATISFACTORY:
        return OmbudsmanEligibility(
            eligible=True,
            reason_code="unsatisfactory_response",
            days_elapsed=days_elapsed,
            days_remaining=0,
            waiting_days=RBI_WAITING_DAYS,
            eligible_from=eligible_from,
            headline="Eligible to prepare RBI Ombudsman escalation",
            message=(
                f"Your bank's response was unsatisfactory or rejected ({days_elapsed} day(s) since complaint). "
                "You may escalate directly to the RBI Ombudsman without waiting the full 30 days."
            ),
        )

    if status == BankComplaintStatus.RESPONDED:
        return OmbudsmanEligibility(
            eligible=False,
            reason_code="review_response",
            days_elapsed=days_elapsed,
            days_remaining=days_remaining,
            waiting_days=RBI_WAITING_DAYS,
            eligible_from=eligible_from,
            headline="Confirm whether the bank's response resolved your claim",
            message=(
                "You marked that the bank responded. If the refund was credited, select 'Issue resolved'. "
                "If the bank rejected your request or the reply was unsatisfactory, select 'Response unsatisfactory' to unlock RBI escalation."
            ),
        )

    if days_elapsed >= RBI_WAITING_DAYS:
        return OmbudsmanEligibility(
            eligible=True,
            reason_code="waiting_period_expired",
            days_elapsed=days_elapsed,
            days_remaining=0,
            waiting_days=RBI_WAITING_DAYS,
            eligible_from=eligible_from,
            headline="Eligible to escalate — 30-day bank waiting period completed",
            message=(
                f"{days_elapsed} day(s) have passed since your bank complaint on {bank_complaint_date.strftime('%d %b %Y')} "
                "without resolution. You may now prepare your formal RBI Ombudsman complaint."
            ),
        )

    return OmbudsmanEligibility(
        eligible=False,
        reason_code="waiting_period_active",
        days_elapsed=days_elapsed,
        days_remaining=days_remaining,
        waiting_days=RBI_WAITING_DAYS,
        eligible_from=eligible_from,
        headline=f"Please wait {days_remaining} more day(s) before escalating",
        message=(
            f"Banks have up to {RBI_WAITING_DAYS} days from {bank_complaint_date.strftime('%d %b %Y')} to resolve your complaint "
            f"({days_elapsed} day(s) elapsed, {days_remaining} day(s) remaining; eligible from {eligible_from.strftime('%d %b %Y')}). "
            "If the bank rejects or sends an unsatisfactory reply sooner, update the status to 'Response unsatisfactory'."
        ),
    )
