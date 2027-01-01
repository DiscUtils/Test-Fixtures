#!/usr/bin/env python3
"""Whether each case's named mistake fails every right answer, on the stored disk as it is: catalog/udf/proof-kinds.tsv, which expect.py reads.

    proofs.py [SLUG...] [--write] [--jobs N] [--right | --all] [--try CASE=READER[,READER]...]      in WSL as root, from the repository root

The named readers are those of case-shows.tsv and break-shows.tsv (wrongreaders.py and breakreaders.py have them). What one lists is held against
the answers of the manifest: the strict one (the listing with `right`), the lenient one (with `lenient`) and `may_refuse`, at the case's paths. A
difference that the reader without a mistake shows as well does not count. Kinds (expect.py of_kind):
  other data, too strict   it fails all right answers: it shows something else, or fails what every answer reads
  does not end             it goes round for ever
  choice                   one of the right answers is what it gives
  not visible              it differs from the right reader in what no listing has (streams, attributes, descriptors)
  nothing differs          no difference at the case's paths
  none                     no reader is named; `shows` can say why
--write puts the lines of the disks that were read into the table; the others' lines stay. It also holds the reader without a mistake against the
right answers, and writes the image's hash into answers-of.tsv when they agree (held). Run expect.py afterwards."""
import argparse
import datetime
import json
import os
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(ROOT / "tools" / "corpus" / "common")]
import expect  # noqa: E402
import fixturelib as fl  # noqa: E402
import wrongreaders as w  # noqa: E402
import importlib.util  # noqa: E402

READERS = w.readers()          # before the classes below, which are no readers of their own

spec = importlib.util.spec_from_file_location("against_linux", HERE / "against-linux.py")
al = importlib.util.module_from_spec(spec)
spec.loader.exec_module(al)
CAT, IMG, TABLE = ROOT / "catalog" / "udf", ROOT / "images" / "udf", ROOT / "catalog" / "udf" / "proof-kinds.tsv"
WORK = Path(os.environ.get("CORPUS_WORK_ROOT", "/root/udf-proofs"))



class Listing(al.Sha):
    """The reader that lists an object as the view does. A mistake about a time, an owner or a mode overrides one of these methods."""
    def kind(self, e, at):
        self.__dict__.setdefault("met", {})[e["icb"]] = e
        return super().kind(e, at)

    def stored(self, e):
        n, sha = super().stored(e)
        if self.is_data(1) and n <= al.BIG and e["form"] != 3:                    # a reader that takes an unrecorded extent for data
            sha = al.Sha.stored(self, {**e, "extents": [(0 if self.is_data(t) else t, *x) for t, *x in e["extents"]]})[1]
        pieces = w.Right.stored(self, e)[1]
        self.__dict__.setdefault("met_data", {})[e["icb"]] = pieces if isinstance(pieces, tuple) else ((0, pieces),) if any(e["inline"][:n]) else ()
        return n, sha

    def stamp(self, raw):
        return when(raw)

    def owned(self, uid, gid):
        return {"uid": uid, "gid": gid}

    def mode(self, permissions, flags):
        """Read, write and execute of others, group and owner stand in groups of 5 bits (ECMA-167 4/14.9.5); set-id and sticky are flags of the ICB"""
        rwx = sum((permissions >> 5 * k & 7) << 3 * k for k in range(3))
        return rwx | (flags & 0x40) << 5 | (flags & 0x80) << 3 | (flags & 0x100) << 1

    def meta(self, e):
        g = lambda f: w.get(e["data"], e["name"], f)  # noqa: E731
        kind = {4: 0o40000, 12: 0o120000, 6: 0o60000, 7: 0o20000, 9: 0o10000, 10: 0o140000}.get(g("icb.file_type"), 0o100000)
        out = {"mtime": self.stamp(g("mtime")), "atime": self.stamp(g("atime")), "ctime": self.stamp(g("ctime")), "owner": self.owned(g("uid"), g("gid")),
               "mode": self.mode(g("permissions"), g("icb.flags")) | kind}
        return {**out, "btime": self.stamp(g("btime"))} if e["name"] == "efe" else out

    def uuid(self):
        text = w.tu.dstring(w.get(self.records["pvd"]["data"], "pvd", "volume_set_ident"))[0] if "pvd" in self.records else None
        if re.fullmatch("[0-9a-fA-F]{16}.*", text or "", re.S):
            return text[:16].lower()
        return text[:8].lower() + text[8:12].encode().hex() if re.fullmatch("[0-9a-fA-F]{8}....*", text or "", re.S) else None       # libblkid

    def tree(self):
        out = super().tree()
        for x in out.values():
            e = isinstance(x, dict) and self.__dict__.get("met", {}).get(x.get("entry"))
            if e:
                x["meta"] = self.meta(e)
                x["pieces"] = self.__dict__.get("met_data", {}).get(x["entry"], ())
        if isinstance(out.get(""), dict):
            out[""]["uuid"] = self.uuid()
        return out


def table(name):
    rows = [x.split("\t") for x in (CAT / name).read_text(encoding="utf-8").splitlines()]
    return [dict(zip(rows[0], r)) for r in rows[1:]]


def mistakes():
    """{case: [reader]}"""
    out = {}
    for name, key in (("case-shows.tsv", "case"), ("break-shows.tsv", "break")):
        for r in table(name):
            if r.get("reader"):
                out.setdefault(r[key], []).extend(x for x in r["reader"].split(",") if x not in out.get(r[key], []))
    return out


def listing(tree):
    """{path: {field: value}} of a reader's tree; `volume` for the volume"""
    v = tree[""]
    use = [x[18:146] for x in v["vat"] if isinstance(x, bytes)]               # the attribute of an older table names the volume in place of the descriptor
    name = (w.tu.dstring(use[0]) if use else v["name"])[0]
    out = {"volume": {"label": name or None, "free": v["free"], "uuid": v.get("uuid"), "name": name}}
    for p, x in tree.items():
        if not p:
            continue
        hidden, p = "(hidden)" in p, p.replace(" (hidden)", "")
        if x == "fails":
            out[p] = {"fails": True, "optional": hidden}
            continue
        t = {"block": "blockdev", "char": "chardev"}.get(k := al.KIND.get(x["kind"], "file"), k)
        o = {"fails": False, "optional": hidden, "type": t, "nlink": x["links"], **x.get("meta", {})}
        if t in ("file", "symlink"):
            o["size"] = x["size"]
        if t == "file":
            o["sha256"], o["pieces"] = x["data"], x.get("pieces", ())
        if x.get("device"):
            o["udf:rdev"] = list(struct.unpack("<II", x["device"]))
        if t == "symlink":
            o["target"] = (x.get("target") or b"").decode("utf-8", "surrogateescape")
        if x.get("created"):
            o["btime"] = when(x["created"])
        out[p] = o
    return out


def when(raw, n=None):
    """The time as the listing writes it; one without a zone (-2047) has no `Z`"""
    n, s = w.tu.stamp_ns(raw) if n is None else n, w.tu.stamp(raw)
    try:
        return (datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=n // 10**9)).isoformat() + f".{n % 10**9:09d}" + ("" if s["type"] == 1 and s["tz"] == -2047 else "Z")
    except OverflowError:
        return f"{n // 10**9} s"


def answers(m, lines):
    """[(name, None for a refusal or {path: {field: value}})] of the disk for one case, and what is not compared"""
    first = lines[0]
    base = {x["path"]: {**x, "fails": bool(x.get("errors")), "sha256": (x.get("content") or {}).get("sha256"), "mode": int(x.get("mode_octal") or "0", 8) or None} for x in lines[1:]}
    base["volume"] = {k: first["volume"].get(k) or None for k in ("label", "uuid")}
    if (first["volume"].get("space") or {}).get("free") is not None:
        base["volume"]["free"] = first["volume"]["space"]["free"] // (first["volume"].get("udf:statfs_frsize") or 2048)
    return base


def put(base, rows):
    """The listing with the rows of `right` or `lenient` in it"""
    out = {p: dict(o) for p, o in base.items()}
    for r in rows:
        p = r.get("path", "volume")
        if "line" in r:
            x = r["line"]
            out[p] = {**x, "fails": bool(x.get("errors")), "sha256": (x.get("content") or {}).get("sha256")}
        elif "field" in r:
            o, f, v = out.setdefault(p, {}), r["field"], r["value"]
            if f == "errors":
                o["fails"] = bool(v)
            elif f == "content":
                o["sha256"] = (v or {}).get("sha256")
            else:
                o[f] = v if v != "" or f != "label" else None
        elif r.get("absent"):
            out.pop(p, None)
        elif r.get("optional"):
            out.setdefault(p, {})["optional"] = True
    return out


def below(p, tops):
    return any(p != t and p.startswith(t.rstrip("/") + "/") for t in tops)


def left_out(block):
    """{(path, field), (None, type, field)} that nothing compares: of one object, or of every object of a type"""
    return {(None, x["type"], x["field"]) if "type" in x else (x.get("path", "volume"), x.get("field")) for x in block.get("not_compared", []) if isinstance(x, dict) and "below" not in x}


FIELDS = ("type", "size", "nlink", "sha256", "target", "mtime", "atime", "ctime", "btime", "mode", "owner", "udf:rdev", "label", "uuid", "free")


def against(got, want, skip):
    """{(path, field): (right, got)}; an object that only one side has is the field `there`"""
    if want is None or got is None:
        return {} if want is got else {("volume", "opens"): (want is not None, got is not None)}
    out = {}
    failed = [p for x in (got, want) for p, o in x.items() if o.get("fails") and p != "volume"]
    for p in sorted({*got, *want}):
        if below(p, failed) or (p, None) in skip:
            continue
        a, b = want.get(p), got.get(p)
        if a is None or b is None:
            if not (a or b).get("optional") and p != "volume":
                out[p, "there"] = (a is not None, b is not None)
            continue
        if bool(a.get("fails")) != bool(b.get("fails")):
            if (p, "errors") not in skip:
                out[p, "fails"] = (bool(a.get("fails")), bool(b.get("fails")))
            continue
        if a.get("fails"):
            continue
        for f in FIELDS:
            if f in a and f in b and a[f] != b[f] and not {(p, g := "content" if f == "sha256" else f), (None, a.get("type"), g)} & skip and not (a[f] is None and p != "volume") and (b[f] is not None or p == "volume"):
                out[p, f] = (a[f], b[f])
    return out


def at_case(d, entry):
    """The differences at the case's own paths, or all of them for a case about the volume"""
    paths = entry.get("paths")
    if not paths or "/" in paths:
        return d
    if any(k == (p, "there") and v[0] for k, v in d.items() for p in paths):      # it may be there under another name
        paths = [*paths, *(k[0] for k, v in d.items() if k[1] == "there" and not v[0] and any(k[0].rpartition("/")[0] == p.rpartition("/")[0] for p in paths))]
    near = lambda p: any(p == q or p.startswith(q + "/") or q.startswith(p.rstrip("/") + "/") for q in paths)  # noqa: E731
    return {k: v for k, v in d.items() if near(k[0]) and not (k[1] == "nlink" and k[0] not in paths and below(paths[0], [k[0]])) or k[0] == "volume"}


def read(raw, cls):
    try:
        t = w.look(str(raw), type("X", (cls, Listing), {}) if cls is not w.Right else Listing)
    except w.Never as x:
        t = {"": str(x)}
    except (RecursionError, MemoryError, OverflowError, struct.error, IndexError, KeyError, TypeError, ValueError, ZeroDivisionError) as x:
        t = {"": f"crashes: {type(x).__name__}"}
    if isinstance(t.get(""), str):
        return "never", t
    return (listing(t) if t else None), t


def short(v):
    v = str(v)
    return v if len(v) < 90 else v[:86] + " ..."


def said(d):
    (p, f), (a, b) = next(iter(sorted(d.items(), key=lambda x: (x[0][1] == "nlink", x[0][1] != "sha256", x[0]))))
    text = {"opens": "no volume" if a else "opens the volume, which every answer refuses", "there": f"{'no' if a else 'shows'} {p}", "fails": f"{p}: " + ("reads, where it has to fail" if a else "fails"),
            "sha256": f"{p}: other data"}.get(f, f"{p}: {f} {short(b)} for {short(a)}")
    return text.encode("unicode_escape", "backslashreplace").decode() if any(0xD800 <= ord(c) < 0xE000 or ord(c) < 32 for c in text) else text


def judge(entry, m, base, right, wrong, trees):
    """(kind, shows)"""
    got = wrong
    if got == "never":
        return "does not end", trees[1][""]
    block = m["expect"]
    plain = None if right == "never" else right
    fixed = put(base, block.get("right", [])) if len(base) > 1 or block.get("right") else base
    for p, o in (got or {}).items():                           # too large for a hash: the blocks that are not zero, against those of the reader without a mistake
        if p in (plain or {}) and o.get("sha256") is None and o.get("type") == "file":
            o["sha256"] = fixed.get(p, {}).get("sha256") if o.get("pieces") == plain[p].get("pieces") and o["size"] == plain[p].get("size") else "other"
    named = [("strict", None if entry["result"] == "refuses" else fixed)]
    if "lenient" in entry:
        named.append(("lenient", put(fixed, entry["lenient"])))
    if "may_refuse" in entry:
        named.append(("refusal", None))
    skip = left_out(block)
    found, last = {}, None
    mine = {k: v for k, v in against(plain, next((x for _, x in named if x), None), skip).items() if k[1] not in ("fails", "there", "opens", "type", "size", "sha256", "target", "label", "uuid")}
    for name, want in named:
        d = {k: v for k, v in at_case(against(got, want, skip), entry).items() if mine.get(k) != v}
        if want is None and got is None:
            d = {}
        if not d:
            if len(named) > 1 or entry["result"] != "reads-as-valid":
                return "choice", f"gives the {name} answer"
            if w.seen({k: v for k, v in trees[0].items()}) != w.seen({k: v for k, v in trees[1].items()}):
                return "not visible", hidden(trees)
            return "nothing differs", "reads the same" + (" at the case's paths" if against(got, want, skip) != mine else "")
        found[name], last = d, want or last
    d = found.get("lenient") or found["strict"]
    fails = got is None or all(f == "fails" and b or f == "there" and not b for (p, f), (a, b) in d.items()) and any(f == "fails" for _, f in d)
    return "too strict" if fails else "silent" if silent(d, got, right, last or {}) else "other data", said(d)


def silent(d, got, right, want):
    """Whether all that is wrong is less than there is, without an error: an object left out, or zeros or nothing in place of data"""
    right = right if isinstance(right, dict) else {}
    zeros = {p for p in got if got[p].get("type") == "file" and got[p].get("size") and len(got[p].get("pieces", ())) < -(-got[p]["size"] // 2048)}
    beside = ("nlink", "label", "uuid", "free")
    if all(f in beside for _, f in d):
        return False
    more = {p for p in got if p not in want}
    for (p, f), (a, b) in d.items():
        if f == "there" and a and not b:                       # left out, unless something stands in its folder under another name
            up = next(q for k in range(p.count("/")) if (q := p.rsplit("/", k + 1)[0] or "/") in got) if "/" in got else None
            if up and any((q.rpartition("/")[0] or "/") == up for q in more):
                return False
            continue
        if f in beside or f == "opens" and len(got) < 3:
            continue
        if f == "there" or f == "fails":                       # shown where nothing should be, or read where it fails
            if f == "fails" and not b and (p in zeros or not got[p].get("size") and got[p].get("type") != "symlink" or got[p].get("target") == ""):
                continue
            return False
        x, y = right.get(p, {}).get("pieces", ()), got[p].get("pieces", ())
        if f == "sha256" and set(y) < set(x) or f == "size" and b < a and (p, "sha256") in d or f == "target" and not b:
            continue
        return False
    return True


def hidden(trees):
    a, b = (w.seen(t) for t in trees)
    p = next(p for p in sorted({*a, *b}) if a.get(p) != b.get(p))
    x, y = a.get(p), b.get(p)
    k = next((k for k in x if x[k] != y.get(k)), "") if isinstance(x, dict) and isinstance(y, dict) else ""
    return f"{p or 'volume'}: {k} differs, which no listing has"


def one(job):
    slug, wanted, extra = job
    m = json.loads((IMG / f"{slug}.manifest.json").read_text(encoding="utf-8"))
    lines = [json.loads(x) for x in (IMG / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()]
    WORK.mkdir(parents=True, exist_ok=True)
    raw, out = WORK / f"{slug}.raw", []
    try:
        fl.unpack_image(str(fl.image_dir("udf") / m["images"][0]["file"]), str(raw))
        base, (right, tree) = answers(m, lines), read(raw, w.Right)
        every, seen = READERS, {}
        for e in m["expect"]["cases"]:
            for r in list(every) if extra == "all" else wanted.get(e["id"]) or ["-"]:
                if r == "-":
                    out.append((slug, e["id"], "-", "none", ""))
                    continue
                if r not in seen:
                    seen[r] = read(raw, every[r])
                k, s = judge(e, m, base, right, seen[r][0], (tree, seen[r][1]))
                out.append((slug, e["id"], r, k, s))
        want = put(base, m["expect"].get("right", [])) if m["expect"]["open"] == "ok" else None
        skip = left_out(m["expect"])
        out += [(slug, "RIGHT", *k, *map(short, v)) for k, v in against(right if right != "never" else None, want, skip).items()]
    except Exception as x:  # noqa: BLE001
        import traceback
        out.append((slug, "ERROR", "-", type(x).__name__, traceback.format_exc()[-600:].replace("\n", " / ")))
    finally:
        raw.unlink(missing_ok=True)
    return out


def held(slugs, off, accept):
    """Writes the disks on which the reader without a mistake gives the right answers into answers-of.tsv, with the image's hash (lint-fixture.py
    expect-stale). Its third column has where it gives something else because it does what the driver does and the standard says otherwise; only
    --accept adds to that. Returns the disks with any other difference, which stay as they were: a disk was built again, or its answer is wrong."""
    file = CAT / "answers-of.tsv"
    rows = {r["image"]: r for r in table("answers-of.tsv")} if file.is_file() else {}
    left = []
    for s in slugs:
        now, known = off.get(s, set()), set(filter(None, rows.get(s, {}).get("differs", "").split("; ")))
        if now - known and not accept:
            left.append((s, sorted(now - known)))
            continue
        m = json.loads((IMG / f"{s}.manifest.json").read_text(encoding="utf-8"))
        rows[s] = {"image": s, "sha256": expect.images_of(m), "differs": "; ".join(sorted(now))}
    lines = [("image", "sha256", "differs")] + [tuple(r.values()) for s, r in sorted(rows.items()) if (IMG / f"{s}.manifest.json").is_file()]
    file.write_text("".join("\t".join(x) + "\n" for x in lines), encoding="utf-8", newline="\n")
    return left


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--right", action="store_true", help="also where the reader without a mistake differs from the right answer")
    ap.add_argument("--all", action="store_true", help="every reader on every case, to find one that fails it; never written")
    ap.add_argument("--accept", action="store_true", help="write answers-of.tsv, and take what the reader without a mistake gives otherwise as known: after a look at --right")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--try", dest="tries", action="append", default=[])
    a = ap.parse_args()
    wanted = mistakes()
    for t in a.tries:
        c, _, r = t.partition("=")
        wanted[c] = r.split(",")
    unknown = sorted({r for x in wanted.values() for r in x} - set(READERS))
    if unknown:
        sys.exit(f"proofs: no such reader: {', '.join(unknown)}")
    slugs = a.slugs or sorted(p.name[:-14] for p in IMG.glob("udf-*.manifest.json"))
    with ProcessPoolExecutor(a.jobs) as pool:
        got = [r for rows in pool.map(one, [(s, wanted, "all" if a.all else "right" if a.right else "") for s in slugs]) for r in rows]
    notes = {(r["image"], r["case"]): r for r in table("proof-kinds.tsv") if r["mistake"] == "-"} if TABLE.is_file() else {}
    off = {}
    for s, _, p, f, *_ in (r for r in got if r[1] == "RIGHT"):
        off.setdefault(s, set()).add(f"{p} {f}")
    rows = [r if r[2] != "-" or (r[0], r[1]) not in notes else tuple(notes[r[0], r[1]].values()) for r in got if a.right or r[1] != "RIGHT"]
    bad = [r for r in rows if r[1] == "ERROR"]
    new = [] if bad or a.all or not (a.write or a.accept) else held(slugs, off, a.accept)
    if a.write and not a.all and not bad:
        keep = [tuple(r.values()) for r in table("proof-kinds.tsv") if r["image"] not in slugs and (IMG / f"{r['image']}.manifest.json").is_file()] if TABLE.is_file() else []
        TABLE.write_text("".join("\t".join(x) + "\n" for x in [("image", "case", "mistake", "kind", "shows"), *sorted(keep + [r for r in rows if r[1] != "RIGHT"])]), encoding="utf-8", newline="\n")
    else:
        for r in rows:
            print(*r, sep="\t")
    from collections import Counter
    print("proofs:", dict(Counter(r[3] for r in rows if r[1].startswith("UDF-"))), f"{len(bad)} errors", file=sys.stderr)
    for s, x in new:
        print(f"proofs: {s}: the reader without a mistake differs from the right answer: {', '.join(x[:6])}", file=sys.stderr)
    return 1 if bad or new else 0


if __name__ == "__main__":
    sys.exit(main())
