#!/usr/bin/env python3
"""Prepare (and with --upload, publish) a catalog's fixture files as GitHub release assets (fixture.md section 1, "Releases").

Usage:
    python publish.py <catalog> --store DIR [DIR...] --out DIR [--upload] [--repo DiscUtils/Test-Fixtures]
                      [--manifests DIR] [--first N] [--limit 800] [--fixtures 200] [--workers 4] [--rehash] [--gh gh]

For each manifest in images/<catalog>/ (or --manifests), in slug order:
  1. the fixture's release: the tag of its existing `published.path` (`<catalog>-<N>/...`), else the last release with room for
     all its files (at most --limit assets and --fixtures fixtures per release), else the next N. A published fixture never moves.
     With --first N, releases below N are left alone: a `published` that names one is forgotten, and the fixture is placed anew. A fixture's own files are
     its images named <slug>-img<N>.vhdx, and its views, dumps and tally; a shared image is published once, by its owner.
  2. each own file is compressed to <out>/<file>.zst (seekzstd.py: zstd seekable format, level 8, 4 MiB frames) unless the .zst is
     there already (final: only its seek table is checked against the manifest's `bytes`). The file is looked up by name in each
     --store folder; one that the store keeps as <file>.zst (store-pack.py) is linked or copied as it is, never compressed again. A <file>.zst.part beside is a compression in progress elsewhere: the file is left for a later run.
  3. `published` ({path: <release>/<file>.zst, bytes, sha256 of the .zst}) is written into the manifest's entry, and into the
     entries that share the image; the manifest is rewritten only when it changed.
Without --upload nothing leaves the machine. With --upload (a person, or someone they approve, runs it: it publishes), each release
the manifests name is created with `gh release create` when it does not exist, and every asset it lacks (by name; an asset of
another size is uploaded again with --clobber) is uploaded with `gh release upload`.

Prints the failures, then one summary line. Exit 0 when nothing failed, 1 otherwise. Python 3.9+, `zstandard` (seekzstd.py).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402
import seekzstd  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
KEYS = ("images", "views", "dumps", "tally")
ASSET_MAX = (2 << 30) - 1     # GitHub's cap of one release asset: 2 GiB


def release_tag(entry):
    """The release tag of an entry's `published.path` (`ext4-2/<file>.zst` -> `ext4-2`), or None."""
    p = (entry.get("published") or {}).get("path")
    return p.split("/", 1)[0] if isinstance(p, str) and "/" in p else None


def own_entries(m, slug):
    """The entries of manifest `m` that fixture `slug` publishes: its own images, and its views, dumps and tally."""
    return [e for k in KEYS for e in m.get(k) or []
            if isinstance(e, dict) and isinstance(e.get("file"), str) and (k != "images" or fl.image_owner(e["file"]) == slug)]


def assign(fixtures, catalog, limit, most=200, first=1):
    """{slug: tag}: `fixtures` is [(slug, number of own files, existing tag or None)] in slug order. A release is full at `limit` files or
    `most` fixtures, whichever comes first. No release gets a number below `first`."""
    counts, held = {}, {}
    for _, n, tag in fixtures:
        if tag:
            k = int(tag.rsplit("-", 1)[1])
            counts[k], held[k] = counts.get(k, 0) + n, held.get(k, 0) + 1
    out = {}
    for slug, n, tag in fixtures:
        if tag:
            out[slug] = tag
            continue
        num = next((k for k in sorted(counts, reverse=True) if counts[k] + n <= limit and held[k] < most), None)
        if num is None:
            num = max(max(counts, default=0) + 1, first)
        counts[num], held[num] = counts.get(num, 0) + n, held.get(num, 0) + 1
        out[slug] = f"{catalog}-{num}"
    return out


def zst_total(path):
    """The decompressed size the seek table of a .zst states, or None when it has no valid table."""
    try:
        ents, _ = seekzstd.read_table(path)
    except (SystemExit, OSError, ValueError):
        return None
    return sum(d for _, d in ents)


def prepare(entry, tag, stores, out, threads, rehash):
    """Make sure <out>/<file>.zst is there and describes `entry`; returns (state, published or None, why): state is one of
    compressed, kept, pending, failed."""
    name = entry["file"]
    zst = out / (name + ".zst")
    if (out / (name + ".zst.part")).exists() and not zst.exists():
        return "pending", None, "a compression of it is in progress"
    state = "kept"
    if not zst.is_file():
        plain = next((f for s in stores if (f := fl.kept(s / name))), None)
        if plain is None:
            return "failed", None, f"{name} is in no --store folder and has no .zst in {out}"
        packed = plain.name != name
        if not packed and plain.stat().st_size != entry.get("bytes"):
            return "failed", None, f"{plain} has {plain.stat().st_size} bytes, the manifest says {entry.get('bytes')}"
        tmp = out / f"{name}.zst.{os.getpid()}.tmp"
        try:
            if packed:
                try:
                    os.link(plain, tmp)
                except OSError:   # another drive
                    shutil.copyfile(plain, tmp)
            else:
                seekzstd.compress(str(plain), str(tmp), seekzstd.LEVEL, seekzstd.FRAME, threads)
            os.replace(tmp, zst)
        except Exception as x:
            tmp.unlink(missing_ok=True)
            return "failed", None, f"compressing {name}: {x}"
        state = "kept" if packed else "compressed"
    total = zst_total(zst)
    if total != entry.get("bytes"):
        return "failed", None, f"{zst.name}: its seek table says {total} bytes, the manifest says {entry.get('bytes')}"
    size = zst.stat().st_size
    if size > ASSET_MAX:
        return "failed", None, f"{zst.name} is {size} bytes, more than a release asset can hold"
    path = f"{tag}/{name}.zst"
    old = entry.get("published") or {}
    if not rehash and old.get("path") == path and old.get("bytes") == size and isinstance(old.get("sha256"), str):
        return state, dict(old), None
    return state, {"path": path, "bytes": size, "sha256": fl.sha256_file(zst)}, None


# ---- upload ----------------------------------------------------------------------------------------------------------------

def gh(cmd, *args, check=True):
    r = subprocess.run([cmd, *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"{cmd} {' '.join(args[:4])}: {(r.stderr or r.stdout).strip()[:300]}")
    return r


def upload(assets, repo, out, ghcmd="gh", batch=20, run=gh):
    """assets: {tag: {asset name: size}}. Creates each missing release and uploads each missing asset; returns
    (uploaded, [failure text])."""
    uploaded, failed = 0, []
    for tag, files in sorted(assets.items()):
        try:
            if run(ghcmd, "release", "view", tag, "--repo", repo, check=False).returncode:
                run(ghcmd, "release", "create", tag, "--repo", repo, "--title", tag, "--latest=false",
                    "--notes", f"Fixture files of {tag}, zstd seekable (see the repository's fixture.md)")
            rid = run(ghcmd, "api", f"repos/{repo}/releases/tags/{tag}", "--jq", ".id").stdout.strip()
            have = {}
            for line in run(ghcmd, "api", "--paginate", f"repos/{repo}/releases/{rid}/assets?per_page=100", "--jq",
                            '.[] | [.name, .size, .state] | @tsv').stdout.splitlines():
                n, s, state = line.split("\t")
                # an interrupted upload leaves its asset in state `starter`: present by name, but replaced like a wrong size
                have[n] = int(s) if state == "uploaded" else -1
        except RuntimeError as x:
            failed.append(f"{tag}: {x}")
            continue
        todo = [n for n in sorted(files) if have.get(n) != files[n]]
        replace = [n for n in todo if n in have]
        for group, extra in (([n for n in todo if n not in have], []), (replace, ["--clobber"])):
            for i in range(0, len(group), batch):
                chunk = group[i:i + batch]
                try:
                    run(ghcmd, "release", "upload", tag, "--repo", repo, *extra, *[str(out / n) for n in chunk])
                    uploaded += len(chunk)
                except RuntimeError as x:
                    failed.append(f"{tag}: {len(chunk)} asset(s) from {chunk[0]}: {x}")
    return uploaded, failed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("--store", nargs="+", required=True, help="the folders of the plain files (images, views, dumps, tallies)")
    ap.add_argument("--out", required=True, help="the folder of the .zst files")
    ap.add_argument("--upload", action="store_true", help="create the missing releases and upload the missing assets with gh")
    ap.add_argument("--repo", default="DiscUtils/Test-Fixtures", help="the repository whose releases hold the assets (--upload)")
    ap.add_argument("--manifests", help="the folder of the manifests (default images/<catalog>/ of this checkout)")
    ap.add_argument("--first", type=int, default=1, help="the lowest release number to use: fixtures published in a lower one are published again")
    ap.add_argument("--limit", type=int, default=800, help="at most this many assets per release")
    ap.add_argument("--fixtures", type=int, default=200, help="at most this many fixtures per release: with --limit, room for one more file of each (GitHub's cap is 1000)")
    ap.add_argument("--workers", type=int, default=4, help="files prepared at once")
    ap.add_argument("--rehash", action="store_true", help="hash every .zst again instead of trusting a published size that matches")
    ap.add_argument("--gh", default="gh", help="the GitHub CLI command")
    a = ap.parse_args()
    folder = Path(a.manifests) if a.manifests else REPO / "images" / a.catalog
    out, stores = Path(a.out), [Path(s) for s in a.store]
    out.mkdir(parents=True, exist_ok=True)
    mans = {}
    for p in sorted(folder.glob("*.manifest.json")):
        mans[p.name[:-len(".manifest.json")]] = (p, json.loads(p.read_text(encoding="utf-8")))
    if not mans:
        print(f"publish: no manifest in {folder}", file=sys.stderr)
        return 2
    plan = []
    for _, m in mans.values():
        for e in (e for k in KEYS for e in m.get(k) or [] if isinstance(e, dict)):
            tag = release_tag(e)
            if tag and int(tag.rsplit("-", 1)[1]) < a.first:
                del e["published"]
    for slug, (_, m) in mans.items():
        own = own_entries(m, slug)
        plan.append((slug, len(own), next((t for t in map(release_tag, own) if t), None)))
    tags = assign(plan, a.catalog, a.limit, a.fixtures, a.first)
    threads = max(1, (os.cpu_count() or 1) // max(1, a.workers))
    jobs = [(slug, e) for slug, (_, m) in mans.items() for e in own_entries(m, slug)]
    stats = {"compressed": 0, "kept": 0, "pending": 0, "failed": 0}
    failures = []

    def work(job):
        slug, e = job
        return job, prepare(e, tags[slug], stores, out, threads, a.rehash)

    with ThreadPoolExecutor(a.workers) as ex:
        for (slug, e), (state, pub, why) in ex.map(work, jobs):
            stats[state] += 1
            if state == "failed":
                failures.append(f"FAIL {slug} {e['file']}: {why}")
            if pub is not None:
                e["published"] = pub
            elif state != "pending":
                e.pop("published", None)
    for slug, (_, m) in mans.items():   # a shared image carries its owner's `published`
        for e in m.get("images") or []:
            owner = fl.image_owner(e.get("file"))
            if owner == slug:
                continue
            oe = next((x for x in (mans.get(owner, (None, {}))[1].get("images") or []) if x.get("file") == e["file"]), None)
            if oe is None:
                failures.append(f"FAIL {slug} {e['file']}: its owner {owner} does not list it")
            elif "published" in oe:
                e["published"] = oe["published"]
            else:
                e.pop("published", None)
    changed = 0
    for slug, (p, m) in mans.items():
        text = fl.manifest_text(m)
        if text != p.read_text(encoding="utf-8"):
            p.write_text(text, encoding="utf-8", newline="\n")
            changed += 1
    per = {}
    for slug, n, _ in plan:
        per[tags[slug]] = per.get(tags[slug], 0) + n
    uploaded = None
    if a.upload:
        assets = {}
        for _, (_, m) in mans.items():
            for k in KEYS:
                for e in m.get(k) or []:
                    pub = e.get("published") if isinstance(e, dict) else None
                    if pub:
                        tag, _, n = pub["path"].partition("/")
                        assets.setdefault(tag, {})[n] = pub["bytes"]
        uploaded, bad = upload(assets, a.repo, out, a.gh)
        failures += [f"FAIL upload {b}" for b in bad]
    for f in failures:
        print(f)
    rel = ", ".join(f"{t}: {n}" for t, n in sorted(per.items(), key=lambda kv: int(kv[0].rsplit('-', 1)[1])))
    print(f"publish {a.catalog}: {len(mans)} fixture(s), {sum(per.values())} file(s) in {len(per)} release(s) ({rel}); "
          f"compressed={stats['compressed']} kept={stats['kept']} pending={stats['pending']} "
          f"failed={len(failures)} manifests-rewritten={changed}"
          + (f" uploaded={uploaded}" if uploaded is not None else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
