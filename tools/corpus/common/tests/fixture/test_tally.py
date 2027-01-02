#!/usr/bin/env python3
"""Tests for the image tally (tally.py), the log replay's recipe and placeholders
(replay.py) and the checklist's derived columns (checklist.py), on text and records made here; nothing runs a dump tool or the build VM.
Run: python tools/corpus/common/tests/fixture/test_tally.py   (stdlib only; exit 1 on a failed expectation)"""
import sys
import tempfile
import types
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import casebook  # noqa: E402
import checklist  # noqa: E402
import replay  # noqa: E402
import tally  # noqa: E402

checks = 0
failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


P = ("ext4:sb.",)

# ---- rule syntax and evaluation ----------------------------------------------------------------------------------------------------
alts = tally.parse("ext4:sb.feature.inline_data & ext4:inode.type=dir & ext4:inode.flag.inline_data | ext4:extent.depth>=2")
check("parse: two alternatives", len(alts) == 2 and len(alts[0]) == 3, alts)
check("parse: op and value", alts[1][0] == (False, "ext4:extent.depth", ">=", "2"), alts[1])
check("parse: negation", tally.parse("!ext4:sb.feature.has_journal")[0][0] == (True, "ext4:sb.feature.has_journal", None, None))
check("parse: text value with spaces", tally.parse("ext4:sb.journal_backup=inode blocks")[0][0][3] == "inode blocks")
try:
    tally.parse("a && b")
    check("parse: bad atom raises", False)
except ValueError:
    check("parse: bad atom raises", True)

facts = {"volume": {"ext4:sb.feature.inline_data": True, "ext4:sb.block_size": 1024, "ext4:sb.errors_behavior": "remount_read-only"},
         "objects": [{"path": "/a", "ext4:inode.type": "dir", "ext4:extent.depth": 0},
                     {"path": "/b", "ext4:inode.type": "dir", "ext4:inode.flag.inline_data": True},
                     {"path": "/c", "ext4:inode.type": "file", "ext4:extent.depth": 2}]}


def ev(rule):
    where = tally.evaluate_all(tally.parse(rule), facts, P)
    return where[0] if isinstance(where, list) else where


check("evaluate: volume and one object", ev("ext4:sb.feature.inline_data & ext4:inode.type=dir & ext4:inode.flag.inline_data") == "/b")
check("evaluate: atoms must hold on ONE object", ev("ext4:inode.type=dir & ext4:extent.depth>=2") is None)
check("evaluate: numeric compare", ev("ext4:inode.type=file & ext4:extent.depth>=2") == "/c" and ev("ext4:extent.depth>2") is None)
check("evaluate: volume only", ev("ext4:sb.block_size=1024") == "volume" and ev("ext4:sb.block_size=0x400") == "volume")
check("evaluate: text case-blind", ev("ext4:sb.errors_behavior=Remount_Read-Only") == "volume")
check("evaluate: negated volume atom", ev("!ext4:sb.feature.has_journal & ext4:inode.type=file") == "/c")
check("evaluate: negated comparison holds where the fact is absent", ev("!ext4:inode.type=dir & !ext4:inode.device_encoding=new") == "/c")
check("evaluate: an alternative holds", ev("ext4:sb.feature.bigalloc | ext4:inode.type=file") == "/c")
check("evaluate: missing numeric fact fails", ev("ext4:sb.cluster_size>=1") is None)

rules = {"A": ("ext4:inode.type=file & ext4:extent.depth>=2", ""), "B": ("-", "not visible: x"), "C": ("ext4:sb.feature.bigalloc", ""),
         "D": ("bad && x", "")}
check("match: cases with a rule only", tally.match(facts, rules, P) == {"A": "/c"}, tally.match(facts, rules, P))
check("found_all: every object that satisfies a rule",
      tally.found_all(facts, {"X": ("ext4:inode.type=dir", ""), "V": ("ext4:sb.block_size=1024", "")}, P)
      == {"V": "volume", "X": ["/a", "/b"]})
check("preferred: the case's own subject, else under its folder, else the first",
      tally.preferred(["/x", "/cases/E-001/subject"], ["E-001"]) == "/cases/E-001/subject"
      and tally.preferred(["/x", "/cases/E-001/d"], ["E-001"]) == "/cases/E-001/d" and tally.preferred(["/x", "/y"], ["E-001"]) == "/x")
check("preferred: the folder has the name of the day it was built", tally.preferred(["/x", "/cases/OLD-001/subject"], ["E-001", "OLD-001"]) == "/cases/OLD-001/subject"
      and tally.preferred(["/x", "/cases/OLD-001/d"], ["E-001", "OLD-001"]) == "/cases/OLD-001/d")
check("held: count 1 or more", tally.held({"A": {"count": 2}, "B": {"count": 0}, "C": {}}) == {"A"})
def paths(*objects):
    try:
        return len(tally.file_facts(type("Part", (), {"facts": staticmethod(lambda d: {"volume": {}, "objects": list(objects)})}), "x-img0.dd", [])["objects"])
    except tally.Fatal as e:
        return str(e)


check("objects: two with one path, or one without, stop the tally", paths({"path": "/a"}, {"path": "/b"}) == 2 and "'/a'" in str(paths({"path": "/a"}, {"path": "/a"}))
      and "None" in str(paths({"path": "/a"}, {})))
aims = lambda *ids: {"catalog": "e", "log": [{"cases_introduced": list(ids)}]}  # noqa: E731
folder_part = tally.plugin
tally.plugin = lambda fs: types.SimpleNamespace()
got = tally.elsewhere("e", {"A-001": {"at": "/cases/B-001/subject", "count": 2}, "B-001": {"at": "/cases/B-001/subject", "count": 2}, "C-001": {"at": "volume", "count": 1},
                       "D-001": {"at": "/cases/D-001/dir/x", "count": 1}, "E-001": {"at": "/x", "count": 1}, "F-001": {"at": "volume", "count": 0},
                       "G-001": {"at": "/x", "count": 1}}, aims("A-001", "B-001", "C-001", "D-001", "E-001", "F-001"),
                      {f"/cases/{c}-001/subject" for c in "ABCDFG"}, True, None)
check("elsewhere: a case with a subject of its own held only by another object", got == ({"A-001": "/cases/B-001/subject"}, 3), got)
# LVM-like: objects that are no files, several to a volume, and no folders under /cases
segments = {"volume": {}, "objects": [{"path": p, "e:seg.n": n} for p, n in (("/vg/a-001", 1), ("/vg/a-001#2", 2), ("/vg/b-001", 1), ("/vg/b-001#2", 3), ("/vg/x", 9))]}
seg_rules = {"A-001": ("e:seg.n>=2", ""), "B-001": ("e:seg.n=2", ""), "C-001": ("e:seg.n=9", ""), "D-001": ("-", "")}
at_first = {c: {"at": "/vg/a-001#2", "count": 1} for c in ("A-001", "B-001", "C-001")}
look = lambda: tally.elsewhere("e", at_first, aims("A-001", "B-001", "C-001", "D-001"), set(), False, lambda: segments, seg_rules)  # noqa: E731
check("elsewhere: nothing says which objects are a case's own: not checked", look() is None)
tally.plugin = lambda fs: types.SimpleNamespace(VOLUME_PREFIXES=(), own_paths=lambda c, objects: [o["path"] for o in objects if o["path"].split("#")[0] == "/vg/" + c.lower()])
check("elsewhere: the part's own_paths; a case without an object of its own is not looked at", look() == ({"B-001": "/vg/a-001#2"}, 2), look())
got = tally.compute_cases("e", "e-a-b", [("i", segments)], {"B-001": ("e:seg.n>=2", ""), "Z-001": ("e:seg.n>=2", "")}, [])
check("cases: the case's own object goes before another's", {c: (e["at"], e["count"]) for c, e in got.items()} == {"B-001": ("/vg/b-001#2", 3), "Z-001": ("/vg/a-001#2", 3)}, got)
# a wrong checksum: on objects, on a structure of the volume (a list that names each), and which case explains it
sums = {"volume": {"e:sb.bad": ["agf 0", "inode 7"], "e:sb.log_bad": False},
        "objects": [{"path": "/vg/a-001", "e:sum.made": True}, {"path": "/vg/b-001", "e:sum.made": True, "e:sum.ok": True}, {"path": "/vg/c-001", "e:tag": ["place", "CRC"]}, {"path": "/i7"}]}
sum_part = types.SimpleNamespace(VOLUME_PREFIXES=("e:sb.",), WRONG_CHECKSUMS=("e:sum.made & !e:sum.ok | e:tag~crc", "e:sb.bad", "e:sb.log_bad"),
                                 checksum_path=lambda entry, objects: "/i7" if entry == "inode 7" else None,
                                 own_paths=lambda c, objects: [o["path"] for o in objects if o["path"] == "/vg/" + c.lower()])
sum_rules = {"A-001": ("!e:sum.ok", ""), "B-001": ("!e:sum.ok", ""), "C-001": ("e:tag", ""), "V-001": ("e:sb.bad", ""), "I-001": ("e:sum.made", "")}
stale = lambda *aimed, about=(): tally.stale_checksums("e", aims(*aimed), [("i", sums), ("j", None)], set(about), sum_rules)  # noqa: E731
check("checksums: nothing names the facts: not checked", stale() is None)
tally.plugin = lambda fs: sum_part
every = ["i: wrong checksum at /vg/a-001: e:sum.made & !e:sum.ok", "i: wrong checksum at /vg/c-001: e:tag~crc", "i: wrong checksum: e:sb.bad agf 0",
         "i: wrong checksum at /i7: e:sb.bad inode 7"]
check("checksums: each wrong one is named", stale() == every, stale())
check("checksums: a case about one, on its own object; one that is only held, or is about something else, explains nothing",
      stale("A-001", about=["A-001"]) == every[1:] and stale("B-001", about=["A-001"]) == every and stale("C-001") == every, stale("A-001", about=["A-001"]))
check("checksums: a case about the object that carries it", stale("C-001", about=["C-001"]) == [every[0], *every[2:]], stale("C-001", about=["C-001"]))
check("checksums: a case of another object does not explain it", stale("I-001", about=["I-001"]) == every[1:], stale("I-001", about=["I-001"]))
check("checksums: of the volume's structures, a case whose rule names the fact", stale("V-001", about=["V-001"]) == every[:2], stale("V-001", about=["V-001"]))
sum_part.VOCABULARY = [("e:sum.", "object"), ("e:tag", "object"), ("e:sb.", "volume")]
known = tally.check_rules({}, sum_part, "e")
sum_part.WRONG_CHECKSUMS = ("e:sun.made", "a b")
check("checksums: a misspelt fact is a bad rule", known == [] and len(tally.check_rules({}, sum_part, "e")) == 2, (known, tally.check_rules({}, sum_part, "e")))
sum_part.WRONG_CHECKSUMS = ()
check("checksums: a format without any", stale() == [])
tally.plugin = folder_part
bad = tally.check_rules({"A": ("ext4:inode.type=file & ext4:nonsense_fact", ""), "B": ("-", ""), "C": ("ext4:sb.anything=1", ""),
                         "E": ("sb.block_size=1024", ""), "F": ("ext4:sb.feature.", "")},
                        types.SimpleNamespace(VOCABULARY=[(n, "", "", "") for n in ("ext4:inode.type", "ext4:sb.")]), "ext4")
check("check-rules: unknown fact, '-' without a reason, a name without the catalog prefix, a bare family",
      len(bad) == 4 and any("nonsense_fact" in b for b in bad) and any("does not start with" in b for b in bad), bad)

# ---- replay recipe and placeholders ----------------------------------------------------------------------------------------------
IMG = "$WORK/s-img0.dd"


def run(argv, on="linux-host", exit=0, t="1"):
    return {"timestamp": t, "on": on, "kind": "run", "argv": argv, "exit": exit}


build = {"log": [run(["truncate", "-s", "1M", IMG], t="01"), run(["env", "mkfs.ext4", IMG], exit=1, t="02"),
                 run(["truncate", "-s", "2M", IMG], t="03"), run(["env", "mkfs.ext4", IMG], t="04"),
                 run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], t="05"),
                 run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="06"), run(["mkdir", "$MOUNT/cases"], on="build-vm", t="07"),
                 {"timestamp": "08", "on": "linux-host", "kind": "note", "text": "x"},
                 run(["bash", "$REPO/catalog/ext4/triggers/X.post.sh"], t="09")]}
image, steps = replay.recipe(build)
check("recipe: from the last truncate", image == "s-img0.dd" and steps[0] == ("host", build["log"][2]), steps[:1])
check("recipe: a VM boot holds its entries", steps[2][0] == "vm" and [e["argv"][0] for e in steps[2][1]] == ["mount", "mkdir"], steps)
check("recipe: to the log's last step", steps[-1][1]["argv"][0] == "bash" and len(steps) == 4, len(steps))
# a build restarted after ENOSPC: the failed boot's last entries (the VM's clock ahead) sort after the new truncate and even
# after the next vm-run.sh call's start; every boot starts with its mount
restarted = {"log": [run(["truncate", "-s", "1M", IMG], t="01"), run(["env", "mkfs.ext4", IMG], t="02"),
                     run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], exit=1, t="03"), run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="04"),
                     run(["truncate", "-s", "2M", IMG], t="05"), run(["touch", "$MOUNT/a/b"], on="build-vm", t="06"),
                     run(["env", "mkfs.ext4", IMG], t="07"), run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], t="08"),
                     run(["touch", "$MOUNT/a/c"], on="build-vm", t="09"), run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="10"),
                     run(["mkdir", "$MOUNT/a"], on="build-vm", t="11"),
                     run(["$TOOLS/vm/vm-run.sh", "--disk", IMG], exit=1, t="12"), run(["umount", "$MOUNT"], on="build-vm", t="13"),
                     run(["mount", "/dev/vda", "$MOUNT"], on="build-vm", t="14")]}
_, steps = replay.recipe(restarted)
check("recipe: a VM entry belongs to the boot whose mount came before it; a failed boot's entries are dropped",
      [w for w, _ in steps] == ["host", "host", "vm"] and [e["argv"][0] for e in steps[2][1]] == ["mount", "mkdir", "umount"], steps)
moved = {"fixture": "new1-val-s", "built_as": "old-val-s", "catalog": "new1", "log": [
    run(["truncate", "-s", "1M", "$WORK/old-val-s-img0.dd"], t="01"), run(["p", "--fs", "old", "$TOOLS/env-old.tsv", "$WORK/old-val-s-img0.dd"], t="02"),
    run(["$REPO/.claude/skills/corpus-old/scripts/ops.py", "mount", "-t", "old", "$MOUNT/cases/OLD-VAL-A-001"], t="03")]}
image, steps = replay.recipe(moved)
check("recipe: a catalog renamed since the build: today's scripts, the disk as it was", image == "old-val-s-img0.dd" and [s["argv"] for _, s in steps[1:]] == [
      ["p", "--fs", "new1", "$TOOLS/env-new1.tsv", "$WORK/old-val-s-img0.dd"],
      ["$REPO/.claude/skills/corpus-new1/scripts/ops.py", "mount", "-t", "old", "$MOUNT/cases/OLD-VAL-A-001"]], steps)
vals ={"REPO": "/r", "WORK": "/w/s", "TOOLS": "/opt/c"}
check("replay: placeholders put back", replay.real_paths("$WORK/s-img0.dd", vals) == "/w/s/s-img0.dd"
      and replay.real_paths("$TOOLS/vm/vm-run.sh", vals) == "/opt/c/vm/vm-run.sh" and replay.real_paths("$WORKS", vals) == "$WORKS"
      and replay.real_paths("x=$REPO", vals) == "x=/r")
with tempfile.TemporaryDirectory() as tmp:   # a label byte e9 (EXT4-VAL-SUPER-023): the logger keeps it in argv_raw, replay runs that byte
    said = Path(tmp) / "said"
    raw = {"argv": [sys.executable, "-c", "import sys; open(sys.argv[2], 'wb').write(sys.argv[1].encode('utf-8', 'surrogateescape'))",
                    "caf\ufffd", "$WORK/said"], "argv_raw": {"3": "636166e9"}, "exit": 0}
    group = replay.VMGroup()
    group.append({**raw, "argv": ["mkfs", "-L", "caf\ufffd"], "argv_raw": {"2": "636166e9"}})
    asked, keep_el = [], replay.el
    replay.el = types.SimpleNamespace(vm_job=lambda img, args, **kw: asked.append(Path(args[-1]).read_text(encoding="utf-8")), kernel=lambda: None,
                                      Fatal=keep_el.Fatal)
    try:
        replay.run([("host", raw), ("vm", group)], 0, Path(tmp) / "s-img0.dd", Path(tmp), {"WORK": tmp}, None, "s")
    finally:
        replay.el = keep_el
    check("replay: a host step's argument runs as the bytes the log's argv_raw keeps, not as the U+FFFD of its display text",
          said.read_bytes() == b"caf\xe9", said.read_bytes())
    check("replay: a VM step's argument goes to the VM as those bytes (a surrogate escape in the step file)",
          len(asked) == 1 and '"caf\\udce9"' in asked[0], asked)

# ---- checklist columns -------------------------------------------------------------------------------------------------------------
checklist.CORE_WRITERS = ("ext4 driver",)
check("origin", checklist.origin({"build": [{"by": "field-edit"}]}) == "field-edit"
      and checklist.origin({"build": [{"by": "writer", "writer": "ext4 driver", "era": "older: v4.4"}]}) == "old"
      and checklist.origin({"build": [{"by": "writer", "writer": "FreeBSD ext2fs", "era": "latest"}]}) == "foreign"
      and checklist.origin({"build": [{"by": "writer", "writer": "ext4 driver", "era": "latest"}]}) == "writer")
check("scope from the rule", checklist.scope("ext4:sb.feature.bigalloc", P) == "volume"
      and checklist.scope("ext4:sb.feature.x & ext4:inode.type=dir", P) == "object"
      and checklist.scope("-", P) == "-" and checklist.scope("a && b", P) == "-")

# ---- a fixture's files: the manifest's images and roles; rematch -----------------------------------------------------------------
import json  # noqa: E402
import os  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    store, repo = tmp / "store", tmp / "repo"
    (store / "tfake").mkdir(parents=True)
    (repo / "images" / "tfake").mkdir(parents=True)
    (repo / "catalog" / "tfake").mkdir(parents=True)
    os.environ["CORPUS_IMAGE_STORE"] = str(store)
    saved_repo, saved_plugin = tally.REPO, tally.plugin
    tally.REPO = repo
    fake = types.SimpleNamespace(VOLUME_PREFIXES=("tfake:sb.",), TALLY_ROLES=("image", "journal"),
                                 facts=lambda p: {"volume": {"tfake:sb.feature." + p.read_text(): True}, "objects": [],
                                                  "errors": [], "self_inconsistent": []})
    tally.plugin = lambda fs: fake
    try:
        (store / "tfake" / "s-img0.dd").write_text("main")
        (store / "tfake" / "s-img1.dd").write_text("jdev")
        (store / "tfake" / "s-img2.dd").write_text("main")
        man = repo / "images" / "tfake" / "s.manifest.json"
        man.write_text(json.dumps({"images": [{"file": "s-img1.dd", "role": "journal"}, {"file": "s-img0.dd", "role": "image"},
                                              {"file": "s-img2.dd", "role": "parent"}]}))
        files = tally.fixture_images("tfake", "s")
        check("images: from the manifest, the `image` file first", [(p.name, r) for p, r in files]
              == [("s-img0.dd", "image"), ("s-img1.dd", "journal"), ("s-img2.dd", "parent")], files)
        rules = repo / "catalog" / "tfake" / "tally-rules.tsv"
        rules.write_text("id\trule\tnote\nA\ttfake:sb.feature.main\t\nB\ttfake:sb.feature.jdev\t\nC\ttfake:sb.feature.none\t\n")
        out, dest, got_facts = tally.tally_fixture("tfake", "s", aimed=["C", "D"], proofs={"A": {"contains": ["x"]}},
                                                   variants={"A": {"block size": "1024"}})
        check("tally: cases per walked file; `file` only when it is not the `image` file",
              {c: (e.get("file"), e["at"], e.get("count")) for c, e in out["cases"].items()}
              == {"A": (None, "volume", 1), "B": ("s-img1.dd", "volume", 1), "C": (None, "volume", 0), "D": (None, "volume", None)},
              out["cases"])
        check("tally: proof and variant on the entry", out["cases"]["A"].get("proof") == {"contains": ["x"]}
              and out["cases"]["A"].get("variant") == {"block size": "1024"}, out["cases"]["A"])
        check("tally: every file listed with role, no size, no hash, only TALLY_ROLES walked",
              [(e["file"], e["role"], e["tallied"], "sha256" in e or "bytes" in e) for e in out["images"]]
              == [("s-img0.dd", "image", True, False), ("s-img1.dd", "journal", True, False), ("s-img2.dd", "parent", False, False)],
              out["images"])
        check("tally: no rules hash", "tally_keys_sha256" not in out and set(out) == {"$schema", "fixture", "catalog", "images", "cases"})
        check("tally: the facts handed back to the caller", set(got_facts) == {"s-img0.dd", "s-img1.dd"})
        import fixturelib as fl
        s = fl.Schemas()
        if s.available:
            real = json.loads(dest.read_text(encoding="utf-8"))   # the test's short IDs and slug, made real
            real.update(fixture="tfake-x-s", cases={f"T-VAL-{c}-001": e for c, e in real["cases"].items()})
            errs = s.errors(real, fl.schema_id("tally"))
            check("tally: the file validates against its schema", errs == [], errs)
        out2, _, _ = tally.tally_fixture("tfake", "s", aimed=["C"])
        check("tally: a rerun keeps proof and variant, drops a case no longer aimed at or found",
              out2["cases"]["A"].get("proof") == {"contains": ["x"]} and "D" not in out2["cases"], out2["cases"])
        check("aimed: the introduced case the rule did not find", tally.missing_aimed(out) == (["C"], ["D"]), tally.missing_aimed(out))
        # rematch: the rules change, the stored facts stay; the cases follow without the image
        (repo / "images" / "tfake" / "s.build.json").write_text(json.dumps({"log": [
            {"timestamp": "1", "on": "linux-host", "kind": "note", "text": "x", "cases_introduced": ["C"]}]}))
        rules.write_text("id\trule\tnote\nA\ttfake:sb.feature.jdev\t\nC\ttfake:sb.feature.main\t\n")
        stored = json.loads(dest.read_text(encoding="utf-8"))
        want = tally.recomputed_cases("tfake", "s", stored)
        check("rematch: the cases recomputed from the stored facts", {c: (e.get("file"), e.get("count")) for c, e in want.items()}
              == {"A": ("s-img1.dd", 1), "C": (None, 1)} and want["A"].get("proof") == {"contains": ["x"]}, want)
        for p in store.glob("tfake/*"):
            p.unlink()   # no image: rematch reads only the tally
        changed, _ = tally.rematch("tfake", "s")
        again, _ = tally.rematch("tfake", "s")
        check("rematch: rewrites the cases once, then nothing changes", changed and not again
              and json.loads(dest.read_text(encoding="utf-8"))["cases"] == want)
        stored["images"] = [{"file": "s-img0.vhdx", "role": "image", "objects": {"/cases/C/subject": {}, "/x": {}}}]
        stored["cases"] = {"C": {"at": "/x", "count": 1}}
        dest.write_text(json.dumps(stored), encoding="utf-8")
        argv, sys.argv = sys.argv, ["tally.py", "elsewhere", "s", "--fs", "tfake"]
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = [tally.main()]
            ok = repo / "catalog" / "tfake" / "rule-ok.tsv"
            ok.write_text("check\tid\treason\nelsewhere\tC\tthe form is the other object's\n")
            code.append(tally.main())
            ok.write_text("check\tid\treason\nelsewhere\tC\t\n")
            code.append(tally.main())
        sys.argv = argv
        check("elsewhere: named with its object, accepted with a reason, never without one",
              code == [1, 0, 2] and "(C at /x)" in said.getvalue(), (code, said.getvalue()))
        stored["images"][0]["objects"] = {"/x": {}}
        dest.write_text(json.dumps(stored), encoding="utf-8")
        ok.unlink()
        argv, sys.argv = sys.argv, ["tally.py", "elsewhere", "s", "--fs", "tfake"]
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = tally.main()
        sys.argv = argv
        check("elsewhere: nothing under /cases is said, never 0", code == 0 and "not checked" in said.getvalue() and "0 case" not in said.getvalue(), said.getvalue())
        man.write_text(json.dumps({"images": [{"file": "s-img1.dd", "role": "journal"}]}))
        try:
            tally.fixture_images("tfake", "s")
            check("images: no `image` file refused", False)
        except tally.Fatal:
            check("images: no `image` file refused", True)
        man.write_text(json.dumps({"images": [{"file": "s-img0.vhdx", "role": "image", "sha256": "<fill: written by observe>"}]}))
        (store / "tfake" / "s-img0.vhdx").write_text("x")
        (store / "tfake" / "s-img1.vhdx").write_text("x")
        fake.SIBLING_ROLES = ("journal",)
        check("images: the template's manifest is not read; the store's files with the SIBLING_ROLES instead",
              [(p.name, r) for p, r in tally.fixture_images("tfake", "s")] == [("s-img0.vhdx", "image"), ("s-img1.vhdx", "journal")])
        del fake.SIBLING_ROLES
        (store / "tfake" / "s-img0.vhdx").unlink()
        (store / "tfake" / "s-img1.vhdx").unlink()
        man.unlink()
        check("images: no manifest falls back to img0, a VHDX", [(p.name, r) for p, r in tally.fixture_images("tfake", "s")]
              == [("s-img0.vhdx", "image")])
        # a store VHDX is read through its raw disk: the caller's unpacked copy, the entry keeping the store's name
        (store / "tfake" / "s-img0.vhdx").write_text("not read")
        (tmp / "s-img0.dd").write_text("main")
        out3, _, f3 = tally.tally_fixture("tfake", "s", images=[(store / "tfake" / "s-img0.vhdx", "image")],
                                          raw={"s-img0.vhdx": tmp / "s-img0.dd"})
        check("tally: a VHDX read through the raw disk the caller gives, named as stored",
              [e["file"] for e in out3["images"]] == ["s-img0.vhdx"] and "tfake:sb.feature.main" in f3["s-img0.vhdx"]["volume"], out3)
        check("raw_disk: a raw file is read as it is", tally.raw_disk(tmp / "s-img0.dd", None, tmp) == tmp / "s-img0.dd")
        import shutil  # noqa: E402
        if shutil.which("qemu-img"):   # the unpack route itself: a sparse raw disk through a VHDX and back
            src = tmp / "d.dd"
            with open(src, "wb") as f:
                f.truncate(64 << 20)
                f.seek(5 << 20)
                f.write(b"data" * 1024)
            stored = fl.store_image(src, tmp / "d-img0.vhdx")
            back = tally.raw_disk(stored, None, tmp / "u")
            with open(stored, "rb") as f:
                sig = f.read(8)
            check("store_image/unpack_image: the disk comes back, sparse, the store file a VHDX",
                  sig == b"vhdxfile" and back.name == "d-img0.dd" and fl.same_content(src, back)
                  and fl.disk_bytes(stored) == 64 << 20 and os.stat(back).st_blocks * 512 < (1 << 20), back)
            with open(back, "r+b") as f:
                f.seek(40 << 20)
                f.write(b"\0")   # a zero written into a hole is the same content
            check("same_content: a written zero in a hole is the same bytes", fl.same_content(src, back))
            with open(back, "r+b") as f:
                f.seek(40 << 20)
                f.write(b"x")
            check("same_content: a changed byte in a hole differs", not fl.same_content(src, back))
    finally:
        tally.REPO, tally.plugin = saved_repo, saved_plugin
        os.environ.pop("CORPUS_IMAGE_STORE", None)

# ---- a case's path is the driver's: encrypted names map through the inode number -----------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp)
    (repo / "images" / "tfake").mkdir(parents=True)
    saved_repo, tally.REPO = tally.REPO, repo
    try:
        objs = [{"path": "/d/\\xd8\\xa3tK", "ext4:inode.number": 14}, {"path": "/plain", "ext4:inode.number": 15}]
        check("renames: none without a view", tally.view_renames("tfake", "s", objs) == {})
        (repo / "images" / "tfake" / "s.manifest.json").write_text(json.dumps({"views": [{"file": "s.view.jsonl"}]}))
        (repo / "images" / "tfake" / "s.view.jsonl").write_text(
            json.dumps({"path": "/d/AbCdEf", "object": 14}) + "\n" + json.dumps({"path": "/plain", "object": 15}) + "\n")
        check("renames: the dump's ciphertext name becomes the view's name for the same inode; matching paths stay",
              tally.view_renames("tfake", "s", objs) == {"/d/\\xd8\\xa3tK": "/d/AbCdEf"}, tally.view_renames("tfake", "s", objs))
        # the cases about a wrong checksum: the check, an edit that leaves one stale, and rule-ok.tsv; the names of the day a disk was built
        cat = repo / "catalog" / "tfake"
        cat.mkdir(parents=True)
        recs = {"T-CHK-A-001": {"check": {"kind": "checksum"}}, "T-DMG-A-001": {"build": [{"by": "field-edit", "checksum": "leave-stale"}]},
                "T-DMG-A-002": {"build": [{"by": "field-edit", "checksum": "recompute"}]}, "T-VAL-A-001": {}, "T-GRD-A-001": {"check": {"kind": "magic"}}}
        (cat / "cases.jsonl").write_text("".join(json.dumps({"id": c, **r}) + "\n" for c, r in recs.items()))
        check("about_checksums: from the records", tally.about_checksums("tfake") == {"T-CHK-A-001", "T-DMG-A-001"}, tally.about_checksums("tfake"))
        (cat / "rule-ok.tsv").write_text("check\tid\treason\nchecksum\tT-VAL-A-001\tr\nelsewhere\tT-GRD-A-001\tr\n")
        check("about_checksums: and rule-ok.tsv", tally.about_checksums("tfake") == {"T-CHK-A-001", "T-DMG-A-001", "T-VAL-A-001"}, tally.about_checksums("tfake"))
        (cat / "names.tsv").write_text("\t".join(casebook.NAME_COLUMNS) + "\nT-OLD-001\t1\tT-VAL-A-001\ts\ts\tr\n")
        (repo / "images" / "tfake" / "s.build.json").write_text(json.dumps({"fixture": "s", "catalog": "tfake", "log": [{"cases_introduced": ["T-OLD-001"]}]}))
        saved_plugin, tally.plugin = tally.plugin, lambda fs: types.SimpleNamespace(VOLUME_PREFIXES=())
        try:
            seen = {"volume": {}, "objects": [{"path": p, "tfake:x": x} for p, x in (("/a", True), ("/cases/T-OLD-001/subject", True))]}
            aimed = tally.build_cases("tfake", "s")
            got = [tally.compute_cases("tfake", "s", [("s-img0.vhdx", seen)], {"T-VAL-A-001": (rule, "")}, aimed)["T-VAL-A-001"] for rule in ("tfake:x", "tfake:y")]
            check("cases: today's name in the tally, the old one in the path", [(e["at"], e["count"]) for e in got] == [("/cases/T-OLD-001/subject", n) for n in (2, 0)], got)
            before = tally.held_before(seen, {"T-VAL-A-001": ("tfake:x", "")}, tally.plugin("tfake"), ["T-VAL-A-001"], {"T-VAL-A-001": ["T-VAL-A-001", "T-OLD-001"]})
            check("held_before: the case's own object under an old name", before == {"T-VAL-A-001": "/cases/T-OLD-001/subject"}, before)
        finally:
            tally.plugin = saved_plugin
        # a view after a replay gives no names: the number may be another object's there, and what observe stored stays
        (repo / "catalog" / "ext4").mkdir(parents=True)
        (repo / "images" / "ext4").mkdir(parents=True)
        (repo / "catalog" / "ext4" / "tally-rules.tsv").write_text("id\trule\tnote\nR\text4:x\t\nS\text4:y\t\n")
        (repo / "images" / "ext4" / "r.view.jsonl").write_text(json.dumps({"path": "/new", "object": 15}) + "\n" + json.dumps({"path": "/seen", "object": 14}) + "\n")
        facts = {"volume": {}, "objects": [{"path": "/raw", "ext4:inode.number": 14, "ext4:x": True}, {"path": "/old", "ext4:inode.number": 15, "ext4:y": True}]}
        stored = {"R": {"at": "/seen", "count": 1}, "S": {"at": "/old", "count": 1}}
        saved_plugin, tally.plugin = tally.plugin, lambda fs: types.SimpleNamespace(VOLUME_PREFIXES=("ext4:sb.",))
        try:
            got = {}
            for mount in (["ro", "noload"], ["ro"]):
                (repo / "images" / "ext4" / "r.manifest.json").write_text(json.dumps({"views": [{"file": "r.view.jsonl", "mount": mount}]}))
                got[mount[-1]] = {c: e["at"] for c, e in tally.compute_cases("ext4", "r", [("r-img0.vhdx", facts)], tally.load_rules("ext4"), [], old_cases=stored).items()}
            check("renames: from the view of the volume as it lies", got["noload"] == {"R": "/seen", "S": "/new"}, got)
            check("renames: a view after a replay gives no names, and a name only a view has stays", got["ro"] == {"R": "/seen", "S": "/old"}, got)
        finally:
            tally.plugin = saved_plugin
    finally:
        tally.REPO = saved_repo

print(f"test_tally: {checks} checks, {failures} failed")
sys.exit(1 if failures else 0)
