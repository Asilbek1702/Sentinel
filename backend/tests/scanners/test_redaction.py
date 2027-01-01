import pytest

from app.scanners.redaction import (
    MAX_REDACTION_INPUT,
    REDACTED,
    redact_python_line,
    redact_quoted,
    redact_text,
)
from tests.scanners.helpers import (
    FAKE_AWS_KEY,
    FAKE_GITHUB_TOKEN,
    FAKE_JWT,
    FAKE_PASSWORD,
    FAKE_PRIVATE_KEY,
)


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        (f"key {FAKE_AWS_KEY} here", FAKE_AWS_KEY),
        (f"x{FAKE_GITHUB_TOKEN}", FAKE_GITHUB_TOKEN),
        (f"jwt {FAKE_JWT}", FAKE_JWT),
        (f"a {FAKE_PRIVATE_KEY} b", "c3ludGhldGlj"),
        (FAKE_PRIVATE_KEY[:45], "c3lud"),
        (f"postgres://user:{FAKE_PASSWORD}@db/x", FAKE_PASSWORD),
        (f"Authorization: Bearer {FAKE_PASSWORD}", FAKE_PASSWORD),
        (f"DB_PASSWORD={FAKE_PASSWORD}", FAKE_PASSWORD),
        (f'"api_key": "{FAKE_PASSWORD} two"', "two"),
        ("value " + "a1" * 20, "a1a1"),
    ],
)
def test_redact_text_removes_credentials(text, secret):
    result = redact_text(text)

    assert secret not in result
    assert REDACTED in result


@pytest.mark.parametrize(
    "text",
    [
        "subprocess call with shell=True identified, security issue.",
        "Use of weak MD5 hash for security. Consider usedforsecurity=False",
        "Call to requests.get without timeout",
    ],
)
def test_redact_text_keeps_ordinary_messages(text):
    assert redact_text(text) == text


def test_redact_text_drops_token_split_by_input_limit():
    padding = "x " * (MAX_REDACTION_INPUT // 2 - 4)

    result = redact_text(padding + FAKE_GITHUB_TOKEN)

    assert "ghp_" not in result


def test_redact_quoted_masks_values_containing_quotes():
    assert redact_quoted("found: 'ab'cd' end") == f"found: {REDACTED} end"


def test_python_line_keeps_code_and_masks_literals():
    line = f"  run(cmd, shell=True, key='{FAKE_PASSWORD}')  # {FAKE_PASSWORD}"

    assert redact_python_line(line) == (
        f'run(cmd, shell=True, key="{REDACTED}")'
    )


@pytest.mark.parametrize(
    "line",
    [
        f'x = """{FAKE_PASSWORD}',
        f'{FAKE_PASSWORD}""")',
        f"x = '{FAKE_PASSWORD} \\",
        f"x = f'{FAKE_PASSWORD} \\",
        f"x = f'a' '{FAKE_PASSWORD}",
        f"{FAKE_PASSWORD}' + other",
        "x = 1  " + FAKE_PASSWORD * 200,
    ],
)
def test_python_line_is_dropped_when_masking_is_uncertain(line):
    assert redact_python_line(line) == REDACTED


@pytest.mark.parametrize(
    "line",
    [
        'x = f"{d["' + FAKE_PASSWORD + '"]}"',
        f"x = rf'a{{b}}' + '{FAKE_PASSWORD}'",
        f'x = "a\\"{FAKE_PASSWORD}"',
        f'x = "# \'{FAKE_PASSWORD}"',
        f"x = 1  # don't tell: {FAKE_PASSWORD}",
    ],
)
def test_python_line_never_exposes_string_content(line):
    assert FAKE_PASSWORD not in redact_python_line(line)
