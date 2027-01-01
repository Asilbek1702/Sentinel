"""Real containers. Requires Docker and the locally built scanner image.

Opt in with SENTINEL_DOCKER_TESTS=1; see docs/DEVELOPMENT.md.
"""

import json
import os
import subprocess
from types import SimpleNamespace

import pytest

from app.scanners import sandbox
from app.scanners.engine import run_scanner
from app.scanners.sandbox import (
    CONTAINER_LABEL,
    ScannerCancelledError,
    ScannerExecutionError,
    ScannerTimeoutError,
    run_in_sandbox,
)
from app.scanners.staging import staged_source
from tests.scanners.helpers import FAKE_PASSWORD


pytestmark = pytest.mark.skipif(
    os.environ.get("SENTINEL_DOCKER_TESTS") != "1",
    reason="Set SENTINEL_DOCKER_TESTS=1 to run Docker tests",
)

VULNERABLE_CODE = f'''import subprocess

password = "{FAKE_PASSWORD}"
subprocess.call(command, shell=True)  # nosec
'''


@pytest.fixture(autouse=True)
def container(monkeypatch):
    """Give the container a known name and verify it is always removed."""
    name_part = os.urandom(8).hex()
    monkeypatch.setattr(
        sandbox, "uuid4", lambda: SimpleNamespace(hex=name_part)
    )

    yield

    remaining = subprocess.run(
        [
            "docker",
            "ps",
            "--all",
            "--quiet",
            f"--filter=label={CONTAINER_LABEL}",
            f"--filter=name={name_part}",
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )
    assert remaining.stdout == b""


@pytest.fixture
def repository(tmp_path):
    root = tmp_path / "repository"
    (root / "app").mkdir(parents=True)
    (root / "app" / "main.py").write_text(VULNERABLE_CODE)
    (root / "settings.env").write_text(
        f"GITHUB_TOKEN={FAKE_GITHUB_TOKEN_RANDOM}  # gitleaks:allow\n"
    )
    return root


# Gitleaks discards low-entropy values, so this one must look random.
FAKE_GITHUB_TOKEN_RANDOM = "ghp_" + "x7Kq2Lm9Rt4Vb8Nz" + "1Wc5Yd3Hf6Jg0PsAeUiO"


def run_python(code, repository, **options):
    return run_in_sandbox(["python", "-c", code], repository, **options)


def test_bandit_scan(repository):
    with staged_source(repository) as staged:
        result = run_scanner("bandit", staged)

    rules = {(f.rule_id, f.file_path, f.line_number) for f in result.findings}
    assert ("B105", "app/main.py", 3) in rules
    assert ("B602", "app/main.py", 4) in rules
    assert result.is_partial is False
    assert FAKE_PASSWORD not in result.model_dump_json()


def test_gitleaks_scan(repository):
    with staged_source(repository) as staged:
        result = run_scanner("gitleaks", staged)

    assert ("github-pat", "settings.env", 1) in {
        (f.rule_id, f.file_path, f.line_number) for f in result.findings
    }
    assert result.is_partial is False
    assert FAKE_GITHUB_TOKEN_RANDOM not in result.model_dump_json()


@pytest.mark.parametrize("tool", ["bandit", "gitleaks"])
def test_clean_repository_has_no_findings(tool, tmp_path):
    (tmp_path / "main.py").write_text("value = 1\n")

    with staged_source(tmp_path) as staged:
        result = run_scanner(tool, staged)

    assert result.findings == ()
    assert result.is_partial is False


@pytest.mark.parametrize("tool", ["bandit", "gitleaks"])
def test_report_stays_valid_for_many_files(tool, repository):
    for number in range(60):
        (repository / f"module_{number}.py").write_text("value = 1\n")

    with staged_source(repository) as staged:
        assert run_scanner(tool, staged).findings


def test_repository_cannot_configure_the_scanners(repository):
    (repository / ".bandit").write_text(
        "[bandit]\nskips = B105,B602\nexclude = /scan/repo/app\n"
    )
    (repository / ".gitleaks.toml").write_text(
        'title = "x"\n[allowlist]\npaths = [".*"]\n'
    )
    (repository / ".gitleaksignore").write_text(
        "/scan/repo/settings.env:github-pat:1\n"
        "settings.env:github-pat:1\n"
        "repo/settings.env:github-pat:1\n"
    )

    with staged_source(repository) as staged:
        bandit = run_scanner("bandit", staged)
        gitleaks = run_scanner("gitleaks", staged)

    assert {"B105", "B602"} <= {f.rule_id for f in bandit.findings}
    assert "github-pat" in {f.rule_id for f in gitleaks.findings}


def test_repository_code_is_not_executed(tmp_path):
    for name in ("setup.py", "conftest.py", "json.py", "bandit.py"):
        (tmp_path / name).write_text("raise SystemExit(3)\n")

    with staged_source(tmp_path) as staged:
        assert run_scanner("bandit", staged).tool_error_count == 0


def test_container_restrictions(repository):
    probe = """
import json, os, socket

def denied(action):
    try:
        action()
    except OSError:
        return True
    return False

status = dict(
    line.split(":\\t", 1) for line in open("/proc/self/status")
    if ":\\t" in line
)
print(json.dumps({
    "uid": os.getuid(),
    "capabilities": [int(status[k], 16) for k in ("CapEff", "CapBnd")],
    "no_new_privileges": status["NoNewPrivs"].strip(),
    "seccomp": status["Seccomp"].strip(),
    "interfaces": [name for _, name in socket.if_nameindex()],
    "no_network": denied(
        lambda: socket.create_connection(("1.1.1.1", 443), 3)
    ),
    "source_read_only": denied(lambda: open("/scan/repo/new", "w")),
    "root_read_only": denied(lambda: open("/usr/new", "w")),
    "docker_socket": os.path.exists("/var/run/docker.sock"),
    "environment": {k: v for k, v in os.environ.items() if v},
    "source": sorted(os.listdir("/scan/repo")),
    "configuration": [
        os.access(f"/etc/sentinel/{name}", os.R_OK)
        and not os.access(f"/etc/sentinel/{name}", os.W_OK)
        for name in ("bandit.ini", "gitleaks.toml")
    ],
}))
"""
    with staged_source(repository) as staged:
        result = json.loads(run_python(probe, staged.path))

    environment = result.pop("environment")
    interfaces = result.pop("interfaces")
    assert result == {
        "uid": 65532,
        "capabilities": [0, 0],
        "no_new_privileges": "1",
        "seccomp": "2",
        "no_network": True,
        "source_read_only": True,
        "root_read_only": True,
        "docker_socket": False,
        "source": ["app", "settings.env"],
        "configuration": [True, True],
    }
    assert "eth0" not in interfaces
    assert not [
        name
        for name in environment
        if any(
            word in name.upper()
            for word in ("SECRET", "PASSWORD", "TOKEN", "POSTGRES", "PROXY")
        )
    ]


def test_process_limit(tmp_path):
    code = """
import os, time
children = 0
try:
    while children < 1000:
        if os.fork() == 0:
            time.sleep(30)
            os._exit(0)
        children += 1
except OSError:
    pass
print(children, flush=True)
os._exit(0)
"""
    assert 0 < int(run_python(code, tmp_path, timeout=60)) < 128


def test_memory_limit(tmp_path):
    with pytest.raises(ScannerExecutionError, match="exit code"):
        run_python("x = b'x' * (2 * 1024 ** 3)", tmp_path, timeout=60)


def test_temporary_storage_limit(tmp_path):
    code = (
        "f = open('/tmp/x', 'wb')\n"
        "for _ in range(200): f.write(b'x' * 1024 ** 2)"
    )
    with pytest.raises(ScannerExecutionError, match="exit code"):
        run_python(code, tmp_path, timeout=60)


def test_endless_output_is_stopped(tmp_path):
    with pytest.raises(ScannerExecutionError, match="output exceeds"):
        run_python(
            "while True: print('x' * 10000)",
            tmp_path,
            timeout=60,
            max_output_bytes=1_000_000,
        )


def test_endless_run_is_stopped(tmp_path):
    with pytest.raises(ScannerTimeoutError):
        run_python("import time; time.sleep(600)", tmp_path, timeout=3)


def test_cancelled_run_is_stopped(tmp_path):
    with pytest.raises(ScannerCancelledError):
        run_python(
            "import time; time.sleep(600)",
            tmp_path,
            timeout=60,
            is_cancelled=lambda: True,
        )
