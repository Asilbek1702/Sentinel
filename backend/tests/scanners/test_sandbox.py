"""Sandbox behaviour with the Docker CLI replaced by a fake."""

import io
import subprocess
import threading
from types import SimpleNamespace

import pytest

from app.scanners import engine, sandbox
from app.scanners.sandbox import (
    SCANNER_IMAGE,
    ScannerCancelledError,
    ScannerExecutionError,
    ScannerTimeoutError,
    run_in_sandbox,
)
from app.scanners.staging import StagedSource
from tests.scanners.helpers import (
    FAKE_PASSWORD,
    bandit_record,
    bandit_report,
    gitleaks_record,
    gitleaks_report,
)


class BlockingOutput:
    """Stdout of a container that never finishes until it is killed."""

    def __init__(self):
        self.killed = threading.Event()

    def read1(self, _size):
        self.killed.wait(10)
        return b""

    def close(self):
        pass


@pytest.fixture
def docker(monkeypatch):
    fake = SimpleNamespace(
        calls=[],
        output=io.BytesIO(b"[]"),
        exit_code=0,
        create_result=(0, b""),
        remove_result=(0, b""),
    )

    def run(arguments, **_kwargs):
        fake.calls.append(arguments)
        code, stderr = (
            fake.create_result
            if arguments[1] == "create"
            else fake.remove_result
        )
        return SimpleNamespace(returncode=code, stderr=stderr)

    class Process:
        def __init__(self, arguments, **kwargs):
            fake.calls.append(arguments)
            assert kwargs["stderr"] == subprocess.DEVNULL
            self.stdout = fake.output

        def wait(self, _timeout=None):
            return fake.exit_code

        def kill(self):
            if isinstance(self.stdout, BlockingOutput):
                self.stdout.killed.set()

    monkeypatch.setattr(sandbox.subprocess, "run", run)
    monkeypatch.setattr(sandbox.subprocess, "Popen", Process)
    return fake


def operations(docker):
    return [call[1] for call in docker.calls]


def test_container_is_created_with_every_restriction(docker, tmp_path):
    assert run_in_sandbox(["tool", "arg"], tmp_path) == b"[]"

    create = docker.calls[0]
    options = create[2 : create.index(SCANNER_IMAGE)]
    command = create[create.index(SCANNER_IMAGE) + 1 :]

    assert {
        "--rm",
        "--pull=never",
        "--network=none",
        "--read-only",
        "--user=65532:65532",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--memory=1g",
        "--memory-swap=1g",
        "--pids-limit=128",
        "--cpus=1",
        "--log-driver=none",
    } <= set(options)

    mounts = [option for option in options if "--mount" in option]
    assert mounts == [
        f"--mount=type=bind,src={tmp_path.resolve()},"
        "dst=/scan/repo,readonly"
    ]
    assert not any(
        word in option
        for option in options
        for word in ("privileged=", "docker.sock", "--volume", "--device")
    )
    # Only blanked proxy variables may be passed.
    environment = [option for option in options if "--env" in option]
    assert environment and all(
        option.lower().endswith("_proxy=") for option in environment
    )
    assert command[:2] == ["timeout", "--signal=KILL"]
    assert command[3:] == ["tool", "arg"]
    assert operations(docker) == ["create", "start", "rm"]


def test_each_run_uses_its_own_container(docker, tmp_path):
    for _ in range(2):
        docker.output = io.BytesIO(b"[]")
        run_in_sandbox(["tool"], tmp_path)

    assert docker.calls[2][-1] != docker.calls[5][-1]


def test_nonzero_exit_is_an_error_without_output(docker, tmp_path):
    docker.exit_code = 2
    docker.output = io.BytesIO(FAKE_PASSWORD.encode())

    with pytest.raises(ScannerExecutionError) as error:
        run_in_sandbox(["tool"], tmp_path)

    assert str(error.value) == "Scanner failed with exit code 2"
    assert operations(docker)[-1] == "rm"


def test_output_limit(docker, tmp_path):
    docker.output = io.BytesIO(b"x" * 11)

    with pytest.raises(ScannerExecutionError, match="output exceeds"):
        run_in_sandbox(["tool"], tmp_path, max_output_bytes=10)

    assert operations(docker)[-1] == "rm"


def test_timeout_removes_the_container(docker, tmp_path):
    docker.output = BlockingOutput()

    with pytest.raises(ScannerTimeoutError):
        run_in_sandbox(["tool"], tmp_path, timeout=0.05)

    assert operations(docker)[-1] == "rm"


def test_cancellation_removes_the_container(docker, tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "CANCELLATION_POLL_SECONDS", 0.01)
    docker.output = BlockingOutput()
    answers = iter([False, True])

    with pytest.raises(ScannerCancelledError):
        run_in_sandbox(
            ["tool"], tmp_path, is_cancelled=lambda: next(answers)
        )

    assert operations(docker)[-1] == "rm"


def test_create_failure_is_cleaned_up(docker, tmp_path):
    docker.create_result = (1, b"No such image")

    with pytest.raises(ScannerExecutionError, match="could not be created"):
        run_in_sandbox(["tool"], tmp_path)

    assert operations(docker) == ["create", "rm"]


def test_missing_docker_is_reported(monkeypatch, tmp_path):
    def run(*_args, **_kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(sandbox.subprocess, "run", run)

    with pytest.raises(ScannerExecutionError, match="not available"):
        run_in_sandbox(["tool"], tmp_path)


@pytest.mark.parametrize(
    ("stderr", "logged"),
    [
        (b"Error: No such container: x", False),
        (b"removal of container x is already in progress", False),
        (b"permission denied", True),
    ],
)
def test_failed_removal_is_logged(docker, tmp_path, caplog, stderr, logged):
    docker.remove_result = (1, stderr)

    run_in_sandbox(["tool"], tmp_path)

    assert ("Could not remove" in caplog.text) is logged


@pytest.mark.parametrize(
    ("tool", "report"),
    [
        (
            "bandit",
            bandit_report(bandit_record(filename="/scan/repo/app/a.py")),
        ),
        (
            "gitleaks",
            gitleaks_report(gitleaks_record(File="/scan/repo/app/a.py")),
        ),
    ],
)
def test_engine_parses_sandbox_output(docker, tmp_path, tool, report):
    docker.output = io.BytesIO(report)

    result = engine.run_scanner(tool, StagedSource(path=tmp_path))

    assert result.tool == tool
    assert [finding.file_path for finding in result.findings] == ["app/a.py"]
