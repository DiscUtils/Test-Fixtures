#!/usr/bin/env python3
"""The answers of images that the kernel of the listing cannot read, or reads otherwise than the one that fits them: the listing of that other kernel, as rows of catalog/reiser3/expect.tsv.

    other-kernel.py            in WSL as root, from the repository root, CORPUS_IMAGE_STORE set; the rows of the images in PLAN are written anew

The kernel reads a copy of the stored image in a throwaway machine (machines/machine-read.py). Exit 1 where it does not read everything. Python 3.9+, standard library only."""
import csv
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
import stored  # noqa: E402

TABLE = REPO / "catalog" / "reiser3" / "expect.tsv"
HEAD = ["fixture", "case", "key", "value", "why"]
TYPES = {"file": 0o100000, "dir": 0o40000, "symlink": 0o120000, "char": 0o20000, "block": 0o60000, "fifo": 0o10000, "socket": 0o140000}
VALUE = b"0123456789abcdef" * 8                                # jobs/val-xattr-folded.sh
# image -> (case, kernel, whether the kernel of the listing refuses it, why)
PLAN = {
    "reiser3-val-hash-code-0": ("REISER3-VAL-SUPER-021", "2.4", True, "Linux 6.12 refuses hash code 0 here (vs-7000); Linux 2.4.37.11 finds the function from the names and read this listing"),
    "reiser3-val-8k": ("REISER3-VAL-SUPER-014", "arm64", True, "Linux on 4 KiB pages does not take the block size; Linux 6.12 for ARM with pages of 64 KiB read this listing"),
    "reiser3-val-log-zero-place": ("REISER3-VAL-JOURNAL-006", "2.6.20", True, "Linux 6.12 does not open a log on a device with number 0; Linux 2.6.20 replayed the log and read this listing"),
    "reiser3-val-35-long-names": ("REISER3-VAL-NAME-005", "2.2", False, "Linux 5.10 leaves out names above 255 bytes; Linux 2.2.19 wrote these and read them back"),
}


def line(x):
    """(path, the fields of a listing) of a line of machine-read.py."""
    f = x.split(" ")
    kind = {"chr": "char", "blk": "block", "sock": "socket", "link": "symlink"}.get(f[1], f[1])
    path = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), " ".join(f[9:]))
    out = {"type": {"char": "chardev", "block": "blockdev"}.get(kind, kind), "size": int(f[6]), "mode_octal": "0%o" % (TYPES[kind] | int(f[2], 8)), "owner": {"uid": int(f[3]), "gid": int(f[4])}, "nlink": int(f[5]),
           "mtime": datetime.datetime.fromtimestamp(int(f[7]), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000000Z")}
    if kind == "file":
        out["content"] = {"sha256": f[8], "holes": []}
    elif kind == "symlink":
        out["target"] = f[8]
    return path, out


def main():
    rows, bad = [], 0
    for slug, (case, kernel, refused, why) in PLAN.items():
        with tempfile.TemporaryDirectory(prefix="other-", dir="/opt/corpus/work-reiser3") as w:
            disks = list(stored.disks(slug, [f"{w}/0.img", f"{w}/1.img"]).values())
            with open(disks[0], "rb") as f:
                f.seek(65536 + 84)
                uid = str(uuid.UUID(bytes=f.read(16)))
            r = subprocess.run([sys.executable, str(HERE / "machines" / "machine-read.py"), kernel, *disks, *(["--jdev"] if len(disks) > 1 else [])], capture_output=True, text=True, errors="replace")
        said = r.stdout.splitlines()
        if r.returncode:
            print(f"{slug}: {(said or ['nothing'])[-1][:300]}")
            bad = 1
            continue
        listed = dict(line(x) for x in said if x.startswith("OK "))
        listed = {p: v for p, v in listed.items() if not p.startswith("/.reiserfs_priv")}
        label = [{"path": "volume", "field": "label", "value": None}, {"path": "volume", "field": "uuid", "value": uid}] if refused else []
        view = [json.loads(x) for x in (REPO / "images" / "reiser3" / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()][1:]
        known = {} if refused else {x["path"]: x for x in view if not x.get("errors") or set(x["errors"]) == {"listxattr"}}
        changes = label + [{"path": p, "line": v} for p, v in sorted(listed.items()) if p not in known]
        for p, v in listed.items():
            if p in known and any(known[p][k] != v[k] for k in ("size", "nlink", "mtime")):
                print(f"{slug}: {p[:80]}: the two kernels differ: {v}")
                bad = 1
        new = [(slug, case, "right", json.dumps(changes, ensure_ascii=False), why)]
        if refused:
            new += [(slug, case, "open", "unlisted", why), (slug, case, "result", "reads-as-valid", why), (slug, case, "volume", "true", why)]
        rows += new
        print(f"{slug}: {len(listed)} objects by {said[-1].split(':')[0]}")
    slug, case = "reiser3-val-xattr-folded", "REISER3-VAL-XATTR-009"
    p = stored.folder(case) + "/file-with-attribute"
    with tempfile.TemporaryDirectory(prefix="other-", dir="/opt/corpus/work-reiser3") as w:
        disk = stored.disks(slug, [f"{w}/0.img"])[0]
        Path(f"{w}/job").write_text(f"mount @D1 /m reiserfs ro,user_xattr\ngetxattr /m{p} user.summed\n")
        r = subprocess.run(["bash", str(HERE / "machines" / "run-machine.sh"), "arm64", f"{w}/job", disk], capture_output=True, text=True, errors="replace", env={**os.environ, "MACHINE_OUT": w})
    if VALUE.decode() not in r.stdout:
        print(f"{slug}: Linux for ARM does not give the value: {r.stdout[-300:]}")
        bad = 1
    else:
        why = "x86 compares the sum as it computes it itself and gives an error; Linux for ARM, which wrote the value, reads it back"
        rows += [(slug, case, "right", json.dumps([{"path": p, "field": "errors", "value": None}, {"path": p, "field": "xattrs", "value": {"user.summed": {"bytes": len(VALUE), "sha256": hashlib.sha256(VALUE).hexdigest()}}}]), why),
                 (slug, case, "result", "reads-as-valid", why)]
        print(f"{slug}: the value by Linux for ARM")
    mine = {r[0] for r in rows}
    old = [r for r in csv.reader(TABLE.open(encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE)][1:] if TABLE.is_file() else []
    with TABLE.open("w", encoding="utf-8", newline="\n") as f:
        f.writelines("\t".join(r) + "\n" for r in [HEAD, *sorted([r for r in old if r[0] not in mine] + [list(r) for r in rows])])
    return bad


if __name__ == "__main__":
    sys.exit(main())
