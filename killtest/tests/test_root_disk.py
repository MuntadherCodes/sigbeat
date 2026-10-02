"""A8: the disk guards watch the root disk that holds the data device's loop file, not only the data file system."""
import importlib.machinery
import importlib.util
from pathlib import Path

import kt_collector as kc
from ktlib import collector_client as CC
from ktlib import config as KC

ROOT = Path(__file__).resolve().parents[1]
MiB, GiB = 2 ** 20, 2 ** 30


def _load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


def test_collector_reports_the_data_fs_and_the_root_disk(tmp_path):
    img = tmp_path / "rootfs" / "cassandra-backing.img"
    img.parent.mkdir()
    with open(img, "wb") as f:                  # sparse, like the campaign's: 64 MiB apparent, 1 MiB written
        f.truncate(64 * MiB)
        f.write(b"x" * MiB)
    S = tmp_path / "sys"
    (S / "block" / "loop0" / "loop").mkdir(parents=True)
    (S / "block" / "loop0" / "loop" / "backing_file").write_text(f"{img}\n")
    data = tmp_path / "data"
    (data / "keyspace1" / "standard1-1").mkdir(parents=True)
    (data / "keyspace1" / "standard1-1" / "nb-1-big-Data.db").write_bytes(b"y" * 4096)
    col = kc.Collector(dict(kc.DEFAULTS, sys_root=str(S), data_dir=str(data), http=False))
    col.devs = {"data": "dm-0", "slaves": ["loop0"], "disks": ["vda"]}
    d = col.disk_usage()
    assert d["total_bytes"] > 0 and 0 <= d["used_frac"] <= 1 and d["data_bytes"] == 4096   # the data file system
    r = d["root"]
    assert r["loop_file"] == str(img) and r["path"] == str(img.parent)
    assert r["total_bytes"] > 0 and 0 <= r["used_frac"] <= 1
    assert r["loop_file_bytes"] == 64 * MiB and r["loop_alloc_bytes"] < r["loop_file_bytes"]
    col.devs = {"data": "vdb", "slaves": [], "disks": ["vdb"]}      # no loop file: the root disk is /
    r = col.disk_usage()["root"]
    assert r["path"] == "/" and r["loop_file"] is None and "loop_file_bytes" not in r


def test_disk_pressure_takes_the_stricter_file_system():
    d = {"used_frac": 0.30, "free_bytes": 14e9, "root": {"used_frac": 0.95, "free_bytes": 1e9}}
    assert CC.disk_pressure(d) == {"used_frac": 0.95, "used_fs": "root", "free_bytes": 1e9, "free_fs": "root"}
    d = {"used_frac": 0.60, "free_bytes": 8e9, "root": {"used_frac": 0.40, "free_bytes": 30e9}}
    assert CC.disk_pressure(d) == {"used_frac": 0.60, "used_fs": "data", "free_bytes": 8e9, "free_fs": "data"}
    p = CC.disk_pressure({"used_frac": 0.45, "free_bytes": 11e9, "root": {"used_frac": 0.50, "free_bytes": 40e9}})
    assert (p["used_fs"], p["free_fs"]) == ("root", "data")            # never weaker than the data file system alone
    assert CC.disk_pressure({"used_frac": 0.5, "free_bytes": 5e9}) == {     # a record from before A8
        "used_frac": 0.5, "used_fs": "data", "free_bytes": 5e9, "free_fs": "data"}


def test_stop_rule_fires_on_a_full_root_disk(monkeypatch):
    runner = _load("kt_runner_under_test", ROOT / "bin" / "kt-runner")
    cfg = KC.load()
    hosts = {n: n for n in cfg["arms"]["dedicated"]["nodes"]}
    disk = {"used_frac": 0.30, "free_bytes": 14e9, "largest_sstable_bytes": 0.3e9,
            "root": {"used_frac": 0.93, "free_bytes": 3e9}}
    monkeypatch.setattr(runner.CC, "status", lambda host, port, timeout=5: {"disk": disk})
    ok, notes = runner.disk_guard(cfg, "dedicated", hosts)
    assert not ok and notes == [{"node": "d01", "used_frac": 0.93, "fs": "root"}]
    disk["root"]["used_frac"] = 0.50
    assert runner.disk_guard(cfg, "dedicated", hosts) == (True, [])
    disk["root"]["free_bytes"] = 0.4e9                              # below 1.5 x the largest SSTable, on the root disk
    ok, notes = runner.disk_guard(cfg, "dedicated", hosts)
    assert not ok and notes[0]["fs"] == "root" and notes[0]["free_bytes"] == 0.4e9


def test_day1_root_budget_counts_the_loop_file_in_full():
    def rec(disk_gb):           # OS, swap, logs and raw data 6 GB, plus the loop file with 2 GiB of its 20 GiB written
        total = disk_gb * 1e9
        return {"root": {"total_bytes": total, "used_frac": (6e9 + 2 * GiB) / total,
                         "loop_file_bytes": 20 * GiB, "loop_alloc_bytes": 2 * GiB}}
    lim = KC.load()["guards"]["disk_budget_max_frac"]
    assert CC.root_budget(rec(25)) > 1.0                # c-2: the full loop file does not fit at all
    assert CC.root_budget(rec(50)) < lim                # c2-2vcpu-4gb (A8)
    assert CC.root_budget(rec(80)) < lim                # s-2vcpu-4gb
    assert CC.root_budget({"used_frac": 0.2}) is None   # no root-disk record
    d = {"total_bytes": 20 * GiB, "used_frac": (GiB + 2.75e9) / (20 * GiB), "data_bytes": 2.75e9}
    assert abs(CC.data_budget(d) - (GiB + 5 * 2.75e9) / (20 * GiB)) < 1e-12     # the data budget is unchanged
