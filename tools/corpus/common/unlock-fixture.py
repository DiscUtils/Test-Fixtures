#!/usr/bin/env python3
"""Start the unlocked fixture of a fixture with encrypted directories (fixture.md section 9): `<owner>-unlocked`, which shares the
owner's image and is observed with the owner's keys loaded.

Usage:
    python tools/corpus/common/unlock-fixture.py <catalog> <owner> [--images-dir images] [--template DIR] [--root .]

Runs `new-fixture.py <catalog> <owner>-unlocked --shares <owner>` (the manifest names the owner's image), then writes:
  <slug>.keys.json   the keys fsop.crypt_keys derives from the seed word each directory's crypt-dir step ran with (the owner's build
                     log; the slug the owner was built under where none is logged; a word starting `withheld-` is left out, so that directory stays
                     locked), one entry per seed and policy version, each with the directories whose policy names it: the encrypted directories of the owner's view
                     whose parent is not encrypted (statx attribute `encrypted`), each's policy version read from the size of its
                     encryption context in the owner's tally facts (ext4:inode.xattrs `c`: 28 bytes for v1, 40 for v2)
  <slug>.build.json  no build steps: the owner's dependencies, an empty log, and a `note` that it reads the owner's image
The readme's purpose is left to a person; regen-fixture.py then writes the view, dump, tally, manifest and the readme's facts (and
writes the keys file again with write_keys, from the owner's view and tally).

Prints one line. Exit 0 when written, 1 when the owner has no encrypted directory or a file written does not validate, 2 when it
could not run. Python 3.9+, standard library only.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturelib as fl  # noqa: E402
import fsop  # noqa: E402

CONTEXT_VERSION = {28: 1, 40: 2}   # fscrypt_context_v1 and _v2 sizes (fs/crypto/fscrypt_private.h)


def encrypted_dirs(view_lines, objects):
    """{directory path: policy version} of the encrypted directories whose parent is not encrypted."""
    enc = [x["path"] for x in view_lines if isinstance(x.get("path"), str)
           and "encrypted" in (x.get("ext4:statx_attributes") or [])]
    out = {}
    for p in enc:
        parent = p.rsplit("/", 1)[0] or "/"
        if parent in enc:
            continue
        size = ((objects.get(p) or {}).get("ext4:inode.xattrs") or {}).get("c", {}).get("bytes")
        if size is None:
            continue   # the encrypt flag without a context (a damaged object): no key unlocks it
        if size not in CONTEXT_VERSION:
            raise fl.Fatal(f"{p}: no encryption context of a known size in the owner's tally facts ({size})")
        out[p] = CONTEXT_VERSION[size]
    return out


def dir_seeds(log):
    """{directory path: seed word} of the owner's logged `fsop.py crypt-dir DIR --seed S` steps."""
    out = {}
    for e in log:
        argv = e.get("argv") or []
        if "crypt-dir" in argv and "--seed" in argv:
            out[argv[argv.index("crypt-dir") + 1].replace("$MOUNT", "", 1)] = argv[argv.index("--seed") + 1]
    return out


def keys_for(own, dirs, seeds):
    """The keys file's `keys` entries: for each seed word the directories ran with (`own` where none is logged), the key
    of each policy version they use. A seed word starting `withheld-` gives no entry: that directory stays locked."""
    keys = []
    for seed in sorted({seeds.get(p, own) for p in dirs}, key=lambda s: (s != own, s)):
        if seed.startswith("withheld-"):
            continue
        for k in fsop.crypt_keys(seed):
            used = sorted((p for p, v in dirs.items() if v == k["policy_version"] and seeds.get(p, own) == seed),
                          key=lambda p: p.encode("utf-8"))
            if used:
                keys.append(dict(k, directories=used))
    return keys


def owner_keys(folder, owner):
    """(the keys file's `seed`, the slug the owner was built under, its `keys` entries, {directory: policy version}) for the unlocked fixture of `owner`, from the owner's
    view and tally facts in `folder`."""
    man, tally = (fl.load_json(Path(folder) / f"{owner}.{k}.json") for k in ("manifest", "tally"))
    lines = fl.load_view(Path(folder) / man["views"][0]["file"]) or []
    image = next(e for e in tally["images"] if e.get("role") == "image")
    dirs = encrypted_dirs(lines, image.get("objects") or {})
    build = fl.load_json(Path(folder) / f"{owner}.build.json")
    return fl.log_slug(build), keys_for(fl.log_slug(build), dirs, dir_seeds(build.get("log") or [])), dirs


def write_keys(folder, catalog, slug, owner):
    """Write <slug>.keys.json from the owner's view and tally; returns its path and the keys and directories."""
    seed, keys, dirs = owner_keys(folder, owner)
    kp = Path(folder) / f"{slug}.keys.json"
    kp.write_text(json.dumps({"$schema": fl.schema_ref("keys"), "fixture": slug, "catalog": catalog, "seed": seed,
                              "keys": keys}, indent=2) + "\n", encoding="utf-8", newline="\n")
    return kp, keys, dirs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("owner")
    ap.add_argument("--images-dir", default="images")
    ap.add_argument("--template")
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    slug = f"{a.owner}-unlocked"
    try:
        folder = Path(a.root) / a.images_dir / a.catalog
        build = fl.load_json(folder / f"{a.owner}.build.json")
        if not owner_keys(folder, a.owner)[2]:
            print(f"unlock-fixture: {a.owner} has no encrypted directory")
            return 1
        cmd = [sys.executable, str(HERE / "new-fixture.py"), a.catalog, slug, "--shares", a.owner, "--root", a.root,
               "--images-dir", a.images_dir] + (["--template", a.template] if a.template else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout.strip() or r.stderr.strip())
            return r.returncode
        kp, keys, dirs = write_keys(folder, a.catalog, slug, a.owner)
        bp = folder / f"{slug}.build.json"
        bp.write_text(json.dumps({"$schema": fl.schema_ref("build"), "fixture": slug, "catalog": a.catalog,
                                  "dependencies": build["dependencies"], "log": [],
                                  "note": f"reads {a.owner}'s image with the keys loaded ({slug}.keys.json); builds nothing"},
                                 indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        fl.validate_written([kp, bp], "unlock-fixture")
    except fl.Fatal as e:
        print(f"unlock-fixture: {e}")
        return 1 if "in the files written" in str(e) else 2
    except (OSError, KeyError, StopIteration, ValueError) as e:
        print(f"error: {e!r}", file=sys.stderr)
        return 2
    print(f"unlock-fixture: {slug}: reads {a.owner}'s image; {len(keys)} key(s) for {len(dirs)} director(ies); "
          f"the readme's purpose, then regen-fixture.py for the view, dump, tally and manifest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
