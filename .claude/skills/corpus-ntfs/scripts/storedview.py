#!/usr/bin/env python3
"""The listing describes the stored disk (rules.md section 3), not the writable child that Windows mounted: this compares the two, and corrects a new listing.

    storedview.py --store DIR [--work DIR] [--jobs N] [--only SLUG]...      the check; as root in WSL, needs qemu-img; writes nothing but raw copies in --work

Each stored image is read by our own reader (machines/server/compare.py records, machines/host/rawntfs.py for the log) and compared with images/ntfs/<slug>.view.jsonl:
the volume's keys (KEYS and `space`), the names present, the record numbers and the four times of every object, the root's included. The free clusters and the version
of ntfsinfo in the dump are compared too. A difference that is right stands in catalog/ntfs/stored-view-ok.tsv (fixture, key, reason): a log that was replayed, or an
answer of Windows that the set keeps. Exit 1 for any other difference and for a line of that file that no longer applies. A volume without a listing is passed over, and one
that our own reader cannot read is compared with its dump alone: both are counted.

observe.py calls correct() for every read, so a new listing has the stored values from the start."""
import argparse
import datetime
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / "tools" / "corpus" / "common"))
import fixturelib as fl  # noqa: E402
import space  # noqa: E402

IMAGES, OK = REPO / "images" / "ntfs", REPO / "catalog" / "ntfs" / "stored-view-ok.tsv"
KEYS = ("ntfs:version", "ntfs:dirty", "ntfs:free_clusters", "ntfs:mft_valid_length", "ntfs:log_version")
TIMES = ("mtime", "atime", "ctime", "btime")
MOUNT_MADE = "/System Volume Information"


def stored(image):
    """{"volume": KEYS, "entries": {path: times and object}, "clean": of the log} of a raw image. Raises what a broken volume makes the reader raise."""
    sys.path[:0] = [str(HERE.parent / "machines" / "server"), str(HERE.parent / "machines" / "host")]
    import compare      # only here, in a process of its own: tools/corpus/common has a compare.py too
    import rawntfs
    entries = compare.records(str(image), {})
    facts = entries.pop("", {})
    vol = rawntfs.Volume(str(image))
    pages = [x for x in vol.log() if isinstance(x, dict)]
    facts["ntfs:log_version"] = max(pages, key=lambda x: x["lsn"])["version"] if pages else None
    return {"volume": {k: facts[k] for k in KEYS}, "entries": {p: {k: x.get(k) for k in ("object", *TIMES)} for p, x in entries.items()}, "clean": vol.clean()}


def read(raw):
    """(stored(raw), None), read in a process of its own, or (None, why it failed)."""
    p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--read", str(raw)], capture_output=True, text=True, encoding="utf-8", errors="surrogatepass", timeout=900)
    return (None, (p.stderr.strip().splitlines() or ["?"])[-1][:120]) if p.returncode else (json.loads(p.stdout), None)


def text_time(ticks):
    """100 ns since 1601 as the listing writes it: a date, or `@` and the seconds since 1970 (rounded down) of a time below 0."""
    s, rest = divmod(ticks - (1 << 64) if ticks >= 1 << 63 else ticks, 10**7)
    if s < 0:
        return f"@{s - 11644473600}.{rest:07d}00"
    return (datetime.datetime(1601, 1, 1) + datetime.timedelta(seconds=s)).strftime("%Y-%m-%dT%H:%M:%S") + f".{rest:07d}Z"


def correct(volume, lines, disk):
    """The listing of a mounted child, changed in place to what the disk holds; returns (volume, lines). After a replay the objects and the free clusters are left as read."""
    for k in KEYS:
        if k in volume:
            volume[k] = disk["volume"][k]
    if "space" in volume:
        volume = space.with_space(volume, space.space_of({"format": "ntfs", **volume}))
    root = disk["entries"].get("/")
    for x in lines:
        if x["path"] == "/" and root:
            for k in TIMES:
                if x.get(k) is not None and root[k] is not None:
                    x[k] = text_time(root[k])
    lines = [x for x in lines if x["path"] in disk["entries"] or x["path"] != MOUNT_MADE and not x["path"].startswith(MOUNT_MADE + "/")]
    return volume, lines


def differences(slug, disk):
    """{key: what differs} of one listing; disk None where our own reader fails: the dump alone is compared then."""
    rows = [json.loads(x) for x in (IMAGES / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()]
    volume, seen = rows[0]["volume"], {x["path"]: x for x in rows[1:]}
    out = {k: f"{volume.get(k)}, on the disk {disk['volume'][k]}" for k in KEYS if volume.get(k) != disk["volume"][k]} if disk else {}
    if volume.get("space") and volume["space"]["free"] != volume["ntfs:free_clusters"] * volume["ntfs:cluster_size"]:
        out["space"] = f"{volume['space']['free']} bytes free, not ntfs:free_clusters"
    dump = IMAGES / f"{slug}.dump.txt"
    said = dump.read_text(encoding="utf-8", errors="replace") if dump.is_file() else ""
    for key, pattern in (("ntfs:free_clusters", r"Free Clusters: (\d+)"), ("ntfs:version", r"Volume Version: ([\d.]+)")):
        m = re.search(pattern, said)
        if m and m[1] != str(volume.get(key)):
            out.setdefault(key, f"{volume.get(key)}, in the dump {m[1]}")
    if not disk:
        return out
    there = disk["entries"]
    for key, paths in (("names missing", [p for p in there if p not in seen]), ("names added", [p for p, x in seen.items() if p not in there and not x.get("errors")])):
        if paths:
            out[key] = f"{len(paths)}: {ascii(paths[:3])}"
    wrong = [f"{p} {k}" for p, x in seen.items() if p in there and p != "/" for k in TIMES if x.get(k) is not None and there[p][k] is not None and x[k] != text_time(there[p][k])]
    if wrong:
        out["times"] = f"{len(wrong)}: {ascii(wrong[:3])}"
    root, kept = seen.get("/", {}), there.get("/", {})
    wrong = [f"{k} {root[k]}, on the disk {text_time(kept[k])}" for k in TIMES if root.get(k) is not None and kept.get(k) is not None and root[k] != text_time(kept[k])]
    if wrong:
        out["root times"] = "; ".join(wrong)
    wrong = [p for p, x in seen.items() if p in there and None not in (x.get("object"), there[p]["object"]) and x["object"] != there[p]["object"]]
    if wrong:
        out["object"] = f"{len(wrong)}: {ascii(wrong[:3])}"
    return out


def one(slug, store, work):
    """(slug, {key: difference} or None, why not)."""
    view = IMAGES / f"{slug}.view.jsonl"
    if not view.is_file():
        return slug, None, "no listing in this folder (fetch.py)"
    if len(view.read_text(encoding="utf-8").splitlines()) < 2:
        return slug, None, "Windows does not open it"
    raw = work / f"{slug}.img"
    try:
        fl.unpack_image(store / json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))["images"][0]["file"], raw)
        disk, why = read(raw)
        return slug, differences(slug, disk), why and "only with its dump: our own reader gives " + why
    finally:
        raw.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--store", type=Path)
    p.add_argument("--work", type=Path, default=Path("/root/ntfs-storedview"))
    p.add_argument("--jobs", type=int, default=6)
    p.add_argument("--only", action="append")
    p.add_argument("--read", help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.read:
        print(json.dumps(stored(a.read)))
        return 0
    slugs = a.only or sorted(f.name[:-len(".manifest.json")] for f in IMAGES.glob("*.manifest.json"))
    ok = [tuple(x.split("\t")[:2]) for x in OK.read_text(encoding="utf-8").splitlines()[1:]] if OK.is_file() else []
    a.work.mkdir(parents=True, exist_ok=True)
    bad, used, passed = 0, set(), 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for slug, found, why in pool.map(lambda s: one(s, a.store, a.work), slugs):
            if why:
                passed += 1
                print(f"{slug}: {'' if found is not None else 'not compared: '}{why}")
            for k, v in (found or {}).items():
                used.add((slug, k))
                if (slug, k) not in ok:
                    bad += 1
                    print(f"{slug}: {k}: {v}")
    idle = [x for x in ok if x not in used and x[0] in slugs]
    for x in idle:
        print("stored-view-ok.tsv has a line that no difference needs:", *x)
    print(f"storedview: {len(slugs)} disks, {passed} not or only partly compared, {bad} difference(s), {len(used & set(ok))} in stored-view-ok.tsv, {len(idle)} idle line(s)")
    return 1 if bad or idle else 0


if __name__ == "__main__":
    sys.exit(main())
