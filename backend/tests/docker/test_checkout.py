"""Checkout image tests. Opt in with SENTINEL_DOCKER_TESTS=1.

Tests that reach github.com additionally need SENTINEL_NETWORK_TESTS=1.
"""

import io
import json
import os

import pytest

from app.scanners.checkout import CheckoutError, checked_out_repository
from app.scanners.sandbox import run_checkout
from app.scanners.staging import staged_archive


pytestmark = pytest.mark.skipif(
    os.environ.get("SENTINEL_DOCKER_TESTS") != "1",
    reason="Set SENTINEL_DOCKER_TESTS=1 to run Docker tests",
)
needs_network = pytest.mark.skipif(
    os.environ.get("SENTINEL_NETWORK_TESTS") != "1",
    reason="Set SENTINEL_NETWORK_TESTS=1 to contact github.com",
)

# Builds a hostile repository inside the container and lets the real script
# fetch it in place of github.com.
HOSTILE_REPOSITORY = r"""
set -eu
git init -q -b main /work/origin/o/r.git
cd /work/origin/o/r.git
mkdir hidden
printf 'secret\n' > hidden/a.py
printf 'secret\n' > hidden.py
printf 'plain $Format:%%H$ $Id$\n' > text.py
ln -s /etc/passwd link
cat > .gitattributes <<'EOF'
* text eol=crlf ident export-subst working-tree-encoding=UTF-16
hidden export-ignore
hidden.py export-ignore
text.py filter=evil
.gitattributes export-ignore
EOF
git -c core.attributesFile=/dev/null add . 2>/dev/null || true
git rm -q --cached -r . 2>/dev/null || true
for file in hidden/a.py hidden.py text.py .gitattributes; do
    git update-index --add --cacheinfo \
        "100644,$(git hash-object -w --no-filters "$file"),$file"
done
git update-index --add --cacheinfo \
    "120000,$(printf /etc/passwd | git hash-object -w --stdin),link"
git update-index --add --cacheinfo \
    "160000,1111111111111111111111111111111111111111,module"
git -c user.name=t -c user.email=t@example.com commit -q -m x
export GIT_ALLOW_PROTOCOL=file GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=url./work/origin/.insteadOf
export GIT_CONFIG_VALUE_0=https://github.com/
exec fetch-repository o/r refs/heads/main
"""


def run(command, output, **options):
    run_checkout(
        command,
        output,
        **{"timeout": 60, "max_output_bytes": 10_000_000} | options,
    )


def test_repository_cannot_hide_or_change_files():
    with staged_archive(
        lambda file: run(["sh", "-c", HOSTILE_REPOSITORY], file)
    ) as staged:
        files = {
            path.relative_to(staged.path).as_posix(): path.read_bytes()
            for path in staged.path.rglob("*")
            if path.is_file()
        }
        assert files.pop(".gitattributes")
        assert files == {
            "hidden/a.py": b"secret\n",
            "hidden.py": b"secret\n",
            "text.py": b"plain $Format:%H$ $Id$\n",
        }
        assert staged.skipped_links == 1
        assert staged.skipped_submodules == 1
        assert len(staged.commit) == 40


def test_container_restrictions():
    script = """
    printf '{"uid": "%s", "caps": "%s", "root": "%s", "scan": "%s"}' \
        "$(id -u)" \
        "$(sed -n 's/^CapEff:[[:space:]]*//p' /proc/self/status)" \
        "$(touch /usr/new 2>/dev/null && echo writable || echo denied)" \
        "$(ls /scan /var/run/docker.sock 2>/dev/null | wc -l)"
    """
    output = io.BytesIO()
    run(["sh", "-c", script], output)

    assert json.loads(output.getvalue()) == {
        "uid": "65532",
        "caps": "0" * 16,
        "root": "denied",
        "scan": "0",
    }


@needs_network
def test_public_repository():
    with checked_out_repository(
        "https://github.com/octocat/Hello-World", "master", None
    ) as staged:
        assert (staged.path / "README").is_file()
        commit = staged.commit

    with checked_out_repository(
        "https://github.com/octocat/Hello-World", "ignored", commit
    ) as staged:
        assert staged.commit == commit


@needs_network
def test_missing_branch():
    with pytest.raises(CheckoutError, match="could not be downloaded"):
        with checked_out_repository(
            "https://github.com/octocat/Hello-World", "no-such-branch", None
        ):
            pass
