#!/usr/bin/env python3
"""Start a fixture: check its slug, check the slug is free, and copy the fixture template into images/<format>/.

Usage:
    python tools/corpus/common/new-fixture.py <catalog> <slug> [--rebuild] [--shares OWNER] [--images-dir images] [--template DIR]
           [--root .]

The slug rule is fixture.md section 1: `<catalog>-<configuration>-<content>`, lowercase letters, digits and hyphens, at least three
hyphen-separated parts, at most 40 characters, the first part equal to <catalog>. The slug is free when no file in
<images-dir>/<catalog>/ starts with `<slug>-` or `<slug>.` (the files of a longer fixture's slug, `<slug>-unlocked.*`, are not its
own) and the image store (fixturelib.image_dir) holds no `<slug>-img*`. The template (default
<root>/.claude/skills/_shared/fixture-template/) holds files named `SLUG.<sidecar>`; each is copied to
<images-dir>/<catalog>/<slug>.<sidecar> with {{slug}} and {{catalog}} replaced. The `<fill: ...>` placeholders are left for a person or the build; lint-fixture.py reports any left. As its last step it
validates the JSON sidecars it wrote against their schemas (fixturelib.validate_written; an error on a `<fill` placeholder is left to
lint).

--rebuild starts an existing fixture again, for a rebuild from scratch (the build appends to the build record's log, so a rebuild
needs a fresh record): the slug must be taken; its images (`<slug>-img*`, in the image store and any beside the sidecars) and every `<slug>.*` file except the hand-written
`<slug>.readme.md` are deleted, and the template's files are written again, the readme only when there is none. The fixtures that
share its image (fixture.md section 1, "Shared images") are named on the output line: they must be observed again.

--shares OWNER starts a fixture that reads another fixture's image and owns none (an unlocked view of an encrypted fixture): the
owner must exist, and its manifest's images are copied into the new manifest, only when each file in the image store has the size
and SHA-256 the owner's manifest gives.

Prints one line naming the files created. Exit 0 when created, 1 when the slug breaks the rule or is taken or a file written does
not validate, 2 when it could not run (no template, unwritable folder). Python 3.9+, standard library only.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402


def shared_images(folder, store, owner):
    """(the owner's manifest images, None) when fixture `owner` exists and each of its images in the store has the size and
    SHA-256 its manifest gives; else (None, why)."""
    mp = folder / f"{owner}.manifest.json"
    if not mp.is_file():
        return None, f"--shares {owner}: no fixture {owner} (no {mp.name} in {folder})"
    images = fl.load_json(mp).get("images") or []
    for e in images:
        f = store / e.get("file", "")
        if not f.is_file():
            return None, f"--shares {owner}: {e.get('file')} is not in the image store {store}"
        if f.stat().st_size != e.get("bytes") or fl.sha256_file(f) != e.get("sha256"):
            return None, f"--shares {owner}: {e.get('file')} in the image store is not the file {mp.name} names (size or SHA-256)"
    return [{k: e[k] for k in ("file", "role", "container", "bytes", "sha256") if k in e} for e in images], None


def shared_manifest(text, images):
    """The template manifest's text with `images` (the owner's, shared) in place of its own image placeholder."""
    m = json.loads(text)
    m["images"] = images
    return json.dumps(m, indent=2, ensure_ascii=False) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("format", metavar="catalog")
    ap.add_argument("slug")
    ap.add_argument("--rebuild", action="store_true", help="reset an existing fixture's files for a rebuild, keeping its readme")
    ap.add_argument("--shares", metavar="OWNER", help="the fixture whose image this one reads (it owns no image)")
    ap.add_argument("--images-dir", default="images", help="default: images (relative to --root)")
    ap.add_argument("--template", help="the template folder (default: <root>/%s)" % fl.TEMPLATE_REL)
    ap.add_argument("--root", default=".", help="the repository root (default: the current directory)")
    a = ap.parse_args()
    try:
        problems = fl.slug_problems(a.slug, a.format)
        if problems:
            print(f"new-fixture: {a.slug}: " + "; ".join(problems))
            return 1
        images = Path(a.images_dir)
        if not images.is_absolute():
            images = Path(a.root) / images
        folder = images / a.format
        taken = []
        if folder.is_dir():
            longer = {p.name.split(".")[0] for x in ("manifest", "build") for p in folder.glob(f"{a.slug}-*.{x}.json")}
            taken = sorted(p.name for p in folder.iterdir() if (p.name.startswith(a.slug + "-") or p.name.startswith(a.slug + "."))
                           and not any(p.name.startswith(o + ".") or p.name.startswith(o + "-") for o in longer))
        store = fl.image_dir(a.format)
        stored = sorted(p for p in store.glob(a.slug + "-img*") if p.is_file() and fl.name_kind(a.slug, p.name) == "image") \
            if store.is_dir() else []
        readme = a.slug + ".readme.md"
        if a.rebuild:
            if not taken and not stored:
                print(f"new-fixture: {a.slug} does not exist in {folder}; nothing to rebuild")
                return 1
            other = [n for n in taken if not (n.startswith(a.slug + "-img") or n.startswith(a.slug + "."))]
            if other:
                print(f"new-fixture: {a.slug}: another slug's files share its prefix ({', '.join(other[:3])}); not rebuilding")
                return 1
            for n in taken:
                if n != readme:
                    (folder / n).unlink()
            for p in stored:
                p.unlink()
        elif taken or stored:
            names = taken + [p.name for p in stored]
            where = f"{folder}" + (f" and {store}" if stored else "")
            print(f"new-fixture: {a.slug} is taken: {', '.join(names[:3])}{' ...' if len(names) > 3 else ''} in {where}")
            return 1
        owner_images = None
        if a.shares:
            owner_images, why = shared_images(folder, store, a.shares)
            if why:
                print(f"new-fixture: {a.slug}: {why}")
                return 1
        template = fl.shared_path(a.root, fl.TEMPLATE_REL, a.template)
        if not template.is_dir():
            raise fl.Fatal(f"template is not a folder: {template}")
        sources = sorted(p for p in template.iterdir() if p.is_file() and p.name.startswith("SLUG."))
        if not sources:
            raise fl.Fatal(f"no SLUG.* files in {template}")
        folder.mkdir(parents=True, exist_ok=True)
        created = []
        for src in sources:
            text = src.read_bytes().decode("utf-8")
            text = text.replace("{{slug}}", a.slug).replace("{{catalog}}", a.format).replace("{{format}}", a.format)
            if owner_images is not None and src.name == "SLUG.manifest.json":
                text = shared_manifest(text, owner_images)
            dest = folder / (a.slug + src.name[len("SLUG"):])
            if a.rebuild and dest.name == readme and dest.exists():
                continue
            if dest.exists():
                raise fl.Fatal(f"{dest} exists")
            dest.write_bytes(text.encode("utf-8"))
            created.append(dest.name)
        try:
            fl.validate_written([folder / n for n in created], "new-fixture", allow_fill=True)
        except fl.Fatal as e:
            print(f"new-fixture: {a.slug}: {e}")
            return 1
        verb = "reset for a rebuild (readme kept):" if a.rebuild and readme not in created else "created"
        sharing = fl.sharers(folder, a.slug) if a.rebuild else []
        print(f"new-fixture: {a.slug}: {verb} {len(created)} files in {folder}: {', '.join(created)}"
              + (f"; reads {a.shares}'s image" if a.shares else "")
              + (f"; {', '.join(sharing)} share its image: observe them again after the build" if sharing else ""))
        return 0
    except fl.Fatal as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
