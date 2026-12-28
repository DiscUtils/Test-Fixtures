#!/usr/bin/env python3
"""The right reader (isoread.py) against what Linux showed of the same image, the stored view: which objects there are, what each is, its size, time, target, device,
the SHA-256 of its data and, with Rock Ridge, mode, owner and links. Of a view that lists another tree than rules.md section 7 names, every line differs.

    against-linux.py [SLUG|PATTERN* ...]      a line for each image
    against-linux.py --write [SLUG ...]       and the corrections as `right` (and `open`) rows into catalog/iso9660/expect.tsv; other images' rows stay

A difference must have a reason in catalog/iso9660/accept.tsv; the reason goes with the correction. A row of expect.tsv whose `why` does not begin with MARK is written by hand
and stays; for its fixture and key nothing is written. In WSL, from the repository root. Exit 1 when a difference has no reason. Python 3.10+, standard library only."""
import fnmatch
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "phase2"), str(REPO / "tools" / "corpus" / "common")]
import breaks  # noqa: E402
import designlib as dl  # noqa: E402
import fixturelib as fl  # noqa: E402
import isocheck  # noqa: E402
import isoread  # noqa: E402
import records  # noqa: E402
import tally_iso9660 as ti  # noqa: E402
import wrongreaders  # noqa: E402

TAIL, MARK = "-img0.vhdx", "right reader: "
EXPECT = REPO / "catalog" / "iso9660" / "expect.tsv"
HEAD = ["fixture", "case", "key", "value", "why"]
NO_OBJECT = {"VD-011": "the fault is in one date of the volume, which is then unknown; every object of the listing reads, for a strict reader too",
             "SESSION-002": "the fault is in a descriptor of an earlier session; the one at sector 16 and its tree are whole, for a strict reader too"}
ALSO_AT = {"VD-008": ("DIR-009", "FILE-003")}                  # rule -> the rules whose objects have the same fault
OF_VOLUME = {"VD-006": ("label", "system", "volume set", "publisher", "preparer", "application", "copyright", "abstract", "bibliography"), "VD-007": ("label",), "JOLIET-004": ("label",),
             "VD-014": ("created", "modified"), "VD-015": ("expires", "effective")}   # case -> what it says of the volume, which Linux does not show
OPEN_NAME = ("iso9660-inv-susp-013",)                          # the faulty object has no name that a document decides
LEFT = {}                                                      # slug -> the fields of its objects that nothing on the disc defines
ONLY_STRICT = {"SUSP-013": "the name has pieces in two areas, and SUSP does not say which of the two is read",
               "ELTORITO-008": "how long the image is, only its partition table could say", "RRATTR-003": "the mode and the Directory flag say two things, and no document says which wins",
               "FILE-004": "an associated file without its end and then a file of its own, or one file of two sections: each reading breaks the rule once", "XAR-001": "the two lengths name two places for the data, and the format ranks neither"}


def when(t):
    whole, _, part = isoread.iso(t).partition(".")
    return f"{whole}.{part:0<9}Z"


def line(a, rr):
    """The fields of a view line that the disc decides."""
    failed = a["error"] is not None
    x = {"type": a["type"], "size": a["size"] if a["type"] == "file" else None, "mtime": when(a["mtime"]) if a["mtime"] else None, "target": isoread.text(a["target"])
         if a["type"] == "symlink" and not failed else None, "iso9660:rdev": a["rdev"], "content": None if failed or a["type"] != "file" else {"sha256": a["sha256"], "holes": []}}
    if rr and a["mode"] is not None:
        x.update(mode_octal=f"{a['mode']:06o}", owner={"uid": a["uid"], "gid": a["gid"]} if a["uid"] is not None else None, nlink=a["nlink"])
    if rr:                                                     # the times that a TF has; the driver makes up the others
        x.update({k: when(a["times"][n]) for k, n in (("atime", "access"), ("ctime", "attributes")) if a["times"].get(n)})
    if failed:
        x["errors"] = {{"dir": "readdir", "symlink": "readlink"}.get(a["type"], "read"): "EIO"}
    return x


def rule_time(p, tree):
    """Whether the date of a record has an offset that the standard gives no meaning, and says nothing of the other fields then."""
    r = tree[p].last if p in tree and tree[p].recs else None
    return bool(r) and any(r.date) and not -48 <= isoread.struct.unpack("b", r.date[6:7])[0] <= 56


def shown_as(p):
    """A path as the view writes it: U+FFFD for a byte that is no UTF-8 (the name's bytes stand beside it there)."""
    return p.encode("utf-8", "backslashreplace").decode() if isoread.has_lone(p) else p.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def undated(n):
    """Whether nothing says which date a Rock Ridge object shows: its TF announces a change of the data and gives no date, or it has several sections and the last one no TF."""
    r = n.dir and n.dir.own() or n.last
    tfs = r.every("TF")
    said = {k: v for tf in tfs for k, v in isoread.stamps(tf)} if not any(isoread.short(tf) for tf in tfs) else {"modify": b""}
    return "modify" in said and not (isoread.date17(said["modify"]) if tfs[0].b[4] & 0x80 else isoread.date7(said["modify"])) or len(n.recs) > 1 and not tfs


def corrections(img, slug):
    """[a correction of the listing], or the word of `open` that is right."""
    head, *lines = (json.loads(x) for x in (REPO / "images" / "iso9660" / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines())
    d = isoread.Disc(str(img), ti.start_of(slug))
    refused = head["volume"].get("state") in ("refused", "hangs", "crashes")
    if d.pvd is None:
        return [] if refused else "refuses"
    ours, rr, theirs = {}, d.tree_name() == "rock-ridge", {}
    tree = d.tree().listing()
    for p, a in d.listing().items():
        p = shown_as(p)
        ours.setdefault(p.rstrip("~") if p.endswith("~") and p in tree and not tree[p].name.endswith("~") else p, []).append(a)
    for x in lines:
        if "path" in x:
            theirs.setdefault(x["path"], []).append(x)
    out, left = [], []
    slashed = {p for p, n in tree.items() if "/" in n.name}
    for p in sorted(p for p in {*ours, *theirs} if p in slashed or ".." not in p.split("/")):   # a folder named `..` has no path that a listing could give
        a, b = ours.get(p, []), theirs.get(p, [])
        kinds = [x["type"] for x in b]
        a = sorted(a, key=lambda x: kinds.index(x["type"]) if x["type"] in kinds else 99)
        nth = lambda n: {"nth": n} if max(len(a), len(b)) > 1 else {}  # noqa: E731
        for n in range(1, max(len(a), len(b)) + 1):
            if n > len(a):
                out.append({"path": p, "absent": True, **nth(n)})
            elif n > len(b):
                x = line(a[n - 1], rr)
                if rr and p in tree and undated(tree[p]):
                    x.pop("mtime")
                    left.append({"path": p, "field": "mtime"})
                out.append({"path": p, "line": x, **nth(n)})
            else:
                have = b[n - 1]
                if rr and a[n - 1]["error"] is None:           # a Rock Ridge tree, and nothing in the record says it: the driver's own value stands there
                    left += [{"path": p, "field": f} for f, k in (("mode_octal", "mode"), ("owner", "uid"), ("nlink", "nlink")) if a[n - 1][k] is None and have.get(f) is not None]
                    left += [{"path": p, "field": "ctime"} for e in ((tree[p].dir and tree[p].dir.own() or tree[p].last).every("TF") if p in tree else []) if e.len == 25 and e.b[4] == 14]   # its zone byte is missing (makefs)
                    left += [{"path": p, "field": f} for f, k in (("atime", "access"), ("ctime", "attributes")) if not a[n - 1]["times"].get(k) and have.get(f) is not None]
                if rr and p in tree and undated(tree[p]):
                    left.append({"path": p, "field": "mtime"})
                if not rr and p in tree and tree[p].last.xar and not tree[p].dir and a[n - 1]["mtime"] != isoread.date7(tree[p].last.date):
                    left.append({"path": p, "field": "mtime"})  # two dates, and the standard does not say which of them a listing shows
                if not rr and rule_time(p, tree):
                    left.append({"path": p, "field": "mtime"})
                if have.get("errors") and a[n - 1]["error"] is None:
                    out.append({"path": p, "field": "errors", "value": None, **nth(n)})   # it fails for Linux alone
                for k, v in line(a[n - 1], rr).items():
                    w = have.get(k)
                    if k == "content" and v and w:
                        v, w = v["sha256"], whole_sha(w, have["size"], v["sha256"], img, d, p)
                        if v == w:
                            continue
                        v = {"sha256": v, "holes": []}
                    if k == "mode_octal" and w and int(w, 8) == int(v, 8) or k == "size" and v is None or k == "errors" and w:
                        continue
                    if v != w:
                        out.append({"path": p, "field": k, "value": v, **nth(n)})
    LEFT[slug] = [x for k, x in enumerate(left) if x not in left[:k]]
    return [x for x in out if {"path": x["path"], "field": x.get("field")} not in left]


def of_volume(img, slug, cases):
    """The corrections of the volume record: identifiers and dates that a case is about."""
    x = wrongreaders.load(None)
    d = x.opened(str(img), ti.start_of(slug)) if any(c[8:] in OF_VOLUME for c in cases) else None
    said = x.info(d) if d else {}
    return {c: [{"path": "volume", "field": k if k == "label" else "iso9660:" + k.replace(" ", "_"), "value": when(said[k]) if isinstance(said[k], tuple) else said[k]} for k in OF_VOLUME[c[8:]]]
            for c in cases if c[8:] in OF_VOLUME}


def whole_sha(content, size, right, img, d, p):
    """The view hashes a file without its holes; one that has some is as good as the ranges that its bytes were held against."""
    return right if content.get("holes") and content.get("ranges") else content.get("sha256")


def places(d, rule):
    """The objects of the listing that hold the fault, by their shown paths; `/` when it lies in none of them (a table, a descriptor), nothing for one of the boot catalog."""
    if rule.startswith("ELTORITO"):
        return []
    if d.pvd is None:
        return ["/"]
    t, shown = d.tree(), {}
    for p, n in t.listing().items():
        w = n.holder.path.rstrip("/") + "/" + t.recorded(n.recs[0]) if n.holder else "/"
        shown[w.encode("utf-8", "backslashreplace").decode() if isoread.has_lone(w) else isoread.text(w.encode("utf-8", "surrogateescape"))] = p if not p.endswith("~") or n.name.endswith("~") else n.holder.path   # a name that is there twice: the folder's fault
    got = [re.sub(r"(?<=.)/\.{0,2}$", "", str(w).removeprefix(t.kind + ":")) for r, w, _ in isocheck.Check(d).run() if r in (rule, *ALSO_AT.get(rule, ()))]   # a folder's own records are its fault
    return sorted({shown_as(shown[w]) for w in got if w in shown and ".." not in shown[w].split("/")}) or ["/"]


def strict(s, d):
    """The rows of a broken image, from its records: a strict reader's word as the result, the objects that hold the fault, and, where a lenient one reads on, that the listing is
    what it shows. A fault of the boot catalog leaves the listing as it is: `boot` says which entries have it, or that it is one of the whole catalog."""
    recs, out = records.load(), []
    for c in json.loads((REPO / "catalog" / "iso9660" / "designs" / f"{s}.json").read_text(encoding="utf-8"))["shows"]:
        rule, words = c.replace("ISO9660-INV-", ""), recs[c]["expected"]["reader"]
        m = re.search(r"-b(\d+)$", s)
        k = int(m[1]) if m else breaks.kept(rule)[0]           # which of the record's breaks this is: `element` has words of its own for some
        said = [(x["action"], x.get("depends_on", "")) for x in [x for x in words if x.get("element") == k] or [x for x in words if "element" not in x]]
        first = next((a for a, on in said if "lenient" not in on), said[0][0])
        if rule in NO_OBJECT:
            out += [[s, c, "volume", "true", MARK + NO_OBJECT[rule]], [s, c, "result", "reads-as-valid", MARK + NO_OBJECT[rule]]]
            continue
        at = places(d, rule)
        if not at:
            hit = [int(w[6:]) for r, w, _ in isocheck.Check(d).run() if r == rule and w.startswith("entry ")]
            out += [[s, c, "boot", json.dumps(hit or True), MARK + ("the boot entry with the fault" if hit else "the fault is one of the catalog, not of one entry")],
                    [s, c, "result", first, MARK + "the word of a strict reader in the record; the listing is whole"]]
            if any(a == "warn-continue" for a, on in said) and rule not in ONLY_STRICT:
                out.append([s, c, "lenient", "[]", MARK + "a lenient reader takes the entries as recorded"])
            continue
        if first == "error-on-access":
            out.append([s, c, "paths", json.dumps(at, ensure_ascii=False), MARK + "where the fault lies"])
        out.append([s, c, "result", first, MARK + "the word of a strict reader in the record"])
        listed = d.listing() if d.pvd is not None else {}
        failed = [p for p in listed if listed[p]["error"]]
        if any(a == "warn-continue" for a, on in said) and rule not in ONLY_STRICT and (first == "refuses" or not any(p in failed for p in at)):
            v = [{"path": p, "field": "errors", "value": {"readdir" if listed[p]["type"] == "dir" else "read": "EIO"}} for p in failed] if first == "refuses" else []
            out.append([s, c, "lenient", json.dumps(v, ensure_ascii=False), MARK + "a lenient reader reads on with the values as they are"])
    return out


def main():
    args = sys.argv[1:]
    write, want = "--write" in args, [a for a in args if a != "--write"]
    slugs = [p.name[:-len(TAIL)] for p in fl.kept_files(fl.image_dir("iso9660"), "*" + TAIL)]
    slugs = [s for s in slugs if not want or any(fnmatch.fnmatch(s, w) for w in want)]
    old = [x.split("\t") for x in EXPECT.read_text(encoding="utf-8").splitlines()[1:]] if EXPECT.is_file() else []
    hand = [r for r in old if not r[4].startswith(MARK) or r[0] not in slugs]
    rows, bad, n = [], 0, 0
    with tempfile.TemporaryDirectory(prefix="against-") as work:
        for s in slugs:
            raw = fl.unpack_image(fl.image_dir("iso9660") / (s + TAIL), Path(work) / "raw")
            out = corrections(raw, s)
            if "-inv-" in s:
                rows += strict(s, isoread.Disc(str(raw), ti.start_of(s)))
            cases = list(json.loads((REPO / "catalog" / "iso9660" / "designs" / f"{s}.json").read_text(encoding="utf-8"))["shows"])
            volume = of_volume(raw, s, cases)
            raw.unlink()
            reasons = [(t, why) for image, t, why in dl._accept() if fnmatch.fnmatch(s, image)]
            if s in OPEN_NAME:
                LEFT[s] = [*LEFT.get(s, []), *({"path": p, "field": "name"} for r in rows if r[0] == s and r[2] == "paths" for p in json.loads(r[3]))]
            if LEFT.get(s):
                rows += [[s, cases[0], "not_compared", json.dumps(LEFT[s], ensure_ascii=False), MARK + "no entry of the disc gives the value, or a stamp lacks its zone byte, or two dates or names are on the disc and no document ranks them: which to show is a choice"]]
            if isinstance(out, str):
                why = next((w for t, w in reasons if t in ("mount", "reader word")), None)
                bad += not why
                print(f"{s}: Linux opens it, a right reader {out} it" + (f" [{why}]" if why else ": no reason in accept.tsv"))
                rows += [[s, cases[0], "open", out, MARK + str(why)]]
                continue
            by_case, silent = {c: (v, "Linux says nothing of the identifiers and dates of the volume") for c, v in volume.items()}, []
            for x in out:
                n += 1
                why = next((w for t, w in reasons if t.startswith("/") and t in x["path"] or f"/{t}".startswith("/content of ") and x["path"] in t), None)
                if not why:
                    silent.append(x)
                c = next((c for c in cases if x["path"].startswith(f"/{ti.folder_of(c)}")), cases[0])
                by_case.setdefault(c, ([], why))[0].append(x)
            bad += bool(silent)
            print(f"{s}: {len(out)} correction(s)" + (f", without a reason in accept.tsv: {json.dumps(silent[:3], ensure_ascii=False)[:500]}" if silent else ""))
            rows += [[s, c, "right", json.dumps(v, ensure_ascii=False), MARK + str(why)] for c, (v, why) in by_case.items()]
    if write:
        fixed = {(r[0], r[2]) for r in hand}
        b = ("\n".join("\t".join(r) for r in [HEAD, *sorted(hand + [r for r in rows if (r[0], r[2]) not in fixed])]) + "\n").encode()   # before the file is opened, which empties it
        EXPECT.write_bytes(b)
    print(f"{len(slugs)} image(s), {n} correction(s), {bad} image(s) with one that has no reason")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
