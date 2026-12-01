from datetime import date

import pytest

from app.rules import (
    BankComplaintStatus,
    TxnType,
    evaluate,
    evaluate_ombudsman_eligibility,
)


@pytest.mark.parametrize(
    "txn_type, txn, check, deadline, late, comp",
    [
        # On the deadline day itself: not late yet
        (TxnType.P2P, date(2026, 10, 1), date(2026, 10, 2), date(2026, 10, 2), 0, 0),
        # First day after the deadline
        (TxnType.P2P, date(2026, 10, 1), date(2026, 10, 3), date(2026, 10, 2), 1, 100),
        # Several days late
        (TxnType.P2P, date(2026, 10, 1), date(2026, 10, 6), date(2026, 10, 2), 4, 400),
        (TxnType.MERCHANT, date(2026, 10, 1), date(2026, 10, 6), date(2026, 10, 6), 0, 0),
        (TxnType.MERCHANT, date(2026, 10, 1), date(2026, 10, 7), date(2026, 10, 6), 1, 100),
        (TxnType.IMPS, date(2026, 10, 1), date(2026, 10, 2), date(2026, 10, 2), 0, 0),
        (TxnType.IMPS, date(2026, 10, 1), date(2026, 10, 3), date(2026, 10, 2), 1, 100),
        (TxnType.ATM, date(2026, 10, 1), date(2026, 10, 6), date(2026, 10, 6), 0, 0),
    ],
)
def test_deadline_and_compensation(txn_type, txn, check, deadline, late, comp):
    result = evaluate(txn_type, txn, check)
    assert result.deadline == deadline
    assert result.days_late == late
    assert result.compensation_rupees == comp
    assert result.is_overdue == (late > 0)


def test_check_date_before_transaction_is_rejected():
    with pytest.raises(ValueError):
        evaluate(TxnType.P2P, date(2026, 10, 5), date(2026, 10, 4))


def test_ombudsman_waiting_period_not_expired():
    res = evaluate_ombudsman_eligibility(
        complaint_submitted=True,
        bank_complaint_date=date(2026, 10, 1),
        status=BankComplaintStatus.WAITING,
        evaluation_date=date(2026, 10, 20),
    )
    assert res.eligible is False
    assert res.reason_code == "waiting_period_active"
    assert res.days_elapsed == 19
    assert res.days_remaining == 11
    assert res.eligible_from == date(2026, 10, 31)


def test_ombudsman_waiting_period_expired_30_days():
    res = evaluate_ombudsman_eligibility(
        complaint_submitted=True,
        bank_complaint_date=date(2026, 10, 1),
        status=BankComplaintStatus.NO_RESPONSE,
        evaluation_date=date(2026, 10, 31),
    )
    assert res.eligible is True
    assert res.reason_code == "waiting_period_expired"
    assert res.days_elapsed == 30
    assert res.days_remaining == 0


def test_ombudsman_unsatisfactory_response_is_eligible_immediately():
    res = evaluate_ombudsman_eligibility(
        complaint_submitted=True,
        bank_complaint_date=date(2026, 10, 1),
        status=BankComplaintStatus.UNSATISFACTORY,
        evaluation_date=date(2026, 10, 5),
    )
    assert res.eligible is True
    assert res.reason_code == "unsatisfactory_response"


def test_ombudsman_resolved_is_not_eligible():
    res = evaluate_ombudsman_eligibility(
        complaint_submitted=True,
        bank_complaint_date=date(2026, 10, 1),
        status=BankComplaintStatus.RESOLVED,
        evaluation_date=date(2026, 11, 15),
    )
    assert res.eligible is False
    assert res.reason_code == "resolved"
