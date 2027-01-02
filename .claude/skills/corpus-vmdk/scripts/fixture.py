#!/usr/bin/env python3
"""fixture.py SLUG ...: (on Windows) fixtures from their designs to the checked manifest. Without a slug: all of them. Ends at the first step that reports a problem.
fixture.py --check: nothing is built; the whole set is checked (every fixture and the catalog), for the end of a unit when no other one is at work.
fixture.py --remove SLUG ...: takes fixtures out again: sidecars, stored images and rows.
Several units may run it at once: each fixture has a lock, and one lock guards the catalog and images/vmdk from finish.py to the checks, which look at the named fixtures only.
Work folder in WSL: $VMDK_WORK, else ~/corpus-vmdk/build. Steps: build.py, readers.py (WSL); finish.py, mistakes.py; checklist, expect, lint-fixture, verify-manifest."""
import contextlib, os, subprocess, sys
import place
COMMON, IMAGES = place.ROOT / "tools/corpus/common", place.ROOT / "images/vmdk"
def wsl(path): return "/mnt/" + path.as_posix()[0].lower() + path.as_posix()[2:]
def run(*argv, go_on=False):
    print("==", *list(map(str, argv[1:] if argv[0] == sys.executable else argv[6:]))[:8], flush=True)
    r = subprocess.run(list(map(str, argv)), cwd=place.ROOT, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"})
    if r.returncode and not go_on: sys.exit(r.returncode)
    return r.returncode
def tool(name, *argv, **more): return run(sys.executable, COMMON / f"{name}.py", *argv, **more)


def checks(slugs):
    """expect, lint-fixture and verify-manifest, of the named fixtures or of the whole folder"""
    what = [f"images/vmdk/{s}.manifest.json" for s in slugs] or ["images/vmdk"]; whole = [p.relative_to(place.ROOT).as_posix() for p in sorted(IMAGES.glob("*.manifest.json"))]
    store = subprocess.run([sys.executable, "-c", "import place, fixturelib; print(fixturelib.image_dir('vmdk'))"], cwd=place.HERE, capture_output=True, text=True, check=True).stdout.strip()
    tool("expect", *what, "--check", "--one-answer"); tool("lint-fixture", *what, "--verbose"); tool("verify-manifest", *(what if slugs else whole), "--images", store)


def main(args):
    if args[:1] == ["--check"]:
        with place.lock("catalog"): checks([]); return
    if args[:1] == ["--remove"]:
        with place.lock("catalog"): run(sys.executable, place.HERE / "finish.py", *args); tool("checklist", "build", "--fs", "vmdk"); return
    import designs
    slugs = designs.chosen(args); home = subprocess.run(["wsl.exe", "-d", "Ubuntu", "--", "printenv", "HOME"], capture_output=True, text=True, check=True).stdout.strip()
    work = os.environ.get("VMDK_WORK", home + "/corpus-vmdk/build"); here = r"\\wsl.localhost\Ubuntu" + work.replace("/", "\\")
    with contextlib.ExitStack() as held:
        for s in sorted(slugs): held.enter_context(place.lock(s))
        for s in ("build.py", "readers.py"): run("wsl.exe", "-d", "Ubuntu", "--", "env", "PYTHONDONTWRITEBYTECODE=1", "python3", wsl(place.HERE) + "/" + s, work, *args)
        with place.lock("catalog"):
            run(sys.executable, place.HERE / "finish.py", here, *args); run(sys.executable, place.HERE / "mistakes.py", here, *args)
            tool("checklist", "build", "--fs", "vmdk"); tool("expect", *(f"images/vmdk/{s}.manifest.json" for s in slugs), "--verbose"); checks(args)


if __name__ == "__main__": main(sys.argv[1:])
