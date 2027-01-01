"""Runs fixed commands against a staged source tree in a locked-down container.

This module is the isolation boundary: every Docker option is a constant here.
Nothing in it may be derived from an API request or from repository content.
"""

import logging
import math
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from uuid import uuid4

from app.scanners.contracts import MAX_OUTPUT_BYTES


logger = logging.getLogger(__name__)

# Built from backend/scanner-image and never pulled from a registry.
SCANNER_IMAGE = "sentinel-scanner:bandit-1.9.4-gitleaks-8.30.1"
CONTAINER_LABEL = "sentinel.role=scanner"

# The repository is mounted one level below the scanned directory. Gitleaks
# would otherwise honour a .gitleaksignore from the repository root.
SCAN_ROOT = "/scan"
REPOSITORY_MOUNT = f"{SCAN_ROOT}/repo"

SCAN_TIMEOUT_SECONDS = 240
DOCKER_COMMAND_TIMEOUT_SECONDS = 60
CANCELLATION_POLL_SECONDS = 2.0

# Docker injects proxy settings, possibly with credentials, from the client
# configuration into every container unless they are overridden.
_PROXY_VARIABLES = tuple(
    variant
    for name in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "FTP_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
    )
    for variant in (name, name.lower())
)


class ScannerExecutionError(Exception):
    """Scanner could not be run. Never contains scanner output."""


class ScannerCancelledError(ScannerExecutionError):
    """Scan was cancelled while the scanner was running."""


class ScannerTimeoutError(ScannerExecutionError):
    """Scanner exceeded its wall-clock limit."""


def _create_arguments(
    name: str,
    command: Sequence[str],
    repository: Path,
    timeout: float,
) -> list[str]:
    source = str(repository.resolve())
    if "," in source or '"' in source:
        raise ScannerExecutionError("Unsupported staging path")

    arguments = [
        "create",
        # Removes the container even if the worker dies before cleanup.
        "--rm",
        "--pull=never",
        f"--name={name}",
        f"--label={CONTAINER_LABEL}",
        "--network=none",
        "--read-only",
        "--user=65532:65532",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--ipc=none",
        "--cpus=1",
        "--memory=1g",
        "--memory-swap=1g",
        "--pids-limit=128",
        "--ulimit=nofile=1024:1024",
        "--ulimit=core=0:0",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=64m",
        "--workdir=/",
        # Scanner output must not be written to Docker's log files.
        "--log-driver=none",
        f"--mount=type=bind,src={source},dst={REPOSITORY_MOUNT},readonly",
    ]
    arguments += [f"--env={variable}=" for variable in _PROXY_VARIABLES]
    arguments += [
        SCANNER_IMAGE,
        # Backstop that ends the container if the worker disappears.
        "timeout",
        "--signal=KILL",
        str(math.ceil(timeout) + 10),
        *command,
    ]
    return arguments


def _create_container(arguments: list[str]) -> None:
    try:
        result = subprocess.run(
            ["docker", *arguments],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=DOCKER_COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise ScannerExecutionError("Docker is not available") from None

    if result.returncode != 0:
        # The container has not started, so this is Docker's own message.
        logger.error(
            "Could not create scanner container: %s",
            result.stderr[:500].decode("utf-8", "replace").strip(),
        )
        raise ScannerExecutionError("Scanner container could not be created")


def _run_container(
    name: str,
    timeout: float,
    max_output_bytes: int,
    is_cancelled: Callable[[], bool] | None,
) -> bytes:
    deadline = time.monotonic() + timeout
    output = bytearray()

    process = subprocess.Popen(
        ["docker", "start", "--attach", name],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        # Tool diagnostics can quote source code, so they are discarded.
        stderr=subprocess.DEVNULL,
    )

    def read_output() -> None:
        while len(output) <= max_output_bytes:
            chunk = process.stdout.read1(64 * 1024)
            if not chunk:
                return
            output.extend(chunk)

    reader = threading.Thread(target=read_output, daemon=True)

    try:
        reader.start()

        while reader.is_alive():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ScannerTimeoutError("Scanner exceeded its time limit")

            reader.join(min(remaining, CANCELLATION_POLL_SECONDS))

            if reader.is_alive() and is_cancelled and is_cancelled():
                raise ScannerCancelledError("Scan was cancelled")

        if len(output) > max_output_bytes:
            raise ScannerExecutionError("Scanner output exceeds the limit")

        try:
            exit_code = process.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise ScannerTimeoutError(
                "Scanner exceeded its time limit"
            ) from None
    finally:
        process.kill()
        process.wait()
        reader.join()
        process.stdout.close()

    if exit_code != 0:
        raise ScannerExecutionError(
            f"Scanner failed with exit code {exit_code}"
        )

    return bytes(output)


def _remove_container(name: str) -> None:
    try:
        result = subprocess.run(
            ["docker", "rm", "--force", name],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=DOCKER_COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        logger.error("Could not remove scanner container %s", name)
        return

    already_removed = (
        b"No such container" in result.stderr
        or b"already in progress" in result.stderr
    )
    if result.returncode != 0 and not already_removed:
        logger.error("Could not remove scanner container %s", name)


def run_in_sandbox(
    command: Sequence[str],
    repository: Path,
    *,
    timeout: float = SCAN_TIMEOUT_SECONDS,
    max_output_bytes: int = MAX_OUTPUT_BYTES,
    is_cancelled: Callable[[], bool] | None = None,
) -> bytes:
    """Run a trusted constant command and return its bounded stdout.

    ``repository`` must come from ``staged_source``. The container is removed
    on success, failure, timeout and cancellation. ``is_cancelled`` is polled
    while the scanner is running.
    """
    name = f"sentinel-scan-{uuid4().hex}"

    try:
        _create_container(
            _create_arguments(name, command, repository, timeout)
        )
        return _run_container(
            name, timeout, max_output_bytes, is_cancelled
        )
    finally:
        _remove_container(name)
