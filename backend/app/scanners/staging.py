"""Bounded, link-free copies of source for the scanner sandbox.

Source is either a Git archive or a local directory. A local directory must
be chosen by trusted code, never by an API user, and must not be modified by
untrusted processes while it is being copied.
Nothing from the tree is executed or interpreted.
"""

import logging
import os
import re
import shutil
import stat
import tarfile
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import BinaryIO


logger = logging.getLogger(__name__)

_WORKSPACE_PREFIX = "sentinel-scan-"
_CHUNK_SIZE = 1024 * 1024
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
_OPEN_FLAGS = (
    os.O_RDONLY
    | getattr(os, "O_BINARY", 0)
    | getattr(os, "O_NOFOLLOW", 0)
    | getattr(os, "O_NONBLOCK", 0)
)


class StagingError(Exception):
    """Source cannot be staged. Messages never contain repository paths."""


@dataclass(frozen=True)
class StagingLimits:
    max_entries: int = 50_000
    max_depth: int = 64
    max_file_bytes: int = 10 * 1024 * 1024
    max_total_bytes: int = 500 * 1024 * 1024


DEFAULT_LIMITS = StagingLimits()


@dataclass
class StagedSource:
    """A staged tree and what was deliberately left out of it."""

    path: Path
    file_count: int = 0
    total_bytes: int = 0
    skipped_links: int = 0
    skipped_special: int = 0
    skipped_large: int = 0
    skipped_unreadable: int = 0
    skipped_submodules: int = 0
    # Exact commit the source was taken from, if it came from Git.
    commit: str | None = None

    @property
    def is_partial(self) -> bool:
        return bool(
            self.skipped_links
            or self.skipped_special
            or self.skipped_large
            or self.skipped_unreadable
            or self.skipped_submodules
        )


def _is_link(info: os.stat_result) -> bool:
    # Windows junctions are reparse points but not symbolic links.
    attributes = getattr(info, "st_file_attributes", 0)
    return stat.S_ISLNK(info.st_mode) or bool(attributes & _REPARSE_POINT)


def _write_file(
    reader: BinaryIO,
    target: Path,
    staged: StagedSource,
    limits: StagingLimits,
) -> None:
    # Count bytes actually read instead of trusting the reported size.
    copied = 0
    with open(target, "xb") as writer:
        while chunk := reader.read(_CHUNK_SIZE):
            copied += len(chunk)
            if copied > limits.max_file_bytes:
                break
            if staged.total_bytes + copied > limits.max_total_bytes:
                raise StagingError("Source exceeds the total size limit")
            writer.write(chunk)

    if copied > limits.max_file_bytes:
        target.unlink()
        staged.skipped_large += 1
        return

    # Readable by the unprivileged container user, never executable.
    target.chmod(0o644)
    staged.file_count += 1
    staged.total_bytes += copied


def _copy_file(
    source: str,
    target: Path,
    staged: StagedSource,
    limits: StagingLimits,
) -> None:
    descriptor = os.open(source, _OPEN_FLAGS)

    with os.fdopen(descriptor, "rb") as reader:
        if stat.S_ISREG(os.fstat(descriptor).st_mode):
            _write_file(reader, target, staged, limits)
        else:
            staged.skipped_special += 1


def _copy_tree(
    source: Path,
    staged: StagedSource,
    limits: StagingLimits,
) -> None:
    entries_seen = 0
    pending = [(str(source), staged.path, 0)]

    while pending:
        directory, target_directory, depth = pending.pop()

        if depth > limits.max_depth:
            raise StagingError("Source exceeds the directory depth limit")

        try:
            target_directory.mkdir()
            target_directory.chmod(0o755)
            iterator = os.scandir(directory)
        except OSError:
            staged.skipped_unreadable += 1
            continue

        with iterator:
            for entry in iterator:
                entries_seen += 1
                if entries_seen > limits.max_entries:
                    raise StagingError("Source exceeds the file count limit")

                # Git metadata may hold remote credentials and hooks.
                if entry.name.lower() == ".git":
                    continue

                target = target_directory / entry.name

                try:
                    info = entry.stat(follow_symlinks=False)

                    if _is_link(info):
                        staged.skipped_links += 1
                    elif stat.S_ISDIR(info.st_mode):
                        pending.append((entry.path, target, depth + 1))
                    elif not stat.S_ISREG(info.st_mode):
                        staged.skipped_special += 1
                    elif info.st_size > limits.max_file_bytes:
                        staged.skipped_large += 1
                    else:
                        _copy_file(entry.path, target, staged, limits)
                except OSError:
                    staged.skipped_unreadable += 1


def _member_parts(name: str, limits: StagingLimits) -> list[str] | None:
    """Split an archive path, or return None if it cannot be created safely."""
    parts = name.split("/")

    if len(parts) > limits.max_depth + 1:
        raise StagingError("Source exceeds the directory depth limit")

    for part in parts:
        if (
            part in ("", ".", "..")
            or part.lower() == ".git"
            or "\\" in part
            or "\0" in part
        ):
            return None
        # On Windows such names address devices or alternate data streams, or
        # are silently changed.
        if os.name == "nt" and (
            re.search(r'[\x00-\x1f:*?"<>|]', part)
            or part[-1] in " ."
            or PureWindowsPath(part).is_reserved()
        ):
            return None

    return parts


def _extract_archive(
    archive: BinaryIO,
    staged: StagedSource,
    limits: StagingLimits,
) -> None:
    """Unpack an uncompressed tar archive without using its metadata."""
    staged.path.mkdir()
    staged.path.chmod(0o755)
    directories: set[tuple[str, ...]] = set()
    used_directories: set[tuple[str, ...]] = set()
    entries_seen = 0

    with tarfile.open(fileobj=archive, mode="r:") as tar:
        # Written by "git archive".
        commit = tar.pax_headers.get("comment", "")
        if re.fullmatch(r"[0-9a-f]{40}", commit):
            staged.commit = commit

        while (member := tar.next()) is not None:
            # tarfile remembers every member; the archive may hold many.
            tar.members.clear()
            entries_seen += 1
            if entries_seen > limits.max_entries:
                raise StagingError("Source exceeds the file count limit")

            parts = _member_parts(member.name, limits)
            if parts is None:
                staged.skipped_unreadable += 1
                continue

            used_directories.add(tuple(parts[:-1]))

            if member.isdir():
                directories.add(tuple(parts))
            elif member.issym() or member.islnk():
                staged.skipped_links += 1
            elif not member.isreg():
                staged.skipped_special += 1
            elif member.size > limits.max_file_bytes:
                staged.skipped_large += 1
            else:
                target = staged.path.joinpath(*parts)
                try:
                    # Nothing below the root can be a link: none are created.
                    target.parent.mkdir(parents=True, exist_ok=True)
                    _write_file(
                        tar.extractfile(member), target, staged, limits
                    )
                # ValueError: the name cannot be encoded on this system.
                except (OSError, ValueError):
                    staged.skipped_unreadable += 1

    # Git does not store empty directories; in an archive they are submodules.
    staged.skipped_submodules = len(directories - used_directories)


@contextmanager
def _workspace() -> Iterator[Path]:
    # Private (0700); only its "repo" child is ever mounted.
    workspace = Path(tempfile.mkdtemp(prefix=_WORKSPACE_PREFIX))

    try:
        yield workspace
    finally:
        try:
            shutil.rmtree(workspace)
        except OSError:
            logger.error("Could not remove staging workspace %s", workspace)


@contextmanager
def staged_archive(
    download: Callable[[BinaryIO], None],
    limits: StagingLimits = DEFAULT_LIMITS,
) -> Iterator[StagedSource]:
    """Yield a sanitized copy of a Git archive and always remove it.

    ``download`` writes the archive to the file it is given.
    """
    with _workspace() as workspace:
        archive_path = workspace / "source.tar"
        with open(archive_path, "xb") as archive:
            download(archive)

        staged = StagedSource(path=workspace / "repo")
        try:
            with open(archive_path, "rb") as archive:
                _extract_archive(archive, staged, limits)
        except tarfile.TarError:
            raise StagingError("Source archive is invalid") from None
        archive_path.unlink()

        yield staged


@contextmanager
def staged_source(
    source: Path,
    limits: StagingLimits = DEFAULT_LIMITS,
) -> Iterator[StagedSource]:
    """Yield a temporary sanitized copy of ``source`` and always remove it."""
    try:
        info = os.lstat(source)
    except OSError:
        info = None

    if info is None or _is_link(info) or not stat.S_ISDIR(info.st_mode):
        raise StagingError("Source is not a directory")

    with _workspace() as workspace:
        staged = StagedSource(path=workspace / "repo")
        _copy_tree(source, staged, limits)
        yield staged


def remove_stale_workspaces(max_age_seconds: float) -> int:
    """Delete workspaces left behind by workers that were killed."""
    oldest_allowed = time.time() - max_age_seconds
    removed = 0

    with os.scandir(tempfile.gettempdir()) as entries:
        for entry in entries:
            if not entry.name.startswith(_WORKSPACE_PREFIX):
                continue
            try:
                info = entry.stat(follow_symlinks=False)
                if (
                    _is_link(info)
                    or not stat.S_ISDIR(info.st_mode)
                    or info.st_mtime > oldest_allowed
                ):
                    continue
                shutil.rmtree(entry.path)
                removed += 1
            except OSError:
                logger.warning("Could not remove a stale staging workspace")

    return removed
