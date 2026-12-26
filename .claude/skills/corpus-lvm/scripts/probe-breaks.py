#!/usr/bin/env python3
"""What every wrong reader makes of a broken form, before the form is built: which mistakes the disk catches, and with what.

    probe-breaks.py [NAME...] [--all-readers] [-v]     NAME: a break of etc/breaks.txt (`MDA-014`, `SNAP-014#1`); none: every one
    probe-breaks.py --recipes BASE [NAME...]           breaks of catalog/lvm/break-recipes.json on the base etc/bases/BASE.txt, before they
                                                       have a block of their own

Each base is made once in the VM (under --work, default /root/probe-lvm) and each break edited into a copy of it. A reader is one of wrong.py. Only
what its user sees counts: the volumes, their sizes, their bytes, and that one can't be read. One line per reader:

    other data   some volume comes out with bytes that stand on the disk and belong elsewhere (generated content of another place or volume)
    wrong size   a volume comes out longer or shorter, and its bytes are its own
    zeros        only zeros or bytes nothing explains are wrong: nothing that is worth reading lies where the reader ends up
    right data   everything as on the sound base: the mistake does no harm here
    nothing      a volume is gone or fails, and none is wrong
    REJECTED     the reader is wrong on the sound base already: it proves nothing here

The right reader (lvmcheck.py's Checked) must not come out as `other data` or `wrong size` itself: it knows the rule then, and the break is
REJECTED, too.
and a line for the break: the best of its named readers (all of them, with --all-readers or when none is named). In WSL as root, from the repository
root. Exit 1 when a named reader is rejected or the best is not `other data`."""
import argparse
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wrong  # noqa: E402  (puts tools/corpus/common on the path)
import lvmcheck as lc  # noqa: E402
import lvmdisk as ld  # noqa: E402

spec = importlib.util.spec_from_file_location("make_designs", HERE / "make-designs.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)
FAILS = (ld.Unsupported, ld.Bad, struct.error, IndexError, KeyError, TypeError, ValueError, AttributeError, ZeroDivisionError)
LINE = re.compile(rb"([0-9a-f]{16}) [0-9a-f]{8} (\S+) *\n")
LIMIT = 64 << 20
ORDER = ("other data", "wrong size", "zeros", "nothing", "right data")


def base_disks(design, name, work):
    """The disks of a base: the design's steps before its host step, made once."""
    d = work / "bases" / name
    steps = [s for s in design["steps"] if s.get("where") != "host"]
    mark, want = d / "made.json", json.dumps([design["configuration"], steps], sort_keys=True)
    if not mark.is_file() or mark.read_text(encoding="utf-8") != want:
        if os.environ.get("CORPUS_NO_VM"):
            raise md.Fatal(f"base {name} is not made yet, and CORPUS_NO_VM forbids a VM")
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
        plain = {k: v for k, v in design.items() if k in ("configuration", "seed", "purpose")}
        (d / "base.json").write_text(json.dumps({**plain, "slug": f"probe-{name.replace('_', '-')}", "steps": [{k: v for k, v in s.items() if k != "case"} for s in steps]}),
                                     encoding="utf-8")
        r = subprocess.run([sys.executable, str(HERE / "try-design.py"), "--keep", "--work", str(d), str(d / "base.json")], capture_output=True, text=True)
        if not list(d.glob("*/*-img0.dd")) or "FAILED" in r.stdout:
            raise md.Fatal(f"base {name}: {(r.stdout + r.stderr)[-600:]}")
        mark.write_text(want, encoding="utf-8")
    return sorted(d.glob("*/*-img*.dd"), key=lambda p: int(p.stem.rpartition("img")[2]))


def blocks(dev):
    """[4096-byte blocks] up to LIMIT, and the error that ended the read. A block that can't be read is None."""
    out, bad = [], None
    for at in range(0, min(dev.size, LIMIT), 4096):
        try:
            out.append(dev.read(at, min(4096, dev.size - at)))
        except FAILS as e:
            bad = bad or f"{type(e).__name__} {e}"
            out.append(None)
    return out, bad


def read(disks, how, why=None):
    """{path: (size, [blocks]) or None} as the reader shows it."""
    opened = [ld.Disk(str(p)) for p in disks]
    try:
        stack = lc.Checked(opened) if how is None else wrong.Wrong(opened, how)
        out = {}
        if why is not None and stack.refused:
            why.update(stack.refused)
        for p, d in wrong.shown(stack, why).items():
            got, bad = blocks(d) if d else (None, None)
            out[p] = d and (d.size, got)
            if bad and why is not None:
                why[p] = bad
        return out
    except FAILS as e:
        if why is not None:
            why["the whole"] = f"{type(e).__name__} {e}"
        return {}
    finally:
        for d in opened:
            d.f.close()


def owner(b):
    """(identity, byte) of generated content of stream 2 in a block, `the byte 0x..`, or None."""
    m = LINE.search(b)
    if m:
        return m[2].decode("utf-8", "replace"), int(m[1], 16) - m.start()
    return ("the byte 0x%02x" % b[0], None) if b and len(set(b)) == 1 and b[0] else None


def told(got, sound, raw=False):
    """{path: ranges as a design's `content` has them, or None} of what the right reader shows other than on the sound base. A byte that no
    generator wrote ends in a Fatal: the design then needs `holds` lines by hand; raw: the driver itself shows metadata, which differs per build."""
    out = {}
    for p in sorted(set(got) | set(sound)):
        have = got.get(p)
        if have == sound.get(p) or p in got and have is None or have and None in have[1]:
            continue
        if have is None:
            out[p] = None
            continue
        ranges, size = [], have[0]
        for k, block in enumerate(have[1]):
            for o in range(0, len(block), 512):
                b = block[o:o + 512]
                who, at = owner(b) if any(b) else (None, None), k * 4096 + o
                if who is None and not raw:
                    raise md.Fatal(f"{p} at {at}: bytes that no generator wrote")
                new = {"kind": "undefined", "why": "blocks of metadata, which differ from build to build"} if who is None else {"kind": "zero"} if who == (None, None) else {"kind": "other", "what": who[0] + ", repeated", "byte": b[0]} if who[1] is None else {
                    "kind": "content", "identity": who[0], "at": who[1]}
                last = ranges[-1] if ranges else None
                if last and all(last.get(x) == new.get(x) for x in ("kind", "identity", "byte")) and (new["kind"] != "content" or last["at"] + last["length"] == new["at"]):
                    last["length"] += len(b)
                else:
                    ranges.append({"offset": at, "length": len(b), **new})
        assert sum(r["length"] for r in ranges) == size, p
        out[p] = ranges
    return out


def verdict(got, sound):
    """(word, what differs) of what a reader shows against the sound base."""
    other, size, weak, gone = [], [], [], []
    for p, want in sound.items():
        have = got.get(p)
        if want is None:
            if have:
                other.append(f"{p} is shown")
            continue
        if have is None:
            gone.append(p)
            continue
        if have[0] != want[0]:
            size.append(f"{p} has {have[0]} bytes for {want[0]}")
        for k, (a, b) in enumerate(zip(have[1], want[1])):
            if a is None:
                gone.append(p)
            elif a != b:
                who = owner(a)
                (other if who and any(a) else weak).append(f"{p} at {k * 4096}: {f'{who[0]} at {who[1]}' if who else 'zeros' if not any(a) else 'unknown bytes'}")
    for p in got:
        if p not in sound:
            other.append(f"{p} appears")
    if other:
        return "other data", other[0] + (f" and {len(other) - 1} more" if len(other) > 1 else "")
    if size:
        return "wrong size", size[0]
    if weak:
        return "zeros", weak[0] + (f" and {len(weak) - 1} more" if len(weak) > 1 else "")
    return ("nothing", " ".join(sorted(set(gone)))) if gone else ("right data", "")


def edited(design, name, work, tmp):
    """Copies of a base's disks under tmp with the break's edit."""
    disks = base_disks(design, name, work)
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    copies = [tmp / p.name for p in disks]
    for a, b in zip(disks, copies):
        subprocess.run(["cp", "--sparse=always", str(a), str(b)], check=True)
    step = design["steps"][-1]
    images = {"$IMG" + (str(n) if n else ""): str(p) for n, p in enumerate(copies)}
    argv = [images.get(a, a.replace("$SEED", design["seed"])) for a in step["argv"][1:]]
    r = subprocess.run([sys.executable, str(HERE / "lvmedit.py"), *argv], capture_output=True, text=True)
    if r.returncode:
        raise md.Fatal(f"the edit fails: {(r.stdout + r.stderr).strip()[-400:]}")
    return copies


def live():
    return {r["id"]: r for r in map(json.loads, (md.CAT / "invariants.jsonl").read_text(encoding="utf-8").splitlines()) if r["status"] != "retired"}


def title(r):
    return r["id"][8:] + (f"#{r['n']}" if r["n"] else "") + (f"~{r['trial']}" if r.get("trial") else "")


def wanted(names, base=None):
    """The breaks of these names (all: none given), of etc/breaks.txt or, with a base, of break-recipes.json."""
    recs = md.read_breaks() if not base else [
        {"id": r["id"], "n": r["n"], "base": base, "edits": r["edits"], "checksum": r.get("checksum", "recompute"), "lines": [], "shows": "-", "template": "none"}
        for r in json.loads((md.CAT / "break-recipes.json").read_text(encoding="utf-8"))]
    lost = set(names) - {title(r) for r in recs}
    if lost:
        raise SystemExit(f"no such break: {' '.join(sorted(lost))}")
    return [r for r in recs if not names or title(r) in names]


def probe(design, name, work, readers, seen, right, who):
    disks = base_disks(design, name, work)
    if name not in seen:
        seen[name] = {"right": read(disks, None)}
    base = seen[name]
    if not base["right"] or None in base["right"].values():
        raise md.Fatal(f"base {name}: the right reader does not read it")
    copies = edited(design, name, work, work / f"break-{os.getpid()}")
    out = []
    for how in [None, *readers]:
        if how is not None:
            if how not in base:
                base[how] = read(disks, how) == base["right"]
            if not base[how]:
                out.append((how, "REJECTED", "it reads the sound base wrong"))
                continue
        why = {}
        got = read(copies, how, why)
        word = verdict(got, base["right"] if how is None or not right else own)
        if word[0] == "nothing":
            word = ("nothing", f"{word[1]}: {why}"[:400])
        if how is None:
            own = got
            if PROOFS:
                contents(who, told(got, base["right"], bool(right)))
            if word[0] in ("other data", "wrong size", "zeros") and not right:
                word = ("REJECTED", f"{word[0]}: {word[1]}")
        out.append((how or "(the right one)", *word))
    shutil.rmtree(work / f"break-{os.getpid()}", ignore_errors=True)
    return out


PROOFS = None      # with --save: where the results go, a row per break


def keep(name, word):
    """The probe's word for a break: other data, wrong size, zeros, nothing (without a word), error (the reader fails, too), too strict (it fails, and the driver reads), right data."""
    rows = dict(x.split("\t") for x in PROOFS.read_text(encoding="utf-8").splitlines()[1:]) if PROOFS.is_file() else {}
    rows[name] = word
    new = PROOFS.with_suffix(".new")
    new.write_text("break\twithout the check\n" + "".join(f"{k}\t{v}\n" for k, v in sorted(rows.items())), encoding="utf-8", newline="\n")
    os.replace(new, PROOFS)


def contents(name, holds):
    """right-content.json: {break: {path: ranges or null}}, from which a design without `holds` or `gone` lines has its content."""
    p = md.RIGHT
    all_ = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    all_.pop(name, None)
    if holds:
        all_[name] = holds
    new = p.with_suffix(".new")
    new.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(all_.items())) + "\n}\n", encoding="utf-8", newline="\n")
    os.replace(new, p)


def main():
    global PROOFS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--recipes", metavar="BASE")
    ap.add_argument("--all-readers", action="store_true")
    ap.add_argument("--save", action="store_true", help="put the results into etc/proofs.tsv, from which break-forms.tsv has its proofs")
    ap.add_argument("--work", type=Path, default=Path("/root/probe-lvm"))
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    if a.save:
        PROOFS = md.BREAKS.with_name("proofs.tsv")
    inv, recs = live(), wanted(a.names, a.recipes)
    good, seen = True, {}
    every = [h for h in wrong.READERS if h != "no-wrap"]
    for rec in recs:
        named = [h for h in rec.get("wrong") or [] if h != "harmless"]
        try:
            full = lambda h: f"{h}:{rec['id'][8:]}" if h in wrong.RULED else h  # noqa: B023,E731
            named = [full(h) for h in named]
            rows = probe(md.broken(rec, inv), rec["base"], a.work, [full(h) for h in every] if a.all_readers or not named else named, seen, rec.get("right"), title(rec))
        except (md.Fatal, subprocess.CalledProcessError, OSError) as e:
            print(f"{title(rec)}\tFAILED\t{str(e)[-500:]}", flush=True)
            good = False
            continue
        judged = [] if rows[0][1] == "REJECTED" else [x for x in rows[1:] if x[1] != "REJECTED" and (not named or x[0] in named)]
        best = min(judged, key=lambda x: ORDER.index(x[1])) if judged else ("-", "no reader", "")
        print(f"{title(rec)}\t{rec.get('template', '-')}\t{best[1]}\t{best[0].partition(':')[0]}\t{best[2] or rows[0][2]}", flush=True)
        PROOFS and keep(title(rec), "right data" if rec.get("wrong") == ["harmless"] else "too strict" if best[1] == "nothing" and rec.get("right") else "judged" if not named and best[1] in ("nothing", "right data") else "error" if best[1] == "nothing" and best[2].partition(": {")[2] not in ("", "}") else best[1])
        good &= (best[1] in ("other data", "wrong size") or rec.get("template") in ("gate", "none")) and not any(x[1] == "REJECTED" and x[0] in named for x in rows)
        for x in rows:
            if a.v or x[1] == "REJECTED" and x[0] in named:
                print(f"    {x[0]}: {x[1]}{': ' if x[2] else ''}{x[2]}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
