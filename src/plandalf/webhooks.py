import hmac
import re
import time


def verify_webhook(body: bytes, signature: str, secret: str) -> bool:
    """Verify Plandalf-Signature before parsing the original request bytes."""
    match = re.fullmatch(r"t=([0-9]{1,12}),\s*v1=([a-f0-9]{64})", signature)
    if not match or not secret:
        return False
    timestamp, digest = match.groups()
    if abs(int(time.time()) - int(timestamp)) > 300:
        return False
    payload = timestamp.encode("ascii") + b"." + body
    expected = hmac.digest(secret.encode(), payload, "sha256").hex()
    return hmac.compare_digest(expected, digest)
