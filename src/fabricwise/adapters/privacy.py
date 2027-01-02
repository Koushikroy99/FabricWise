"""Reject common credential material before analysis; never echo the matched text."""
import re

_KEY = re.compile(r"(?:^|_)(?:password|passwd|passphrase|credential|credentials|secret|api_key|apikey|access_token|refresh_token|auth_token|private_key|client_secret|authorization|cookie|session_token)(?:$|_)")
_VALUE = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"AKIA[A-Z0-9]{16}|ASIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{10,})\b|"
    r"\bBearer\s+[A-Za-z0-9._~+/=-]{12,}|"
    r"\b[a-z][a-z0-9+.-]*://[^\s/@:]+:[^\s/@]+@|"
    r"\b(?:password|passwd|api[_ -]?key|client[_ -]?secret|access[_ -]?token)\s*[:=]\s*[^\s,;]{4,}",
    re.IGNORECASE,
)


class SensitiveInputError(ValueError):
    """Input contains a likely secret; content is intentionally not exposed."""


def reject_credentials(data: object) -> None:
    """Check keys and strings, with a bounded traversal. This is not a DLP guarantee."""
    stack = [data]
    inspected = 0
    while stack:
        value = stack.pop()
        inspected += 1
        if inspected > 500_000:
            raise ValueError("Input document exceeds privacy inspection limit")
        if isinstance(value, dict):
            for key, child in value.items():
                normalized = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(key))
                normalized = re.sub(r"[^a-z0-9]+", "_", normalized.lower())
                if (_KEY.search(normalized) and child not in (None, "", False)) or _VALUE.search(str(key)):
                    raise SensitiveInputError("Possible credential material. Remove secrets before importing.")
                stack.append(child)
        elif isinstance(value, list):
            stack.extend(value)
        elif isinstance(value, str) and _VALUE.search(value):
            raise SensitiveInputError("Possible credential material. Remove secrets before importing.")
