#!/usr/bin/env python3
"""Tests of the builds that start from a finished disk (fromstore.py: kind `closed`, "base_fixture"), of the reference reader's name
(expect.py) and of build-design.sh --no-observe. The builds themselves run in a copy of the tools and need root and qemu-img (WSL).
Run: python tools/corpus/phase2/tests/test_fromstore.py   (exit 1 on a failed expectation)"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
PHASE2 = REPO / "tools" / "corpus" / "phase2"
checks = failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail != "" else ""))


with tempfile.TemporaryDirectory() as t:
    skills = Path(t) / "skills"
    for name, more in (("tsr", "    REFERENCE_READER = 'windows-server-2025'\n"), ("tsl", "")):
        (skills / f"corpus-{name}" / "scripts").mkdir(parents=True)
        (skills / f"corpus-{name}" / "scripts" / "phase2.py").write_text(
            f"import formats\nclass F(formats.Format):\n    KERNEL_PROBLEMS = 'x'\n{more}FORMAT = F()\n")
        (Path(t) / name).mkdir()
    os.environ["CORPUS_PLUGINS"] = str(skills)
    sys.path[:0] = [str(PHASE2), str(PHASE2.parent / "common")]
    import expect  # noqa: E402
    import exposes  # noqa: E402

    other, linux = expect.Exfat(Path(t) / "tsr"), expect.Catalog(Path(t) / "tsl")
    check("the reader's name from the plug-in", other.reader_name == "windows-server-2025", other.reader_name)
    check("Linux where it says none", linux.reader_name == "Linux" and linux.differs_file == "linux-differs")
    check("Linux without a plug-in", expect.Catalog(Path(t) / "none").reader_name == "Linux")
    (Path(t) / "tsr" / "reader-differs.tsv").write_text("image\tdifference\nx\ty\n")
    found = expect.Exfat(Path(t) / "tsr")
    check("reader-differs.tsv where it is there", found.differs_file == "reader-differs" and "x" in found.differs, found.differs)
    del os.environ["CORPUS_PLUGINS"]
    check("a closed design's cases need a shows line", exposes.unsaid({"closed": {}, "cases": ["A-001", "A-002"], "shows": {"A-001": "x"}}) == (["A-002"], 2))


def builds(repo):
    for d in ("tools/corpus", "schemas"):
        shutil.copytree(REPO / d, repo / d, ignore=shutil.ignore_patterns("tests", "__pycache__"))
    (repo / ".git").mkdir()
    images, designs, store = repo / "images/tst", repo / "catalog/tst/designs", repo / "store/tst"
    for d in (images, designs, store, repo / "catalog/tst/jobs", repo / "skills/corpus-tst/scripts", repo / "in"):
        d.mkdir(parents=True)
    (repo / "skills/corpus-tst/scripts/phase2.py").write_text("import formats\nclass F(formats.Format):\n    KERNEL_PROBLEMS = 'x'\nFORMAT = F()\n")
    (repo / "catalog/tst/cases.jsonl").write_text("")
    (repo / "env.tsv").write_text("linux\t7.3.0\tv7.3\n")
    env = {**os.environ, "CORPUS_PLUGINS": str(repo / "skills"), "CORPUS_ENV": str(repo / "env.tsv"),
           "CORPUS_IMAGE_STORE": str(repo / "store"), "CORPUS_UNPACK_DIR": str(repo)}

    def run(script, *args):
        r = subprocess.run([sys.executable, str(repo / "tools/corpus" / script), *args], cwd=repo, env=env, capture_output=True, text=True)
        return r.returncode, (r.stdout + r.stderr).strip()

    def begin(slug, design):
        (designs / f"{slug}.json").write_text(json.dumps({"slug": slug, **design}))
        (images / f"{slug}.build.json").write_text(json.dumps({"$schema": "../../schemas/fixture-build-5.schema.json", "fixture": slug,
                                                              "catalog": "tst", "dependencies": [], "log": []}))
        return run("phase2/build.py", slug, "--work", str(repo / "work"))

    record = lambda slug: json.loads((images / f"{slug}.build.json").read_text())  # noqa: E731
    raw = bytes(range(256)) * 4096   # 1 MiB
    (repo / "in/disk.raw").write_bytes(raw)
    (repo / "in/job.log").write_text("done")
    (repo / "catalog/tst/jobs/make.ps1").write_bytes(b"format C:\\x\r\n")
    a_closed = {"writer": "w2025", "build": "Server 2025, 26100", "job": "catalog/tst/jobs/make.ps1", "log": "in/job.log", "image": "in/disk.raw"}
    code, said = begin("tst-c-a", {"cases": ["TST-VAL-A-001"], "configuration": {}, "closed": a_closed})
    check("a closed build", code == 0, said)
    b = record("tst-c-a")
    check("the record", b.get("kind") == "closed" and b["closed"]["image_sha256"] == hashlib.sha256(raw).hexdigest()
          and b["closed"]["job_text"] == "format C:\\x\n" and b["closed"]["log_sha256"] == hashlib.sha256(b"done").hexdigest()
          and b["closed"]["writer"] == "w2025" and b["log"][-1]["cases_introduced"] == ["TST-VAL-A-001"], b)
    code, said = run("common/replay.py", "tst-c-a", "--work", str(repo / "replay"))
    check("replay checks the hash", code == 0 and "not rebuilt" in said, said)
    b["closed"]["image_sha256"] = "0" * 64
    (images / "tst-c-a.build.json").write_text(json.dumps(b))
    code, said = run("common/replay.py", "tst-c-a", "--work", str(repo / "replay"))
    check("replay: another disk", code == 1, said)
    b["closed"]["image_sha256"] = hashlib.sha256(raw).hexdigest()
    (images / "tst-c-a.build.json").write_text(json.dumps(b))
    code, said = run("common/lint-fixture.py", "images/tst/tst-c-a.build.json", "--verbose")
    check("lint takes the record", not any(x in said for x in ("build-schema", "closed-job", "machine-path")), said)
    code, said = run("phase2/finished.py", "--stale", "tst")
    check("not stale", code == 0, said)
    (repo / "catalog/tst/jobs/make.ps1").write_bytes(b"format C:\\y\n")
    code, said = run("phase2/finished.py", "--stale", "tst")
    check("the job file changed", code == 1 and "job file" in said, said)

    stored = store / "tst-c-a-img0.vhdx"
    (images / "tst-c-a.manifest.json").write_text(json.dumps({"images": [{"file": stored.name, "sha256": hashlib.sha256(stored.read_bytes()).hexdigest()}]}))
    edit = {"base_fixture": "tst-c-a", "steps": [{"where": "host", "case": ["TST-VAL-B-001"], "argv": ["$POKE", "$IMG", "4096", "deadbeef"]}]}
    code, said = begin("tst-c-edit", edit)
    check("a build on a stored base", code == 0, said)
    b = record("tst-c-edit")
    check("the record names the base", b.get("base_fixture", {}).get("slug") == "tst-c-a" and b["base_fixture"]["images"][0]["file"] == stored.name, b)
    want = raw[:4096] + bytes.fromhex("deadbeef") + raw[4100:]
    probe = ("import sys, json; sys.path[:0] = ['tools/corpus/phase2', 'tools/corpus/common']\nimport replay as r, envlib as el, pathlib\n"
             "el.use('tst'); b = json.load(open('images/tst/tst-c-edit.build.json')); w = pathlib.Path('again'); w.mkdir()\n"
             "_, s = r.recipe(b); r.rebuild(b, w.resolve(), s, len(s))")
    r = subprocess.run([sys.executable, "-c", probe], cwd=repo, env=env, capture_output=True, text=True)
    check("replay starts from the base", r.returncode == 0 and (repo / "again/tst-c-edit-img0.dd").read_bytes() == want, r.stderr[-400:])
    stored.write_bytes(stored.read_bytes() + b"x")
    code, said = begin("tst-c-edit", edit)
    check("a base that is not its manifest's", code == 1 and "SHA-256" in said, said)


if os.name == "posix" and os.geteuid() == 0 and shutil.which("qemu-img"):
    with tempfile.TemporaryDirectory() as t:
        builds(Path(t))
else:
    print("builds skipped (they need root and qemu-img)")

if os.name == "posix":   # build-design.sh --no-observe, with stand-ins for the tools
    with tempfile.TemporaryDirectory() as t:
        repo = Path(t)
        p2, common = repo / "tools/corpus/phase2", repo / "tools/corpus/common"
        for d in (p2, common, repo / "catalog/tst/designs"):
            d.mkdir(parents=True)
        shutil.copy(PHASE2 / "build-design.sh", p2)
        for f in (p2 / "finished.py", p2 / "exposes.py", p2 / "build.py", common / "new-fixture.py", common / "tally.py", common / "replay.py"):
            f.write_text("")
        (common / "fixturelib.py").write_text("def image_dir(f): return f")
        for f in (p2 / "observe.py", common / "regen-fixture.py", common / "lint-fixture.py"):
            f.write_text("raise SystemExit('must not run')")
        (repo / "catalog/tst/designs/tst-a-b.json").write_text("{}")
        r = subprocess.run(["bash", "tools/corpus/phase2/build-design.sh", "--no-observe", "tst-a-b"], cwd=repo, capture_output=True, text=True,
                           env={**os.environ, "CORPUS_WORK_ROOT": t})
        check("--no-observe stops before the observation", r.returncode == 0 and "built, not observed" in r.stdout, r.stdout + r.stderr)

print(f"test_fromstore: {checks} checks, {failures} failed")
sys.exit(1 if failures else 0)
