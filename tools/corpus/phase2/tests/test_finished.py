#!/usr/bin/env python3
"""Tests for finished.py and build-design.sh --resume.
The script itself runs with stand-ins for the tools, on Linux only.
Run: python tools/corpus/phase2/tests/test_finished.py   (exit 1 on a failed expectation)"""
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

PHASE2 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PHASE2))
import finished as fi  # noqa: E402

checks = failures = 0


def check(name, cond, detail=""):
    global checks, failures
    checks += 1
    if not cond:
        failures += 1
        print(f"FAIL {name}" + (f": {detail}" if detail != "" else ""))


with tempfile.TemporaryDirectory() as t:
    repo = Path(t)
    os.environ["CORPUS_IMAGE_STORE"] = str(repo / "store")
    images, store = repo / "images" / "tst", repo / "store" / "tst"
    design = repo / "catalog" / "tst" / "designs" / "tst-a.json"
    for d in (images, store, design.parent):
        d.mkdir(parents=True)
    files = {design: "{}", images / "tst-a.build.json": "{}", images / "tst-a.view.jsonl": "{}\n", images / "tst-a.readme.md": "x"}
    for p, text in files.items():
        p.write_text(text)
    image = store / "tst-a-img0.vhdx"
    image.write_bytes(b"image")
    (images / "tst-a.manifest.json").write_text(json.dumps({"images": [{"file": image.name, "bytes": 5, "sha256": hashlib.sha256(b"image").hexdigest()}]}))

    def is_set():
        fi.mark("tst-a", repo).write_text(json.dumps(fi.state("tst-a", repo)))

    why = lambda: fi.why_not("tst-a", repo)  # noqa: E731
    check("complete files alone do not say finished", why() == "no build of it ended clean here", why())
    fi.mark("tst-a", repo).parent.mkdir(parents=True)
    is_set()
    check("finished", why() is None, why())
    (images / "tst-a.readme.md").write_text("a person's words")
    check("the readme does not count", why() is None, why())
    for p in (design, images / "tst-a.build.json", images / "tst-a.view.jsonl", image):
        old = p.read_bytes()
        p.write_bytes(old + b" ")
        check(f"{p.name} changed", why() == f"changed since: {p.name}", why())
        p.unlink()
        check(f"{p.name} gone", why() == f"changed since: {p.name}", why())
        p.write_bytes(old)
    check("finished again", why() is None, why())
    (images / "tst-a.tally.json").write_text("{}")
    check("a new file", why() == "changed since: tst-a.tally.json", why())
    is_set()
    image.unlink()
    is_set()
    check("no image in the store is never finished", why() == f"changed since: {image.name}", why())
    image.write_bytes(b"image")
    is_set()
    fi.mark("tst-a", repo).write_text(fi.mark("tst-a", repo).read_text()[:20])
    check("a cut-off mark is none", why() == "no build of it ended clean here", why())

if os.name == "posix":
    with tempfile.TemporaryDirectory() as t:
        repo = Path(t)
        p2, common, images, store = repo / "tools/corpus/phase2", repo / "tools/corpus/common", repo / "images/tst", repo / "store/tst"
        for d in (p2, common, images, store, repo / "catalog/tst/designs", repo / "bin"):
            d.mkdir(parents=True)
        for f in ("build-design.sh", "finished.py"):
            shutil.copy(PHASE2 / f, p2)
        for f in ("fixturelib.py", "memlimit.py"):
            shutil.copy(PHASE2.parent / "common" / f, common)
        for f in (p2 / "exposes.py", p2 / "observe.py", common / "new-fixture.py", common / "tally.py", common / "lint-fixture.py", common / "fixture-log.py"):
            f.write_text("")
        (common / "store-pack.py").write_text("print('packed')")
        (p2 / "build.py").write_text("import pathlib\nprint('built')\npathlib.Path('images/tst/tst-a.build.json').write_text('{}')\n"
                                     "pathlib.Path('store/tst/tst-a-img0.vhdx').write_text('image')\n")
        (common / "regen-fixture.py").write_text("import json, pathlib\npathlib.Path('images/tst/tst-a.manifest.json').write_text(json.dumps({'images': [{'file': 'tst-a-img0.vhdx'}]}))\n")
        (common / "replay.py").write_text("import os\nif os.environ.get('STOP'): os.kill(os.getppid(), 9)\n")
        (repo / "bin/qemu-img").write_text("#!/bin/sh\necho '{\"virtual-size\": 5}'\n")
        (repo / "bin/qemu-img").chmod(0o755)
        (repo / "catalog/tst/designs/tst-a.json").write_text("{}")

        def build(*args, **env):
            env = {**{k: v for k, v in os.environ.items() if k != "CORPUS_PACK_STORE"}, "CORPUS_IMAGE_STORE": str(repo / "store"), "PATH": f"{repo / 'bin'}:{os.environ['PATH']}", **env}
            r = subprocess.run(["bash", str(p2 / "build-design.sh"), *args, "tst-a"], cwd=repo, env=env, capture_output=True, text=True)
            return r.returncode, r.stdout, r.stderr

        r = build("--resume", STOP="1")
        check("a build that is killed before its replay", r[0] == -signal.SIGKILL and "built" in r[1] and (images / "tst-a.manifest.json").is_file(), r)
        r = build("--resume")
        check("is made anew", r[0] == 0 and "built" in r[1] and "packed" in r[1] and not r[2], r)
        r = build("--resume")
        check("a finished one is not", r[0] == 0 and r[1] == "build-design tst-a: finished before\n" and not r[2], r)
        r = build(CORPUS_PACK_STORE="0")
        check("without --resume it is; left plain when asked", r[0] == 0 and "built" in r[1] and "packed" not in r[1], r)
        build(STOP="1")
        r = build("--resume")
        check("a killed rebuild of a finished one is made anew", r[0] == 0 and "built" in r[1], r)
        (common / "lint-fixture.py").write_text("print('tst-a [size] wrong')\nraise SystemExit(1)")
        r = build()
        check("an unclean end packs nothing", r[0] == 1 and "NOT CLEAN" in r[1] and "packed" not in r[1], r)
        r = build("--resume")
        check("is made anew too", r[0] == 1 and "built" in r[1], r)
else:
    print("test_finished: the script itself is tested on Linux only")

script = (PHASE2 / "build-design.sh").read_text(encoding="utf-8")
steps = [script.index(x) for x in ('finished.py" --clear', 'exposes.py" "$slug"', 'build.py" "$slug"', "lint-fixture.py \"images", "NOT CLEAN: $failed", 'finished.py" --set')]
check("build-design.sh clears it first and sets it last", steps == sorted(steps), steps)
r = subprocess.run([sys.executable, str(PHASE2 / "finished.py")], capture_output=True, text=True)
check("no slug is a usage error", r.returncode == 2)

print(f"{checks} checks, {failures} failure(s)")
sys.exit(1 if failures else 0)
