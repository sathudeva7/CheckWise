"""Complainant identity: name, NIC, phone and district (spec 007 FR-015, FR-016; research R8).

- Given only for one complaint, with consent.
- Encrypted with Fernet; the key comes from settings.identity_key. With no key, the identity
  routes answer 503 and nothing is stored in plain text.
- Never passed to any Gemini call: the functions in app/complaints/gemini.py have no parameter
  for it.
"""

from __future__ import annotations

import re

from cryptography.fernet import Fernet

DISTRICTS = (
    "Ampara", "Anuradhapura", "Badulla", "Batticaloa", "Colombo", "Galle", "Gampaha",
    "Hambantota", "Jaffna", "Kalutara", "Kandy", "Kegalle", "Kilinochchi", "Kurunegala",
    "Mannar", "Matale", "Matara", "Monaragala", "Mullaitivu", "Nuwara Eliya", "Polonnaruwa",
    "Puttalam", "Ratnapura", "Trincomalee", "Vavuniya",
)  # fmt: skip

_OLD_NIC = re.compile(r"^\d{9}[VX]$")
_NEW_NIC = re.compile(r"^(?:19|20)\d{10}$")


class IdentityError(ValueError):
    def __init__(self, field: str) -> None:
        super().__init__(f"invalid {field}")
        self.field = field


class IdentityUnavailable(RuntimeError):
    """No identity key is configured: refuse rather than store plain text."""


class IdentityCipher:
    def __init__(self, key: str) -> None:
        if not key:
            raise IdentityUnavailable("IDENTITY_KEY is not set")
        self._fernet = Fernet(key.encode())

    def encrypt(self, value: str) -> bytes:
        return self._fernet.encrypt(value.encode())

    def decrypt(self, blob: bytes) -> str:
        return self._fernet.decrypt(blob).decode()


def _nic(raw: str) -> str:
    nic = raw.strip().upper().replace(" ", "")
    if _OLD_NIC.match(nic):
        day = int(nic[2:5])
    elif _NEW_NIC.match(nic):
        day = int(nic[4:7])
    else:
        raise IdentityError("nic")
    if not (1 <= day <= 366 or 501 <= day <= 866):
        raise IdentityError("nic")
    return nic


def _phone(raw: str) -> str:
    digits = re.sub(r"[\s\-()]", "", raw.strip())
    if digits.startswith("+94"):
        national = digits[3:]
    elif digits.startswith("0"):
        national = digits[1:]
    else:
        raise IdentityError("phone")
    if not re.fullmatch(r"[1-9]\d{8}", national):
        raise IdentityError("phone")
    return "+94" + national


def normalise_identity(*, name: str, nic: str, phone: str, district: str) -> dict[str, str]:
    clean_name = " ".join(name.split())
    if not 2 <= len(clean_name) <= 100:
        raise IdentityError("name")
    if district not in DISTRICTS:
        raise IdentityError("district")
    return {"name": clean_name, "nic": _nic(nic), "phone": _phone(phone), "district": district}
