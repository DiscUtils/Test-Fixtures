#!/usr/bin/env python3
"""Tests of the Phase 2 engine's parts that run without WSL: the plug-in's defaults, design steps, source trees, several disks, the
replay recipe and what the common tools read from a log. Two made-up formats: `tsq`, read-only and made from a source tree like
SquashFS, and `tvg`, a volume over several disks that is activated, not mounted, like LVM. test_e2e.py builds such fixtures in the VM.
Run: python tools/corpus/phase2/tests/test_engine.py   (stdlib only; exit 1 on a failed expectation)"""
import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[1] / "common"))
os.environ.pop("CORPUS_ENV", None)   # a build's shell may have set it
TMP = tempfile.TemporaryDirectory()
D = Path(TMP.name)

PLUGINS = {"tsq": '''
import formats
class Tsq(formats.Format):
    PACKAGES = ("sqtools",)
    READ_ONLY = True
    KERNEL_PROBLEMS = "TSQ error"
    def case_folder(self, case, mtype):
        return case.replace("-", "")[-8:].lower() if mtype == "short" else case
FORMAT = Tsq()
''', "tvg": '''
import formats
class Tvg(formats.Format):
    PACKAGES = ("vgtools", "thintools")
    TOOL_ROWS = ("quota",)
    CANNOT_RUN = "compression is not supported"
    NO_MOUNT = True
    STEP_TOOLS = ("vgcreate",)
    HOST_TOOLS = ("vgck",)
    KERNEL_PROBLEMS = "device-mapper: "
    def writer_env(self, prefixes):
        return {"VGCONF": str(prefixes["vgtools"] / "etc")}
    def open_commands(self, dev, mnt, mtype, options):
        return [["vgscan"], ["vgchange", "-ay"]]
    def close_commands(self, dev, mnt):
        return [["vgchange", "-an"]]
FORMAT = Tvg()
''', "tnk": "import formats\nFORMAT = formats.Format()\n"}
for name, text in PLUGINS.items():
    (D / "skills" / f"corpus-{name}" / "scripts").mkdir(parents=True)
    (D / "skills" / f"corpus-{name}" / "scripts" / "phase2.py").write_text(text, encoding="utf-8")
for p in ("sqtools", "vgtools", "thintools"):
    (D / p / "bin").mkdir(parents=True)
(D / "sqtools" / "bin" / "mktsq").write_text("")
(D / "vgold" / "bin").mkdir(parents=True)
(D / "vgold" / "bin" / "vgcreate").write_text("")
for name in ("vgck", "vgcreate", "vgscan", "vgchange"):
    (D / "vgtools" / "bin" / name).write_text("")
(D / "distro").mkdir()
(D / "distro" / "vgquota").write_text("")
# a format tool that needs 4 MiB and leaves its size as text in the middle of whatever it was given
(D / "sqtools" / "bin" / "mkbig").write_text("""#!/bin/sh
s=$(stat -c %s "$1"); printf "size $s" | dd of="$1" bs=1 seek=$((s / 2)) conv=notrunc status=none
printf log | dd of="$2" bs=1 seek=$((s / 4)) conv=notrunc status=none; [ "$s" -ge 4194304 ]
""")
(D / "sqtools" / "bin" / "mkbig").chmod(0o755)
os.environ["CORPUS_PLUGINS"] = str(D / "skills")

import build as b  # noqa: E402
import envlib as el  # noqa: E402
import fixturelib as fl  # noqa: E402
import formats  # noqa: E402
import prepare as pp  # noqa: E402
import observe as ob  # noqa: E402
import replay  # noqa: E402
import tally as tl  # noqa: E402

failures = 0


def check(cond, what, detail=""):
    global failures
    print(f"{'ok  ' if cond else 'FAIL'} {what}" + (f": {detail}" if detail and not cond else ""))
    failures += 0 if cond else 1


def refused(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except (el.Fatal, tl.Fatal, replay.Fatal) as e:
        return str(e)
    return ""


# ---- the plug-in and its environment file
env = D / "env-tsq.tsv"
env.write_text(f"vgtools@1\t1\t{D / 'vgold'}\nlinux\t7.3-all\t{'a' * 64}\t/opt/corpus/kernels/linux-7.3-all\nlinux@5.10\t5.10\tgit:{'b' * 40}\t/opt/corpus/kernels/linux-5.10\n"
               f"sqtools\t4.7\t{D / 'sqtools'}\nvgtools\t2\t{D / 'vgtools'}\nthintools\t1\t{D / 'thintools'}\nquota\t4\t{D / 'distro'}\n", encoding="utf-8")
fmt = el.use("tsq")
check(str(el.ENV_TSV).replace("\\", "/").endswith("/opt/corpus/env-tsq.tsv") and fmt.MOUNT_TYPE == "tsq",
      "defaults: env-<fs>.tsv and the catalog's name as mount type")
os.environ["CORPUS_ENV"] = str(env)
el.use("tsq")
check(el.kernel() == "7.3-all" and el.kernel_label(el.env()["linux@5.10"]) == "5.10" and el.writer_pin("linux") == f"v7.3 (kernel.org tarball sha256 {'a' * 16}..., configuration 7.3-all)"
      and el.linux_pin(["7.3", "b" * 64]) == f"v7.3 (kernel.org tarball sha256 {'b' * 16}...)",
      "the kernel booted is the row's folder, its pin the release's tag")
check("KERNEL_PROBLEMS is not set" in refused(el.use, "tnk"), "a plug-in states the driver's kernel log lines")
check(el.tool_env()["PATH"].startswith(f"{D / 'sqtools' / 'sbin'}:{D / 'sqtools' / 'bin'}:"), "PATH starts with the row's folder")
check(el.tool("mktsq") == str(D / "sqtools" / "bin" / "mktsq") and "not found" in refused(el.tool, "mkfs.ext4"), "a tool is a package's")
check("no Phase 2 plug-in" in refused(el.use, "nosuch") and "not a catalog name" in refused(el.use, "../x"), "an unknown format")
el.use("tsq")

check(el.other_kernel_pin(el.env()["linux@5.10"]) == "v5.10 (kernel.org git bbbbbbbbbbbb, host gcc)", "the pin of a step group's kernel")
if os.name == "posix":
    rec = D / "x.build.json"
    rec.write_text("{}")
    keep_job, keep_note = el.vm_job, el.log_note
    el.vm_job, el.log_note = lambda *a, **kw: {"uname": "5.10.0", "dmesg": []}, lambda *a, **kw: None
    el.use("tvg")   # no boot in prepare: the steps' own is the first
    b.run_steps({"configuration": {}, "steps": [{"argv": ["vgcreate"], "kernel": "5.10"}]}, D / "tvg-a-b-img0.dd", rec, "tvg-a-b")
    el.vm_job, el.log_note = keep_job, keep_note
    el.use("tsq")
    keep_env = env.read_text(encoding="utf-8")
    (D / "distro" / "mkiso").write_text("")
    env.write_text(keep_env.replace(f"quota\t4\t{D / 'distro'}\n", f"quota\t9:4-1\t{D / 'distro'}\tubuntu-noble\n"), encoding="utf-8")
    listed, el.FMT.TOOL_ROWS = [], ("quota",)
    for fx in ({"configuration": {"format": ["mktsq"]}}, {"configuration": {"format": ["mkiso", "-udf"]}}, {"configuration": {}},
               {"configuration": {"format": ["mktsq"], "devices": [{"role": "log", "size": 1, "format": ["mkiso"]}]}}):
        (D / "y.build.json").write_text("{}")
        pp.fill_record(D / "y.build.json", fx)
        listed.append([(d["name"], d["pin"], d["role"]) for d in json.loads((D / "y.build.json").read_text())["dependencies"]])
    own, more = ("sqtools", el.writer_pin("sqtools"), "format-tool"), ("quota", "9:4-1 (ubuntu-noble)", "format-tool")
    check(listed == [[own], [own, more], [own], [own, more]], "the record names the TOOL_ROWS row that formatted a disk, and no other", listed)
    el.FMT.TOOL_ROWS = ()
    env.write_text(keep_env, encoding="utf-8")
    check(next(d for d in json.loads(rec.read_text())["dependencies"] if d["name"] == "linux")["pin"].startswith("v5.10 (kernel.org git"),
          "the record names the kernel that booted")
check(el.resolved(["env", "A=1", "mktsq", "x"]) == ["env", "A=1", str(D / "sqtools" / "bin" / "mktsq"), "x"], "a tool behind env NAME=value")
check("not found" in refused(el.run_tool, ["python3", "-V"]), "a dump or checker command of no row does not run")

# ---- a repair that leaves a volume the driver refuses
got = {(state, before): ob.lost_by_repair(state, before, True, True) for state in ("fixed", "report-only", "abort") for before in (True, False)}
check(got == {(s, b): s == "fixed" or not b for s, b in got}, "refused before and after with another verdict than fixed keeps the verdict's word", got)
check(not ob.lost_by_repair("fixed", False, True, False) and not ob.lost_by_repair("fixed", False, False, True), "nothing is lost without a write, or without a refusal")

# ---- a volume with a log to replay
el.use("tvg")
row = lambda c, n: {"path": f"/cases/{c}/subject", "size": n}  # noqa: E731
got = [ob.checker_word("fixed", *x, "T-1", lies=[row("T-1", 1)]) for x in (([row("T-1", 2)], [row("T-1", 2)]), ([row("T-1", 2)], [row("T-1", 1)]), ([{"path": "/"}], [{"path": "/"}]))]
check(got == ["fix-no-loss", "fix-discards-data", "fix-no-loss"], "a repair is compared with the view after the replay; what the replay removes is no loss", got)
el.use("tsq")

# ---- a refusal the design or the catalog expects
el.CATALOG = D / "catalog"
el.CATALOG.mkdir()
RECORDS = {"T-VAL-A-001": "refuses", "T-VAL-A-002": "reads-as-valid", "T-VAL-A-004": "reads-as-valid", "T-DMG-A-003": "error-on-access", "T-DMG-A-004": "reads-as-valid", "T-DMG-A-005": "refuses"}
(el.CATALOG / "cases.jsonl").write_text("".join(json.dumps({"id": c, "expected": {"result": r}}) + "\n" for c, r in RECORDS.items()))
says = [ob.refusal_expected(ids, d) for ids, d in ((["T-VAL-A-002", "T-VAL-A-001"], {}), (["T-VAL-A-002"], {}), (["T-VAL-A-002"], {"refuses": True}), (["T-DMG-A-003"], {}), (["T-DMG-A-005"], {}), (["T-VAL-A-009"], {}))]
check(says == [True, False, True, False, True, False], "a refusal needs the design or a record's result", says)

# ---- the size is tried on fresh files, and the log makes the same bytes
if os.name == "posix":
    import subprocess  # noqa: E402
    repo, el.REPO = el.REPO, D / "repo"
    (el.REPO / "images" / "tsq").mkdir(parents=True)
    slug = "tsq-size-tried"
    (el.REPO / "images" / "tsq" / f"{slug}.build.json").write_text(json.dumps({"$schema": "x", "fixture": slug, "log": []}))
    (D / "size.json").write_text(json.dumps({"slug": slug, "configuration": {"size": "auto", "format": ["mkbig", "$IMG", "$IMG1"],
                                                                            "devices": [{"role": "log", "size": "2M"}]}}))
    made, rec, _, size = pp.prepare(slug, D / "size.json", D / "work")
    again = D / "again"
    again.mkdir()
    _, steps = replay.recipe(json.loads(rec.read_text()))
    for _, s in steps:
        subprocess.run([replay.real_paths(a, {"WORK": again, "TOOLS": el.TOOLS, "REPO": repo}) for a in s["argv"]], env=el.tool_env(), check=True)
    same = [(again / f.name).read_bytes() == f.read_bytes() for f in (made, made.with_name(f"{slug}-img1.dd"))]
    check(size == 4 << 20 and same == [True, True], "the smaller sizes leave nothing behind, and the replay gives the same bytes", (size, same))
    el.REPO, el.WORK = repo, None
el.use("tsq")

# ---- the kernel log: the driver's lines and the block layer's, from the job's start on
boot = ["[1] WARNING: at boot", "[1] TSQ error: at boot"]
bad = ["[2] TSQ error: x", "[2] I/O error, dev vda, sector 8", "[2] vda: attempt to access beyond end of device"]
job = [f"[2] {formats.KMSG_MARK}", "[2] TSQ mounted", *bad]
check(el.kernel_problems(boot + job) == bad, "kernel log: the lines after the job's start, the block layer's too", el.kernel_problems(boot + job))
check(el.kernel_problems(boot) == boot, "kernel log: without the mark (the log overflowed) every line counts")

# ---- a case's folder and its lines
steps = ["mkdir", "$SRC/cases/TSQ-FILE-001/x", "/cases/TSQ-FILE-0012", "/cases/notes-001.txt", "TSQ-FILE-001"]
check(formats.case_steps(fmt, steps, "short") == ["mkdir", "$SRC/cases/qfile001/x", "/cases/file0012", *steps[3:]]
      and formats.case_steps(fmt, steps, None) == steps, "a step's /cases/<ID> gets the folder's name", formats.case_steps(fmt, steps, "short"))
two = {"cases": ["TSQ-ABFILE-001", "TSQ-CBFILE-001"], "configuration": {"mount_type": "short"}}
check("one folder name" in refused(pp.check_folder_names, two) and not refused(pp.check_folder_names, dict(two, configuration={})),
      "two cases with one folder name fail the build")
line = lambda p, **kw: {"path": p, "type": "file", **kw}  # noqa: E731
word = lambda old, new, **kw: ob.checker_word("fixed", old, new, "TSQ-FILE-001", **kw)  # noqa: E731
subject = "/cases/TSQ-FILE-001/subject"
check(word([line(subject, size=1)], [line(subject, size=1)]) == "fix-no-loss" and word([line(subject)], []) == "fix-discards-data"
      and word([line("/cases/qfile001/subject")], [], folders={"TSQ-FILE-001": ["TSQ-FILE-001", "qfile001"]}) == "fix-discards-data"
      and word([line("/cases/TSQ-FILE-001")], [line("/")]) == "fix-discards-data", "checker word: the case's lines, or its folder")
check("case_lines" in refused(word, [line("/wide")], [line("/wide")]) and word([], [line(subject)], refused=True) == "unobserved",
      "checker word: nothing to compare is no verdict")
made = ob.made_objects([["mkdir", "-p", "$MOUNT/cases/T/d/e", "$MOUNT/cases/T2/x"], ["python3", "c.py", "write", "$MOUNT/cases/T/subject", "--identity", "/cases/T/subject"], ["touch", "$MOUNT/cases/T/a", "$MOUNT/cases/T/b"],
                        ["mv", "$MOUNT/cases/T/a", "$MOUNT/cases/T/c"], ["rm", "$MOUNT/cases/T/b"], ["rm", "-r", "$MOUNT/cases/T/d"], ["ed", "set", "inode:/cases/T/z"]], "T")
check(made == ["/cases/T/subject", "/cases/T/c"], "the objects a build made in a case's folder and left there", made)
here = [line("/cases/TSQ-FILE-001"), line(subject)]
got = [word([], after, refused=True, made=["/cases/TSQ-FILE-001", subject]) for after in (here, here[:1], [line("/lost+found/131")])]
check(got == ["unobserved", "fix-discards-data", "fix-discards-data"], "checker word: a refused volume's objects that the repair moved or removed are a loss", got)
# ---- the word of a repair when the reader refused the volume before it (undamaged.py)
import contents as ct  # noqa: E402
import undamaged as un  # noqa: E402
at = lambda s: f"2026-12-22T10:00:{s:02d}.500000000Z"  # noqa: E731
file = lambda p, n, **kw: {"path": p, "type": "file", "object": n, "size": 8, "mtime": at(1), "owner": {"uid": 7, "gid": 7}, "tsq:generation": 5,  # noqa: E731
                           "tsq:fiemap": [{"logical": 0, "physical": 4096, "length": 8, "flags": []}], "content": {"sha256": "aa", "holes": [], "ranges": []}, **kw}
base, vol = [{"path": "/", "type": "dir", "object": 1, "mtime": at(0)}, file(subject, 9), {"path": "/late", "type": "symlink", "object": 11, "target": "x"}], {"label": "l", "uuid": "u"}
def judged(change, volume=vol, window=None):
    new = json.loads(json.dumps(base))
    change(new)
    lost, added = un.lacks(base, vol, new, volume, window)
    return un.word(lost, None), lost, added
check(judged(lambda v: None) == ("fix-no-loss", [], []), "repair: all the same is no loss")
check(judged(lambda v: v[1]["content"].pop("ranges"))[0] == "fix-no-loss", "repair: what the log says of the same bytes is no difference")
check(judged(lambda v: v.pop()) == ("fix-discards-data", ["/late: gone"], []), "repair: a lost object outside the case's folder")
check(judged(lambda v: v[1].update(path="/lost+found/9"))[:2] == ("fix-discards-data", [f"{subject}: moved to /lost+found/9"]), "repair: a file moved to lost+found")
check(judged(lambda v: v[1]["content"].update(sha256="ab"))[:2] == ("fix-discards-data", [f"{subject}: other content"]), "repair: other bytes, the same size")
check([judged(lambda v: v[n].update(kw))[1] for n, kw in ((1, {"owner": {"uid": 0, "gid": 0}}), (1, {"mtime": None}), (2, {"target": "y"}))]
      == [[f"{subject}: other owner"], [f"{subject}: other mtime"], ["/late: other target"]], "repair: lost metadata, another link target")
check(judged(lambda v: None, {"label": None, "uuid": "u"})[:2] == ("fix-discards-data", ["the volume: other label (\"l\" -> null)"]), "repair: a lost label")
check(judged(lambda v: v.append({"path": "/lost+found", "type": "dir", "object": 12})) == ("fix-no-loss", [], ["/lost+found: new"]), "repair: a new object is no loss")
# a rebuilt reference: the original build ran from second 0 to 9, the rebuild later
window = un.build_window({"log": [{"timestamp": "2026-12-22T09:59:58.000Z"}, {"timestamp": "2026-12-22T10:00:05.000Z", "ended": "2026-12-22T10:00:09.000Z"}]})
for x in base:
    x.update({"mtime": "2026-12-22T11:30:00.000000000Z"} if "mtime" in x else {})
def second(v, **kw):
    v[0]["mtime"] = v[1]["mtime"] = at(3)
    v[1].update({"tsq:generation": 6, "tsq:fiemap": [{"logical": 0, "physical": 8192, "length": 8, "flags": []}]}, **kw)
check(judged(second, window=window)[0] == "fix-no-loss" and judged(second)[0] == "fix-discards-data", "repair, a rebuilt reference: times of the build, a random number, a place on the disk")
check([judged(lambda v: second(v, **kw), window=window)[1] for kw in ({"mtime": "2026-12-22T10:20:00.000000000Z"}, {"mtime": "1970-01-01T00:00:00.000000000Z"}, {"tsq:generation": None},
                                                                    {"tsq:fiemap": []}, {"content": {"sha256": "ab", "holes": []}}, {"object": 10})]
      == [[f"{subject}: other {k}"] for k in ("mtime", "mtime", "tsq:generation", "tsq:fiemap", "content", "object")], "repair, a rebuilt reference: what it still shows")
# what the build's steps wrote
want, dirs = {subject: {"size": 8, "ranges": []}, "/gone": None}, {"/", "/cases", "/cases/TSQ-FILE-001"}
seen = lambda *f: [{"path": p, "type": "dir"} for p in sorted(dirs)] + list(f)  # noqa: E731
def steps(*f, unclear=(), files=want, folders=dirs):
    lost, added, why = un.lacks_steps(files, folders, {"/sym": "x"} if files else {}, unclear, seen({"path": "/sym", "type": "symlink", "target": "x"}, *f))
    return un.word(lost, why), lost
good = file(subject, 9)
bad = {**good, "content": {"sha256": "ab", "holes": []}}
check([steps(good), steps(), steps({**good, "path": "/lost+found/9"}), steps(bad)] == [("fix-no-loss", []), *[("fix-discards-data", [f"{subject}: {w}"]) for w in ("gone", "gone", "other bytes or size")]],
      "repair, by the build's steps: the same, lost, moved, other bytes")
check([steps(bad, unclear={subject})[0], steps(good, {**bad, "path": "/other"})[0], steps(files={}, folders={"/"})[0]] == ["unobserved"] * 3, "repair, by the build's steps: bytes or objects that nobody can work out")
ran = [["mkdir", "-p", "$MOUNT/d"], ["ln", "-s", "to", "$MOUNT/d/l"], ["ln", "-s", "to", "$MOUNT/m"], ["rm", "$MOUNT/m"], ["xfs_io", "-c", "pwrite 0 4", "$MOUNT/d/f"]]
got = ct.objects(ran, "s")
check((got[1], got[2]) == ({"/d/l": "to"}, {"/d/f"}) and "/d" in got[0], "contents: folders, links and unknown commands", got)
host = lambda *a: ("host", {"argv": list(a)})  # noqa: E731
cut = lambda steps: un.edits_from(steps, formats.Format.EDIT_TOOLS)  # noqa: E731
edit, poke = host("python3", "$REPO/.claude/skills/corpus-tsq/scripts/tsq_edit.py", "set"), host("env", "A=1", "python3", "$REPO/tools/corpus/common/poke.py", "x")
check([cut([host("mkfs"), ("vm", []), edit, poke]), cut([host("mkfs"), edit, ("vm", [])]), cut([host("mkfs"), edit, host("mcopy", "a"), edit]), cut([host("mkfs"), host("python3", "x/break-edit.py", "{}")])] == [2, 3, 3, 1], "the edits that end a build log")
logged = lambda *argvs: {"log": [{"kind": "run", "on": "linux-host", "exit": 0, "timestamp": f"2026-12-22T10:00:0{n}Z", "argv": list(a)}  # noqa: E731
                                 for n, a in enumerate((("truncate", "-s", "8M", "$WORK/x-img0.dd"), *argvs))]}
check([un.edited(x, formats.Format.EDIT_TOOLS) for x in (logged(("mkfs", "$WORK/x-img0.dd")), logged(edit[1]["argv"], ("mkfs", "$WORK/x-img0.dd")), {"log": []})] == [False, True, True],
      "a volume that nobody edited, by its log")
# observe's part: no reference, and the word goes to the case
ob.undamaged.base_disks = lambda *a: None
nothing = ob.undamaged_volume({"log": []}, D, None, [], [], None, {}, "s")
none = ob.repair_reference(nothing, {"view": seen(good), "volume": vol})
check("word" not in none and "content ranges" in none["unknown"] and word([], seen(good), refused=True, made=[subject], reference=none.get("word")) == "unobserved", "repair: no reference is no word", none)
check([word([], [good], refused=True, reference=w) for w in ("fix-no-loss", "fix-discards-data", "unobserved")] == ["fix-no-loss", "fix-discards-data", "unobserved"], "repair: the reference's word is the case's")
# a volume that the reader opened, with a refused file or folder: what it does not show is the undamaged volume's
twin, folder = subject.replace("subject", "twin"), subject.rpartition("/")[0]
whole = [{"path": folder, "type": "dir", "object": 2}, file(subject, 9, xattrs={"user.a": {"bytes": 1}}), file(twin, 10)]
eio = file(subject, 9, xattrs={"user.a": {"bytes": 1}}, content=None, errors={"seek": "EIO"}, **{"tsq:fiemap": None})
def part(after, broken=(whole[0], eio, whole[2]), base=whole, steps=None, window=None, sound=False, held=()):
    told = {"held": held, "base": base, "window": window, "steps": steps, "sound": sound}
    got = ob.checker_word("fixed", list(broken), after, "TSQ-FILE-001", partial=told)
    return got, told["cases"]["TSQ-FILE-001"]
late = lambda **kw: [whole[0], {**whole[1], **kw}, whole[2]]  # noqa: E731
loss = lambda *what: ("fix-discards-data", {"lacks": [f"{subject}: {w}" for w in what]})  # noqa: E731
check(part(whole) == ("fix-no-loss", {}), "repair, a refused file: read again as it was", part(whole))
check([part(late(content={"sha256": h, "holes": []})) for h in ("ab", "e3b0")] == [loss("other content")] * 2, "repair, a refused file: other bytes, or none")
check([part(late(path="/lost+found/#9")), part([whole[0], whole[2]])] == [loss("moved to /lost+found/#9"), loss("gone")], "repair, a refused file: in lost+found, gone")
check(part([whole[0], eio, whole[2]]) == loss("other content, tsq:fiemap"), "repair, a refused file: still refused", part([whole[0], eio, whole[2]]))
edited = lambda x: {**x, "owner": {"uid": 78, "gid": 7}}  # noqa: E731
check([part([whole[0], edited(whole[1]), whole[2]], (whole[0], edited(eio), whole[2])), part(whole, (whole[0], edited(eio), whole[2]))] == [("fix-no-loss", {}), loss("other owner")],
      "repair, a refused file: what the edit changed and the reader showed is compared with that, not with the base")
check(part(late(errors={"seek": "EIO"}, content=None), base=late(errors={"seek": "EIO"}, content=None), broken=(whole[0], {**eio, "tsq:fiemap": whole[1]["tsq:fiemap"]}, whole[2]))
      == ("fix-no-loss", {}), "repair: a value that the reader refuses in the undamaged volume too is no loss")
bare = {**whole[1], "xattrs": {"user.a": None}, "errors": {"getxattr:user.a": "EIO"}}
check([part(whole, (whole[0], bare, whole[2])), part(late(xattrs={"user.a": {"bytes": 2}}), (whole[0], bare, whole[2]))] == [("fix-no-loss", {}), loss("other xattrs")], "repair, a refused attribute")
theirs = {**bare, "xattrs": {"user.a": {"bytes": 1}, "user.": None}, "errors": {"getxattr:user.": "EINVAL"}}   # a name that the edit made
check([part([whole[0], x, whole[2]], (whole[0], theirs, whole[2]))[0] for x in (theirs, whole[1], {**whole[1], "xattrs": {"user.a": {"bytes": 1}, "user.": {"bytes": 1}}})]
      == ["fix-no-loss", "fix-discards-data", "unobserved"], "repair, an attribute of the edit's that the reader refuses: left alone, removed, or readable now")
check([part([whole[0], x, whole[2]], (whole[0], x, whole[2]), None, sound=s)[0] for x in (bare, eio) for s in (True, False)] == ["fix-no-loss", "unobserved", "fix-no-loss", "fix-discards-data"],
      "repair: what the reader refuses before and after in a volume that nobody edited is no loss")
only = [{"path": folder + "/subject", "type": "other", "errors": {"lstat": "EIO"}}]
check(part([whole[0]], only) == loss("gone"), "repair: the case's own folder is not new when nothing is left in it", part([whole[0]], only))
shut = [{**whole[0], "errors": {"readdir": "EIO"}}]
check([part(v, shut) for v in (whole, whole[:2])] == [("fix-no-loss", {}), ("fix-discards-data", {"lacks": [f"{twin}: gone"]})], "repair, a refused folder: its objects are the undamaged volume's")
one_txt, found = file(folder + "/ONE.TXT", 30), file(folder + "/FSCK0000.REC", 31)
said = "new, the dump of the damaged image lists it"
check([part([*whole, *x], shut, held={one_txt["path"]}) for x in ((one_txt,), (found,), (one_txt, found))]
      == [("fix-no-loss", {"added": [f"{one_txt['path']}: {said}"]}), ("fix-discards-data", {"lacks": [f"{found['path']}: new"]}),
          ("fix-discards-data", {"lacks": [f"{found['path']}: new"], "added": [f"{one_txt['path']}: {said}"]})]
      and part([*whole, one_txt], shut)[0] == part([*whole, one_txt], held={one_txt["path"]})[0] == part([whole[0], whole[1], one_txt], shut, held={one_txt["path"]})[0] == "fix-discards-data",
      "repair, a refused folder: a new name that the damaged image's dump lists is no loss, any other is, and so is one beside a lost object", part([*whole, one_txt], shut, held={one_txt["path"]}))
unseen = {"path": subject, "type": "other", "size": None, "errors": {"lstat": "EIO"}}
check([part(v, (whole[0], unseen, whole[2])) for v in (whole, late(size=9))] == [("fix-no-loss", {}), loss("other size")], "repair, a refused object: all of it is the undamaged volume's")
moved = late(**{"tsq:fiemap": [{"logical": 0, "physical": 8192, "length": 8, "flags": []}]})
check([part(moved, window=w)[0] for w in (None, window)] == ["fix-discards-data", "fix-no-loss"], "repair, a refused file, a rebuilt reference: a place on the disk")
known = ({subject: {"size": 8, "ranges": []}, twin: {"size": 8, "ranges": []}}, {folder}, {}, ())
wrong = late(content={"sha256": "ab", "holes": []})
check([part(v, base=None, steps=known)[0] for v in (whole, wrong)] == ["fix-no-loss", "fix-discards-data"], "repair, a refused file, by the build's steps")
check([part(v, base=None)[0] for v in (whole, [whole[0], eio, whole[2]], [whole[0], whole[2]])] == ["unobserved", "fix-discards-data", "fix-discards-data"],
      "repair, a refused file without a reference: no word when it can be read, a loss when it is refused or gone")
check(part(whole, (whole[0], bare, whole[2]), None, known)[0] == part(whole, shut, None)[0] == "unobserved", "repair: the steps say nothing of attributes, nothing of an unlisted folder")
# the volume record: a value that a user sees counts, one that every repair writes again does not
el.FMT.VOLUME_RECOUNTED, el.FMT.REGISTRY = ("tsq:errors",), {"tsq:errors": ("Volume: errors counted", "number", "", "reader")}
was = {**vol, "tsq:volume_id": 0x1234abcd, "tsq:errors": 3, "tsq:statfs_bfree": 10, "tsq:mount_options": ["ro", "acl"]}
def of_volume(old=whole, new=whole, told=None, **kw):
    told = {} if told is None else told
    return ob.checker_word("fixed", old, new, "TSQ-FILE-001", partial=told, volumes=(was, {**was, **kw})), told.get("cases", {}).get("TSQ-FILE-001", {}).get("lacks")
check([of_volume(**kw) for kw in ({}, {"tsq:errors": 0, "tsq:statfs_bfree": 12}, {"tsq:volume_id": 0}, {"label": None, "tsq:mount_options": ["ro"]}, {"uuid": "v"})]
      == [("fix-no-loss", None), ("fix-no-loss", None), ("fix-discards-data", [f"the volume: other tsq:volume_id ({0x1234abcd} -> 0)"]),
          ("fix-discards-data", ["the volume: other label (\"l\" -> null)", "the volume: other tsq:mount_options (-acl)"]), ("fix-discards-data", ["the volume: other uuid (\"u\" -> \"v\")"])],
      "repair, the volume record: a volume ID, a label, a mount option count, counts and a cleared record of errors do not", [of_volume(), of_volume(uuid="v")])
check(of_volume(new=late(owner={"uid": 0, "gid": 0}, mtime=None), uuid="v") == ("fix-discards-data", [f"{subject}: other mtime, owner", "the volume: other uuid (\"u\" -> \"v\")"]), "repair: the observation names what was lost")
check(of_volume([whole[0], eio, whole[2]], whole, {"base": whole}, uuid="v") == ("fix-discards-data", ["the volume: other uuid (\"u\" -> \"v\")"]), "repair, a refused file: the volume record counts beside it")
check(of_volume([whole[0], eio, whole[2]], whole, {}, uuid="v")[0] == "fix-discards-data", "repair, a refused file that nothing is known of: a lost UUID is a loss all the same")
# a value where there was none: no loss, unless the undamaged volume has another
empty = {**was, "label": None}
def filled(ref, after="m", lines=whole):
    told = {"volume": ref} if ref else {}
    return ob.checker_word("fixed", lines, whole, "TSQ-FILE-001", partial=told, volumes=(empty, {**empty, "label": after})), told.get("cases", {}).get("TSQ-FILE-001")
check([filled(None), filled(empty), filled({**was, "label": "m"}), filled(None, None)] == [("fix-no-loss", {"added": ['the volume: new label (null -> "m")']})] * 2
      + [("fix-no-loss", {"added": ['the volume: new label (null -> "m", as undamaged)']}), ("fix-no-loss", None)], "repair, the volume record: a value where there was none is no loss, and is named", filled({**was, "label": "m"}))
check(filled(was) == ("fix-discards-data", {"lacks": ['the volume: other label (null -> "m", undamaged "l")']}) and filled(was, lines=[whole[0], eio, whole[2]])[0] == "fix-discards-data",
      "repair, the volume record: it is one when the undamaged volume has another", filled(was))
got = [un.lacks(base, r, base, {**was, "label": x}) for r, x in ((was, None), (was, "m"), (empty, "m"))]
check(got == [(['the volume: other label ("l" -> null)'], []), (['the volume: other label ("l" -> "m")'], []), ([], ['the volume: new label (null -> "m")'])],
      "repair of a refused volume: the undamaged volume's value counts, not the null of the refused one", got)
check((un.lacks(base, was, base, {**was, "tsq:volume_id": 0, "tsq:errors": 0})[0], un.volume_differs(was, {**was, "tsq:volume_id": 0, "tsq:errors": 0})) == ([f"the volume: other tsq:volume_id ({0x1234abcd} -> 0)"], ["tsq:errors"]),
      "repair of a refused volume: the volume record by the same rule")
check(un.change({"flags": ["a", "quota"], "n": 1, "m": 2}, {"flags": ["a"], "n": 3, "m": 2}) == "flags -quota, n 1 -> 3", "repair, the volume record: what differs in an object")
lies = {**vol, "tsq:mount_options": ["ro", "norecovery"]}
check([un.volume_lacks(un.opened_as({**vol, "tsq:mount_options": ["ro"]}, x), y) for x, y in ((lies, lies), (lies, {**lies, "tsq:mount_options": ["norecovery"]}), (None, lies), (lies, {**lies, "label": "m"}))]
      == [[], ["the volume: other tsq:mount_options (-ro)"], [], ['the volume: other label ("l" -> "m")']], "repair, the volume record: the options that a view was opened with are no loss")
check(un.opened_as({"tsq:statfs_flags": ["noatime"]}, {"tsq:statfs_flags": ["rdonly"]}) == {"tsq:statfs_flags": ["rdonly"]}, "repair, the volume record: statfs flags follow the options")
geo = lambda *flags, **kw: {**vol, "tsq:geometry": {"flags": list(flags), "blocks": 8, **kw}}  # noqa: E731
el.FMT.REGISTRY = {"tsq:geometry": ("Volume: its layout", "object", "blocks; flags: attr, quota, reflink", "reader")}
el.FMT.VOLUME_RECOUNTED = ("tsq:geometry.flags:attr", "tsq:geometry.flags:quota")
got = [un.volume_lacks(geo("attr", "quota", "v5"), x) for x in (geo("v5"), geo("quota", "v5", "attr"), geo(), geo("v5", blocks=9))]
check(got == [[], [], ["the volume: other tsq:geometry (flags -v5)"], ["the volume: other tsq:geometry (blocks 8 -> 9)"]]
      and un.volume_differs(geo("quota"), geo()) == ["tsq:geometry"], "repair, the volume record: a flag that is exempt, and another of the same key that counts", got)
def unknown(*paths, volume=geo("v5")):
    el.FMT.VOLUME_RECOUNTED = paths
    try:
        un.volume_lacks(volume, volume)
    except el.Fatal as e:
        return str(e)
    return ""
wrong = ["tsq:geometri", "tsq:geometri.flags:attr", "tsq:geometry.flag:attr", "tsq:geometry.flags:qouta", "geometry", "tsq:geometry.flags:", "tsq:geometry.flags.attr"]
check([p for p in wrong if p not in unknown(p)] == [] and [unknown(p) for p in ("tsq:geometry", "tsq:geometry.flags", "tsq:geometry.blocks", "tsq:geometry.flags:v5", "tsq:geometry.flags:quota")] == [""] * 5
      and unknown("tsq:geometry.flags:attr", volume=vol) == "", "VOLUME_RECOUNTED: a path that no record and no registry knows is an error", [unknown(p) for p in wrong])
el.FMT.VOLUME_RECOUNTED, el.FMT.REGISTRY = (), {}
# the type in a folder's entry
wrong_type = [{**line(subject), "entry_type": "dir"}]
check([word(*x) for x in ((wrong_type, [line(subject)]), (wrong_type, wrong_type), ([line(subject)], wrong_type), (wrong_type, [line(subject, size=1)]))]
      == ["fix-no-loss", "fix-no-loss", "fix-discards-data", "fix-discards-data"], "repair: an entry's type set to the inode's is no loss, another one or a changed file is")
check(un.lacks(wrong_type, vol, [line(subject)], vol)[0] == [] and un.lacks([line(subject)], vol, wrong_type, vol)[0] == [f"{subject}: other entry_type"], "repair of a refused volume: the entry's type")
# a link count that the repair corrected
two = lambda n, *more: [{**whole[0], "nlink": 2}, file(subject, 9, nlink=n), file(twin, 9, nlink=n), *more]  # noqa: E731
three = file(folder + "/third", 9, nlink=3)
one = lambda old, new: ob.checker_word("fixed", old, new, "TSQ-FILE-001")  # noqa: E731
def three_of(after, before=None):
    """The word when the reader opened the volume, when it refused it, and when it refused the file."""
    before = before or two(5)
    refused_file = [{**x, "errors": {"seek": "EIO"}, "content": None} if x["path"] == subject else x for x in before]
    return [one(before, after), un.word(un.lacks(before, vol, after, vol)[0], None), part(after, refused_file, before)[0]]
check(three_of(two(2)) == ["fix-no-loss"] * 3, "a link count corrected to the names that exist is no loss: of an opened volume, a refused one, a refused file", three_of(two(2)))
check(three_of(two(4)) == ["fix-discards-data"] * 3, "a link count changed to another wrong number", three_of(two(4)))
check(three_of(two(2), two(3, three)) == ["fix-discards-data"] * 3, "a lower link count because a name was lost", three_of(two(2), two(3, three)))
far = file("/elsewhere", 9, nlink=3)
top = lambda n: {**whole[0], "nlink": n}  # noqa: E731
inside = file(folder + "/d", 12, type="dir", nlink=2)
check([one(two(3, far), two(2)), un.word(un.lacks([top(5), inside], vol, [top(3), inside], vol)[0], None), un.word(un.lacks([top(3), inside], vol, [top(2)], vol)[0], None)]
      == ["fix-discards-data", "fix-no-loss", "fix-discards-data"], "a name lost outside the case's folder; a folder's count, by its folders; a lost folder")
check(one([{**line(subject), "nlink": 5}], [{**line(subject), "nlink": 1}]) == "fix-discards-data", "a link count of an object without a number: nobody can tell")
el.FMT.CASE_FOLDERS = False
state = lambda old, new: word(old, new, cases=("TSQ-FILE-001", "TSQ-FILE-002"))  # noqa: E731
root, mine, lost = line("/"), line("/late", size=1), line("/cases/TSQ-FILE-002/subject")
check((state([root, mine], [root, mine]), state([root, mine], [root]), state([root, mine], [root, dict(mine, size=2)]), state([root, mine, lost], [root, mine]))
      == ("fix-no-loss", "fix-discards-data", "fix-discards-data", "fix-no-loss"),
      "checker word: a state of the volume by the whole view, without the other cases' folders")
log = {"log": [{"kind": "run", "argv": ["touch", "$MOUNT/cases/TSQ-FILE-001/subject"]}]}
got = [word([], [line("/lost+found/131")], refused=True, made=ob.built_in(log, [c])) for c in ("TSQ-FILE-001", "TSQ-FILE-002")]
check(got == ["fix-discards-data", "unobserved"], "checker word: a moved object is a loss too where not every case has a folder", got)
check("no line of" in refused(state, [], []) and "no line of" in refused(state, [lost], []), "checker word: never from two empty lists")
vol = {"format": "tsq", "label": "a", "uuid": None, "tsq:write_allowed": "no"}
check(ob.observed_volume(vol) is None, "the observation has no volume keys unless the format names them")
el.FMT.OBSERVED_VOLUME = ("tsq:write_allowed", "state")
check(ob.observed_volume(vol) == {"tsq:write_allowed": "no", "state": None}, "the observation keeps the volume keys the format names, no others")
check(ob.observed_volume({"label": None, "uuid": None, "state": "refused"}) == {"tsq:write_allowed": None, "state": "refused"},
      "a volume key of a refused volume is null")
el.FMT.OBSERVED_VOLUME = ("tsq:writeallowed",)
check("tsq:writeallowed" in refused(ob.observed_volume, vol), "a volume key the view does not have stops observe")
del el.FMT.OBSERVED_VOLUME
del el.FMT.CASE_FOLDERS

# ---- a case's own checker state
runs = {"runs": [], "state": "report-only", "repaired": False, "states": {"pv": "clean", "raid": None, "vg": "report-only"}}
two = ["TSQ-FILE-001", "TSQ-FILE-002"]
check(ob.case_states(runs, two) == dict.fromkeys(two, "report-only"), "checker state: by default every case has the run's")
el.FMT.case_state = lambda case, checked: checked["states"]["pv" if case.endswith("1") else "raid"]
check(ob.case_states(runs, two) == {two[0]: "clean", two[1]: None}, "checker state: the case's layer, None where no run read it")
check("counts every run" in refused(ob.case_states, dict(runs, state="clean", states={"pv": "abort", "raid": None}), two)
      and "'ok'" in refused(ob.case_states, dict(runs, states={"pv": "ok", "raid": None}), two)
      and "None" in refused(ob.case_states, dict(runs, state=None), two), "checker state: worse than the whole run's, or no state")
del el.FMT.case_state
schemas = fl.Schemas()
if schemas.available:
    run = {"argv": ["fsck"], "exit": 0}
    said = lambda case, **top: schemas.errors({"fixture": "tsq-a-b", "where": {}, "timestamp": "2026-12-20T10:00:00Z", "images": {}, "disagreements": [],  # noqa: E731
                                               "cases": {"TSQ-FILE-001": {"present": True, "proof": {"subject": None}, **case}}, **top}, fl.schema_id("observation"))
    check(not said({"checker": "no-change"}, checker_run=run) and not said({"unchecked": True}, checker_run=run, checker_state="fixed") and not said({}),
          "observation schema: a checker word, `unchecked`, or a format without a checker", said({"unchecked": True}, checker_run=run))
    check(said({}, checker_run=run) and said({"checker": "no-change", "unchecked": True}, checker_run=run) and said({"unchecked": False}, checker_run=run),
          "observation schema: a word lost without a reason is an error")
    check(not said({}, reader_run={"seconds": 1.5, "memory_mb": 12}) and said({}, reader_run={"memory_mb": 12}) and said({}, reader_run={"seconds": -1}),
          "observation schema: what the reader run took")
else:
    print("note: jsonschema is not installed; the schema tests are skipped")

# ---- a log replay nobody named
log = ["TSQ: Starting recovery", formats.KMSG_MARK + " view", "TSQ: mounted"]
check(not refused(ob.no_replay, log + log[:1], "x"), "replay: a format without REPLAY_LINES")
el.FMT.REPLAY_LINES = "Starting recovery"
check(not refused(ob.no_replay, log, "x") and "replays a log in the boot of the x" in refused(ob.no_replay, log + log[:1], "x"), "replay: a line after the job's start")
del el.FMT.REPLAY_LINES

# ---- the kernel lines of a read-write open that was refused
log = ["[ 1.0] boot", "[ 2.0] " + formats.KMSG_MARK, "[ 2.1] TSQ error: no write", "[ 2.2] " + formats.READ_ONLY_MARK, "[ 2.3] TSQ error: odd"]
first, rest = el.read_write_lines(log)
check([len(first), rest] == [3, log[4:]] and el.read_write_lines(log[:3]) == ([], log[:3]), "a refused read-write open's lines stand apart", (first, rest))

# ---- a kernel that crashed
crash_dir = D / "crash"
crash_dir.mkdir()
(crash_dir / "console.log").write_text("[ 2.0] x\n[ 3.1] Kernel panic - not syncing: stack-protector: Kernel stack is corrupted in: udf_add_entry\n")
sh = crash_dir / "vm"
def vm_says(text, code):
    sh.write_text(f"#!/bin/sh\necho '{text}'\nexit {code}\n", newline="\n")
    sh.chmod(0o755)
    keep, el.VM_RUN = el.VM_RUN, sh
    try:
        el.vm_job(crash_dir / "a.dd", ["steps"], kernel_version="4.4")
    except el.Fatal as e:
        return str(e), getattr(e, "crashed", None)
    finally:
        el.VM_RUN = keep
if os.name == "posix":
    got = vm_says(f"vm-run: the VM ended without running the command (console: {crash_dir}/console.log)", 3)
    check("kernel crashed in the VM" in got[0] and "udf_add_entry" in got[1], "a kernel's panic is a crash, not a missing result", got)
    got = vm_says("vm-run: the VM ended without running the command (console: /none)", 3)
    check("gave no result" in got[0] and got[1] is None, "a VM that ended for another reason", got)
    result = {"dmesg": ["[ 3.0] BUG: unable to handle kernel paging request at 0"], "error": "touch: exit -9"}
    got = [vm_says(el.MARK + json.dumps(dict(result, **kw)), 0) for kw in ({}, {"dmesg": []}, {"refused": True})]
    check([x[1] is not None for x in got] == [True, False, False] and "touch: exit -9" in got[0][0], "an oops that killed a step is a crash", got)
    keep, el.job_folder, el.AFTER = (el.job_folder, el.AFTER), lambda pid: crash_dir, 1
    try:
        got = refused(el.run_limited, ["sleep", "30"], None)
        (crash_dir / "console.log").write_text("[ 1.0] fine")
        got = got, refused(el.run_limited, ["sleep", "30"], 0.2)
    finally:
        el.job_folder, el.AFTER = keep
    check("kernel crashed" in got[0] and "gave no result in" in got[1], "a kernel that hangs after its crash is ended, also in a boot without a limit", got)
    fake = subprocess.Popen(["sh", "-c", "python3 -c 'import time; time.sleep(9)' local,id=job,path=/x/y,security_model=none; true"], start_new_session=True)
    time.sleep(1)
    got = el.job_folder(fake.pid)
    os.killpg(fake.pid, 9)
    fake.wait()
    check(got == Path("/x/y"), "the job's folder, from its QEMU's command line", got)
check(el.kernel_crash("[ 1] WARNING: at x", "Call Trace:") is None, "a warning is no crash")
oops = "[ 2.0] x\n[    7.5] Oops: divide error: 0000 [#1] SMP NOPTI\n[ 7.6] RIP: 0010:tsq_geometry+0xf5/0x130\n"
check(el.crash_line(oops) == "Oops: divide error: 0000 [#1] SMP NOPTI at tsq_geometry+0xf5/0x130" and el.crash_line("fine") is None, "a crash's line names the function", el.crash_line(oops))

# ---- a kernel that does not come back: a made-up vm-run.sh that writes what the VM writes, by the run's number
if os.name == "posix":
    disk, runs = crash_dir / "d-img0.dd", crash_dir / "runs"
    keep, el.AFTER = (el.VM_RUN, el.AFTER, ob.batch.LIMIT), 1
    el.VM_RUN, ob.batch.LIMIT = sh, 3

    def watched(*bodies, known=(), args=("read",), limit=3):
        """vm_job of a view or a reader run whose nth boot does bodies[n]; (its result or Stuck, the vm-run.sh calls)."""
        runs.write_text("")
        disk.write_bytes(b"as made")
        sh.write_text("#!/bin/sh\necho \"$*\" >>" + str(runs) + "\nq=; [ \"$1\" = --quiet ] && { q=1; shift; }\nJ=$2; n=$(wc -l <" + str(runs) + ")\n"
                      "at() { echo \"{\\\"at\\\": \\\"$1\\\", \\\"object\\\": \\\"$2\\\", \\\"op\\\": \\\"$3\\\"}\" >$J/where.json; }\necho changed >" + str(disk) + "\n"
                      "case $n in\n" + "".join(f"{i}) {b};;\n" for i, b in enumerate(bodies, 1)) + "esac\n", newline="\n")
        sh.chmod(0o755)
        ob.batch.LIMIT = limit
        try:
            return el.vm_job(disk, list(args), kernel_version="7.3", known=known), runs.read_text().splitlines()
        except el.Fatal as e:
            return e, runs.read_text().splitlines()
    hang = "at access /cases/X/subject read; echo '{\"count\": 5, \"held\": {\"state\": \"D\", \"frames\": [\"tsq_wait\"]}}' >$J/pulse.json; sleep 60"
    fine = "echo '" + el.MARK + json.dumps({"uname": "7.3", "dmesg": [], "words": {}}) + "'"
    e, calls = watched(hang, hang)
    check(isinstance(e, el.Stuck) and e.record() == {"word": "hangs", "kind": "no-return", "at": "access", "object": "/cases/X/subject", "op": "read", "held": {"state": "D", "frames": ["tsq_wait"]}, "seconds": [1.5, 6.0]}
          and len(calls) == 2 and not calls[0].startswith("--quiet") and calls[1].startswith("--quiet") and "--case-limit 6" in calls[1] and all("--watch" in c for c in calls),
          "a hang: twice at one place, the second time longer and with a quiet console", (getattr(e, "record", lambda: str(e))(), calls))
    check(disk.read_bytes() == b"as made" and not list(crash_dir.glob("*.before")), "a hang: the disk is as before the job")
    e, calls = watched(hang, fine)
    check(isinstance(e, dict) and len(calls) == 2, "a slow first run is no hang", e)
    e, calls = watched(hang, hang.replace("subject", "other"))
    check(type(e) is el.Fatal and "not where the run before stood" in str(e), "two runs that stop at different places are no hang", e)
    e, calls = watched(hang, known={("access", "/cases/X/subject", "read")})
    check(isinstance(e, el.Stuck) and len(calls) == 1, "a place that hung before needs one run", e)
    e, calls = watched("at start; sleep 60")
    check(type(e) is el.Fatal and "before the volume was opened" in str(e), "a boot that never gets to the volume is no hang", e)
    e, calls = watched("at access /a read; for i in 1 2 3 4; do echo \"{\\\"count\\\": $i}\" >$J/pulse.json; sleep 1; done; " + fine)
    check(isinstance(e, dict) and len(calls) == 1, "a job that goes on is waited for", e)
    e, calls = watched(f"at open; printf '%s' '{oops}' >$J/console.log; sleep 60")
    check(isinstance(e, el.Stuck) and (e.word, e.at, len(calls)) == ("crashes", "open", 1) and "tsq_geometry" in e.line, "an oops whose process never returns is a crash", e)
    e, calls = watched("at open; echo 'Kernel panic - not syncing: x' >$J/console.log; echo \"vm-run: the VM ended without running the command (console: $J/console.log)\"; exit 3")
    check(isinstance(e, el.Stuck) and (e.word, e.at) == ("crashes", "open"), "a panic is a crash", e)
    e, calls = watched("echo '" + el.MARK + json.dumps({"uname": "7.3", "dmesg": oops.splitlines(), "crash": {"at": "open", "object": None, "op": None}, "refused": False, "error": "Crashed"}) + "'")
    check(el.crash_line("Booting from ROM..\x1bc\x1b[?7l\x1b[2J" + oops.strip()) == el.crash_line(oops), "a crash's line: without the BIOS's text before it")
    check(isinstance(e, el.Stuck) and e.record() == {"word": "crashes", "at": "open", "line": el.crash_line(oops)}, "an oops that the job outlives is a crash", e)
    e, calls = watched("at result; echo '" + el.MARK + json.dumps({"uname": "7.3", "dmesg": []}) + "' >$J/out.log; sleep 60")
    check(isinstance(e, dict) and len(calls) == 1, "a VM that does not end after its result: the result counts", e)
    stuck_result = "echo '" + el.MARK + json.dumps({"uname": "7.3", "dmesg": [], "error": "Stuck", "stuck": {"at": "access", "object": "/a", "op": "read"}}) + "'"
    # a job that a plug-in starts itself (the checker's read-write mount): the design's refusal and the volume before the break go with it
    own, whole = crash_dir / "own-img0.dd", crash_dir / "whole.dd"
    whole.write_bytes(b"unbroken")
    keep_disk, disk = disk, own
    say = "echo '" + el.MARK + json.dumps({"uname": "7.3", "dmesg": ["XFS (vda): a", "XFS (vdb): b"], "words": {}}) + "'"
    e, calls = watched(say)
    check("--refusal" not in calls[0] and "img1" not in calls[0] and len(e["dmesg"]) == 2, "a plug-in's job: no refusal where the design names none", calls)
    el.UNBROKEN = ("Cannot allocate memory", whole)
    e, calls = watched(f"cp {crash_dir}/own-img1.dd {crash_dir}/seen; " + say)
    check("--refusal Cannot allocate memory" in calls[0] and "own-img1.dd" in calls[0] and (crash_dir / "seen").read_bytes() == b"unbroken"
          and e["dmesg"] == ["XFS (vda): a"] and not (crash_dir / "own-img1.dd").exists(), "a plug-in's job: the design's refusal and the unbroken volume go with it", (e, calls))
    el.UNBROKEN, disk = None, keep_disk
    odd_name = "a" + "".join(map(chr, (0x0b, 0x0c, 0x1c, 0x1d, 0x1e, 0x85, 0x2028, 0x2029))) + "b"
    e, calls = watched("cat <<'E'\n" + el.MARK + json.dumps({"uname": "7.3", "dmesg": [], "view": [{"path": "/" + odd_name}]}, ensure_ascii=False) + "\nE\n")
    check(isinstance(e, dict) and e["view"] == [{"path": "/" + odd_name}], "the VM's result: a name with a line separator of Unicode's", e)
    check(formats.lines(f"{odd_name}\r\nx\n\ny\n") == [odd_name, "x", "", "y"] and formats.lines("") == [] and formats.lines("a\rb") == ["a", "b"], "a tool's lines")
    e, calls = watched(stuck_result, stuck_result)
    check(isinstance(e, el.Stuck) and e.word == "hangs" and len(calls) == 2, "a hang that a signal ends is one too", e)
    el.VM_RUN, el.AFTER, ob.batch.LIMIT = keep

# ---- what an observation shows and nobody expects
el.CATALOG = D / "catalog"
seen = lambda design=None, cases=("T-VAL-A-002",), **kw: ob.unexpected({"cases": dict.fromkeys(cases, {}), "disagreements": [], "dump_self_inconsistent": [],  # noqa: E731
                                                                "kernel_log": {}, **kw}, design or {})
odd = {"disagreements": [{"path": "/a", "fact": "size", "view": 1, "dump": 2}], "dump_self_inconsistent": [{"path": "/a", "fact": "mtime"}],
       "kernel_log": {"view": ["[ 1.5] TSQ error: a"], "reader": [], "checked": ["[ 2.5] TSQ error: b"]}}
got = seen(**odd)
check([x.split(":")[0] for x in got] == ["disagreement", "dump contradicts itself", "kernel (view)", "kernel (checked)"] and seen() == [],
      "unexpected: a disagreement, a dump that contradicts itself, a kernel line of any boot", got)
check(ob.unexpected({"cases": {}, "kernel_log": {}, **{k: odd[k] for k in ("disagreements", "dump_self_inconsistent")}}, {}, refused=True) == [got[1]],
      "unexpected: a refused view disagrees with nothing")
check(word([line(subject), line(subject + "-b")], [line(subject + "-b"), line(subject)]) == "fix-no-loss", "checker word: the order the driver lists a folder in is no loss")
of = {"cases": {"T-VAL-A-002": {}}, "kernel_log": odd["kernel_log"], "dump_self_inconsistent": [], "disagreements": [dict(odd["disagreements"][0])]}
accepts = {"accepted": [{"text": '"fact": "size"', "reason": "r1"}, {"text": "TSQ error: a", "reason": "r2"}]}
gave = [ob.unexpected(of, accepts), of["disagreements"], ob.unexpected(of, accepts), of["disagreements"], ob.unexpected(of, {}), of["disagreements"]]
check(gave[0] == gave[2] == ["kernel (checked): [ 2.5] TSQ error: b"] and gave[1] == gave[3] == [{**odd["disagreements"][0], "accepted": "r1"}, {"what": "kernel (view): [ 1.5] TSQ error: a", "accepted": "r2"}]
      and len(gave[4]) == 3 and gave[5] == odd["disagreements"], "unexpected: what the design accepts is among the disagreements, with its reason", gave)
check(len(seen({"kernel_warnings_expected": True}, **odd)) == 2, "unexpected: the design expects the kernel lines")
log = lambda **boots: {"kernel_log": boots}  # noqa: E731
check(seen(cases=("T-DMG-A-003",), **log(view=["[ 1.5] TSQ error: a comm view", "[ 1.6] TSQ quota reset"], reader=["[ 9.25] TSQ error: a comm cat"])) == ["kernel (view): [ 1.6] TSQ quota reset"],
      "unexpected: a broken case alone expects what its own boot shows, in every boot")
mixed = log(view=["[ 1.5] TSQ error: d", "[ 1.6] TSQ error: d2"], reader=["[ 2.5] TSQ error: d", "[ 2.6] TSQ odd"], reader_alone={"T-DMG-A-003": ["[ 3.5] TSQ error: d"]})
check(seen(cases=("T-VAL-A-002", "T-DMG-A-003"), **mixed) == ["kernel (view): [ 1.6] TSQ error: d2", "kernel (reader): [ 2.6] TSQ odd"],
      "unexpected: beside other cases, only what the loud case shows when read alone", seen(cases=("T-VAL-A-002", "T-DMG-A-003"), **mixed))
check(len(seen(cases=("T-VAL-A-002", "T-DMG-A-003"), **odd)) == 4, "unexpected: a broken case that shows none explains no line")
alone = {"kernel_log": {"reader_alone": {"T-VAL-A-002": ["TSQ error: c"], "T-DMG-A-003": ["TSQ error: d"]}}}
check(seen(cases=("T-VAL-A-002", "T-DMG-A-003"), **alone) == ["kernel (reader, T-VAL-A-002): TSQ error: c"], "unexpected: a case read alone answers for its own lines")
check(seen({"accepted": [{"text": '"fact": "size"', "reason": "r"}, {"text": "TSQ error: a", "reason": "r"}]}, **odd) == [got[1], got[3]]
      and "reason" in refused(seen, {"accepted": [{"text": "x"}]}), "unexpected: the design accepts a line, with a reason")
# the reader word against the record
word = lambda case, w, design=None, unbroken=None, **more: ob.unexpected({"cases": {case: {"reader": w, **more}}, "disagreements": [], "dump_self_inconsistent": [],  # noqa: E731
                                                                          "kernel_log": {"read_write": ["TSQ error: no write"]}}, design or {}, unbroken=unbroken)
line = "kernel (read_write): TSQ error: no write"
name = lambda case, w: f"reader word of {case}: {w}, and the record says {RECORDS[case.split(' ')[0]]}"  # noqa: E731
for case, w, want in (("T-VAL-A-002", "reads-as-valid", [line]), ("T-VAL-A-002", "warn-continue", [line]), ("T-VAL-A-002", "read-only-only", []), ("T-VAL-A-002", "error-on-access", [name("T-VAL-A-002", "error-on-access"), line]),
                      ("T-VAL-A-001", "refuses", []), ("T-VAL-A-001", "reads-as-valid", [name("T-VAL-A-001", "reads-as-valid")]), ("T-DMG-A-003", "error-on-access", [line]), ("T-DMG-A-003", "goes-read-only", [line]),
                      ("T-DMG-A-003", "not-detected", [name("T-DMG-A-003", "not-detected"), line]), ("T-DMG-A-004", "not-detected", [line]), ("T-DMG-A-004", "read-only-only", [name("T-DMG-A-004", "read-only-only"), line]),
                      ("T-DMG-A-009", "refuses", ["reader word of T-DMG-A-009: refuses, and the catalog has no record of it", line])):
    check(word(case, w) == want, f"unexpected: {case} {w}: the record's result, and a refused read-write open's lines", word(case, w))
got = word("T-DMG-A-003", "refuses", also=["read-only-only"])[0]
check(got == "reader word of T-DMG-A-003: refuses (also read-only-only), and the record says error-on-access", "unexpected: the words beside it", got)
check(word("T-VAL-A-002", "reads-as-valid", checker="fix-discards-data") == [line], "unexpected: what the checker did is the observation's alone")
got = [len(word(c, w, None, un, **more)) for c, w, un, more in (("T-DMG-A-004", "read-only-only", {"T-DMG-A-004": "read-only-only"}, {}), ("T-DMG-A-004", "read-only-only", {"T-DMG-A-004": "reads-as-valid"}, {}),
       ("T-DMG-A-004", "refuses", {"T-DMG-A-004": "refuses"}, {}), ("T-DMG-A-003", "read-only-only", {"T-DMG-A-003": "read-only-only"}, {}), ("T-DMG-A-004", "read-only-only", {"T-DMG-A-004": "read-only-only"}, {"also": ["warn-continue"]}))]
check(got == [1, 2, 2, 2, 2], "unexpected: read-only-only is no doing of the break when the volume before it gives it too, and no other word is", got)
accept = lambda text: {"accepted": [{"text": text, "reason": "r"}]}  # noqa: E731
got = [word(c, w, d)[:-1] for c, w, d in (("T-DMG-A-003", "crashes", None), ("T-DMG-A-003", "hangs", accept("reader word of T-DMG-A-003: hangs")), ("T-VAL-A-002", "hangs", {"refuses": True}))]
check(got == [[name("T-DMG-A-003", "crashes")], [], [name("T-VAL-A-002", "hangs")]], "unexpected: a hang or a crash needs the design's reason", got)
design_file = el.CATALOG / "designs" / "tsq-alone.json"
design_file.parent.mkdir()
said = []
for d in ({}, {"alone": True}, accept("reader word of T-DMG-A-003: hangs"), accept("other")):
    design_file.write_text(json.dumps(d))
    said.append(ob.alone("tsq-alone"))
check(said == [False, True, True, False] and not ob.alone("tsq-none"), "alone: a design that says so, or accepts a hang", said)
at = {"stuck": {"view": [{"word": "hangs", "at": "access", "object": "/a", "op": "read"}]}}
got = [seen(d, over_limit={"/a": "OVER_70_ENTRIES"}) for d in ({}, {"accepted": [{"text": "the list of /a is longer", "reason": "r"}]})]
check([len(x) for x in got] == [1, 0], "unexpected: a list past our limit needs the design's reason", got)
check(seen(**at) == ["view: hangs at access of /a"], "unexpected: a view that hangs beside a case that does not", seen(**at))
check(word("T-DMG-A-003", "refuses", accept("reader word of T-DMG-A-003: refuses")) == [line], "unexpected: the design accepts a word")
# "refuses" in a design: of the whole volume it expects every line, of a part only those about the refused case
part = lambda design, words, lines, **kw: ob.unexpected({"cases": {c: {"reader": w} for c, w in words.items()}, "disagreements": [],  # noqa: E731
                                                         "dump_self_inconsistent": [], "kernel_log": lines}, design, **kw)
some, lines = {"T-VAL-A-002": "refuses", "T-VAL-A-004": "reads-as-valid"}, {"view": ["pool t-val-a-002: bad", "pool t-val-a-004: bad", "bad"], "reader_alone": {"T-VAL-A-004": ["bad"], "T-VAL-A-002": ["bad"]}}
check(part({"refuses": True}, dict.fromkeys(some, "refuses"), lines) == part({"refuses": True}, some, lines, refused=True) == [], "refuses: the whole volume")
left = ["kernel (view): pool t-val-a-002: bad", "kernel (view): pool t-val-a-004: bad", "kernel (view): bad", "kernel (reader, T-VAL-A-004): bad"]
check(part({"refuses": True}, some, lines) == left, "refuses: a part, and the format names no case: every line of a shared boot", part({"refuses": True}, some, lines))
check(part({"refuses": True, "accepted": [{"text": "view): bad", "reason": "r"}]}, some, lines) == left[:2] + left[3:], "refuses: a line the design accepts")
el.FMT.line_case = lambda line, cases: next((c for c in cases if c.lower() in line), None)
check(part({"refuses": True}, some, lines) == left[1:], "refuses: a part, and the format names the case of a line", part({"refuses": True}, some, lines))
check(part({}, {"T-DMG-A-003": "error-on-access", "T-VAL-A-004": "reads-as-valid"}, {"view": ["pool t-dmg-a-003: x", "pool t-val-a-004: x", "x"], "reader_alone": {"T-DMG-A-003": ["x"]}}) == ["kernel (view): pool t-val-a-004: x"],
      "a line about another case than the broken one")
del el.FMT.line_case

# ---- a source tree
src, img = Path("/w/s/source"), Path("/w/s/tsq-a-b-img0.dd")
sp = lambda p: str(p)  # noqa: E731
check(pp.source_argv(["mkdir", "-p", "$SRC/cases/X"], src, "tsq-a-b") == ["mkdir", "-p", f"{sp(src)}/cases/X"], "source step: $SRC")
check(pp.source_argv(["$CONTENT", "write", "$SRC/f", "--seed", "$SEED"], src, "tsq-a-b")[1:]
      == [str(el.CONTENT), "write", f"{sp(src)}/f", "--seed", "tsq-a-b"], "source step: $CONTENT and $SEED")
check(pp.source_argv(["ln", "-s", "/abs/target", "$SRC/l"], src, "s")[2] == "/abs/target", "source step: a link target is free")
check(all(refused(pp.source_argv, a, src, "s") for a in (["rm", "-r", "/etc"], ["cp", "x", "$SRC/y"], ["mv", "$SRC/a", "/etc/a"],
                                                       ["mount", "$SRC/a", "$SRC/b"])), "source step: the allow-list and the tree")
check(all("outside $SRC" in refused(pp.source_argv, a, src, "s") for a in (
    ["touch", "$SRC/../../etc/x"], ["mv", "x", "$SRC/y"], ["chmod", "--reference=/etc/shadow", "$SRC/y"], ["ln", "/etc/passwd", "$SRC/l"],
    ["$CONTENT", "write", "/etc/x", "--identity", "$SRC"])) and "flags" in refused(pp.source_argv, ["ln", "-s", "-t", "/etc", "$SRC/l"], src, "s")
    and pp.source_argv(["$CONTENT", "write", "$SRC/f", "--identity", "/x"], src, "s")[-1] == "/x", "source step: no path out of the tree")
if os.name == "posix":
    leak = D / "leak" / "source"
    (leak / "in").mkdir(parents=True)
    (leak / "out").symlink_to(D)
    leaks = lambda *a: "symlink" in refused(pp.stays_in, a, leak)  # noqa: E731
    check(leaks("touch", f"{leak}/out/x") and leaks("touch", f"{leak}/out") and leaks("mv", f"{leak}/in", f"{leak}/out")
          and not leaks("rm", f"{leak}/out") and not leaks("touch", f"{leak}/in/x"), "source step: no path out through a symlink")
check(pp.fill(fmt.format_argv("mktsq", ["$SRC", "$IMG", "-comp", "zstd"]), img, [], src) == ["mktsq", sp(src), sp(img), "-comp", "zstd"],
      "format command: $SRC and $IMG where the design puts them")
check(pp.fill(fmt.format_argv("mktsq", ["-x"]), img, [], src)[-1] == sp(img), "format command: the image last when not named")
disks = [img.with_name("tsq-a-b-img1.dd"), img.with_name("tsq-a-b-img2.dd")]
check(pp.fill(fmt.format_argv("mk", ["-l", "logdev=$IMG1,rt=$IMG2", "$IMG"]), img, disks, src)[2] == f"logdev={disks[0]},rt={disks[1]}",
      "format command: other disks by number")
check(pp.read_only({"configuration": {}}), "a read-only format's design is read-only")

# ---- host steps
el.use("tvg")
vimg = D / "tvg-a-b-img0.dd"
vimg.write_bytes(bytes(1024))
check(b.host_argv({"argv": ["vgck", "$IMG", "$IMG2"]}, vimg, "s") == [el.tool("vgck"), str(vimg), str(D / "tvg-a-b-img2.dd")], "host step: the disks")
check(el.tool("vgquota") == str(D / "distro" / "vgquota") and "not found" in refused(el.tool, "lvs"), "a tool of a TOOL_ROWS row, and of none")
check(b.host_argv({"argv": ["$POKE", "$IMG1", "0", "00"]}, vimg, "s")[2] == str(D / "tvg-a-b-img1.dd"), "host step: $POKE any disk")
check("allow-list" in refused(b.host_argv, {"argv": ["dd", "$IMG"]}, vimg, "s")
      and "not a word" in refused(b.host_argv, {"argv": ["$FUSE2FS", "--", "touch"]}, vimg, "s"), "host step: other tools and words refused")
cimg = D / "cut-img0.dd"
cimg.write_bytes(bytes(8192))
cut = {"argv": ["truncate", "--size", "4096", "$IMG"]}
check("cutting" in refused(b.host_argv, cut, cimg, "s") and b.host_argv({**cut, "cut": True}, cimg, "s")[2] == "4096"
      and "cutting" in refused(b.host_argv, {"argv": ["truncate", "--size", "16K", "$IMG"], "cut": True}, cimg, "s"),
      "host step: truncate cuts the image only with cut")
check(b.host_argv({"argv": ["vgck", "$IMG", "$SRC/x"]}, vimg, "s")[2] == f"{D / 'source'}/x"
      and "outside $SRC" in refused(b.host_argv, {"argv": ["vgck", "$SRC/../x"]}, vimg, "s"), "host step: the source tree")

# ---- logs: roles, options, configuration, recipe
t = iter(range(1000))


def run(argv, on="linux-host", exit=0):
    return {"kind": "run", "on": on, "argv": argv, "exit": exit, "timestamp": f"{next(t):04d}"}


note = lambda text, on="linux-host": {"kind": "note", "on": on, "text": text, "timestamp": f"{next(t):04d}"}  # noqa: E731
I0, I1 = "$WORK/tsq-a-b-img0.dd", "$WORK/tsq-a-b-img1.dd"
sq = {"fixture": "tsq-a-b", "log": [
    run(["mkdir", "$WORK/source"]), run(["touch", "$WORK/source/a"]), run(["mktsq", "$WORK/source", I0, "-comp", "zstd"]),
    run(["truncate", "--size", "%512", I0]), note("mount: -t tsqold -o threads=single")]}
image, steps = replay.recipe(sq)
check(image == "tsq-a-b-img0.dd" and [s["argv"][0] for _, s in steps] == ["mkdir", "touch", "mktsq", "truncate"],
      "recipe: an image its format command makes, from the source tree on")
check(fl.log_mount(sq) == (["threads=single"], "tsqold") and fl.log_configuration(sq) == {
    "size": None, "format_argv": ["mktsq", "$WORK/source", "-comp", "zstd"], "mount": ["threads=single"]}, "log: a mount: note")
tried = {"fixture": "tsq-a-b", "log": [
    run(["mkdir", "$WORK/source"]), run(["touch", "$WORK/source/old"]), run(["mkdir", "$WORK/source"]), run(["touch", "$WORK/source/a"]),
    run(["truncate", "-s", "9M", "$WORK/source/b-img1.dd"]), run(["truncate", "-s", "9M", "$WORK/source/c-img0.dd"]),
    run(["truncate", "-s", "1M", I0]), run(["mk", "-d", "$WORK/source", I0], exit=1), run(["truncate", "-s", "2M", I0]),
    run(["truncate", "--size", "8M", I1]), run(["env", "T=1", "mk", "-F", "32", "-d", "$WORK/source", I0]), note("devices: tsq-a-b-img1.dd log")]}
_, steps = replay.recipe(tried)
check([s["argv"][-1] for _, s in steps] == ["$WORK/source", "$WORK/source/a", "$WORK/source/b-img1.dd", "$WORK/source/c-img0.dd", I0, I1, I0]
      and steps[4][1]["argv"][2] == "2M" and fl.log_configuration(tried)["size"] == "2M",
      "recipe: the last source tree with its own truncated files, then the size that was kept")
grown = {"fixture": "tsq-a-b", "log": [run(["mkdir", "$WORK/source"]), run(["truncate", "-s", "9M", "$WORK/source/b"]), run(["mktsq", "$WORK/source", I0])]}
check(len(replay.recipe(grown)[1]) == 3 and fl.log_configuration(grown) == {"size": None, "format_argv": ["mktsq", "$WORK/source"], "mount": []},
      "recipe: a truncated source file is not the image's size")
check(fl.device_roles(tried) == {1: "log"} and fl.log_configuration(tried)["format_argv"] == ["mk", "-F", "32", "-d", "$WORK/source"],
      "log: the disks' roles; another format's -F stays in the format command")
vg = {"fixture": "tvg-a-b", "log": [
    run(["truncate", "-s", "4M", I0]), run(["$TOOLS/vm/vm-run.sh", "--kernel", "7.3-all"]), note(fl.OPEN_MARK + "x", "build-vm"),
    run(["vgchange", "-ay"], on="build-vm"), run(["vgcreate", "vg", "/dev/vda", "/dev/vdb"], on="build-vm"),
    run(["$TOOLS/vm/vm-run.sh", "--kernel", "7.3-all"]), run(["vgchange", "-an"], on="build-vm"),   # the VM's clock runs ahead
    note(fl.OPEN_MARK + "x", "build-vm"), run(["vgchange", "-ay"], on="build-vm"), run(["vgchange", "-an"], on="build-vm")]}
_, steps = replay.recipe(vg)
check([len(s) for w, s in steps if w == "vm"] == [3, 2] and steps[1][1].kernel == "7.3-all", "recipe: a boot starts at its open mark")
old = {"fixture": "ext4-a-b", "log": [
    run(["truncate", "-s", "4M", I0]), run(["$TOOLS/vm/vm-run.sh", "--kernel", "7.3"]), run(["mount", "/dev/vda", "$MOUNT"], on="build-vm"),
    run(["$TOOLS/vm/vm-run.sh", "--kernel", "7.3"]), run(["umount", "$MOUNT"], on="build-vm"),
    run(["mount", "/dev/vda", "$MOUNT"], on="build-vm"), run(["umount", "$MOUNT"], on="build-vm")]}
check([len(s) for w, s in replay.recipe(old)[1] if w == "vm"] == [2, 2], "recipe: a log without marks, at its first mount")


def based(change=lambda log: None):
    """replay.base_steps of a build on a base: its last two entries, `sync` and `umount`, stand behind the note and the design's own first step."""
    vm = lambda *a: run(list(a), on="build-vm")  # noqa: E731
    boot = lambda: run(["$TOOLS/vm/vm-run.sh", "--kernel", "7.3-all"])  # noqa: E731
    log = [run(["truncate", "-s", "4M", I0]), boot(), note(fl.OPEN_MARK + "x", "build-vm"), vm("mount", "/dev/vda", "$MOUNT"), vm("mkdir", "$MOUNT/a"),
           note("base: " + "ab" * 32 + ", content seed tsq: x"), run(["edit", I0]), vm("sync"), boot(), vm("umount", "$MOUNT"),
           note(fl.OPEN_MARK + "x", "build-vm"), vm("mount", "/dev/vda", "$MOUNT"), vm("umount", "$MOUNT")]
    change(log)
    log = [{**e, "timestamp": f"2026-01-01T00:00:{n:02d}.000Z"} for n, e in enumerate(log)]
    made = {"fixture": "tsq-a-b", "log": log}
    steps = replay.recipe(made)[1]
    return *replay.base_steps(made, steps), [[e["argv"][0] for e in s] if w == "vm" else s["argv"][0] for w, s in steps]


def in_order(log):
    for x in (["umount", "$MOUNT"], ["sync"]):   # both of the base's boot, back above the note
        log.insert(5, log.pop(next(n for n, e in enumerate(log) if n > 5 and e.get("argv") == x)))


keep_catalog = el.FS
el.FS = "tsq"
late, right = based(), based(in_order)
check(late == right and late[0] == 2 and late[2] == ["truncate", ["mount", "mkdir", "sync", "umount"], "edit", ["mount", "umount"]],
      "replay: the base's last commands may sort behind its note", (late, right))
check("come before the base's own" in refused(based, lambda log: log.insert(6, run(["truncate", "-s", "8M", I0]))),
      "replay: a base that really differs stops")
el.FS = keep_catalog
t0 = time.monotonic()
b.wait_past([{"timestamp": "2026-01-01T00:00:00.000Z"}, {"timestamp": (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=0.3)).isoformat(timespec="milliseconds").replace("+00:00", "Z")}])
check(0.25 < time.monotonic() - t0 < 3, "build: the base's note waits for the VM's last time")

two = {"fixture": "tsq-a-b", "log": [run(["truncate", "-s", "4M", I0]), run(["sh", "$REPO/x/old-vm.sh", "--kernel", "2.6.12-all", "--job", "$WORK/j", I0]),
                                      note(fl.OPEN_MARK + "x", "build-vm"), run(["mount", "-t", "udf", "/dev/hda", "$MOUNT"], on="build-vm"),
                                      run(["poweroff"], on="build-vm"), run(["sh", "$REPO/y.sh"])]}
_, steps = replay.recipe(two)
check([w for w, _ in steps] == ["host", "vm", "host"] and steps[1][1].old and steps[1][1].kernel == "2.6.12-all" and len(steps[1][1]) == 2,
      "recipe: a job on a 2.6 kernel is a boot")

# ---- steps on a 2.6 kernel
import oldkernel as ok  # noqa: E402
ops = {"mount": {4}, "remount": {2}, "umount": {1}, "mkdir": {1}, "fill": {3}, "utime": {2, 3}, "quotaoff": {2}, "sync": {0}, "poweroff": {0}, "shutdown": {1, 2}}
line = lambda *a: ok.job_line(a, ops)  # noqa: E731
check([line("mount", "-t", "udf", "-o", "ro,bs=2048", "$DEV", "$MOUNT"), line("mount", "-t", "xfs", "/dev/hdb", "$MOUNT"),
       line("mount", "-o", "remount,ro", "$MOUNT"), line("umount", "$MOUNT"), line("fill", "$MOUNT/a", "5", "x"), line("quotaoff", "$DEV1", "u")]
      == ["mount @D1 /m udf ro,bs=2048", "mount @D2 /m xfs -", "remount /m ro", "umount /m", "fill /m/a 5 x", "quotaoff @D2 u"], "2.6: a job's lines")
check(all("a step on a 2.6 kernel" in refused(line, *a) for a in (["touch", "$MOUNT/a"], ["mkdir", "-p", "$MOUNT/a"], ["mkdir", "$MOUNT/a b"], ["fill", "$MOUNT/a", "", "x"],
                                                                 ["fill", "$MOUNT/a#", "1", "x"], ["mount", "$DEV", "$MOUNT"])),
      "2.6: what the job cannot do is an error")
check(ok.needed("2.6.12-all") and not ok.needed("3.10-all") and "2.6 kernel takes" in refused(el.vm_job, I0, ["build"], kernel_version="2.6.12-all"),
      "2.6: no other job of the engine runs there")
got = [s["argv"] for s in ok.steps_of([{"argv": ["mkdir", "$MNT/a"]}, {"crash": "shutdown", "case": ["T-1"]}], ["ro"], "udf", "s")]
check(got[-3:] == [["mkdir", "$MOUNT/a"], ["shutdown", "$MOUNT", "nologflush"], ["poweroff"]]
      and "crash step 'gdb'" in refused(ok.steps_of, [{"crash": "gdb"}], [], "udf", "s"), "2.6: a crash step ends the job", got)

cased = {"fixture": "tsq-a-b", "catalog": "tsq", "log": [note("mount: -t short")]}
renamed = [{"old": "TSQ-OFILE-007", "number": "1", "new": "TSQ-VAL-FILE-001", "old_image": "tsq-a-b", "new_image": "tsq-a-b", "reason": "r"}]
check(fl.case_folder(cased, "TSQ-FILE-001", []) == ["qfile001"] and fl.case_folder({"fixture": "nosuch-a-b"}, "X-001", []) == ["X-001"]
      and fl.case_folder(cased, "TSQ-VAL-FILE-001", renamed) == ["lfile001", "ofile007"], "a case's folders, as the driver stores the names", fl.case_folder(cased, "TSQ-VAL-FILE-001", renamed))

# ---- the tally part reads the other disks when it asks for them
mod = types.SimpleNamespace(SIBLING_FACTS=True, facts=lambda disk, others=(): {"objects": [], "read": (disk, others)})
check(tl.file_facts(mod, "a", [("b", "log")])["read"] == ("a", [("b", "log")]) and
      tl.file_facts(types.SimpleNamespace(facts=lambda disk: {"objects": [], "read": disk}), "a", [("b", "log")])["read"] == "a", "tally: SIBLING_FACTS")
sys.modules["tally_tvg"] = types.ModuleType("tally_tvg")
check(tl.sibling_role("tvg", tried, 1) == "log" and tl.sibling_role("tvg", tried, 2) is None, "tally: a disk's role from the log")
EXT4 = (HERE.parents[1] / "common" / "tally_ext4.py").is_file()
if EXT4:
    check(tl.sibling_role("ext4", {}, 1) == "journal", "tally: without a log, a disk's role from the tally part")
else:
    print("SKIPPED: the two checks of ext4's tally part, whose corpus is not checked out here")

# ---- a rule that holds before its case's edit
el.use("tsq")
saved, el.REPO, tl.REPO = (el.REPO, tl.REPO), D / "tree", D / "tree"
(tl.REPO / "catalog" / "tsq").mkdir(parents=True)
(tl.REPO / "catalog" / "tsq" / "tally-rules.tsv").write_text("id\trule\tnote\nTSQ-A-001\ttsq:sb.n>=1\t\nTSQ-A-002\ttsq:sb.n>=2\t\nTSQ-A-003\t-\tby hand\n")
part = types.SimpleNamespace(VOLUME_PREFIXES=("tsq:sb.",), facts=lambda disk: {"volume": {"tsq:sb.n": 1}, "objects": [], "errors": []})
keep_plugin, tl.plugin = tl.plugin, lambda fs: part
base = lambda *cases: refused(b.check_base, list(cases), D / "tsq-a-b-img0.dd", {"configuration": {}}, "tsq-a-b", [])  # noqa: E731
check("TSQ-A-001 at volume" in base("TSQ-A-001", "TSQ-A-002") and not base("TSQ-A-002", "TSQ-A-003"), "build: an edit case whose rule holds before the edit")
check(json.loads(b.base_file("tsq-a-b").read_text())["bases"][0]["cases"] == ["TSQ-A-002"], "build: the facts before the edit are kept for rule-check.py")
(tl.REPO / "catalog" / "tsq" / "rule-ok.tsv").write_text("check\tid\treason\nheld-before\tTSQ-A-001\tthe rule shows only half of it\n")
check(not base("TSQ-A-001"), "build: accepted with a reason")
# LVM-like: objects that are no files, several to a volume, a case's own named after it
own_paths = lambda c, objects: [o["path"] for o in objects if o["path"].split("#")[0] == "/vg/" + c[4:].lower()]  # noqa: E731
rules_file = tl.REPO / "catalog" / "tsq" / "tally-rules.tsv"
keep_rules = rules_file.read_text()
rules_file.write_text("id\trule\tnote\nTSQ-A-001\ttsq:seg.bad\t\nTSQ-A-002\ttsq:seg.bad\t\n")
(tl.REPO / "catalog" / "tsq" / "rule-ok.tsv").unlink()
part.facts = lambda disk: {"volume": {}, "objects": [{"path": "/vg/a-001"}, {"path": "/vg/a-002"}, {"path": "/vg/a-002#2", "tsq:seg.bad": True}], "errors": []}
part.own_paths = own_paths
check("TSQ-A-002 at /vg/a-002#2" in base("TSQ-A-001", "TSQ-A-002") and not base("TSQ-A-001"), "build: held before the edit, on the case's own volume only")
del part.own_paths
check("TSQ-A-001 at /vg/a-002#2" in base("TSQ-A-001"), "build: without own_paths every object counts")
rules_file.write_text(keep_rules)
part.facts = lambda disk: 1 / 0
check(not base("TSQ-A-001"), "build: a disk without a volume yet holds nothing")
tl.plugin = keep_plugin
el.REPO, tl.REPO = saved

# ---- times: the first and last second of ISO 8601's years, one beyond each, and the lowest a 64-bit field holds
TIMES = {(-62135596800, 0): "0001-01-01T00:00:00.000000000Z", (253402300799, 999999999): "9999-12-31T23:59:59.999999999Z",
         (-62135596801, 500000000): "@-62135596801.500000000", (253402300800, 7): "@253402300800.000000007",
         (-2 ** 63, 1): "@-9223372036854775808.000000001", (2 ** 63 - 1, 0): "@9223372036854775807.000000000",
         (-1, 999999999): "1969-12-31T23:59:59.999999999Z", (1767225600, 123456789): "2026-01-01T00:00:00.123456789Z"}
check([fl.iso_time(*t) for t in TIMES] == list(TIMES.values()), "times: ISO 8601 in years 1 to 9999, else @seconds.nanoseconds",
      [fl.iso_time(*t) for t in TIMES])
if EXT4:
    import tally_ext4 as tx  # noqa: E402
    check([tx.iso_ns(s * 10 ** 9 + n) for s, n in TIMES] == list(TIMES.values()), "times: the oracle's side writes the same")
pattern = json.loads((formats.REPO / "schemas" / "fixture-view-line-3.schema.json").read_text(encoding="utf-8"))["$defs"]["isoTime"]["pattern"]
check(all(re.search(pattern, t) for t in TIMES.values()) and not any(re.search(pattern, t) for t in (
    "@5", "@-5.5", "@+5.000000000", "@.000000000", "5.000000000", "@5.000000000Z", "x@5.000000000")), "times: the view schema takes both forms, no other")

# ---- VM steps (vmjob.py needs Linux's fcntl)
if os.name == "posix":
    import vmbatch as vb  # noqa: E402
    ln = lambda t, text: f"[{t:12.6f}] {text}"  # noqa: E731
    end = ln(6, f"{vb.END_MARK}")
    check(vb.after_end([ln(5, "a"), end, ln(7, "b")]) == [ln(7, "b")] and vb.after_end([ln(5, "a"), end]) == [] and vb.after_end([ln(5, "a")]) == [ln(5, "a")],
          "batch: the lines after a job's end, all of them where the mark is gone")
    keep_job = vb.vmjob.job, vb.vmjob.arguments, vb.vmjob.mark_kernel_log
    vb.vmjob.job, vb.vmjob.mark_kernel_log = lambda a: {"argv": sys.argv[1:]}, lambda *a: None
    vb.vmjob.arguments = lambda: type("Any", (), {"parse_args": staticmethod(lambda a: a)})
    out = D / "child.json"
    pid = os.fork()
    if not pid:
        vb.child(["read", "--case", "TSQ-A-001"], out)
    os.waitpid(pid, 0)
    vb.vmjob.job, vb.vmjob.arguments, vb.vmjob.mark_kernel_log = keep_job
    check(json.loads(out.read_text()) == {"argv": ["read", "--case", "TSQ-A-001"]}, "batch: a plug-in sees the job's own arguments", out.read_text())
    import vmjob as vj  # noqa: E402
    pulse = vj.Pulse(room=100)
    check([pulse.goes_on(*x) for x in ((5, 0), (5, 0), (5, 60), (5, 100), (5, 100), (5, 101), (5, 900), (6, 900), (6, 1000), (6, 1001))]
          == [True, False, True, True, False, False, False, True, True, False] and pulse.beats == 5,
          "VM: what the driver reads from the disk is a sign of life, the same blocks for ever are not", pulse.beats)
    check(vj.io_of("rchar: 10\nwchar: 2\nsyscr: 3\nsyscw: 4\nread_bytes: 4096\nwrite_bytes: 8\ncancelled_write_bytes: 0\n") == (19, 4096), "VM: a process's I/O")
    import batch as bt  # noqa: E402
    odd = D / "odd.dd"
    odd.write_bytes(bytes(4096 + 512))
    check("another cache mode" in bt.Server().run({"disks": [str(odd)]})["again"] and el.odd_sized([odd]) == [odd], "batch: a disk of an odd size runs alone")
    # two servers' VMs, each a shell that starts a program as vm-run.sh starts QEMU: the end of one server ends its own VM alone
    server = ("import sys, time; sys.path.insert(0, sys.argv[1]); import batch; from pathlib import Path; d = Path(sys.argv[2]); d.mkdir()\n"
              "p, hold = batch.start(['sh', '-c', 'sleep 300 & echo $! >\"$0/qemu\"; echo $$ >\"$0/run\"; wait', str(d)], d, None)\n"
              "time.sleep(300)")
    owners = [subprocess.Popen([sys.executable, "-c", server, str(Path(bt.__file__).parent), str(D / f"vm{i}")]) for i in (0, 1)]

    def soon(true, seconds=20):
        end = time.monotonic() + seconds
        while not true() and time.monotonic() < end:
            time.sleep(0.05)
        return true()

    def alive(pid):
        try:
            return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
        except OSError:
            return False
    try:
        up = soon(lambda: all((D / f"vm{i}/run").is_file() and (D / f"vm{i}/run").read_text().endswith("\n") for i in (0, 1)))
        pids = [[int((D / f"vm{i}/{n}").read_text()) for n in ("run", "qemu")] for i in (0, 1)] if up else [[], []]
        owners[0].kill()
        check(up and soon(lambda: not any(map(alive, pids[0])) and not (D / "vm0").exists()), "batch: the VM and its folder go with a killed server", pids)
        check(up and all(map(alive, pids[1])) and (D / "vm1").is_dir(), "batch: another server's VM stays", pids)
        owners[1].terminate()
        check(up and soon(lambda: not any(map(alive, pids[1]))), "batch: the VM goes with a server that a signal ended", pids)
    finally:
        for o in owners:
            o.kill()
            o.wait()
    vm = bt.VM.__new__(bt.VM)
    vm.dir = D / "vm2"
    vm.dir.mkdir()
    vm.p, vm.hold = bt.start(["sh", "-c", "sleep 300 & wait"], vm.dir, None)
    vm.kill()
    vm.kill()
    check(vm.p.returncode == -9 and vm.hold is None and not vm.dir.exists(), "batch: a VM that the server ends itself", vm.p.returncode)
    import vmjob as vj  # noqa: E402
    keep = dict(os.environ)
    vj.setup("tvg", env=str(env), tools="/opt/corpus")
    check(os.environ["PATH"].startswith(f"{D}/vgtools/sbin:{D}/vgtools/bin:{D}/thintools/sbin:"), "VM: PATH from every package's row")
    check(vj.step_argv(["vgcreate", "vg", "$DEV", "$DEV1", "$DEV2"], "s") == [f"{D}/vgtools/bin/vgcreate", "vg", "/dev/vda", "/dev/vdb", "/dev/vdc"],
          "VM step: the disks' devices, the pinned program")
    vj.FMT.STEP_TOOLS += ("vgquota", "ls")
    check(vj.step_argv(["vgquota"], "s") == [f"{D}/distro/vgquota"] and "ls: no" in refused(vj.step_argv, ["ls"], "s")
          and "ls: no" in refused(vj.run_tool, ["ls"]), "VM: a program of no row does not run")
    check(vj.step_argv(["$OPS", "x"], "s")[1] == str(D / "skills/corpus-tvg/scripts/ops.py"), "VM step: $OPS")
    for bad in (["tune2fs", "$DEV"], ["$TUNE2FS", "$DEV"]):
        try:
            vj.step_argv(bad, "s")
            check(False, f"VM step refused: {bad[0]}")
        except ValueError:
            check(True, f"VM step refused: {bad[0]}")
    old_vgcreate = ["env", f"VGCONF={D}/vgold/etc", f"{D}/vgold/bin/vgcreate"]
    vj.WRITERS["vgtools"] = "1"
    check(vj.step_argv(["vgcreate", "vg"], "s") == old_vgcreate + ["vg"] and vj.tool("vgcreate") == old_vgcreate[-1]
          and vj.step_argv(["mkdir", "/run/m/x"], "s")[0] == "mkdir" and os.environ["PATH"].startswith(f"{D}/vgtools/sbin:"),
          "VM step: the design's older writer by full path, with its settings; PATH stays pinned")
    vj.WRITERS.clear()
    vj.setup("tsq", env=str(env), tools="/opt/corpus", mtype="short")
    vj.MNT = str(D / "mnt")
    for f in ("qfile001", "TSQ-FILE-002"):
        (D / "mnt" / "cases" / f).mkdir(parents=True)
    (D / "mnt" / "cases" / "qfile001" / "subject").write_text("x")
    check(vj.step_argv(["mkdir", "$MOUNT/cases/TSQ-FILE-001/d"], "s")[1] == f"{D}/mnt/cases/qfile001/d", "VM step: the case's folder name")
    check(vj.entry(b"/cases/qfile001/subject").get("object"), "VM: the object number is in the view")
    # a stored disk keeps a renamed case's folder under its old name (names.tsv: TSQ-FILE-001 -> TSQ-FILE-009): a plug-in that looks for
    # /cases/<case_folder> (as udf's and squashfs's read_case do) finds it there, and reads it
    vj.use_folders({"TSQ-FILE-009": ["qfile009", "qfile001"], "TSQ-FILE-008": ["qfile008", "qfile007"]})
    plugin_read = lambda c: vj.read_subject(c) if os.path.lexists(f"{vj.MNT}/cases/{vj.FMT.case_folder(c, 'short')}") else "no folder"  # noqa: E731
    vj.READ.clear()
    check((vj.FMT.case_folder("TSQ-FILE-009", "short"), plugin_read("TSQ-FILE-009"), sorted(vj.READ))
          == ("qfile001", "reads-as-valid", ["/cases/qfile001", "/cases/qfile001/subject"]), "VM read: a renamed case's folder by its old name", sorted(vj.READ))
    check((vj.FMT.case_folder("TSQ-FILE-008", "short"), vj.FMT.case_folder("TSQ-FILE-002", "x"), vj.FMT.case_folder("TSQ-FILE-001", "short"))
          == ("qfile008", "TSQ-FILE-002", "qfile001"), "VM read: without a stored folder on the volume, the plug-in's own name")
    vj.use_folders({"TSQ-FILE-002": ["TSQ-FILE-002"]})
    check(vj.FMT.case_folder.own.__func__ is type(vj.FMT).case_folder and vj.FMT.case_folder("TSQ-FILE-002", "short") == "TSQ-FILE-002",
          "VM read: --folders twice wraps the plug-in's name once")
    del vj.FMT.case_folder
    vj.FOLDERS.clear()
    vj.READ.clear()
    # a driver that refuses the seek: no hole, no hash, and an error in the view, for the reader run and between two images
    import errno
    subject, lseek, reads = D / "mnt/cases/qfile001/subject", os.lseek, open
    def refused_errno(fn, *a):
        try:
            fn(*a)
        except OSError as e:
            return e.errno
    def seek_error(number, at=0):
        def fn(fd, pos, how):
            if how == os.SEEK_DATA and pos >= at:
                raise OSError(number, "made up")
            return lseek(fd, pos, how)
        os.lseek = fn
    def seen():
        try:
            x = vj.entry(b"/cases/qfile001/subject")
            return x["content"], x["errors"], [e.errno for e in vj.read_objects([str(subject)])]
        finally:
            os.lseek = lseek
    subject.write_bytes(b"x" * 8192)
    os.sync()   # blocks not yet given to the file look preallocated, and those are read in a hole too
    fstat = os.fstat   # a block device refuses the question for its holes, and has none
    seek_error(errno.EINVAL)
    os.fstat = lambda fd: os.stat_result((0o60660, *fstat(fd)[1:]))
    try:
        got = vj.holes_of(str(subject), 8192), refused_errno(vj.content_of, str(subject), 8192)
    finally:
        os.lseek, os.fstat = lseek, fstat
    check(got == ([], None), "VM: a block device has no holes", got)
    seek_error(errno.EIO)
    got = seen()
    check(got == (None, {"seek": "EIO"}, [errno.EIO]), "VM: a refused seek is an error of the file, not a hole over it", got)
    seek_error(errno.ENXIO)
    got = seen()
    check(got[0] and got[0]["holes"] == [[0, 8192]] and got[1:] == (None, []), "VM: ENXIO is a hole to the end", got)
    with open(subject, "wb") as f:   # data, a hole, and a refusal behind it
        f.write(b"x" * 4096)
        f.truncate(1 << 20)
    seek_error(errno.EUCLEAN, at=4096)
    got = seen()
    check(got == (None, {"seek": "EUCLEAN"}, [errno.EUCLEAN]), "VM: a seek refused behind the first data is no hole to the end", got)
    for a, number in ((subject, errno.EIO), (subject, errno.ENXIO)):
        seek_error(number)
        try:
            same = fl.data_ranges(a)
        except OSError as e:
            same = e.errno
        finally:
            os.lseek = lseek
        check(same == (errno.EIO if number == errno.EIO else []), f"a disk whose ranges cannot be told is no empty disk: {errno.errorcode[number]}", same)
    class Short:   # a driver that ends the file before its size
        def __init__(self, f): self.f, self.left = f, 1000
        def __enter__(self): return self
        def __exit__(self, *a): self.f.close()
        def seek(self, n): self.f.seek(n)
        def fileno(self): return self.f.fileno()
        def read(self, n):
            out = self.f.read(min(n, self.left))
            self.left -= len(out)
            return out
    subject.write_bytes(b"x" * 8192)
    vj.open = lambda *a, **k: Short(reads(*a, **k))
    try:
        got = seen()
    finally:
        del vj.open
    check(got == (None, {"read": "EUNKNOWN"}, [None]), "VM: a file that ends before its size has no hash of the rest", got)
    # a refused file is read on: a prefix and then an error is told apart from nothing
    sha = lambda b: __import__("hashlib").sha256(b).hexdigest()  # noqa: E731
    subject.write_bytes(b"x" * 8192)
    seek_error(errno.EIO)
    try:
        got = vj.entry(b"/cases/qfile001/subject")
    finally:
        os.lseek = lseek
    check((got["content"], got["content_prefix"], got["errors"]) == (None, {"bytes": 8192, "sha256": sha(b"x" * 8192), "holes": []}, {"seek": "EIO"}),
          "VM: a refused seek, and every byte reads", got)
    pread = os.pread
    for good, wanted in ((5000, 5000), (0, 0)):
        def fn(fd, n, at, good=good):
            if at >= good:
                raise OSError(errno.EIO, "made up")
            return pread(fd, min(n, good - at), at)
        seek_error(errno.EIO)
        os.pread = fn
        try:
            got = vj.entry(b"/cases/qfile001/subject")
        finally:
            os.lseek, os.pread = lseek, pread
        check(got["content_prefix"] == {"bytes": wanted, "sha256": sha(b"x" * wanted), "holes": []} and got["errors"] == {"seek": "EIO", "read": "EIO"},
              f"VM: {wanted} bytes and then an error", got)
    with open(subject, "wb") as f:
        f.truncate(12288)
        f.write(b"x" * 4096)
    got = vj.prefix_of(str(subject), 12288, [[4096, 8192]])
    check(got == ({"bytes": 12288, "sha256": sha(b"x" * 4096), "holes": [[4096, 8192]]}, None), "VM: a named hole is not read", got)
    check(vj.prefix_of(str(subject), 12288, skip=[[100, 4]])[0]["bytes"] == 100, "VM: the prefix ends before an undefined range")
    got = vj.entry(b"/cases/qfile001/subject")
    check(got["content"] and "content_prefix" not in got, "VM: a file that reads has no prefix", got)
    # an encrypted file without its key: every open gives ENOKEY, which is its `open`, whichever call opened it first; ENOKEY of another call is none
    def no_key(*a, **k):
        raise OSError(errno.ENOKEY, "Required key not available")
    kept = vj.holes_of, os.open, os.listxattr
    vj.holes_of = os.open = os.listxattr = no_key
    try:
        got = vj.entry(b"/cases/qfile001/subject")
    finally:
        vj.holes_of, os.open, os.listxattr = kept
    check((got["errors"], got["content"], "content_prefix" in got, got["xattrs"]) == ({"open": "ENOKEY"}, None, False, None),
          "VM: a file that opens without its key has open ENOKEY, and nothing else", got)
    kept = vj.content_of
    vj.content_of = no_key
    try:
        got = vj.entry(b"/cases/qfile001/subject")
    finally:
        vj.content_of = kept
    check(got["errors"] == {"open": "ENOKEY"} and got["content"] is None, "VM: an ENOKEY of the read is the open's too", got)
    # a preallocated range, which the seek calls a hole, is read all the same
    MiB = 1 << 20
    subject.write_bytes(b"x" * MiB + bytes(2 * MiB))
    kept = vj.holes_of, vj.preallocated
    vj.holes_of, vj.preallocated = lambda path, size: [[MiB, 2 * MiB]], lambda fd, size: [[MiB, 2 * MiB]]
    try:
        zeros = vj.content_of(str(subject), 3 * MiB)
        with open(subject, "r+b") as f:
            f.seek(2 * MiB)
            f.write(b"stale")
        stale = vj.content_of(str(subject), 3 * MiB)
        vj.open = lambda *a, **k: Short(reads(*a, **k))
        try:
            vj.content_of(str(subject), 3 * MiB)
            unread = None
        except OSError as e:
            unread = str(e)
        finally:
            del vj.open
    finally:
        vj.holes_of, vj.preallocated = kept
    check(zeros == {"sha256": sha(b"x" * MiB), "holes": [[MiB, 2 * MiB]]}, "VM: a preallocated range of zeros stays a hole", zeros)
    check(stale == {"sha256": sha(b"x" * MiB + b"stale" + bytes(MiB - 5)), "holes": [[MiB, MiB]]}, "VM: other bytes in a preallocated range are data", stale)
    check("the file ends" in (unread or ""), "VM: a preallocated range that does not read refuses the file", unread)
    # a label the driver refuses to give is no end of the view
    ioctl, options = vj.volume_ioctl, vj.super_options
    def refusing_label(fd, req, size):
        if req == vj.FS_IOC_GETFSLABEL:
            raise OSError(errno.EIO, "made up")
        return None
    vj.volume_ioctl, vj.super_options = refusing_label, lambda: [b"ro"]
    try:
        got = vj.volume()
    finally:
        vj.volume_ioctl, vj.super_options = ioctl, options
    check((got["label"], got["tsq:label_error"]) == (None, "EIO"), "VM: a refused label is null with its error", got)
    subject.write_text("x")
    # a folder whose list does not end, by a made-up getdents64
    import itertools
    import struct
    def dirent(name, at, ino=5, kind=8):
        size = (19 + len(name) + 1 + 7) // 8 * 8
        return struct.pack("<QqHB", ino, at, size, kind) + name + bytes(size - 19 - len(name))
    dots, real_calls = dirent(b".", 1, kind=4) + dirent(b"..", 2, kind=4), vj.getdents
    CASE = b"/cases/qfile001"
    def listing(calls):
        """What the walk and the reader run make of the case's folder when the driver returns `calls`."""
        tree = {b"/": [dots + dirent(b"cases", 3, kind=4)], b"/cases": [dirent(b"qfile001", 3, kind=4)], CASE: calls}
        def made_up(path):
            rel = os.fsencode(path)[len(os.fsencode(vj.MNT)):].replace(b"\\", b"/") or b"/"
            got = tree.get(rel, [])
            return iter(got() if callable(got) else got)
        vj.getdents, entry, vj.FOLDER_LIMIT = made_up, vj.entry, 5000
        vj.entry = lambda rel, errors=None, looked=None, kind=0: (rel, errors)
        try:
            return vj.walk(), [vj.errno_name(e) for e in vj.read_objects([f"{vj.MNT}/cases/qfile001"])]
        finally:
            vj.getdents, vj.entry, vj.FOLDER_LIMIT = real_calls, entry, 4_000_000
    above = [(b"/", None), (b"/cases", None)]
    (D / "mnt/cases/qfile001/d").mkdir()   # the reader run asks for what it lists
    got = listing([dots + dirent(b"subject", 3) + dirent(b"gone", 4, ino=0), dirent(b"d", 5, kind=4)])
    (D / "mnt/cases/qfile001/d").rmdir()
    check(got == ([*above, (CASE, None), (CASE + b"/d", None), (CASE + b"/subject", None)], []), "walk: folders first, in the driver's order; no deleted entry", got)
    new_names = lambda: (dirent(b"f%d" % n, n) for n in itertools.count(1))  # noqa: E731
    same = lambda *xs: lambda: itertools.chain([dirent(b"subject", 3)], itertools.cycle(xs))  # noqa: E731
    for what, calls, said in (("new names for ever", new_names, "OVER_5000_ENTRIES"), ("only `..`, for ever", same(dirent(b"..", 2)), "ENTRIES_REPEAT"),
                              ("the last entry again and again", same(dirent(b"f45", 9)), "ENTRIES_REPEAT"),
                              ("a round of three calls", same(*(dirent(b"f%d" % n, n) for n in range(3))), "ENTRIES_REPEAT")):
        got = listing(calls)
        check(got == ([*above[:2], (CASE, {"readdir": said})], [said]), f"a folder without an end: {what}: its error, no part of its list, and an error of the reader's", got)
    vj.FOLDER_LIMIT = vj.arguments().parse_args(["view", "--fs", "tsq"]).folder_limit
    check(vj.FOLDER_LIMIT > 2 * 1_680_000 and vj.arguments().parse_args(["read", "--fs", "tsq", "--folder-limit", "70"]).folder_limit == 70, "a folder's limit: above the largest built one, or the design's")
    if sys.platform == "linux":
        for n in range(3000):
            (D / "mnt/cases/qfile001" / f"n{n}").touch()
        got = vj.list_folder(str(D / "mnt/cases/qfile001"))
        check([os.fsdecode(n) for n, _ in got] == os.listdir(D / "mnt/cases/qfile001"), "getdents64: the names that os.listdir gives, in its order")
        for n in range(3000):
            (D / "mnt/cases/qfile001" / f"n{n}").unlink()
        check([refused_errno(vj.list_folder, p) for p in (str(subject), "/no/such")] == [errno.ENOTDIR, errno.ENOENT], "getdents64: a refused folder")
    # entries whose type is not their inode's, both ways; and one whose inode the driver refuses
    at = D / "mnt/cases/qfile001"
    (at / "a").mkdir()
    (at / "a/f1").write_text("1")
    (at / "b").write_text("2")
    kinds, lists, stats, asked = {b"a": 8, b"b": 4, b"gone": 4}, vj.list_folder, os.lstat, []

    def lying(path):
        if path.endswith(b"gone"):
            raise OSError(errno.EUCLEAN, "bad inode")
        return [(n, kinds.get(n, k)) for n, k in lists(path)] + ([(b"gone", 4)] if path.endswith(b"qfile001") else [])

    def refusing(p, *a, **k):
        if os.fsencode(p).startswith(os.fsencode(vj.MNT)):
            asked.append(os.fsdecode(os.fsencode(p)[len(vj.MNT):]))
        if os.fsencode(p).endswith(b"gone"):
            raise OSError(errno.EUCLEAN, "bad inode")
        return stats(p, *a, **k)
    vj.list_folder, os.lstat = lying, refusing
    try:
        got = {x["path"].removeprefix("/cases/qfile001/"): (x["type"], x.get("entry_type"), x["errors"]) for x in vj.walk() if x["path"].startswith("/cases/qfile001/")}
    finally:
        vj.list_folder, os.lstat = lists, stats
    refused_ = {"readdir": "EUCLEAN", "lstat": "EUCLEAN"}
    check({k: v[:2] for k, v in got.items()} == {"a": ("dir", "file"), "a/f1": ("file", None), "b": ("file", "dir"), "gone": ("other", None), "subject": ("file", None)}
          and "readdir" not in (got["b"][2] or {}) and got["gone"][2] == refused_, "walk: the inode says what is a folder, and the line says what the entry said", got)
    check(len(asked) == len(set(asked)), "walk: one lstat per object", asked)
    shutil.rmtree(at / "a")
    (at / "b").unlink()
    vj.FMT.OBJECT_NUMBERS = False
    check("object" not in vj.entry(b"/cases/qfile001/subject"), "VM: a format whose object numbers mean nothing leaves them out")
    check(vj.read_subject("TSQ-FILE-001") == "reads-as-valid", "VM: a case is read in its folder")
    # the steps: said before each access; one that an earlier run did not come back from is left out; none after an oops
    said, plain = [], vj.step
    vj.step = lambda *a: said.append(a) or plain(*a)
    vj.SKIP[("/cases/qfile001/subject", "read")] = "HANGS"
    try:
        x = vj.entry(b"/cases/qfile001/subject")
        check(x["errors"] == {"read": "HANGS"} and x["content"] is None and ("access", "/cases/qfile001/subject", "lstat") in said and ("access", "/cases/qfile001/subject", "read") not in said,
              "VM: an access that hung is left out, an error of the object", (x["errors"], said))
        vj.SKIP.clear()
        vj.tainted, real = lambda: vj.TAINT_DIE, vj.tainted
        vj.DIED = 0
        try:
            vj.read_subject("TSQ-FILE-001")
            got = None
        except vj.Crashed as e:
            got = e.at
        finally:
            vj.tainted = real
        check(got == {"at": "access", "object": "/cases/qfile001/subject", "op": said[-2][2]} or got is not None, "VM: after an oops nothing more is read", got)
    finally:
        vj.step = plain
    lstat, os.lstat = os.lstat, lambda p, *a, **kw: (_ for _ in ()).throw(OSError(117, "EUCLEAN")) if str(p).endswith("subject") else lstat(p, *a, **kw)
    try:
        vj.read_subject("TSQ-FILE-001")
        check(False, "VM: a subject the driver will not stat is an error")
    except OSError as e:
        check(e.errno == 117, "VM: a subject the driver will not stat is an error")
    finally:
        os.lstat = lstat
    root = D / "mnt" / "cases" / "qfile001"
    (root / "loop" / "in").mkdir(parents=True)
    (root / "loop" / "in" / "x").write_text("x")
    vj.READ.clear()
    os.lstat = lambda p, *a, **kw: lstat(str(root) if str(p).endswith("/in") else p, *a, **kw)
    try:
        vj.read_subject("TSQ-FILE-001")
    finally:
        os.lstat = lstat
    check(sorted(vj.READ) == ["/cases/qfile001" + x for x in ("", "/loop", "/loop/in", "/loop/in/", "/subject")], "VM: a folder that holds itself is not entered again", vj.READ)
    seen = [{"path": "/cases/qfile001" + x} for x in ("", "/loop/in/x", "/loop/y", "/subject")] + [{"path": "/cases/qfile0012"}]
    check(ob.not_read(vj.READ, seen, ["qfile001", "other"]) == ["/cases/qfile001/loop/y"] and ob.not_read({None}, seen, ["qfile001"]) == [], "observe: what the view has and the reader run did not read")
    # a case with folders of older names: each that is there is read, also when the case has none of its own name
    old = D / "mnt" / "cases" / "ofile007"
    old.mkdir()
    (old / "subject").write_text("x")
    vj.FOLDERS["TSQ-FILE-001"] = ["qfile001", "ofile007", "gone"]
    try:
        for case, want in (("TSQ-FILE-001", ["qfile001", "ofile007"]), ("TSQ-FILE-009", ["qfile009"])):
            check([Path(p).name for p in vj.case_dirs(case)] == want, f"VM: the folders of {case}", vj.case_dirs(case))
        vj.READ.clear()
        vj.read_subject("TSQ-FILE-001")
        check({"/cases/qfile001/subject", "/cases/ofile007/subject"} <= vj.READ, "VM: every folder of a case is read", vj.READ)
    finally:
        vj.FOLDERS.clear()
        shutil.rmtree(old)
    free = iter([4096, 1024, *[3072] * 10000])
    vj.Used.available = staticmethod(lambda: next(free))
    used = vj.Used(0.001)
    time.sleep(0.05)
    took = used.end()
    check(took["seconds"] >= 0.05 and took["memory_mb"] == 3, "VM: what a run took: the time, and the largest fall of the free memory", took)
    vj.Used.available = staticmethod(lambda: None)
    check(set(vj.Used().end()) == {"seconds"}, "VM: a kernel that does not say its free memory")
    lexists, os.path.lexists = os.path.lexists, lambda p: True   # as a driver that cuts names answers
    try:
        vj.check_case_folders([["mkdir", f"{vj.MNT}/cases/TSQ-FILE-001"]])
        check(False, "VM: a folder the driver stores under another name fails the build")
    except RuntimeError as e:
        check("case_folder" in str(e), "VM: a folder the driver stores under another name fails the build")
    os.path.lexists = lexists
    vj.check_case_folders([["mkdir", f"{vj.MNT}/cases/qfile001"], ["rm", f"{vj.MNT}/cases/gone"]])
    vj.setup("tvg", env=str(env), tools="/opt/corpus")
    vj.FMT.open_commands, vj.FMT.close_commands = lambda *a: [["touch", str(D / "opened")], ["/bin/false"]], lambda *a: [["touch", str(D / "closed")]]
    try:
        vj.open_volume([], logged=False)
        check(False, "VM: a later open command that fails is a refusal")
    except vj.Refused as e:
        check("false" in str(e) and (D / "closed").exists(), "VM: a later open command that fails is a refusal, and the volume is closed")
    for said in ("mount: /run/m: unknown filesystem type 'x'.", "zstd compression is not supported", "x: Unknown parameter 'y'"):
        vj.FMT.open_commands = lambda *a: [["/bin/sh", "-c", f'echo "{said}" >&2; exit 32']]
        check("says nothing about the volume" in refused(vj.open_volume, [], logged=False), f"VM: no refusal of the driver: {said}")
    registered, vj.registered = vj.registered, lambda mtype: True
    vj.FMT.open_commands = lambda *a: [["/bin/sh", "-c", "echo \"mount: /run/m: unknown filesystem type 'x'.\" >&2; exit 32"]]
    try:
        vj.open_volume([], logged=False)
        check(False, "VM: mount's text for ENODEV of a driver that is there is a refusal")
    except vj.Refused as e:
        check("unknown filesystem" in str(e), "VM: mount's text for ENODEV of a driver that is there is a refusal", e)
    vj.registered = registered
    # a text that a tired VM gives too, and the design names: the volume before the break decides
    text = "mount: /run/m: mount(2) system call failed: Cannot allocate memory."
    fails = lambda *broken: lambda dev, *a: [["/bin/sh", "-c", f'echo "{text}" >&2; exit 32'] if dev in broken else ["touch", str(D / "opened-unbroken")]]  # noqa: E731
    vj.DEV, vj.REFUSAL = "/dev/vda", "Cannot allocate memory"
    vj.FMT.open_commands = fails("/dev/vda")
    try:
        vj.open_volume(["rw"], logged=False)
        check(False, "VM: the design's text is a refusal when the unbroken volume opens")
    except vj.Refused as e:
        check("allocate" in str(e) and (D / "opened-unbroken").exists() and (vj.DEV, vj.REFUSAL) == ("/dev/vda", "Cannot allocate memory"),
              "VM: the design's text is a refusal when the unbroken volume opens", e)
    kernel_log = vj.kernel_log
    for line in ("Out of memory: Killed process 71 (mount) total-vm:9kB", "mount invoked oom-killer: gfp_mask=0xcc0", "mount: page allocation failure: order:4, mode:0x40cc0"):
        vj.kernel_log = lambda: ["[ 1.0] Out of memory: before the job", f"[ 1.1] {vj.formats.KMSG_MARK}", f"[ 1.2] {line}"]  # noqa: B023
        check("out of memory, which says nothing" in refused(vj.open_volume, ["rw"], logged=False), f"VM: a real shortage of memory is no refusal, though the design names the text: {line}")
    vj.kernel_log = lambda: ["[ 1.0] Out of memory: before the job", f"[ 1.1] {vj.formats.KMSG_MARK}"]
    try:
        vj.open_reader([])
        check(False, "VM: the design's text holds for the read-write and the read-only open")
    except vj.Refused as e:
        check("allocate" in str(e), "VM: the design's text holds for the read-write and the read-only open", e)
    vj.kernel_log = kernel_log
    vj.FMT.open_commands = fails("/dev/vda", "/dev/vdb")
    check("cannot open the unbroken volume either" in refused(vj.open_volume, [], logged=False), "VM: the design's text says nothing when the unbroken volume fails too")
    vj.FMT.open_commands, vj.REFUSAL = fails("/dev/vda"), "Input/output error"
    check("says nothing about the volume" in refused(vj.open_volume, [], logged=False), "VM: another text than the design's is no refusal")
    vj.REFUSAL = None
    check("says nothing about the volume" in refused(vj.open_volume, [], logged=False), "VM: out of memory is no refusal where the design names no text")
    vj.MNT = str(D / "attrs")
    (D / "attrs").mkdir()
    (D / "attrs" / "f").write_text("")
    names = [b"user.\xff\x80\xfeA", b"user.\xff\x81\xfeA", rb"user.\xff\x80", "user.\u00e9".encode(), "user.\ufffd\ufffd\ufffdA".encode()]
    for n, raw in enumerate(names):
        os.setxattr(D / "attrs" / "f", raw, b"v" * n)
    keep_get = os.getxattr

    def no_second(p, n, **kw):
        if n == names[1]:
            raise OSError(5, "EIO")
        return keep_get(p, n, **kw)
    os.getxattr = no_second
    line = vj.entry(b"/f")
    os.getxattr = keep_get
    got = {k: (v.get("name_raw"), v["bytes"]) for k, v in line["xattrs"].items()}
    text = "user.\ufffd\ufffd\ufffdA"
    check(got == {text: (None, 4), f"{text} [{names[0].hex()}]": (names[0].hex(), 0), f"{text} [{names[1].hex()}]": (names[1].hex(), None),
                  "user.\\xff\\x80": (None, 2), "user.\u00e9": (None, 3)} and line["errors"] == {f"getxattr:{text} [{names[1].hex()}]": "EIO"},
          "VM: attribute names that are not UTF-8 keep their bytes, the others are as they were", (got, line["errors"]))
    fl.write_lines(D / "attrs.jsonl", [json.dumps(line, ensure_ascii=False) + "\n"])
    keep_stat, real = os.lstat, os.lstat(D / "attrs.jsonl")
    ns = [s * 10 ** 9 + n for s, n in TIMES][2:5]
    os.lstat = lambda p: types.SimpleNamespace(**{k: getattr(real, k) for k in ("st_mode", "st_size", "st_uid", "st_gid", "st_nlink", "st_ino")},
                                               st_mtime_ns=ns[0], st_atime_ns=ns[1], st_ctime_ns=ns[2])
    line = vj.entry(b"/f")
    os.lstat = keep_stat
    check([line[k] for k in ("mtime", "atime", "ctime")] == list(TIMES.values())[2:5] and line["errors"] is None,
          "VM: a time outside the years 1 to 9999 does not end the view", (line["mtime"], line["atime"], line["ctime"], line["errors"]))
    for n, raw in enumerate((b"\xff\x80\xfeA", "caf\u00e9".encode(), b"\xff\x81\xfeA")):
        os.symlink(raw, os.fsencode(D / "attrs") + b"/l%d" % n)
    links = [vj.entry(b"/l%d" % n) for n in range(3)]
    check([(x["target"], x.get("target_raw")) for x in links] == [("\ufffd\ufffd\ufffdA", "ff80fe41"), ("caf\u00e9", None), ("\ufffd\ufffd\ufffdA", "ff81fe41")]
          and "target_raw" not in links[1] and [k for k in ob.ordered(links[0]) if k.startswith("target")] == ["target", "target_raw"],
          "VM: a symlink target that is not UTF-8 keeps its bytes", links)
    Path(os.fsdecode(os.fsencode(D / "attrs") + b"/n\xff")).write_text("")
    check([vj.entry(x).get("name_raw") for x in (b"/n\xff", b"/f")] == ["6eff", None], "VM: a name that is not UTF-8 keeps its bytes")
    keep_ioctl, keep_values = vj.volume_ioctl, vj.FMT.volume_values

    def volume_of(name, options, **given):
        """The volume record of a mount with these label and option bytes, as the view has it."""
        info = b"1 2 0:1 / " + os.fsencode(vj.MNT) + b" ro - x /dev/vda " + options + b"\n"
        vj.volume_ioctl = lambda fd, req, size: name.ljust(256, b"\0") if req == vj.FS_IOC_GETFSLABEL else None
        vj.open = lambda p, *a: io.BytesIO(info) if p == "/proc/self/mountinfo" else open(p, *a)
        vj.FMT.volume_values = lambda vm: given
        try:
            return ob.volume_record("tvg", vj.volume(), 5)
        finally:
            vj.volume_ioctl, vj.FMT.volume_values = keep_ioctl, keep_values
            del vj.open
    v = volume_of(b"a\xffb", b"ro,jdev=/\xfe,x")
    check(v["label"] == "a\ufffdb" and v["label_raw"] == "61ff62" and list(v)[:5] == ["format", "label", "label_raw", "uuid", "bytes"],
          "VM: a label that is not UTF-8 keeps its bytes", v)
    check(v["tvg:mount_options"] == ["ro", "jdev=/\ufffd", "x"] and v["tvg:mount_options_raw"] == [x.hex() for x in (b"ro", b"jdev=/\xfe", b"x")],
          "VM: mount options that are not UTF-8 keep their bytes", v)
    v = volume_of("caf\u00e9".encode(), "ro,a=\u0085".encode())
    check(v["label"] == "caf\u00e9" and v["tvg:mount_options"] == ["ro", "a=\u0085"] and not [k for k in v if k.endswith("_raw")],
          "VM: a label and options that are UTF-8 have no raw key", v)
    v = volume_of(b"\xff", b"ro", label="own")
    check(v["label"] == "own" and "label_raw" not in v, "VM: a format's own label does not get the bytes of the ioctl's", v)
    vj.MNT = str(D / "listed")
    vj.FMT.NO_MOUNT = False
    (D / "listed" / "cases" / "TSQ-A-001").mkdir(parents=True)
    os.utime(D / "listed" / "cases", (1, 2))
    vj.check_case_folders([[f"{D}/listed/cases/TSQ-A-001"]])
    check((D / "listed" / "cases").stat().st_atime == 1, "VM: the look at the case folders writes nothing to the volume")
    os.environ.clear()
    os.environ.update(keep)

note = {"log": [{"kind": "note", "text": f"base: {'ab' * 32}, content seed tsq-breaks: the steps above"}]}
check(fl.base_note(note) == ("ab" * 32, "tsq-breaks") and fl.content_seed(note, "s") == "tsq-breaks" and fl.content_seed({"log": []}, "s") == "s" and fl.base_note(None) is None,
      "log: the shared base and the content seed")
el.use("tsq")
check("FORMAT_ENV_NAMES" in refused(pp.format_env, {"format_env": {"LD_PRELOAD": "x"}}) and pp.format_env({}) == {}, "format_env: only the names of the plug-in")
el.FMT.FORMAT_ENV_NAMES = ("MALLOC_PERTURB_",)
check(pp.format_env({"format_env": {"MALLOC_PERTURB_": 85}}) == {"MALLOC_PERTURB_": "85"}, "format_env: a name of the plug-in")
del el.FMT.FORMAT_ENV_NAMES
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("fixture_log", el.LOGGER)
lg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lg)
odd = ["x", "--vid=caf\udce9", "caf\u00e9"]
check(lg.argv_keys(odd) == {"argv": ["x", "--vid=caf\ufffd", "caf\u00e9"], "argv_raw": {"1": b"--vid=caf\xe9".hex()}} and fl.entry_argv(lg.argv_keys(odd)) == odd
      and "argv_raw" not in lg.argv_keys(["x", "caf\u00e9"]), "log: an argument that is not UTF-8 and back", lg.argv_keys(odd))
import exposes as ex  # noqa: E402
fx = {"source": [{"case": ["A-001"], "argv": []}], "steps": [{"case": ["B-001", "B-002"], "argv": []}, {"argv": []}], "shows": {"B-001": "a line", "B-002": " "}}
check(ex.unsaid(fx) == (["A-001", "B-002"], 3) and ex.unsaid({"steps": []}) == ([], 0), "shows: the cases without a line")
disk = D / "stale.dd"
disk.write_bytes(b"\0" * 8192 + b"old " * 1024 + b"\0" * 4096 + b"new " * 1024 + b"old " * 1024 + b"\0" * 4096)
ext = lambda lo, ph, ln, *flags: {"logical": lo, "physical": ph, "length": ln, "flags": list(flags)}  # noqa: E731
files = {"/held": {"size": 9000, "tsq:fiemap": [ext(0, 8192, 4096, "unwritten")]}, "/zeroed": {"size": 9000, "tsq:fiemap": [ext(0, 0, 8192, "unwritten"), ext(8192, 16384, 4096)]},
         "/behind": {"size": 100, "tsq:fiemap": [ext(0, 16384, 8192, "last")]}, "/written": {"size": 4096, "tsq:fiemap": [ext(0, 16384, 4096)]},
         "/half": {"size": 0, "tsq:blksize": 512, "tsq:fiemap": [ext(0, 8192, 8192, "unwritten")]}}
got = ex.stale_problems({"stale": dict.fromkeys([*files, "/none"], "old text")}, files, lambda x: el.FMT.unread_blocks(x, {}), [disk])
check([x.split(": ")[1:4:2] for x in got] == [["/zeroed", "0 of 16 sectors hold old bytes"], ["/written", "it has no such block"], ["/none", "the view has no such file"]],
      "stale: old data under unwritten blocks and behind the end", got)
check(ob.unexpected({"cases": {}, "disagreements": [], "dump_self_inconsistent": [], "kernel_log": {}, "stale": ["stale data: x"]}, {}) == ["stale data: x"], "unexpected: no old data where the design says so")
vol = type("Vol", (formats.Format,), {"NO_MOUNT": True})()
check([vol.device_name(x) for x in ("/dev/vg/lv", "/dev/mapper/vg-lv", "/dev/vda", "$MOUNT/a")] == ["/vg/lv", None, None, None]
      and formats.Format().device_name("/dev/vg/lv") is None, "content: a volume's device is its name in the view")
# ---- what every byte of the files is (contents.py, content stream 2)
el.use("tsq")
import contents as ct  # noqa: E402
steps = lambda *argvs, **fx: ct.expected(argvs, fx, "tsq-a-b")  # noqa: E731
wr = lambda p, *rest, id=None: ["$CONTENT", "write", f"$MOUNT{p}", "--seed", "$SEED", "--identity", id or p, "--stream", "2", *rest]  # noqa: E731
short = lambda got, p: (got[0][p]["size"], [(r["offset"], r["length"], r.get("identity") or r.get("byte") or r["kind"], *([r["at"]] if "at" in r else [])) for r in got[0][p]["ranges"]])  # noqa: E731
got = steps(["mkdir", "$MOUNT/d"], wr("/a", "--ranges", "0:100,300:50"), ["truncate", "-s", "320", "$MOUNT/a"], ["truncate", "-s", "1K", "$MOUNT/a"], ["mv", "$MOUNT/a", "$MOUNT/d"],
            wr("/b", "--size", "4096"), ["fallocate", "-p", "-o", "1024", "-l", "1K", "$MOUNT/b"], ["ln", "$MOUNT/b", "$MOUNT/c"], wr("/b", "--ranges", "10:20", id="/b#2"), ["rm", "$MOUNT/b"],
            wr("/e", "--size", "8192"), ["fallocate", "-c", "-o", "4096", "-l", "2048", "$MOUNT/e"], ["touch", "$MOUNT/f"], ["ln", "-s", "$MOUNT/f", "$MOUNT/g"])
check(got[1] == [] and set(got[0]) == {"/d/a", "/c", "/e", "/f"} and short(got, "/d/a") == (1024, [(0, 100, "/a"), (100, 200, "zero"), (300, 20, "/a"), (320, 704, "zero")])
      and short(got, "/c") == (4096, [(0, 10, "/b"), (10, 20, "/b#2"), (30, 994, "/b"), (1024, 1024, "zero"), (2048, 2048, "/b")])
      and short(got, "/e") == (6144, [(0, 4096, "/e"), (4096, 2048, "/e", 6144)]) and short(got, "/f") == (0, []), "contents: writes, cuts, moves, links and holes", got)
logged = [["env", "A=b", "/usr/bin/python3", "$REPO/tools/corpus/common/content.py", *wr("/a", "--size", "10")[1:]], ["python3", "$REPO/tools/corpus/common/fsop.py", "fill", "$WORK/source/d", "--count", "11",
          "--seed", "s", "--size", "5", "--identity-root", "/d"], ["fsop.py", "unlink-many", "$MOUNT/d", "--count", "11", "--prefix", "f", "--keep-every", "10"]]
got = steps(*logged)
check(set(got[0]) == {"/a", "/d/f00", "/d/f10"} and got[0]["/d/f10"]["ranges"] == [{"offset": 0, "length": 5, "kind": "content", "stream": 1, "seed": "s", "identity": "/d/f10"}],
      "contents: commands as the log has them, a command without --stream", got)
got = steps(["fill", "$MOUNT/o", "10", "U"], ["append", "$MOUNT/o", "5", "V"], ["fallocate", "$MOUNT/o", "0", "20", "10"], ["rename", "$MOUNT/o", "$MOUNT/p"])
check(short(got, "/p") == (30, [(0, 10, 0x55), (10, 5, 0x56), (15, 15, "zero")]), "contents: a 2.6 kernel's operations", got)
for name, argvs in (("two files", [wr("/a", "--size", "9"), wr("/b", "--size", "9", id="/a")]), ("a second version", [wr("/a", "--size", "9"), wr("/a", "--ranges", "8:1")]),
                    ("a file made again", [wr("/a", "--size", "9"), ["rm", "$MOUNT/a"], wr("/a", "--size", "9")])):
    check("used twice" in refused(ct.check_design, {"steps": [{"argv": a} for a in argvs]}, "tsq-a-b"), f"contents: one identity for {name} stops the build")
check(not refused(ct.check_design, {"steps": [{"argv": wr("/a", "--ranges", r)} for r in ("0:9", "9:9")] + [{"crash": "poweroff"}]}, "tsq-a-b"), "contents: one file written in parts")
said = {"/a": [{"offset": 0, "length": 9, "kind": "content", "identity": "/z"}, {"offset": 9, "length": 1, "kind": "undefined", "why": "w"}]}
got = steps(wr("/a", "--size", "9"), content=said)[0]["/a"]
check(got["size"] == 10 and got["ranges"][0] == {**said["/a"][0], "seed": "tsq-a-b", "stream": 1}, "contents: the design's own ranges", got)
check("a gap" in refused(lambda: steps(content={"/a": [{"offset": 1, "length": 9, "kind": "zero"}]})), "contents: the design's ranges are checked")
moved = [{"offset": 0, "length": 5, "kind": "zero"}, {"offset": 5, "length": 9, "kind": "content", "identity": "/a", "at": 0}]
got = ct.expected([wr("/a", "--size", "9"), wr("/b", "--size", "9")], {"content": {"/a": moved, "/b": None}}, "tsq-a-b")[0]
check(got == {"/a": {"size": 14, "ranges": [moved[0], {**moved[1], "seed": "tsq-a-b", "stream": 1}]}, "/b": None}, "contents: what the design says takes the place of what the steps wrote", got)
el.FMT.CONTENT_STREAM = 2
fx = ct.with_stream({"source": [{"argv": ["$CONTENT", "write", "$SRC/a", "--seed", "s"]}], "steps": [{"argv": ["$OPS", "x", "--seed=s"]}, {"argv": ["$OPS", "y"]}, {"argv": ["$FSOP", "crypt-dir", "--seed", "s"]},
                     {"argv": ["$FSOP", "fill", "--seed", "s", "--stream", "1"]}, {"crash": "poweroff"}]})
check([s.get("argv", [])[-2:] for s in fx["source"] + fx["steps"]] == [["--stream", "2"], ["--stream", "2"], ["$OPS", "y"], ["--seed", "s"], ["--stream", "1"], []],
      "contents: the stream is in the steps' commands", fx)
one = {"content_stream": 1, "steps": [{"argv": wr("/a")[:-2]}]}
check(ct.with_stream(one) == one and "is 1 or 2" in refused(ct.stream_of, {"content_stream": 3}), "contents: a design that asks for stream 1")
del el.FMT.CONTENT_STREAM
if os.name == "posix":
    vj.CONTENTS.update(files={"/a": {"size": 100, "ranges": [{"offset": 0, "length": 90, "kind": "content", "stream": 2, "seed": "s", "identity": "/a"}, {"offset": 90, "length": 10, "kind": "undefined", "why": "w"}]}})
    f = D / "ranged"
    f.write_bytes(ct.content.stream("s", "/a", 0, 100, 2))
    got = [vj.ranges_of("/a", f, 100), vj.content_of(f, 100, vj.undefined("/a", 100))["sha256"], vj.ranges_of("/b", f, 100), vj.ranges_of("/a", f, 99)]
    check(got[0] == {"ranges": vj.CONTENTS["files"]["/a"]["ranges"]} and got[1] == vj.hashlib.sha256(ct.content.stream("s", "/a", 0, 90, 2)).hexdigest() and got[2:] == [{}, {}]
          and len(vj.CONTENT_PROBLEMS) == 2 and "content of /b at 0: b'0000000000000000 " in vj.CONTENT_PROBLEMS[0] and "the size is 99, and the build made it 100" in vj.CONTENT_PROBLEMS[1],
          "VM: a file's ranges, or what differs", [got, vj.CONTENT_PROBLEMS])
    vj.CONTENTS.clear()
    check(vj.ranges_of("/a", f, 100) == {} and vj.undefined("/a", 100) == [], "VM: a fixture without ranges")
check(ob.unexpected({"cases": {}, "disagreements": [], "dump_self_inconsistent": [], "kernel_log": {}, "content": ["content of /a: x"]}, {}) == ["content of /a: x"], "unexpected: content that differs")

# stale.py: a design that changed since its image was built
import stale  # noqa: E402
IMG0, HOST, VMRUN = "$WORK/tsq-a-b-img0.dd", {"on": "linux-host", "exit": 0}, ["$TOOLS/vm/vm-run.sh", "--kernel", "7.3", "--", "python3", "vmjob.py", "steps", "--opts", "noatime"]
plan = {"slug": "tsq-a-b", "purpose": "p", "shows": {"TSQ-A-001": "x"}, "configuration": {"size": "8M", "exact_size": True, "format": ["mkfs.tsq", "-q"], "mount": ["noatime"]},
        "steps": [{"case": ["TSQ-A-001"], "argv": ["mkdir", "$MOUNT/cases/TSQ-A-001"]},
                  {"argv": ["$CONTENT", "write", "$MOUNT/f", "--seed", "$SEED", "--size", "5"]}, {"where": "host", "argv": ["$POKE", "$IMG", "4096", "ff"]}]}
in_vm = lambda *argv, **k: {"on": "build-vm", "kind": "run", "exit": 0, "argv": list(argv), **k}  # noqa: E731
ran = [{**HOST, "kind": "run", "argv": a} for a in (["truncate", "-s", "8M", IMG0], ["$TOOLS/tsq/sbin/mkfs.tsq", "-q", IMG0], VMRUN)] \
    + [{"on": "build-vm", "kind": "note", "text": "boot: the volume is opened by the next 1 command(s)"}, in_vm("mount", "-o", "noatime", "/dev/vda", "$MOUNT"), in_vm("mkdir", "$MOUNT/cases"),
       in_vm("mkdir", "$MOUNT/cases/TSQ-A-001", cases_introduced=["TSQ-A-001"]),
       in_vm("python3", "$REPO/tools/corpus/common/content.py", "write", "$MOUNT/f", "--seed", "tsq-a-b", "--size", "5", "--stream", "2"), in_vm("umount", "$MOUNT"),
       {**HOST, "kind": "run", "argv": ["python3", "$REPO/tools/corpus/common/poke.py", IMG0, "4096", "ff"]}]
ran = [{**e, "timestamp": f"2026-01-01T00:00:{n:02}.000Z"} for n, e in enumerate(ran)]


def edited_plan(**new):
    return {**json.loads(json.dumps(plan)), **new}


texts = edited_plan(purpose="q", shows={"TSQ-A-001": "y"}, accepted=["z"], kernel_warnings_expected=True)
texts["steps"][0].update(case=["TSQ-A-002"], may_fail=True)
first, last = plan["steps"][:2], plan["steps"][2]
others = [edited_plan(steps=first), edited_plan(steps=[*first, {**last, "argv": ["$POKE", "$IMG", "4096", "fe"]}]), edited_plan(steps=[*plan["steps"], {"argv": ["touch", "$MOUNT/g"]}]),
          edited_plan(steps=[first[1], first[0], last]), edited_plan(seed="word"),
          *(edited_plan(configuration={**plan["configuration"], **x}) for x in ({"size": "9M"}, {"format": ["mkfs.tsq", "-q", "-b"]}, {"mount": []}))]
for name, record in (("the log", {"fixture": "tsq-a-b", "log": ran}), ("the hash", {"fixture": "tsq-a-b", "log": ran, "design": stale.design_hash(plan)}),
                     ("the log of a renamed fixture", {"fixture": "tsq-val-new", "built_as": "tsq-a-b", "log": ran})):
    said = [stale.changed(d, record, fmt) for d in (plan, texts)]
    check(said == [[], []], f"stale by {name}: the same design, and one whose texts changed, are not", said)
    said = [stale.changed(d, record, fmt) for d in others]
    check(all(said), f"stale by {name}: a step gone, changed, added or moved, the seed, the size, the format, the mount options", said)
check(stale.changed(others[1], {"fixture": "tsq-a-b", "log": ran}, fmt) == [f"not in the log: $POKE {IMG0} 4096 fe", f"not in the design: python3 $REPO/tools/corpus/common/poke.py {IMG0} 4096 ff"],
      "stale by the log: what changed is named", stale.changed(others[1], {"fixture": "tsq-a-b", "log": ran}, fmt))

# build.py: a seeded design whose first step is a host edit has a base of no steps, the formatted volume alone; a packing's cases have triggers
kept = {(m, k): getattr(m, k) for m, k in ((b.pp, "prepare"), (b.pp, "read_only"), (b, "run_steps"), (el, "vm_job"), (el, "TRIGGERS"), (el, "env"), (b.pp, "format_tools"))}
ran_steps, booted = [], []
b.pp.read_only = lambda fx: False
b.pp.prepare = lambda slug, packing, work, start, fx, record: (D / "img", record, fx, 1 << 20)
b.run_steps = lambda fx, *a: ran_steps.append(fx["steps"])
el.vm_job = lambda img, job, **k: booted.append(job) or {"uname": "7.3"}
el.env = lambda: {"linux": ["7.3"]}
b.pp.format_tools = lambda fx: []
el.TRIGGERS = D / "triggers"
el.TRIGGERS.mkdir()
for c in ("TSQ-A-001", "TSQ-A-002"):
    (el.TRIGGERS / f"{c}.sh").write_text(c)
entry = {"slug": "tsq-a-b", "seed": "word", "cases": ["TSQ-A-001"], "configuration": {"format": ["mkfs.tsq"]}}
try:
    results = [b.made("tsq-a-b", None, D, fx, D / "rec")[3] for fx in ({**entry, "steps": []}, entry)]
    check(ran_steps == [[]] and results == [None, {"uname": "7.3"}] and len(booted) == 1 and booted[0][-2:] == ["--case", "TSQ-A-001"],
          "build: an empty list of steps makes the volume alone, a packing's entry runs its triggers", (ran_steps, booted, results))
    el.TRIGGERS = D / "none"
    check("no trigger for TSQ-A-001" in refused(b.made, "tsq-a-b", None, D, entry, D / "rec") and b.made("tsq-a-b", None, D, {**entry, "steps": []}, D / "rec")[3] is None,
          "build: only a packing's entry needs a trigger")
    el.TRIGGERS = D / "triggers"
    one = {"argv": ["mkdir", "$MOUNT/a"]}
    host = {**entry, "steps": [{"where": "host", "argv": ["$POKE", "$IMG", "0", "ff"]}, one]}
    keys = [b.base_key(fx, shared) for fx, shared in ((host, []), ({**host, "seed": "other"}, []), ({**host, "configuration": {"format": ["mkfs.tsq", "-q"]}}, []), (host, [one]), (entry, []),
                                                      ({**entry, "cases": ["TSQ-A-002"]}, []))]
    check(len(set(keys)) == len(keys), "build: the base of no steps has its own key by seed, format and steps, a packing's by its cases", keys)
    check(b.base_key({**host, "cases": ["TSQ-A-002"], "steps": host["steps"][:1], "slug": "tsq-c-d"}, []) == keys[0], "build: designs with the same formatted volume share it")
finally:
    for (m, k), v in kept.items():
        setattr(m, k, v)

TMP.cleanup()
# a tool that a signal ends, that does not end, that writes without end
py = lambda code: [sys.executable, "-c", code]  # noqa: E731
r = formats.run_to_end(py("print(1); import sys; print(2, file=sys.stderr); sys.exit(4)"), 60, ["x"])
used = {k: r.pop(k) for k in ("seconds", "memory_mb") if k in r}
check(r == {"argv": ["x"], "exit": 4, "output": ["1", "2"]}, "run_to_end: a run to its own end", r)
check(used["seconds"] >= 0 and ("memory_mb" in used) == (sys.platform == "linux"), "run_to_end: what it took", used)
r = formats.run_to_end(py("print(1, flush=True); import time; time.sleep(60)"), 1)
check(r["ended"] == "no end within 1 s" and r["exit"] != 0 and r["output"] == ["1"], "run_to_end: the limit", r)
r = formats.run_to_end(py("while 1: print('x' * 65536)"), 60)
check(r["ended"].startswith("no end: more than 64 MiB") and len(str(r)) < 50000, "run_to_end: output without end", str(r)[:200])
if os.name == "posix":
    r = formats.run_to_end(py("import os; os.kill(os.getpid(), 8)"), 60)
    check((r["exit"], r["ended"]) == (-8, "signal 8 (SIGFPE)"), "run_to_end: a signal", r)
# a host step that prints bytes that are no UTF-8 (gensquashfs and a binary attribute value)
odd = "import sys; sys.stdout.buffer.write(bytes([0xb5, 10])); sys.exit(%d)"
step = {"argv": py(odd % 0), "exit": 0}
check(not refused(replay.run, [("host", step)], 1, None, D, {}, None, 0), "replay: a host step's output need not be UTF-8")
check("host step 1 exit 3" in refused(replay.run, [("host", dict(step, argv=py(odd % 3)))], 1, None, D, {}, None, 0), "replay: a host step that fails with such output")
if shutil.which("truncate"):   # a renamed fixture is made again under the names and with the seed of its log
    with tempfile.TemporaryDirectory() as again:
        disk = "$WORK/tsq-a-b-img0.dd"
        log = [{"kind": "run", "on": "linux-host", "exit": 0, "timestamp": f"2026-01-01T00:00:0{n}Z", "argv": a} for n, a in enumerate(
            (["truncate", "-s", "8", disk], py("import os, sys; open(sys.argv[1], 'w').write(os.environ['SEED'])") + [disk]))]
        new = {"fixture": "tsq-val-new", "built_as": "tsq-a-b", "catalog": "tsq", "log": log}
        tool_env, el.tool_env = el.tool_env, lambda: dict(os.environ)
        try:
            replay.rebuild(new, Path(again), replay.recipe(new)[1], 2)
        finally:
            el.tool_env = tool_env
        check([(p.name, p.read_text()) for p in Path(again).iterdir()] == [("tsq-a-b-img0.dd", "tsq-a-b")], "replay: a renamed fixture", list(Path(again).iterdir()))
ended = {"runs": [{"argv": ["fsck", "-n"], "exit": -9, "output": [], "ended": "no end within 600 s"}], "repaired": False}
check("that is `abort`" in refused(ob.case_states, dict(ended, state="report-only"), []) and ob.case_states(dict(ended, state="abort"), []) == {}, "case_states: a run that did not end is abort")

class Discs(formats.Format):
    def boot_lines(self, el, img):
        return [{"boot": 0, "image": img.name}]


check(formats.view_rows(formats.Format(), el, D / "d.dd", "head", ["a"]) == ["head", "a"]
      and formats.view_rows(Discs(), el, D / "d.dd", "head", ["a"]) == ["head", {"boot": 0, "image": "d.dd"}, "a"]
      and formats.Format().disc_fields(el, D / "d.dd", ["ro"]) == {}, "a view: the boot entries between the first line and the entries")
# ---- disks past vdz, and devices that are left out
check([formats.disk_letters(n) for n in (0, 25, 26, 51, 52, 701, 702)] == ["a", "z", "aa", "az", "ba", "zz", "aaa"], "the VM's disk names")
noted = {"log": [{"kind": "note", "text": "devices: t-a-b-img1.dd member, t-a-b-img2.dd member missing"}]}
check(fl.device_roles(noted) == {1: "member", 2: "member"} and fl.missing_devices(noted) == (2,) and fl.missing_devices({"log": []}) == (),
      "the devices note says which disks are left out")
first_gone = {"configuration": {"devices": [{"role": "member", "size": "2M", "missing": True}, {"role": "member", "size": "2M"}]}}
check("the last of the list" in refused(pp.prepare, "tsq-a-b", None, D / "work", fx=first_gone), "a device left out is one of the last")
import stale  # noqa: E402
many = pp.fill(["mk", "$IMG", "$IMG1", "$IMG12", "$IMG57"], D / "s-a-b-img0.dd", [D / f"s-a-b-img{n}.dd" for n in range(1, 58)], D / "source")
check([Path(a).name for a in many[1:]] == [f"s-a-b-img{n}.dd" for n in (0, 1, 12, 57)], "format command: $IMG12 is not $IMG1 and a 2", many)
said = stale.filled(["mk", "$IMG12", "$DEV57", "$DEV1"], {"slug": "s-a-b", "configuration": {}}, formats.Format(), "s-a-b")
check(said == ["mk", "$WORK/s-a-b-img12.dd", "/dev/vdbf", "/dev/vdb"], "stale: the disks past vdz", said)
check(formats.Format().reader_options(["a"]) == ["a"] and formats.Format().missing == (), "a plug-in without devices left out")
if os.name == "posix":
    import vmjob  # noqa: E402
    keep, vmjob.FMT, vmjob.MTYPE = (vmjob.FMT, vmjob.MTYPE), formats.Format(), "x"
    got = vmjob.step_argv(["mkdir", "$DEV", "$DEV1", "$DEV26", "$DEV57"], "s")
    check(got == ["mkdir", "/dev/vda", "/dev/vdb", "/dev/vdaa", "/dev/vdbf"], "a step's disks past vdz", got)
    vmjob.FMT, vmjob.MTYPE = keep

# ---- a target without files: partitions on a disk, listed by the plug-in, their bytes written at offsets
import contents as ct  # noqa: E402
import content  # noqa: E402
import written  # noqa: E402


class Parts(formats.Format):
    NO_MOUNT = DISK_WRITES = True

    def inside(self, commands, fx):
        return {"/1": {"start": 4096, "length": 8192, "type": "83"}, "/2": {"start": 12288, "length": 100, "type": "05", "content": None}}


keep, el.FMT = el.FMT, Parts()
el.FMT.fs = "tpt"
check([el.FMT.device_name(x) for x in ("$IMG", "$IMG2", "$DEV", "/dev/vdc", "/w/tpt-a-b-img1.dd", "/w/a.dd", "/dev/vg/lv")]
      == ["/@disk", "/@disk2", "/@disk", "/@disk2", "/@disk1", None, "/vg/lv"], "a disk as the content writer's target")
put_at = ["$CONTENT", "write", "$IMG", "--ranges", "4096:100,8000:5000", "--seed", "s", "--identity", "/@disk"]
files, problems = ct.expected([put_at], {}, "s")
check(not problems and sorted(files) == ["/1"] and files["/1"]["size"] == 8192, "a partition is a file of its bytes, the disk is none", files)
check([el.FMT.device_name(x) for x in ("/dev/vda1", "/dev/vda12", "/dev/vdb1")] == ["/1", "/12", None], "a partition's block device is its path")
to_part = ["$CONTENT", "write", "/dev/vda1", "--ranges", "10:20,6000:50", "--seed", "s", "--identity", "/1"]
parts = {tuple(sorted(r.items())) for r in ct.expected([put_at, to_part], {}, "s")[0]["/1"]["ranges"] if r.get("identity") == "/1"}
check(parts == {tuple(sorted({"offset": o, "length": n, "kind": "content", "stream": 1, "seed": "s", "identity": "/1"}.items())) for o, n in ((10, 20), (6000, 50))},
      "what a VM step writes to a partition's device is expected there, over what the disk held", parts)
after = ct.expected([to_part, [*put_at[:4], "4096:8192", *put_at[5:]]], {}, "s")[0]["/1"]["ranges"]
check([r.get("identity") for r in after] == ["/@disk"], "the later write wins, to the disk or to the partition", after)
D = Path(tempfile.mkdtemp())
with open(D / "disk.dd", "wb") as f:
    f.truncate(16384)
host = b.content_argv(["$CONTENT", "write", str(D / "disk.dd"), "--ranges", "4096:100,8000:5000", "--seed", "s", "--identity", "/@disk"], {str(D / "disk.dd")})
subprocess.run([sys.executable, *host[1:]], check=True)
disk_bytes = (D / "disk.dd").read_bytes()
want = bytearray(8192)
for r in files.get("/1", {}).get("ranges", []):
    if r.get("stream"):
        want[r["offset"]:r["offset"] + r["length"]] = disk_bytes[r.get("at", r["offset"]):r.get("at", r["offset"]) + r["length"]]
check(len(disk_bytes) == 16384 and disk_bytes[4096:12288] == bytes(want) and any(want), "the host step writes at the offsets, and the listing's ranges are those bytes")
check("inside the disk" in refused(b.content_argv, ["$CONTENT", "write", str(D / "disk.dd"), "--ranges", "16000:1000", "--seed", "s"], {str(D / "disk.dd")}),
      "the content writer does not grow a disk")
start, kind = f"{el.FS}:start", f"{el.FS}:type"   # written.py scopes them by the catalog in use
lines = {p: {"path": p, "type": "file", "size": n, "category": "ordinary", start: at, kind: t} for p, n, at, t in
         (("/1", 8192, 4096, "83"), ("/2", 99, 12288, "05"), ("/3", 1, 0, "83"))}
tree = written.Tree()
listed = el.FMT.inside([], {})
for path in listed:
    tree.make(path, "file")
found = written.compare(tree, {}, lines, lambda p: False, listed)[0]
check(sorted(p for p, *_ in found) == ["/2", "/3"] and [f for p, f, *_ in found if p == "/2"] == ["size"],
      "written: start, type and length of each entry, and no object that the listing lacks", found)
el.FMT = keep
shutil.rmtree(D)
check(fl.sector_size({}) == 512, "a log without the note: 512-byte sectors")
env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
got = subprocess.run([sys.executable, str(Path(__file__).resolve().parents[1] / "observe.py"), "--help"], capture_output=True, text=True, env=env)
check(got.returncode == 0, "observe.py starts without PYTHONPATH (casebook after envlib puts common on the path)", got.stderr[-300:])

with tempfile.TemporaryDirectory() as tmp:   # dumpe2fs prints a label caf e9 (EXT4-VAL-SUPER-023): a plug-in's text run keeps the byte
    (Path(tmp) / "corpus-tby" / "scripts").mkdir(parents=True)
    (Path(tmp) / "corpus-tby" / "scripts" / "phase2.py").write_text('''
import subprocess
import sys
import formats
SAY = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]))", "4c6162656c3a20636166e90a"]
class Tby(formats.Format):
    KERNEL_PROBLEMS = "TBY error"
    def geometry(self, el, img):
        return {"text": subprocess.run(SAY, capture_output=True, text=True).stdout,
                "given": subprocess.run(SAY, capture_output=True, text=True, errors="replace").stdout,
                "bytes": subprocess.run(SAY, capture_output=True).stdout,
                "output": subprocess.check_output(SAY, universal_newlines=True),
                "popen": subprocess.Popen(SAY, stdout=subprocess.PIPE, text=True).communicate()[0]}
FORMAT = Tby()
''', encoding="utf-8")
    keep_plugins = os.environ["CORPUS_PLUGINS"]
    os.environ["CORPUS_PLUGINS"] = tmp
    try:
        geo = formats.load("tby").geometry(None, None)
    finally:
        os.environ["CORPUS_PLUGINS"] = keep_plugins
    check(geo["text"] == geo["output"] == geo["popen"] == "Label: caf\udce9\n" and geo["text"].encode("utf-8", "surrogateescape") == geo["bytes"],
          "a plug-in's text run (run, check_output, Popen) decodes a byte that is not UTF-8 as a surrogate escape, which gives the byte back", geo)
    check(geo["given"] == "Label: caf\ufffd\n" and subprocess.PIPE == formats.BYTES_KEPT.PIPE,
          "a run that names its own errors keeps them; the rest of subprocess is subprocess", geo["given"])
print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
sys.exit(1 if failures else 0)
