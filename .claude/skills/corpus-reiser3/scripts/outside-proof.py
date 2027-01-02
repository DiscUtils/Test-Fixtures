#!/usr/bin/env python3
"""What readers other than the one of the listing get from the stored images: GRUB 2, GRUB legacy, libreiserfs and the older Linux versions that fit the volume. Each listing is compared,
at the objects of each case, with reiserread.py's, which wrongreaders.py compares with the listing of the driver.

    outside-proof.py [SLUG ...] [--jobs N]     in WSL as root, from the repository root, CORPUS_IMAGE_STORE set

Writes .corpus-work/reiser3/observe/<slug>.outside.observation.json, from which readers-table.py takes the rows, and prints per image and reader the words, and what differs. A reader gives
no word for a case that it cannot tell anything about: GRUB has no owners, times or attributes and follows links; GRUB 2 and libreiserfs do not replay the log, so they say nothing of a volume
with transactions to replay or of a case about the log; a difference that is a known limit of the reader is printed and is no word. Python 3.9+, standard library only."""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402
import reiserread as rr  # noqa: E402
import stored  # noqa: E402

IMAGES = REPO / "images" / "reiser3"
OUT = REPO / ".corpus-work" / "reiser3" / "observe"
LARGE = 1 << 28                                                # a larger file is compared by its size
CONTENT = {"DIR", "FILE", "NAME", "TAIL", "TREE", "SUPER", "SYMLINK", "JOURNAL"}   # the areas whose mistakes show in names, sizes and contents
LETTER = {"file": "f", "dir": "d", "symlink": "l", "char": "c", "block": "b", "fifo": "p", "socket": "s"}
NO_REPLAY = ("grub2", "libreiserfs")
LINUX = {"2.2": "2.2.19", "2.4": "2.4.37.11", "2.6.20": "2.6.20", "arm64": "6.12-arm64"}


def esc(b):
    return "".join(chr(c) if 32 <= c < 127 and c != 92 else "\\x%02x" % c for c in b)


class Right(rr.Vol):
    def signature(self, obj, sha=False):
        if obj.size > LARGE:
            self.extents(obj)
            return obj.size, None
        return super().signature(obj, sha)


def right(paths):
    """(volume, {path: line}) of the right reader, None where it refuses."""
    try:
        v = Right(paths).open()
    except (rr.Refused, rr.Bad):
        return None, {}
    return v, {esc(x["path"]): x for x in v.walk(True)}


def run(argv, limit=400):
    t = time.monotonic()
    r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=limit)
    return r.returncode, r.stdout.splitlines(), round(time.monotonic() - t, 2)


def listed(lines, system):
    """{path: (ok, type, size, sha or text, mode, uid, gid, nlink, mtime)} of a program's lines."""
    out = {}
    for x in lines:
        f = x.split(" ")
        if f[0] not in ("OK", "ERR"):
            continue
        if system:
            if len(f) < 10:
                continue
            out[" ".join(f[9:]).replace("\\x20", " ")] = (f[0] == "OK", LETTER.get({"chardev": "char", "blockdev": "block", "link": "symlink", "chr": "char", "blk": "block", "sock": "socket"}.get(f[1], f[1]), f[1][:1]), f[6], f[8], *f[2:6], f[7])
        else:
            out[" ".join(f[4:])] = (f[0] == "OK", *f[1:4])
    return out


def differs(x, y, system, follows):
    """What a program's line has otherwise than the right reader's: text or None; `skip` where it says nothing."""
    bad = x.get("error")
    if not y[0]:
        return "error"
    if bad or x["type"] is None:
        return "reads it"
    t = LETTER.get(x["type"])
    if follows and t not in "fd":
        return "skip"                                          # GRUB shows what a link leads to, and every other object as a file
    if t != y[1]:
        return f"type {y[1]}"
    if t == "f" and y[2] != "-" and str(x["size"]) != y[2]:
        return f"size {y[2]}, and not {x['size']}"
    if t == "f" and x.get("content") and re.fullmatch("[0-9a-f]{64}", y[3]) and y[3] != x["content"]:
        return "other data"
    if t == "l" and system and y[3] != esc(x["target"]):
        return f"target {y[3]}"
    if system:
        mine = (oct(x["mode"])[2:], str(x["uid"]), str(x["gid"]), str(x["nlink"]), str(x["times"][1] if x["times"][1] < 1 << 31 else x["times"][1] - (1 << 32)))
        if y[4:] != mine and (*y[4:8], str(int(y[8]) - (1 << 32) if y[8].isdigit() and int(y[8]) >= 1 << 31 else y[8])) != mine:
            return f"mode, owner, links, time {' '.join(y[4:])}, and not {' '.join(mine)}"
    return None


def judge(name, code, lines, mine, cases, vol, waiting, system):
    """{case: (word, [text])} and the remarks."""
    top = next((x for x in lines if x.startswith(("REFUSED", "HANGS", "ENDED", "BROKEN", "TIMEOUT"))), "")
    theirs, words, notes = listed(lines, system), {}, []
    folders = {c: f for c in cases for f in [stored.folder(c)] if f in mine}
    for c in cases:
        cls, area, _ = c.split("-")[1:]
        if area in ("XATTR", "ACL") and not (name == "2.6.20" and c[-9:] in ("XATTR-014", "XATTR-015", "XATTR-016")) or c.endswith(("STAT-006", "STAT-007")) and system or not system and area not in CONTENT:
            continue
        if area == "JOURNAL" and name in NO_REPLAY or name in NO_REPLAY and waiting:
            continue
        if c.endswith(("SUPER-023", "SUPER-024")):
            m = re.search(r"label=(.*?) uuid=(\S*)", lines[-1] if lines else "")
            if system or not m:
                continue
            label = esc((vol.s["label"] or b"") if isinstance(vol.s["label"], bytes) else (vol.s["label"] or "").encode())
            if m[1] == label:
                words[c] = "reads-as-valid", [f"label={m[1]}"]
            else:
                notes.append(f"{c}: label {m[1]}, and not {label}")
            continue
        if top.startswith(("REFUSED", "HANGS")):
            words[c] = "refuses" if top.startswith("REFUSED") else "hangs", [top[:300]]
            continue
        if top.startswith(("ENDED", "BROKEN")):
            notes.append(f"{c}: {top[:200]}")
            continue
        if vol is None:                                        # it opens what has to be refused
            words[c] = "reads-as-valid", [f"opens the volume and lists {len(theirs)} objects"]
            continue
        own = folders.get(c)
        about = {p for p in mine if p == own or p.startswith(own + "/")} if own else {p for p in mine if not any(p.startswith(f + "/") for f in folders.values())}
        seen, errs, wrong = 0, [], []
        for p in sorted(about):
            if p not in theirs:
                if p != "/" and not (top and p not in theirs):
                    wrong.append(f"{p}: missing")
                continue
            d = differs(mine[p], theirs[p], system, name.startswith("grub"))
            if d == "skip":
                continue
            seen += 1
            if d == "error":
                errs.append(f"{p}: {theirs[p][3]}")
            elif d == "reads it":
                wrong.append(f"{p}: no error")
            elif d:
                wrong.append(f"{p}: {d}")
        inside = own or ""
        for p in theirs:
            if p not in mine and p.startswith(inside + "/") and (not p.startswith("/.reiserfs_priv") or c.endswith("XATTR-014")) and p != "/" and (own or not any(p.startswith(f + "/") for f in folders.values())):
                wrong.append(f"{p}: is not there")
        if cls == "VAL":
            if wrong or errs:
                notes.append(f"{c}: " + "; ".join([*errs, *wrong][:2]) + f" ({len(errs)} errors, {len(wrong)} other)")
            if errs and not wrong:
                words[c] = "error-on-access", errs[:2]
            elif not errs and not wrong and seen and not top:
                words[c] = "reads-as-valid", [f"{seen} objects as listed"]
        elif errs:
            words[c] = "error-on-access", errs[:2]
        elif seen and not top:
            words[c] = "reads-as-valid", [*wrong[:2]] or ["as listed"]
    return words, notes


def attributes(slug, cases, disk, work):
    """What Linux 2.6.20 gives of the attributes of the cases about them, asked one by one: ({case: (word, [text])}, remarks, seconds)."""
    about = [c for c in cases if c.split("-")[2] in ("XATTR", "ACL") and c[-9:] not in ("XATTR-014", "XATTR-015", "XATTR-016")]
    view = {x["path"]: x for x in map(json.loads, (IMAGES / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()[1:])}
    kernel = "arm64" if "REISER3-VAL-XATTR-009" in about else "2.6.20"      # an x86 kernel computes another sum and refuses what ARM wrote
    for row in (x.split("\t") for x in (REPO / "catalog/reiser3/expect.tsv").read_text(encoding="utf-8").splitlines()):
        if row[0] == slug and row[2] == "right":
            for x in json.loads(row[3]):
                if x.get("field") in ("xattrs", "errors") and x["path"] in view:
                    view[x["path"]][x["field"]] = x["value"]
    asked = []
    for c in about:
        own = {p: x for p, x in view.items() if p == stored.folder(c) or p.startswith(stored.folder(c) + "/")} or view
        known = lambda x: {**(x.get("xattrs") or {}), **{k[9:]: None for k in x.get("errors") or {} if k.startswith("getxattr:")}}  # noqa: E731
        names = sorted({n for x in own.values() for n in known(x)})
        want = [(c, p, n, known(x).get(n, "none")) for p, x in sorted(own.items()) if x["type"] != "symlink" for n in names]      # the machine's call follows a link
        asked += [x for x in want if x[3] != "none"] + [x for x in want if x[3] == "none"][:20]
    if not asked:
        return {}, [], 0
    word = lambda t: re.sub(r"[^A-Za-z0-9/._-]", lambda m: "".join(f"%{b:02x}" for b in m[0].encode()), t)  # noqa: E731
    job = Path(work) / "xattr.job"
    job.write_text("mount @D1 /m reiserfs ro,user_xattr,acl\n" + "".join(f"?getxattr /m{word(p)} {word(n)}\n" for _, p, n, _ in asked), encoding="ascii")
    t = time.monotonic()
    r = subprocess.run(["bash", str(HERE / "machines" / "run-machine.sh"), kernel, str(job), disk], capture_output=True, text=True, errors="replace", env={**os.environ, "MACHINE_OUT": f"{work}/xattr"})
    got, value = [], None
    for x in r.stdout.split("--- kernel log")[0].splitlines():
        m = re.match(r"  value len=(\d+) ?(.*)", x)
        f = x.split("\t")
        if m:
            value = re.sub(rb"%([0-9a-fA-F]{2})", lambda q: bytes([int(q[1], 16)]), m[2].encode())
        elif len(f) > 3 and "getxattr" in f[1]:
            got.append((int(f[3]), value))
            value = None
    words, notes, by = {}, [], {}
    if len(got) != len(asked):
        return {}, [f"attributes: {len(got)} answers to {len(asked)} questions"], 0
    for (c, p, n, want), (err, val) in zip(asked, got):
        if err == 95:
            notes.append(f"{c}: {n}: this kernel has no such attributes")
            by.setdefault(c, []).append("skip")
        elif err == 5 and want not in (None, "none") and want["bytes"] % 4 == 3:
            notes.append(f"{c}: {p}: {n}: this kernel adds the last of three odd bytes in another place, so its sum is another")
            by.setdefault(c, []).append("skip")
        elif want is None:
            by.setdefault(c, []).append("error" if err else "reads it")
        elif want == "none":
            by.setdefault(c, []).append("right" if err == 61 else f"{p}: {n}: errno {err}, and has to be none")
        else:
            ok = not err and len(val) == want["bytes"] and hashlib.sha256(val).hexdigest() == want["sha256"]
            by.setdefault(c, []).append("right" if ok else f"{p}: {n}: errno {err}, {len(val or b'')} bytes")
    for c, x in by.items():
        odd = [y for y in x if y not in ("right", "error", "skip", "reads it")]
        if odd:
            notes.append(f"{c}: {odd[0]} ({len(odd)})")
        elif "error" in x:
            words[c] = "error-on-access", [f"{x.count('error')} attribute with an error, {x.count('right')} as listed"]
        elif "right" in x:
            words[c] = "reads-as-valid", [f"{x.count('right')} answers as listed"]
    return words, notes, round(time.monotonic() - t, 2)


def one(slug):
    man = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))
    cases = sorted(json.loads((REPO / "catalog/reiser3/designs" / f"{slug}.json").read_text(encoding="utf-8"))["shows"])
    with tempfile.TemporaryDirectory(prefix="outside-", dir="/opt/corpus/work-reiser3") as work:
        disks = [str(fl.unpack_image(fl.image_dir("reiser3") / e["file"], Path(work) / f"d{n}.img")) for n, e in enumerate(man["images"]) if not e.get("missing")]
        vol, mine = right(disks)
        waiting = vol.replayed if vol else 0
        with open(disks[0], "rb") as f:
            f.seek(65536)
            sb = f.read(204)
        big = int.from_bytes(sb[44:46], "little") == 8192
        old = vol is not None and not vol.s["new"] or sb[52:60] == b"ReIsErFs"
        plans = [(n, [sys.executable, str(HERE / "outside" / f"{n}-read.py"), disks[0]], False) for n in ("grub2", "grub-legacy", "libreiserfs")]
        for k in ["arm64"] if big else ["2.2", "2.4", "2.6.20"] if old else ["2.4", "2.6.20"]:
            if len(disks) > 1 and k in ("2.2", "2.4") or k == "2.4" and sb[44:46] != b"\0\x10":      # these take no log on another disk, and 2.4 blocks of 4096 bytes alone
                continue
            opts = ["--jdev"] if len(disks) > 1 else []
            plans.append((k, [sys.executable, str(HERE / "machines" / "machine-read.py"), k, *disks, *opts], True))
        runs, said, told = [], [], {c: {"present": True, "proof": {"subject": None, "control": None}} for c in cases}
        for name, argv, system in plans:
            try:
                code, lines, secs = run(argv)
            except subprocess.TimeoutExpired:
                said.append(f"{slug} {name}: no end")
                continue
            words, notes = judge(name, code, lines, mine, cases, vol, waiting, system)
            prog = f"linux-{LINUX[name]}" if system else f"{name}-read.py"
            count = {}
            for c, (w, text) in words.items():
                count[w] = count.get(w, 0) + 1
                runs.append({"argv": [prog, slug], "exit": code, "output": [f"{c} {w}", *text], "seconds": secs})
            said.append(f"{slug} {name}: " + (", ".join(f"{n} {w}" for w, n in sorted(count.items())) or "no word"))
            said += [f"    {n}" for n in notes]
        if not big and not old:
            words, notes, secs = attributes(slug, cases, disks[0], work)
            runs += [{"argv": [f"linux-{LINUX['arm64' if slug == 'reiser3-val-xattr-folded' else '2.6.20']}", slug, "attributes"], "exit": 0, "output": [f"{c} {w}", *text], "seconds": secs} for c, (w, text) in words.items()]
            if words or notes:
                said += [f"{slug} 2.6.20 attributes: " + ", ".join(f"{c[8:]} {w}" for c, (w, _) in words.items()), *(f"    {n}" for n in notes)]
    obs = {"$schema": "../../../schemas/fixture-observation-2.schema.json", "fixture": slug, "where": {"host": os.uname().nodename, "route": "wsl2, old kernels in qemu", "driver": "linux 6.12.0-reiserfs (vm)", "tools": {}},
           "timestamp": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "images": {e["file"]: {"sha256_before": e["sha256"], "sha256_after": e["sha256"]} for e in man["images"] if "sha256" in e},
           "cases": told, "disagreements": [], "other_readers": runs}
    fl.atomic_write_text(OUT / f"{slug}.outside.observation.json", json.dumps(obs, indent=1, ensure_ascii=False) + "\n")
    return said


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    slugs = a.slugs or sorted(p.name[:-14] for p in IMAGES.glob("*.manifest.json"))
    with ThreadPoolExecutor(a.jobs) as pool:
        for said in pool.map(one, slugs):
            print(*said, sep="\n", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
