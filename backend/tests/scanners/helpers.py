"""Synthetic scanner records. Fake tokens are assembled at runtime so that no
secret-shaped literal is committed to the repository."""

import json


FAKE_PASSWORD = "hunter2-synthetic"
FAKE_AWS_KEY = "AKIA" + "ABCDEFGH" * 2
FAKE_GITHUB_TOKEN = "ghp_" + "a1B2" * 9
FAKE_JWT = "eyJ" + "a" * 12 + "." + "b" * 12 + "." + "c" * 12
FAKE_PRIVATE_KEY = (
    "-----BEGIN RSA " + "PRIVATE KEY-----\nc3ludGhldGlj\n"
    "-----END RSA " + "PRIVATE KEY-----"
)


def bandit_record(**overrides):
    return {
        "code": "11 import subprocess\n"
        "12 subprocess.call(command, shell=True)\n"
        "13 done()\n",
        "col_offset": 0,
        "end_col_offset": 36,
        "filename": "./app/example.py",
        "issue_confidence": "HIGH",
        "issue_cwe": {
            "id": 78,
            "link": "https://cwe.mitre.org/data/definitions/78.html",
        },
        "issue_severity": "HIGH",
        "issue_text": "subprocess call with shell=True identified, "
        "security issue.",
        "line_number": 12,
        "line_range": [12],
        "more_info": "https://bandit.readthedocs.io/en/1.9.4/plugins/"
        "b602_subprocess_popen_with_shell_equals_true.html",
        "test_id": "B602",
        "test_name": "subprocess_popen_with_shell_equals_true",
        **overrides,
    }


def bandit_report(*records, errors=()):
    return json.dumps(
        {
            "errors": list(errors),
            "generated_at": "2027-01-01T00:00:00Z",
            "metrics": {},
            "results": list(records),
        }
    ).encode()


def gitleaks_record(**overrides):
    return {
        "RuleID": "github-pat",
        "Description": "Uncovered a GitHub Personal Access Token.",
        "StartLine": 3,
        "EndLine": 3,
        "StartColumn": 10,
        "EndColumn": 50,
        "Match": f"token = '{FAKE_GITHUB_TOKEN}'",
        "Secret": FAKE_GITHUB_TOKEN,
        "File": "config/settings.py",
        "SymlinkFile": "",
        "Commit": "",
        "Entropy": 4.1,
        "Author": "Synthetic Author",
        "Email": "author@example.com",
        "Date": "",
        "Message": f"add {FAKE_GITHUB_TOKEN}",
        "Tags": [],
        "Fingerprint": "config/settings.py:github-pat:3",
        **overrides,
    }


def gitleaks_report(*records):
    return json.dumps(list(records)).encode()
