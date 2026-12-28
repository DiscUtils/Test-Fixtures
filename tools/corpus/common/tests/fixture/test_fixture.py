#!/usr/bin/env python3
"""Tests for new-fixture.py, fixture-log.py (and .ps1), lint-fixture.py, compare.py, prove.py, verify-manifest.py and the sidecar
schema helper (fixturelib.Schemas, validate_written) (fixture.md).
Each test builds a throw-away repository in a temp folder: images/ext4/ with a small good fixture (its image in a temp image
store, CORPUS_IMAGE_STORE), catalog/ext4/ with a rules.md registry. The schemas are schemas/ of this checkout; the template is
.claude/skills/_shared/fixture-template.
Run: python tools/corpus/common/tests/fixture/test_fixture.py [PART...]   (stdlib only; exit 1 on a failed expectation)
Without a name, the parts run side by side, four at a time, each in a process of its own. A tool's first run in a part is a process, as a user
starts it; later ones run its main in this process (py)."""
import struct
import contextlib
import hashlib
import io
import json
import locale
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMON = HERE.parent.parent
REPO = COMMON.parent.parent.parent
STUB = None if (COMMON / "tally_ext4.py").is_file() else tempfile.TemporaryDirectory()
if STUB:   # ext4 is the example format; where its corpus is not checked out, a stub stands for its tally part
    (Path(STUB.name) / "tally_ext4.py").write_text('VOLUME_PREFIXES = ("ext4:sb.",)\n', encoding="utf-8")
    sys.path.insert(0, STUB.name)
    os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [STUB.name, os.environ.get("PYTHONPATH")]))
sys.path.insert(0, str(COMMON))
import fixturelib as fl  # noqa: E402

NEW = COMMON / "new-fixture.py"
LOG = COMMON / "fixture-log.py"
LOGPS = COMMON / "fixture-log.ps1"
LINT = COMMON / "lint-fixture.py"
COMPARE = COMMON / "compare.py"
VERIFY = COMMON / "verify-manifest.py"
PUBLISH = COMMON / "publish.py"
FETCH = COMMON / "fetch.py"

SLUG = "ext4-4k-kitchen"
IMG = SLUG + "-img0.vhdx"
VHDX = b"vhdxfile"   # a store file starts with the VHDX signature
VIEW = SLUG + ".view.jsonl"
DUMP = SLUG + ".dump.txt"
CASE = "EXT4-EXTENTS-003"

checks = 0
failures = 0


def spec_file(name):
    """A shared spec file of the skills (.claude/skills/_shared/<name>; `--shared DIR` or $CORPUS_SHARED: a staged copy)."""
    given = sys.argv[sys.argv.index("--shared") + 1] if "--shared" in sys.argv[:-1] else os.environ.get("CORPUS_SHARED")
    path = Path(given or REPO / ".claude" / "skills" / "_shared") / name
    if path.exists():
        return path
    raise SystemExit(f"cannot find {name}")


os.environ[fl.IMAGE_STORE_ENV] = str(Path(tempfile.gettempdir()) / "fixture-test-no-store")  # never the real store
SCHEMAS = REPO / "schemas"
TEMPLATE = spec_file("fixture-template")
HAVE_JSONSCHEMA = fl.Schemas().available


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def use_store(tmp):
    """Point the image store (CORPUS_IMAGE_STORE, inherited by the tools run) at <tmp>/store; returns the store root."""
    store = Path(tmp) / "store"
    os.environ[fl.IMAGE_STORE_ENV] = str(store)
    return store


STARTED = {LOG}   # tools that ran as a process of their own already; the logger always does: it starts watchers and signals them


def py(tool, *args):
    """(exit code, stdout, stderr) of a tool. Its first run is `python -I <tool>`, which shows that it finds its own imports; a later one executes the
    file again as __main__ in this process, with the exit code and the text encoding a process would have."""
    if tool == LOG or tool not in STARTED:
        STARTED.add(tool)
        p = subprocess.run([sys.executable, *([] if STUB else ["-I"]), str(tool), *map(str, args)], capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr
    enc = locale.getpreferredencoding(False)
    out, err = (io.TextIOWrapper(io.BytesIO(), encoding=enc, errors=e) for e in ("strict", "backslashreplace"))
    argv, path, code = sys.argv, sys.path[:], 0
    sys.argv = [str(tool), *map(str, args)]
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                runpy.run_path(str(tool), run_name="__main__")
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
                if code == 1 and not isinstance(e.code, int):
                    print(e.code, file=sys.stderr)
            except Exception:
                traceback.print_exc()
                code = 1
    finally:
        sys.argv, sys.path[:] = argv, path
    texts = []
    for f in (out, err):
        f.flush()
        texts.append(f.buffer.getvalue().decode(enc).replace("\r\n", "\n"))
    return code, *texts


def codes(out):
    return sorted({m.group(1) for m in re.finditer(r"^\S+ \[([a-z0-9-]+)\]", out, re.M)})


# ---- a good fixture --------------------------------------------------------------------------------------------------------


RULES = """# rules

## 8. Scoped view keys

| Key | Meaning | Kind | Encoding | Source |
|---|---|---|---|---|
| `ext4:block_size` | block size | `number` | bytes | reader |
| `ext4:features` | feature names | `named` | list of names | `dump` |
| `ext4:flags` | inode flags | named | list of names, `unknown_0x...` | dump |

## 9. Next
| `ext4:other` | not part of the table | named | x | reader |
"""


def entry_line(path, type_, **kw):
    """A view entry line with every key of the good fixture's view: a key that does not apply is null (fixture.md section 4)."""
    line = {"path": path, "type": type_, "size": None, "mode_octal": None, "owner": {"uid": 0, "gid": 0}, "nlink": 1,
            "object": None, "mtime": "2026-01-01T00:00:00.000000000Z", "xattrs": None, "target": None, "content": None,
            "category": "ordinary", "ext4:flags": ["extents"]}
    line.update(kw)
    return line


VIEW_LINES = [
    {"fixture": SLUG, "volume": {"format": "ext4", "label": "kitchen", "uuid": None, "bytes": 512, "sector_size": 512,
                "ext4:block_size": 4096, "ext4:features": ["extent", "64bit"]}},
    entry_line("/", "dir", mode_octal="040755", nlink=2, object=2, category="driver-created"),
    entry_line("/a", "file", size=3, mode_octal="0100644", object=12,
               content={"sha256": "0" * 64, "holes": []}, **{"ext4:flags": ["extents", "unknown_0x0400"]}),
    entry_line("/b", "symlink", size=1, mode_octal="0120777", object=13, target="a"),
]
CASE_RULES = f"id\trule\tnote\n{CASE}\text4:inode.type=file & ext4:inode.flag.extents\t\n"


def keys_file(slug, seed):
    """A keys file of fixture `slug` with the keys fsop.py derives from `seed`."""
    sys.path.insert(0, str(COMMON))
    import fsop
    return {"$schema": fl.schema_ref("keys"), "fixture": slug, "catalog": "ext4", "seed": seed,
            "keys": [dict(k, directories=["/a"]) for k in fsop.crypt_keys(seed)]}


class Fx:
    def __init__(self, tmp, slug=SLUG):
        self.root = Path(tmp) / "r"
        self.slug = slug
        self.folder = self.root / "images" / "ext4"
        self.folder.mkdir(parents=True)
        self.store = use_store(tmp) / "ext4"   # the images live in the image store, not beside the sidecars
        self.store.mkdir(parents=True)
        (self.root / "catalog" / "ext4").mkdir(parents=True)
        (self.root / "catalog" / "ext4" / "rules.md").write_text(RULES, encoding="utf-8")
        (self.root / "catalog" / "ext4" / "case-rules.tsv").write_text(CASE_RULES, encoding="utf-8")
        self.img = VHDX + b"A" * 504
        (self.store / IMG).write_bytes(self.img)
        self.write(VIEW, "".join(json.dumps(o) + "\n" for o in VIEW_LINES))
        self.write(DUMP, f"# fixture: {slug}\n$ debugfs -R 'stat /a' x.dd\nInode: 12\n"
                         "Level Entries       Logical      Physical Length Flags\n")
        self.write(slug + ".readme.md", "# x\n\nThe kitchen fixture.\n")

        self.json(slug + ".build.json", {
            "$schema": fl.schema_ref("build"), "fixture": slug, "catalog": "ext4",
            "dependencies": [{"name": "e2fsprogs", "version": "1.47.4", "pin": "v1.47.4", "role": "format-tool"},
                             {"name": "linux", "version": "v7.3", "pin": "lkl v7.3", "role": "driver"}],
            "log": [{"timestamp": "2026-12-20T09:40:01.000Z", "on": "linux-host", "kind": "run", "argv": ["truncate", "-s", "64M", "$WORK/" + IMG],
                     "exit": 0, "ended": "2026-12-20T09:40:01.010Z"},
                    {"timestamp": "2026-12-20T09:40:01.120Z", "on": "linux-host", "kind": "run",
                     "argv": ["$TOOLS/e2fsprogs-1.47.4/sbin/mkfs.ext4", "-b", "4096", "-I", "256", "$WORK/" + IMG],
                     "exit": 0, "ended": "2026-12-20T09:40:01.410Z", "cases_introduced": [CASE]},
                    {"timestamp": "2026-12-20T09:40:02.000Z", "on": "build-vm", "kind": "run",
                     "argv": ["mount", "-t", "ext4", "-o", "user_xattr", "/dev/vda", "$MOUNT"], "exit": 0, "ended": "2026-12-20T09:40:02.050Z"}]})
        self.json(slug + ".tally.json", {
            "$schema": fl.schema_ref("tally"), "fixture": slug, "catalog": "ext4",
            "images": [{"file": IMG, "role": "image", "tallied": True, "volume": {"ext4:sb.feature.extent": True},
                        "objects": {"/a": {"ext4:inode.type": "file", "ext4:inode.flag.extents": True}}, "errors": []}],
            "cases": {CASE: {"at": "/a", "count": 1, "proof": {"contains": ["Level Entries"], "fields": ["ext4:flags"]}}}})
        self.json(slug + ".manifest.json", {
            "$schema": fl.schema_ref("manifest"), "fixture": slug, "catalog": "ext4",
            "images": [{"file": IMG, "role": "image", "container": "vhdx", "bytes": 512, "sha256": sha(self.img)}],
            "views": [fl.file_entry(self.p(VIEW), driver="linux", mount=["ro", "noload"])],
            "dumps": [fl.file_entry(self.p(DUMP), tool="e2fsprogs")],
            "tally": [fl.file_entry(self.p(slug + ".tally.json"))],
            "dependencies": [{"name": "e2fsprogs", "version": "1.47.4", "pin": "v1.47.4", "role": "dump-tool"},
                             {"name": "linux", "version": "7.3.0", "pin": "v7.3", "role": "driver"}]})
    def p(self, name):
        return self.folder / name

    def write(self, name, text):
        self.p(name).write_text(text, encoding="utf-8", newline="\n")
        if not name.endswith(".manifest.json"):   # a file rewritten after the manifest keeps the manifest right
            fl.refresh_manifest_hashes(self.p(self.slug + ".manifest.json"))

    def json(self, name, obj):
        self.write(name, json.dumps(obj, indent=2) + "\n")

    def edit(self, name, fn):
        o = json.loads(self.p(name).read_text(encoding="utf-8"))
        fn(o)
        self.json(name, o)

    def view_lines(self, fn):
        lines = [json.loads(l) for l in self.p(VIEW).read_text(encoding="utf-8").splitlines()]
        r = fn(lines)
        self.write(VIEW, "".join(json.dumps(o) + "\n" for o in (lines if r is None else r)))

    def lint(self, *extra, target=None):
        return py(LINT, target or self.folder, "--root", self.root, "--schemas", SCHEMAS, "--verbose", *extra)


# ---- new-fixture.py --------------------------------------------------------------------------------------------------------

def test_new_fixture():
    for slug, ok in (("ext4-4k-kitchen", True), ("ext4-1k-bigalloc-dirty-journal", True), ("ext4-4k", False),
                     ("ext4", False), ("EXT4-4k-kitchen", False), ("xfs-4k-kitchen", False), ("ext4-4k-kitch_en", False),
                     ("ext4--kitchen", False), ("ext4-" + "a" * 36 + "-b", False), ("ext4-4k-" + "a" * 32, True),
                     ("ext4-4k-" + "a" * 33, False)):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = py(NEW, "ext4", slug, "--root", tmp, "--template", TEMPLATE)
            check(f"new-fixture slug {slug!r} {'accepted' if ok else 'rejected'}", (code == 0) == ok and (code in (0, 1)), out + err)
            check(f"new-fixture slug {slug!r} prints one line", len(out.splitlines()) == 1, out)
    with tempfile.TemporaryDirectory() as tmp:
        code, out, err = py(NEW, "ext4", SLUG, "--root", tmp, "--template", TEMPLATE)
        folder = Path(tmp) / "images" / "ext4"
        names = sorted(p.name for p in folder.iterdir())
        check("new-fixture creates the five sidecars", code == 0 and names == sorted(
            [SLUG + s for s in (".manifest.json", ".build.json", ".readme.md", ".view.jsonl", ".dump.txt")]), f"{names} {out}{err}")
        text = "".join((folder / n).read_text(encoding="utf-8") for n in names)
        check("new-fixture substitutes the placeholders", "{{" not in text and SLUG in text and '"catalog": "ext4"' in text)
        build = json.loads((folder / (SLUG + ".build.json")).read_text(encoding="utf-8"))
        check("new-fixture: the build record names its schema and holds no time", build.get("$schema") == fl.schema_ref("build")
              and "made" not in build, str(build))
        check("new-fixture leaves the <fill placeholders", text.count("<fill") >= 5)
        code, out, err = py(NEW, "ext4", SLUG, "--root", tmp, "--template", TEMPLATE)
        check("new-fixture refuses a taken slug", code == 1 and "taken" in out, out)
        # the lint of a fresh fixture: runs, finds the placeholders
        code, out, err = py(LINT, folder, "--root", tmp, "--schemas", SCHEMAS, "--verbose")
        check("lint of a fresh template fixture reports fill-left", code == 1 and "fill-left" in codes(out), out + err)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "images" / "ext4"
        folder.mkdir(parents=True)
        (folder / "ext4-4k-kitchen-junk.txt").write_text("x", encoding="utf-8")
        code, out, err = py(NEW, "ext4", SLUG, "--root", tmp, "--template", TEMPLATE)
        check("new-fixture: a file starting with <slug>- makes it taken", code == 1, out)
        (folder / "ext4-4k-kitchen-junk.txt").unlink()
        (folder / "ext4-4k-kitchen-big.manifest.json").write_text("{}", encoding="utf-8")
        code, out, err = py(NEW, "ext4", SLUG, "--root", tmp, "--template", TEMPLATE)
        check("new-fixture: the files of a longer fixture's slug do not make it taken", code == 0, out + err)
        for n in list(folder.glob(SLUG + ".*")):
            n.unlink()
        code, out, err = py(NEW, "ext4", "ext4-4k-kitch", "--root", tmp, "--template", TEMPLATE)
        check("new-fixture: a longer name that merely shares letters is free", code == 0, out + err)
        code, out, err = py(NEW, "ext4", "ext4-8k-x", "--root", tmp, "--template", Path(tmp) / "nope")
        check("new-fixture: a missing template is exit 2", code == 2, out + err)
    # --rebuild: resets a built fixture, keeps the readme, refuses a free slug or a prefix shared with another slug
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "images" / "ext4"
        store = use_store(tmp) / "ext4"
        code, out, err = py(NEW, "ext4", SLUG, "--rebuild", "--root", tmp, "--template", TEMPLATE)
        check("new-fixture --rebuild refuses a slug that does not exist", code == 1, out + err)
        store.mkdir(parents=True)
        (store / (SLUG + "-img0.dd")).write_bytes(b"x")
        code, out, err = py(NEW, "ext4", SLUG, "--root", tmp, "--template", TEMPLATE)
        check("new-fixture: an image in the store makes the slug taken", code == 1 and "taken" in out, out + err)
        (store / (SLUG + "-img0.dd")).unlink()
        py(NEW, "ext4", SLUG, "--root", tmp, "--template", TEMPLATE)
        (folder / (SLUG + ".readme.md")).write_text("hand-written\n", encoding="utf-8")
        (folder / (SLUG + "-img0.dd")).write_bytes(b"x")
        (store / (SLUG + "-img0.dd")).write_bytes(b"x")
        (folder / (SLUG + ".build.json")).write_text('{"log": ["old"]}', encoding="utf-8")
        code, out, err = py(NEW, "ext4", SLUG, "--rebuild", "--root", tmp, "--template", TEMPLATE)
        names = sorted(p.name for p in folder.iterdir())
        check("new-fixture --rebuild deletes the images and rewrites the sidecars", code == 0 and SLUG + "-img0.dd" not in names
              and len(names) == 5 and "old" not in (folder / (SLUG + ".build.json")).read_text(encoding="utf-8"), f"{names} {out}{err}")
        check("new-fixture --rebuild deletes the images in the store", not list(store.iterdir()), str(list(store.iterdir())))
        check("new-fixture --rebuild keeps the readme",
              (folder / (SLUG + ".readme.md")).read_text(encoding="utf-8") == "hand-written\n" and len(out.splitlines()) == 1, out)
        (folder / (SLUG + "-unlocked.manifest.json")).write_text(json.dumps({"images": [{"file": SLUG + "-img0.dd"}]}),
                                                                   encoding="utf-8")
        code, out, err = py(NEW, "ext4", SLUG, "--rebuild", "--root", tmp, "--template", TEMPLATE)
        check("new-fixture --rebuild keeps a longer fixture's files and names the fixtures that share its image",
              code == 0 and (folder / (SLUG + "-unlocked.manifest.json")).exists() and SLUG + "-unlocked share its image" in out,
              out + err)
        (folder / (SLUG + "-junk.txt")).write_text("x", encoding="utf-8")
        code, out, err = py(NEW, "ext4", SLUG, "--rebuild", "--root", tmp, "--template", TEMPLATE)
        check("new-fixture --rebuild refuses when a stray file shares the prefix",
              code == 1 and (folder / (SLUG + ".readme.md")).exists() and (folder / (SLUG + ".build.json")).exists(), out + err)
    # --shares: a fixture that reads another fixture's image
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        other = SLUG + "-unlocked"
        code, out, err = py(NEW, "ext4", other, "--shares", "ext4-4k-nope", "--root", fx.root, "--template", TEMPLATE)
        check("new-fixture --shares refuses an owner that does not exist", code == 1 and "no fixture" in out, out + err)
        (fx.store / IMG).write_bytes(VHDX + b"B" * 504)
        code, out, err = py(NEW, "ext4", other, "--shares", SLUG, "--root", fx.root, "--template", TEMPLATE)
        check("new-fixture --shares refuses when the store's image is not the owner's", code == 1 and "SHA-256" in out, out + err)
        (fx.store / IMG).write_bytes(fx.img)
        code, out, err = py(NEW, "ext4", other, "--shares", SLUG, "--root", fx.root, "--template", TEMPLATE)
        m = json.loads(fx.p(other + ".manifest.json").read_text(encoding="utf-8")) if code == 0 else {}
        check("new-fixture --shares writes the owner's image into the manifest",
              code == 0 and m.get("images") == [{"file": IMG, "role": "image", "container": "vhdx", "bytes": 512, "sha256": sha(fx.img)}], out + err)


# ---- fixture-log -----------------------------------------------------------------------------------------------------------

def valid_entries(rec):
    """Schema problems of a log's entries, as the log of an otherwise complete build record ([] without jsonschema)."""
    full = {"$schema": fl.schema_ref("build"), "fixture": "t-a-b", "catalog": "t", "dependencies": [], "log": rec["log"]}
    return fl.Schemas().errors(full, fl.schema_id("build"))


def log_tests(label, runner, tmp):
    """The logger tests for one implementation: runner(record, *args) -> (code, out, err)."""
    rec = Path(tmp) / "x" / "t-a-b.build.json"
    rec.parent.mkdir(parents=True, exist_ok=True)
    code, out, err = runner(rec, "run", "--case", CASE, "--", sys.executable, "-c", "print('hello'); raise SystemExit(3)")
    check(f"{label} run returns the command's exit code", code == 3, f"{code} {out} {err}")
    check(f"{label} run passes the command's output through", "hello" in out, out)
    data = json.loads(rec.read_text(encoding="utf-8"))
    check(f"{label} creates a minimal record", data["$schema"] == fl.schema_ref("build") and len(data["log"]) == 1, str(data))
    e = data["log"][0]
    check(f"{label} run entry", e["kind"] == "run" and e["exit"] == 3 and e["cases_introduced"] == [CASE] and "cases" not in e
          and e["argv"][0] in (sys.executable, Path(sys.executable).name)
          and e["argv"][-1] == "print('hello'); raise SystemExit(3)" and "host" not in e and e["timestamp"] <= e["ended"], str(e))
    check(f"{label} the entry names the machine role, never the machine", e["on"] == "windows-host"
          if os.name == "nt" else e["on"] == "linux-host", str(e))
    check(f"{label} times are UTC with milliseconds and Z",
          all(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", x) for x in (e["timestamp"], e["ended"])), str(e))
    code, out, err = runner(rec, "--on", "build-vm", "run", "--shell", "powershell", "--", sys.executable, "-c", "pass")
    e = json.loads(rec.read_text(encoding="utf-8"))["log"][-1]
    check(f"{label} --on and --shell", code == 0 and e["on"] == "build-vm" and e.get("shell") == "powershell", f"{code} {err} {e}")
    code, out, err = runner(rec, "--on", "Build VM", "note", "x")
    check(f"{label} --on takes a lowercase role word", code == 2, f"{code} {out} {err}")
    code, out, err = runner(rec, "run", "--", sys.executable, "-c", "pass")
    e = json.loads(rec.read_text(encoding="utf-8"))["log"][-1]
    check(f"{label} run of a command that succeeds returns 0; no cases_introduced when it introduces none",
          code == 0 and "cases_introduced" not in e and "cases" not in e, f"{code} {err} {e}")
    code, out, err = runner(rec, "run", "--", "no-such-program-xyz")
    check(f"{label} run of a missing program returns 127", code == 127, f"{code} {out} {err}")
    code, out, err = runner(rec, "note", "--case", CASE, "attached the disk in Hyper-V Manager")
    check(f"{label} note", code == 0 and len(out.splitlines()) == 1, f"{code} {out} {err}")
    code, out, err = runner(rec, "checkpoint")
    check(f"{label} there is no checkpoint command", code != 0, f"{code} {out}")
    code, out, err = runner(rec, "note", "--case", "bad id", "x")
    check(f"{label} rejects a bad case ID with exit 2", code == 2, f"{code} {out} {err}")
    # start and stop: a process that runs across other entries
    outfile = rec.parent / "mount.out"
    code, out, err = runner(rec, "start", "--case", CASE, "--name", "mount", "--output", str(outfile), "--", sys.executable, "-c",
                            "import time; print('kernel log', flush=True); time.sleep(1.5); raise SystemExit(4)")
    check(f"{label} start returns 0 and prints one line", code == 0 and len(out.splitlines()) == 1, f"{code} {out} {err}")
    code2, out2, err2 = runner(rec, "start", "--name", "mount", "--", sys.executable, "-c", "pass")
    check(f"{label} start of a name already started is exit 2", code2 == 2, f"{code2} {out2} {err2}")
    runner(rec, "note", "the trigger ran while the mount was up")
    code, out, err = runner(rec, "stop", "--name", "mount")
    data = json.loads(rec.read_text(encoding="utf-8"))
    st = [e for e in data["log"] if e["kind"] == "start"]
    sp = [e for e in data["log"] if e["kind"] == "stop"]
    check(f"{label} stop waits and returns the process's exit code", code == 4 and len(out.splitlines()) == 1, f"{code} {out} {err}")
    check(f"{label} start entry", len(st) == 1 and st[0]["name"] == "mount" and st[0]["cases_introduced"] == [CASE] and
          st[0]["argv"][0] in (sys.executable, Path(sys.executable).name) and isinstance(st[0]["pid"], int), str(st))
    check(f"{label} stop entry", len(sp) == 1 and sp[0]["name"] == "mount" and sp[0]["exit"] == 4 and "killed" not in sp[0]
          and st[0]["timestamp"] < sp[0]["ended"], str(sp))
    check(f"{label} start sends the output to --output", outfile.is_file() and "kernel log" in outfile.read_text(encoding="utf-8",
          errors="replace"), "")
    check(f"{label} stop removes the watcher's state file", not list(rec.parent.glob(".*.proc.json")),
          str(list(rec.parent.glob(".*"))))
    ran = rec.parent / "late.txt"   # a watcher that comes up after `start` gave up (its state file is gone) runs nothing
    code, out, err = runner(rec, "_watch", "--state", str(rec.parent / "gone.proc.json"), "--", sys.executable, "-c",
                            f"open({str(ran)!r}, 'w').close()")
    check(f"{label} a late watcher runs nothing", code == 1 and not ran.exists() and not list(rec.parent.glob("gone*")), err)
    code, out, err = runner(rec, "start", "--", sys.executable, "-c", "import time; time.sleep(60)")
    code, out, err = runner(rec, "stop", "--kill")
    sp = [e for e in json.loads(rec.read_text(encoding="utf-8"))["log"] if e["kind"] == "stop"]
    check(f"{label} stop --kill ends the process and logs killed", code == 0 and sp[-1].get("killed") is True and
          sp[-1]["name"] == Path(sys.executable).stem, f"{code} {out} {err} {sp}")
    code, out, err = runner(rec, "stop")
    check(f"{label} stop with nothing started is exit 2", code == 2, f"{code} {out} {err}")
    data = json.loads(rec.read_text(encoding="utf-8"))
    check(f"{label} entries validate against logEntry", valid_entries(data) == [], str(valid_entries(data)))
    check(f"{label} the record is 2-space indented", '\n  "$schema": "' + fl.schema_ref("build") + '"' in rec.read_text(encoding="utf-8"))
    return data


def entry(t, text, on="build-vm"):
    return {"timestamp": t, "on": on, "kind": "note", "text": text}


def placeholder_tests(label, runner_env, tmp):
    """The logger writes the placeholders the environment names, and a program on PATH by its bare name."""
    rec = Path(tmp) / "p" / "t-a-b.build.json"
    rec.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tmp) / "work" / "t-a-b"
    env = {"FIXTURE_LOG_REPO": str(REPO), "FIXTURE_LOG_WORK": str(work), "FIXTURE_LOG_TOOLS": str(Path(tmp) / "tools")}
    img = str(work / "t-a-b-img0.dd")
    code, out, err = runner_env(rec, env, "run", "--", sys.executable, "-c", "pass", img, str(REPO / "tools" / "x.py"),
                                "--disk=" + img, str(work) + "-other")
    log = json.loads(rec.read_text(encoding="utf-8"))["log"]
    e = log[-1]
    want = ["$WORK/t-a-b-img0.dd", "$REPO/tools/x.py", "--disk=$WORK/t-a-b-img0.dd", str(work) + "-other"]
    check(f"{label} placeholders in argv, a longer name left alone", code == 0 and [a.replace("\\", "/") for a in e["argv"][3:]]
          == [w.replace("\\", "/") for w in want], f"{code} {err} {e}")
    e["argv"] = e["argv"][:-1]   # the longer name is a machine path on purpose
    rec.write_text(json.dumps({"log": log}), encoding="utf-8")
    code, out, err = runner_env(rec, env, "note", f"copied {img} by hand")
    e = json.loads(rec.read_text(encoding="utf-8"))["log"][-1]
    check(f"{label} placeholders in a note", e["text"].replace("\\", "/") == "copied $WORK/t-a-b-img0.dd by hand", str(e))
    on_path = shutil.which("python") or shutil.which("python3")
    if on_path:
        code, out, err = runner_env(rec, env, "run", "--", on_path, "-c", "pass")
        e = json.loads(rec.read_text(encoding="utf-8"))["log"][-1]
        check(f"{label} a program found on PATH is logged by its bare name", e["argv"][0] == Path(on_path).name, str(e))
    lint_problems = [c for x in json.loads(rec.read_text(encoding="utf-8"))["log"] for s in fl.strings(x) for c, _ in fl.path_problems(s)]
    check(f"{label} the entries pass the placeholder checks", lint_problems == [], lint_problems)


def test_logger():
    with tempfile.TemporaryDirectory() as tmp:
        log_tests("py", lambda rec, *a: py(LOG, "--record", rec, *a), tmp)

    def py_env(rec, env, *a):
        p = subprocess.run([sys.executable, "-I", str(LOG), "--record", str(rec), *a], capture_output=True, text=True,
                           env=dict(os.environ, **env))
        return p.returncode, p.stdout, p.stderr
    with tempfile.TemporaryDirectory() as tmp:
        placeholder_tests("py", py_env, tmp)
    with tempfile.TemporaryDirectory() as tmp:
        # FIXTURE_LOG from the environment
        rec = Path(tmp) / "e.build.json"
        env = dict(os.environ, FIXTURE_LOG=str(rec))
        p = subprocess.run([sys.executable, "-I", str(LOG), "note", "x"], capture_output=True, text=True, env=env)
        check("py FIXTURE_LOG names the record", p.returncode == 0 and rec.is_file(), p.stderr)
        p = subprocess.run([sys.executable, "-I", str(LOG), "note", "x"], capture_output=True, text=True,
                           env={k: v for k, v in env.items() if k != "FIXTURE_LOG"})
        check("py no record is exit 2", p.returncode == 2, p.stderr)
        # merge: out of order, with a duplicate
        a, b = Path(tmp) / "a.build.json", Path(tmp) / "b.build.json"
        a.write_text(json.dumps({"$schema": fl.schema_ref("build"), "log": [entry("2026-12-20T10:00:03.000Z", "three", "linux-host"),
                                                                           entry("2026-12-20T10:00:01.000Z", "one", "linux-host")]}),
                     encoding="utf-8")
        b.write_text(json.dumps({"$schema": fl.schema_ref("build"), "log": [entry("2026-12-20T10:00:02.000Z", "two"),
                                                                           entry("2026-12-20T10:00:01.000Z", "one", "linux-host")]}),
                     encoding="utf-8")
        code, out, err = py(LOG, "--record", a, "merge", b)
        got = [e["text"] for e in json.loads(a.read_text(encoding="utf-8"))["log"]]
        check("py merge sorts by timestamp and drops duplicates", code == 0 and got == ["one", "two", "three"], f"{got} {err}")
        code, out, err = py(LOG, "--record", a, "merge", b)
        got = [e["text"] for e in json.loads(a.read_text(encoding="utf-8"))["log"]]
        check("py merge is idempotent", code == 0 and got == ["one", "two", "three"], str(got))
        code, out, err = py(LOG, "--record", a, "merge", Path(tmp) / "missing.json")
        check("py merge of a missing record is exit 2", code == 2, err)
        # a full record keeps its other fields through the logger
        full = Fx(tmp + "/f")
        before = json.loads(full.p(SLUG + ".build.json").read_text(encoding="utf-8"))
        py(LOG, "--record", full.p(SLUG + ".build.json"), "note", "more")
        after = json.loads(full.p(SLUG + ".build.json").read_text(encoding="utf-8"))
        check("py logger keeps the rest of a full record", {k: v for k, v in after.items() if k != "log"} ==
              {k: v for k, v in before.items() if k != "log"} and len(after["log"]) == len(before["log"]) + 1)
        env = dict(os.environ, FIXTURE_LOG=str(rec), FIXTURE_LOG_ON="hyperv-vm")
        subprocess.run([sys.executable, "-I", str(LOG), "note", "y"], capture_output=True, text=True, env=env)
        check("py FIXTURE_LOG_ON gives the role", json.loads(rec.read_text(encoding="utf-8"))["log"][-1]["on"] == "hyperv-vm")


def test_logger_ps1(part="log"):
    # In WSL, Windows' powershell.exe can be on the path, but it can't open Linux paths.
    ps = (shutil.which("powershell.exe") or shutil.which("powershell")) if os.name == "nt" else None
    if not ps:
        print("note: powershell.exe not found, the .ps1 logger tests are skipped")
        return
    def runner(rec, *args):
        p = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(LOGPS), "--record", str(rec), *args],
                           capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr
    def runner_env(rec, env, *args):
        p = subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(LOGPS), "--record", str(rec), *args],
                           capture_output=True, text=True, env=dict(os.environ, **env))
        return p.returncode, p.stdout, p.stderr
    if part == "placeholders":
        with tempfile.TemporaryDirectory() as tmp:
            placeholder_tests("ps1", runner_env, tmp)
        return
    with tempfile.TemporaryDirectory() as tmp:
        data = log_tests("ps1", runner, tmp)
        # the same shapes: key order of each kind equals the python logger's
        pyrec = Path(tmp) / "py.build.json"
        py(LOG, "--record", pyrec, "run", "--", sys.executable, "-c", "pass")
        py(LOG, "--record", pyrec, "note", "n")
        py(LOG, "--record", pyrec, "start", "--", sys.executable, "-c", "import time; time.sleep(30)")
        py(LOG, "--record", pyrec, "stop", "--kill")
        pydata = json.loads(pyrec.read_text(encoding="utf-8"))
        by_kind = {e["kind"]: list(e) for e in data["log"]}
        py_kind = {e["kind"]: list(e) for e in pydata["log"]}
        check("ps1 and py entries have the same keys in the same order",
              all(by_kind.get(k) == py_kind.get(k) for k in ("run", "note", "start", "stop")), f"{by_kind} {py_kind}")
        pydata["log"] = pydata["log"][:2]
        pyrec.write_text(json.dumps(pydata, indent=2) + "\n", encoding="utf-8")
        # merge across the two, in both directions
        ps_rec = Path(tmp) / "x" / "t-a-b.build.json"
        merged_py = Path(tmp) / "m1.build.json"
        merged_py.write_text(pyrec.read_text(encoding="utf-8"), encoding="utf-8")
        code, out, err = py(LOG, "--record", merged_py, "merge", ps_rec)
        m = json.loads(merged_py.read_text(encoding="utf-8"))["log"]
        ts = [e["timestamp"] for e in m]
        check("py merges a ps1 record", code == 0 and len(m) == len(data["log"]) + 2 and ts == sorted(ts) and valid_entries({"log": m}) == [],
              f"{code} {err} {len(m)}")
        merged_ps = Path(tmp) / "m2.build.json"
        merged_ps.write_text(ps_rec.read_text(encoding="utf-8"), encoding="utf-8")
        code, out, err = runner(merged_ps, "merge", str(pyrec))
        m2 = json.loads(merged_ps.read_text(encoding="utf-8"))["log"]
        check("ps1 merges a py record", code == 0 and [json.dumps(e, sort_keys=True) for e in m2] ==
              [json.dumps(e, sort_keys=True) for e in m], f"{code} {err} {len(m2)} vs {len(m)}")
        code, out, err = runner(merged_ps, "merge", str(pyrec))
        check("ps1 merge is idempotent", code == 0 and len(json.loads(merged_ps.read_text(encoding="utf-8"))["log"]) == len(m2), err)
        # merge out of order with a duplicate
        a, b = Path(tmp) / "a.build.json", Path(tmp) / "b.build.json"
        a.write_text(json.dumps({"$schema": fl.schema_ref("build"), "log": [entry("2026-12-20T10:00:03.000Z", "three", "linux-host"),
                                                                           entry("2026-12-20T10:00:01.000Z", "one", "linux-host")]}),
                     encoding="utf-8")
        b.write_text(json.dumps({"$schema": fl.schema_ref("build"), "log": [entry("2026-12-20T10:00:02.000Z", "two"),
                                                                           entry("2026-12-20T10:00:01.000Z", "one", "linux-host")]}),
                     encoding="utf-8")
        code, out, err = runner(a, "merge", str(b))
        got = [e["text"] for e in json.loads(a.read_text(encoding="utf-8"))["log"]]
        check("ps1 merge sorts by timestamp and drops duplicates", code == 0 and got == ["one", "two", "three"], f"{got} {err}")


def test_logger_ps1_placeholders():
    test_logger_ps1("placeholders")


# ---- lint-fixture.py -------------------------------------------------------------------------------------------------------

def set_flags(v):
    def f(lines):
        lines[2]["ext4:flags"] = v
    return f


def add_key(k, v):
    def f(lines):
        lines[2][k] = v
    return f


BOOT = {"boot": 0, "platform": "x86", "bootable": True, "emulation": "none", "load_address": 31744, "offset": 55296, "bytes": 2048, "sha256": "0" * 64}


def lint_cases():
    """(name, mutation of the Fx, expected code)"""
    def bad_build(fx):
        fx.edit(SLUG + ".build.json", lambda o: o.pop("dependencies"))

    def old_label(fx):
        fx.edit(SLUG + ".build.json", lambda o: o.update({"schema": "fixture-build/1"}) or o.pop("$schema"))

    def machine_name(fx):
        fx.edit(SLUG + ".build.json", lambda o: o["log"][0].update(host="build-1"))

    def bad_manifest(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o.update(state="clean"))

    def unknown_placeholder(fx):
        fx.edit(SLUG + ".build.json", lambda o: o["log"][1]["argv"].append("$IMG"))

    def machine_path(fx):
        fx.edit(SLUG + ".build.json", lambda o: o["log"][1]["argv"].append("/root/corpus-build/x/img0.dd"))

    def drive_path(fx):
        fx.edit(SLUG + ".build.json", lambda o: o["log"].append(
            {"timestamp": "2026-12-20T09:40:05.000Z", "on": "windows-host", "kind": "note", "text": r"copied N:\Personal\x.vhdx"}))

    def readme_path(fx):
        fx.write(SLUG + ".readme.md", "# x\n\nBuilt in /home/me/work.\n")

    def driver_unnamed(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o["views"][0].update(driver="linux-6"))

    def tool_unnamed(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o.update(dependencies=o["dependencies"][1:]))

    def rules_changed(fx):
        (fx.root / "catalog" / "ext4" / "case-rules.tsv").write_text(
            CASE_RULES + "EXT4-SB-001\text4:sb.feature.extent\t\n", encoding="utf-8")

    def rule_changed(fx):
        (fx.root / "catalog" / "ext4" / "case-rules.tsv").write_text(CASE_RULES.replace("ext4:inode.type=file", "ext4:inode.type=dir"),
                                                                    encoding="utf-8")

    def sha_mismatch(fx):
        (fx.store / IMG).write_bytes(VHDX + b"B" * 504)

    def tally_entry(**kw):
        return lambda fx: fx.edit(SLUG + ".tally.json", lambda o: o["cases"][CASE].update(kw))

    def view_gone(fx):
        fx.p(VIEW).unlink()

    def tally_gone(fx):
        fx.p(SLUG + ".tally.json").unlink()

    def fill(fx):
        fx.write(SLUG + ".readme.md", "# x\n\n<fill: two to five sentences>\n")

    def case_sets(fx):
        fx.edit(SLUG + ".build.json", lambda o: o["log"][1]["cases_introduced"].append("EXT4-EXTENTS-004"))

    def no_rules(fx):
        (fx.root / "catalog" / "ext4" / "rules.md").unlink()

    def no_section(fx):
        (fx.root / "catalog" / "ext4" / "rules.md").write_text("# rules\n", encoding="utf-8")

    def view_unsorted(fx):
        fx.view_lines(lambda l: [l[0], l[2], l[1], l[3]])

    def view_first(fx):
        fx.view_lines(lambda l: [l[1], l[0], l[2], l[3]])
    def boot_late(fx):
        fx.view_lines(lambda l: l + [BOOT])
    def boot_number(fx):
        fx.view_lines(lambda l: [l[0], {**BOOT, "boot": 1}, *l[1:]])
    def boot_field(fx):
        fx.view_lines(lambda l: [l[0], {**BOOT, "media": 0}, *l[1:]])

    def view_bad_line(fx):
        fx.view_lines(lambda l: l[:3] + [{"path": "/b", "type": 0}])

    def view_not_json(fx):
        fx.write(VIEW, fx.p(VIEW).read_text(encoding="utf-8") + "not json\n")

    def unlisted_view(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o.update(views=[]))

    def second_view(fx):
        fx.write(SLUG + ".replayed.view.jsonl", fx.p(VIEW).read_text(encoding="utf-8"))

    def tally_fixture(fx):
        fx.edit(SLUG + ".tally.json", lambda o: o.update(fixture="ext4-4k-other"))

    def view_fixture(fx):
        fx.view_lines(lambda l: l[0].update(fixture="ext4-4k-other") and None)

    def dump_header(fx):
        fx.write(DUMP, fx.p(DUMP).read_text(encoding="utf-8").replace(f"# fixture: {SLUG}\n", ""))

    def keys_named(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o["views"][0].update(keys=SLUG + ".keys.json"))

    def keys_unlisted(fx):
        fx.json(SLUG + ".keys.json", keys_file(SLUG, SLUG))

    def unknown(fx):
        fx.write(SLUG + ".notes.txt", "x")

    def image_gone(fx):
        (fx.store / IMG).unlink()

    def store_gone(fx):
        shutil.rmtree(fx.store)

    def image_extra(fx):
        (fx.store / (SLUG + "-img1.dd")).write_bytes(b"x")

    def image_in_repo(fx):
        (fx.folder / IMG).write_bytes(fx.img)

    def image_bytes(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o["images"][0].update(bytes=999))

    def image_sha(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o["images"][0].update(sha256="0" * 64))

    def catalog_(fx):
        fx.edit(SLUG + ".manifest.json", lambda o: o.update(catalog="xfs"))

    def disk_view(fx):
        fx.write(VIEW, json.dumps({"fixture": SLUG, "disk": {"format": "vhdx", "bytes": 1, "sector_size": 512,
                                                             "vhdx:block_size": 4096}}) + "\n" +
                 json.dumps({"range": [4096, 8], "allocated": True, "vhdx:x": 1}) + "\n" +
                 json.dumps({"range": [0, 8], "allocated": False}) + "\n")

    def a_configuration(fx):
        fx.edit(SLUG + ".build.json", lambda o: o.update(configuration={"size": "64M"}))

    def top_cases(fx):
        fx.edit(SLUG + ".build.json", lambda o: o.update(cases=[CASE]))

    def empty_introduced(fx):
        fx.edit(SLUG + ".build.json", lambda o: o["log"][0].update(cases_introduced=[]))

    def bad_variant(fx):
        fx.edit(SLUG + ".tally.json", lambda o: o["cases"][CASE].update(variant={"block size": 4096}))

    def left_out(fx):
        fx.view_lines(lambda l: l[3].pop("target") and None)

    def content_bytes(fx):
        fx.view_lines(lambda l: l[2]["content"].update(bytes=3) and None)

    def content_gap(fx):
        fx.view_lines(lambda l: l[2].update(size=9) or l[2]["content"].update(ranges=[{"offset": 1, "length": 8, "kind": "zero"}]) and None)

    def prefix_beside_content(fx):
        fx.view_lines(lambda l: l[2].update(content_prefix={"bytes": 0, "sha256": "0" * 64, "holes": []}) and None)

    def view_mode(fx):
        fx.view_lines(lambda l: l[2].update(mode="-rw-r--r--") and None)

    def no_source_column(fx):
        (fx.root / "catalog" / "ext4" / "rules.md").write_text(
            RULES.replace(" Source |", "").replace("---|---|", "---|").replace(" reader |", "").replace(" `dump` |", "")
            .replace(" dump |", ""), encoding="utf-8")

    def bad_source(fx):
        (fx.root / "catalog" / "ext4" / "rules.md").write_text(RULES.replace("| `dump` |", "| driver |"), encoding="utf-8")

    def log_add(*entries):
        def insert(o):
            o["log"][1:1] = list(entries)
        return lambda fx: fx.edit(SLUG + ".build.json", insert)

    def with_rows(*rows):
        """the good rules.md with more registry rows, and each of the three entry lines carrying the key `v` of the row"""
        def f(fx):
            (fx.root / "catalog" / "ext4" / "rules.md").write_text(RULES.replace("\n## 9.", "\n".join(r[0] for r in rows) + "\n\n## 9."),
                                                                   encoding="utf-8")
            def keys(lines):
                for line in lines[1:]:
                    for r in rows:
                        line.update(r[1])
            fx.view_lines(keys)
        return f

    def variant(**v):
        return lambda fx: fx.edit(SLUG + ".tally.json", lambda o: o["cases"][CASE].update(variant=v))

    start = {"timestamp": "2026-12-20T09:40:01.000Z", "on": "linux-host", "kind": "start", "name": "lklfuse", "argv": ["lklfuse", "-f"],
             "pid": 7}
    stop = {"timestamp": "2026-12-20T09:40:02.000Z", "on": "linux-host", "kind": "stop", "name": "lklfuse", "exit": 0,
            "ended": "2026-12-20T09:40:02.100Z"}

    return [
        ("a build record with a configuration", a_configuration, "build-schema"),
        ("a build record with a top-level case list", top_cases, "build-schema"),
        ("an empty cases_introduced", empty_introduced, "build-schema"),
        ("a manifest with a state", bad_manifest, "manifest-schema"),
        ("a $NAME that is not a placeholder", unknown_placeholder, "placeholder-unknown"),
        ("a machine path in argv", machine_path, "machine-path"),
        ("a drive path in a note", drive_path, "machine-path"),
        ("a machine path in the readme", readme_path, "machine-path"),
        ("a view's driver names no dependency", driver_unnamed, "manifest-dependency"),
        ("a dump's tool names no dependency", tool_unnamed, "manifest-dependency"),
        ("a new rule holds on the stored facts", rules_changed, "rules-changed"),
        ("a rule no longer holds on the stored facts", rule_changed, "rules-changed"),
        ("variant value not a string", bad_variant, "tally-schema"),
        ("a key left out of one entry line", left_out, "key-left-out"),
        ("content ranges with a gap", content_gap, "content-ranges"),
        ("a boot line after the entries", boot_late, "view-sort"),
        ("boot lines not numbered from 0", boot_number, "view-sort"),
        ("a boot line with an unknown key", boot_field, "view-schema"),
        ("content with bytes", content_bytes, "view-schema"),
        ("a prefix beside the content", prefix_beside_content, "content-prefix"),
        ("a view line with the symbolic mode", view_mode, "view-schema"),
        ("registry without a Source column", no_source_column, "registry-source"),
        ("registry source neither reader nor dump", bad_source, "registry-source"),
        ("a start never stopped", log_add(start), "start-unstopped"),
        ("a stop never started", log_add(stop), "stop-unstarted"),
        ("bad build schema", bad_build, "build-schema"),
        ("a build record with the old label", old_label, "build-schema"),
        ("a machine name in the log", machine_name, "build-schema"),
        ("a tally at that is neither volume nor a path", tally_entry(at="here"), "tally-schema"),
        ("a tally without its file", tally_gone, "tally-missing"),
        ("unregistered scoped key", lambda fx: fx.view_lines(add_key("ext4:nope", ["x"])), "key-unregistered"),
        ("scoped key of another scope", lambda fx: fx.view_lines(add_key("ntfs:flags", ["x"])), "key-unregistered"),
        ("key registered below the section's table", lambda fx: fx.view_lines(add_key("ext4:other", ["x"])), "key-unregistered"),
        ("number in a named key (int)", lambda fx: fx.view_lines(set_flags([4])), "key-number"),
        ("number in a named key (hex string)", lambda fx: fx.view_lines(set_flags(["extents", "0x80000"])), "key-number"),
        ("number in a named key (decimal string)", lambda fx: fx.view_lines(set_flags("42")), "key-number"),
        ("number in a named key (float)", lambda fx: fx.view_lines(set_flags(1.5)), "key-number"),
        ("a string in a key of kind number", lambda fx: fx.view_lines(lambda l: l[0]["volume"].update({"ext4:block_size": "4096"})),
         "key-kind"),
        ("a bool in a key of kind number", lambda fx: fx.view_lines(lambda l: l[0]["volume"].update({"ext4:block_size": True})),
         "key-kind"),
        ("a string in a key of kind object",
         with_rows(("| `ext4:extent_list` | extents | object | list | dump |", {"ext4:extent_list": "[0,1]"})), "key-kind"),
        ("a registry kind that is none of the four",
         with_rows(("| `ext4:odd` | x | enum | y | dump |", {"ext4:odd": "a"})), "key-kind"),
        ("a registry row with a | inside a cell",
         with_rows(("| `ext4:lo` | x | number | {base}|{extra} | dump |", {"ext4:lo": 1})), "registry-row"),
        ("a variant that names a block size the log's format does not hold", variant(**{"block size": "1024"}), "variant-config"),
        ("a setting variant that is not the log's value", variant(**{"mkfs.ext4:-b": "1024"}), "variant-config"),
        ("a setting variant of an option the log's format does not set", variant(**{"mkfs.ext4:-N": "5"}), "variant-config"),
        ("a mount variant that is not in the first mount's options", variant(mount="noacl"), "variant-config"),
        ("the image does not hash to the manifest's sha256", sha_mismatch, "image-sha256"),
        ("the manifest's sha256 is not the image's", image_sha, "image-sha256"),
        ("a case's file is not one of the images", tally_entry(file="ext4-4k-kitchen-img7.dd"), "case-file"),
        ("build case missing from the tally", case_sets, "build-case-not-in-tally"),
        ("the view is gone", view_gone, "view-missing"),
        ("a case at a path not in the view", tally_entry(at="/zzz"), "case-at"),
        ("a proof line not in the dump", tally_entry(proof={"contains": ["not in the dump"]}), "case-contains"),
        ("a proof field nowhere", tally_entry(at="volume", proof={"fields": ["state", "ext4:no_such_key"]}), "case-fields"),
        ("leftover <fill", fill, "fill-left"),
        ("no rules.md", no_rules, "rules-missing"),
        ("rules.md without the section", no_section, "rules-missing"),
        ("view not sorted", view_unsorted, "view-sort"),
        ("view without a first volume line", view_first, "view-first"),
        ("view line against the schema", view_bad_line, "view-schema"),
        ("view line not JSON", view_not_json, "view-json"),
        ("view in the folder not in the manifest", unlisted_view, "view-unlisted"),
        ("a second view", second_view, "unknown-file"),
        ("the tally names another fixture", tally_fixture, "fixture-mismatch"),
        ("the view's first line names another fixture", view_fixture, "fixture-mismatch"),
        ("the dump does not start with its fixture line", dump_header, "fixture-mismatch"),
        ("a view names a keys file that is not there", keys_named, "keys-missing"),
        ("a keys file no view names", keys_unlisted, "keys-unlisted"),
        ("unknown file", unknown, "unknown-file"),
        ("image missing", image_gone, "image-missing"),
        ("image store folder missing", store_gone, "image-missing"),
        ("an image beside the sidecars, not in the store", image_in_repo, "image-in-repo"),
        ("image not in the manifest", image_extra, "image-unlisted"),
        ("image size differs from the manifest", image_bytes, "image-bytes"),
        ("catalog differs from the folder", catalog_, "catalog-mismatch"),
        ("disk view ranges out of order", disk_view, "view-sort"),
    ]


def test_lint():
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        code, out, err = fx.lint()
        check("lint: the good fixture passes", code == 0 and codes(out) == [], out + err)
        code, out, err = py(LINT, fx.folder, "--root", fx.root, "--schemas", SCHEMAS)
        check("lint: default output is one line", code == 0 and len(out.splitlines()) == 1 and not err, out + err)
        code, out, err = py(LINT, fx.p(SLUG + ".manifest.json"), "--root", fx.root, "--schemas", SCHEMAS)
        check("lint: a manifest path works as the target", code == 0, out + err)
        code, out, err = py(LINT, fx.folder, "--root", fx.root, "--schemas", SCHEMAS, "--rules", fx.root / "catalog" / "ext4" / "rules.md")
        check("lint: --rules", code == 0, out + err)
        # a VM's partial record is not schema-complete
        fx.json(SLUG + ".build.json", {"$schema": fl.schema_ref("build"), "log": []})
        code, out, err = fx.lint()
        check("lint: a partial record is reported", code == 1 and "build-schema" in codes(out), out)
    with tempfile.TemporaryDirectory() as disc:
        bx = Fx(disc)
        bx.view_lines(lambda l: [l[0], BOOT, {**BOOT, "boot": 1, "platform": "efi", "bytes": None, "sha256": None}, *l[1:]])
        bx.edit(SLUG + ".manifest.json", lambda o: o.update(tree="rock-ridge", trees=["plain", "rock-ridge"], session_start=150))
        bcode, bout, berr = bx.lint()
        check("lint: boot lines, and tree, trees and session_start in the manifest", bcode == 0, bout + berr)
    for name, mutate, want in lint_cases():
        with tempfile.TemporaryDirectory() as tmp:
            fx = Fx(tmp)
            mutate(fx)
            code, out, err = fx.lint()
            check(f"lint: {name}", code == 1 and want in codes(out), f"expected {want}, got {codes(out)} (exit {code}) {out}{err}")
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        lines = [json.loads(l) for l in fx.p(VIEW).read_text(encoding="utf-8").splitlines()]
        lines[2].pop("mtime")
        fx.write(VIEW, "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines))
        for mount, found in ((["ro", "noload"], True), (["ro"], False)):   # without `noload` the driver replays the log
            fx.edit(SLUG + ".manifest.json", lambda o: o.update(views=[fl.file_entry(fx.p(VIEW), driver="linux", mount=mount)]))
            code, out, err = fx.lint()
            check(f"lint: a time left out of one line, mounted {mount}", ("key-left-out" in codes(out)) == found, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp, slug="ext4-kitchen")
        code, out, err = fx.lint()
        check("lint: a slug with two parts breaks the slug rule", code == 1 and "slug-rule" in codes(out), out)
    # kinds text and object, a `\|` in a cell, variants that agree with the configuration
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        rows = ("| `ext4:label_text` | a label | text | free text | dump |\n| `ext4:extent_list` | extents | object | list | dump |\n"
                "| `ext4:codes` | codes | number | a or b | dump |\n| `ext4:enc` | e | named | one \\| two | dump |\n")
        (fx.root / "catalog" / "ext4" / "rules.md").write_text(RULES.replace("\n## 9.", "\n" + rows + "\n## 9."), encoding="utf-8")

        def keys(lines):
            for i, line in enumerate(lines[1:]):
                line.update({"ext4:label_text": "a|b" if i else None, "ext4:extent_list": [{"l": 0, "p": 5}] if i else {"x": 1},
                             "ext4:codes": [1, 2] if i else 3, "ext4:enc": None})
        fx.view_lines(keys)
        fx.edit(SLUG + ".tally.json", lambda o: o["cases"][CASE].update(
            variant={"block size": "4096", "mkfs.ext4:-b": "4096", "mkfs.ext4:-I": "256", "mount": "user_xattr",
                     "leaf layout": "one leaf (this case)"}))
        code, out, err = fx.lint()
        check("lint: kinds text and object, a number list, an escaped |, and agreeing variants pass", code == 0 and codes(out) == [], out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        def to_mount(o):
            o["log"][2:] = [{"timestamp": "2026-12-20T09:40:01.500Z", "on": "linux-host", "kind": "start", "name": "lklfuse",
                             "argv": ["lklfuse", "-f", "$WORK/" + IMG, "$MOUNT"], "pid": 7},
                            {"timestamp": "2026-12-20T09:40:20.000Z", "on": "linux-host", "kind": "stop", "name": "lklfuse",
                             "exit": 0, "ended": "2026-12-20T09:40:20.500Z"},
                            {"timestamp": "2026-12-20T09:40:30.000Z", "on": "hyperv-vm", "kind": "note",
                             "text": "formatting the base disk on the Hyper-V guest now"}]
        fx.edit(SLUG + ".build.json", to_mount)
        code, out, err = fx.lint()
        check("lint: a started and stopped mount and a note on another machine pass", code == 0, out)
    # two fixtures in one folder, one name starting with the other
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        other = "ext4-4k-kitchen-big"
        for suffix in (".manifest.json", ".build.json", ".readme.md", ".view.jsonl", ".dump.txt", ".tally.json"):
            text = fx.p(SLUG + suffix).read_text(encoding="utf-8").replace(SLUG, other)
            fx.p(other + suffix).write_text(text, encoding="utf-8")
        fl.refresh_manifest_hashes(fx.p(other + ".manifest.json"))
        (fx.store / (other + "-img0.vhdx")).write_bytes(fx.img)
        code, out, err = fx.lint()
        check("lint: a fixture whose slug extends another's is not 'unknown files'", code == 0 and "unknown-file" not in codes(out), out)
    # a fixture that shares another fixture's image and was read with a keys file
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        other = SLUG + "-unlocked"
        for suffix in (".build.json", ".readme.md", ".view.jsonl", ".dump.txt", ".tally.json"):
            text = fx.p(SLUG + suffix).read_text(encoding="utf-8").replace(f'"{SLUG}"', f'"{other}"') \
                .replace(f"# fixture: {SLUG}", f"# fixture: {other}").replace(SLUG + ".", other + ".")
            fx.p(other + suffix).write_text(text, encoding="utf-8")
        m = json.loads(fx.p(SLUG + ".manifest.json").read_text(encoding="utf-8"))
        m.update(fixture=other, tally=[fl.file_entry(fx.p(other + ".tally.json"))],
                 dumps=[fl.file_entry(fx.p(other + ".dump.txt"), tool="e2fsprogs")])
        m["views"] = [fl.file_entry(fx.p(other + ".view.jsonl"), driver="linux", mount=["ro", "noload"],
                                    keys=other + ".keys.json")]
        fx.json(other + ".manifest.json", m)
        fx.json(other + ".keys.json", keys_file(other, SLUG))
        code, out, err = fx.lint()
        check("lint: a fixture that shares its owner's image, read with a keys file, passes", code == 0, out + err)
        fx.edit(other + ".manifest.json", lambda o: o["images"][0].update(sha256="1" * 64))
        code, out, err = fx.lint()
        check("lint: a shared image whose hash is not the owner's", code == 1 and "shared-image" in codes(out), out)
        fx.p(SLUG + ".manifest.json").unlink()
        code, out, err = fx.lint(target=fx.p(other + ".manifest.json"))
        check("lint: a shared image whose owner is gone", code == 1 and "shared-image" in codes(out), out)
        fx.p(other + ".keys.json").write_text(json.dumps(dict(keys_file(other, SLUG), keys=[{"policy_version": 2, "raw": "00"}])),
                                              encoding="utf-8")
        code, out, err = fx.lint(target=fx.p(other + ".manifest.json"))
        check("lint: a v2 key without its identifier", code == 1 and ("keys-schema" in codes(out) or not HAVE_JSONSCHEMA), out)
    # a disk view is fine, and `named`/`number` kinds read from the registry
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        rules = fx.root / "catalog" / "ext4" / "rules.md"
        extra = "| `vhdx:block_size` | m | number | bytes | reader |\n| `vhdx:x` | m | number | n | reader |\n\n## 9. Next"
        rules.write_text(RULES.replace("\n## 9. Next", extra), encoding="utf-8")
        fx.write(VIEW, json.dumps({"fixture": SLUG, "disk": {"format": "vhdx", "bytes": 1, "sector_size": 512,
                                                             "vhdx:block_size": 4096}}) + "\n" +
                 json.dumps({"range": [0, 8], "allocated": False}) + "\n" +
                 json.dumps({"range": [4096, 8], "allocated": True, "sha256": "0" * 64, "vhdx:x": 1}) + "\n")
        fx.edit(SLUG + ".tally.json", lambda o: o["cases"][CASE].update(at="volume", proof={"contains": ["Inode"]}))
        code, out, err = fx.lint()
        check("lint: a disk view with ranges passes", code == 0, out + err)
    # report file; exit 2 on no fixture
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        fx.write(SLUG + ".readme.md", "<fill")
        rep = Path(tmp) / "rep.txt"
        code, out, err = py(LINT, fx.folder, "--root", fx.root, "--schemas", SCHEMAS, "--report", rep)
        check("lint: --report holds the problems, stdout one line", code == 1 and len(out.splitlines()) == 1 and
              SLUG in rep.read_text(encoding="utf-8") and "[fill-left]" in rep.read_text(encoding="utf-8"), out)
        empty = Path(tmp) / "empty"
        empty.mkdir()
        code, out, err = py(LINT, empty, "--root", fx.root, "--schemas", SCHEMAS)
        check("lint: a folder with no fixture is exit 2", code == 2, out + err)
        if HAVE_JSONSCHEMA:
            code, out, err = py(LINT, fx.folder, "--root", fx.root, "--schemas", Path(tmp) / "nope")
            check("lint: a missing schemas folder is exit 2", code == 2, out + err)


# ---- the schemas and their validation -------------------------------------------------------------------------------------

BLOCKED = "import sys, runpy; sys.modules['jsonschema'] = None; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"


def test_schemas():
    for name in sorted(SCHEMAS.glob("*.schema.json")):
        s = json.loads(name.read_text(encoding="utf-8"))
        check(f"schema {name.name}: draft 2020-12, $id names its file", s.get("$schema") == "https://json-schema.org/draft/2020-12/schema"
              and s.get("$id") == fl.SCHEMA_BASE + name.name, str(s.get("$id")))
    check("every sidecar kind has its schema file", all((SCHEMAS / f).is_file() for f in fl.SCHEMA_FILES.values()))
    reg = fl.parse_registry(RULES)
    check("registry: rows of the section only", reg == {"ext4:block_size": "number", "ext4:features": "named", "ext4:flags": "named"}, str(reg))
    check("registry: no section is None", fl.parse_registry("# x\n") is None)
    check("numberish", all(fl.numberish(x) for x in (1, 1.5, "42", "0x80000", "-3")) and not any(
        fl.numberish(x) for x in ("unknown_0x0400", "extents", True, None, "deadbeef")))
    if not HAVE_JSONSCHEMA:
        print("note: jsonschema is not installed; the schema validation tests are skipped")
    else:
        s = fl.Schemas()
        check("schemas: the view line schema accepts a line of each kind", all(
            s.errors(o, fl.schema_id("view")) == [] for o in VIEW_LINES + [{"range": [0, 1], "allocated": True}]))
        check("schemas: an entry line with a coded type is refused", s.errors({"path": "/b", "type": 0}, fl.schema_id("view")) != [])
        with tempfile.TemporaryDirectory() as tmp:
            fx = Fx(tmp)
            files = [fx.p(SLUG + x) for x in (".manifest.json", ".build.json", ".tally.json", ".view.jsonl")]
            check("schemas: the good fixture's sidecars validate", all(s.file_problems(f) == [] for f in files),
                  str([s.file_problems(f) for f in files]))
            check("validate_written: the good fixture passes, images verified", fl.validate_written(files, "test") is True)
            fx.edit(SLUG + ".tally.json", lambda o: o.update({"$schema": fl.schema_ref("manifest")}))
            check("schemas: a sidecar naming another kind's schema", any("$schema" in x for x in s.file_problems(fx.p(SLUG + ".tally.json"))))
            try:
                fl.validate_written(files, "test")
                check("validate_written: a file that does not validate fails the process", False)
            except fl.Fatal as e:
                check("validate_written: a file that does not validate fails the process", "test:" in str(e) and "tally" in str(e), str(e))
            fx.edit(SLUG + ".tally.json", lambda o: o.update({"$schema": fl.schema_ref("tally")}))
            (fx.store / IMG).write_bytes(VHDX + b"B" * 504)
            try:
                fl.validate_written(files, "test")
                check("validate_written: a manifest whose image differs fails (verify-manifest's checks)", False)
            except fl.Fatal as e:
                check("validate_written: a manifest whose image differs fails (verify-manifest's checks)", "image-sha256" in str(e), str(e))
            check("validate_written: verify_images=False skips the images", fl.validate_written(files, "test", verify_images=False))
    # the import guard: without jsonschema the checks are skipped, and said once
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        fx.edit(SLUG + ".tally.json", lambda o: o["cases"][CASE].update(at="not a path"))
        code = subprocess.run([sys.executable, "-I", "-c", BLOCKED, str(LINT), str(fx.folder), "--root", str(fx.root)],
                              capture_output=True, text=True)
        check("lint without jsonschema: schema checks skipped, said once on the line", code.returncode in (0, 1) and
              code.stdout.count("schema checks skipped") == 1 and "tally-schema" not in code.stdout, code.stdout + code.stderr)
        probe = ("import sys; sys.modules['jsonschema'] = None; sys.path.insert(0, sys.argv[1]); import fixturelib as fl; "
                 "print(fl.Schemas().available, fl.validate_written([sys.argv[2]], 'probe', verify_images=False))")
        r = subprocess.run([sys.executable, "-I", "-c", probe, str(COMMON), str(fx.p(SLUG + ".tally.json"))], capture_output=True, text=True)
        check("validate_written without jsonschema: skipped, said once on stderr", r.stdout.split() == ["False", "False"]
              and r.stderr.count("jsonschema is not installed") == 1, r.stdout + r.stderr)


# ---- verify-manifest.py ----------------------------------------------------------------------------------------------------

def seekable_zst():
    """A function bytes -> one zstd frame plus the seek table that every stored .zst ends with; None without a zstd package."""
    try:
        import zstandard
        compress = zstandard.ZstdCompressor().compress
    except ImportError:
        try:
            from compression.zstd import compress   # Python 3.14
        except ImportError:
            return None

    def pack(data):
        frame = compress(data)
        table = struct.pack("<III", len(frame), len(data), 1) + b"\0" + struct.pack("<I", 0x8F92EAB1)
        return frame + struct.pack("<II", 0x184D2A5E, len(table)) + table
    return pack


def test_verify():
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        man = fx.p(SLUG + ".manifest.json")
        code, out, err = py(VERIFY, man, "--images", fx.store)
        check("verify: a good fixture set", code == 0 and out.strip() == "verify-manifest: 1 manifest(s), 0 with problems", out + err)
        code, out, err = py(VERIFY, man)
        check("verify: images beside the manifest by default", code == 1 and "[image-missing]" in out, out)
        (fx.folder / IMG).write_bytes(fx.img)
        code, out, err = py(VERIFY, man)
        check("verify: the manifest's own folder", code == 0, out + err)
        (fx.folder / IMG).write_bytes(VHDX + b"A" * 503)
        code, out, err = py(VERIFY, man)
        check("verify: a wrong size is reported and not hashed", code == 1 and "[image-bytes]" in out and "[image-sha256]" not in out, out)
        (fx.folder / IMG).write_bytes(VHDX + b"B" * 504)
        code, out, err = py(VERIFY, man)
        check("verify: a wrong hash", code == 1 and "[image-sha256]" in out and len(out.splitlines()) == 2, out)
        (fx.folder / IMG).write_bytes(b"B" * 512)
        code, out, err = py(VERIFY, man)
        check("verify: a file without its container's signature is reported and not hashed",
              code == 1 and "[image-container]" in out and "[image-sha256]" not in out, out)
        (fx.folder / IMG).write_bytes(fx.img)
        good = fx.p(VIEW).read_bytes()
        fx.p(VIEW).write_bytes(good.replace(b"ext4", b"xt44", 1))
        code, out, err = py(VERIFY, man)
        check("verify: a view of the right size and other bytes", code == 1 and "[view-sha256]" in out and "[view-bytes]" not in out, out)
        fx.p(VIEW).write_bytes(good + b"x")
        code, out, err = py(VERIFY, man)
        check("verify: a view of another size is not hashed", code == 1 and "[view-bytes]" in out and "[view-sha256]" not in out, out)
        fx.p(VIEW).write_bytes(good)
        tally_bytes = fx.p(SLUG + ".tally.json").read_bytes()
        fx.p(SLUG + ".tally.json").write_bytes(tally_bytes.replace(b"ext4", b"xt44", 1))
        code, out, err = py(VERIFY, man)
        check("verify: a tally of other bytes", code == 1 and "[tally-sha256]" in out, out)
        fx.p(SLUG + ".tally.json").write_bytes(tally_bytes)
        zst = seekable_zst()
        if zst is None:
            print("note: neither zstandard nor compression.zstd found, the .zst checks of verify-manifest are skipped")
        else:
            dump_bytes = fx.p(DUMP).read_bytes()
            fx.p(DUMP + ".zst").write_bytes(zst(dump_bytes))
            fx.p(DUMP).unlink()
            code, out, err = py(VERIFY, man)
            check("verify: a dump as <file>.zst is read through its decompressed stream", code == 0, out + err)
            fx.p(DUMP + ".zst").write_bytes(zst(dump_bytes + b"x"))
            code, out, err = py(VERIFY, man)
            check("verify: a .zst that decompresses to another size", code == 1 and "[dump-bytes]" in out, out)
            fx.p(DUMP + ".zst").unlink()
            fx.p(DUMP).write_bytes(dump_bytes)
        (fx.folder / IMG).unlink()
        fx.p(DUMP).unlink()
        fx.p(SLUG + ".tally.json").unlink()
        code, out, err = py(VERIFY, man, "--images", fx.store)
        check("verify: the dump and tally the manifest names", code == 1 and "[dump-missing]" in out and "[tally-missing]" in out, out)
        fx.write(SLUG + ".manifest.json", "{")
        code, out, err = py(VERIFY, man, man)
        check("verify: an unreadable manifest, one line per problem, a summary", code == 1 and out.count("[manifest-json]") == 2
              and out.splitlines()[-1] == "verify-manifest: 2 manifest(s), 2 with problems", out)
    src = VERIFY.read_text(encoding="utf-8")
    check("verify-manifest.py imports nothing of the repository", "fixturelib" not in src and "sys.path" not in src)


# ---- publish.py and fetch.py -----------------------------------------------------------------------------------------------

def test_publish_fetch():
    try:
        import zstandard  # noqa: F401
    except ImportError:
        print("publish/fetch tests skipped: zstandard is not installed")
        return
    sys.path.insert(0, str(COMMON))
    import publish
    plan = [("a", 3, None), ("b", 3, None), ("c", 2, "ext4-1"), ("d", 1, None)]
    check("publish: the last release with room takes a new fixture, else the next N",
          publish.assign(plan, "ext4", 5) == {"a": "ext4-1", "b": "ext4-2", "c": "ext4-1", "d": "ext4-2"}, str(publish.assign(plan, "ext4", 5)))
    three = [("a", 4, "ext4-1"), ("b", 4, "ext4-1"), ("c", 4, None), ("d", 4, None), ("e", 4, None)]
    check("publish: a release is full at the number of fixtures too, the published ones counted",
          publish.assign(three, "ext4", 800, 2) == {"a": "ext4-1", "b": "ext4-1", "c": "ext4-2", "d": "ext4-2", "e": "ext4-3"}, str(publish.assign(three, "ext4", 800, 2)))
    check("publish: a fixture never moves", publish.assign([("a", 9, "ext4-7")], "ext4", 5) == {"a": "ext4-7"})
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        out, mirror, got = Path(tmp) / "out", Path(tmp) / "mirror", Path(tmp) / "got"
        man = fx.p(SLUG + ".manifest.json")
        args = ["ext4", "--manifests", fx.folder, "--store", fx.folder, fx.store, "--out", out, "--workers", "1"]
        code, o, err = py(PUBLISH, *args)
        m = json.loads(man.read_text(encoding="utf-8"))
        paths = [e["published"]["path"] for k in ("images", "views", "dumps", "tally") for e in m[k] if "published" in e]
        check("publish: each file of the fixture is compressed and gets a path in release ext4-1",
              code == 0 and len(paths) == 4 and all(p.startswith("ext4-1/") and p.endswith(".zst") for p in paths)
              and "compressed=4" in o and (out / (IMG + ".zst")).is_file(), o + err)
        before = man.read_text(encoding="utf-8")
        code, o, err = py(PUBLISH, *args)
        check("publish: a second run changes nothing", code == 0 and man.read_text(encoding="utf-8") == before
              and "compressed=0" in o and "manifests-rewritten=0" in o, o + err)
        code, o, err = py(LINT, fx.folder, "--root", fx.root, "--schemas", SCHEMAS, "--verbose")
        check("publish: the manifest with `published` lints clean", code == 0, o + err)
        for p in paths:   # a mirror: the layout of the download base
            (mirror / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(out / p.split("/", 1)[1], mirror / p)
        code, o, err = py(FETCH, "ext4", "--manifests", fx.folder, "--to", got, "--base-url", mirror.as_uri())
        check("fetch: every published file comes from the base", code == 0 and "fetched=4" in o and len(list(got.glob("*.zst"))) == 4, o + err)
        code, o, err = py(FETCH, "ext4", "--manifests", fx.folder, "--to", got, "--base-url", mirror.as_uri())
        check("fetch: files already there are not fetched again", code == 0 and "fetched=0 present=4" in o, o + err)
        code, o, err = py(VERIFY, man, "--images", got)
        check("verify: the fetched .zst check against the manifest", code == 0, o + err)
        (got / (IMG + ".zst")).unlink()
        bad = mirror / paths[0].split("/", 1)[0] / (IMG + ".zst")
        bad.write_bytes(bad.read_bytes()[:-1] + b"X")
        code, o, err = py(FETCH, "ext4", "--manifests", fx.folder, "--to", got, "--base-url", mirror.as_uri())
        check("fetch: a download that does not match the published hash fails and is not kept",
              code == 1 and "failed=1" in o and not (got / (IMG + ".zst")).exists() and not list(got.glob("*.part")), o + err)

# ---- compare.py ------------------------------------------------------------------------------------------------------------

CASES = [
    {"id": CASE, "expected": {"reader": "reads-as-valid", "checker": "no-change"}},
    {"id": "EXT4-SB-002", "expected": {"reader": "refuses", "checker": "report-only"}},
    {"id": "EXT4-OPS-001", "expected": {"reader": "unobserved", "checker": "unobserved"}},
    {"id": "EXT4-DIR-001", "expected": {"reader": "reads-as-valid", "checker": "no-change", "observed": {"reader": "refuses", "checker": "abort"}}},
]
INVARIANTS = [
    {"id": "EXT4-INV-DIR-007", "expected": {"reader": [{"path": "read", "action": "error-on-access"}, {"path": "mount", "action": "refuses"}],
                                            "checker": [{"tool": "e2fsck", "action": "fix-discards-data"}]}},
    {"id": "EXT4-INV-DIR-008", "expected": {"reader": [{"action": "unobserved"}]}},
]


def cmp_setup(tmp, mutate_obs=None, mutate_tally=None, cases=CASES, invariants=INVARIANTS, default_proof=True):
    fx = Fx(tmp)
    cat = Path(tmp) / "catalog"
    cat.mkdir()
    (cat / "cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cases), encoding="utf-8")
    (cat / "invariants.jsonl").write_text("".join(json.dumps(c) + "\n" for c in invariants), encoding="utf-8")
    obs = {"fixture": SLUG, "where": {"host": "h", "driver": "r", "tools": {"e2fsprogs": "1.47.4", "observe": "observe.py 1"}},
           "timestamp": "2026-12-20T10:00:00Z",
           "images": {IMG: {"sha256_before": sha(fx.img), "sha256_after": sha(fx.img)}},
           "cases": {CASE: {"present": True, "reader": "reads-as-valid", "checker": "no-change"}}, "disagreements": []}
    if mutate_obs:
        mutate_obs(obs)
    if default_proof:
        for o in obs["cases"].values():
            o.setdefault("proof", {"subject": 0, "control": 1})
    if mutate_tally:
        fx.edit(SLUG + ".tally.json", mutate_tally)
        aimed = json.loads(fx.p(SLUG + ".tally.json").read_text(encoding="utf-8"))["cases"]
        fx.edit(SLUG + ".build.json", lambda o: o["log"][1].update(cases_introduced=sorted(aimed)))
    op = Path(tmp) / "obs.json"
    op.write_text(json.dumps(obs), encoding="utf-8")
    return fx, op, cat


def run_compare(fx, op, cat, *extra):
    return py(COMPARE, "--manifest", fx.p(SLUG + ".manifest.json"), "--observation", op, "--catalog", cat, "--verbose", *extra)


def add_case(cid):
    def f(o):
        o["cases"][cid] = {"file": IMG, "at": "volume", "proof": {"contains": ["Inode"]}}
    return f


def test_compare():
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp)
        code, out, err = py(COMPARE, "--manifest", fx.p(SLUG + ".manifest.json"), "--observation", op, "--catalog", cat)
        check("compare: pass", code == 0 and out.strip() == f"compare {SLUG}: 1 cases, 1 pass, 0 fail, 0 unobserved", out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].update(reader="refuses"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a reader word mismatch fails", code == 1 and "1 fail" in out and "[reader-word]" in out, out + err)
    # the proof: subject and control exit codes
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, default_proof=False)
        code, out, err = run_compare(fx, op, cat)
        check("compare: an observation without proof exit codes fails", code == 1 and "[proof-missing]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].update(proof={"subject": 0, "control": 0}))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a control the proof passes fails the case", code == 1 and "[control-passes]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].update(proof={"subject": 0, "control": None}))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a case without a control passes", code == 0, out + err)
    for ctl, want in ((1, 0), (0, 1)):
        with tempfile.TemporaryDirectory() as tmp:
            fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].update(proof={"subject": 0, "control": ctl, "control_from": "checked"}))
            code, out, err = run_compare(fx, op, cat)
            check(f"compare: a volume case's control from the checked copy {'fails the proof: passes' if ctl else 'passes the proof: fails'}",
                  code == want and (ctl or "[control-passes]" in out), out + err)
    # dump self-inconsistencies are counted, never failed; a malformed one fails the fixture
    dsi = {"path": "/a", "fact": "mtime", "raw": "0xdb3aea00:00000000", "rendered": "2086-07-21", "decoded": "1950-06-15",
           "cause": "libext2fs __decode_extra_sec does not sign-extend"}
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o.update(dump_self_inconsistent=[dsi]))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a dump self-inconsistency is counted and passes", code == 0 and "1 dump self-inconsistent" in out and
              "[dump-self-inconsistent]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o.update(dump_self_inconsistent=[{k: v for k, v in dsi.items() if k != "cause"}]))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a self-inconsistency without a cause fails the fixture", code == 1 and
              "[dump-self-inconsistent-shape]" in out, out + err)
    # a packed fixture: a word that differs is diagnosed in isolation; the isolated words are compared when given
    packed_obs = lambda w: lambda o: o["cases"].update({CASE: {"present": True, "reader": w, "checker": "no-change"},  # noqa: E731
                                                        "EXT4-SB-002": {"present": False, "reader": "refuses", "checker": "report-only"}})
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, packed_obs("warn-continue"), add_case("EXT4-SB-002"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a differing word in a packed fixture asks for isolation", code == 1 and "[reader-word-packed]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        def iso(o):
            packed_obs("warn-continue")(o)
            o["cases"][CASE]["isolated"] = {"reader": "reads-as-valid", "checker": "no-change", "fixture": "scratch-1"}
        fx, op, cat = cmp_setup(tmp, iso, add_case("EXT4-SB-002"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: the isolated words are compared when the observation holds them", code == 0 and "2 pass" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        def iso_bad(o):
            packed_obs("warn-continue")(o)
            o["cases"][CASE]["isolated"] = {"reader": "warn-continue", "checker": "no-change", "fixture": "scratch-1"}
        fx, op, cat = cmp_setup(tmp, iso_bad, add_case("EXT4-SB-002"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: an isolated word that differs is a plain word failure", code == 1 and "[reader-word]" in out and
              "scratch-1" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].update(checker="abort"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a checker word mismatch fails", code == 1 and "[checker-word]" in out, out + err)
    # no checker word: said by the observation (`unchecked`) or lost, with and without an expected word
    unexpected = [dict(c, expected={"reader": "reads-as-valid"}) if c["id"] == CASE else c for c in CASES]
    for unchecked, cases, want in ((True, CASES, "[checker-missing]"), (False, CASES, "[checker-lost]"), (True, unexpected, None),
                                   (False, unexpected, "[checker-lost]")):
        with tempfile.TemporaryDirectory() as tmp:
            def no_word(o):
                o["checker_run"] = {"argv": ["x"], "exit": 0, "output": []}
                del o["cases"][CASE]["checker"]
                if unchecked:
                    o["cases"][CASE]["unchecked"] = True
            fx, op, cat = cmp_setup(tmp, no_word, cases=cases)
            code, out, err = run_compare(fx, op, cat)
            check(f"compare: no checker word, unchecked {unchecked}, {'none' if cases is unexpected else 'one'} expected",
                  (code, want is None or want in out) == (int(want is not None), True), out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].pop("reader"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a reader word the observation does not have fails", code == 1 and "[reader-missing]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].update(present=False))
        code, out, err = run_compare(fx, op, cat)
        check("compare: not present fails", code == 1 and "[not-present]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"].update({"EXT4-SB-002": {"present": False, "reader": "refuses", "checker": "report-only"}}),
                                add_case("EXT4-SB-002"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a refusal expected and observed passes", code == 0 and "2 cases, 2 pass" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"].update({"EXT4-SB-002": {"present": True, "reader": "reads-as-valid", "checker": "report-only"}}),
                                add_case("EXT4-SB-002"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a refusal expected and not observed fails", code == 1 and "[reader-word-packed]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, None, add_case("EXT4-MISSING-001"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a case missing from the catalog and the observation fails",
              code == 1 and "[catalog-missing]" in out and "[obs-missing]" in out and "2 cases, 1 pass, 1 fail" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, None, add_case("EXT4-SB-002"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a case missing from the observation fails", code == 1 and "[obs-missing]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["images"][IMG].update(sha256_after=sha(b"changed")))
        code, out, err = run_compare(fx, op, cat)
        check("compare: an image whose hash changed fails the fixture", code == 1 and "[image-changed]" in out and "1 fixture problem" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o.update(disagreements=[{"fact": "size of /a", "view": 3, "dump": 4}]))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a disagreement fails the fixture", code == 1 and "[disagreement]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["images"].clear())
        code, out, err = run_compare(fx, op, cat)
        check("compare: an image the observation does not hash fails", code == 1 and "[image-unobserved]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, None, lambda o: o["cases"][CASE].update(at="/zzz"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a case at a path not in the view fails", code == 1 and "[case-at]" in out, out + err)
    vol_claim = lambda fields: lambda o: o["cases"][CASE].update(at="volume", proof={"fields": fields})  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, None, vol_claim(["format", "ext4:block_size"]))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a volume case whose fields are keys of the volume line passes", code == 0, out + err)
        code, out, err = fx.lint()
        check("lint: a volume case whose fields are keys of the volume line is clean", code == 0, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, None, vol_claim(["ext4:no_such_key"]))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a volume case naming a key nowhere fails", code == 1 and "[case-fields]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, None, lambda o: o["cases"][CASE]["proof"].update(contains=["absent text"]))
        code, out, err = run_compare(fx, op, cat)
        check("compare: a proof line not in the dump fails", code == 1 and "[case-contains]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp)
        fx.edit(SLUG + ".build.json", lambda o: o["log"][1]["cases_introduced"].append("EXT4-SB-002"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: an aimed case the tally does not list fails", code == 1 and "[tally-missing]" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"].update({"EXT4-OPS-001": {"present": True, "reader": "reads-as-valid", "checker": "no-change"}}),
                                add_case("EXT4-OPS-001"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: an unobserved expectation is counted, not failed", code == 0 and "2 cases, 1 pass, 0 fail, 1 unobserved" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"].update({"EXT4-DIR-001": {"present": True, "reader": "refuses", "checker": "abort"}}),
                                add_case("EXT4-DIR-001"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: expected.observed is taken before expected", code == 0 and "2 pass" in out, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"].update({"EXT4-DIR-001": {"present": True, "reader": "reads-as-valid", "checker": "no-change"}}),
                                add_case("EXT4-DIR-001"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: the old expected is not used once there is an observed", code == 1 and "[reader-word-packed]" in out, out + err)
    # invariants: a list of entries is compared with any entry whose word matches
    for reader, checker, ok in (("error-on-access", "fix-discards-data", True), ("refuses", "fix-discards-data", True),
                                ("reads-as-valid", "fix-discards-data", False), ("error-on-access", "no-change", False)):
        with tempfile.TemporaryDirectory() as tmp:
            fx, op, cat = cmp_setup(tmp, lambda o: o["cases"].update({"EXT4-INV-DIR-007": {"present": True, "reader": reader, "checker": checker}}),
                                    add_case("EXT4-INV-DIR-007"))
            code, out, err = run_compare(fx, op, cat)
            check(f"compare: invariant entries, reader {reader} checker {checker}", (code == 0) == ok, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"].update({"EXT4-INV-DIR-008": {"present": True, "reader": "not-detected"}}),
                                add_case("EXT4-INV-DIR-008"))
        code, out, err = run_compare(fx, op, cat)
        check("compare: an invariant with only unobserved entries is unobserved; no checker expected, none compared",
              code == 0 and "1 unobserved" in out, out + err)
    # report file
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat = cmp_setup(tmp, lambda o: o["cases"][CASE].update(reader="refuses"))
        rep = Path(tmp) / "rep.txt"
        code, out, err = py(COMPARE, "--manifest", fx.p(SLUG + ".manifest.json"), "--observation", op, "--catalog", cat, "--report", rep)
        check("compare: --report holds the details, stdout one line", code == 1 and len(out.splitlines()) == 1 and
              CASE in rep.read_text(encoding="utf-8"), out)
        code, out, err = py(COMPARE, "--manifest", fx.p("none.manifest.json"), "--observation", op, "--catalog", cat)
        check("compare: an unreadable manifest is exit 2", code == 2, out + err)


# ---- prove.py --------------------------------------------------------------------------------------------------------------

PROVE = COMMON / "prove.py"


def prove_setup(tmp, mutate_obs=None, mutate_tally=None, scripts=(CASE,), cases=None):
    cases = cases or [dict(CASES[0], build=[{"by": "writer", "writer": "ext4 driver", "options": [], "era": "latest", "how": "x"}],
                           status="hypothesis", confidence="sourced")] + CASES[1:]
    fx, op, cat = cmp_setup(tmp, mutate_obs, mutate_tally, cases=cases)
    root = Path(tmp) / "root"
    for cid in scripts:
        for kind in ("triggers", "proofs"):
            p = root / "catalog" / "ext4" / kind / f"{cid}.sh"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("#!/bin/sh\n", encoding="utf-8")
    return fx, op, cat, root, Path(tmp) / "unit"


def run_prove(fx, op, cat, root, unit, *extra):
    code, out, err = py(PROVE, "--manifest", fx.p(SLUG + ".manifest.json"), "--observation", op, "--catalog", cat, "--unit", unit,
                        "--root", root, *extra)
    recs = [json.loads(l) for l in (unit / "out.jsonl").read_text(encoding="utf-8").splitlines()] if (unit / "out.jsonl").exists() else []
    return code, out, err, recs


def test_prove():
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp)
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        check("prove: a passing case is proven, one line", code == 0 and len(out.splitlines()) == 1 and len(recs) == 1, out + err)
        r = recs[0] if recs else {}
        check("prove: status, confidence, trigger, proof, producible_by",
              r.get("status") == "proven" and r.get("confidence") == "observed" and r.get("producible_by") == "latest-driver"
              and r.get("trigger") == f"catalog/ext4/triggers/{CASE}.sh" and r.get("proof") == f"catalog/ext4/proofs/{CASE}.sh",
              str(r))
        check("prove: expected.observed", r.get("expected", {}).get("observed") == {
            "reader": "reads-as-valid", "checker": "no-change", "fixture": SLUG, "driver": "linux 7.3.0",
            "tools": "e2fsprogs 1.47.4", "at": "2026-12-20T10:00:00Z"} and r["expected"].get("reader") == "reads-as-valid", str(r))
        log = (unit / "log.md").read_text(encoding="utf-8")
        check("prove: log.md ends with the RECORDS line merge.py reads", log.rstrip().endswith("RECORDS 1"), log)
        (unit / "MERGED").write_text("", encoding="utf-8")
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        check("prove: a merged unit is refused (exit 2)", code == 2, out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp, lambda o: o["cases"][CASE].update(proof={"subject": 0, "control": 0}))
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        check("prove: a failing case is not proven and listed", code == 1 and recs == [] and
              "[control-passes]" in (unit / "failing.txt").read_text(encoding="utf-8"), out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp, lambda o: o.update(disagreements=[{"fact": "size"}]))
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        check("prove: a fixture problem proves nothing", code == 1 and recs == [] and
              "[disagreement]" in (unit / "failing.txt").read_text(encoding="utf-8"), out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp, scripts=())
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        check("prove: a case without its trigger and proof is not proven", code == 1 and recs == [] and
              "[script-missing]" in (unit / "failing.txt").read_text(encoding="utf-8"), out + err)
    # an unobserved expectation: filled from the observation in a one-case fixture, needs isolation in a packed one
    unobs = [dict(CASES[2], build={"by": "field-edit", "base": "fresh image", "edits": []})]
    with tempfile.TemporaryDirectory() as tmp:
        def only_ops(o):
            o["cases"] = {"EXT4-OPS-001": {"present": True, "reader": "warn-continue", "checker": "no-change"}}
        def ops_tally(o):
            o["cases"] = {"EXT4-OPS-001": o["cases"][CASE]}
        fx, op, cat, root, unit = prove_setup(tmp, only_ops, ops_tally, scripts=("EXT4-OPS-001",), cases=unobs)
        fx.edit(SLUG + ".build.json", lambda o: o["log"][1].update(cases_introduced=["EXT4-OPS-001"]))
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        r = recs[0] if recs else {}
        check("prove: an unobserved expectation is filled from a one-case fixture; a field edit is producible_by none",
              code == 0 and r.get("expected", {}).get("observed", {}).get("reader") == "warn-continue" and r.get("producible_by") == "none",
              out + err + str(r))
    with tempfile.TemporaryDirectory() as tmp:
        def two(o):
            o["cases"]["EXT4-OPS-001"] = {"present": True, "reader": "warn-continue", "checker": "no-change"}
        fx, op, cat, root, unit = prove_setup(tmp, two, add_case("EXT4-OPS-001"), scripts=(CASE, "EXT4-OPS-001"),
                                              cases=[dict(CASES[0], build={"by": "writer", "writer": "mke2fs", "options": ["-d x"]})] + unobs)
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        check("prove: in a packed fixture an unobserved case needs isolation; a tool writer with options is latest-tools-option",
              code == 1 and [x["id"] for x in recs] == [CASE] and recs[0]["producible_by"] == "latest-tools-option" and
              "[needs-isolation]" in (unit / "failing.txt").read_text(encoding="utf-8"), out + err)
    # --observation-wins: a word that differs in an own fixture is written as observed, with a note
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp, lambda o: o["cases"][CASE].update(checker="fix-no-loss"))
        code, out, err, recs = run_prove(fx, op, cat, root, unit)
        check("prove: a differing checker word is not proven without --observation-wins", code == 1 and recs == [], out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp, lambda o: o["cases"][CASE].update(checker="fix-no-loss"))
        code, out, err, recs = run_prove(fx, op, cat, root, unit, "--observation-wins", CASE)
        r = recs[0] if recs else {}
        check("prove --observation-wins: the observed word goes in expected.observed and notes says what changed",
              code == 0 and r.get("expected", {}).get("observed", {}).get("checker") == "fix-no-loss"
              and r["expected"].get("checker") == "no-change"
              and "checker fix-no-loss where Phase 1 expected no-change" in r.get("notes", ""), out + err + str(r))
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp, lambda o: o["cases"][CASE].update(checker="fix-no-loss",
                                                                                     proof={"subject": 0, "control": 0}))
        code, out, err, recs = run_prove(fx, op, cat, root, unit, "--observation-wins", CASE)
        check("prove --observation-wins: refused when the case fails on more than a word", code == 1 and recs == [] and
              "[observation-wins-refused]" in (unit / "failing.txt").read_text(encoding="utf-8"), out + err)
    with tempfile.TemporaryDirectory() as tmp:
        fx, op, cat, root, unit = prove_setup(tmp)
        code, out, err, recs = run_prove(fx, op, cat, root, unit, "--observation-wins", CASE)
        check("prove --observation-wins: a case that passes anyway is proven as usual and named in log.md",
              code == 0 and len(recs) == 1 and "Phase 2" not in recs[0].get("notes", "") and
              "--observation-wins unused" in (unit / "log.md").read_text(encoding="utf-8"), out + err)


# ---- migrate-build-log.py, regen-fixture.py --readme-only -----------------------------------------------------------------------

MIGRATE = COMMON / "migrate-build-log.py"
REGEN = COMMON / "regen-fixture.py"


def old_record(repo_path):
    """A build record of the previous schema: configuration, a top-level case list, `cases` on each entry, machine paths, a
    store copy."""
    work = "/root/corpus-build-x/" + SLUG
    return {"$schema": "../../schemas/fixture-build-3.schema.json", "fixture": SLUG, "catalog": "ext4",
            "configuration": {"size": "2M", "format_argv": ["mkfs.ext4", "-b", "4096"], "mount": []},
            "dependencies": [{"name": "e2fsprogs", "version": "1.47.4", "role": "format-tool"}],
            "cases": [CASE, "EXT4-SB-002"],
            "log": [{"timestamp": "2026-12-20T09:40:00.000Z", "on": "linux-host", "kind": "run",
                     "argv": ["truncate", "-s", "2M", f"{work}/{IMG}"], "exit": 0, "ended": "2026-12-20T09:40:00.010Z", "cases": []},
                    {"timestamp": "2026-12-20T09:40:01.000Z", "on": "linux-host", "kind": "run",
                     "argv": ["env", "E2FSPROGS_FAKE_TIME=1", "/opt/corpus/e2fsprogs-1.47.4/sbin/mkfs.ext4", "-q", "-F", "-b", "4096",
                              f"{work}/{IMG}"], "exit": 0, "ended": "2026-12-20T09:40:01.200Z", "cases": []},
                    {"timestamp": "2026-12-20T09:40:02.000Z", "on": "linux-host", "kind": "run",
                     "argv": ["/opt/corpus/vm/vm-run.sh", "--disk", f"{work}/{IMG}", "--", "python3", f"{repo_path}/x/vmjob.py"],
                     "exit": 0, "ended": "2026-12-20T09:40:09.000Z", "cases": [CASE]},
                    {"timestamp": "2026-12-20T09:40:03.000Z", "on": "build-vm", "kind": "run", "argv": ["mount", "-t", "ext4", "/dev/vda", "/run/m"],
                     "exit": 0, "ended": "2026-12-20T09:40:03.100Z", "cases": []},
                    {"timestamp": "2026-12-20T09:40:04.000Z", "on": "build-vm", "kind": "run",
                     "argv": ["/usr/bin/python3", f"{repo_path}/tools/corpus/common/content.py", "write", "/run/m/cases/a"],
                     "exit": 0, "ended": "2026-12-20T09:40:04.100Z", "cases": [CASE]},
                    {"timestamp": "2026-12-20T09:40:10.000Z", "on": "linux-host", "kind": "note",
                     "text": "the build edited the image on the host between driver steps: tune2fs -O x $IMG", "cases": []},
                    {"timestamp": "2026-12-20T09:40:11.000Z", "on": "linux-host", "kind": "run",
                     "argv": ["cp", "--sparse=always", f"{work}/{IMG}", f"{repo_path}/images/ext4/{IMG}"], "exit": 0,
                     "ended": "2026-12-20T09:40:11.010Z", "cases": []}]}


def test_migrate():
    if STUB:
        print("SKIPPED test_migrate: it needs ext4's Phase 2 plug-in, whose corpus is not checked out here (run it on corpus-ext4)")
        return
    sys.path.insert(0, str(COMMON))
    main_repo = str(fl.main_checkout().resolve()).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):/(.*)$", main_repo)
    as_wsl = f"/mnt/{m.group(1).lower()}/{m.group(2)}" if m else main_repo
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        old = old_record(as_wsl + "/.claude/worktrees/w1")
        fx.json(SLUG + ".build.json", old)
        code, out, err = py(MIGRATE, fx.folder, "--check")
        check("migrate-build-log --check: says what it would do, writes nothing", code == 0 and "check: none written" in out
              and json.loads(fx.p(SLUG + ".build.json").read_text(encoding="utf-8")) == old, out + err)
        code, out, err = py(MIGRATE, fx.folder)
        b = json.loads(fx.p(SLUG + ".build.json").read_text(encoding="utf-8"))
        check("migrate-build-log: migrated, one line per record and a summary", code == 0 and "1 migrated" in out, out + err)
        check("migrate-build-log: no configuration, no top-level cases, the current schema",
              "configuration" not in b and "cases" not in b and b["$schema"] == fl.schema_ref("build"), str(b))
        argvs = [e.get("argv") for e in b["log"]][1:]   # the first entry is the note that keeps a listed case
        check("migrate-build-log: the store copy is gone", not any(a and a[0] == "cp" for a in argvs), str(argvs))
        check("migrate-build-log: placeholders and bare names",
              argvs[0] == ["truncate", "-s", "2M", "$WORK/" + IMG]
              and argvs[1][2] == "$TOOLS/e2fsprogs-1.47.4/sbin/mkfs.ext4"
              and argvs[2][-1] == "$REPO/x/vmjob.py" and argvs[2][0] == "$TOOLS/vm/vm-run.sh"
              and argvs[4][:2] == ["python3", "$REPO/tools/corpus/common/content.py"] and argvs[4][-1] == "$MOUNT/cases/a", str(argvs))
        check("migrate-build-log: cases_introduced only where a step introduced cases; a listed case no step introduces kept in a note",
              [e.get("cases_introduced") for e in b["log"]] == [["EXT4-SB-002"], None, None, [CASE], None, [CASE], None]
              and not any("cases" in e for e in b["log"]) and fl.aimed_cases(b) == sorted([CASE, "EXT4-SB-002"]), str(b["log"]))
        check("migrate-build-log: a design's $IMG in a note names the image", b["log"][-1]["text"].endswith("tune2fs -O x $WORK/" + IMG),
              b["log"][-1]["text"])
        check("migrate-build-log: the log says the configuration", fl.log_configuration(b) == {
            "size": "2M", "format_argv": ["mkfs.ext4", "-b", "4096"], "mount": []}, str(fl.log_configuration(b)))
        problems = [c for e in b["log"] for s in fl.strings(e) for c, _ in fl.path_problems(s)]
        check("migrate-build-log: the migrated log passes the placeholder checks", problems == [], problems)
        if HAVE_JSONSCHEMA:
            check("migrate-build-log: the record validates", fl.Schemas().file_problems(fx.p(SLUG + ".build.json")) == [],
                  fl.Schemas().file_problems(fx.p(SLUG + ".build.json")))
        code, out, err = py(MIGRATE, fx.folder)
        check("migrate-build-log: a migrated record is left alone", code == 0 and "0 migrated" in out and "1 already current" in out,
              out + err)
        # refused: the log does not say the configuration
        bad = old_record(as_wsl)
        bad["configuration"]["format_argv"] = ["mkfs.ext4", "-b", "1024"]
        fx.json(SLUG + ".build.json", bad)
        code, out, err = py(MIGRATE, fx.folder)
        check("migrate-build-log: a record whose log does not say its configuration is not migrated",
              code == 1 and "not migrated" in out and json.loads(fx.p(SLUG + ".build.json").read_text(encoding="utf-8")) == bad, out)
    # the readme's generated facts paragraph keeps the purpose
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fx(tmp)
        fx.edit(SLUG + ".tally.json", lambda o: o["images"][0]["volume"].update({"ext4:sb.block_size": 4096, "ext4:sb.inode_size": 256}))
        fx.write(SLUG + ".readme.md", f"# {SLUG}\n\nThe large fixture of file-level cases.\n")
        code, out, err = py(REGEN, "ext4", SLUG, "--readme-only", "--root", fx.root)
        text = fx.p(SLUG + ".readme.md").read_text(encoding="utf-8")
        check("regen --readme-only: the facts paragraph from the log and the tally, then the purpose",
              text.startswith(f"# {SLUG}\n\n**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB "
                              "blocks, 256-byte inodes; features extent; no journal.\n\nThe large fixture of file-level cases.\n"),
              f"{code} {out} {err} {text}")
        code, out, err = py(REGEN, "ext4", SLUG, "--readme-only", "--root", fx.root)
        check("regen --readme-only: a second run gives the same readme", code == 0 and fx.p(SLUG + ".readme.md").read_text(encoding="utf-8") == text,
              out + err)
        fx.p(SLUG + ".build.json").unlink()
        code, out, err = py(REGEN, "ext4", SLUG, "--readme-only", "--root", fx.root)
        check("regen: no build log, nothing to regenerate from", code == 1 and "build log" in out, out + err)


def test_case_at_facts():
    """case-at: a path the view cannot list is checked against the tally's facts."""
    lines = [{"volume": {"format": "ext4"}}, {"path": "/", "object": 2}, {"path": "/a", "object": 12}]
    facts = {"/raw\\x8e": {"ext4:inode.number": 13}, "/b": {"ext4:inode.number": 12}}

    def got(at, **how):
        return [c for c, _ in fl.case_problems("X", {"at": at}, ["i"], "i", lines, {}, facts, None, **how)]
    check("case-at: a path only the facts name, its object not in the view, passes", got("/raw\\x8e") == [])
    check("case-at: a path neither the view nor the facts name fails", got("/zzz") == ["case-at"])
    check("case-at: a path whose object the view shows elsewhere fails", got("/b") == ["case-at"])
    check("case-at: after a replay the object may have another name", got("/b", after_replay=True) == [] and got("/zzz", after_replay=True) == ["case-at"])
    # LVM-like: objects that are no files and have no number, several to a line of the view
    lines.append({"path": "/vg/a", "size": 1, "t:lines": 1})
    facts.update({"/vg/a": {}, "/vg/a#2": {"t:seg.n": 2}, "/@pv1": {"t:pv.n": 1}})

    def seg(at, view_path=None, fields=()):
        entry = {"at": at, **({"proof": {"fields": list(fields)}} if fields else {})}
        return [c for c, _ in fl.case_problems("X", entry, ["i"], "i", lines, {}, facts, None, view_path)]
    of = lambda p: p.split("#")[0]  # noqa: E731
    check("case-at: a second segment is an object of the facts", seg("/vg/a#2") == [] and seg("/vg/a#2", of) == [] and seg("/@pv1", of) == [])
    check("case-at: a segment nobody has fails, also when its volume is in the view", seg("/vg/a#9") == ["case-at"] and seg("/vg/a#9", of) == ["case-at"])
    check("case-fields: view_path finds the segment's line", seg("/vg/a#2", of, ["t:lines", "t:seg.n"]) == [] and seg("/vg/a#2", None, ["t:lines"]) == ["case-fields"])


PARTS = [test_logger_ps1, test_logger, test_lint, test_new_fixture, test_compare, test_prove, test_logger_ps1_placeholders, test_migrate,
         test_verify, test_publish_fetch, test_schemas, test_case_at_facts]   # the longest first


def side_by_side():
    """Every part as a process of its own, four at a time; (checks, failures). A part that ends without its count is a failure."""
    def run(part):
        return subprocess.run([sys.executable, __file__, *sys.argv[1:], part.__name__], capture_output=True, text=True)
    total = failed = 0
    with ThreadPoolExecutor(4) as pool:
        for part, p in zip(PARTS, pool.map(run, PARTS)):
            *lines, last = p.stdout.splitlines() or [""]
            m = re.fullmatch(r"(\d+) checks, (\d+) failure\(s\)", last)
            print("".join(x + "\n" for x in lines) + p.stderr, end="")
            if not m or p.returncode != (int(m[2]) > 0):
                print(f"FAIL {part.__name__} ended with exit {p.returncode}: {last}")
            total, failed = total + int(m[1] if m else 0), failed + (int(m[2]) if m and p.returncode == (int(m[2]) > 0) else 1)
    return total, failed


def main():   # with names, only those parts, in this process
    global checks, failures
    given = sys.argv[1:]
    if "--shared" in given[:-1]:
        i = given.index("--shared")
        del given[i:i + 2]
    names = given
    if not names:
        checks, failures = side_by_side()
    if unknown := set(names) - {p.__name__ for p in PARTS}:
        sys.exit(f"no such part: {', '.join(sorted(unknown))}")
    for part in PARTS:
        if part.__name__ in names:
            part()
    print(f"{checks} checks, {failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
