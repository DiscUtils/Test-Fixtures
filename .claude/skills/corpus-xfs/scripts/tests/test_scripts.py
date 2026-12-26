#!/usr/bin/env python3
"""Tests of the parts of the XFS fixture scripts that run without WSL: make-designs.py's translation of recipes and records, its watch on
changed records, and phase2.py's rule about damage behind a replayed log.
Run: python .claude/skills/corpus-xfs/scripts/tests/test_scripts.py   (stdlib only; exit 1 on a failed expectation)"""
import argparse
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = next(p for p in HERE.parents if (p / "tools" / "corpus" / "common").is_dir())
sys.path[:0] = [str(ROOT / "tools" / "corpus" / "phase2"), str(ROOT / "tools" / "corpus" / "common")]
import envlib as el  # noqa: E402

fmt = el.use("xfs")
ob = sys.modules["corpus_phase2_xfs"]
spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)
failures = 0


def check(cond, what):
    global failures
    if not cond:
        failures += 1
        print(f"FAILED: {what}")


def refused(f, *a):
    try:
        return f"no refusal: {f(*a)}"
    except md.Cannot as e:
        return str(e)


# a recipe's shell
check(md.vm_steps("mkdir d; for i in 1 2; do touch d/f$i; done; cd d; echo -n >e; echo abc >g; ln -s to l; chmod 600 $M/d/g; sync; ls -i")
      == [["mkdir", "$C/d"], ["touch", "$C/d/f1", "$C/d/f2"], ["touch", "$C/d/e"], ["$CONTENT", "write", "$C/d/g", "--size", "4"],
          ["ln", "-s", "to", "$C/d/l"], ["chmod", "600", "$C/d/g"]], "folders, a loop, cd, redirected echo, a link's target")
check(md.vm_steps("for k in $(seq 2 -1 0); do touch f$k; done") == [["touch", "$C/f2", "$C/f1", "$C/f0"]], "a loop that counts down")
check(md.vm_steps("$X/xfs_io -f -c 'pwrite 0 4k' -c fsync f") == [["xfs_io", "-f", "-c", "pwrite 0 4k", "-c", "fsync", "$C/f"]], "xfs_io")
check(md.vm_steps(":>f; for i in $(seq -w 9 10); do >d$i; done; stat -f . >/dev/null; sync; sleep 2; rm f", True)
      == [["touch", "$C/f", "$C/d09", "$C/d10"], ["sync", "-f", "$MOUNT"], ["xfs_spaceman", "-c", "prealloc -s", "$MOUNT"], ["rm", "$C/f"]],
      "before a crash a sync and a wait are steps")
v5 = {"format": ["mkfs.xfs", "-m", "crc=1,rmapbt=1", "-n", "size=4096,parent=1", "-r", "rtdev=$IMG1"], "mount": ["rtdev=/dev/vdb"]}
check(md.Work.same_volume({"mkfs": "-m crc=1 -r rtdev=$RT", "mount": "rw,rtdev=$R"}, v5) is None, "a recipe of the same volume")
for base in ({"mkfs": "-m crc=0"}, {"mkfs": "-n parent=0"}, {"mkfs": "", "mount": "rw,usrquota"}):
    check(not refused(md.Work.same_volume, base, v5).startswith("no refusal"), f"refused: a recipe on {base}")
for shell in ("head -c 5 /dev/zero >f", "seq 3 | wc", "mv d/n* e", "touch ../../x", "umount $M", "cp a b", "touch $(hostname)", "xfs_io -c 'shutdown -f' f",
              "for i in $(seq 1500); do touch f$i; done", "for i in $(seq 0 0 1); do touch f$i; done"):
    check(not refused(md.vm_steps, shell).startswith("no refusal"), f"refused: {shell}")

# a recipe's edits
ed = lambda x, more="": [{"sh": f'python3 /a/ed.py $IMG "{x}"{more}'}]  # noqa: E731
check(md.host_steps(ed("i=I('/f'); print('nx', i.get(76,4)); i.w(76,4,0x100); agi(0).w(40,4,5)"), None)
      == [["$EDIT", "set", "inode:$c/f", "--crc", "recompute", "+76:4=0x100"], ["$EDIT", "set", "agi:0", "--crc", "recompute", "+40:4=5"]],
      "an inode by a name, an AG header")
check(md.host_steps(ed("sb(0).w(8,8,1)", " stale=1"), None) == [["$EDIT", "set", "sb:0", "--crc", "stale", "+8:8=1"]], "a stale checksum")
for x in ("i=I('/f'); i.w(i.D,2,0)", "i=I('/f'); assert i.get(83,1)==2; i.w(82,1,0)", "i=I('/f'); i.w(64,8,i.get(64,8)+1)", "i.w(1,1,1)"):
    check(not refused(md.host_steps, ed(x), None).startswith("no refusal"), f"refused: {x}")
for e in ({"rec": 0, "off": 1}, {"item": "BUF"}, {"db": ["inode 130", "write core.magic 0"]}, {"sh": "dd if=x of=$IMG"}, {"new": 1}):
    check(not refused(md.host_steps, [e], None).startswith("no refusal"), f"refused: {e}")

# a record's edits
edit = {"structure": "xfs_agf of AG 1", "offset": 208, "size": 8, "value": "0x1 (ITS_NAME)"}
build = {"base": "fresh image", "checksum": "recompute", "edits": [edit]}
check(md.record_steps(build) == [["$EDIT", "set", "agf:1", "--crc", "recompute", "+208:8=0x1"]], "a record's fixed edit")
check(md.record_steps({**build, "edits": [{**edit, "size": 16, "value": "fill 0xa5 16"}]})[0][-1] == "+208:16=fill:0xa5:16", "a record's fill")
for change in ({"value": "the h_lsn of the record"}, {"value": "fill 0xa5 9"}, {"structure": "the inode of f"}, {"offset": "after the header"}):
    check(not refused(md.record_steps, {**build, "edits": [{**edit, **change}]}).startswith("no refusal"), f"refused: {change}")
check(not refused(md.record_steps, {**build, "base": "XFS-AG-001"}).startswith("no refusal"), "a record that edits another case's volume")

# the steps of a design
cfg = {"mount": ["logdev=/dev/vdb"], "devices": [{"role": "log"}]}
made = md.Work.assemble(cfg, {"A-1": {"vm": [["$CONTENT", "write", "$C/f", "--ranges", "0:4096,8192:4096"]], "host": []},
                              "A-2": {"vm": [["$CONTENT", "write", "$C/g", "--size", "9"]], "host": [["$EDIT", "set", "inode:$c/g", "+1:1=1"]]}}, True)
check([s.get("argv", s.get("crash")) for s in made] == [
    ["umount", "$MOUNT"], ["$OPS", "hold-writeback"], ["mount", "-t", "xfs", "-o", "logdev=/dev/vdb", "$DEV", "$MOUNT"],
    ["mkdir", "-p", "$MOUNT/cases/A-1", "$MOUNT/cases/A-2"],
    ["$OPS", "write-direct", "$MOUNT/cases/A-1/f", "--seed", "$SEED", "--identity", "/cases/A-1/f", "--ranges", "0:4096,8192:4096"],
    ["$CONTENT", "write", "$MOUNT/cases/A-2/g", "--seed", "$SEED", "--identity", "/cases/A-2/g", "--size", "9"],
    ["xfs_spaceman", "-c", "prealloc -s", "$MOUNT"], ["sync", "-f", "$MOUNT"], "shutdown",
    ["$EDIT", "--log", "$IMG1", "set", "inode:/cases/A-2/g", "+1:1=1"]], "the steps of a dirty design with a log device")

# the watch on records
w = md.Work(argparse.Namespace(catalog=md.CAT, recipes=None, partial=False))
cid = next(iter(w.cases))
w.store = {}
check(w.changed(cid) == ["never accepted"], "a case nobody accepted")
w.store[cid] = {"by": "hand", "vm": [["touch", "$C/f"]], "host": [], "of": w.of(cid)}
check(w.changed(cid) == [], "an accepted case")
w.cases[cid] = {**w.cases[cid], "scenario": "another"}
check(w.changed(cid) == ["scenario"], "a changed scenario")
check(w.steps(cid, "any")["vm"] == [["touch", "$C/f"]] and w.changed(cid) == ["scenario"], "steps by hand stay, and stay listed")
del w.cases[cid]
check(w.changed(cid) == ["retired"], "a retired case")

# damage behind a replayed log: every line named, and no other
with tempfile.TemporaryDirectory() as d:
    el.CATALOG, img = Path(d), Path(d) / "xfs-t-img0.dd"
    (Path(d) / "designs").mkdir()
    img.write_bytes(b"")
    copy_run, ob.subprocess.run = ob.subprocess.run, lambda *a, **k: None   # cp
    kernel, word, repair_says = [], "accepts", (0, ["Phase 1 - find and verify superblock...", "        - agno = 0"])
    el.vm_job = lambda *a, **k: {"dmesg": kernel, "volume_word": word}

    def verdict(design):
        (Path(d) / "designs" / "xfs-t.json").write_text(json.dumps(design), encoding="utf-8")
        runs = []

        def repair(mode, img=None, others=None, note=""):
            runs.append({"output": repair_says[1], "exit": repair_says[0]})
            return repair_says[0], runs[-1]
        try:
            fmt.mounted_check(el, img, [], repair, runs, "mounted")
            return ""
        except el.Fatal as e:
            return str(e)
    said = lambda refused, *lines: {"damage_after_replay": {"refused": refused, "lines": list(lines), "reason": "x"}}  # noqa: E731
    check(verdict({}) == "", "no damage, none named")
    check("named and not found" in verdict(said(False, "bad nlink")), "damage named that is not there")
    repair_says = (1, repair_says[1] + ["bad nlink of inode 128", "would have cleared it"])
    check("bad nlink" in verdict({}), "damage nobody named")
    check("would have cleared" in verdict(said(False, "bad nlink")), "a second line nobody named")
    check(verdict(said(False, "bad nlink", "would have")) == "", "all of the damage named")
    check(verdict(said(True, "bad nlink", "would have")) != "", "a refusal expected, damage found")
    check(verdict({"damage_after_replay": "it is so"}) != "", "a reason alone names nothing")
    word, kernel = "refuses", ["XFS (vda): log mount finish failed"]
    check("log mount finish failed" in verdict({}), "a refusal nobody named")
    check(verdict(said(True, "log mount finish failed")) == "", "a refusal named")
    ob.subprocess.run = copy_run

# break files
inv = {"XFS-INV-LOG-090": {"id": "XFS-INV-LOG-090", "rule": "r", "break": [{"how": "one"}, {"how": "two"}]}}
good = {"id": "XFS-INV-LOG-090-1", "base": {"mkfs": "-l size=9m -m crc=1", "size": "64m", "steps": "mkdir d; echo abc >d/f; sync", "end": "umount"},
        "edits": [{"ed": "I('/d/f').w(76,4,1)"}], "crc": "recompute", "expected": {"reader": "refuses"}}


def broken(d, **change):
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "XFS-INV-LOG-090-1.json"
        f.write_text(json.dumps({**d, **change}), encoding="utf-8")
        try:
            return md.break_design(f, inv)
        except md.Cannot as e:
            return str(e)


d = broken(good)
check(d["slug"] == "xfs-4k-inv-log-090-1" and d["purpose"].endswith("two"), "a break's name")
check(d["configuration"]["format"][:5] == ["mkfs.xfs", "--unsupported", "-l", "size=9m", "-m"] and d["configuration"]["format"][5].startswith("crc=1,uuid="), "a break's options")
check([s["argv"][:3] for s in d["steps"][:2]] == [["mkdir", "$MOUNT/d"], ["$CONTENT", "write", "$MOUNT/d/f"]] and "/d/f" in d["steps"][1]["argv"], f"a break's steps {d['steps'][:2]}")
check(json.loads(d["steps"][-1]["argv"][1]) == {"edits": good["edits"], "crc": "recompute"} and d["steps"][-1]["case"] == ["XFS-INV-LOG-090"], "a break's edit")
d = broken(good, expected={"reader": "error-on-access"})
check(json.loads(d["steps"][-1]["argv"][1])["edits"] == [{"ed": "I('/cases/XFS-INV-LOG-090/d/f').w(76,4,1)"}] and d["steps"][1]["argv"] == ["mkdir", "$MOUNT/cases/XFS-INV-LOG-090/d"], "a break in its folder")
d = broken(good, expected={"reader": "error-on-access"}, edits=[{"db": ["path /", "write core.size 1"]}])
check(d["steps"][0]["argv"] == ["mkdir", "$MOUNT/d"], "a break of the root")
d = broken(good, base={**good["base"], "end": "shutdown"})
check(d["steps"][0]["argv"][0] == "umount" and d["steps"][-2] == {"crash": "shutdown-logflush"}, "a break behind a cut")
for what, change in (("inode or block", {"edits": [{"db": ["inode 131", "write core.nlinkv2 2"]}]}), ("the edit", {"edits": [{"sh": "x"}]}), ("byte of the disk", {"edits": [{"at": 600, "size": 1, "value": 1}]}),
                     ("crc", {"crc": None}), ("its log's", {"base": {**good["base"], "mkfs": ""}}), ("fields", {"bogus": "x"}), ("its id", {"id": "x"}),
                     ("never mounted", {"base": {"mkfs": "-l size=9m", "size": "64m", "end": "none"}, "edits": [{"rec": 0, "off": 1, "size": 1, "value": 1}]}),
                     ("program", {"base": {**good["base"], "steps": "python3 x.py"}})):
    got = broken(good, **change)
    check(isinstance(got, str) and what in got, f"a break refused for {what}: {got}")

spec = importlib.util.spec_from_file_location("xfs_edit", HERE / "xfs_edit.py")
xe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(xe)
vol = type("Vol", (), {"sb": {}})()
check(xe.region({"join": [{"le": "H", "v": [1]}, {"le": "BB", "v": [2, 3], "times": 2}, {"zero": 1}]}, vol) == bytes([1, 0, 2, 3, 2, 3, 0]), "a joined log region")

el.use("xfs")
import contents  # noqa: E402
f, io = "/cases/X/a", lambda *c: contents.operations(["xfs_io", "-f", *[x for y in c for x in ("-c", y)], "$MOUNT/cases/X/a"])[1:]
check(io("falloc 0 8k", "falloc -k 0 1m", "fpunch 4096 4096", "fsync") == [("grow", f, 8192), ("zero", f, [(4096, 4096)])], "xfs_io: falloc and fpunch")
check(io("pwrite -q -S 0x41 -b 1m 1k 2") == [("byte", f, [(1024, 2)], 0x41, "the byte 0x41, repeated")], "xfs_io: pwrite")
check(io("reflink $MOUNT/b", "reflink $MOUNT/b 0 4k 4k") == [("copy", "/b", f), ("clone", "/b", f, 0, 4096, 4096)], "xfs_io: reflink")
for c in ("exchangerange $MOUNT/b", "pwrite -i /x 0 1", "falloc 0 8b", "pwrite -R 0 9"):
    try:
        check(False, f"xfs_io {c} was told: {io(c)}")
    except el.Fatal:
        pass

print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
sys.exit(1 if failures else 0)
