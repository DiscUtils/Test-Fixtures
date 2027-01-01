#!/usr/bin/env python3
"""Keep the images of a store folder compressed: each <file>.vhdx becomes <file>.vhdx.zst (seekzstd.py's format, the later release asset).

Usage:
    python store-pack.py <catalog> [--dry-run] [--slug SLUG | --list FILE] [--store DIR] [--manifests DIR...] [--threads N] [--verbose]

For each <slug>-img<N>.vhdx in the image store's folder of the catalog (fixturelib.image_dir, or --store): compress it to a temporary
name, unpack that again and compare size and SHA-256 with what the manifests say, and only then give it its name and delete the plain file.
Every tool reads either form (fixturelib.kept). A file is left as it is when
  - no manifest in images/<catalog>/ (or --manifests) names it with a size and a hash, or two name it differently   (manifest)
  - it is not the file its manifest describes                                                                      (differs)
  - it was written less than an hour ago; not with --slug, which a build uses for the image it has just made        (young)
  - a program has it open (Linux: a process of this system; a Windows drive: any program that Windows knows of)      (open)
--list packs only the images of the fixtures that FILE names, one slug a line: the ones that are finished. How old they are still counts.
Stopped, it can be started again: a temporary file is made anew, and a plain file whose .zst is there and right is only deleted. Right
means unpacked and compared in this run.
--dry-run says what would be packed and changes nothing; it reads no image, so `differs` is then a wrong size only.

Prints a line per file that failed or differs (with --verbose per file), then one summary line. Exit 0; 1 when a file failed or differs;
2 when there is no such folder. Run it with `nice -n 19` in WSL, or on Windows with Python 3.14.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402
import seekzstd  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
YOUNG = 3600    # seconds


def described(folders):
    """{file name: (bytes, sha256), or None when manifests differ} of the images that the manifests in `folders` name."""
    out = {}
    for p in (p for d in folders for p in sorted(Path(d).glob("*.manifest.json"))):
        try:
            entries = json.loads(p.read_text(encoding="utf-8")).get("images") or []
        except (OSError, ValueError, AttributeError):
            continue
        for e in entries:
            what = (e.get("bytes"), e.get("sha256")) if isinstance(e, dict) else (None, None)
            if type(what[0]) is int and isinstance(what[1], str) and len(what[1]) == 64:
                out[e["file"]] = what if out.get(e["file"], what) == what else None
    return out


def is_open(path):
    """True when a program has the file open: on Windows any (an open that shares nothing is refused then), on Linux a process of this
    system. Of a Windows drive in WSL, take_away finds the Windows programs."""
    if os.name == "nt":
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = ctypes.c_void_p
        h = k.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)   # GENERIC_READ, no sharing, OPEN_EXISTING
        if h == ctypes.c_void_p(-1).value:
            return True
        k.CloseHandle(ctypes.c_void_p(h))
        return False
    want = os.stat(path)
    for d in Path("/proc").glob("[0-9]*/fd"):
        try:
            fds = list(d.iterdir())
        except OSError:
            continue
        for fd in fds:
            try:
                if os.path.samestat(os.stat(fd), want) or os.readlink(fd) == str(path):
                    return True
            except OSError:
                pass
    return False


def take_away(path):
    """Delete the plain file; False when a program still has it open (Windows refuses the rename then), and it stays."""
    aside = path.with_name(path.name + ".packed")
    try:
        os.rename(path, aside)
    except OSError:
        return False
    aside.unlink()
    return True


def holds(zst, what):
    """None when the .zst unpacks to the size and hash `what`, else what is wrong."""
    h, n = hashlib.sha256(), 0
    try:
        for chunk in seekzstd.content(zst):
            h.update(chunk)
            n += len(chunk)
    except (ValueError, OSError) as e:
        return str(e)
    return None if (n, h.hexdigest()) == what else f"{n} bytes, SHA-256 {h.hexdigest()[:12]}..., not the manifest's {what[0]}, {what[1][:12]}..."


def pack(path, what, threads, own=False, dry=False):
    """(state, note): packed, manifest, differs, young, open or failed."""
    if what is None:
        return "manifest", "no manifest describes it, or two do and differ"
    st = path.stat()
    if st.st_size != what[0]:
        return "differs", f"{st.st_size} bytes, the manifest says {what[0]}"
    if not own and time.time() - st.st_mtime < YOUNG:
        return "young", ""
    if is_open(path):
        return "open", ""
    if dry:
        return "packed", ""
    zst, tmp = path.with_name(path.name + fl.PACKED), path.with_name(f"{path.name}{fl.PACKED}.{os.getpid()}.tmp")
    try:
        if not zst.is_file() or holds(zst, what):
            seekzstd.compress(str(path), str(tmp), seekzstd.LEVEL, seekzstd.FRAME, threads)
            wrong = holds(tmp, what)
            if wrong:
                return ("differs" if fl.sha256_file(path) != what[1] else "failed"), wrong
            os.replace(tmp, zst)
        now = path.stat()
        if (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns):   # built again meanwhile: the .zst is of the old one
            zst.unlink()
            return "young", ""
        if is_open(path) or not take_away(path):
            return "open", "packed, the plain file goes at the next run"
    except Exception as e:   # a full drive, a file that went away
        return "failed", f"{type(e).__name__}: {e}"
    finally:
        tmp.unlink(missing_ok=True)
    return "packed", ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("--dry-run", action="store_true")
    one = ap.add_mutually_exclusive_group()
    one.add_argument("--slug", help="only the images of this fixture, however new")
    one.add_argument("--list", help="only the images of the fixtures that this file names, one slug a line")
    ap.add_argument("--store", help="the folder of the images (default: the catalog's in the image store)")
    ap.add_argument("--manifests", nargs="+", help="the folders of the manifests (default images/<catalog>/ of this checkout)")
    ap.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    store = Path(a.store) if a.store else fl.image_dir(a.catalog)
    folders = a.manifests or [REPO / "images" / a.catalog]
    if not store.is_dir():
        print(f"store-pack: no folder {store}", file=sys.stderr)
        return 2
    only = {a.slug} if a.slug else None
    if a.list:
        only = {x.strip() for x in Path(a.list).read_text(encoding="utf-8").splitlines() if x.strip()}
        there = {fl.image_owner(p.name.split(".")[0] + f".{fl.CONTAINER}") for x in fl.STORED for p in store.glob(f"*.{x}*")}
        if only - there:
            print(f"store-pack: no image of {', '.join(sorted(only - there)[:5])} ({len(only - there)} of {len(only)}) in {store}", file=sys.stderr)
            return 2
    told, count, before, after = described(folders), {}, 0, 0
    for p in [p for x in fl.STORED for p in store.glob(f"*.{x}.packed")]:   # a run stopped between take_away's two steps: a plain file again, for this run to compare
        plain = p.with_name(p.name.removesuffix(".packed"))
        if plain.exists():
            print(f"left {p.name}: a newer {plain.name} is there")
        elif not a.dry_run:
            os.rename(p, plain)
    for p in sorted(p for x in fl.STORED for p in store.glob(f"*.{x}")):
        if only is not None and fl.image_owner(p.name) not in only:
            continue
        size = p.stat().st_size
        state, note = pack(p, told.get(p.name), a.threads, bool(a.slug), a.dry_run)
        count[state] = count.get(state, 0) + 1
        if state == "packed":
            before += size
            after += 0 if a.dry_run else p.with_name(p.name + fl.PACKED).stat().st_size
        if a.verbose or state in ("failed", "differs"):
            print(f"{state} {p.name}" + (f": {note}" if note else ""), flush=True)
    left = [f"{k} {count[k]}" for k in ("manifest", "differs", "young", "open", "failed") if count.get(k)]
    done = sum(1 for x in fl.STORED for _ in store.glob(f"*.{x}{fl.PACKED}"))
    print(f"store-pack {a.catalog}: {count.get('packed', 0)} {'to pack' if a.dry_run else 'packed'}, {before / 1e9:.2f} GB"
          + ("" if a.dry_run else f" -> {after / 1e9:.3f} GB") + f"; {done} .zst in the folder" + (f"; left: {', '.join(left)}" if left else ""))
    return 1 if count.get("failed") or count.get("differs") else 0


if __name__ == "__main__":
    sys.exit(main())
