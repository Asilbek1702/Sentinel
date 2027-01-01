#!/bin/sh
# Writes one commit of a public GitHub repository to stdout as a tar archive.
# Usage: fetch-repository OWNER/NAME REF   (both validated by the caller)
#
# There is no working tree, so hooks, filters and submodules never run.
# Exit codes: 3 = could not be fetched, 4 = could not be archived.
set -eu

git init --quiet --bare /work/repository.git
cd /work/repository.git

# Highest precedence: a repository must not use its own .gitattributes to hide
# files from the archive or to change their content.
cat > info/attributes <<'ATTRIBUTES'
* -export-ignore -export-subst -text -ident !eol !filter !working-tree-encoding
ATTRIBUTES

git -c http.followRedirects=false \
    -c fetch.fsckObjects=true \
    -c gc.auto=0 \
    fetch --quiet --depth=1 --no-tags --no-recurse-submodules \
    "https://github.com/$1.git" "$2" || exit 3

git archive --format=tar "$(git rev-parse --verify 'FETCH_HEAD^{commit}')" \
    || exit 4
