from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

LETTER_BODY = {
    "txn_type": "p2p",
    "txn_date": "2026-10-28",
    "check_date": "2026-10-30",
    "amount": 500,
    "reference_id": "429107345607",
    "bank": "Demo Bank via PhonePe",
    "name": "Test User",
    "mobile": "9876543210",
}


def test_evaluate_returns_compensation():
    r = client.post("/api/evaluate", json={
        "txn_type": "p2p", "txn_date": "2026-10-28",
        "check_date": "2026-10-30", "amount": 500,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["days_late"] == 1
    assert data["compensation_rupees"] == 100
    assert data["is_overdue"] is True


def test_complaint_contains_timeline_and_compensation():
    r = client.post("/api/complaint", json=LETTER_BODY)
    assert r.status_code == 200
    letter = r.json()["letter"]
    assert "429107345607" in letter
    assert "RBI reversal deadline: 29 Oct 2026" in letter
    assert "Days past deadline: 1" in letter
    assert "Rs 100" in letter


def test_complaint_rejects_bad_mobile():
    body = dict(LETTER_BODY, mobile="12345")
    r = client.post("/api/complaint", json=body)
    assert r.status_code == 422


def test_complaint_rejects_check_before_payment():
    body = dict(LETTER_BODY, check_date="2026-10-01")
    r = client.post("/api/complaint", json=body)
    assert r.status_code == 422


def test_ombudsman_eligibility_waiting_and_expired():
    r_wait = client.post("/api/ombudsman/eligibility", json={
        "complaint_submitted": True,
        "bank_complaint_date": "2026-10-01",
        "bank_status": "waiting",
        "evaluation_date": "2026-10-15",
    })
    assert r_wait.status_code == 200
    d_wait = r_wait.json()
    assert d_wait["eligible"] is False
    assert d_wait["days_remaining"] == 16
    assert d_wait["portal_url"] == "https://cms.rbi.org.in"

    r_ok = client.post("/api/ombudsman/eligibility", json={
        "complaint_submitted": True,
        "bank_complaint_date": "2026-10-01",
        "bank_status": "no_response",
        "evaluation_date": "2026-11-01",
    })
    assert r_ok.status_code == 200
    assert r_ok.json()["eligible"] is True


def test_ombudsman_complaint_generation_and_blocking():
    payload = {
        **LETTER_BODY,
        "bank_complaint_date": "2026-10-30",
        "bank_complaint_ref": "BNK-998877",
        "bank_status": "unsatisfactory",
        "bank_response": "Bank closed ticket without reversal.",
        "escalation_date": "2026-11-05",
    }
    r = client.post("/api/ombudsman/complaint", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["principal_rupees"] == 500
    assert data["compensation_rupees"] == 100
    assert data["total_claim_rupees"] == 600
    assert data["portal_url"] == "https://cms.rbi.org.in"
    assert "BNK-998877" in data["letter"]
    assert "Bank closed ticket without reversal." in data["letter"]
    assert "429107345607" in data["letter"]

    # Waiting status before 30 days should be rejected with 422
    blocked = dict(payload, bank_status="waiting")
    r_blocked = client.post("/api/ombudsman/complaint", json=blocked)
    assert r_blocked.status_code == 422
