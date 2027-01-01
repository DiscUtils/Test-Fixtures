#!/usr/bin/env python3
"""Regenerate every sidecar of a fixture from its image and its build log (fixture.md section 2, "The irreplaceable record").

The build log (<slug>.build.json) is the one file that cannot be made again; every other file is derived from the image and the log.
This command writes them again, in order:
  keys file  <slug>.keys.json, when the fixture has one (an unlocked fixture): from its owner's view and tally (unlock-fixture.py
             write_keys), so the owner is regenerated first
  observe    tools/corpus/phase2/observe.py, or the format's own scripts/observe.py when its skill (or --scripts DIR) has one, with
             --no-validate:
             the view, the dump, the tally and the manifest, and the observation work file (in WSL as root: the view needs
             the build VM)
  readme     <slug>.readme.md: its first paragraph after the title is the generated facts paragraph (fixturelib.readme_facts:
             the image size from the log, the format's facts from the tally); the rest, the hand-written purpose, is kept. A readme
             without a facts paragraph gets one before its text; a missing readme gets the title and the facts, and a person writes
             the purpose
and then validates each file written, once (fixturelib.validate_written: the schemas, and the manifest against the image store).

Usage:
    regen-fixture.py <catalog> <slug>... [--scripts DIR] [--packing FILE] [--work DIR] [--readme-only] [--root DIR]

--root is the repository whose images/<catalog>/ holds the fixture (default: this tool's checkout).

--readme-only writes only the readme's facts paragraph (no VM, no dump tools), from the build log, the manifest and the tally as they
are. Prints one line per fixture. Exit 0 when every fixture was regenerated, 1 when a step failed or a file does not validate, 2 when
it could not run. Python 3.9+, standard library only (schema validation with jsonschema when it is installed).
"""
import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = next((p for p in HERE.parents if (p / "tools" / "corpus" / "common").is_dir()), HERE.parents[2])
sys.path.insert(0, str(HERE))
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402


def unlock_module():
    spec = importlib.util.spec_from_file_location("unlock_fixture", HERE / "unlock-fixture.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_readme(catalog, slug):
    """Write the readme's facts paragraph; returns its path."""
    folder = REPO / "images" / catalog
    load = lambda k: fl.load_json(folder / f"{slug}.{k}.json") if (folder / f"{slug}.{k}.json").is_file() else None  # noqa: E731
    build, tally, manifest = load("build"), load("tally"), load("manifest")
    owner = next((fl.image_owner(e.get("file")) for e in (manifest or {}).get("images") or []
                  if isinstance(e, dict) and e.get("role") == "image"), slug)
    if owner not in (None, slug) and (folder / f"{owner}.build.json").is_file():
        build = fl.load_json(folder / f"{owner}.build.json")   # a shared image: its size is in its owner's log
    try:
        plugin = tl.plugin(catalog)
    except tl.Fatal:
        plugin = None
    rp = folder / f"{slug}.readme.md"
    old = rp.read_text(encoding="utf-8") if rp.is_file() else ""
    rp.write_text(fl.readme_with_facts(old, slug, fl.readme_facts(build, tally, manifest, plugin), fl.readme_refused((manifest or {}).get("expect"))), encoding="utf-8", errors="backslashreplace", newline="\n")
    return rp


def regen(catalog, slug, scripts, packing, work, readme_only):
    folder = REPO / "images" / catalog
    if not (folder / f"{slug}.build.json").is_file():
        raise fl.Fatal(f"{slug}.build.json is missing: the build log is the record every other file is made from")
    written = []
    if not readme_only:
        keys = folder / f"{slug}.keys.json"
        if keys.is_file():
            owner = next(fl.image_owner(e["file"]) for e in fl.load_json(folder / f"{slug}.manifest.json")["images"] if e.get("role") == "image")
            written.append(unlock_module().write_keys(folder, catalog, slug, owner)[0])
        observe = Path(scripts) / "observe.py"
        if not observe.is_file():
            observe = REPO / "tools" / "corpus" / "phase2" / "observe.py"
        cmd = [sys.executable, str(observe), slug, "--no-validate"] + (["--packing", packing] if packing else []) \
            + (["--work", work] if work else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise fl.Fatal(f"observe: {(r.stdout + r.stderr).strip()[-300:]}")
        man = fl.load_json(folder / f"{slug}.manifest.json")
        written += [folder / f"{slug}.manifest.json"] + [folder / e["file"] for e in man.get("views") or []] \
            + [folder / e["file"] for e in man.get("tally") or []]
        obs = REPO / ".corpus-work" / catalog / "observe" / f"{slug}.observation.json"
        if obs.is_file():
            written.append(obs)
    written.append(write_readme(catalog, slug))
    fl.validate_written(written, "regen-fixture")
    return len(written)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--scripts", help="the format's scripts folder (default .claude/skills/corpus-<catalog>/scripts)")
    ap.add_argument("--packing")
    ap.add_argument("--work")
    ap.add_argument("--readme-only", action="store_true")
    ap.add_argument("--root")
    a = ap.parse_args()
    global REPO
    if a.root:
        REPO = tl.REPO = Path(a.root).resolve()
        fl.CATALOG_ROOT = REPO / "catalog"
    scripts = a.scripts or str(REPO / ".claude" / "skills" / f"corpus-{a.catalog}" / "scripts")
    failed = 0
    for slug in a.slugs:
        try:
            n = regen(a.catalog, slug, scripts, a.packing, a.work, a.readme_only)
            print(f"regen-fixture {slug}: {n} file(s) written and validated")
        except fl.Fatal as e:
            print(f"regen-fixture {slug}: {e}")
            failed += 1
        except (OSError, ValueError, KeyError) as e:
            print(f"error: {slug}: {e}", file=sys.stderr)
            return 2
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
