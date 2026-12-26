#!/usr/bin/env python3
"""The designs of the images of broken forms: the edit is that of the break file catalog/xfs/breaks/<invariant ID>-<n>.json (breaks.md), the rest is in
catalog/xfs/break-images/, a file of the same name for each break that has an image. Usage (repository root):
  python .claude/skills/corpus-xfs/scripts/make-breaks.py [BREAK...]      all of break-images without a name
A break without a file there gets the record's rule as purpose, its `shows` from the proof (bulk-breaks.py), and its base by the broken structure: `groups`
for a superblock or group header of a plain volume, else the break file's own, with `company` (below) after its steps.
A file of break-images: `company` false for a base that must stay as it is; `alone` true where Linux hangs or crashes; `base`, a name of BASES, where the break file's own base (make-designs.py translates it) shows less; `edits`, where the shared
base needs others; `purpose`, one sentence on what is wrong; `shows`, what a reader that misses it returns, and what is right; `readme`, more
sentences for the readme. For the build: `version` 4 for an image without checksums, `format` more options, `damage` (the driver's lines at a
refused mount) with `reason`, `accepted`, `content`, `quota_later` true where the log must hold the superblock: quotas are turned on by the mount before the crash, not by the first one,
`warnings` (the driver warns in earnest), `refuses` true where Linux refuses the volume and the record does not say so, `refusal` with `break_steps` (what the driver says at a refusal that looks like a fault of the host). Writes the design and the readme's entry in
.corpus-work/xfs/readmes.json.

Company, for a base of a break file: folders in each group with files, files of 5 and of 30 extents, a folder of 60 names, links, attributes, a file on the
realtime device where there is one, and 64 KiB of deleted marker text in each group, so that a wrong number leads to other data. A log that is not
applied also has transactions of others before and after the record's own.

The shared bases. A break counts only when a reader that trusts it returns something else, so each base has other valid things where a wrong
number leads (trusting-reader.py says what such a reader returns):
  groups      four groups of 8184 blocks, eight less than a power of two. Groups 0, 1 and 2 have the same layout: a folder, inodes 128 to 319 and one
              block for each file, so a wrong group size or shift leads to another file. Inode 256 of group 0 is the folder `decoy`: a wrong count of
              inodes or size of blocks takes it for the root. Block and leaf folders, a file with 5 extents, one with 30 (an extent tree); behind each
              group's files 64 KiB of deleted marker text. The log is in group 3.
  log         three files and an empty folder, then a log that the volume has not applied: `one` renamed; `new` written; five attributes, in a block of
              their own, for `same`; 70 files made in `many`; `two` renamed. The names show how far a reader replayed."""
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CAT, READMES = ROOT / "catalog" / "xfs", ROOT / ".corpus-work" / "xfs" / "readmes.json"
M = "$MOUNT"
PENDING = "pending: bulk-breaks.py writes this line from the proof of the try"
NO_REPLAY = "A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break."


def write(path, *more):
    return ["$CONTENT", "write", M + path, "--seed", "$SEED", "--identity", path, *more]


def fill(folder, prefix, count):
    return ["$FSOP", "fill", M + folder, "--count", str(count), "--seed", "$SEED", "--identity-root", folder, "--size", "100", "--prefix", prefix]


def direct(path, n, unit=4096):
    return ["$OPS", "write-direct", M + path, "--seed", "$SEED", "--identity", path, "--ranges", ",".join(f"{2 * unit * i}:{unit}" for i in range(n))]


def fsync(path):
    return ["xfs_io", "-c", "fsync", M + path]


def company(realtime, unit):
    """After the steps of a break file."""
    folders = [f"/company/c{k}" for k in range(5)]
    out = [["mkdir", M + "/company"], ["mkdir", *(M + p for p in folders)], *(fill(p, f"n{k}", 40) for k, p in enumerate(folders))]
    out += [direct("/company/c1/extents", 5, unit), direct("/company/c2/tree", 30, unit), ["mkdir", M + "/company/block"]]
    out += [["ln", *(f"{M}/company/c{k % 5}/n{k % 5}{k // 5:02d}" for k in range(60)), M + "/company/block"]]
    out += [["ln", "-s", "c1/n103", M + "/company/short"], ["ln", "-s", "x" * 600, M + "/company/long"]]
    out += [["setfattr", "-n", f"user.k{k}", "-v", f"{k}" * 100, M + "/company/c0/n001"] for k in range(5)]
    if realtime:
        out += [["xfs_io", "-f", "-c", "chattr +t", M + "/company/realtime"], ["$CONTENT", "write", M + "/company/realtime", "--seed", "$SEED", "--identity", "/company/realtime", "--size", "262144"]]
    marks = [f"{p}/marker" for p in folders[:4]]
    return [*out, ["sync", "-f", M], *(write(p, "--size", "65536") for p in marks), ["sync", "-f", M], ["rm", *(M + p for p in marks)]]


def around():
    """(before the log is held, after the mount that follows, after the record's steps) for a log that is not applied."""
    return ([["mkdir", M + "/company", M + "/company/many"], *(write(f"/company/{n}", "--size", "600") for n in ("one", "two", "same"))],
            [["mv", M + "/company/one", M + "/company/one-moved"], fsync("/company/one-moved"), write("/company/new", "--size", "600"), fsync("/company/new")],
            [fill("/company/many", "m", 20), fsync("/company/many/m19"), ["mv", M + "/company/two", M + "/company/two-moved"], fsync("/company/two-moved")])


def groups():
    out = [["mkdir", *(f"{M}/g{k}" for k in range(4))]]   # each new folder goes to the next group, from group 0 on after a mount
    out += [fill("/g1", "a", 189), fill("/g2", "b", 189), fill("/g0", "c", 124)]
    out += [["mkdir", f"{M}/decoy", f"{M}/block", f"{M}/two", f"{M}/three"], fill("/g0", "d", 127)]
    out += [direct("/g1/extents", 5), direct("/g1/tree", 30)]
    out += [["ln", *(f"{M}/g{g}/{n}" for g, n in ((0, "c003"), (0, "c011"), (1, "a005"), (1, "a012"), (2, "b007"), (2, "b014"))), f"{M}/decoy"],
            ["ln", *(f"{M}/g{1 + i % 2}/{'ab'[i % 2]}{20 + i:03d}" for i in range(40)), f"{M}/block"]]
    marks = [f"/g{k}/marker" for k in (0, 1, 2)]
    return [*out, ["sync", "-f", M], *(write(p, "--size", "65536") for p in marks), ["sync", "-f", M], ["rm", *(M + p for p in marks)]]


def log():
    return [write("/one", "--size", "600"), write("/two", "--size", "600"), write("/same", "--size", "600"), ["mkdir", M + "/many"],
            ["umount", M], ["$OPS", "hold-writeback"], ["mount", "-t", "xfs", "$DEV", M],
            ["mv", M + "/one", M + "/one-moved"], fsync("/one-moved"), write("/new", "--size", "600"), fsync("/new"),
            *(["setfattr", "-n", f"user.k{k}", "-v", "v" * 100, M + "/same"] for k in range(5)), fsync("/same"), fill("/many", "m", 70), fsync("/many/m69"),
            ["mv", M + "/two", M + "/two-moved"], fsync("/two-moved"), {"crash": "shutdown-logflush"}]


TEXT = lambda p: [{"offset": 0, "length": 600, "kind": "content", "identity": p, "at": 0}]  # noqa: E731
BASES = {   # name: (size, mkfs options, steps, more of the design)
    "groups": ("130944K", ["-d", "agcount=4", "-l", "size=16m,agnum=3", "-L", "sound"], groups, {}),
    "log": ("300M", ["-l", "size=64m"], log, {"content": {"/one": TEXT("/one"), "/two": TEXT("/two"), "/one-moved": None, "/two-moved": None, "/new": None, **{f"/many/m{k:02d}": None for k in range(70)}}}),
}


def design(x, md, invariants):
    m = re.fullmatch(r"XFS-INV-((?:INV-)?[A-Z0-9]+)-(\d+)-(\d+)", x["id"])
    cid = x["id"].rsplit("-", 1)[0]
    if cid not in invariants:
        raise SystemExit(f"{x['id']}: no live invariant")
    more = {}
    if "purpose" not in x:   # a break without a text of its own: the record's rule, and bulk-breaks.py says after the try what a reader shows
        x["purpose"] = "The volume breaks this rule: " + str(invariants[cid]["rule"]).strip().rstrip(".") + "."
        x["shows"] = PENDING
    own, plain = x["base"], re.compile(r"(?:-m \S+ )?-l size=16m")
    if isinstance(own, dict) and re.match(r"(SB|AG|ALLOC)-", x["id"][8:]) and own["size"] == "128m" and not own.get("rt") and plain.fullmatch(own["mkfs"]) \
            and all(re.match(r"(?:\w=)?(?:sb|agi|agf|agfl)\(", e.get("ed", "")) and "I(" not in e["ed"] and "crc=0" not in own["mkfs"] for e in x["edits"]):
        x["base"], meta = "groups", re.match(r"-m (\S+)", own["mkfs"])
        x["format"] = [*x.get("format", []), *(["-m", meta[1]] if meta else [])]
    if isinstance(x["base"], str):
        if x["base"] == "log":
            x["edits"] = [{**e, "nth": "mid"} if "item" in e and "nth" not in e and "match" not in e else e for e in x["edits"]]
        size, options, steps, more = BASES[x["base"]]
        slug = f"xfs-4k-inv-{m[1].lower()}-{m[2]}-{m[3]}"
        meta = [*(["crc=0"] if x.get("version") == 4 else []), "uuid=" + md.UUID + hashlib.sha256(slug.encode()).hexdigest()[:12]]
        d = {"slug": slug, "configuration": {"size": size, "format": ["mkfs.xfs", "--unsupported", "-m", ",".join(meta), *options, *x.get("format", []), "-K"], "mount": []},
             "steps": [s if isinstance(s, dict) else {"argv": s} for s in steps()]}
        d["steps"].append({"where": "host", "case": [cid], "argv": ["$BREAK", json.dumps({"edits": x["edits"], "crc": x["crc"]}, ensure_ascii=False), "$IMG"]})
    else:
        tmp = ROOT / "tmp" / f"{x['id']}.json"
        tmp.parent.mkdir(exist_ok=True)
        tmp.write_text(json.dumps({k: x[k] for k in ("id", "base", "edits", "crc", "mount", "expected") if k in x}), encoding="utf-8")
        try:
            d = md.break_design(tmp, invariants)
            if "'rtsb'" in json.dumps(x["edits"]):   # it lies on the realtime device
                d["steps"][-1]["argv"].append("$IMG1")
        finally:
            tmp.unlink()
        if x.get("company", True) and own.get("end") != "none":
            steps, argv = d["steps"], lambda k: [{"argv": s} for s in k]
            if any("crash" in s for s in steps):
                early, first, late = around()
                at = next(i for i, s in enumerate(steps) if s.get("argv", [""])[0] == "umount")
                held = next(i for i in range(at, len(steps)) if steps[i].get("argv", [""])[0] == "mount") + 1
                end = next(i for i, s in enumerate(steps) if "crash" in s)
                for e in x["edits"]:   # the first item of the log is of its first transaction, where a reader that stops shows what one without a replay does
                    if "item" in e and "nth" not in e and "match" not in e:
                        e["nth"] = "mid"
                steps[-1]["argv"][1] = json.dumps({**json.loads(steps[-1]["argv"][1]), "edits": x["edits"]}, ensure_ascii=False) if any(e.get("nth") == "mid" for e in x["edits"]) else steps[-1]["argv"][1]
                d["steps"] = [*steps[:at], *argv(early), *steps[at:held], *argv(first), *steps[held:end], *argv(late), *steps[end:]]
            else:
                block = re.search(r"-b size=(\d+)", own["mkfs"] or "")
                more_steps = argv(company(own.get("rt") and "rtdev=$RT" in own["mkfs"], max(4096, int(block[1]) if block else 4096)))
                d["steps"] = [*steps[:-1], *more_steps, steps[-1]]
    if x.get("quota_later"):
        d["configuration"]["mount"] = []
    out = {"slug": d["slug"], "purpose": f"Break {m[3]} of {cid}. {x['purpose']}", "configuration": d["configuration"], "shows": {cid: x["shows"]}, **more}
    if x.get("damage"):
        out["damage_after_replay"] = x["damage"] if isinstance(x["damage"], dict) else {"refused": True, "lines": x["damage"], "reason": x["reason"]}
    out.update({k: x[k] for k in ("content", "accepted", "refusal", "refuses", "break_steps", "alone") if k in x})
    if x.get("warnings"):
        out["kernel_warnings_expected"] = True
    return {**out, "steps": d["steps"]}


def main():
    spec = importlib.util.spec_from_file_location("make_designs", Path(__file__).with_name("make-designs.py"))
    md = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(md)
    invariants = {r["id"]: r for r in map(json.loads, (CAT / "invariants.jsonl").read_text(encoding="utf-8").splitlines()) if r.get("status") != "retired"}
    readmes = json.loads(READMES.read_text(encoding="utf-8")) if READMES.is_file() else {}
    names = sys.argv[1:] or sorted(p.stem for p in (CAT / "break-images").glob("*.json"))
    skipped = 0
    for n in names:
        name = f"{n if n.startswith('XFS-INV-') else 'XFS-INV-' + n}.json"
        x = {"crc": "recompute", **json.loads((CAT / "breaks" / name).read_text(encoding="utf-8")), **(json.loads(own.read_text(encoding="utf-8")) if (own := CAT / "break-images" / name).is_file() else {})}
        try:
            d = design(x, md, invariants)
        except md.Cannot as e:
            skipped += 1
            print(f"{n}: no design: {e}")
            continue
        (CAT / "designs" / f"{d['slug']}.json").write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        dirty = any("crash" in s for s in d["steps"]) or any("append" in e for e in x["edits"])
        readmes[d["slug"]] = "\n\n".join(t for t in (x["purpose"] + " The rest of the volume is sound.", x.get("readme"), NO_REPLAY if dirty else None) if t)
    READMES.write_text(json.dumps(readmes, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"make-breaks: {len(names) - skipped} designs" + (f", {skipped} without" if skipped else ""))


if __name__ == "__main__":
    main()
