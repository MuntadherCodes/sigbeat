#!/usr/bin/env bash
# make-repo.sh - build the working repository from the campaign's DigitalOcean zip and add the kill-test package.
#
#   bash make-repo.sh "<path to the campaign zip>" [target folder]
#   e.g. bash make-repo.sh "/mnt/d/Sig-Phi Project/DO/latest/sigphi-experiment (1).zip"
#
# Target folder: default ~/sigphi-experiment, on the Linux file system (never /mnt/c or /mnt/d in WSL, nor the
# /in or /out folders of the Docker container, which are Windows folders). It must not exist.
# What it does, in order (nothing outside the target folder is changed, nothing goes on the network):
#   1. unzips the campaign and finds its root (the folder with CLAUDE.md and infra/terraform-digitalocean);
#   2. writes .gitattributes (* text=auto eol=lf) BEFORE the first commit, so every file is stored and checked out
#      with LF line endings;
#   3. keeps likely secrets and local state out of git (tfvars, tfstate, .env, keys) via .git/info/exclude;
#   4. git init, and commits the campaign as it is: "campaign baseline";
#   5. copies this kill-test package to <target>/killtest (without venvs, caches, results or Terraform state);
#   6. wires it in, without committing: the 7 /kt-* commands into .claude/commands/, one line in CLAUDE.md, and the
#      deny rules (terraform apply/destroy, ansible-playbook, doctl compute droplet) in .claude/settings.json.
# The wiring stays uncommitted on purpose: your local Claude shows it to you and it goes into the day-0 commit.
set -euo pipefail
die() { echo "ERROR: $*" >&2; exit 1; }
say() { printf '\n== %s\n' "$*"; }

ZIP=${1:-}
[[ -n "$ZIP" ]] || die "usage: bash make-repo.sh \"<campaign zip>\" [target folder]"
DEST=${2:-$HOME/sigphi-experiment}
KT_SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)        # this killtest/ folder

[[ -f "$ZIP" ]] || die "no such file: $ZIP"
[[ -f "$KT_SRC/CLAUDE_KILLTEST.md" && -d "$KT_SRC/ktlib" ]] || die "$KT_SRC does not look like the killtest/ package"
[[ ! -e "$DEST" ]] || die "$DEST already exists. Move it away (or pass another target folder); nothing was changed."
case "$(realpath -m "$DEST")" in
  /mnt/*|/in/*|/out/*) die "put the repository on the Linux file system (e.g. ~/sigphi-experiment), not under /mnt, /in or /out" ;;
esac
for t in git unzip rsync python3; do command -v "$t" >/dev/null || die "$t is missing: run install-tools.sh first"; done
[[ -n "$(git config user.name || true)" && -n "$(git config user.email || true)" ]] || die \
  "git needs your name and e-mail first:  git config --global user.name \"Your Name\" && git config --global user.email you@example.org"

say "1/6 unzip the campaign"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
unzip -q "$ZIP" -d "$tmp"
root=""
while IFS= read -r -d '' f; do
  d=$(dirname "$f")
  if [[ -d "$d/infra/terraform-digitalocean" ]]; then root=$d; break; fi
done < <(find "$tmp" -maxdepth 4 -name CLAUDE.md -type f -print0)
[[ -n "$root" ]] || die "no folder with CLAUDE.md and infra/terraform-digitalocean in $ZIP. Is this the DigitalOcean version of the campaign?"
[[ ! -e "$root/killtest" ]] || die "the campaign zip already contains killtest/; use a clean campaign zip"
[[ ! -e "$root/.git" ]] || die "the campaign zip already contains a .git folder; this script expects plain files"
mkdir -p "$(dirname "$DEST")"
mv "$root" "$DEST"
cd "$DEST"
echo "campaign root: $(find . -maxdepth 1 -mindepth 1 | wc -l) entries -> $DEST"

say "2/6 line endings"
crlf_before=$(grep -rlI $'\r' . 2>/dev/null | wc -l || true)
if [[ -f .gitattributes ]] && grep -qE '^\*[[:space:]].*eol=lf' .gitattributes; then
  echo ".gitattributes already has an eol=lf rule"
else
  { echo "# kill test (make-repo.sh): LF on every checkout; the droplets run these files and the freeze hashes them"
    echo "* text=auto eol=lf"
    [[ -f .gitattributes ]] && cat .gitattributes; true; } > .gitattributes.new
  mv .gitattributes.new .gitattributes
  echo "wrote .gitattributes (* text=auto eol=lf, first, so specific rules below it still win)"
fi
echo "files with CRLF line endings in the zip: $crlf_before"

say "3/6 git init and local exclusions"
git init -q -b main
keep_out=$( { find . -path ./.git -prune -o -type f \( -name '*.tfvars' ! -name '*.example' -o -name '*.tfstate' \
    -o -name '*.tfstate.*' -o -name '.env' -o -name '*.pem' -o -name 'id_rsa*' -o -name 'id_ed25519*' \) -print
  find . -path ./.git -prune -o -type d \( -name .terraform -o -name .venv -o -name venv -o -name __pycache__ \
    -o -name .pytest_cache \) -printf '%p/\n'; } | sed 's|^\./|/|' )
if [[ -n "$keep_out" ]]; then
  { echo "# make-repo.sh: local state and possible secrets, never committed"; echo "$keep_out"; } >> .git/info/exclude
  echo "kept out of git (listed in .git/info/exclude, still on disk):"
  echo "$keep_out" | sed 's/^/  /'
else
  echo "nothing to keep out"
fi

say "4/6 baseline commit"
git add -A
git commit -q -m "campaign baseline (DigitalOcean version, from $(basename "$ZIP"))"
if [[ "$crlf_before" -gt 0 ]]; then
  git rm -r --cached -q . && git reset -q --hard
  echo "rewrote the working files with LF line endings"
fi
echo "commit $(git rev-parse --short HEAD): $(git ls-files | wc -l) files"

say "5/6 add the kill-test package"
rsync -a --exclude .venv --exclude __pycache__ --exclude .pytest_cache --exclude '/results/' \
  --exclude '/infra/terraform-killtest/.terraform/' --exclude '*.tfstate*' --exclude '*.plan' \
  --exclude '/infra/terraform-killtest/killtest.tfvars' --exclude '/infra/ssh_config' \
  --exclude '/infra/ansible/killtest-inventory.ini' --exclude '/config/hosts.json' \
  "$KT_SRC/" "$DEST/killtest/"
chmod +x killtest/bin/* killtest/node/*.sh killtest/node/kt_collector.py killtest/tools/*.sh
echo "killtest/: $(find killtest -type f | wc -l) files"

say "6/6 wire it in (uncommitted)"
mkdir -p .claude/commands
for f in killtest/.claude/commands/kt-*.md; do
  t=.claude/commands/$(basename "$f")
  if [[ -e "$t" ]] && ! cmp -s "$f" "$t"; then
    echo "  SKIPPED $t: a different file with that name exists"
  else
    cp "$f" "$t"; echo "  $t"
  fi
done
line="Kill test: follow killtest/CLAUDE_KILLTEST.md for anything under killtest/ or on the kill-test droplets."
if grep -qF "$line" CLAUDE.md; then
  echo "  CLAUDE.md already has the kill-test line"
else
  printf '\n%s\n' "$line" >> CLAUDE.md; echo "  CLAUDE.md: + $line"
fi
python3 - .claude/settings.json <<'EOF'
import json, os, sys
p = sys.argv[1]
need = ["Bash(terraform apply *)", "Bash(terraform destroy *)", "Bash(terraform -chdir=* apply*)",
        "Bash(terraform -chdir=* destroy*)", "Bash(ansible-playbook *)", "Bash(doctl compute droplet *)",
        "Bash(doctl compute droplet-action *)"]
import re
raw = open(p).read() if os.path.exists(p) else "{}"
s = json.loads(raw)
m = re.search(r'\n( +)"', raw)
indent = len(m.group(1)) if m else 2          # keep the file's own indentation, so the diff shows only the rules
deny = s.setdefault("permissions", {}).setdefault("deny", [])
have = {d.replace(":*)", " *)") for d in deny}
added = [n for n in need if n not in have]
deny.extend(added)
if added or not os.path.exists(p):
    with open(p, "w") as f:
        json.dump(s, f, indent=indent, ensure_ascii=False)
        f.write("\n")
print("  .claude/settings.json deny: " + (", ".join(added) if added else "all rules already present"))
EOF

say "done"
git status --short | sed 's/^/  /'
cat <<EOF

The repository is $DEST (baseline committed; killtest/ and the wiring are uncommitted on purpose).
Next:
  cd $DEST && bash killtest/tools/check-env.sh
  then start Claude Code there (with the token in the environment) and paste 2_PROMPT_FOR_LOCAL_CLAUDE.md
EOF
