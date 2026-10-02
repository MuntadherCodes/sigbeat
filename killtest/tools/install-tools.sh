#!/usr/bin/env bash
# install-tools.sh - the tools the kill test needs inside WSL (Ubuntu 24.04). Run once, as your normal user:
#   bash install-tools.sh
# It asks for your sudo password. Safe to re-run: each step skips what is already installed.
#   1 Ubuntu packages (Python venv, git, unzip, rsync, ssh, ...)
#   2 Terraform, from HashiCorp's apt repository
#   3 Ansible, Ubuntu's package (ansible-core 2.16 with the ansible.posix collection)
#   4 Claude Code, with the native installer (into ~/.local/bin; it updates itself)
set -euo pipefail
say() { printf '\n== %s\n' "$*"; }

if [[ "$(id -u)" -eq 0 ]]; then
  echo "Run this as your normal WSL user, not as root (it uses sudo where needed)." >&2
  exit 1
fi
# shellcheck disable=SC1091
. /etc/os-release
[[ "${VERSION_ID:-}" == "24.04" ]] || echo "WARNING: written for Ubuntu 24.04; this is ${PRETTY_NAME:-unknown}."
grep -qi microsoft /proc/version 2>/dev/null || echo "NOTE: this does not look like WSL; continuing anyway."

say "1/4 Ubuntu packages"
sudo apt-get update -q
sudo apt-get install -y -q python3-venv python3-pip python3-yaml git unzip zip curl wget gnupg rsync \
  openssh-client ca-certificates lsb-release

say "2/4 Terraform"
if ! command -v terraform >/dev/null 2>&1; then
  wget -qO - https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor --yes -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
  codename=$(grep -oP '(?<=UBUNTU_CODENAME=).*' /etc/os-release || lsb_release -cs)
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com ${codename} main" \
    | sudo tee /etc/apt/sources.list.d/hashicorp.list >/dev/null
  sudo apt-get update -q
  sudo apt-get install -y -q terraform
fi
terraform -version | head -1

say "3/4 Ansible"
command -v ansible-playbook >/dev/null 2>&1 || sudo apt-get install -y -q ansible
ansible --version | head -1

say "4/4 Claude Code"
if ! command -v claude >/dev/null 2>&1 && [[ ! -x "$HOME/.local/bin/claude" ]]; then
  curl -fsSL https://claude.ai/install.sh | bash
fi
if [[ -x "$HOME/.local/bin/claude" ]]; then
  "$HOME/.local/bin/claude" --version || true
  case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Open a new terminal (or run: source ~/.profile) so that ~/.local/bin is on your PATH." ;;
  esac
fi

say "Done"
echo "Next: bash $(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/check-env.sh"
