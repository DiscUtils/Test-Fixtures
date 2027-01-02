#!/usr/bin/env python3
"""Tests of readers-table.py on a made-up catalog and observations. Run: python tools/corpus/common/tests/fixture/test_readers_table.py
(stdlib only; exit 1 on a failed expectation)"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

COMMON = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(COMMON))
import casebook  # noqa: E402

checks = failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}: {detail}")


PLUGIN = '''import formats
class T(formats.Format):
    KERNEL_PROBLEMS = "T error"
    PACKAGES = ("ttools", "mtools")
    READERS = {"tck": {"reader": "ttools"}, "winls": {"reader": "win", "version": "10.0", "origin": "system"}}
    def reader_result(self, case, run):
        return None if run["argv"][0] == "quiet" else super().reader_result(case, run)
FORMAT = T()
'''

with tempfile.TemporaryDirectory(prefix="corpus-readers-") as tmp:
    root = Path(tmp)
    seen, images, catalog = root / ".corpus-work/t/observe", root / "images/t", root / "catalog/t"
    for d in (seen, images, catalog, root / "skills/corpus-t/scripts"):
        d.mkdir(parents=True)
    (root / "skills/corpus-t/scripts/phase2.py").write_text(PLUGIN, encoding="utf-8")
    env = {**os.environ, "CORPUS_PLUGINS": str(root / "skills")}
    results = {"T-VAL-A-001": "reads-as-valid", "T-VAL-A-002": "reads-as-valid", "T-DMG-A-001": "error-on-access", "T-DMG-A-002": "reads-as-valid", "T-GRD-A-003": "hangs", "T-VAL-B-001": "reads-as-valid", "T-VAL-B-002": "reads-as-valid"}
    (catalog / "cases.jsonl").write_text("".join(json.dumps({"id": c, "expected": {"result": r}}) + "\n" for c, r in results.items()), encoding="utf-8")
    (catalog / "names.tsv").write_text("\t".join(casebook.NAME_COLUMNS) + "\nT-A-009\t1\tT-VAL-A-002\tx\tt-val-two\tr\n", encoding="utf-8")

    def observed(slug, cases, sha="aa", **more):
        (images / f"{slug}.manifest.json").write_text(json.dumps({"images": [{"file": f"{slug}-img0.vhdx", "role": "image", "sha256": "aa"}]}), encoding="utf-8")
        o = {"fixture": slug, "where": {"driver": "linux 7.3.0 (vm)", "tools": {"observe": "x", "ttools": "1.2", "mtools": "4.0"}}, "timestamp": "2026-12-20T10:00:00Z",
             "images": {f"{slug}-img0.vhdx": {"sha256_before": sha, "sha256_after": sha}}, "cases": cases, **more}
        (seen / f"{slug}.observation.json").write_text(json.dumps(o), encoding="utf-8")

    def run(*args):
        p = subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "t", "--root", str(root), *args], capture_output=True, text=True, env=env)
        rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
        return p.returncode, rows, p.stdout + p.stderr

    fsck = {"argv": ["tck", "-y", "i.dd"], "exit": 1, "output": ["tck 1.2 (2026)", "Pass 1: x", "block 7 is\tbad"], "seconds": 1.5, "memory_mb": 20}
    observed("t-val-two", {"T-VAL-A-001": {"reader": "reads-as-valid", "checker": "no-change"}, "T-A-009": {"reader": "warn-continue", "checker": "unobserved"}},
             reader_run={"seconds": 2.5, "memory_mb": 30}, checker_run=dict(fsck, exit=0), kernel_log={"reader": ["T error: a"], "reader_alone": {"T-A-009": ["T error: b"]}})
    observed("t-dmg-a-001", {"T-DMG-A-001": {"reader": "reads-as-valid", "checker": "fix-discards-data"}}, checker_run=[fsck, dict(fsck, output=["again"])], kernel_log={"reader": []},
             other_readers=[{"argv": ["mdir", "i"], "exit": 0, "output": ["a"], "seconds": 1}, {"argv": ["env", "A=1", "/x/mlabel", "i"], "exit": 1, "output": ["cannot"], "seconds": 2},
                            {"argv": ["winls"], "exit": -9, "output": [], "ended": "no end within 600 s", "seconds": 600}, {"argv": ["quiet"], "exit": 0}])
    observed("t-dmg-a-002", {"T-DMG-A-002": {"reader": "hangs", "checker": "no-change", "stuck": {"at": "open", "seconds": [60, 240]}}}, checker_run=dict(fsck, exit=0), reader_run={"seconds": 1},
             other_readers=[{"argv": ["mdir", "i"], "exit": 0}])
    observed("t-grd-a-003", {"T-GRD-A-003": {"reader": "hangs", "stuck": {"kind": "without-end", "at": "access", "op": "readdir", "said": "ENTRIES_REPEAT"}}}, reader_run={"seconds": 0.2})
    code, rows, out = run("--check")
    check("--check: stale, nothing written", code == 1 and "stale" in out and rows == {}, out)
    code, rows, out = run()
    check("runs, one line", code == 0 and len(out.splitlines()) == 1, out)
    check("columns", (catalog / "readers.tsv").read_text(encoding="utf-8").splitlines()[0].split("\t") == list(casebook.READER_COLUMNS))
    of = lambda case, image, reader, role, *keys: tuple(rows.get((case, image, reader, role), {}).get(k) for k in keys)  # noqa: E731
    got = of("T-VAL-A-001", "t-val-two", "linux", "reader", "version", "origin", "result", "shows", "seconds", "memory_mb", "run")
    check("the reader run", got == ("7.3.0", "system", "reads-as-valid", "", "2.5", "30", "observe 2026-12-20T10:00:00Z reader"), got)
    got = of("T-VAL-A-002", "t-val-two", "linux", "reader", "result", "shows")
    check("an old name in the observation; the kernel's lines of the case's own boot", got == ("warn-continue", "T error: b"), got)
    check("a checker without a word gives no row", ("T-VAL-A-002", "t-val-two", "ttools", "checker") not in rows)
    got = of("T-VAL-A-001", "t-val-two", "ttools", "checker", "version", "origin", "result", "shows", "seconds")
    check("a clean check of a sound image", got == ("1.2", "tool", "no-change", "", "1.5"), got)
    got = of("T-DMG-A-001", "t-dmg-a-001", "ttools", "checker", "result", "shows", "seconds", "memory_mb")
    check("a checker: what it found, of all its runs", got == ("fix-discards-data", "block 7 is bad / again", "3.0", "20"), got)
    check("a reader that takes a broken image as sound", of("T-DMG-A-001", "t-dmg-a-001", "linux", "reader", "result") == ("not-detected",), rows)
    got = of("T-DMG-A-001", "t-dmg-a-001", "mtools", "reader", "version", "result", "shows", "seconds", "memory_mb")
    check("two programs of a package are one witness, with the run that failed", got == ("4.0", "error-on-access", "cannot", "2", ""), got)
    got = of("T-DMG-A-001", "t-dmg-a-001", "win", "reader", "version", "origin", "result", "seconds")
    check("the plug-in names a reader; a hang has the limit that it ran into", got == ("10.0", "system", "hangs", "600"), got)
    check("a run that says nothing about the case", not any(k[2] == "quiet" for k in rows), rows)
    got = of("T-DMG-A-002", "t-dmg-a-002", "linux", "reader", "result", "seconds", "memory_mb")
    check("a driver that hangs", got == ("hangs", "240", ""), got)
    got = of("T-GRD-A-003", "t-grd-a-003", "linux", "reader", "result", "seconds")
    check("a list that goes round has the case limit, not the time of the run", got == ("hangs", "60"), got)
    got = of("T-DMG-A-002", "t-dmg-a-002", "ttools", "checker", "result", "shows"), of("T-DMG-A-002", "t-dmg-a-002", "mtools", "reader", "result")
    check("a checker that finds nothing in a broken image; a reader where reading is right", got == (("not-detected", ""), ("reads-as-valid",)), got)
    check("--check: current", run("--check")[0] == 0)
    # rows that no observation here gives
    table = catalog / "readers.tsv"
    row = lambda **kw: "\t".join({**dict.fromkeys(casebook.READER_COLUMNS, "x"), "case": "T-DMG-A-001", "image": "t-dmg-a-001", "seconds": "", "memory_mb": "", **kw}[c] for c in casebook.READER_COLUMNS) + "\n"  # noqa: E731
    with open(table, "a", encoding="utf-8", newline="") as f:
        f.write(row(reader="mac") + row(reader="linux", role="reader", version="6.0", run="observe old reader") + row(reader="gone", case="T-DMG-A-077") + row(reader="gone", image="t-dmg-a-077"))
    (seen / "t-dmg-a-002.observation.json").unlink()
    code, rows, out = run()
    check("a row whose run is not here stays", ("T-DMG-A-001", "t-dmg-a-001", "mac", "x") in rows and ("T-DMG-A-002", "t-dmg-a-002", "linux", "reader") in rows, out)
    check("a reader seen again has one row, a case or an image that is gone none", of("T-DMG-A-001", "t-dmg-a-001", "linux", "reader", "version") == ("7.3.0",) and not any(k[2] == "gone" for k in rows), rows)
    observed("t-dmg-a-001", {"T-DMG-A-001": {"reader": "refuses"}}, sha="bb")
    code, rows, out = run()
    check("an observation of another image gives no row", code == 0 and "1 of other images" in out and of("T-DMG-A-001", "t-dmg-a-001", "linux", "reader", "result") == ("not-detected",), out)
    observed("t-dmg-a-001", {"T-DMG-A-001": {"reader": "error-on-access"}}, other_readers=[{"argv": ["nosuch"], "exit": 0}])
    code, rows, out = run()
    check("a program without a version is named and not written", code == 1 and "no version of nosuch" in out and not any(k[2] == "nosuch" for k in rows)
          and of("T-DMG-A-001", "t-dmg-a-001", "linux", "reader", "result") == ("error-on-access",), out)
    # a valid case recorded after the observation, on a disk the reader read as valid
    observed("t-val-one", {"T-VAL-A-001": {"reader": "reads-as-valid"}}, reader_run={"seconds": 1})
    observed("t-val-bad", {"T-VAL-A-001": {"reader": "warn-continue"}}, reader_run={"seconds": 1})
    for slug in ("t-val-one", "t-val-bad"):
        (images / f"{slug}.build.json").write_text(json.dumps({"fixture": slug, "log": [], "cases_added": ["T-VAL-B-001", "T-DMG-A-002"]}), encoding="utf-8")
    code, rows, out = run()
    got = of("T-VAL-B-001", "t-val-one", "linux", "reader", "result", "run")
    check("cases_added: a valid case gets the run's row where it read all as valid", got == ("reads-as-valid", "observe 2026-12-20T10:00:00Z reader"), got)
    check("cases_added: none where the run did not read all as valid, none for a broken case",
          ("T-VAL-B-001", "t-val-bad", "linux", "reader") not in rows and ("T-DMG-A-002", "t-val-one", "linux", "reader") not in rows, rows)
    # a case the log aims at a disk that the disk does not hold (cases_dropped): no row of that image, a hand row stays
    observed("t-val-drop", {"T-VAL-A-001": {"reader": "reads-as-valid"}, "T-VAL-B-002": {"reader": "reads-as-valid"}}, reader_run={"seconds": 1})
    code, rows, out = run()
    check("cases_dropped: before the drop the observation gives the case's row", ("T-VAL-B-002", "t-val-drop", "linux", "reader") in rows, rows)
    with open(table, "a", encoding="utf-8", newline="") as f:
        f.write(row(case="T-VAL-B-002", image="t-val-drop", reader="win", role="reader", run="chkdsk 2026-12-30 | by hand"))
    (images / "t-val-drop.build.json").write_text(json.dumps({"fixture": "t-val-drop", "log": [{"cases_introduced": ["T-VAL-A-001", "T-VAL-B-002"]}],
                                                              "cases_dropped": ["T-VAL-B-002"]}), encoding="utf-8")
    code, rows, out = run()
    check("cases_dropped: the dropped case has no observed row of that image; the other case keeps its own; a hand row stays",
          ("T-VAL-B-002", "t-val-drop", "linux", "reader") not in rows and ("T-VAL-A-001", "t-val-drop", "linux", "reader") in rows
          and ("T-VAL-B-002", "t-val-drop", "win", "reader") in rows, rows)
    (catalog / "cases.jsonl").unlink()
    check("no catalog: exit 2", run()[0] == 2)

# ---- a reference reader that is not Linux: its own checker is named by itself, and a row settled by hand is not overwritten (round 11, ntfs)
WPLUGIN = '''import formats
class W(formats.Format):
    KERNEL_PROBLEMS = "W error"
    REFERENCE_READER = "winsrv"
    PACKAGES = ("wtools",)
FORMAT = W()
'''
with tempfile.TemporaryDirectory(prefix="corpus-readers-w-") as tmp:
    root = Path(tmp)
    seen, images, catalog = root / ".corpus-work/w/observe", root / "images/w", root / "catalog/w"
    for d in (seen, images, catalog, root / "skills/corpus-w/scripts"):
        d.mkdir(parents=True)
    (root / "skills/corpus-w/scripts/phase2.py").write_text(WPLUGIN, encoding="utf-8")
    env = {**os.environ, "CORPUS_PLUGINS": str(root / "skills")}
    (catalog / "cases.jsonl").write_text("".join(json.dumps({"id": c, "expected": {"result": "error-on-access"}}) + "\n" for c in ("W-DMG-A-001", "W-DMG-A-002")), encoding="utf-8")
    for slug, case in (("w-dmg-a-001", "W-DMG-A-001"), ("w-dmg-a-002", "W-DMG-A-002")):
        (images / f"{slug}.manifest.json").write_text(json.dumps({"images": [{"file": f"{slug}-img0.vhdx", "role": "image", "sha256": "aa"}]}), encoding="utf-8")
        (seen / f"{slug}.observation.json").write_text(json.dumps({
            "fixture": slug, "where": {"driver": "winsrv 10.0.1", "tools": {"observe": "x", "wtools": "2.0"}}, "timestamp": "2026-12-30T10:00:00Z",
            "images": {f"{slug}-img0.vhdx": {"sha256_after": "aa"}}, "cases": {case: {"reader": "refuses", "checker": "report-only"}},
            "checker_run": {"argv": ["chkdsk", "V:"], "exit": 3, "output": ["bad"], "seconds": 2}}), encoding="utf-8")
    hand = {**dict.fromkeys(casebook.READER_COLUMNS, ""), "case": "W-DMG-A-001", "image": "w-dmg-a-001", "reader": "winsrv", "version": "10.0.1", "origin": "system",
            "role": "reader", "result": "error-on-access", "shows": "only /a fails", "run": "r11 windows-reads 2026-12-31 reader"}
    (catalog / "readers.tsv").write_text(casebook.table_text(casebook.READER_COLUMNS, [hand]), encoding="utf-8")
    p = subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "w", "--root", str(root)], capture_output=True, text=True, env=env)
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    got = rows.get(("W-DMG-A-001", "w-dmg-a-001", "chkdsk", "checker"), {})
    check("the system's own checker is named by itself, with the system's version", (got.get("version"), got.get("origin")) == ("10.0.1", "system")
          and not any(k[2] == "wtools" for k in rows), rows)
    got = rows.get(("W-DMG-A-001", "w-dmg-a-001", "winsrv", "reader"), {})
    check("a row settled by hand stays", (got.get("result"), got.get("run")) == ("error-on-access", "r11 windows-reads 2026-12-31 reader"), got)
    check("the observed row of another case of that reader comes in", rows.get(("W-DMG-A-002", "w-dmg-a-002", "winsrv", "reader"), {}).get("result") == "refuses", rows)
    check("what was left out is counted", p.returncode == 0 and "1 observed row(s) left out" in p.stdout, p.stdout + p.stderr)
    two = ("W-DMG-A-002", "w-dmg-a-002", "winsrv", "reader")
    table = [r if (r["case"], r["image"], r["reader"], r["role"]) != two else {**r, "result": "error-on-access", "shows": "corrected"} for r in rows.values()]
    (catalog / "readers.tsv").write_text(casebook.table_text(casebook.READER_COLUMNS, table), encoding="utf-8")
    run_w = lambda: subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "w", "--root", str(root)], capture_output=True, text=True, env=env)  # noqa: E731
    run_w()
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    check("an observed row corrected by hand stays", (rows[two]["result"], rows[two]["shows"]) == ("error-on-access", "corrected"), rows[two])
    o = json.loads((seen / "w-dmg-a-002.observation.json").read_text(encoding="utf-8"))
    (seen / "w-dmg-a-002.observation.json").write_text(json.dumps({**o, "timestamp": "2027-01-02T10:00:00Z"}), encoding="utf-8")
    run_w()
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    check("a later observation replaces a corrected row", (rows[two]["result"], rows[two]["run"]) == ("refuses", "observe 2027-01-02T10:00:00Z reader"), rows[two])
    # an observed row with a note of the hand after " | " (round 11, ntfs: a chkdsk row of cases_added, Windows seconds, a Windows word)
    chk, added = ("W-DMG-A-001", "w-dmg-a-001", "chkdsk", "checker"), ("W-DMG-A-002", "w-dmg-a-001", "chkdsk", "checker")
    noted = [{**rows[chk], "seconds": "180", "run": rows[chk]["run"] + " | round 11: seconds of the Windows run"},
             {**rows[chk], "case": "W-DMG-A-002", "result": "no-change", "run": rows[chk]["run"] + " | round 11 cases_added: the run of W-DMG-A-001 on the same disk"}]
    table = [r for k, r in rows.items() if k != chk] + noted
    (catalog / "readers.tsv").write_text(casebook.table_text(casebook.READER_COLUMNS, table), encoding="utf-8")
    run_w()
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    check("a noted row of the very observation stays with its hand's time, and one the observation does not give (cases_added) stays",
          rows[chk]["seconds"] == "180" and rows[chk]["run"].endswith("| round 11: seconds of the Windows run") and rows.get(added, {}).get("result") == "no-change", rows)
    o = json.loads((seen / "w-dmg-a-001.observation.json").read_text(encoding="utf-8"))
    (seen / "w-dmg-a-001.observation.json").write_text(json.dumps({**o, "timestamp": "2027-01-02T10:00:00Z"}), encoding="utf-8")
    run_w()
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    check("a later observation replaces a noted row of its case", (rows[chk]["seconds"], rows[chk]["run"]) == ("2", "observe 2027-01-02T10:00:00Z checker"), rows[chk])

# ---- a format that reads a group of volumes (lvm, NOTE-11j 1); a renamed fixture; the latest of two observations of one image
GPLUGIN = '''import formats
class G(formats.Format):
    KERNEL_PROBLEMS = "G error"
    PACKAGES = ("lvm2",)
FORMAT = G()
def names_case(name, case):
    return name == "own-" + case[-3:]
'''
with tempfile.TemporaryDirectory(prefix="corpus-readers-g-") as tmp:
    root = Path(tmp)
    seen, images, catalog = root / ".corpus-work/lvm/observe", root / "images/lvm", root / "catalog/lvm"
    for d in (seen, images, catalog, root / "skills/corpus-lvm/scripts"):
        d.mkdir(parents=True)
    (root / "skills/corpus-lvm/scripts/phase2.py").write_text(GPLUGIN, encoding="utf-8")
    env = {**os.environ, "CORPUS_PLUGINS": str(root / "skills")}
    cases = ("LVM-CHK-A-001", "LVM-GRD-A-002", "LVM-CHK-A-003", "LVM-CHK-A-004", "LVM-CHK-A-005", "LVM-CHK-A-006", "LVM-CHK-A-007")
    (catalog / "cases.jsonl").write_text("".join(json.dumps({"id": c, "expected": {"result": "error-on-access"}}) + "\n" for c in cases), encoding="utf-8")
    (catalog / "names.tsv").write_text("\t".join(casebook.NAME_COLUMNS) + "\nLVM-INV-A-003\t0\tLVM-CHK-A-003\tlvm-inv-a-003\tlvm-chk-a-003\t\n", encoding="utf-8")
    group = [{"volume": {"format": "lvm", "label": "vg"}}, {"path": "/@pv0", "type": "blockdev"}, {"path": "/vg", "type": "dir"}, {"path": "/vg/lv", "type": "blockdev"}]
    views = {"lvm-chk-a-001": group, "lvm-grd-a-002": [{"volume": {"format": "lvm", "label": None}}, {"path": "/@pv0", "type": "blockdev"}],
             "lvm-chk-a-003": group, "lvm-chk-a-004": group,
             "lvm-chk-a-005": [{"path": "/own-005", "type": "dir"}, {"path": "/other", "type": "dir"}],
             "lvm-chk-a-006": [{"path": "/x", "type": "dir"}, {"path": "/x/own-006", "type": "blockdev"}, {"path": "/y", "type": "dir"}],
             "lvm-chk-a-007": [{"path": "/x", "type": "dir"}, {"path": "/y", "type": "dir"}]}
    for i, (slug, view) in enumerate(views.items()):
        (images / f"{slug}.manifest.json").write_text(json.dumps({"images": [{"file": f"{slug}-img0.vhdx", "role": "image", "sha256": f"s{i}"}]}), encoding="utf-8")
        (images / f"{slug}.view.jsonl").write_text("".join(json.dumps(x) + "\n" for x in view), encoding="utf-8")

    def gobs(name, slug, sha, case, word, when="2026-12-22T10:00:00Z"):
        (seen / f"{name}.observation.json").write_text(json.dumps({
            "fixture": slug, "where": {"driver": "linux 7.3.0 (vm)", "tools": {"observe": "x", "lvm2": "2.03.44"}}, "timestamp": when,
            "images": {f"{slug}-img0.vhdx": {"sha256_after": sha}}, "cases": {case: {"reader": word}}}), encoding="utf-8")
    gobs("lvm-chk-a-001", "lvm-chk-a-001", "s0", "LVM-CHK-A-001", "refuses")
    gobs("lvm-grd-a-002", "lvm-grd-a-002", "s1", "LVM-GRD-A-002", "refuses")
    gobs("lvm-inv-a-003", "lvm-inv-a-003", "s2", "LVM-INV-A-003", "refuses")
    gobs("lvm-chk-a-004", "lvm-chk-a-004", "s3", "LVM-CHK-A-004", "reads-as-valid", "2026-12-23T10:00:00Z")
    (catalog / "names.tsv").write_text((catalog / "names.tsv").read_text(encoding="utf-8") + "LVM-A-008\t\tLVM-CHK-A-001\tx\tlvm-chk-a-001\tmerged into LVM-CHK-A-001\n", encoding="utf-8")
    o = json.loads((seen / "lvm-chk-a-001.observation.json").read_text(encoding="utf-8"))
    (seen / "lvm-chk-a-001.observation.json").write_text(json.dumps({**o, "cases": {**o["cases"], "LVM-A-008": {"reader": "reads-as-valid"}}}), encoding="utf-8")
    for n in ("005", "006", "007"):
        gobs(f"lvm-chk-a-{n}", f"lvm-chk-a-{n}", f"s{int(n) - 1}", f"LVM-CHK-A-{n}", "refuses")
    gobs("lvm-chk-a-004-old", "lvm-chk-a-004", "s3", "LVM-CHK-A-004", "refuses")
    p = subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "lvm", "--root", str(root)], capture_output=True, text=True, env=env)
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    word = lambda case, slug: rows.get((case, slug, "linux", "reader"), {}).get("result")  # noqa: E731
    check("group read, one volume refused: error-on-access", word("LVM-CHK-A-001", "lvm-chk-a-001") == "error-on-access", p.stdout + p.stderr)
    check("no group in the view: the whole group refused stays refuses", word("LVM-GRD-A-002", "lvm-grd-a-002") == "refuses", rows)
    check("several groups: the case's own group by name, or the group of its own volume, is read", word("LVM-CHK-A-005", "lvm-chk-a-005") == "error-on-access"
          and word("LVM-CHK-A-006", "lvm-chk-a-006") == "error-on-access", rows)
    check("several groups and none the case's: its group was not read, refuses stays", word("LVM-CHK-A-007", "lvm-chk-a-007") == "refuses", rows)
    check("a renamed fixture: its observation gives the rows of today's fixture and case", word("LVM-CHK-A-003", "lvm-chk-a-003") == "error-on-access"
          and not any(k[1] == "lvm-inv-a-003" for k in rows), rows)
    check("of two observations of one image the latest gives the row", word("LVM-CHK-A-004", "lvm-chk-a-004") == "not-detected"
          and sum(k[1] == "lvm-chk-a-004" for k in rows) == 1, rows)
    check("two old names merged into one case give one row, the one that did not read as valid",
          [r["result"] for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS) if r["image"] == "lvm-chk-a-001"] == ["error-on-access"], rows)
    check("runs, one line", p.returncode == 0 and len(p.stdout.splitlines()) == 1, p.stdout + p.stderr)

# ---- a format whose cases need no folder (CASE_FOLDERS False, ext4 round 11): a broken case whose edited object sits in another case's folder
FPLUGIN = '''import formats
class F(formats.Format):
    KERNEL_PROBLEMS = "F error"
    CASE_FOLDERS = False
FORMAT = F()
'''
with tempfile.TemporaryDirectory(prefix="corpus-readers-f-") as tmp:
    root = Path(tmp)
    seen, images, catalog = root / ".corpus-work/f/observe", root / "images/f", root / "catalog/f"
    for d in (seen, images, catalog, root / "skills/corpus-f/scripts"):
        d.mkdir(parents=True)
    (root / "skills/corpus-f/scripts/phase2.py").write_text(FPLUGIN, encoding="utf-8")
    env = {**os.environ, "CORPUS_PLUGINS": str(root / "skills")}
    cases = {"F-CHK-A-001": "error-on-access", "F-CHK-A-002": "error-on-access", "F-CHK-A-003": "error-on-access", "F-CHK-A-004": "error-on-access",
             "F-VAL-A-001": "reads-as-valid", "F-DMG-A-005": "reads-as-valid"}
    (catalog / "cases.jsonl").write_text("".join(json.dumps({"id": c, "expected": {"result": r}}) + "\n" for c, r in cases.items()), encoding="utf-8")
    base = [{"volume": {"format": "f"}}, {"path": "/cases", "type": "dir"}, {"path": "/cases/F-VAL-A-001", "type": "dir"}]
    edited = {"path": "/cases/F-VAL-A-001/x", "type": "file", "errors": {"open": "EINVAL", "read": "EINVAL"}}
    nokey = {"path": "/cases/F-VAL-A-001/y", "type": "file", "errors": {"open": "ENOKEY"}}
    views = {"f-chk-a-001": [*base, edited, nokey], "f-chk-a-002": [*base, {"path": "/cases/F-CHK-A-002", "type": "dir"}, edited],
             "f-chk-a-003": [*base, nokey], "f-chk-a-004": [*base, edited], "f-dmg-a-005": [*base, edited]}
    for i, (slug, view) in enumerate(views.items()):
        (images / f"{slug}.manifest.json").write_text(json.dumps({"images": [{"file": f"{slug}-img0.vhdx", "role": "image", "sha256": f"s{i}"}]}), encoding="utf-8")
        (images / f"{slug}.view.jsonl").write_text("".join(json.dumps(x) + "\n" for x in view), encoding="utf-8")
        both = {slug.upper(): {"reader": "reads-as-valid"}, **({"F-VAL-A-001": {"reader": "reads-as-valid"}} if slug == "f-chk-a-004" else {})}
        (seen / f"{slug}.observation.json").write_text(json.dumps({
            "fixture": slug, "where": {"driver": "linux 7.3.0 (vm)", "tools": {"observe": "x"}}, "timestamp": "2026-12-30T22:00:00Z",
            "images": {f"{slug}-img0.vhdx": {"sha256_after": f"s{i}"}}, "cases": both, "kernel_log": {"reader": [], "view": ["[ 2.9] F error: bad context"]}}), encoding="utf-8")
    old = {**dict.fromkeys(casebook.READER_COLUMNS, ""), "case": "F-CHK-A-001", "image": "f-chk-a-001", "reader": "linux", "version": "7.3.0", "origin": "system",
           "role": "reader", "result": "not-detected", "run": "observe 2026-12-30T22:00:00Z reader"}
    hand = {**old, "case": "F-CHK-A-002", "image": "f-chk-a-002", "result": "error-on-access", "shows": "corrected: the edited file fails"}
    (catalog / "readers.tsv").write_text(casebook.table_text(casebook.READER_COLUMNS, [old, hand]), encoding="utf-8")
    p = subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "f", "--root", str(root)], capture_output=True, text=True, env=env)
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    got = lambda case: tuple(rows.get((case, case.lower(), "linux", "reader"), {}).get(k) for k in ("result", "shows"))  # noqa: E731
    check("folderless broken case: the view's errors (not ENOKEY) with the view boot's first kernel line; the old tool's unnoted row of the same run gives way",
          got("F-CHK-A-001") == ("error-on-access", "open EINVAL, read EINVAL at /cases/F-VAL-A-001/x / [ 2.9] F error: bad context"), (got("F-CHK-A-001"), p.stdout + p.stderr))
    check("a hand-corrected row with its reason in shows stays", got("F-CHK-A-002") == ("error-on-access", "corrected: the edited file fails"), got("F-CHK-A-002"))
    (catalog / "readers.tsv").write_text(casebook.table_text(casebook.READER_COLUMNS, [r for r in rows.values() if r["case"] != "F-CHK-A-002"]), encoding="utf-8")
    subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "f", "--root", str(root)], capture_output=True, text=True, env=env)
    rows = {(r["case"], r["image"], r["reader"], r["role"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS)}
    check("a case with its own folder in the view keeps the observed word", got("F-CHK-A-002")[0] == "not-detected", got("F-CHK-A-002"))
    check("only ENOKEY errors: no break seen, not-detected", got("F-CHK-A-003")[0] == "not-detected", got("F-CHK-A-003"))
    check("an observation of more than the one case: not-detected", got("F-CHK-A-004")[0] == "not-detected", got("F-CHK-A-004"))
    check("a broken case whose record expects reads-as-valid keeps it", got("F-DMG-A-005") == ("reads-as-valid", ""), got("F-DMG-A-005"))

# ---- an empty listing with exit 0 is no read where the view has entries (NOTE-12c 4: bsdtar on iso9660)
with tempfile.TemporaryDirectory(prefix="corpus-readers-e-") as tmp:
    root = Path(tmp)
    seen, images, catalog = root / ".corpus-work/e/observe", root / "images/e", root / "catalog/e"
    for d in (seen, images, catalog, root / "skills/corpus-e/scripts"):
        d.mkdir(parents=True)
    (root / "skills/corpus-e/scripts/phase2.py").write_text("import formats\nclass E(formats.Format):\n    KERNEL_PROBLEMS = 'E error'\n    PACKAGES = ('etools', 'x')\n"
                                                         "    READERS = {'bsdtar': {'reader': 'bsdtar', 'version': '3.8.12'}, 'etck': {'reader': 'etools'}, '7z': {'reader': '7zip', 'version': '23.01'}}\nFORMAT = E()\n", encoding="utf-8")
    env = {**os.environ, "CORPUS_PLUGINS": str(root / "skills")}
    cases = {"E-VAL-A-001": "reads-as-valid", "E-VAL-A-002": "reads-as-valid", "E-DMG-A-003": "error-on-access", "E-VAL-A-004": "reads-as-valid"}
    (catalog / "cases.jsonl").write_text("".join(json.dumps({"id": c, "expected": {"result": r}}) + "\n" for c, r in cases.items()), encoding="utf-8")
    tar = lambda out, code=0, **more: {"argv": ["env", "LC_ALL=C", "/opt/x/bsdtar", "-tvf", "i.dd"], "exit": code, "output": out, "seconds": 0.1, **more}  # noqa: E731
    setups = {"e-val-a-001": ([{"path": "/"}, {"path": "/a"}], [tar([]), {"argv": ["etck", "i.dd"], "exit": 0, "output": []}]),
              "e-val-a-002": ([{"path": "/"}], [tar([])]),
              "e-dmg-a-003": ([{"path": "/"}, {"path": "/a"}], [tar([]), {"argv": ["isoinfo", "-l", "-i", "i.dd"], "exit": 0, "output": ["", " "]}]),
              "e-val-a-004": ([{"path": "/"}, {"path": "/a"}], [tar(["a"]), {"argv": ["isoinfo", "-d", "-i", "i.dd"], "exit": 0, "output": []}])}
    for i, (slug, (view, others)) in enumerate(setups.items()):
        (images / f"{slug}.manifest.json").write_text(json.dumps({"images": [{"file": f"{slug}-img0.vhdx", "role": "image", "sha256": f"s{i}"}]}), encoding="utf-8")
        (images / f"{slug}.view.jsonl").write_text("".join(json.dumps(x) + "\n" for x in [{"volume": {}}, *view]), encoding="utf-8")
        (seen / f"{slug}.observation.json").write_text(json.dumps({
            "fixture": slug, "where": {"driver": "linux 7.3.0 (vm)", "tools": {"observe": "x", "libarchive": "3.8.12", "etools": "1", "cdrkit": "1.1"}}, "timestamp": "2026-12-31T10:00:00Z",
            "images": {f"{slug}-img0.vhdx": {"sha256_after": f"s{i}"}}, "cases": {slug.upper(): {"reader": cases[slug.upper()]}}, "other_readers": others}), encoding="utf-8")
    def alone(slug, stamp, others):   # an observation of other readers alone, on the host (NOTE-12d: 7-Zip on udf)
        (seen / f"{slug}.7z.observation.json").write_text(json.dumps({
            "fixture": slug, "where": {"host": "wsl", "driver": "7z 23.01", "tools": {"7z": "23.01"}}, "timestamp": stamp,
            "images": {f"{slug}-img0.vhdx": {"sha256_after": f"s{list(setups).index(slug)}"}}, "cases": {slug.upper(): {}}, "other_readers": others}), encoding="utf-8")
    alone("e-val-a-002", "2026-12-31T09:00:00Z", [{"argv": ["7z", "l", "i.dd"], "exit": 0, "output": ["x"]}])
    alone("e-val-a-001", "2026-12-31T11:00:00Z", [tar(["a"])])
    pe = subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "e", "--root", str(root)], capture_output=True, text=True, env=env)
    rows = {(r["case"], r["image"], r["reader"]): r for r in casebook.table(catalog / "readers.tsv", casebook.READER_COLUMNS) if r["role"] == "reader"}
    got = lambda case, reader: tuple(rows.get((case, case.lower(), reader), {}).get(k) for k in ("result", "shows"))  # noqa: E731
    check("an earlier observation of other readers alone gives its rows beside the latest VM one", got("E-VAL-A-002", "7zip")[0] == "reads-as-valid"
          and got("E-VAL-A-002", "linux")[0] == "reads-as-valid" and got("E-VAL-A-002", "bsdtar")[0] == "reads-as-valid", (rows, pe.stdout + pe.stderr))
    check("a later one keeps the VM rows, and its row of the same reader stands", got("E-VAL-A-001", "linux")[0] == "reads-as-valid"
          and got("E-VAL-A-001", "bsdtar")[0] == "reads-as-valid" and got("E-VAL-A-001", "etools")[0] == "reads-as-valid", rows)
    check("bsdtar lists nothing, exit 0, the view has entries: refuses", got("E-DMG-A-003", "bsdtar") == ("refuses", "lists nothing, exit 0, where the view has entries"),
          (rows, pe.stdout + pe.stderr))
    check("an empty volume listed as empty is a read", got("E-VAL-A-002", "bsdtar")[0] == "reads-as-valid", rows)
    check("on a broken image too, and blank lines are no listing", got("E-DMG-A-003", "bsdtar")[0] == "refuses" and got("E-DMG-A-003", "cdrkit")[0] == "refuses", rows)
    check("a listing with a line, and isoinfo without -l, are reads", got("E-VAL-A-004", "bsdtar")[0] == "reads-as-valid" and got("E-VAL-A-004", "cdrkit")[0] == "reads-as-valid", rows)
    plug = root / "skills/corpus-e/scripts/phase2.py"
    plug.write_text(plug.read_text(encoding="utf-8").replace("    KERNEL_PROBLEMS", "    READERS_TABLE = 'own.py'\n    KERNEL_PROBLEMS", 1), encoding="utf-8")
    was = (catalog / "readers.tsv").read_bytes()
    pe = [subprocess.run([sys.executable, str(COMMON / "readers-table.py"), "e", "--root", str(root), *more], capture_output=True, text=True, env=env) for more in ([], ["--check"])]
    check("a table that is the plug-in's own stays", [p.returncode for p in pe] == [2, 0] and (catalog / "readers.tsv").read_bytes() == was, [p.stderr for p in pe])

print(f"test_readers_table: {checks} checks, {failures} failures")
sys.exit(1 if failures else 0)
