# syntax=docker/dockerfile:1
#
# SIG-phi kill test: the "laptop" side in a Linux container, for a Windows PC with Docker Desktop.
# Ubuntu 24.04 with Python (venv), git, rsync, ssh, Ansible (ansible-core 2.16 with ansible.posix), Terraform and
# Claude Code, and a non-root user "kt". Run the container with a named volume on /home/kt, so the repository,
# the Terraform state, the SSH key and Claude's login survive restarts and image rebuilds.
# Build and run: see 1_SETUP_DOCKER.md at the top of the bundle.
#
#   docker build -t sigphi-kt .            (from this folder; about 5-10 minutes)

FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8 LC_ALL=C.UTF-8

# Ubuntu packages. Ubuntu 24.04's "ansible" is ansible-core 2.16 plus the collections, ansible.posix included.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      ca-certificates curl wget gnupg lsb-release sudo less nano procps iproute2 tzdata \
      python3 python3-venv python3-pip python3-yaml \
      git unzip zip rsync openssh-client ansible \
 && rm -rf /var/lib/apt/lists/* \
 && ansible --version | head -1

# Terraform-compatible CLI: OpenTofu, installed under the name "terraform" only.
# HashiCorp's apt repository, release downloads and registry.terraform.io answer "Content not available in your
# region" from this PC's network (2 October 2026), so Terraform can neither be installed nor fetch providers here.
# OpenTofu, the open-source fork of Terraform, reads the same configuration (the package was checked with OpenTofu
# 1.8.5) and gets digitalocean/digitalocean and hashicorp/local from registry.opentofu.org (GitHub downloads).
# With no "tofu" on the PATH, the runbook's commands and the deny rules in .claude/settings.json (terraform
# apply/destroy) apply unchanged; `terraform -version` prints "OpenTofu v...".
# The release is checked against OpenTofu's signing key (fingerprint pinned) and its SHA256SUMS.
ARG TOFU_VERSION=1.13.1
ARG TOFU_GPG_FPR=E3E6E43D84CB852EADB0051D0C0AF313E5FD9F80
RUN set -eu; arch=$(dpkg --print-architecture); v=$TOFU_VERSION; d=$(mktemp -d); cd "$d"; \
    base="https://github.com/opentofu/opentofu/releases/download/v$v"; \
    curl -fsSL -O "$base/tofu_${v}_linux_${arch}.zip" -O "$base/tofu_${v}_SHA256SUMS" -O "$base/tofu_${v}_SHA256SUMS.gpgsig"; \
    curl -fsSL -o opentofu.asc https://get.opentofu.org/opentofu.asc; \
    export GNUPGHOME="$d/gnupg"; mkdir -m 700 "$GNUPGHOME"; \
    gpg --batch --quiet --import opentofu.asc; \
    gpg --batch --status-fd 1 --verify "tofu_${v}_SHA256SUMS.gpgsig" "tofu_${v}_SHA256SUMS" > gpg-status.txt; \
    grep -q "^\[GNUPG:\] VALIDSIG .* ${TOFU_GPG_FPR}\$" gpg-status.txt; \
    grep " tofu_${v}_linux_${arch}.zip\$" "tofu_${v}_SHA256SUMS" | sha256sum -c -; \
    unzip -q "tofu_${v}_linux_${arch}.zip" tofu; \
    install -m 0755 tofu /usr/local/bin/terraform; \
    cd /; rm -rf "$d"; \
    terraform -version | head -1

# The user Claude Code and you work as (Claude Code's docs recommend a non-root user in containers)
RUN useradd -m -s /bin/bash -u 1001 kt \
 && printf 'kt ALL=(ALL) NOPASSWD:ALL\n' > /etc/sudoers.d/kt \
 && chmod 0440 /etc/sudoers.d/kt

# Every interactive shell (docker exec, and Claude Code started from it) shares one ssh-agent per container, so a
# key with a passphrase needs `ssh-add` only once per container start.
RUN cat >> /etc/bash.bashrc <<'EOF'

# sigphi-kt: one ssh-agent per container, shared by every shell
if [ -n "$HOME" ] && [ "$(id -u)" != "0" ]; then
  mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
  export SSH_AUTH_SOCK="$HOME/.ssh/agent.sock"
  ssh-add -l >/dev/null 2>&1
  if [ $? -eq 2 ]; then
    rm -f "$SSH_AUTH_SOCK"
    ssh-agent -a "$SSH_AUTH_SOCK" >/dev/null
  fi
fi
EOF

USER kt
WORKDIR /home/kt
ENV HOME=/home/kt
ENV PATH=/home/kt/.local/bin:${PATH}

# Claude Code, native installer (docs: code.claude.com/docs/en/setup). It lands in ~/.local/bin, inside the home
# volume, and keeps itself up to date there. Downloaded to a file first, so a failed download fails the build.
RUN curl -fsSL https://claude.ai/install.sh -o /tmp/install-claude.sh \
 && bash /tmp/install-claude.sh \
 && rm -f /tmp/install-claude.sh \
 && /home/kt/.local/bin/claude --version

# Keep the container running; open terminals with: docker exec -it sigphi-kt bash -l
CMD ["sleep", "infinity"]
