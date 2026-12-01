import re

PLACEHOLDERS = {"123456789012", "012345678901", "000000000000", "111111111111"}

def check_reference(ref: str | None) -> tuple[str, str]:
    """Format check only. Returns (status, message). Never proves a transaction is real."""
    r = re.sub(r"\s", "", ref or "")
    if not re.fullmatch(r"\d{12}", r):
        return "invalid", "Reference ID should be 12 digits. Check your SMS or payment app."
    if len(set(r)) == 1 or r in PLACEHOLDERS:
        return "placeholder", "This looks like a placeholder, not a bank reference ID. Please check again."
    return "format_ok", "Format looks correct. We cannot verify it here; the bank checks it when you complain."