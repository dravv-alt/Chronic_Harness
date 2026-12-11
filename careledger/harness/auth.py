import hashlib
import hmac
import os
from pathlib import Path
import secrets


def master():
    if value := os.environ.get("HARNESS_SECRET"):
        return value.encode()
    path = Path(".runtime/demo.key")
    path.parent.mkdir(exist_ok=True)
    try:
        with path.open("x") as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return path.read_bytes()


def token(patient, role):
    return hmac.new(master(), f"{patient}:{role}".encode(), hashlib.sha256).hexdigest()
