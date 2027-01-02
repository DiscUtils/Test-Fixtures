#!/usr/bin/env python3
"""The listing describes the stored disk, not what a mount made of it: compares images/refs/SLUG.view.jsonl with the stored image, read by our own reader.

    storedview.py --store DIR [--work DIR] [--jobs N] [SLUG...]      in WSL as root; writes nothing but raw copies in --work

Volume: size, cluster and sector size, number of clusters, version (boot sector and checkpoint), label, serial number, kind of the metadata checksum, and the free
count that the volume stores against free + reserved + promised clusters and `space`. Objects: names present, type, size, content, the four times (the root's and
those of the folder's row too), attributes, number of names, file id, streams, snapshots, extended attributes, link target.
A volume that was not closed is listed after the replay, which our reader does not do. There the differences are allowed by catalog/refs/stored-view-ok.tsv (fixture, key,
reason), and two rules stay: no time is at or after the mount by the reader (that mount's own time, from the child that refs.ps1 -Read brought back), and no name is there
that the job did not make. The listing hashes a file with holes without them, so that content is left to confirm.py. What the disk does not store or our reader does not know is counted: see LIMITS.
Exit 1 for any other difference and for a line of the table that no longer applies."""
import argparse
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
IMAGES, OK = REPO / "images" / "refs", REPO / "catalog" / "refs" / "stored-view-ok.tsv"
READS = REPO / ".corpus-work" / "refs" / "p2" / "reads"
TIMES = ("btime", "atime", "mtime", "ctime")      # the order of filereader.py
LIMITS = "refs:dirty (no place on the disk is known; a read-only and a writable mount gave the same), refs:reserved_clusters alone (the driver's share of the free clusters), free clusters of 1.x (no stored count is known)"
ATTRIBUTES = {1: "readonly", 2: "hidden", 4: "system", 0x10: "directory", 0x20: "archive", 0x200: "sparse_file", 0x400: "reparse_point", 0x800: "compressed", 0x4000: "encrypted", 0x8000: "integrity_stream"}


def last_mount(v):
    """FILETIME of the last writable mount, from the row 0x520 of the volume's table"""
    from rawrefs import u64
    return next((u64(r.value, 0xA0) for r in v.rows(0x500) if u64(r.key, 0) == 0x520 and len(r.value) >= 0xA8), None) if 0x500 in v.objects else None


def stored(image):
    """{"volume": ..., "entries": {path: ...}} of a raw image, without a replay"""
    import filereader
    from rawrefs import u16, u32, u64
    keep = filereader.Files.record

    def record(self, value, folder, kind):      # with what the wrong readers do not need
        o = keep(self, value, folder, kind); s = value[0x28:]
        o["attributes"], o["made_in"] = u32(s, 0x20), [u64(s, 0x68), u64(s, 0x60)] if not self.old and u64(s, 0x60) else None      # a file moved on 3.1 or 3.4 keeps its first folder and number, which make its id
        return o
    filereader.Files.record = record
    f = filereader.Files(image); v, b = f.v, f.boot
    label, entries = f.listing()
    vol = {"bytes": v.size, "sector_size": v.sec, "refs:cluster_size": v.cl, "refs:clusters": v.size // v.cl, "refs:version": f"{b[0x28]}.{b[0x29]}", "label": label, "uuid": f"{u64(b, 0x38):016x}"}
    if not f.old:
        said = f"{u16(v.ck, 0x54)}.{u16(v.ck, 0x56)}"
        if said != vol["refs:version"]:
            vol["refs:version"] += f" (checkpoint {said})"
        vol["refs:metadata_checksum"] = {1: "crc32c", 2: "crc64", 4: "sha256"}[v.roots[0][1]]
        page = v.node(v.roots[1]).buf
        vol["unallocated"] = u64(page, 0x50 + u16(page, 0x54) + 16)
    else:
        vol["refs:metadata_checksum"] = "none"
    for p, (oid, _) in f.folders.items():
        entries[p]["folder"] = oid
    short = {}      # a name without its record has times of its own; they are those of the last change through this name
    for p, (_, rows) in f.folders.items():
        for r in rows:
            if len(r.value) < 100 and u16(r.key, 0) == 0x30:
                short[p.rstrip("/") + "/" + f.name(r.key)] = [u64(r.value, 0x10 + i) for i in (0, 24, 8, 16)]
    out = {}
    for p, o in entries.items():
        out[p] = {k: o.get(k) for k in ("type", "size", "times", "nlink", "eas", "target", "error", "attributes", "folder", "made_in")}
        out[p]["id"] = (o.get("made_in") or list(o["id"][:2])) if isinstance(o.get("id"), tuple) else None
        out[p]["row_times"] = short.get(p, o["times"])
        out[p]["sha"] = o["sha"][0]
        out[p]["streams"] = {n: x[:2] for n, x in o["streams"].items()}
        out[p]["snapshots"] = {n: x[:2] for n, x in o["snapshots"].items()}
    return {"volume": vol, "entries": out, "mounted": None if f.old else last_mount(v)}


def child(*args):
    """What this script prints in a process of its own, or the reason why it failed"""
    p = subprocess.run([sys.executable, str(Path(__file__).resolve()), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="surrogatepass", timeout=3000)
    return (None, (p.stderr.strip().splitlines() or ["?"])[-1][:160]) if p.returncode else (json.loads(p.stdout), None)


def differences(slug, rows, disk, cut, mounted):
    """{key: what differs}"""
    import confirm
    volume, seen = rows[0]["volume"], {confirm.whole(bytes.fromhex(x["refs:path_raw"]).decode("utf-16-le", "surrogatepass") if x.get("refs:path_raw") else x["path"]): x for x in rows[1:]}
    out, there = {}, disk["entries"]

    def note(key, wrong):
        if wrong:
            out[key] = f"{len(wrong)}: {ascii(wrong[:3])}"
    for k, x in disk["volume"].items():
        if volume.get(k) is not None and volume[k] != x:
            out[k] = f"{volume[k]}, on the disk {x}"
    parts = [volume.get(k) for k in ("refs:free_clusters", "refs:reserved_clusters", "refs:promised_clusters")]
    if None not in parts:
        if "unallocated" in disk["volume"] and sum(parts) != disk["volume"]["unallocated"]:
            out["refs:free_clusters"] = f"{parts}, on the disk {disk['volume']['unallocated']} in all"
        if volume["space"]["free"] != (parts[0] + parts[1]) * volume["refs:cluster_size"]:
            out["space"] = f"{volume['space']['free']} bytes free, not free and reserved clusters"
    note("names missing", [p for p in there if p not in seen])
    note("names added", [p for p in seen if p not in there])
    both = [(p, x, there[p]) for p, x in seen.items() if p in there]
    good = [(p, x, o) for p, x, o in both if not x.get("errors") and not o["error"]]
    note("times", [f"{p} {k}" for p, x, o in both if p != "/" for k, t in zip(TIMES, o["times"]) if x.get(k) is not None and t is not None and confirm.filetime(x[k]) != t])
    note("root times", [f"{k} {x[k]}" for p, x, o in both if p == "/" for k, t in zip(TIMES, o["times"]) if x.get(k) is not None and confirm.filetime(x[k]) != t])
    note("times of the folder's row", [f"{p} {k}" for p, x, o in both for k, t in zip(TIMES, o["row_times"]) if (x.get("refs:index") or {}).get(k) is not None and t is not None and confirm.filetime(x["refs:index"][k]) != t])
    note("type", [p for p, x, o in good if x["type"] != o["type"] and x["type"] != "symlink" and not x.get("refs:reparse")])
    note("size", [p for p, x, o in good if x["type"] == "file" and x["size"] != o["size"]])
    note("content", [p for p, x, o in good if x["type"] == "file" and o["sha"] and not (x.get("content") or {}).get("holes") and (x.get("content") or {}).get("sha256") not in (None, o["sha"])])
    note("number of names", [p for p, x, o in good if o["nlink"] and x.get("nlink") is not None and x["type"] == "file" and x["nlink"] != o["nlink"]])
    note("attributes", [p for p, x, o in good if o["attributes"] is not None and {n for b, n in ATTRIBUTES.items() if o["attributes"] & b} != set(x["refs:attributes"] or ()) & set(ATTRIBUTES.values()) - ({"directory"} if not o["attributes"] & 0x10 else set())])
    note("file id", [p for p, x, o in good if x.get("refs:file_id") and wrong_id(x["refs:file_id"], o, disk["volume"]["refs:version"][0] == "1")])
    for key, name in (("streams", "refs:streams"), ("snapshots", "refs:snapshots")):
        note(key, [p for p, x, o in good if {n: [s["size"], o[key].get(n, [0, 0])[1] if (s.get("content") or {}).get("holes") else (s.get("content") or {}).get("sha256")] for n, s in (x.get(name) or {}).items()} != o[key]])
    note("extended attributes", [p for p, x, o in good if {k.upper(): v["sha256"] for k, v in (x.get("xattrs") or {}).items()} != {k.upper(): hashlib.sha256(bytes.fromhex(v)).hexdigest() for k, v in o["eas"].items()}])
    note("target", [p for p, x, o in good if x["type"] == "symlink" and x.get("target") != o["target"]])
    if cut:
        late = [f"{p} {k}" for p, x in seen.items() for k in TIMES if mounted and x.get(k) is not None and confirm.filetime(x[k]) >= mounted]
        note("time of the mount", late)
        made = confirm.model(slug).names
        note("name that the job did not make", [p for p in seen if p != "/" and p not in made])
    return out


def wrong_id(said, o, old):
    a, b = (int(x, 16) for x in said.split(":"))
    if old:
        a, b = b, a
    return (a, b) != (tuple(o["id"]) if o["id"] else (o["folder"], 0))


def one(slug, store, work, replayed=False):
    """(slug, {key: difference} or None, why not or what was not compared)"""
    import confirm
    import fixturelib as fl
    rows = [json.loads(x) for x in (IMAGES / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()]
    if len(rows) < 2:
        return slug, None, "Windows does not open it"
    raw = work / f"{slug}.storedview.img"
    try:
        fl.unpack_image(store / json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))["images"][0]["file"], raw)
        disk, why = child("--read", raw)
    finally:
        raw.unlink(missing_ok=True)
    if replayed and (READS / slug / "after.img").is_file():
        disk, why = child("--read", READS / slug / "after.img")
    if disk is None:
        return slug, None, "our own reader: " + why
    cut, mounted, note = confirm.design(slug).get("server", {}).get("end") == "cut", None, None
    if cut:
        after = READS / slug / "after.img"
        mounted = child("--mounted", after)[0] if after.is_file() else None
        note = None if mounted else "the time of the reading mount is not known here (1.2 stores none)"
    note = "; ".join(filter(None, [note, "the version is not from Windows, which upgraded its copy, but from the boot sector; only the checkpoint is a second source" if "refs:from_disk" in rows[0]["volume"] else None]))
    return slug, differences(slug, rows, disk, cut, mounted), note


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("slug", nargs="*")
    p.add_argument("--store", type=Path)
    p.add_argument("--replayed", action="store_true", help="compare the volumes that were not closed with what Windows left of them after its replay, where refs.ps1 -Read brought it back")
    p.add_argument("--work", type=Path, default=Path("/root/refs-storedview"))
    p.add_argument("--jobs", type=int, default=6)
    p.add_argument("--read", help=argparse.SUPPRESS)
    p.add_argument("--mounted", help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.read:
        print(json.dumps(stored(a.read)))
        return 0
    if a.mounted:
        import rawrefs
        v = rawrefs.opened(a.mounted)
        print(json.dumps(None if isinstance(v, rawrefs.V1) else last_mount(v)))
        return 0
    slugs = a.slug or sorted(f.name[:-len(".manifest.json")] for f in IMAGES.glob("*.manifest.json"))
    ok = [tuple(x.split("\t")[:2]) for x in OK.read_text(encoding="utf-8").splitlines()[1:]] if OK.is_file() else []
    a.work.mkdir(parents=True, exist_ok=True)
    bad, used, closed = 0, set(), 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for slug, found, why in pool.map(lambda s: one(s, a.store, a.work, a.replayed), slugs):
            closed += found is None
            if why:
                print(f"{slug}: {'not compared: ' if found is None else 'partly: '}{why}")
            for k, v in (found or {}).items():
                used.add((slug, k))
                if (slug, k) not in ok:
                    bad += 1
                    print(f"{slug}: {k}: {v}")
    idle = [x for x in ok if x not in used and x[0] in slugs]
    for x in idle:
        print("stored-view-ok.tsv has a line that no difference needs:", *x)
    print("never checked:", LIMITS)
    print(f"storedview: {len(slugs)} disks, {closed} not compared, {bad} difference(s), {len(used & set(ok))} in stored-view-ok.tsv, {len(idle)} idle line(s)")
    return 1 if bad or idle else 0


if __name__ == "__main__":
    sys.exit(main())
