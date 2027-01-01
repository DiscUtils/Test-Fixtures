#!/usr/bin/env python3
"""The whole listing of an image set, read from its raw disks by our own code: the lines that `lenient` needs for a group that a strict reader refuses.

    listing.py SLUG[:RULE,...] ... [--check] [--out DIR] [--store DIR ...]

Reads the stored images with lvmcheck.Checked, which refuses what the driver refuses. RULE (lvmcheck.py's number of a check, `SEG-032`): a check that this reader lacks, so
that it reads on; the checks that find the same fault from another side (wrong.py's SAME) go with it. A line has the fields that follow from the
bytes alone: names, ids, times, sizes and counts of the text and the headers, and the SHA-256 of each volume that a user sees. A volume that cannot be read
has `errors` and in `why` the reason. --out writes SLUG.json ({"lines", "why", "refused", "changed": what the listing with every check has otherwise}).
--check compares each field with the observed listing (the images that Linux read; needs the view) and prints what differs.
Run it in WSL (qemu-img). Python 3.9+, standard library only."""
import argparse
import datetime
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wrong as w  # noqa: E402
import expect  # noqa: E402

lc, ld, fl = w.lc, w.ld, w.fl
EIO = {"read": "EIO"}


def pseudo(lv):
    """The LV `snapshotN` that only joins an origin and its store."""
    return any(ld.seg_type(s)[0] == "snapshot" for s in lv.segments)


def visible(vg, lv):
    return not pseudo(lv) and "VISIBLE" in (lv.node.val("status") or []) or any(role == "cow_store" for _, _, role in vg.parents.get(lv.name, []))


def origin_of(dev):
    """Where the bytes of a volume come from: [[start, end, identity, shift]] of the lines of content.py's stream 2 (each names its offset and its identity;
    shift: its place less that offset), `zero` left out, `?` for other bytes."""
    out = []
    for at in range(0, dev.size, 1 << 16):
        b = dev.read(at, min(1 << 16, dev.size - at))
        if not b.strip(b"\0"):
            continue
        for i in range(0, len(b), 64):
            x = b[i:i + 64]
            if not x.strip(b"\0"):
                continue
            try:
                name, shift = x[26:63].decode().rstrip(), at + i - int(x[:16], 16)
                good = x[63:] == b"\n" and x[16:17] == b" "
            except ValueError:
                good = False
            name, shift = (name, shift) if good else ("?", 0)
            if out and out[-1][1:] == [at + i, name, shift]:
                out[-1][1] += 64
            else:
                out.append([at + i, at + i + 64, name, shift])
    return out


def lines(stack, only=None):
    """({path: line}, {path: why}, {path: origin_of()}) of a stack. only: the paths whose content is read; None: all that a user sees."""
    out, why, runs = {}, {}, {}
    for p in stack.pvs:
        x = {"type": "blockdev", "size": p.disk.size, "category": "ordinary", "lvm:dev_size": p.disk.size}
        if p.label and hasattr(p, "uuid"):
            x.update({"lvm:pv_uuid": p.uuid, "lvm:pv_mda_count": len(p.mdas)})
        out[f"/@pv{p.number}"] = x
    for g, vg in stack.vgs.items():
        node = vg.source["vg"]
        total = sum(p.val("pe_count") or 0 for p in vg.pvs.values())
        out[f"/{g}"] = {"type": "dir", "size": total * vg.extent, "category": "ordinary", "lvm:vg_uuid": node.val("id"), "lvm:vg_seqno": node.val("seqno"), "lvm:vg_extent_size": vg.extent,
                        "lvm:vg_extent_count": total, "lvm:pv_count": len(vg.pvs), "lvm:lv_count": sum(visible(vg, lv) for lv in vg.lvs.values())}
        for n, lv in vg.lvs.items():
            if pseudo(lv):
                continue
            path = f"/{g}/{n}"
            x = {"type": "blockdev", "size": sum(ld.shown_extents(s) for s in lv.segments) * vg.extent, "category": "ordinary", "lvm:lv_uuid": lv.node.val("id"), "lvm:seg_count": len(lv.segments)}
            t = lv.node.val("creation_time")
            if t and t < 253402300800:   # a time after the year 9999 has no text here
                x["lvm:lv_time"] = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S +0000")
            out[path] = x
            kinds = {ld.seg_type(s)[0] for s in lv.segments}
            if (kinds & {"thin-pool", "cache-pool", "vdo-pool"} or not visible(vg, lv)) if only is None else path not in only:
                continue
            origin = next((s.val("origin") for _, s, role in vg.parents.get(n, []) if role == "cow_store"), None)
            if origin in vg.lvs:      # a snapshot is as large as its origin
                x["size"] = sum(ld.shown_extents(s) for s in vg.lvs[origin].segments) * vg.extent
            try:
                d = stack.dev(vg, n)
                if isinstance(d, ld.Broken):
                    raise ld.Unsupported(d.why)
                if d.size > w.WHOLE * 16:
                    why[path] = "not read: too large"
                    continue
                x["content"] = {"sha256": w.digest(d), "holes": []}
                runs[path] = origin_of(d)
                x["size"] = d.size
            except w.FAILS as e:
                x["errors"] = EIO
                why[path] = f"{type(e).__name__} {e}"
    return out, why, runs


def seen(slug, stores):
    m = fl.load_json(w.REPO / "images" / "lvm" / f"{slug}.manifest.json")
    got = (json.loads(x) for x in expect.split_lines(expect.sidecar(m["views"][0], stores)))
    return {x["path"]: x for x in got if "path" in x}


def run(slug, rules, work, stores, check):
    m = fl.load_json(w.REPO / "images" / "lvm" / f"{slug}.manifest.json")
    work.mkdir(parents=True)
    disks = []
    try:
        for n in range(len(m["images"])):
            fl.unpack_image(fl.image_dir("lvm") / f"{slug}-img{n}.vhdx", work / f"{n}.dd")
            disks.append(ld.Disk(str(work / f"{n}.dd")))
        strict = lc.Checked(disks)
        got = lines(strict)
        out = {"slug": slug, "rules": rules, "lines": got[0], "why": got[1], "runs": got[2], "refused": strict.refused}
        if rules:
            lost = {x for r in rules for x in (r, *w.SAME.get(r, ()))}
            loose = lc.Checked(disks, tuple(sorted(lost)))
            a, b = got, lines(loose)
            out = {"slug": slug, "rules": sorted(lost), "lines": b[0], "why": b[1], "runs": b[2], "refused": loose.refused, "strict": {"why": a[1], "refused": strict.refused},
                   "changed": {p: {k: v for k, v in x.items() if a[0].get(p, {}).get(k) != v} for p, x in b[0].items() if a[0].get(p) != x}}
        if check:
            v, bad = seen(slug, stores), []
            if any(p.count("/") == 2 for p in v):
                for p, x in out["lines"].items():
                    if p not in v:
                        bad.append((p, "not in the view"))
                    for k, y in x.items() if p in v else ():
                        z = v[p].get(k)
                        if k == "content" and z:
                            z = {"sha256": z.get("sha256"), "holes": z.get("holes") or []}
                        if y != z and not (k == "errors" and z):
                            bad.append((p, k, y if k != "content" else "sha", z if k != "content" else z and "sha"))
                bad += [(p, "only in the view") for p in v if p not in out["lines"]]
                bad += [(p, "content only in the view", out["why"].get(p)) for p, x in v.items() if x.get("content") and (x["content"].get("sha256")) and "content" not in out["lines"].get(p, {})]
            out["check"] = bad
        return out
    finally:
        for d in disks:
            d.f.close()
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="+")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--store", action="append", default=[])
    a = ap.parse_args()
    stores = [w.REPO / "images" / "lvm", *map(Path, a.store)]
    base = Path(os.environ.get("CORPUS_UNPACK_DIR") or Path.home())
    n = 0
    for s in a.slugs:
        slug, _, rules = s.partition(":")
        try:
            r = run(slug, [x for x in rules.split(",") if x], base / f"listing-{os.getpid()}", stores, a.check)
        except Exception as e:
            print(slug, "FAILED", type(e).__name__, e, sep="\t", flush=True)
            n += 1
            continue
        if a.out:
            Path(a.out).mkdir(parents=True, exist_ok=True)
            (Path(a.out) / f"{slug}.json").write_text(json.dumps(r, indent=1) + "\n", encoding="utf-8")
        for x in r.get("check", ()):
            print(slug, *x, sep="\t", flush=True)
            n += 1
    return 1 if n else 0


if __name__ == "__main__":
    sys.exit(main())
