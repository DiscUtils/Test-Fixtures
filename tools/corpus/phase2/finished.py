#!/usr/bin/env python3
"""Which fixtures build-design.sh finished clean, so that a batch that was stopped (WSL went down, a kill) goes on where it was.

Usage (from the repository root):
    python3 finished.py SLUG            exit 0 when the last build of SLUG ended clean and nothing of it changed since, else 1 (says why)
    python3 finished.py --set SLUG      build-design.sh, as its last step
    python3 finished.py --clear SLUG    build-design.sh, before its first step
    python3 finished.py --stale FS      name every image of the catalog whose design has changed since it was built, with what changed (stale.py;
                                        exit 1 when there is one). A design's texts do not count. Reads the designs and the build records only

A stopped build leaves files that look complete: the image and the build record come long before the view, the replay and lint. So no file
of the fixture says that it is finished; .corpus-work/<fs>/finished/<slug>.json does. It holds the hashes of the design and of the files
in images/<fs>/ (not the readme, which a person writes on), and the stored images' sizes. `build-design.sh --resume SLUG` asks this.
"""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import fixturelib as fl  # noqa: E402


def state(slug, repo=REPO):
    """{file: its hash, or its size for an image} of the fixture now. An image that is not in the store has None."""
    fs = slug.split("-")[0]
    folder, design = repo / "images" / fs, repo / "catalog" / fs / "designs" / f"{slug}.json"
    files = [design] + sorted(p for p in folder.glob(f"{slug}.*") if p.name != f"{slug}.readme.md" and p.suffix not in (".tmp", ".part"))
    out = {p.name: fl.sha256_file(p) for p in files if p.is_file()}
    manifest = folder / f"{slug}.manifest.json"
    for e in (json.loads(manifest.read_text(encoding="utf-8")).get("images") or []) if manifest.is_file() else []:
        image = fl.image_dir(fs) / e["file"]
        out[e["file"]] = fl.kept_bytes(image) if fl.is_kept(image) else None
    return out


def why_not(slug, repo=REPO):
    """None when the fixture is finished, else what speaks against it."""
    try:
        was = json.loads(mark(slug, repo).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "no build of it ended clean here"
    try:
        now = state(slug, repo)
    except (fl.Fatal, ValueError) as e:
        return str(e)
    changed = sorted(k for k in was.keys() | now.keys() if was.get(k) != now.get(k) or now.get(k) is None)
    return f"changed since: {', '.join(changed)}" if changed else None


def mark(slug, repo=REPO):
    return repo / ".corpus-work" / slug.split("-")[0] / "finished" / f"{slug}.json"


def main():
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "--stale":
        import stale
        try:
            n, found = stale.stale(args[1], REPO)
        except (stale.formats.Fatal, fl.Fatal) as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
        for slug, said in found.items():
            print(f"{slug}: {'; '.join(said[:3])}" + (f"; {len(said) - 3} more" if len(said) > 3 else ""))
        print(f"finished --stale {args[1]}: {len(found)} of {n} images")
        return 1 if found else 0
    what = args.pop(0) if args and args[0] in ("--set", "--clear") else None
    if len(args) != 1 or args[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    p = mark(args[0])
    if what == "--clear":
        p.unlink(missing_ok=True)
    elif what == "--set":
        p.parent.mkdir(parents=True, exist_ok=True)
        fl.atomic_write_text(p, json.dumps(state(args[0]), indent=1) + "\n")
    else:
        said = why_not(args[0])
        if said:
            print(f"{args[0]}: {said}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
