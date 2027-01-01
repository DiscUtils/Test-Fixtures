#!/usr/bin/env python3
"""The right reader of the proofs (wrong-readers.py) against what Linux showed of the same image: the stored view (of a dirty log, after its replay). A wrong right reader would make its
proofs worthless. Compared: mounted or refused, the names, kinds, sizes, modes, owners, links, times, flags, attributes and data of every object, what
fails, and of the volume its label, UUID, sizes, features, and whether Linux opened it for writing.

    against-linux.py [-j N] [SLUG|PATTERN* ...]      a line for each difference (all stored images without a name)
    against-linux.py --mutate [-j N] [-s]            is the comparison able to see a mistake: each wrong reader of wrong-readers.py must differ from Linux on
                                                     some image. Then the checks: how many are reached, and which refused where Linux refused

catalog/xfs/linux-differs.tsv holds the differences that stay (image, the difference as printed here, why, who is right); one of them that is gone is named
too. An image whose design changed since its build (finished.py --stale) is named and fails, unless -s is given: then it is compared as it is.
Each image is unpacked, read and deleted. In WSL, from the repository root. Exit 1 when something differs. Python 3.9+, standard library only."""
import argparse
import concurrent.futures
import fnmatch
import importlib.util
import json
import os
import re
import shutil
import struct
import sys
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
os.environ["CORPUS_FS"] = "xfs"
sys.path[:0] = [str(HERE), str(ROOT / "tools/corpus/phase2"), str(ROOT / "tools/corpus/common")]
import stale  # noqa: E402
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import tally as tl  # noqa: E402

WORK = Path("/root/xfs-wrong/against")


def readers():
    s = importlib.util.spec_from_file_location("wrong_readers", HERE / "wrong-readers.py")
    w = importlib.util.module_from_spec(s)
    s.loader.exec_module(w)
    return w


def volume(m, v, vol, word):
    """The volume's own values: [(what, Linux, the reader)]."""
    s, out = v.sb, []
    geo = vol.get("xfs:geometry") or {}
    out += [("label", vol.get("label"), s["fname"] or None), ("uuid", vol.get("uuid"), s["uuid"])]
    for k, f in (("blocksize", "blocksize"), ("agblocks", "agblocks"), ("agcount", "agcount"), ("logblocks", "logblocks"), ("sectsize", "sectsize"), ("inodesize", "inodesize"),
                 ("imaxpct", "imax_pct"), ("datablocks", "dblocks"), ("rtblocks", "rblocks"), ("rtextents", "rextents"), ("logstart", "logstart")):
        out.append((k, geo.get(k), s[f]))
    out.append(("dirblocksize", geo.get("dirblocksize"), v.dirblk))
    flags = set(geo.get("flags") or ())
    out += [(f"flag {k}", k in flags, on) for k, on in m.features_of(v).items()]
    if word:
        out.append(("opens for writing", word not in ("read-only-only", "refuses"), m.writable(v)))
    return [x for x in out if x[1] != x[2]]


# the functions of the kernel that test a structure: Linux and the reader must refuse at the same one
PLACES = {"sb": "xfs_sb|SB validate|superblock|Superblock|inode alignment|in progress|needs repair|no log|metadata inode|blocksize|realtime|reflink", "agf": "xfs_agf_verify|xfs_agf_read_verify|xfs_validate_ag_length", "agi": "xfs_validate_ag_length|xfs_agi_verify|xfs_agi_read_verify",
          "inobt": "xfs_inobt|inobt pointer|inobt record", "finobt": "xfs_finobt|xfs_inobt", "inode": "xfs_dinode_verify|xfs_iformat|corrupted root inode|corrupt inode", "symlink": "xfs_symlink", "dir": "xfs_dir|data fork", "bmap": "bmbt|btree", "extent": "xfs_iformat_extents",
          "sb.rt-size": "last RT device sector|internal and external rtdev", "sb.size": "last sector read failed", "sb.log-device": "log device read failed", "sb.logsectlog": "[Ll]og sector size", "sb.log-v2": "log sector size", "log.inode-form": "xfs_inode_item_format_convert", "sb.rootino": "Failed to read root inode",
          "inobt.missing": "Failed to read root inode", "inobt.free": "Failed to read root inode", "inode.cluster": "xfs_inode_buf_verify", "inode.metafile": "metadata inode|failed to read RT inodes", "metadir": "failed to read RT inodes|RT inodes|metadir", "sb.log-size": "log size|log mount", "log": "xlog_|log record|dirty log|[Bb]ad log|log intent",
          "log.place": "xfs_buf_map_verify", "log.shrunk": "Shrinking AG count|Shrinking rtgroup count|zero AG count", "log.bitmap": "error -12|bad buffer log item size|xfs_buf_item_recover", "log.head": "totally zeroed log|ahead of current LSN|XFS_WANT_CORRUPTED|xlog_", "log.item-type": "unrecognized type of log operation|bad number of regions", "attr": "xfs_attr|attr fork", "attr.short-size": "xfs_attr|attr fork|for local fork", "log.bui-inode": "Failed to recover intents", "log.inode-size": "Bad log dinode size", "rtsb": "xfs_rtsb", "inode.extents-room": "log mount/recovery failed: error -117", "log.attri-inode": "xfs_attri_recover_work", "log.owner-change": "xfs_dinode_verify", "log.incompat": "incompatible log features", "log.cycle": "xlog_clear_stale_blocks|head_block >= tail_block|locate log tail", "log.efi": "xfs_efi_copy_format|xlog_recover_efi", "log.efi-extent": "xfs_extent_free_recover_work", "log.rui": "xlog_recover_rui", "log.rui-extent": "xfs_rmap_recover_work",
          "log.bui": "xlog_recover_bui", "log.bui-extent": "xfs_bmap_recover_work", "log.cui": "xlog_recover_cui", "log.cui-extent": "xfs_refcount_recover_work",
          "log.attri": "xlog_recover_attri|xfs_attri_validate", "log.xmi": "xlog_recover_xmi", "log.xmi-extent": "xfs_exchmaps_recover_work", "log.xmi-inode": "xfs_xmi_item_recover_intent"}
SKIP = ()
FAULTS = (struct.error, IndexError, KeyError, TypeError, ValueError, ArithmeticError, UnboundLocalError)


def same_place(e, seen, after=False):
    """[] when the kernel's log of the refused mount names a function that tests the structure of the reader's refusal."""
    if any(c.get("reader") == "crashes" for c in (seen.get("cases") or {}).values()):   # no word of the kernel is kept
        return []
    logs = seen.get("kernel_log") or {}
    log = " ".join(logs.get("reader" if after else "view") or logs.get("view" if after else "reader") or [])
    name = getattr(e, "name", "")
    if name and re.search(PLACES.get(name) or PLACES.get(name.split(".")[0], name), log):
        return []
    log = re.sub(r"\[ *[\d.]+\] ", "", log)
    return [f"mount: the reader refuses for {name and '[' + name + ']' or e}, Linux says: {log[:160] or 'nothing kept'}"]


def compare(slug):
    w = readers()
    images, work = ROOT / "images/xfs", WORK / slug
    head = json.loads((images / f"{slug}.view.jsonl").open(encoding="utf-8").readline())["volume"]
    seen = ROOT / ".corpus-work/xfs/observe" / f"{slug}.observation.json"
    seen = json.loads(seen.read_text(encoding="utf-8")) if seen.is_file() else {}
    words = {c.get("reader") for c in seen.get("cases", {}).values()}
    word = "read-only-only" if words == {"read-only-only"} else "reads" if words and "read-only-only" not in words else None
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        disks = w.disks_of(slug, work, fl, tl)
        m = w.module()
        options, after = head.get("xfs:mount_options") or [], w.replays(slug)
        skip = {*SKIP, *(["sb.uuid-null"] if "nouuid" in options else [])}
        refused = head.get("state") in ("refused", "hangs", "crashes")
        try:
            v = m.recovered(*disks, skip=skip) if after else m.Right(*disks, skip=skip)
        except m.Bad as e:
            return same_place(e, seen, after) if refused else [f"mount: Linux mounts, the reader: {e}"]
        if refused:
            return ["mount: Linux refuses, the reader mounts"]
        inodes = {}
        tree = w.tree(m, v, v.sb["rootino"], inodes=inodes)
        out = [f"{k}: Linux {a!r}, the reader {b!r}" for k, a, b in volume(m, v, head, word)]
        view = w.view_of(images / f"{slug}.view.jsonl")
        view.pop(b"/", None) if b"/" not in tree and b"" in tree and b"/" not in view else None
        if b"/" in view:
            view[b""] = view.pop(b"/")
        return out + w.differences(view, tree, inodes, m, v, under=b"")
    finally:
        shutil.rmtree(work, ignore_errors=True)


def mutate(job):
    """The mistakes of `names` that this image shows as a difference from Linux, and the checks the right reader reached and refused by."""
    slug, names = job
    w, images, work = readers(), ROOT / "images/xfs", WORK / ("m-" + slug)
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    shown, passed, fired = set(), set(), set()
    try:
        disks, view = w.disks_of(slug, work, fl, tl), w.view_of(images / f"{slug}.view.jsonl")
        view = {b"" if p == b"/" else p: o for p, o in view.items()}
        m, after = w.module(), w.replays(slug)
        refused = json.loads((images / f"{slug}.view.jsonl").open(encoding="utf-8").readline())["volume"].get("state") in ("refused", "hangs", "crashes")

        def differs(m, v):
            inodes = {}
            try:
                return set(w.differences(view, w.tree(m, v, v.sb["rootino"], inodes=inodes), inodes, m, v, under=b""))
            except (m.Bad, *FAULTS) as e:
                return {str(e)}
        if after and not refused:   # a reader that does not read the log
            if differs(m, m.Volume(*disks)):
                shown.add("no-replay")
        try:
            v = m.recovered(*disks) if after else m.Right(*disks)
            differs(m, v)
            passed, fired = set(v.passed), set(v.fired)
        except m.Bad as e:
            fired = {getattr(e, "name", "?")}
        if after or refused:
            return shown, passed, fired
        base = differs(m, m.Volume(*disks))
        for n in names:
            x = w.module(n)
            try:
                new = differs(x, x.Volume(*disks)) - base
            except Exception:  # noqa: BLE001: the mistake breaks the superblock
                new = {"volume"}
            if new:
                shown.add(n)
        return shown, passed, fired
    finally:
        shutil.rmtree(work, ignore_errors=True)


def mutations(slugs, jobs):
    w = readers()
    left, passed, fired = {*w.READERS, "no-replay"}, set(), set()
    with concurrent.futures.ProcessPoolExecutor(jobs) as pool:
        for k in range(0, len(slugs), jobs):
            for s, p, f in pool.map(mutate, [(s, sorted(left & set(w.READERS))) for s in slugs[k:k + jobs]]):
                left, passed, fired = left - s, passed | p, fired | f
    checks = set(re.findall(r"""need\(f?"([a-z0-9]+\.[a-z0-9{}-]+)\"""", w.CHECKS.read_text(encoding="utf-8")))
    print(f"{len(w.READERS) + 1 - len(left)} of {len(w.READERS) + 1} mistakes differ from Linux on some image; not: {' '.join(sorted(left)) or '-'}")
    print(f"checks: {len(checks)} named in the text, {len(passed)} reached, {len(fired)} refused where Linux refused: {' '.join(sorted(fired))}")
    print(f"never reached: {' '.join(sorted(checks - passed - fired))}")
    return 1 if left else 0


def one(slug):
    try:
        return slug, compare(slug)
    except Exception as e:  # noqa: BLE001: a reader that breaks is a difference
        return slug, [f"{type(e).__name__}: {e} ({traceback.extract_tb(e.__traceback__)[-1].name})"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("-j", type=int, default=4)
    ap.add_argument("-s", action="store_true", help="compare images whose design changed too")
    ap.add_argument("--mutate", action="store_true", help="is the comparison able to see mistakes")
    a = ap.parse_args()
    slugs = [p.name[:-len("-img0.vhdx")] for p in fl.kept_files(fl.image_dir("xfs"), "*-img0.vhdx")]
    slugs = [s for s in slugs if (ROOT / "images/xfs" / f"{s}.view.jsonl").is_file() and (not a.slugs or any(fnmatch.fnmatch(s, x) for x in a.slugs))]
    readers_ = readers()
    if a.mutate:
        return mutations(slugs, a.j)
    known, bad = {s: readers_.known(s) for s in slugs}, 0
    go, old = [], {} if a.s else stale.stale("xfs", ROOT)[1]
    for s in slugs:
        why = "; ".join(old.get(s, ()))
        if why:
            print(f"{s}: not compared, stale: {why}"[:200])
            bad += 1
        else:
            go.append(s)
    with concurrent.futures.ProcessPoolExecutor(a.j) as pool:
        for s, out in pool.map(one, go):
            out = [" ".join(x.split()) for x in out]
            was = known.get(s, set())
            out = [x for x in out if x not in was] + [f"no longer so: {x}" for x in sorted(was - set(out))]
            bad += bool(out)
            for x in out[:8]:
                print(f"{s}: {x[:300]}")
            if len(out) > 8:
                print(f"{s}: and {len(out) - 8} more")
    print(f"{len(slugs)} images, {len(go)} compared, {bad} differ from what is known, {sum(len(known.get(s, ())) for s in slugs)} known difference(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
