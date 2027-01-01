"""Secret redaction for text that originates from scanned repositories.

Pattern matching cannot recognise every secret, so callers must drop values
already known to be secret and use this module as an additional safety net.
Over-redaction is preferred to leaking a credential.
"""

import re


REDACTED = "[REDACTED]"

MAX_REDACTION_INPUT = 20_000
MAX_CODE_LINE_LENGTH = 2_000

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z ]{0,40}PRIVATE KEY(?: BLOCK)?-----.*?"
    r"(?:-----END [A-Z ]{0,40}PRIVATE KEY(?: BLOCK)?-----|\Z)",
    re.DOTALL,
)

# Tokens with a recognisable provider prefix.
_KNOWN_TOKEN = re.compile(
    r"(?:AKIA|ASIA|ABIA|ACCA)[A-Z0-9]{16}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|glpat-[A-Za-z0-9_-]{20,}"
    r"|xox[abeoprs]-[A-Za-z0-9-]{10,}"
    r"|[srp]k_(?:live|test)_[A-Za-z0-9]{10,}"
    r"|sk-[A-Za-z0-9_-]{20,}"
    r"|AIza[A-Za-z0-9_-]{35}"
    r"|npm_[A-Za-z0-9]{36}"
    r"|eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*"
)

_URL_CREDENTIALS = re.compile(r"://[^/\s:@]{0,256}:[^/\s@]{1,256}@")

_AUTHORIZATION = re.compile(r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}", re.I)

# No leading "\w*": it is unnecessary for substitution and makes hostile input
# quadratically slower.
_KEY_VALUE = re.compile(
    r"""(
        (?:password|passwd|passphrase|pwd|secret|token|credential
           |api[_-]?key|access[_-]?key|private[_-]?key)
        [\w-]{0,64}["']?\s{0,8}(?:=|:)\s{0,8}
    )
    (?:"[^"]*"|'[^']*'|[^\s]+)""",
    re.I | re.X,
)

_LONG_OPAQUE_VALUE = re.compile(
    r"(?<![A-Za-z0-9+/_=-])"
    r"(?=[A-Za-z0-9+/_=-]*[0-9])(?=[A-Za-z0-9+/_=-]*[A-Za-z])"
    r"[A-Za-z0-9+/_=-]{32,}"
)

_STRING_LITERAL = re.compile(r'"(?:[^"\\]|\\.)*"|' r"'(?:[^'\\]|\\.)*'")
_INTERPOLATED_STRING = re.compile(r"""(?<!\w)(?:[ft]r?|r[ft])["']""", re.I)
_QUOTED_SPAN = re.compile(r"""(?<!\w)(?:".*"|'.*')""", re.DOTALL)


def redact_known_tokens(text: str) -> str:
    """Redact only unmistakable tokens; safe to apply to file paths."""
    return _KNOWN_TOKEN.sub(REDACTED, text)


def redact_text(text: str) -> str:
    """Redact credentials from free-form text, bounding the work done."""
    if len(text) > MAX_REDACTION_INPUT:
        # The cut may split a token into an unrecognisable prefix: drop it.
        parts = text[:MAX_REDACTION_INPUT].rsplit(None, 1)
        text = parts[0] if len(parts) == 2 else REDACTED

    text = _PRIVATE_KEY.sub(REDACTED, text)
    text = redact_known_tokens(text)
    text = _URL_CREDENTIALS.sub(f"://{REDACTED}@", text)
    text = _AUTHORIZATION.sub(rf"\1 {REDACTED}", text)
    text = _KEY_VALUE.sub(rf"\1{REDACTED}", text)
    return _LONG_OPAQUE_VALUE.sub(REDACTED, text)


def redact_quoted(text: str) -> str:
    """Mask everything between the first and last matching quote."""
    return _QUOTED_SPAN.sub(REDACTED, text)


def redact_python_line(line: str) -> str:
    """Return one line of Python with literals masked and comments removed.

    A line that cannot be masked with certainty (triple quotes, strings
    continued from or onto another line) is replaced entirely.
    """
    if (
        len(line) > MAX_CODE_LINE_LENGTH
        or '"""' in line
        or "'''" in line
        or line.rstrip().endswith("\\")
    ):
        return REDACTED

    if _INTERPOLATED_STRING.search(line):
        if (line.count('"') + line.count("'")) % 2:
            return REDACTED
        # Interpolated strings may nest quotes, so mask the widest span.
        first = min(i for i in (line.find('"'), line.find("'")) if i >= 0)
        last = max(line.rfind('"'), line.rfind("'"))
        line = f'{line[:first]}"{REDACTED}"{line[last + 1:]}'
    else:
        line = _STRING_LITERAL.sub(f'"{REDACTED}"', line)

    line = line.split("#", 1)[0].strip()

    if "'" in line or line.count('"') != 2 * line.count(f'"{REDACTED}"'):
        return REDACTED

    return redact_text(line)
