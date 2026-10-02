#!/usr/bin/env bash
# check-env.sh - read-only check of everything day 0 and day 1 of the kill test need on this machine (WSL).
#   bash check-env.sh            # run anywhere; inside the repository it also checks the repository
# Prints PASS / WARN / FAIL per item and exits 1 if anything FAILs. Changes nothing.
set -uo pipefail
fails=0
pass() { printf 'PASS  %s\n' "$*"; }
warn() { printf 'WARN  %s\n' "$*"; }
fail() { printf 'FAIL  %s\n' "$*"; fails=$((fails + 1)); }
have() { command -v "$1" >/dev/null 2>&1; }
# version_ge A B: A >= B (dotted numbers)
version_ge() { [[ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -1)" == "$2" ]]; }

echo "== system"
if [[ -f /.dockerenv ]]; then
  pass "Docker container ($(hostname))"
elif grep -qi microsoft /proc/version 2>/dev/null; then
  if uname -r | grep -qi wsl2; then pass "WSL 2 ($(uname -r))"; else warn "WSL, but the kernel does not say WSL2 ($(uname -r))"; fi
else
  warn "not WSL ($(uname -sr)); fine on a Linux machine"
fi
# shellcheck disable=SC1091
. /etc/os-release 2>/dev/null || true
if [[ "${VERSION_ID:-}" == "24.04" ]]; then pass "Ubuntu 24.04"; else warn "${PRETTY_NAME:-unknown OS} (written for Ubuntu 24.04)"; fi

echo "== tools"
if have python3; then
  pv=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')
  if version_ge "$pv" 3.10; then pass "python3 $pv"; else fail "python3 $pv (need 3.10 or later)"; fi
  python3 -c 'import venv, ensurepip' 2>/dev/null && pass "python3 venv" || fail "python3 venv missing: sudo apt install python3-venv"
  python3 -c 'import yaml' 2>/dev/null && pass "python3 yaml (for kt-sync on the laptop)" || warn "python3 yaml missing: sudo apt install python3-yaml"
else
  fail "python3 missing"
fi
for t in git unzip rsync ssh curl; do
  if have "$t"; then pass "$t"; else fail "$t missing: sudo apt install ${t/ssh/openssh-client}"; fi
done
if have terraform; then
  tv=$(terraform -version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -1)
  if version_ge "${tv:-0}" 1.6; then pass "terraform $tv"; else fail "terraform ${tv:-?} (need 1.6 or later)"; fi
else
  fail "terraform missing: bash install-tools.sh"
fi
if have ansible; then
  av=$(ansible --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1)
  if version_ge "${av:-0}" 2.14; then pass "ansible-core $av"; else fail "ansible-core ${av:-?} (need 2.14 or later)"; fi
  if ansible-galaxy collection list ansible.posix 2>/dev/null | grep -q '^ansible.posix'; then
    pass "ansible.posix collection"
  else
    fail "ansible.posix collection missing: ansible-galaxy collection install ansible.posix"
  fi
else
  fail "ansible missing: bash install-tools.sh"
fi
if have claude || [[ -x "$HOME/.local/bin/claude" ]]; then
  pass "claude $( (claude --version 2>/dev/null || "$HOME/.local/bin/claude" --version 2>/dev/null) | head -1)"
else
  fail "Claude Code missing: curl -fsSL https://claude.ai/install.sh | bash"
fi

echo "== access"
if [[ -n "$(git config --global user.name 2>/dev/null)" && -n "$(git config --global user.email 2>/dev/null)" ]]; then
  pass "git identity set"
else
  fail "git identity missing: git config --global user.name \"Your Name\" && git config --global user.email you@example.org"
fi
key=""
for k in "$HOME/.ssh/id_ed25519" "$HOME/.ssh/id_rsa"; do [[ -f "$k" ]] && { key=$k; break; }; done
if [[ -n "$key" ]]; then
  perm=$(stat -c '%a' "$key")
  if [[ "$perm" == "600" || "$perm" == "400" ]]; then pass "ssh key $key"; else fail "ssh key $key has mode $perm: chmod 600 $key"; fi
else
  warn "no ~/.ssh/id_ed25519 or id_rsa: create one and register it at DigitalOcean (setup guide, SSH key step)"
fi
if [[ -n "${TF_VAR_do_token:-}" ]]; then pass "TF_VAR_do_token is set (not shown)"; else warn "TF_VAR_do_token not set in this shell (needed for terraform plan; see the setup guide's last step)"; fi

top=$(git rev-parse --show-toplevel 2>/dev/null || true)
if [[ -n "$top" ]]; then
  echo "== repository $top"
  case "$top" in
    /mnt/*|/in/*|/out/*) fail "repository is on the Windows file system ($top): move it under your Linux home, e.g. ~/sigphi-experiment" ;;
    *) pass "repository on the Linux file system" ;;
  esac
  if grep -qE '^\*[[:space:]].*eol=lf' "$top/.gitattributes" 2>/dev/null; then pass ".gitattributes (eol=lf)"; else fail ".gitattributes without '* text=auto eol=lf'"; fi
  if [[ -d "$top/killtest" ]]; then pass "killtest/ present"; else warn "killtest/ not in the repository yet (make-repo.sh adds it)"; fi
  if [[ -f "$top/.claude/settings.json" ]]; then
    missing=$(python3 - "$top/.claude/settings.json" <<'EOF'
import json, sys
need = ["Bash(terraform apply *)", "Bash(terraform destroy *)", "Bash(terraform -chdir=* apply*)",
        "Bash(terraform -chdir=* destroy*)", "Bash(ansible-playbook *)", "Bash(doctl compute droplet *)",
        "Bash(doctl compute droplet-action *)"]
deny = json.load(open(sys.argv[1])).get("permissions", {}).get("deny", [])
norm = {d.replace(":*)", " *)") for d in deny}
print(" ".join(n for n in need if n not in norm))
EOF
)
    if [[ -z "$missing" ]]; then pass "deny rules for apply, destroy, ansible-playbook and doctl"; else fail "deny rules missing in .claude/settings.json: $missing"; fi
  else
    fail ".claude/settings.json missing"
  fi
  # tracked and untracked (not ignored) files, so killtest/ is covered before the day-0 commit too
  crlf=$(cd "$top" && git ls-files -z -co --exclude-standard | xargs -0 -r grep -lI $'\r' 2>/dev/null | head -5 | tr '\n' ' ')
  if [[ -z "$crlf" ]]; then
    pass "no CRLF line endings in the repository's files"
  else
    fail "CRLF line endings in: $crlf(fix each with: sed -i 's/\r\$//' <file>)"
  fi
fi

echo
if [[ $fails -eq 0 ]]; then echo "All required checks passed."; else echo "$fails check(s) failed."; fi
exit $(( fails > 0 ))
