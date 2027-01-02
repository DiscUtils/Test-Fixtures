#!/usr/bin/env python3
"""Compares what Windows and the outside readers list with what the job wrote, and writes catalog/refs/readers.tsv.

  confirm.py SLUG...      prints per disk and reader: names, differences (the first of them), and per case whether its objects are the same
  confirm.py --write      all built disks; also writes readers.tsv

The expected listing comes from the job file alone (jobmodel.py); a broken disk's is its base's. Windows' listing is .corpus-work/refs/p2/reads/SLUG/view-MODE.jsonl,
an outside reader's is .corpus-work/refs/p2/outside/SLUG/READER.jsonl (readers/read.sh). What a reader does not report at all is `cannot show`, never `same`.
Of a volume with a log to replay the outside readers see the state before it; outside/SLUG-after is the volume as Windows left it, and is said so.
"""
import hashlib, json, re, sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
HERE = Path(__file__).resolve().parent; REPO = HERE.parents[3]; sys.path.insert(0, str(HERE))
from jobmodel import Model, words
CAT, P2 = REPO / "catalog/refs", REPO / ".corpus-work/refs/p2"
PLACE = {"REFS-VAL-TREE-003": "/cases/REFS-VAL-DIR-001/subject/", "REFS-VAL-DATA-009": "/space", "REFS-VAL-DATA-010": "/near", "REFS-VAL-LOG-016": "/cases/REFS-VAL-LOG-004/"}      # a case whose form stands in another folder than its own
def place(case): return PLACE.get(case, f"/cases/{case}/")


OUTSIDE = ("linux-refs", "openrefs", "forefst")
LACKS = {"openrefs": {"snapshots"}, "linux-refs": set(), "forefst": set(), "windows": set()}
BITS = {1: "readonly", 2: "hidden", 4: "system"}
OURS = re.compile(r"/System Volume Information(/|$)")
COLUMNS = ("case", "image", "reader", "version", "origin", "role", "result", "shows", "seconds", "memory_mb", "run")


def older(slug):
    """{reader name: folder} of the older servers that listed the disk (machine/older/read.sh): information only, Server 2025 alone decides"""
    return {f"windows-server-{d.name[-4:]}": d for d in sorted((P2 / "older").glob(f"{slug}-20[0-9][0-9]"))}


def design(slug): return json.loads((CAT / f"designs/{slug}.json").read_text(encoding="utf-8"))
def mode(d): return d.get("read") or ("child" if d.get("server", {}).get("end") == "cut" else "ro")
def older_mode(d): return {k: v for k, v in d.items() if k != "read"}      # a server reads what it wrote without changing it: a child only for the log
def old_new(slug):
    """every key in which an older server's listing is not that of Server 2025, the two taken in the modes that count"""
    new = {x.get("path", "volume"): x for x in rows(P2 / "reads" / slug / f"view-{mode(design(slug))}.jsonl")}
    for reader, d in older(slug).items():
        f = d / f"view-{mode(older_mode(design(slug)))}.jsonl"
        if not f.is_file(): print(f"{slug} {reader}: did not list it"); continue
        old, seen = {x.get("path", "volume"): x for x in rows(f)}, {}
        for p in sorted(set(old) | set(new)):
            if p not in old or p not in new: seen.setdefault("name only in the " + ("newer" if p not in old else "older"), []).append(p); continue
            a, b = (x[p]["volume"] if p == "volume" else x[p] for x in (old, new))
            for k in sorted(set(a) | set(b)):
                if a.get(k) != b.get(k): seen.setdefault(("volume " if p == "volume" else "") + k, []).append(f"{p}: {a.get(k)} | {b.get(k)}"[:260])
        print(f"{slug}, {reader} | Server 2025: {len(seen)} keys differ"); [print(f"  {k}: {len(v)}: {v[0]}") for k, v in seen.items()]
def whole(p): return re.sub("([\ud800-\udbff])([\udc00-\udfff])", lambda m: (m[1] + m[2]).encode("utf-16-le", "surrogatepass").decode("utf-16-le"), p)
def filetime(s):
    m = re.fullmatch(r"(-?\d+-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z", s or "")
    if not m and (s or "").startswith("@"): a, b = s[1:].split("."); return (int(a) + 11644473600) * 10**7 + int(b[:7])
    if not m: return int(s, 16) if (s or "").startswith("0x") else s
    d = datetime.strptime(m[1], "%Y-%m-%dT%H:%M:%S") - datetime(1601, 1, 1); return (d.days * 86400 + d.seconds) * 10**7 + int((m[2] or "0").ljust(7, "0")[:7])


SIDS, RIGHTS = {"LS": "S-1-5-19", "SY": "S-1-5-18", "BA": "S-1-5-32-544", "BU": "S-1-5-32-545", "WD": "S-1-1-0", "CO": "S-1-3-0"}, {"FA": 0x1F01FF, "FR": 0x120089, "GA": 0x10000000, "DC": 2, "LC": 4}


def rights(sddl):
    """(owner, the entries of the access list in no order) of a descriptor's text"""
    if sddl is None: return None
    if "NO_ACCESS_CONTROL" in sddl: return SIDS.get(q := re.match(r"O:(S-[\d-]+|..)", sddl)[1], q), None      # no list at all, which is not an empty one
    sid = lambda q: SIDS.get(q, q); aces = re.findall(r"\(([^;]*);([^;]*);([^;]*);[^;]*;[^;]*;([^)]*)\)", sddl)
    return sid(re.match(r"O:(S-[\d-]+|..)", sddl)[1]), frozenset((t, f, RIGHTS[r] if r in RIGHTS else int(r, 16), sid(w)) for t, f, r, w in aces)


def descriptor(b):
    """the same of the bytes of a self-relative descriptor; 'unreadable' for bytes that are none"""
    try: return parsed(b)
    except IndexError: return "unreadable", None


def parsed(b):
    n = lambda o, w: int.from_bytes(b[o:o + w], "little")
    sid = lambda o: f"S-{b[o]}-{int.from_bytes(b[o + 2:o + 8], 'big')}" + "".join(f"-{n(o + 8 + 4 * i, 4)}" for i in range(b[o + 1]))
    if not n(2, 2) & 4 or not n(16, 4): return sid(n(4, 4)), None
    at, out = n(16, 4) + 8, []
    for _ in range(n(n(16, 4) + 4, 2)): out.append(("AD"[b[at]], "".join(w for bit, w in ((1, "OI"), (2, "CI"), (4, "NP"), (8, "IO"), (16, "ID")) if b[at + 1] & bit), n(at + 4, 4), sid(at + 8))); at += n(at + 2, 2)
    return sid(n(4, 4)), frozenset(out)


@lru_cache(None)
def model(slug):
    d = design(slug)
    if "base_fixture" in d:
        m = model(d["base_fixture"]) if "without" not in d else Model(REPO / design(d["base_fixture"])["closed"]["job"], d["base_fixture"], cut=True)
        for x in d.get("without", ()):                   # what the lost end of the log would have made: a name, or PATH EA-NAME
            p, _, ea = x.partition(" "); m.names[p].eas.pop(ea) if ea else m.names.pop(p)
        return m
    return Model(REPO / d["closed"]["job"], slug, cut=d.get("server", {}).get("end") == "cut")


@lru_cache(None)
def hashed(slug, path, kind, name, holes):
    o = model(slug).names[path]; c = o.data if kind == "data" else getattr(o, kind)[name]; return c.sha(holes)


def rows(f):
    with open(f, encoding="utf-8", errors="surrogatepass") as x: return [json.loads(l) for l in x if l.strip()]


def listing(slug, reader):
    """(head, {path: object in one form}) or None without a run"""
    if reader.startswith("windows"):
        new = reader == "windows"; d = P2 / "reads" / slug if new else older(slug)[reader]; m = mode(design(slug) if new else older_mode(design(slug))); f = d / f"view-{m}.jsonl"
        if not f.is_file(): return ({"opened": False, "message": (d / f"refused-{m}.txt").read_text(encoding="utf-8").strip()}, {}) if d.is_dir() else None
        r = rows(f); out = {}
        for x in r[1:]:
            p = bytes.fromhex(x["refs:path_raw"]).decode("utf-16-le", "surrogatepass") if x.get("refs:path_raw") else x["path"]; t = x.get("target"); rp = x.get("refs:reparse")
            con = lambda c: (c.get("content") or {}) if c else {}
            out[whole(p)] = {"type": x["type"], "size": x.get("size"), "sha": (con(x).get("sha256"), tuple(tuple(h) if isinstance(h, list) else (h["offset"], h["length"]) for h in con(x).get("holes") or ())), "times": [filetime(x.get(k)) for k in ("btime", "atime", "mtime", "ctime")], "nlink": x.get("nlink"),
                "streams": {k: (v["size"], con(v).get("sha256"), tuple(tuple(h) if isinstance(h, list) else (h["offset"], h["length"]) for h in con(v).get("holes") or ())) for k, v in (x.get("refs:streams") or {}).items()}, "snapshots": {k: (v["size"], con(v).get("sha256"), tuple(tuple(h) if isinstance(h, list) else (h["offset"], h["length"]) for h in con(v).get("holes") or ())) for k, v in (x.get("refs:snapshots") or {}).items()},
                "eas": {k: v for k, v in (x.get("xattrs") or {}).items()}, "target": t, "tag": rp and rp.get("tag"), "error": "; ".join(f"{k} {v}" for k, v in (x.get("errors") or {}).items()) or None, "rights": rights((x.get("owner") or {}).get("sddl")), "attr": set(x.get("refs:attributes") or ())}
        return {"opened": True, "version": (d / "build.txt").read_text(encoding="utf-8").strip(), "label": r[0]["volume"]["label"]}, out
    f = P2 / "outside" / slug / f"{reader}.jsonl"
    if not f.is_file(): return None
    r = rows(f); out = {}
    for x in r[1:]:
        p = re.sub(r"\\u(d[89a-f][0-9a-f]{2})", lambda m: chr(int(m[1], 16)), x["path"]) if reader == "linux-refs" else x["path"]
        two = lambda q: {k: (v.get("size"), v.get("sha256"), ()) for k, v in (q or {}).items()}
        out[whole(p)] = {"type": x.get("type"), "size": x.get("size"), "sha": (x.get("sha256"), ()), "times": [filetime(x.get(k)) for k in ("btime", "atime", "mtime", "ctime")], "nlink": x.get("links"), "streams": two(x.get("streams")), "snapshots": two(x.get("snapshots")), "eas": x.get("eas") or {}, "target": x.get("target"), "error": x.get("error"), **({"rights": descriptor(bytes.fromhex(x["sd"]))} if x.get("sd") else {}), **({"attr": {w for bit, w in BITS.items() if x["attrs"] & bit}} if "attrs" in x else {})}
    return r[0], out


def compare(slug, reader, got):
    """{path: [differences]} against the model"""
    m, out, lacks = model(slug), {}, LACKS.get(reader, set())
    for p, o in m.names.items():
        x, bad = got.get(p), []
        if x is None:
            if p != "/" or reader.startswith("windows"): out[p] = ["missing"]      # the outside readers' lists have no line for the root
            continue
        if x["error"]: bad.append("error: " + x["error"][:160])
        if o.kind != x["type"] and not (o.target and x["type"] in ("dir", "symlink", "file", "junction")): bad.append(f"type {x['type']}")
        if o.kind == "file" and "data" not in o.unknown:
            if x["size"] != o.data.size: bad.append(f"size {x['size']} for {o.data.size}")
            elif x["sha"][0] is None: bad.append("no content") if not x["error"] else None
            elif x["sha"][0] != hashed(slug, p, "data", None, x["sha"][1]) or not o.data.zero_in(x["sha"][1]): bad.append("other content")
        for kind in ("streams", "snapshots"):
            want, have = getattr(o, kind), x[kind]
            if want and kind in lacks: bad.append(f"cannot show {kind}"); continue
            for k in sorted(set(want) | set(have)):
                if k not in have: bad.append(f"{kind[:-1]} {k} missing")
                elif k not in want: bad.append(f"{kind[:-1]} {k} unexpected")
                elif have[k][0] != want[k].size: bad.append(f"{kind[:-1]} {k} size {have[k][0]} for {want[k].size}")
                elif have[k][1] != hashed(slug, p, kind, k, have[k][2]): bad.append(f"{kind[:-1]} {k} other content")
        if "eas" not in o.unknown:
            bare = lambda q: {k.upper().removeprefix("USER."): v for k, v in q.items()}; sha = lambda b: hashlib.sha256(b).hexdigest()      # a reader may show USER. or leave it out
            have = bare({k: v["sha256"] if isinstance(v, dict) and "sha256" in v else sha(bytes.fromhex(v if isinstance(v, str) else v.get("value") or v.get("hex") or "")) for k, v in x["eas"].items()})
            if have != bare({k: sha(v[0]) for k, v in o.eas.items()}): bad.append("other extended attributes: " + ",".join(x["eas"])[:120])
        if o.times and x["times"] != o.times: bad.append("times %s" % [b for a, b in zip(o.times, x["times"]) if a != b])
        if o.target is not None and (x["target"] or "").replace("/", "\\").removeprefix("\\??\\").removeprefix("\\\\?\\").rstrip("\\") != o.target.replace("/", "\\").removeprefix("\\??\\").rstrip("\\"): bad.append(f"target {x['target']}")
        links = sum(q is o for q in m.names.values()) if o.kind == "file" and p.count("/") > 1 and len(m.names) < 2000 else None
        if links and x["nlink"] not in (None, links): bad.append(f"{x['nlink']} links for {links}")
        if o.sddl and not x["error"]:
            if "rights" not in x: bad.append("cannot show permissions")
            elif x["rights"] != rights(o.sddl): bad.append(f"other permissions: {x['rights'] and (x['rights'][0], x['rights'][1] and len(x['rights'][1]))}")
        if o.attr is not None and "attr" in x and (have := x["attr"] & set(BITS.values())) != {w for bit, w in BITS.items() if o.attr & bit}: bad.append("attributes " + ",".join(sorted(have)))
        if bad: out[p] = bad
    for p in got:
        if p not in m.names and not OURS.match(p): out[p] = ["error: unexpected name that does not open: " + got[p]["error"][:120] if got[p]["error"] else "unexpected name"]
    return out


def report(slug, show=True):
    """rows of readers.tsv for a disk"""
    d, res = design(slug), []
    for reader in ("windows", *OUTSIDE, *older(slug)):
        got = listing(slug, reader)
        if got is None: print(f"{slug} {reader}: no run") if show else None; continue
        head, names = got; cut = d.get("server", {}).get("end") == "cut" or d.get("after")
        diff = compare(slug, reader, names) if head["opened"] else {}
        if "ENOSPC" in str(head.get("message")): print(f"{slug} {reader}: the guest had no room, no answer") if show else None; continue
        base = d.get("base_fixture"); before = listing(base, reader) if base else None; known = compare(base, reader, before[1]) if before and before[0]["opened"] else {}
        if show: print(f"{slug} {reader} {head.get('version', '')[:22]}: " + (f"{len(names)} names, {len(diff)} differ" if head["opened"] else f"not opened: {str(head.get('message'))[:200]}"), f"label {head.get('label')}" if head.get("label") not in (model(slug).label or design(slug).get("server", {}).get("label", "CORPUS"), None) else ""); [print("    ", p.encode("ascii", "backslashreplace").decode(), "|", "; ".join(b)) for p, b in list(diff.items())[:8]]
        later = listing(f"{slug}-after", reader) if cut and not reader.startswith("windows") else None      # the volume as Windows left it after its replay
        then = compare(slug, reader, later[1]) if later and later[0]["opened"] else None
        if show and then is not None: print(f"   after Windows' replay: {len(then)} differ", [(p, b) for p, b in then.items()][:3])
        for c in d.get("cases") or sorted({c for s in d["steps"] for c in s.get("case", [])}):
            mine = {p: b for p, b in diff.items() if p.startswith(place(c))} if not base else {p: b for p, b in diff.items() if known.get(p) != b}      # what the reader gets wrong on the sound base too is not this disk's
            bad = {p: b for p, b in mine.items() if not all(q.startswith("cannot") for q in b)}; no = sorted({q for b in mine.values() for q in b if q.startswith("cannot")})
            err = any(q.startswith("error") or q == "no content" for b in bad.values() for q in b)
            word = "refuses" if not head["opened"] else "error-on-access" if err else "reads-as-valid"
            says = (str(head.get("message") or "not opened")[:200] if not head["opened"] else "same" if not mine else "; ".join([f"{p}: {', '.join(b)}"[:200] for p, b in list(bad.items())[:3]] + no) + (f" (+{len(bad) - 3} more)" if len(bad) > 3 else ""))
            wrong = sum(not any(q.startswith("error") for q in b) for b in bad.values())
            if head["opened"] and bad and not err: says = "differs: " + says
            elif head["opened"] and wrong: says += f"; {wrong} without an error"
            if head["opened"] and len(diff) > len(mine) and base: says += f"; {len(diff) - len(mine)} more as on the sound base"
            apart = {p: b for p, b in diff.items() if not p.startswith("/cases/REFS-")} if not base else {}
            if apart: says += "; beside the cases: " + "; ".join(f"{p}: {', '.join(b)}"[:80] for p, b in list(apart.items())[:2])
            if then is not None:
                left = [b for p, b in then.items() if p.startswith(place(c)) or "base_fixture" in d]; says += "; after the replay by Windows: " + ("same" if not left else "differs: " + "; ".join(q for b in left for q in b)[:120])
            res.append({"case": c, "image": slug, "reader": "windows" if reader == "windows" else reader, "version": head.get("version", "").replace("v", "", 1) if not reader.startswith("windows") else ((P2 / "reads" / slug if reader == "windows" else older(slug)[reader]) / "build.txt").read_text().strip(), "origin": "system" if reader.startswith("windows") else "tool", "role": "reader", "result": word,
                        "shows": re.sub(r"[\t\r\n]+", " ", says).encode("utf-8", "replace").decode(), "seconds": head.get("seconds") or "", "memory_mb": head.get("rss_mb") or "", "run": ("server read " + mode(d)) if reader == "windows" else "for information: " + ("a throwaway child" if mode(older_mode(d)) == "child" else "read-only") if reader.startswith("windows") else "before the replay" if cut else "raw volume"})
    return res


def main(a):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if a[0] == "--old-new": [old_new(s) for s in a[1:]]; return
    if a != ["--write"]: [report(s) for s in a]; return
    out = [r for f in sorted((REPO / "images/refs").glob("*.build.json")) for r in report(f.name[:-11], False)]; out.sort(key=lambda r: (r["case"], r["image"], r["reader"]))
    (CAT / "readers.tsv").write_text("\n".join(["\t".join(COLUMNS)] + ["\t".join(str(r[c]) for c in COLUMNS) for r in out]) + "\n", encoding="utf-8", newline="\n"); print(len(out), "rows")
    f, built = CAT / "gaps.tsv", {r["case"] for r in out}; rows_ = f.read_text(encoding="utf-8").splitlines()
    f.write_text("\n".join(l for l in rows_ if not (l.split("\t")[0] in built and l.split("\t")[1] == "image")) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__": main(sys.argv[1:])
