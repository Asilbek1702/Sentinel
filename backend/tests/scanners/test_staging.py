import os
from pathlib import Path

import pytest

from app.scanners.staging import (
    StagingError,
    StagingLimits,
    remove_stale_workspaces,
    staged_source,
)


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "source"
    (root / "app").mkdir(parents=True)
    (root / "app" / "main.py").write_text("print('hi')\n")
    (root / "README.md").write_text("readme")
    return root


def symlink_or_skip(link, target, **kwargs):
    try:
        os.symlink(target, link, **kwargs)
    except OSError:
        pytest.skip("Creating symbolic links is not permitted here")


def relative_files(root):
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    }


def test_copies_regular_files_and_cleans_up(source):
    with staged_source(source) as staged:
        workspace = staged.path.parent
        assert relative_files(staged.path) == {"README.md", "app/main.py"}
        assert staged.file_count == 2
        assert staged.is_partial is False

    assert not workspace.exists()
    assert relative_files(source) == {"README.md", "app/main.py"}


def test_workspace_is_removed_when_the_scan_fails(source):
    with pytest.raises(RuntimeError):
        with staged_source(source) as staged:
            workspace = staged.path.parent
            raise RuntimeError

    assert not workspace.exists()


def test_git_metadata_is_never_staged(source):
    (source / ".git" / "hooks").mkdir(parents=True)
    (source / ".git" / "config").write_text("url = https://u:p@example.com")
    (source / "app" / ".git").write_text("gitdir: ../../elsewhere")

    with staged_source(source) as staged:
        assert relative_files(staged.path) == {"README.md", "app/main.py"}


def test_symlinks_are_skipped(source, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("private")
    symlink_or_skip(source / "file-link", outside / "private.txt")
    symlink_or_skip(
        source / "dir-link", outside, target_is_directory=True
    )
    symlink_or_skip(source / "loop", source, target_is_directory=True)

    with staged_source(source) as staged:
        assert relative_files(staged.path) == {"README.md", "app/main.py"}
        assert staged.skipped_links == 3
        assert staged.is_partial is True


@pytest.mark.skipif(os.name != "nt", reason="Junctions exist on Windows only")
def test_windows_junctions_are_skipped(source, tmp_path):
    import _winapi

    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("private")
    _winapi.CreateJunction(str(outside), str(source / "junction"))

    with staged_source(source) as staged:
        assert relative_files(staged.path) == {"README.md", "app/main.py"}
        assert staged.skipped_links == 1


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="Requires POSIX FIFOs")
def test_special_files_are_skipped(source):
    os.mkfifo(source / "pipe")

    with staged_source(source) as staged:
        assert staged.skipped_special == 1


def test_large_files_are_skipped_and_reported(source):
    (source / "big.bin").write_bytes(b"x" * 101)

    with staged_source(source, StagingLimits(max_file_bytes=100)) as staged:
        assert "big.bin" not in relative_files(staged.path)
        assert staged.skipped_large == 1
        assert staged.is_partial is True


@pytest.mark.parametrize(
    "limits",
    [
        StagingLimits(max_entries=2),
        StagingLimits(max_total_bytes=10),
        StagingLimits(max_depth=0),
    ],
)
def test_exceeding_a_total_limit_fails(source, limits, monkeypatch, tmp_path):
    workspaces = tmp_path / "workspaces"
    workspaces.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(workspaces))

    with pytest.raises(StagingError):
        with staged_source(source, limits):
            pass

    assert list(workspaces.iterdir()) == []


def test_only_old_workspaces_are_removed(monkeypatch, tmp_path):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    for name in ("sentinel-scan-old", "sentinel-scan-new", "other-old"):
        (tmp_path / name / "repo").mkdir(parents=True)
    (tmp_path / "sentinel-scan-file").write_text("not a workspace")
    for path in tmp_path.iterdir():
        if path.name != "sentinel-scan-new":
            os.utime(path, (0, 0))

    assert remove_stale_workspaces(60) == 1
    assert {path.name for path in tmp_path.iterdir()} == {
        "sentinel-scan-new",
        "other-old",
        "sentinel-scan-file",
    }


def test_source_must_be_a_real_directory(source, tmp_path):
    for invalid in (source / "README.md", Path(tmp_path / "missing")):
        with pytest.raises(StagingError):
            with staged_source(invalid):
                pass


def test_linked_source_root_is_rejected(source, tmp_path):
    symlink_or_skip(tmp_path / "link", source, target_is_directory=True)

    with pytest.raises(StagingError):
        with staged_source(tmp_path / "link"):
            pass
