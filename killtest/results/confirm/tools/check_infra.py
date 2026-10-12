"""WP8 (IMPLEMENT_A10.md): offline checks of the confirmatory profile's Ansible and Terraform templates. Nothing is
provisioned, nothing connects to a host, and ansible-playbook is not run (CLAUDE_CONFIRM.md section 2). It uses
Ansible's own templating library (the system python3's ansible-core), so filters behave as in a real run.

  A1  check-vars.yml's assertions, evaluated per host on inventory.sample.ini with vars/killtest.yml (kill test) and on
      inventory.sample-confirm.ini with vars/confirm.yml (A10): all true; crossed (each inventory with the other's
      vars): the inventory assertion fails
  A2  the wrappers on c0 and w1 render byte-identical to the committed kill-test roles with the kill test's variables,
      and export KT_CONFIG=config/confirm.yaml with A10's
  A3  fault.env.j2 renders byte-identical to the committed template with the kill test's variables; with A10's it adds
      KT_FAULT_MAX_S and KT_FIO_LOG_DIR
  A4  vars/confirm.yml agrees with config/confirm.yaml (dead-man timer, results directory, KT_CONFIG path, loop file)
  T1  terraform-confirm's inventory.tftpl, rendered by `terraform console` on the sample inventory's addresses, equals
      inventory.sample-confirm.ini (header comments aside); ssh_config.tftpl names every host

Run from killtest/ with the system python3:  python3 results/confirm/tools/check_infra.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml
from ansible.inventory.manager import InventoryManager
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar
from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[3]                 # killtest/
ANS = ROOT / "infra" / "ansible"
CAMPAIGN_VARS = ROOT.parent / "infra" / "ansible" / "group_vars" / "all.yml"
RES = {}


def record(name, ok, **kw):
    RES[name] = {"pass": bool(ok), **kw}
    print(f"{name}: {'PASS' if ok else 'FAIL'} {json.dumps(kw, default=str)[:600]}", flush=True)


def load_yaml(p):
    return yaml.safe_load(Path(p).read_text(encoding="utf-8"))


def host_vars(inv_path, vars_file):
    loader = DataLoader()
    inv = InventoryManager(loader=loader, sources=[str(inv_path)])
    groups = {g: [h.name for h in grp.get_hosts()] for g, grp in inv.groups.items()}
    common = {}
    for f in (CAMPAIGN_VARS, vars_file):
        common.update(load_yaml(f) or {})
    out = {}
    for h in inv.get_hosts():
        v = dict(h.get_vars())
        for g in h.get_groups():
            v = {**g.get_vars(), **v}
        v.update(common)
        v["groups"] = groups
        v["inventory_hostname"] = h.name
        out[h.name] = v
    return loader, out, groups


def eval_assert(loader, variables, expr):
    t = Templar(loader=loader, variables=variables)
    return t.template("{{ " + expr + " }}")


def check_vars(inv, vars_file, extra=None):
    """Every assertion of check-vars.yml for every host (honouring when/loop/run_once); returns failures."""
    play = load_yaml(ANS / "check-vars.yml")[0]
    loader, hv, groups = host_vars(inv, vars_file)
    fails = []
    for task in play["tasks"]:
        that = task["ansible.builtin.assert"]["that"]
        hosts = list(hv)[:1] if task.get("run_once") else list(hv)
        for h in hosts:
            v = dict(hv[h], **(extra or {}))
            if task.get("when") and not eval_assert(loader, v, task["when"]):
                continue
            items = [None]
            if task.get("loop"):
                items = Templar(loader=loader, variables=v).template(task["loop"])
            for it in items:
                vv = dict(v, item=it) if it is not None else v
                for e in that:
                    try:
                        ok = eval_assert(loader, vv, e)
                    except Exception as ex:  # noqa: BLE001
                        ok = f"error: {ex}"
                    if ok is not True:
                        fails.append({"task": task["name"], "host": h, "expr": e.strip(), "got": str(ok)[:200]})
    return fails


def git_show(rel):
    return subprocess.run(["git", "show", f"HEAD:killtest/{rel}"], capture_output=True, text=True,
                          cwd=ROOT, check=True).stdout


def wrapper_contents(text):
    tasks = yaml.safe_load(text)
    return [(t["name"], t["ansible.builtin.copy"]["content"], t.get("loop")) for t in tasks
            if isinstance(t.get("ansible.builtin.copy"), dict) and "content" in t["ansible.builtin.copy"]
            and "#!/bin/sh" in t["ansible.builtin.copy"]["content"]]


def render(content, variables):
    return Templar(loader=DataLoader(), variables=variables).template(content)


def main():
    kt_vars, cf_vars = ANS / "vars" / "killtest.yml", ANS / "vars" / "confirm.yml"
    kt_inv, cf_inv = ANS / "inventory.sample.ini", ANS / "inventory.sample-confirm.ini"

    # A1
    f_kt, f_cf = check_vars(kt_inv, kt_vars), check_vars(cf_inv, cf_vars)
    cross1 = check_vars(cf_inv, kt_vars)
    cross2 = check_vars(kt_inv, cf_vars)
    record("A1", not f_kt and not f_cf and cross1 and cross2, killtest_failures=f_kt, confirm_failures=f_cf,
           crossed_failures=[len(cross1), len(cross2)],
           crossed_first=[(cross1 or [{}])[0].get("task"), (cross2 or [{}])[0].get("task")])

    # A2
    a2 = []
    for role in ("kt_controller", "kt_loadgen"):
        rel = f"infra/ansible/roles/{role}/tasks/main.yml"
        new = wrapper_contents((ROOT / rel).read_text(encoding="utf-8"))
        old = wrapper_contents(git_show(rel))
        assert len(new) == len(old)
        defaults = load_yaml(ROOT / f"infra/ansible/roles/{role}/defaults/main.yml")
        cf = load_yaml(cf_vars)
        for (name, c_new, loop), (_, c_old, _) in zip(new, old):
            for item in (loop or ["x"]):
                kv = {"item": item, "kt_wrapper_env": defaults["kt_wrapper_env"]}
                same = render(c_new, kv) == render(c_old, {"item": item})
                conf = render(c_new, dict(kv, kt_wrapper_env=cf["kt_wrapper_env"]))
                a2.append({"role": role, "task": name, "item": item, "killtest_identical": same,
                           "confirm_exports": conf.startswith("#!/bin/sh\nexport KT_CONFIG=/opt/sigphi/killtest/"
                                                              "config/confirm.yaml; exec ")})
    record("A2", all(x["killtest_identical"] and x["confirm_exports"] for x in a2), wrappers=len(a2),
           failing=[x for x in a2 if not (x["killtest_identical"] and x["confirm_exports"])])

    # A3 (the template lookup renders with trim_blocks)
    env = Environment(trim_blocks=True, keep_trailing_newline=True)
    rel = "infra/ansible/roles/kt_node/templates/fault.env.j2"
    base = {"kt_iface": "eth1", "kt_data_dir": "/var/lib/cassandra/data", "kt_dm_name": "",
            "kt_fio_file": "/var/lib/sigphi-kt/kt-fio.dat"}
    new_t = env.from_string((ROOT / rel).read_text(encoding="utf-8"))
    old_t = env.from_string(git_show(rel))
    cf = load_yaml(cf_vars)
    conf = new_t.render(**base, kt_fault_max_s=cf["kt_fault_max_s"], kt_fio_log_dir=cf["kt_fio_log_dir"])
    record("A3", new_t.render(**base) == old_t.render(**base) and f"KT_FAULT_MAX_S={cf['kt_fault_max_s']}\n" in conf
           and f"KT_FIO_LOG_DIR={cf['kt_fio_log_dir']}\n" in conf, confirm_lines=conf.splitlines()[-4:])

    # A4
    sys.path.insert(0, str(ROOT))
    from ktlib import config as KC
    c = KC.load(ROOT / "config" / "confirm.yaml")
    checks = {"dead_man": cf["kt_fault_max_s"] == c["faults"]["dead_man_s"],
              "results": cf["kt_results_dir"] == c["paths"]["results"],
              "kt_config": f"export KT_CONFIG={c['paths']['base']}/config/confirm.yaml; " == cf["kt_wrapper_env"],
              "loop_25G": cf["cassandra_backing_size"] == "25G",
              "arms": cf["kt_expected_arms"] == {a: len(s["nodes"]) for a, s in c["arms"].items()},
              "loadgens": cf["kt_expected_loadgens"] == len({s["loadgen"] for s in c["arms"].values()}),
              "swap_off": cf["kt_swap_off"] is True}
    record("A4", all(checks.values()), **checks)

    # T1
    tf = ROOT / "infra" / "terraform-confirm"
    inv_lines = [l for l in kt_lines(cf_inv)]
    nodes = {}
    for l in inv_lines:
        p = l.split()
        if len(p) >= 3 and p[1].startswith("ansible_host="):
            role = "controller" if p[0] == "c0" else ("loadgen" if p[0] == "w1" else "cassandra")
            nodes[p[0]] = {"public": p[1].split("=")[1], "private": p[2].split("=")[1], "role": role,
                           "arm": "" if role == "controller" else "dedicated"}
    hcl_nodes = "{" + ", ".join(f'"{k}" = {{public = "{v["public"]}", private = "{v["private"]}", role = "{v["role"]}", '
                                f'arm = "{v["arm"]}"}}' for k, v in nodes.items()) + "}"
    expr = (f'templatefile("inventory.tftpl", {{nodes = {hcl_nodes}, cassandra_nodes = ["d01", "d02", "d03", "d04", '
            f'"d05", "d06"], ssh_user = "root", ansible_user = "root", vpc_cidr = "10.131.0.0/20"}})')
    r = subprocess.run(["terraform", f"-chdir={tf}", "console", "-var-file=confirm.tfvars.example"], input=expr + "\n",
                       capture_output=True, text=True, timeout=120,
                       env=dict(os.environ, TF_VAR_do_token="placeholder-no-api-calls"))
    out = r.stdout
    body = out[out.index("<<EOT") + 5: out.rindex("EOT")].strip("\n") if "<<EOT" in out else out
    rendered = [l for l in body.splitlines() if l.strip() and not l.startswith("#")]
    sample = [l for l in inv_lines if l.strip()]
    expr2 = 'templatefile("ssh_config.tftpl", {hosts = {"c0" = "203.0.113.10", "d01" = "203.0.113.1"}, user = "root"})'
    r2 = subprocess.run(["terraform", f"-chdir={tf}", "console", "-var-file=confirm.tfvars.example"], input=expr2 + "\n",
                        capture_output=True, text=True, timeout=120,
                        env=dict(os.environ, TF_VAR_do_token="placeholder-no-api-calls"))
    record("T1", r.returncode == 0 and rendered == sample and "Host d01" in r2.stdout
           and "known_hosts_sigphi_confirm" in r2.stdout, rc=r.returncode, rendered_lines=len(rendered),
           differ=[(a, b) for a, b in zip(rendered, sample) if a != b][:5], stderr=r.stderr[-300:])
    out_p = ROOT / "results" / "confirm" / "repro" / "wp8-infra-check.json"
    out_p.write_text(json.dumps(RES, indent=1, default=str), encoding="utf-8")
    ok = all(x["pass"] for x in RES.values())
    print(f"ALL {'PASS' if ok else 'FAIL'}: {out_p}")
    return 0 if ok else 1


def kt_lines(p):
    return [l.rstrip("\n") for l in Path(p).read_text(encoding="utf-8").splitlines() if not l.startswith("#")]


if __name__ == "__main__":
    sys.exit(main())
