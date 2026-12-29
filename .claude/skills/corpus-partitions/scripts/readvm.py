#!/usr/bin/env python3
"""In a VM, for readers.py: what the running kernel makes of the partition table of /dev/vda, as one line of JSON behind the word READVM.

{"words": the kernel's command line has `gpt`, "parts": [[number, first byte, bytes, name, PARTUUID, SHA-256 of its content or null, or `error: ...`]],
"log": the kernel's lines about the table}. The bytes are read through the partition's own block device. Python 3.9+, standard library."""
import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path

MOST, MIB = 1 << 30, 1 << 20


def sample(start, length, size):
    """The pieces of a partition that are compared: the rule of readers.py."""
    if start >= size or length <= 0:
        return []
    if start + length > size:
        return [(0, min(MIB, size - start))]
    return [(0, length)] if length <= MOST else [(0, MIB), (length - MIB, MIB)]


def digest(folder, pieces):
    """Through a block node of our own: this VM's /dev has none for a partition."""
    h, node = hashlib.sha256(), f"/tmp/readvm-{folder.name}"
    os.mknod(node, stat.S_IFBLK | 0o600, os.makedev(*map(int, (folder / "dev").read_text().split(":"))))
    try:
        with open(node, "rb") as f:
            for off, size in pieces:
                f.seek(off)
                while size > 0:
                    b = f.read(min(MIB, size))
                    if not b:
                        return "error: ends early"
                    h.update(b)
                    size -= len(b)
    except OSError as e:
        return f"error: {e.strerror}"
    finally:
        os.unlink(node)
    return h.hexdigest()


def main():
    parts, disk = [], int(Path("/sys/block/vda/size").read_text()) * 512
    for p in Path("/sys/block/vda").glob("vda*"):
        if (p / "partition").is_file():
            said = dict(x.split("=", 1) for x in (p / "uevent").read_text(errors="replace").splitlines() if "=" in x)
            start, size = (int((p / n).read_text()) * 512 for n in ("start", "size"))
            parts.append([int((p / "partition").read_text()), start, size, said.get("PARTNAME"), said.get("PARTUUID"), digest(p, sample(start, size, disk))])
    log = subprocess.run(["dmesg"], capture_output=True, text=True, errors="replace").stdout.splitlines()
    print("READVM " + json.dumps({"words": "gpt" in Path("/proc/cmdline").read_text().split(), "parts": sorted(parts),
                                  "log": [re.sub(r"^\[[^]]*\] ?", "", x) for x in log if re.search(r"\bvda\d*:|GPT|EOD", x)]}))


main()
