# SENTINEL repository checkout image, pinned by digest. Changing anything here
# requires a new tag in app/scanners/sandbox.py.
FROM buildpack-deps:trixie-scm@sha256:1d32756e550eb036b3b91b0bf4c36679d8a60626e365a7ce1b1f951637d3014a

COPY --chmod=0755 fetch-repository.sh /usr/local/bin/fetch-repository

# No configuration from the system, a user or a prompt. Only HTTPS remotes.
ENV GIT_CONFIG_NOSYSTEM=1 \
    GIT_CONFIG_GLOBAL=/dev/null \
    GIT_TERMINAL_PROMPT=0 \
    GIT_ALLOW_PROTOCOL=https \
    HOME=/work

USER 65532:65532
