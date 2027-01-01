import io
import os
import tarfile

import pytest

from app.scanners import checkout
from app.scanners.checkout import (
    CheckoutError,
    build_ref,
    checked_out_repository,
    parse_github_url,
)
from app.scanners.sandbox import (
    ScannerCancelledError,
    ScannerExitError,
    ScannerOutputLimitError,
    ScannerTimeoutError,
)
from app.scanners.staging import StagingError, StagingLimits, staged_archive


COMMIT = "c" * 40


def make_archive(*entries, commit=COMMIT):
    """Entries are (name, content) or (name, tar type, link target)."""
    buffer = io.BytesIO()
    with tarfile.open(
        fileobj=buffer,
        mode="w",
        format=tarfile.PAX_FORMAT,
        pax_headers={"comment": commit},
    ) as tar:
        for name, kind, *target in entries:
            member = tarfile.TarInfo(name)
            content = b""
            if isinstance(kind, str):
                content = kind.encode()
                member.size = len(content)
            else:
                member.type = kind
                member.linkname = target[0] if target else ""
            tar.addfile(member, io.BytesIO(content))
    return buffer.getvalue()


def stage(data, limits=StagingLimits()):
    return staged_archive(lambda file: file.write(data), limits)


def relative_files(root):
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file()
    }


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/owner/name",
        "https://github.com/owner/name/",
        "https://github.com/owner/name.git",
        "https://www.github.com/owner/name",
        "https://GitHub.com/owner/name",
    ],
)
def test_github_urls_are_accepted(url):
    assert parse_github_url(url) == "owner/name"


@pytest.mark.parametrize(
    "url",
    [
        None,
        "",
        "http://github.com/owner/name",
        "file:///etc/passwd",
        "ssh://git@github.com/owner/name",
        "git@github.com:owner/name",
        "https://github.com.evil.example/owner/name",
        "https://evil.example/owner/name",
        "https://127.0.0.1/owner/name",
        "https://user:synthetic@github.com/owner/name",
        "https://github.com@evil.example/owner/name",
        "https://github.com:8443/owner/name",
        "https://github.com/owner",
        "https://github.com/owner/name/tree/main",
        "https://github.com/owner/..",
        "https://github.com/../name",
        "https://github.com/-owner/name",
        "https://github.com/owner/na%2fme",
        "https://github.com/owner/name?x=1",
        "https://github.com/owner/name#x",
        "https://[broken/owner/name",
    ],
)
def test_other_urls_are_rejected(url):
    with pytest.raises(CheckoutError) as error:
        parse_github_url(url)

    assert "synthetic" not in str(error.value)


@pytest.mark.parametrize(
    "branch", ["main", "feature/x-1", "release_1.0", "ветка", "a@b", "x#1"]
)
def test_branches_become_full_refs(branch):
    assert build_ref(branch, None) == f"refs/heads/{branch}"


@pytest.mark.parametrize(
    "branch",
    [
        "",
        "-upload-pack=x",
        "main:refs/heads/x",
        "*",
        "a..b",
        "a b",
        "a\nb",
        "a~1",
        "a^",
        "a@{1}",
        "a\\b",
        "/a",
        "a/",
        "a//b",
        "a/.b",
        "a.lock",
        "x" * 256,
    ],
)
def test_invalid_branches_are_rejected(branch):
    with pytest.raises(CheckoutError):
        build_ref(branch, None)


def test_commit_takes_precedence_and_must_be_full():
    assert build_ref("main", "A" * 40) == "a" * 40

    with pytest.raises(CheckoutError, match="40-character"):
        build_ref("main", "abcdef1")


def test_repository_is_downloaded_and_staged(monkeypatch):
    commands = []

    def run_checkout(command, output, **_options):
        commands.append(command)
        output.write(make_archive(("app", tarfile.DIRTYPE), ("app/a.py", "x")))

    monkeypatch.setattr(checkout, "run_checkout", run_checkout)

    with checked_out_repository(
        "https://github.com/owner/name.git", "main", None
    ) as staged:
        workspace = staged.path.parent
        assert relative_files(workspace) == {"repo/app/a.py"}
        assert staged.commit == COMMIT
        assert staged.is_partial is False

    assert commands == [["fetch-repository", "owner/name", "refs/heads/main"]]
    assert not workspace.exists()


@pytest.mark.parametrize(
    ("error", "expected", "message"),
    [
        (ScannerExitError(3), CheckoutError, "could not be downloaded"),
        (ScannerOutputLimitError("x"), CheckoutError, "too large"),
        (ScannerTimeoutError("x"), CheckoutError, "too long"),
        (ScannerExitError(4), ScannerExitError, "exit code 4"),
        (ScannerCancelledError("x"), ScannerCancelledError, "x"),
    ],
)
def test_download_errors(monkeypatch, error, expected, message):
    def run_checkout(*_args, **_options):
        raise error

    monkeypatch.setattr(checkout, "run_checkout", run_checkout)

    with pytest.raises(expected, match=message):
        with checked_out_repository("https://github.com/o/r", "main", None):
            pass


def test_hostile_archive_entries_are_skipped(tmp_path):
    data = make_archive(
        ("ok.py", "x"),
        ("../escape.py", "x"),
        ("/absolute.py", "x"),
        ("a/../../escape.py", "x"),
        ("a\\..\\b.py", "x"),
        (".git/config", "x"),
        ("link", tarfile.SYMTYPE, "/etc"),
        ("link/inside.py", "x"),
        ("hard", tarfile.LNKTYPE, "ok.py"),
        ("fifo", tarfile.FIFOTYPE),
        ("device", tarfile.CHRTYPE),
    )

    with stage(data) as staged:
        assert relative_files(staged.path.parent) == {
            "repo/ok.py",
            "repo/link/inside.py",
        }
        assert not (staged.path / "link").is_symlink()
        assert staged.skipped_unreadable == 5
        assert staged.skipped_links == 2
        assert staged.skipped_special == 2


@pytest.mark.skipif(os.name != "nt", reason="Windows name rules")
@pytest.mark.parametrize("name", ["NUL", "aux.py", "a.py:stream", "a.py."])
def test_special_windows_names_are_skipped(name):
    with stage(make_archive((name, "x"))) as staged:
        assert relative_files(staged.path) == set()
        assert staged.skipped_unreadable == 1


def test_submodules_are_counted():
    data = make_archive(
        ("app", tarfile.DIRTYPE),
        ("app/a.py", "x"),
        ("nested", tarfile.DIRTYPE),
        ("nested/deep", tarfile.DIRTYPE),
        ("nested/deep/b.py", "x"),
        ("vendor", tarfile.DIRTYPE),
    )

    with stage(data) as staged:
        assert staged.skipped_submodules == 1
        assert staged.is_partial is True


def test_large_files_are_skipped():
    data = make_archive(("big", "x" * 11), ("small", "x"))

    with stage(data, StagingLimits(max_file_bytes=10)) as staged:
        assert relative_files(staged.path) == {"small"}
        assert staged.skipped_large == 1


@pytest.mark.parametrize(
    "limits",
    [
        StagingLimits(max_entries=1),
        StagingLimits(max_total_bytes=3),
        StagingLimits(max_depth=1),
    ],
)
def test_archive_limits(limits):
    data = make_archive(("a", "xx"), ("b/c/d", "xx"))

    with pytest.raises(StagingError):
        with stage(data, limits):
            pass


@pytest.mark.parametrize("data", [b"", b"not a tar archive" * 100])
def test_invalid_archive(data):
    with pytest.raises(StagingError, match="archive is invalid"):
        with stage(data):
            pass


def test_truncated_archive():
    data = make_archive(("a.py", "x" * 5000))[:3000]

    with pytest.raises(StagingError):
        with stage(data):
            pass


def test_unexpected_commit_is_ignored():
    with stage(make_archive(("a", "x"), commit="not a commit")) as staged:
        assert staged.commit is None
