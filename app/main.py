from datetime import date
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.rules import (
    RBI_CMS_PORTAL_URL,
    BankComplaintStatus,
    TxnType,
    evaluate,
    evaluate_ombudsman_eligibility,
)
from app.complaint import build_letter, build_rbi_ombudsman_complaint
from app.extract import ExtractionError, extract_from_image, extract_from_text

app = FastAPI(title="RefundAgent")


class EvaluateIn(BaseModel):
    txn_type: TxnType
    txn_date: date
    check_date: date
    amount: int = Field(gt=0)


@app.post("/api/evaluate")
def evaluate_case(body: EvaluateIn):
    try:
        out = evaluate(body.txn_type, body.txn_date, body.check_date)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {
        "deadline": out.deadline.isoformat(),
        "days_late": out.days_late,
        "compensation_rupees": out.compensation_rupees,
        "is_overdue": out.is_overdue,
        "amount": body.amount,
    }


class LetterIn(BaseModel):
    txn_type: TxnType
    txn_date: date
    check_date: date
    amount: int = Field(gt=0)
    reference_id: str = Field(min_length=6, max_length=20)
    bank: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=80)
    mobile: str = Field(pattern=r"^[0-9]{10}$")


@app.post("/api/complaint")
def complaint(body: LetterIn):
    if body.check_date < body.txn_date:
        raise HTTPException(status_code=422, detail="The check date cannot be before the payment date.")
    letter = build_letter(
        body.txn_type,
        body.txn_date,
        body.check_date,
        body.amount,
        body.reference_id,
        body.bank,
        body.name,
        body.mobile,
    )
    return {"letter": letter}


class OmbudsmanEligibilityIn(BaseModel):
    complaint_submitted: bool = False
    bank_complaint_date: Optional[date] = None
    bank_status: BankComplaintStatus = BankComplaintStatus.WAITING
    evaluation_date: Optional[date] = None


@app.post("/api/ombudsman/eligibility")
def ombudsman_eligibility(body: OmbudsmanEligibilityIn):
    try:
        res = evaluate_ombudsman_eligibility(
            body.complaint_submitted,
            body.bank_complaint_date,
            body.bank_status,
            body.evaluation_date,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {
        "eligible": res.eligible,
        "reason_code": res.reason_code,
        "days_elapsed": res.days_elapsed,
        "days_remaining": res.days_remaining,
        "waiting_days": res.waiting_days,
        "eligible_from": res.eligible_from.isoformat() if res.eligible_from else None,
        "headline": res.headline,
        "message": res.message,
        "scheme_note": res.scheme_note,
        "portal_url": RBI_CMS_PORTAL_URL,
    }


class OmbudsmanComplaintIn(BaseModel):
    txn_type: TxnType
    txn_date: date
    check_date: date
    amount: int = Field(gt=0)
    reference_id: str = Field(min_length=6, max_length=20)
    bank: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=80)
    mobile: str = Field(pattern=r"^[0-9]{10}$")
    bank_complaint_date: date
    bank_complaint_ref: str = Field(min_length=2, max_length=60)
    bank_status: BankComplaintStatus
    bank_response: Optional[str] = Field(default=None, max_length=2000)
    customer_email: Optional[str] = Field(default=None, max_length=120)
    escalation_date: Optional[date] = None


@app.post("/api/ombudsman/complaint")
def ombudsman_complaint(body: OmbudsmanComplaintIn):
    if body.check_date < body.txn_date:
        raise HTTPException(status_code=422, detail="The check date cannot be before the payment date.")
    if body.bank_complaint_date < body.txn_date:
        raise HTTPException(status_code=422, detail="The bank complaint date cannot be before the payment date.")

    try:
        elig = evaluate_ombudsman_eligibility(
            True,
            body.bank_complaint_date,
            body.bank_status,
            body.escalation_date,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    if not elig.eligible:
        raise HTTPException(status_code=422, detail=elig.message)

    try:
        result = build_rbi_ombudsman_complaint(
            txn_type=body.txn_type,
            txn_date=body.txn_date,
            check_date=body.check_date,
            amount=body.amount,
            reference_id=body.reference_id,
            bank=body.bank,
            name=body.name,
            mobile=body.mobile,
            bank_complaint_date=body.bank_complaint_date,
            bank_complaint_ref=body.bank_complaint_ref.strip(),
            bank_status=body.bank_status,
            bank_response=body.bank_response,
            escalation_date=body.escalation_date,
            customer_email=body.customer_email,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    return {
        **result,
        "portal_url": RBI_CMS_PORTAL_URL,
        "eligibility": {
            "eligible": elig.eligible,
            "reason_code": elig.reason_code,
            "days_elapsed": elig.days_elapsed,
            "days_remaining": elig.days_remaining,
            "waiting_days": elig.waiting_days,
            "eligible_from": elig.eligible_from.isoformat() if elig.eligible_from else None,
            "headline": elig.headline,
            "message": elig.message,
            "scheme_note": elig.scheme_note,
        },
    }


# ---------- Screenshot / SMS reading (AI reads the fields, code does the maths) ----------

ALLOWED_TYPES = {"image/png", "image/jpeg", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


@app.post("/api/extract")
async def extract(file: Optional[UploadFile] = File(None), sms: Optional[str] = Form(None)):
    has_sms = bool(sms and sms.strip())
    if file is None and not has_sms:
        raise HTTPException(status_code=422, detail="Upload a screenshot or paste the SMS text.")
    try:
        if file is not None:
            if file.content_type not in ALLOWED_TYPES:
                raise HTTPException(status_code=415, detail="Please upload a PNG, JPG or WebP image.")
            data = await file.read()
            if len(data) > MAX_IMAGE_BYTES:
                raise HTTPException(status_code=413, detail="The image is larger than 5 MB.")
            result = extract_from_image(data, file.content_type)
        else:
            result = extract_from_text(sms.strip())
    except ExtractionError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return result.model_dump()


# Keep this line LAST. It serves the website from the web folder.
app.mount("/", StaticFiles(directory="web", html=True), name="web")