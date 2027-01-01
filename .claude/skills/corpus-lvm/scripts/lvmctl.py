#!/usr/bin/env python3
"""Activate and deactivate the volume groups on the build VM's disks for a view or a read run (phase2.py open_commands,
close_commands), one LV failing not stopping the others; phase2.py's read_case gives each case its own word afterwards.

    lvmctl.py open [--ro]    activate every LV. --ro: an LV whose segments allow a read-only device (linear, striped, mirror, raid,
                             zero, error and old snapshots) is read-only; thin, cache, writecache, vdo and integrity are not: their
                             targets refuse a read-only table or write their metadata when they start
                             An origin that a thin snapshot waits to merge into is read first as it is on the disks, by its own device ID:
                             activation finishes the merge. UNMERGED then holds {"/VG/LV": {"size", "sha256"}} for the view
              --only NAME: the LVs and groups named NAME, or NAME with a suffix after `.` or `_`; all when there is none
              --reader: as a host with a system id of its own (reader_host)
    lvmctl.py close          deactivate everything, and remove what a failed activation left

Exit 0 also when an LV or a group does not come up; 2 when lvm2 does not run. Runs in the VM (LVM_SYSTEM_DIR, PATH set by vmjob)."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

UNMERGED = Path("/run/lvm-unmerged.json")
READER = Path("/run/lvm-reader")
READ_ONLY = ("linear", "striped", "mirror", "zero", "error", "snapshot")


def run(*argv):
    return subprocess.run([*argv], capture_output=True, text=True, errors="replace")


def lvs(fields="vg_name,lv_name,segtype"):
    r = run("lvs", "-a", "--reportformat", "json", "--units", "s", "--nosuffix", "-o", fields)
    try:
        return [x for rep in json.loads(r.stdout)["report"] for x in rep.get("lv", [])]
    except (ValueError, KeyError):
        return []


def unmerged():
    """The content of each origin with a thin snapshot waiting to merge, before activation gives it the snapshot's. `lvs -o thin_id` names
    the snapshot's device for the origin already, so the origin's comes from the text."""
    rows, out = lvs("vg_name,lv_name,segtype,lv_merging,origin,pool_lv,lv_size"), {}
    at = {(x["vg_name"], x["lv_name"].strip("[]")): x for x in rows}
    for x in rows:
        if x["segtype"] != "thin" or not x["lv_merging"] or not x["origin"]:
            continue
        sys.path.insert(0, str(next(p for p in Path(__file__).resolve().parents if (p / "tools").is_dir()) / "tools" / "corpus" / "common"))
        import lvmdisk
        vg, name = x["vg_name"], x["origin"].strip("[]")
        pvs = run("vgs", "--noheadings", "-o", "pv_name", vg).stdout.split()
        device = lvmdisk.Stack([lvmdisk.Disk(p) for p in pvs]).vgs[vg].lvs[name].segments[0].val("device_id")
        origin = at[(vg, name)]
        pool = origin["pool_lv"].strip("[]")
        layer = f"/dev/mapper/{vg.replace('-', '--')}-{pool.replace('-', '--')}-tpool"
        try:
            for argv in (["lvchange", "-qq", "-a", "y", f"{vg}/{pool}"],
                         ["dmsetup", "create", "corpus-unmerged", "--readonly", "--table", f"0 {origin['lv_size']} thin {layer} {device}"]):
                r = run(*argv)
                if r.returncode:
                    raise SystemExit(f"lvmctl: {' '.join(argv)}: {r.stderr}")
            h, size = hashlib.sha256(), 0
            with open("/dev/mapper/corpus-unmerged", "rb") as f:
                while b := f.read(1 << 20):
                    h.update(b)
                    size += len(b)
            out[f"/{vg}/{name}"] = {"size": size, "sha256": h.hexdigest()}
        finally:
            run("dmsetup", "remove", "--retry", "corpus-unmerged")
            run("lvchange", "-qq", "-a", "n", f"{vg}/{pool}")
    UNMERGED.write_text(json.dumps(out), encoding="utf-8")


def reader_host():
    """The commands after this run on a host that has a system id: without one lvm2 opens no group that carries an id, not even an id of
    extra_system_ids (lib/metadata/metadata.c:3889). The build's own host has none, so no group gets one by itself."""
    here = Path(os.environ["LVM_SYSTEM_DIR"])
    READER.mkdir(exist_ok=True)
    if here != READER:
        for f in here.glob("lvm*.conf"):
            text = f.read_text(encoding="utf-8")
            (READER / f.name).write_text(text.replace("global {", 'global {\n\tsystem_id_source="uname"', 1), encoding="utf-8")
        os.environ["LVM_SYSTEM_DIR"] = str(READER)


def groups_of_disks():
    """A row per group: a name that two groups have stands twice, and no command takes it."""
    return [{"vg_name": x.strip()} for x in run("vgs", "--noheadings", "-o", "vg_name").stdout.splitlines() if x.strip()]


def foreign(groups, limit):
    """Activates the groups with a system id (None: all), each as the host of that id: extra_system_ids lets lvm2 list such a group and make
    LVs in it, but vgchange activates only the host's own (tools/vgchange.c:217)."""
    if "--reader" not in sys.argv:
        return
    for line in run("vgs", "--noheadings", "--separator", "|", "-o", "vg_name,vg_systemid").stdout.splitlines():
        vg, _, sid = line.strip().partition("|")
        if sid and (groups is None or any(x.split("/")[0] == vg for x in groups)):
            r = run("vgchange", "-qq", "-a", "y", "-K", "--config", f'global{{system_id_source="lvmlocal"}} local{{system_id="{sid}"}} {limit}', vg)
            sys.stderr.write(r.stderr)


def main():
    if "--reader" in sys.argv or sys.argv[1:2] == ["close"]:
        reader_host()
    if sys.argv[1:2] == ["open"]:
        argv = ["vgchange", "-qq", "-a", "y", "-K", "--poll", "n"]      # the poll daemon finishes a pvmove or a merge while the view is made
        limit = ""
        if "--ro" in sys.argv:
            unmerged()
            types = {}
            for x in lvs():
                types.setdefault((x["vg_name"], x["lv_name"].strip("[]")), set()).add(x["segtype"])
            ro = [f"{vg}/{lv}" for (vg, lv), t in types.items() if all(s in READ_ONLY or s.startswith("raid") for s in t)]
            if ro:
                limit = "activation{read_only_volume_list=[" + ",".join(f'"{x}"' for x in ro) + "]}"
                argv += ["--config", limit]
        if "--only" in sys.argv:
            name = sys.argv[sys.argv.index("--only") + 1]
            mine = lambda x: x == name or x.startswith((name + ".", name + "_"))  # noqa: E731
            every = {(x["vg_name"], x["lv_name"]) for x in lvs()}
            twice = [x["vg_name"] for x in groups_of_disks()]
            own = [] if any(mine(vg) and twice.count(vg) > 1 for vg in twice) else sorted({vg for vg, _ in every if mine(vg)} | {f"{vg}/{lv}" for vg, lv in every if not mine(vg) and mine(lv)})   # no [hidden] one
            if own:
                foreign(own, limit)
                partial = [x.strip() for x, _, tags in (y.partition("|") for y in run("vgs", "--noheadings", "--separator", "|", "-o", "vg_name,vg_tags").stdout.splitlines())
                           if "partial_open" in tags.strip().split(",")]
                codes = [run(*(["lvchange"] + argv[1:] if "/" in x else argv), *(["--activationmode", "partial"] if x.split("/")[0] in partial else []), x)
                         for x in own]
                sys.stderr.write("".join(r.stderr for r in codes))
                return 0 if all(r.returncode in (0, 5) for r in codes) else 2
        foreign(None, limit)
        r = run(*argv)
        # A group with the tag `partial_open` is also opened the way its owner would save what is left of it (LVM-DMG-MIRROR-017)
        for line in run("vgs", "--noheadings", "--separator", "|", "-o", "vg_name,vg_tags").stdout.splitlines():
            vg, _, tags = line.strip().partition("|")
            if "partial_open" in tags.split(","):
                sys.stderr.write(run(*argv, "--activationmode", "partial", vg).stderr)
    else:
        r = run("vgchange", "-qq", "-a", "n")
        for _ in range(8):   # device-mapper devices left by a failed activation, top ones first
            names = [x.split()[0] for x in run("dmsetup", "ls").stdout.splitlines() if x and not x.startswith("No devices")]
            if not names or not [n for n in names if run("dmsetup", "remove", n).returncode == 0]:
                break
    sys.stderr.write(r.stderr)
    return 0 if r.returncode in (0, 5) else 2


if __name__ == "__main__":
    sys.exit(main())
