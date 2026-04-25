import hashlib


def build_idempotency_key(raw_input: str, timestamp: int | None, window_seconds: int) -> str:
    bucket = (timestamp or 0) // window_seconds if timestamp else 0
    normalized = " ".join(raw_input.lower().split())
    return hashlib.sha256(f"{normalized}:{bucket}".encode("utf-8")).hexdigest()
