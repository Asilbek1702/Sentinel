"""Downloads public GitHub repositories for scanning.

Repository URL, branch and commit come from API users. They are reduced here
to validated values, and the host is always github.com.
"""

import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import BinaryIO
from urllib.parse import urlsplit

from app.scanners.sandbox import (
    ScannerExitError,
    ScannerOutputLimitError,
    ScannerTimeoutError,
    run_checkout,
)
from app.scanners.staging import StagedSource, staged_archive


CHECKOUT_TIMEOUT_SECONDS = 180
MAX_ARCHIVE_BYTES = 1024 * 1024 * 1024

_REPOSITORY_PATH = re.compile(
    r"/(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))"
    r"/(?P<name>[A-Za-z0-9._-]{1,100}?)(?:\.git)?/?"
)
_FULL_COMMIT = re.compile(r"[0-9a-f]{40}")

# Rules of "git check-ref-format". Colon and asterisk are also what would
# turn the name into a different refspec.
_INVALID_BRANCH = re.compile(
    r"[\x00-\x20\x7f~^:?*\[\\]|\.\.|@\{|//|/\.|^[./-]|[./]$|\.lock(?:/|$)"
)


class CheckoutError(Exception):
    """Repository cannot be downloaded. The message is safe to show."""


def parse_github_url(url: str | None) -> str:
    """Return ``owner/name`` for a plain https://github.com URL."""
    if not url:
        raise CheckoutError(
            "The repository has no URL. Add its https://github.com address"
        )

    match = None
    try:
        parts = urlsplit(url)
        if (
            parts.scheme == "https"
            and parts.netloc.lower() in ("github.com", "www.github.com")
            and not parts.query
            and not parts.fragment
        ):
            match = _REPOSITORY_PATH.fullmatch(parts.path)
    except ValueError:
        pass

    if match is None or match["name"] in (".", ".."):
        raise CheckoutError(
            "Only https://github.com/owner/name repository URLs are supported"
        )

    return f"{match['owner']}/{match['name']}"


def build_ref(branch: str, commit: str | None) -> str:
    """Return the exact ref to fetch; a commit takes precedence."""
    if commit is not None:
        if not _FULL_COMMIT.fullmatch(commit.lower()):
            raise CheckoutError("A full 40-character commit hash is required")
        return commit.lower()

    if not branch or len(branch) > 255 or _INVALID_BRANCH.search(branch):
        raise CheckoutError("The branch name is invalid")

    return f"refs/heads/{branch}"


@contextmanager
def checked_out_repository(
    url: str | None,
    branch: str,
    commit: str | None,
    is_cancelled: Callable[[], bool] | None = None,
) -> Iterator[StagedSource]:
    """Yield a staged copy of a public GitHub repository."""
    repository = parse_github_url(url)
    ref = build_ref(branch, commit)

    def download(archive: BinaryIO) -> None:
        try:
            run_checkout(
                ["fetch-repository", repository, ref],
                archive,
                timeout=CHECKOUT_TIMEOUT_SECONDS,
                max_output_bytes=MAX_ARCHIVE_BYTES,
                is_cancelled=is_cancelled,
            )
        except ScannerOutputLimitError:
            raise CheckoutError("The repository is too large") from None
        except ScannerTimeoutError:
            raise CheckoutError(
                "Downloading the repository took too long"
            ) from None
        except ScannerExitError as error:
            if error.exit_code == 3:
                raise CheckoutError(
                    "The repository could not be downloaded. Check that it "
                    "is public, is not too large, and that the branch or "
                    "commit exists"
                ) from None
            raise

    with staged_archive(download) as staged:
        yield staged
