#!/usr/bin/env python3
"""One disk for many cases: the sources of designs whose writer runs with the same options, each case in its own folder /cases/<ID>.

  merge-designs.py write DISK...      the design of each disk of catalog/squashfs/merged.tsv (disk, topic, case, old design), from the old designs
  merge-designs.py try DISK...        the comparison below on an image that the design's steps make here, before it is built
  merge-designs.py compare DISK...    the built disk against the old images: every wrong reader that a case of the disk names must go wrong at a path
                                      in the folder of a case when, and only when, it goes wrong there on the case's old image, and in the same
                                      way; and the case's rule (case-rules.tsv) must hold on the same files. Prints what differs; exit 1

A case that shared its old image has a folder of its own here too. File contents that two cases have in common are made different, since the
writer stores alike files once. The old designs and images are looked for in their places and then in the folder of $CORPUS_REMOVED."""
import copy
import hashlib
import json
import os
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(ROOT / "tools/corpus/common"), str(ROOT / "tools/corpus/phase2")]
DESIGNS = Path(os.environ.get("CORPUS_DESIGNS", ROOT / "catalog" / "squashfs" / "designs"))
TABLE = Path(os.environ.get("CORPUS_MERGED", ROOT / "catalog" / "squashfs" / "merged.tsv"))
REMOVED = Path(os.environ.get("CORPUS_REMOVED", "/mnt/d/DiscUtils-Test-Fixtures/removed/squashfs-fewer"))
ALIKE_OPTIONS = {"-xattrs"}                                    # what the writer does anyway
GIVEN = "the bytes that the writer was given"                  # make-designs.py told
# plain forms that take their files to a disk whose options hold the form too: the steps that would undo it are left out, and the options may differ
PLAIN = {"SQUASHFS-ID-001": ["chown"], "SQUASHFS-ID-008": [], "SQUASHFS-XATTR-057": ["setfattr"],
         "SQUASHFS-INODE-011": [], "SQUASHFS-INODE-031": []}


def rows():
    out = {}
    for x in TABLE.read_text(encoding="utf-8").splitlines()[1:]:
        disk, topic, case, old = x.split("\t")
        out.setdefault(disk, (topic, []))[1].append((case, old))
    return out


def old_design(slug):
    p = next(p for p in (DESIGNS / f"{slug}.json", REMOVED / slug / f"{slug}.json") if p.is_file())
    return json.loads(p.read_text(encoding="utf-8"))


def raw_of(text):
    hexed, _, times = text.partition("*")
    return bytes.fromhex(hexed) * int(times or 1)


def moved(design, case, taken):
    """(steps before the times are set, steps behind, content, {list file: lines}) of a design whose tree goes to /cases/<case>. A tree that the
    writer gets as a list of names keeps its files under $SRC/content/<case>, and the list's lines get the new paths"""
    here, fmt = f"cases/{case}", design["configuration"]["format"]
    listed = "-F" in fmt
    base = "$SRC/src" if "$SRC/src" in fmt else "$SRC"
    assert not design.get("steps") and not design.get("writers"), case
    given = [x for f in ("-F", "--xattr-file") if f in fmt for x in [fmt[fmt.index(f) + 1]]]

    def place(a):
        if listed and a[:4] == "$SRC":
            return a.replace("$SRC/content", f"$SRC/content/{case}") if a.startswith("$SRC/content") else a if a == "$SRC" or a in given else f"$SRC/content/{case}/{a[5:]}"
        return f"{base}/{here}{a[len(base):]}" if a == base or a.startswith(base + "/") else a

    new, lists, front, back, behind = {}, {}, [], [], False
    for s in design["source"]:
        a, s = list(s["argv"]), {k: v for k, v in s.items() if k != "case"}
        if a[0] in PLAIN.get(case, []):
            continue
        if a[:2] == ["$OPS", "times"]:
            assert a[2:] == ["$SRC", "1000000000"], case
            behind = True
            continue
        if a[:2] == ["$OPS", "text"] and a[2] in given:
            lists[a[2]] = lists.get(a[2], "") + "".join(x + "\n" for x in a[3:])
            continue
        if a[:2] == ["$OPS", "files"]:
            if any(f"{a[2]}/{n}" in given for n in a[4:]):
                lists[f"{a[2]}/{a[4]}"] = raw_of(a[3]).decode()
                continue
            data = raw_of(a[3]) if a[3] else b""
            if data:
                more = iter(range(0x21, 0x7F))
                while taken.setdefault(data, case) != case:    # another case has the same bytes
                    data = bytes([next(more)]) + data[1:]
                if data != raw_of(a[3]):
                    a[3] = data.hex()
                    for n in a[4:]:
                        new[n if a[2] == base else a[2][len(base) + 1:] + "/" + n] = data
            a[2] = f"$SRC/content/{case}" if listed and a[2] == "$SRC" else place(a[2])
        elif a[:2] == ["$CONTENT", "write"]:
            a[2] = place(a[2])
            i = a.index("--identity") + 1
            a[i] = f"/{here}{a[i]}"
        elif a[:2] == ["$OPS", "data"]:
            a[2] = place(a[2])
            a[4:] = [re.sub(r"^(\d+=[12]:\d+:\d+:)", rf"\1{here}/", x) for x in a[4:]]
        elif a[:2] == ["ln", "-s"]:
            a[-1] = place(a[-1])                               # the target stays what it is
        else:
            assert a[0] in ("mkdir", "chmod", "chown", "touch", "setfattr") or a[:2] in (["$OPS", x] for x in ("copy", "links", "named", "nodes")), a
            a = [place(x) for x in a]
        (back if behind else front).append({**s, "argv": a})
    content = {}
    for p, ranges in (design.get("content") or {}).items():
        if base != "$SRC" and p.startswith("/src/"):
            p = f"/src/{here}{p[4:]}"
        elif listed and p.startswith("/content/"):
            p = f"/content/{case}{p[8:]}"
        elif "$SRC" + p not in given:
            if listed and ranges is None:
                p = f"/content/{case}{p}"
            else:
                if p[1:] in new:
                    data = new[p[1:]]
                    ranges = [{"offset": 0, "length": len(data), "kind": "other", "what": "bytes the design writes out", "sha256": hashlib.sha256(data).hexdigest()}]
                p = f"/{here}{p}"
        ranges = copy.deepcopy(ranges)
        for r in ranges or []:
            if "identity" in r:
                r["identity"] = f"/{here}{r['identity']}"
        content[p] = ranges
    for name, text in lists.items():
        out = []
        for line in text.splitlines():
            if name.endswith(("list",)):
                w = line.split(" ")
                at = "/" + w[1].lstrip("/")
                if w[0] == "file" and len(w) == 5:
                    w.append(f"$SRC/content/{case}{at}")
                elif w[0] == "file":
                    w[5] = place(w[5])
                elif w[0] == "link":
                    w[5] = f"/{here}/" + w[5].lstrip("/")
                w[1] = f"/{here}{at}"
                line = " ".join(w)
            else:
                line = re.sub(r"^# file: /?", f"# file: {here}/", line)
                key, eq, value = line.partition("=")
                if eq and len(value) > 8:                      # a value that two cases have in common would be stored once
                    first = iter(range(0x41, 0x5B))
                    while taken.setdefault(("value", value), case) != case:
                        value = chr(next(first)) + value[1:]
                    line = key + eq + value
            out.append(line)
        lists[name] = out
    return front, back, content, lists


def options(design):
    f = [x for x in design["configuration"]["format"] if x not in ALIKE_OPTIONS]
    return f


def write(disk, topic, cases):
    taken, before, after, content, lists, shows, fmt = {}, [], [], {}, {}, {}, None
    accepted, folders = [], []
    for case, old in cases:
        d = old_design(old)
        if case not in PLAIN:
            assert fmt in (None, options(d)), (case, options(d), fmt)
            fmt = options(d)
        front, back, more, listed = moved(d, case, taken)
        base = "$SRC/src" if "$SRC/src" in options(d) else "$SRC"
        folders.append((case, f"$SRC/content/{case}" if "-F" in options(d) else f"{base}/cases/{case}"))
        before += [{"case": [case], **s} for s in front]
        after += [{"case": [case], **s} for s in back]
        content.update(more)
        for n, x in listed.items():
            lists.setdefault(n, []).append((case, x))
        shows[case] = d["shows"][case]
        accepted += [x for x in d.get("accepted", []) if x not in accepted]
    ids = [c for c, _ in cases]
    steps = [{"case": [c], "argv": ["mkdir", "-p", p]} for c, p in folders] + before
    for n, parts in lists.items():
        if n.endswith("list"):
            steps.append({"case": ids, "argv": ["$OPS", "text", n, "dir /cases 0755 0 0"]})
            parts = [(c, [f"dir /cases/{c} 0755 0 0", *x]) for c, x in parts]
        steps += [{"case": [c], "argv": ["$OPS", "text", n, *x]} for c, x in parts]
    if fmt[0] == "mksquashfs" or not lists:
        steps.append({"case": ids, "argv": ["$OPS", "times", "$SRC", "1000000000"]})
    out = {"slug": disk, "purpose": f"One disk for {len(ids)} cases, each in the folder /cases/<ID>: {topic}", "seed": "squashfs",
           "configuration": {"size": "none", "format": fmt}, "source": steps + after, "shows": shows}
    if content:
        out["content"] = content
        hashed(out)
    if accepted:
        out["accepted"] = accepted
    (DESIGNS / f"{disk}.json").write_text(json.dumps(out, ensure_ascii=True, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{disk}: {len(ids)} cases, {len(out['source'])} steps")


def execute(design, folder):
    """The image that the design's steps make here; the source tree stays in <folder>/made/source"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
    md = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(md)
    md.B.read_catalog()                                        # where the pinned tools are
    return md.execute(design, Path(folder) / "made")[1]


def hashed(design):
    """The hashes of files whose bytes are told by a hash only: taken from the source tree, since the bytes go with the file's path"""
    told = [(p, x) for p, ranges in design.get("content", {}).items() for x in ranges or [] if x.get("what") == GIVEN]
    if told:
        with tempfile.TemporaryDirectory(prefix="sqmerge.", dir=os.environ.get("CORPUS_UNPACK_DIR", "/root")) as d:
            execute(design, d)
            for p, x in told:
                data = (Path(d) / "made" / "source" / p[1:]).read_bytes()
                assert (x["offset"], x["length"]) == (0, len(data)), p
                x["sha256"] = hashlib.sha256(data).hexdigest()


def image(slug, folder, fresh=False):
    import fixturelib as fl
    if fresh:
        return execute(json.loads((DESIGNS / f"{slug}.json").read_text(encoding="utf-8")), folder)
    f = next(iter([*fl.kept_files(fl.image_dir("squashfs"), f"{slug}-img*.vhdx"), *sorted((REMOVED / slug).glob("*.vhdx.zst"))]))
    if str(f).endswith(".zst"):
        import subprocess
        subprocess.run(["zstd", "-q", "-d", str(f), "-o", f"{folder}/{slug}.vhdx"], check=True)
        f = Path(folder) / f"{slug}.vhdx"
    return fl.unpack_image(f, Path(folder) / f"{slug}.raw")


def astray(right, wrong, home=""):
    """{path below `home`: the fields in which the wrong reader's tree is not the right one's}; {"*": ...} when it refuses the volume. The folder
    itself is "": the root of an old image, the folder made for the case on the new one"""
    import wrongreaders as W
    r, w = W.shown(right), W.shown(wrong)
    if w is None or r is None:
        return {} if w is r else {"*": ["volume"]}
    out = {}
    for p in set(r) | set(w):
        if p and (p == (home or "/") or p.startswith(home + "/")):
            x, y = r.get(p, {}), w.get(p, {})
            if x != y:
                out[p[len(home):] if p != (home or "/") else ""] = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
    return out


def held(rule, facts, home=""):
    """Where a case's rule holds: "volume", or the paths below `home`, as astray() has them; the root itself for a rule about the root"""
    import tally
    import tally_squashfs as T
    got = tally.evaluate_all(tally.parse(rule), facts, T.VOLUME_PREFIXES)
    if got == "volume" or "inode.root" in rule:
        return "volume" if got else set()
    return {"" if p == (home or "/") else p[len(home):] for p in got or [] if p == home or p.startswith(home + "/")}


def compare(disk, fresh=False):
    """(disk, pairs looked at, what differs), path by path in the folder of a case and on its old image. A reader `leaks` = is wrong in the folder and
    was right on the whole old image; `lost` = right at a path where it was wrong; `alters` = wrong there in other fields altogether; `strays` = it
    does not get as far as the case's folder, having gone wrong above it; `never` = a
    case's own reader is right on both; `rule` = the case's rule does not hold where it held. What a reader spoils beside, on an image on which it
    was wrong anyway, and a false name in place of a right one, are no difference"""
    import tally
    import tally_squashfs as T
    import wrongreaders as W
    cases, every, named, rules = rows()[disk][1], W.readers(), W.named(), tally.load_rules("squashfs")
    want = sorted({r for c, _ in cases for r in named.get(c, [])})
    out, n = {}, 0

    def tell(what, r, c, more=""):
        out.setdefault((what, r), []).append(c[9:] + more)
    with tempfile.TemporaryDirectory(prefix="sqmerge.", dir=os.environ.get("CORPUS_UNPACK_DIR", "/root")) as d:
        new = image(disk, d, fresh)
        right, facts = W.look(new, W.Right), T.facts(new)
        wrong = {r: W.look(new, every[r]) for r in want}
        for old in dict.fromkeys(o for _, o in cases):
            raw = image(old, d)
            good, before = W.look(raw, W.Right), T.facts(raw)
            here = [c for c, o in cases if o == old]
            for c in here:
                was, now = held(rules[c][0], before), held(rules[c][0], facts, f"/cases/{c}")
                if not now or (was != now if "volume" in (was, now) else was - now):
                    tell("rule", rules[c][0], c, f" {was} now {now or 'nowhere'}")
            for r in want:
                was = astray(good, W.look(raw, every[r]))
                for c in here:
                    if c in PLAIN:
                        continue
                    n += 1
                    now, mine = astray(right, wrong[r], f"/cases/{c}"), r in named.get(c, [])
                    if mine and now and W.verdict(W.of_case(right, c), W.of_case(wrong[r], c))[0] == W.ASTRAY:
                        tell("strays", r, c)
                    false = {p for p in was if p not in ("", "*") and p not in good}
                    gone = [] if "*" in was and now else sorted(set(was) - set(now) - (false if set(was) - false else set()))
                    if now and not was:
                        tell("leaks", r, c, f" {sorted(now)[0]}")
                    if gone:
                        tell("lost", r, c, f" {gone[0]}")
                    elif mine and not was:
                        tell("never", r, c)
                    odd = [p for p in sorted(set(was) & set(now)) if not set(was[p]) & set(now[p])]
                    if odd:
                        tell("alters", r, c, f" {odd[0]} {was[odd[0]]} now {now[odd[0]]}")
            os.unlink(raw)
    return disk, n, [f"{disk[9:]}\t{w}\t{r}\t{len(c)}: {', '.join(c)}" for (w, r), c in sorted(out.items())]


def main():
    cmd, only = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    table = rows()
    todo = only or list(table)
    if cmd == "write":
        for disk in todo:
            write(disk, *table[disk])
        return 0
    if cmd in ("compare", "try"):
        bad = 0
        with ProcessPoolExecutor(2) as ex:
            for disk, n, out in ex.map(compare, todo, [cmd == "try"] * len(todo)):
                print(*(x[:600].encode("ascii", "backslashreplace").decode() for x in out), f"{disk}: {n} pairs of a reader and a case, {len(out)} differ", sep="\n", flush=True)
                bad += len(out)
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
