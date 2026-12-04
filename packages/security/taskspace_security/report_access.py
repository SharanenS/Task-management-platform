"""Dedicated worker delegation; browser headers cannot select a report identity."""

import hashlib
import json
import os
from hmac import compare_digest
from uuid import UUID

from .tokens import Identity


def delegated_identity(headers, value, issuer):
    expected = os.environ.get("REPORT_SOURCE_KEY", "")
    supplied = headers.get("x-report-source-key", "")
    if len(expected) < 43 or not supplied.isascii() or not compare_digest(expected, supplied):
        raise PermissionError("Report delegation rejected")
    if not isinstance(value, dict) or set(value) != {"issuer", "subject"}:
        raise PermissionError("Report delegation rejected")
    if value["issuer"] != issuer:
        raise PermissionError("Report delegation rejected")
    try:
        subject = str(UUID(value["subject"]))
    except (ValueError, TypeError, AttributeError):
        raise PermissionError("Report delegation rejected") from None
    return Identity(issuer, subject)


def permission_fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
