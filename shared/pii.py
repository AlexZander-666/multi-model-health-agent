import hashlib
import os
import re
from collections import defaultdict
from typing import Dict, List

PII_MARKERS = {
    "phone": "[REDACTED_phone]",
    "id_card": "[REDACTED_id]",
    "email": "[REDACTED_email]",
    "bank_card": "[REDACTED_bank_card]",
    "address": "[REDACTED_address]",
    "name": "[REDACTED_name]",
}

PHONE_PATTERN = re.compile(r"(?:\+?86[-\s]?)?(1[3-9]\d{9})")
ID_PATTERN = re.compile(r"\b\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]\b")
EMAIL_PATTERN = re.compile(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")
BANK_PATTERN = re.compile(r"\b(\d{12,19})\b")
ADDRESS_PATTERN = re.compile(r"([\u4e00-\u9fff\d]{2,}(?:省|市|区|县|路|街|道|号|巷)[\u4e00-\u9fff\d]{0,10})")

NAME_DICTIONARY = ["张三", "李四", "王五", "赵六", "孙七"]


def _salt() -> str:
    return os.environ.get("PII_SALT", "change-me")


def _hash_value(value: str) -> str:
    salted = (value + _salt()).encode("utf-8")
    return hashlib.sha256(salted).hexdigest()


def _apply_pattern(pattern: re.Pattern, text: str, pii_type: str, hashes: Dict[str, List[str]]) -> str:
    marker = PII_MARKERS[pii_type]

    def replacer(match: re.Match) -> str:
        value = match.group(1) if match.groups() else match.group(0)
        hashes[pii_type].append(_hash_value(value))
        return marker

    return pattern.sub(replacer, text)


def _apply_name_dictionary(text: str, hashes: Dict[str, List[str]]) -> str:
    for name in NAME_DICTIONARY:
        count = text.count(name)
        if count:
            hashes["name"].extend(_hash_value(name) for _ in range(count))
            text = text.replace(name, PII_MARKERS["name"])
    return text


def sanitize_text(text: str) -> Dict[str, object]:
    pii_hashes: Dict[str, List[str]] = defaultdict(list)
    sanitized = text
    sanitized = _apply_pattern(PHONE_PATTERN, sanitized, "phone", pii_hashes)
    sanitized = _apply_pattern(ID_PATTERN, sanitized, "id_card", pii_hashes)
    sanitized = _apply_pattern(EMAIL_PATTERN, sanitized, "email", pii_hashes)
    sanitized = _apply_pattern(BANK_PATTERN, sanitized, "bank_card", pii_hashes)
    sanitized = _apply_pattern(ADDRESS_PATTERN, sanitized, "address", pii_hashes)
    sanitized = _apply_name_dictionary(sanitized, pii_hashes)

    redacted = sanitized != text
    filtered_hashes = {k: v for k, v in pii_hashes.items() if v}
    return {"text": sanitized, "redacted": redacted, "pii_hashes": filtered_hashes}
