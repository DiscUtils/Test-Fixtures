"""proofs.py [--right | --held [--accept]] [--only REGEX] [--write] [--jobs N] [--time S]: whether each case of catalog/ext4 catches the mistake that it is about.

A careless reader is ext4read.py with one piece of its text replaced (mistakes.py says which). It reads the stored image; what it returns otherwise than
the right reader is put onto the right answer of the manifest, and expect.judge() has to find fault with that. So an answer that the right reader does not
know (the free blocks after a replay) counts neither for nor against a mistake.

    --right   the right reader alone against the right answers: what it says otherwise of a case. Start here after a change of ext4read.py
    --held    whether the bytes that `right`, `lenient` and `also` name, and the listing has not, are still on the disk: one of the disk's readers, strict or
              careless, has to return each. Writes the image's hash into catalog/ext4/answers-of.tsv (lint-fixture.py, expect-stale) where they do, and
              prints the others. --accept writes those too, with the paths in the column `differs`: after a look at each
    --write   catalog/ext4/proof-kinds.tsv: image, case, mistake, kind, shows

The kinds: other data; refuses (nothing but errors where the right answer has data); does not end; nothing differs; and those that mistakes.py gives by
hand with a reason. In WSL, as a user that may read the raw images: EXT4_RAW names the folder with them, <image name>.raw, or .vhdx for what no raw file
can hold. Both kinds come from the store's containers (qemu-img convert -O raw)."""
import argparse
import collections
import json
import os
import re
import signal
import sys
import types
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(ROOT / "tools/corpus/common"), str(ROOT / "tools/corpus/phase2")]
import expect  # noqa: E402
import fixturelib  # noqa: E402
import mistakes  # noqa: E402

RAW = Path(os.environ.get("EXT4_RAW", "raw"))
SOURCE = (HERE / "ext4read.py").read_text(encoding="utf-8")
SIDE = ROOT / "images/ext4"


class Container:
    """A VHDX read in place: a volume can be larger than a file can be."""
    def __init__(self, path):
        self.f = open(path, "rb")
        guid = lambda name: fixturelib._guid(getattr(fixturelib, name))  # noqa: E731
        _, bat, item = fixturelib.vhdx_metadata(self.raw)
        number = lambda name, n: int.from_bytes(item[guid(name)][:n], "little")  # noqa: E731
        self.block, self.size = number("VHDX_FILE_PARAMETERS", 4), number("VHDX_DISK_SIZE", 8)
        self.ratio, self.bat = (number("VHDX_LOGICAL_SECTOR", 4) << 23) // self.block, bat

    def raw(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def at(self, off, n):
        out = b""
        while n:
            k, skip = divmod(off, self.block)
            part = min(n, self.block - skip)
            e = int.from_bytes(self.raw(self.bat + 8 * (k + k // self.ratio), 8), "little")
            out += self.raw((e >> 20 << 20) + skip, part) if e & 7 == 6 else bytes(part)
            off, n = off + part, n - part
        return out


def module(pairs=(), lax=()):
    """ext4read.py with each (old, new) of `pairs` replaced; every old text has to be there exactly once. Those of `lax` where they still fit."""
    text = SOURCE
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"a mistake's text is in ext4read.py {text.count(old)} times, not once: {old}")
        text = text.replace(old, new)
    for old, new in lax:
        text = text.replace(old, new) if text.count(old) == 1 else text
    m = types.ModuleType("ext4read")
    exec(compile(text, "ext4read.py", "exec"), m.__dict__)
    disk = m.Disk
    m.Disk = lambda path: Container(path) if str(path).endswith(".vhdx") else disk(path)
    return m


class Late(Exception):
    pass


def late(*_):
    raise Late


def image(name):
    stem = name.rsplit(".vhdx", 1)[0]
    return next((str(p) for p in (RAW / f"{stem}.raw", RAW / f"{stem}.vhdx") if p.exists()), None)


def flat(x):
    """The changes of an answer, those of several answers in one list."""
    return [z for y in x or () for z in (y if isinstance(y, list) else [y])]


class Fixture:
    def __init__(self, slug):
        read = lambda end: (SIDE / f"{slug}{end}").read_text(encoding="utf-8")  # noqa: E731
        self.slug, self.manifest = slug, json.loads(read(".manifest.json"))
        self.view, self.block = [json.loads(x) for x in read(".view.jsonl").splitlines()], self.manifest["expect"]
        self.images = [image(i["file"]) for i in self.manifest["images"]]
        keys = SIDE / f"{slug}.keys.json"
        self.keys = {bytes.fromhex(k.get("descriptor") or k["identifier"]): bytes.fromhex(k["raw"]) for k in json.loads(keys.read_text(encoding="utf-8"))["keys"]} \
            if keys.exists() else {}
        self.replay = "noload" not in self.manifest["views"][0].get("mount", [])
        self.answer = expect.answer(self.block, self.view)
        self.holes = {x["path"]: x["content"].get("holes") for x in (self.answer or self.view)[1:] if x.get("content")}
        for x in (y for e in [{"right": self.block.get("right")}, *self.block["cases"]] for k in ("right", "lenient", "also") for y in flat(e.get(k))):
            held = (x.get("line") or {}).get("content") or x.get("field") == "content" and x.get("value")      # what the listing could not read
            if held and not self.holes.get(x["path"]):
                self.holes[x["path"]] = held.get("holes")
        self.right = {}

    def run(self, m, targets):
        """(lines or None, why it refused; "" when it did not)"""
        try:
            lines = m.Volume(self.images[0], self.images[1] if len(self.images) > 1 else None, self.replay, self.keys).lines(targets, self.holes)
            return lines, ""
        except m.Refused as e:
            return None, str(e)
        except RecursionError as e:
            return None, f"does not end: {e}"
        except (Late, MemoryError):
            return None, "does not end"
        except (IndexError, KeyError, TypeError, ValueError, AttributeError, OverflowError, OSError, m.struct.error, m.Bad) as e:
            return None, f"crash: {type(e).__name__} {e}"

    def right_reader(self, targets):
        key = tuple(targets or ())
        if key not in self.right:
            self.right[key] = self.run(RIGHT, targets)
        return self.right[key]


def keyed(lines):
    seen, out = collections.Counter(), {}
    for x in lines[1:]:
        out[x["path"], seen[x["path"]]] = x
        seen[x["path"]] += 1
    return out


def put(new, old, m, r):
    """The line `new` of the answer with what the careless reader (m) says otherwise than the right one (r)."""
    changed = [k for k in {**r, **m} if m.get(k) != r.get(k)]
    if "errors" in changed:
        new["errors"] = {k: "EIO" for k in m["errors"]} if m.get("errors") else None
        if "lstat" in (m.get("errors") or {}):
            return {"path": new["path"], "errors": new["errors"]}
    for k in changed:
        if k == "content" and m.get(k):
            new[k] = {"sha256": m[k]["sha256"], "holes": (old.get(k) or {}).get("holes", [])}
        elif k == "content":
            new.pop(k, None)
        elif k != "errors":
            new[k] = m.get(k)
    return new


def laid_over(answer, right, wrong):
    """(the answer of a reader that is right but for the mistake, whether all that differs is an error)"""
    a, r, w, out, only = keyed(answer), keyed(right), keyed(wrong), [], True
    broken = [p for (p, n), x in w.items() if x.get("errors") and x["errors"] != (r.get((p, n)) or {}).get("errors")]
    opened = [p.rstrip("/") + "/" for (p, n), x in w.items() if (r.get((p, n)) or {}).get("errors") and not x.get("errors")]
    for key, x in a.items():
        if key in r and key not in w:
            only &= any(key[0].startswith(p.rstrip("/") + "/") for p in broken)
        elif key in w and key in r and w[key] != r[key]:
            new = put(dict(x), x, w[key], r[key])
            only &= bool(new.get("errors")) and not (r[key].get("errors") or {}).keys() - (w[key].get("errors") or {}).keys() \
                and all(w[key].get(k) in (None, r[key].get(k)) for k in w[key] if k != "errors")
            out.append(new)
        elif key in w and key not in r and not x.get("errors"):
            out.append(x)
        elif key not in r and key not in w and any(key[0].startswith(p) for p in opened):
            only = False                                               # it lists the folder that fails, without this name
        elif key in w and key not in r:
            only = False
            out.append(w[key])
        else:
            out.append(x)
    for key, x in w.items():
        if key not in r and key not in a:
            only = False
            out.append({**x, "errors": {k: "EIO" for k in x["errors"]} if x.get("errors") else None})
    only &= not any((x.get("errors") or {}).get("lstat") == "ENOENT" and not (r.get(k) or {}).get("errors") for k, x in w.items())   # "not there" is no refusal
    first = dict(answer[0])
    if wrong[0] != right[0]:
        only = False
        first["volume"] = {**first["volume"], **{k: v for k, v in wrong[0]["volume"].items() if v != right[0]["volume"].get(k)}}
    return [first, *out], only


def of_mistake(f, entry, name, targets):
    """(kind, what shows) of one careless reader and one case. One that gives nothing but errors is tried again without what a careless reader need not
    do: checksums, tests of places, the journal of a volume that is read as it is."""
    kind, shows = held_against(f, entry, get(name, ()), targets)
    if kind in ("refuses", "nothing differs"):
        lax = [*mistakes.LAX, *([] if f.replay or re.search("JOURNAL|FASTCOMMIT", entry["id"]) else [mistakes.NO_JOURNAL])]
        other = held_against(f, entry, get(name, lax), targets)
        if other[0] == "other data":
            return other
    return kind, shows


def get(name, lax):
    key = name, len(lax)
    if key not in MODULES:
        MODULES[key] = module(mistakes.MISTAKES[name], lax)
    return MODULES[key]


def held_against(f, entry, m, targets):
    right, why = f.right_reader(targets)
    signal.alarm(TIME)
    try:
        wrong, said = f.run(m, targets)
    except Late:
        wrong, said = None, "does not end"
    finally:
        signal.alarm(0)
    if said.startswith("does not end"):
        return "does not end", said
    if wrong == right:
        return "nothing differs", "the same listing"
    answer = f.answer
    if "lenient" in entry and right is not None and entry["result"] != "reads-as-valid" and not any(x.get("errors") for x in right[1:]
                                                                                                  if not targets or any(expect.covers(t, x["path"]) for t in targets)):
        answer = expect.answer(f.block, f.view, lenient=True)         # there the right reader is a lenient one
    if wrong is None:
        got, only = None, True
    elif right is None:
        if answer is not None:
            return "none", "the right reader does not open the volume: " + why
        got, only = [{"volume": {k: v for k, v in wrong[0]["volume"].items() if k in ("label", "uuid")}}, *wrong[1:]], False
    elif answer is None:
        return "none", "the right reader opens a volume that has to be refused"
    else:
        got, only = laid_over(answer, right, wrong)
    judged = sorted(expect.judge(f.block, f.view, got), key=lambda x: x[1].startswith("volume: ext4:statfs"))
    faults = [t for i, t in judged if targets or i in (None, entry["id"])]
    if not faults:
        return "nothing differs", "a right answer too" if not judged else f"only at {judged[0][0]}: {judged[0][1][:150]}"
    return "refuses" if only else "other data", re.sub(r"\s+", " ", (said + "; " if said else "") + faults[0])[:200]


def named(x, path=None):
    """(path, hash) of all bytes that an answer names."""
    if isinstance(x, dict):
        path = x.get("path", path)
        if path and isinstance(x.get("sha256"), str):
            yield path, x["sha256"]
    for v in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
        yield from named(v, path)


def unread(f):
    """The paths of the answers whose bytes no reader returns from this image."""
    cases, held = f.block["cases"], set(named(f.view))
    left = {x for e in [{"right": f.block.get("right")}, *cases] for k in ("right", "lenient", "also") for x in named(e.get(k))} - held
    own = [n for e in cases for n in mistakes.CASES.get(e["id"].removeprefix("EXT4-"), [])]
    for make in (lambda: RIGHT, lambda: module((), mistakes.LAX), lambda: module((), [*mistakes.LAX, mistakes.NO_JOURNAL]),
                 *(lambda n=n, lax=lax: get(n, lax) for n in own for lax in ((), mistakes.LAX))):
        if not left:
            break
        signal.alarm(TIME)
        try:
            left -= set(named(f.run(make(), None)[0]))
        except Late:
            pass
        finally:
            signal.alarm(0)
    return sorted({p for p, _ in left})


def write_held(rows, accept):
    """Takes the disks of `rows` into answers-of.tsv; those with bytes that nobody returns, and that are not known, only with `accept`."""
    file = ROOT / "catalog/ext4/answers-of.tsv"
    table = {x.split("\t")[0]: x.split("\t") for x in file.read_text(encoding="utf-8").splitlines()[1:]} if file.is_file() else {}
    for slug, _, _, kind, paths in rows:
        known = table.get(slug, ["", "", ""])[2]
        if kind == "held" or accept or paths == known:
            table[slug] = [slug, expect.images_of(json.loads((SIDE / f"{slug}.manifest.json").read_text(encoding="utf-8"))), paths]
    there = [v for k, v in sorted(table.items()) if (SIDE / f"{k}.manifest.json").is_file()]
    file.write_text("image\tsha256\tdiffers\n" + "".join("\t".join(x) + "\n" for x in there), encoding="utf-8", newline="\n")


def one(job):
    slug, only = job
    f, out = Fixture(slug), []
    if None in f.images:
        return [(slug, "-", "-", "none", "no raw image")]
    if HELD:
        left = unread(f)
        return [(slug, "-", "-", "nobody returns" if left else "held", "; ".join(left))]
    if RIGHT_ALONE:
        signal.alarm(TIME)
        lines, why = f.run(RIGHT, None)
        signal.alarm(0)
        return [(slug, i or "-", "right", "differs", t[:300] + (f" ({why})" if why else "")) for i, t in expect.judge(f.block, f.view, lines)] if not why.startswith("does") else [(slug, "-", "right", why, "")]
    for e in f.block["cases"]:
        short = e["id"].removeprefix("EXT4-")
        if e["id"] not in only:
            continue
        for name in mistakes.CASES.get(short, []):
            kind, shows = of_mistake(f, e, name, e.get("paths"))
            out.append((slug, e["id"], name, kind, shows))
        if short in mistakes.BY_HAND:
            out.append((slug, e["id"], "-", *mistakes.BY_HAND[short]))
        elif short not in mistakes.CASES:
            out.append((slug, e["id"], "-", "none", "no mistake is written"))
    return out


RIGHT, MODULES, TIME, RIGHT_ALONE, HELD = module(), {}, 60, False, False


def main():
    global TIME, RIGHT_ALONE, HELD
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--right", action="store_true")
    ap.add_argument("--held", action="store_true")
    ap.add_argument("--accept", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--time", type=int, default=60)
    a = ap.parse_args()
    TIME, RIGHT_ALONE, HELD = a.time, a.right, a.held
    signal.signal(signal.SIGALRM, late)
    for name, pairs in mistakes.MISTAKES.items():
        module(pairs)
    slugs = sorted(p.name.removesuffix(".manifest.json") for p in SIDE.glob("*.manifest.json"))
    jobs = [(s, ()) for s in slugs if re.search(a.only, s)]
    if a.held:
        named_bytes = lambda b: b.get("right") or any(k in e for e in b["cases"] for k in ("lenient", "also"))  # noqa: E731
        jobs = [j for j in jobs if named_bytes(json.loads((SIDE / f"{j[0]}.manifest.json").read_text(encoding="utf-8"))["expect"])]
    elif not a.right:
        ids = {s: [e["id"] for e in json.loads((SIDE / f"{s}.manifest.json").read_text(encoding="utf-8"))["expect"]["cases"]] for s in slugs}
        ids = {s: [i for i in v if re.search(a.only, f"{s} {i.removeprefix('EXT4-')}")] for s, v in ids.items()}
        jobs = [(s, v[n:n + 4]) for s, v in ids.items() for n in range(0, len(v), 4)]
    rows = []
    with ProcessPoolExecutor(a.jobs) as pool:
        for done in as_completed([pool.submit(one, j) for j in jobs]):
            got = done.result()
            rows += got
            if a.held:
                print(*("\t".join(r) for r in got if r[3] != "held"), sep="\n", end="\n" if got[0][3] != "held" else "")
            elif not a.write:
                for r in got:
                    print("\t".join(r), flush=True)
    if a.held:
        write_held([r for r in rows if r[3] != "none"], a.accept)
    elif a.write:
        order = lambda r: r[:2]  # noqa: E731
        best = {}
        for r in rows:                                                 # a proof makes the other mistakes of the case needless
            best.setdefault(r[:2], []).append(r)
        shared = collections.Counter(n for names in mistakes.CASES.values() for n in names)
        rows = [min([r for r in rs if r[3] == "other data"] or [r for r in rs if r[3] != "nothing differs"] or rs, key=lambda r: shared[r[2]])
                for rs in best.values()]                               # the mistake that is most the case's own
        with open(ROOT / "catalog/ext4/proof-kinds.tsv", "w", encoding="utf-8", newline="\n") as out:
            out.write("image\tcase\tmistake\tkind\tshows\n" + "".join("\t".join(re.sub(r"[\x00-\x1f\x7f]", lambda m: f"\\x{ord(m[0]):02x}", x) for x in r) + "\n" for r in sorted(rows, key=order)))
    print(dict(collections.Counter(r[3] for r in rows)))


if __name__ == "__main__":
    main()
