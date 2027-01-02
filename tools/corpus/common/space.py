"""The space of the whole volume in a listing: the key `space` of the volume record, {"size", "free", "available", "by"} in bytes.

  space.py FOLDER [--windows FILE.jsonl] [--write]      the listings of images/<format>, and their entries in the manifests

`by` is the system whose driver gave the numbers. The tool that makes a listing (phase2/observe.py) writes the field from statfs() by itself. This
script puts it into listings that are there, and takes Windows' numbers from FILE, one volume a line: {"disk": slug, "total", "free", "available"}.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

NOTHING_FREE = ("squashfs", "iso9660")   # written once and full
WINDOWS_MISCOUNTS = {"fat-val-chain-001": "Windows takes 4085 clusters for FAT12 and counts the FAT16 table as one of 12 bits"}


def space(size, free, available, by):
    """The field. `available` only where a user gets another number than all that is free."""
    return {"size": size, "free": free, **({"available": available} if available != free else {}), "by": by}


def space_of(volume):
    """The field from a volume record's own keys, or None where they do not say it."""
    fmt = volume.get("format")
    get = lambda name: volume.get(f"{fmt}:{name}")  # noqa: E731
    if fmt in NOTHING_FREE:
        return None
    if fmt == "ntfs":
        unit, numbers, by = get("cluster_size"), (get("clusters"), get("free_clusters"), get("free_clusters")), "windows"
    elif fmt == "refs":   # Windows takes what it holds in reserve from its free clusters; a volume of 1.2 has no reserve
        unit, by = get("cluster_size"), "windows"
        numbers = (get("clusters"), None if None in (get("free_clusters"), get("reserved_clusters")) else get("free_clusters") + get("reserved_clusters"), get("free_clusters"))
    else:
        unit, numbers, by = get("statfs_frsize"), (get("statfs_blocks"), get("statfs_bfree"), get("statfs_bavail")), "linux"
    if unit is None or None in numbers or numbers[1] > numbers[0]:  # more free than there is: the driver repeats a damaged count
        return None
    return space(*(unit * n for n in numbers), by)


def with_space(volume, given):
    """The record with the field before the format's own keys, or without one."""
    items = [(k, v) for k, v in volume.items() if k != "space"]
    at = next((n for n, (k, _) in enumerate(items) if ":" in k or k == "state"), len(items))
    return dict([*items[:at], *([("space", given)] if given else []), *items[at:]])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder", type=Path)
    p.add_argument("--windows", type=Path)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    windows = {}
    for line in a.windows.read_text(encoding="utf-8").splitlines() if a.windows else ():
        r = json.loads(line)
        if "total" in r and r["disk"] not in WINDOWS_MISCOUNTS:
            windows[r["disk"]] = space(r["total"], r["free"], r["available"], "windows")
    changed = {"linux": 0, "windows": 0, "none": 0}
    for path in sorted(a.folder.glob("*.manifest.json")):
        text = path.read_text(encoding="utf-8")
        for view in json.loads(text).get("views", []):
            file = path.with_name(view["file"])
            raw = file.read_bytes()
            if hashlib.sha256(raw).hexdigest() != view["sha256"]:
                sys.exit(f"{file.name} is not the listing of its manifest")
            first, rest = raw.split(b"\n", 1)
            head = json.loads(first)
            if "volume" not in head:
                continue
            own = space_of(head["volume"])
            given = own if head["volume"].get("format") in ("ntfs", "refs") else windows.get(head["fixture"], own)
            if head["volume"].get("space") == given:
                continue
            changed[given["by"] if given else "none"] += 1
            new = json.dumps({**head, "volume": with_space(head["volume"], given)}, ensure_ascii=False).encode() + b"\n" + rest
            old = f'"bytes": {view["bytes"]},\n      "sha256": "{view["sha256"]}"'
            if text.count(old) != 1:
                sys.exit(f"{path.name}: the listing's entry is written in another way")
            text = text.replace(old, f'"bytes": {len(new)},\n      "sha256": "{hashlib.sha256(new).hexdigest()}"')
            if a.write:
                file.write_bytes(new)
                path.write_text(text, encoding="utf-8", newline="\n")
    print(f"{a.folder}: " + ", ".join(f"{n} {k}" for k, n in changed.items()) + (" written" if a.write else " to write"))


if __name__ == "__main__":
    main()
