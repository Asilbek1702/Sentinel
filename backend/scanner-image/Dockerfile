# SENTINEL scanner sandbox image. Everything is pinned by digest or hash.
# Changing any version requires a new tag in app/scanners/sandbox.py.
FROM python:3.13-slim-trixie@sha256:493c6c74ffc9a9c235ac232846b1fef2820e08dcdf3ac3218b31a9ca074ff66d

ADD --checksum=sha256:551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb \
    https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz \
    /tmp/gitleaks.tar.gz

COPY requirements.txt /tmp/requirements.txt

RUN tar -xzf /tmp/gitleaks.tar.gz -C /usr/local/bin gitleaks \
    && chown root:root /usr/local/bin/gitleaks \
    && chmod 0755 /usr/local/bin/gitleaks \
    && pip install --no-cache-dir --no-deps --require-hashes \
        --only-binary :all: -r /tmp/requirements.txt \
    && rm /tmp/gitleaks.tar.gz /tmp/requirements.txt \
    && mkdir -p /scan/repo /etc/sentinel

COPY --chmod=0644 bandit.ini gitleaks.toml /etc/sentinel/

ENV PYTHONDONTWRITEBYTECODE=1

USER 65532:65532
