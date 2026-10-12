#!/usr/bin/env bash
# backup.sh - copy what cannot be recreated to a folder outside the machine (or container volume) you work in:
#   - a git bundle of the repository: every commit and tag, including the pre-registration and the freeze
#     (the repository has no remote unless you add one);
#   - the Terraform state: it is how the droplets are found and destroyed. Losing it while they run means deleting
#     them by hand in the DigitalOcean control panel.
# Run it after the day-0 tag, after the day-1 apply, after the freeze, after the report, and before the teardown.
#
#   bash backup.sh [target folder]
# Target: the argument, else $KT_BACKUP_DIR, else /out (the Docker container's backup folder on Windows), else
# ~/kt-backup. Restore the repository with:  git clone <file>.bundle sigphi-experiment
set -euo pipefail
die() { echo "ERROR: $*" >&2; exit 1; }

top=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel 2>/dev/null) \
  || die "not inside the repository (run make-repo.sh first)"
dest=${1:-${KT_BACKUP_DIR:-}}
if [[ -z "$dest" ]]; then
  if [[ -d /out && -w /out ]]; then dest=/out; else dest=$HOME/kt-backup; fi
fi
mkdir -p "$dest"
ts=$(date -u +%Y%m%dT%H%M%SZ)

git -C "$top" rev-parse --verify -q HEAD >/dev/null || die "the repository has no commit yet"
bundle="$dest/sigphi-experiment-$ts.bundle"
git -C "$top" bundle create "$bundle" --all 2>/dev/null
git -C "$top" bundle verify "$bundle" >/dev/null 2>&1 || die "the bundle $bundle did not verify"
echo "repository: $bundle ($(git -C "$top" rev-list --all --count) commits; tags: $(git -C "$top" tag | tr '\n' ' '))"
if [[ -n "$(git -C "$top" status --porcelain --untracked-files=no)" ]]; then
  echo "NOTE: uncommitted changes to tracked files are not in the bundle; commit first if they matter."
fi

state="$top/killtest/infra/terraform-killtest/terraform.tfstate"
if [[ -f "$state" ]]; then
  cp "$state" "$dest/terraform.tfstate.$ts"
  echo "terraform state: $dest/terraform.tfstate.$ts"
else
  echo "terraform state: none yet (before the day-1 apply)"
fi
# confirmatory test (amendment A10): its own profile and state
cstate="$top/killtest/infra/terraform-confirm/terraform.tfstate"
if [[ -f "$cstate" ]]; then
  cp "$cstate" "$dest/terraform-confirm.tfstate.$ts"
  echo "terraform state (confirm): $dest/terraform-confirm.tfstate.$ts"
else
  echo "terraform state (confirm): none yet"
fi
echo "Backed up to $dest. It holds no token; the Terraform state lists droplet addresses."
