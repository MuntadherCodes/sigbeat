#!/usr/bin/env bash
# do-check.sh - read-only DigitalOcean account check before day 1. Uses $TF_VAR_do_token and prints no secret.
#   bash do-check.sh [kill-test VPC range, default 10.130.0.0/20]
# Checks: the account is active; the droplet limit leaves room for 9 more droplets; which droplets run now (campaign
# droplets should not); whether the kill-test VPC range overlaps an existing VPC (DigitalOcean refuses an overlap
# only at apply time, which `terraform plan` cannot show); leftovers tagged sigphi-killtest. Only GET requests.
# Billing alerts are not in the API: check for one at $80 in the control panel.
set -euo pipefail
CIDR=${1:-10.130.0.0/20}
if [[ -z "${TF_VAR_do_token:-}" ]]; then
  echo "TF_VAR_do_token is not set in this shell (1_SETUP_WSL.md, step 9)." >&2
  exit 2
fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
get() {
  curl -fsS --max-time 30 -H "Authorization: Bearer $TF_VAR_do_token" -o "$tmp/$2.json" \
    "https://api.digitalocean.com/v2/$1" || { echo "API request failed: GET /v2/$1" >&2; exit 2; }
}
get account account
get "droplets?per_page=200" droplets
get "vpcs?per_page=200" vpcs
python3 - "$tmp" "$CIDR" <<'EOF'
import ipaddress, json, os, sys

d, cidr = sys.argv[1], ipaddress.ip_network(sys.argv[2])
acc = json.load(open(os.path.join(d, "account.json")))["account"]
drops = json.load(open(os.path.join(d, "droplets.json"))).get("droplets", [])
vpcs = json.load(open(os.path.join(d, "vpcs.json"))).get("vpcs", [])
fails = 0


def out(level, msg):
    global fails
    print(f"{level:5s} {msg}")
    fails += level == "FAIL"


out("PASS" if acc.get("status") == "active" else "FAIL", f"account status: {acc.get('status')}")
limit, n = int(acc.get("droplet_limit") or 0), len(drops)
out("PASS" if limit - n >= 9 else "FAIL",
    f"droplet limit {limit}, {n} running now: room for {limit - n} (the kill test needs 9)")
if drops:
    for x in drops:
        print(f"      running: {x.get('name')} ({x.get('size_slug')}, {(x.get('region') or {}).get('slug')}, "
              f"tags {x.get('tags')})")
    kt = [x.get("name") for x in drops if "sigphi-killtest" in (x.get("tags") or [])]
    out("WARN", "droplets are running; the plan expects no campaign droplets during the kill test"
        + (f"; kill-test leftovers: {kt}" if kt else ""))
else:
    out("PASS", "no droplets running")
over = []
for v in vpcs:
    try:
        net = ipaddress.ip_network(v.get("ip_range", ""))
    except ValueError:
        continue
    print(f"      VPC {v.get('name')} ({v.get('region')}) {net}{' default' if v.get('default') else ''}")
    if net.overlaps(cidr):
        over.append(f"{v.get('name')} {net}")
out("PASS" if not over else "FAIL", f"kill-test VPC range {cidr} " + (
    "overlaps no existing VPC" if not over else
    f"overlaps {', '.join(over)}: choose another /20 as vpc_cidr in killtest.tfvars"))
print("NOTE  billing alerts are not in the API: check for one at $80 in the control panel (Billing).")
sys.exit(1 if fails else 0)
EOF
