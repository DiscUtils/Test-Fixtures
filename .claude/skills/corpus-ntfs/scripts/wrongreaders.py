#!/usr/bin/env python3
"""Whether an image shows a careless reader's mistake: ntfsread.py's reader reads it, and the same reader with the one mistake that the design's `shows` names
must give something else that a user sees: a name, a size, data, a time, an attribute, a link target, a descriptor, the label, or no volume.

    wrongreaders.py [SLUG|PATTERN* ...] [--jobs N]     the stored images; without a name all, and catalog/ntfs/proof-kinds.tsv and reader-agreement.tsv anew
    wrongreaders.py --raw IMAGE [MISTAKE...]           what each mistake changes on a raw image

mistakes.py has the readers and the table of the cases that each is for. The kinds in proof-kinds.tsv (image, case, mistake, kind, shows):
  other data, too strict   proven: the wrong reader gives something else, or fails where the right one reads
  silent                   it gives nothing or zeros in place of data, with no error. A name that is not listed (a file or a stream) is nothing in place
                           of data; where another value of the object changes as well, or a name appears that the right reader does not give, it is other data
  choice (rule only)       not proven: the right reader refuses only by the record's rule, and Windows Server 2025 reads the object with no error
  gate                     the right reader refuses or fails, and the wrong one gives what the unbroken volume holds
  does not end             it goes round for ever
  no sibling               it differs on the unbroken volume of the same writer as well, so the difference says nothing of the case
  nothing differs, judged  no difference; or no reader of this kind can be named, with the reason in `shows`
reader-agreement.tsv says, for each image, where the right reader differs from the Windows view (our reader is checked, not Windows).
A failure counts by what fails (the object, a folder's listing, one stream's lookup), not by its text. A case is proven only where the right reader gives the Windows view's answer, or expect.tsv has a row that
says the right answer. On an image that the right reader reads without any error the careless reader makes no check of a structure's layout (LAYOUT) and no cross-check (CROSS):
its refusal would be the right reader's strictness, not the mistake.
Images are read from the store, copies only, in WSL from the repository root. Exit 1 when an aimed case has no line or an image cannot be read."""
import argparse
import csv
import fnmatch
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(REPO / "tools" / "corpus" / "common")]
import fixturelib as fl  # noqa: E402  (it sets the memory limit)
import mistakes  # noqa: E402

CATALOG = REPO / "catalog" / "ntfs"
IMAGES = REPO / "images" / "ntfs"
TAIL = "-img0.vhdx"
SIBLING = {"lnx": "ntfs-val-lnx-base", "srv": "ntfs-val-srv-base", "nt4": "ntfs-val-nt4-base", "w2k": "ntfs-val-w2k-base"}
PROVEN = ("other data", "too strict")
RULE_ONLY = "choice (rule only)"
ORDER = (*PROVEN, RULE_ONLY, "silent", "does not end", "gate", "no sibling", "nothing differs")


LAYOUT = ("attr-length", "attr-form", "attr-name", "attr-value", "attr-end", "record-used", "record-count", "record-used-attr", "run-end", "run-bounds",
          "run-cover", "run-contiguous", "data-sizes", "read-bounds", "valid-length", "compression-flags", "compression-unit", "compression-shape",
          "lznt-chunk", "lznt-limit", "lznt-token", "lznt-back", "list-length", "index-used", "index-end", "index-entry", "index-key", "name-length",
          "ea-entry", "ea-info", "info-length", "label-length", "reparse-size", "reparse-length", "reparse-names", "acl-size", "index-outside")
CROSS = ("link-count", "attr-order", "index-order", "index-parent")   # one structure held against another
EXPLAINING = ("result", "right", "open", "not_compared")


def module(mistake=None, careless=False):
    """ntfsread.py anew, with the mistake put into it; careless: without the layout checks."""
    s = importlib.util.spec_from_file_location("ntfsread_wrong", HERE / "ntfsread.py")
    x = importlib.util.module_from_spec(s)
    s.loader.exec_module(x)
    if mistake:
        mistakes.ALL[mistake](x)
    if careless:
        x.OFF.update(LAYOUT + CROSS)
    return x


def stored(slug):
    """The image file of a fixture, or None when it is not there."""
    man = json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))
    name = next((e["file"] for e in man.get("images") or [] if e.get("role") == "image"), slug + TAIL)
    f = fl.image_dir("ntfs") / name
    return f if fl.is_kept(f) else None


def unopened(r):
    return "refused" in r or "fails" in r.get("tree", {}).get("/", {})


def outcome(o):
    """An object as compared: one failure is like another."""
    if o is None or "fails" not in o:
        return o
    return {"fails": "listing" if "type" in o else "object"}


def differences(a, b):
    """{place: (right, wrong)}"""
    if unopened(a) and unopened(b):
        return {}
    if "tree" not in a or "tree" not in b:
        return {} if "endless" in a and "endless" in b else {"volume": (a, b)}
    out = {f"volume {k}": (v, b["volume"].get(k)) for k, v in a["volume"].items() if v != b["volume"].get(k)}
    out.update({p: (a["tree"].get(p), b["tree"].get(p)) for p in sorted({*a["tree"], *b["tree"]}) if outcome(a["tree"].get(p)) != outcome(b["tree"].get(p))})
    return out


def ordinary_agree(right, wrong, own):
    """On the unbroken volume: no difference, or one in fewer than half of the other cases' folders (those hold the structure themselves). own: the names of this case's folders."""
    d = differences(right, wrong)
    if not d:
        return True
    if "tree" not in right or "tree" not in wrong or any(p.startswith("volume") for p in d):
        return False
    folders = {p.split("/")[2] for p in right["tree"] if p.startswith("/cases/")} - set(own)
    hit = {p.split("/")[2] for p in d if p.startswith("/cases/")} - set(own)
    outside = [p for p in d if not p.startswith("/cases/")]
    return len(outside) <= 1 and 2 * len(hit) < len(folders)


def data_of(t):
    """What the objects of a tree hold, without times: two builds of one volume differ in them."""
    return {p: {k: v for k, v in o.items() if k not in ("btime", "mtime", "ctime", "atime", "sd")} for p, o in t.items()}


def gives_base(d, right, wrong, base):
    """Whether the right reader fails something and the wrong one gives, at every place that differs, what the unbroken volume holds."""
    if not base or "tree" not in base or "tree" not in wrong:
        return False
    if "refused" in right:
        return data_of(base["tree"]) == data_of(wrong["tree"])
    if not any(a is not None and isinstance(a, dict) and "fails" in a for a, _ in d.values()):
        return False
    for p, (_, b) in d.items():
        if p.startswith("volume "):
            if b != base["volume"].get(p[7:]):
                return False
        elif data_of({p: b} if b is not None else {}) != data_of({p: base["tree"][p]} if p in base["tree"] else {}):
            return False
    return True


ZEROS = "e3b0c44298fc1c14"   # ntfsread.content_of of data that is all zeros


def zeros_for_data(a, b):
    """The only difference is that streams hold zeros where the right reader gives data or says why it cannot."""
    if "streams" not in a or "streams" not in b or a["streams"].keys() != b["streams"].keys():
        return False
    if any(a.get(k) != b.get(k) for k in {*a, *b} - {"streams"}):
        return False
    return all(b["streams"][k][1] == ZEROS for k in a["streams"] if a["streams"][k] != b["streams"][k])


def lost_streams_only(a, b):
    """Streams are not listed, and every other value of the object is as the right reader gives it."""
    if "streams" not in a or "streams" not in b or not a["streams"].keys() > b["streams"].keys():
        return False
    rest = {*a, *b} - {"streams", "by_name", "by_other_case"}
    return all(a.get(k) == b.get(k) for k in rest) and all(a["streams"][k] == v for k, v in b["streams"].items())


def kind_of(d, right, wrong, base):
    if not d:
        return "nothing differs"
    if "endless" in wrong:
        return "does not end"
    if gives_base(d, right, wrong, base):
        return "gate"
    if "refused" in right or "endless" in right:
        return "other data" if wrong.get("tree") else "nothing differs"
    if unopened(wrong):
        return "too strict"
    if right["tree"] and not wrong["tree"]:
        return "silent"
    kinds = set()
    for p, (a, b) in d.items():
        if p.startswith("volume") or a is None:
            kinds.add("other data")
        elif b is None:
            kinds.add("silent")
        elif b.get("fails") and not a.get("fails"):
            kinds.add("too strict")
        elif zeros_for_data(a, b):
            kinds.add("silent")
        elif lost_streams_only(a, b):
            kinds.add("silent")
        else:
            kinds.add("other data")
    return min(kinds, key=ORDER.index)


def said(d, wrong):
    if "endless" in wrong:
        return "goes round for ever"
    if "refused" in wrong:
        return f"no volume: {wrong['refused']}"
    p = next((p for p in d if not p.startswith("volume")), next(iter(d)))
    a, b = d[p]
    if p == "volume":
        return f"a volume with {len(wrong.get('tree') or {})} name(s)"
    if b is None or a is None:
        return f"{'no' if b is None else 'shows'} {p}"
    if not isinstance(a, dict):
        return f"{p}: {b!r} for {a!r}"
    k = next(k for k in {**a, **b} if a.get(k) != b.get(k))
    if k in ("mtime", "atime", "btime", "ctime"):
        return f"{p}: {k} differs"
    return f"{p}: " + ("other data" if k == "streams" else f"{k} {b.get(k)!r} for {a.get(k)!r}")


def clean(s):
    return re.sub(r"\s+", " ", s.encode("utf-8", "backslashreplace").decode())[:200]


def view_digest(x, v, parts, holes):
    """The content as the view hashes it: every byte outside the holes."""
    size = v.data_size(parts[0])
    spans, at = [], 0
    for o, n in holes or []:
        spans.append((at, o))
        at = o + n
    spans.append((at, size))
    h, data = hashlib.sha256(), v.chunks(parts)
    cur = next(data, None)
    for lo, hi in spans:
        pos = lo
        while pos < hi:
            while cur and cur[0] + len(cur[1]) <= pos:
                cur = next(data, None)
            if cur and cur[0] <= pos:
                piece = cur[1][pos - cur[0]:hi - cur[0]]
            else:
                piece = bytes(min(hi, cur[0] if cur else hi, pos + (1 << 20)) - pos)
            h.update(piece)
            pos += len(piece)
    return h.hexdigest()


def failing(e, through):
    """What of an object of the view fails as a whole: "object" (open or the unnamed stream's read), "listing" or None."""
    errors = {*(e.get("errors") or {}), *(through.get("errors") or {})}
    if errors & {"open", "read"}:
        return "object"
    # a file whose streams Windows cannot even name has no "read" error: there is no stream to read
    if e.get("content") is None and (e.get("errors") or {}).get("FileStreamInfo") == "ERROR_FILE_CORRUPT":
        return "object"
    return "listing" if "readdir" in errors else None


def stream_errors(e, through):
    """The named streams whose read the view reports as failed."""
    return {k.split("::", 1)[1].rsplit(":", 1)[0] for x in (e, through) for k in x.get("errors") or {} if k.startswith("read::")}


def view_differences(slug, img, x=None):
    """[(place, text)] where a reader differs from the Windows view of the fixture, or None without a view."""
    opened = []
    try:
        return _view_differences(slug, img, x, opened)
    finally:
        for v in opened:
            v.close()


def _view_differences(slug, img, x, opened):
    f = IMAGES / f"{slug}.view.jsonl"
    if not f.is_file():
        return None
    with f.open(encoding="utf-8") as s:
        first = s.readline()
    if "<fill" in first:   # a view that is not observed yet
        return None
    x = x or module()
    vol, view = x.compare.view(str(f))
    try:
        v = x.Vol(str(img))
        opened.append(v)
        tree = v.walk()
    except Exception as e:  # noqa: BLE001  (a finding, not a result)
        return [("volume", f"volume: our reader does not open it ({type(e).__name__}); the view has {len(view)} entries")] if view else []
    if not view and "fails" in tree.get("/", {}):
        return []
    out = []
    mine = {p: o for p, o in tree.items() if not p.startswith("/?") and not p.startswith("/$Extend/")}
    theirs = {p: e for p, e in view.items() if p != "/" and not p.startswith("/System Volume Information") and not p.startswith("/$Extend")}
    out += [(p, f"missing {ascii(p)}") for p in sorted(set(theirs) - set(mine)) if p != "/System Volume Information"]
    out += [(p, f"extra {ascii(p)}") for p in sorted(set(mine) - set(theirs)) if not p.startswith("/System Volume Information") and p != "/$Extend"]
    for p in sorted(set(mine) & set(theirs)):
        o, e = mine[p], theirs[p]
        through = (e.get("through") or {}) if o.get("reparse", 0x80000017) == 0x80000017 else {}
        ours_fail, theirs_fail = None, failing(e, through)
        if o.get("fails"):
            ours_fail = "listing" if "type" in o else "object"
        if ours_fail or theirs_fail:
            if ours_fail != theirs_fail:
                out.append((p, f"{ascii(p)}: ours {ours_fail or 'reads'}, Windows {theirs_fail or 'reads'} (what fails)"))
            continue
        named = [k for k in o["streams"] if k]
        lost = {k for k, hit in zip(named, o.get("by_name") or []) if hit is None}
        unfound = stream_errors(e, through) & set(named)
        if lost != unfound and "reparse" not in o:
            out.append((p, f"{ascii(p)}: lookup of a stream"))
        if o.get("reparse") == 0x80000017 and through.get("content") and through["size"] <= 1 << 26:
            try:
                size, pieces = v.wof_data(v.attributes(e["object"] & 0xFFFFFFFFFFFF))
                whole = b"".join(d for _, d in pieces)
                if size != through["size"] or hashlib.sha256(whole).hexdigest() != through["content"]["sha256"]:
                    out.append((p, f"{ascii(p)}: content behind the reparse point"))
            except Exception as err:  # noqa: BLE001
                out.append((p, f"{ascii(p)}: our read fails ({type(err).__name__})"))
        if o["type"] != e["type"] and e["type"] != "symlink":
            out.append((p, f"{ascii(p)}: type {o['type']} for {e['type']}"))
        if o["type"] == "file" and e["type"] == "file" and e.get("content") and "" in o["streams"] and o["streams"][""][0] != "encrypted" and "reparse" not in o:
            try:
                parts = v.stream(e["object"] & 0xFFFFFFFFFFFF, "")
                if v.data_size(parts[0]) != e["size"] or view_digest(x, v, parts, e["holes"].get("")) != e["content"]:
                    out.append((p, f"{ascii(p)}: content or size"))
            except Exception as err:  # noqa: BLE001
                out.append((p, f"{ascii(p)}: our read fails ({type(err).__name__})"))
        named = sorted(k for k in o["streams"] if k)
        if named != sorted(e["streams"]) and "reparse" not in o:
            out.append((p, f"{ascii(p)}: streams"))
    if vol.get("label") != v.label:
        out.append(("volume", f"volume label {v.label!r} for {vol.get('label')!r}"))
    return out


def against_view(slug, img):
    """[differences] between the right reader and the Windows view of the fixture, or None without a view."""
    found = view_differences(slug, img)
    return None if found is None else [t for _, t in found]


def of_the_case(key, value):
    """False for a correction that only says what the stored image holds beside the case: volume fields, or objects the reading driver made."""
    if key not in ("right", "not_compared"):
        return True
    return any(not (x.get("path") == "volume" and x.get("field", "").startswith("ntfs:")) and not x.get("path", "").startswith("/System Volume Information")
               for x in json.loads(value))


def explained(slug, case):
    """Whether expect.tsv says the right answer of the case on the image: a row that only notes that Windows errs too says nothing of a difference."""
    f = CATALOG / "expect.tsv"
    rows = [r.split("\t") for r in f.read_text(encoding="utf-8").split("\n")[1:]] if f.is_file() else []
    return any(r[:2] == [slug, case] and r[2] in EXPLAINING and not r[4].endswith("reports an error for it") and of_the_case(r[2], r[3]) for r in rows if len(r) > 4)


def confirmed(slug, case, img, m, careless, d, kind, shows):
    """(kind, shows) of a proof, taken back where the right answer is not known or the wrong reader gives it."""
    found = view_differences(slug, img)
    if found is None or explained(slug, case):
        return kind, shows
    ours = {p for p, _ in found}
    place = lambda p: "volume" if p.startswith("volume") else p  # noqa: E731
    unsound = {place(p) for p in d} & ours
    if not unsound or {place(p) for p in d} - ours:
        return kind, shows
    theirs = {p for p, _ in view_differences(slug, img, module(m, careless))}
    if not unsound & theirs:
        return "nothing differs", "the wrong reader gives what the Windows view holds; ours does not, and no expect.tsv row says why"
    return "judged", f"no proof: our reader differs from the Windows view at {ascii(sorted(unsound)[0])} and no expect.tsv row says the right answer"


def rule_only(slug, img, right, d):
    """Whether every difference lies where the right reader fails and the Windows view reads with no error."""
    f = IMAGES / f"{slug}.view.jsonl"
    if not f.is_file():
        return False
    x = module()
    _, view = x.compare.view(str(f))
    if "refused" in right:
        return bool(view)
    tree = right.get("tree") or {}

    def refused(p):
        above = [p.rsplit("/", n)[0] or "/" for n in range(p.count("/") + 1)]
        at = next((q for q in above if "fails" in (tree.get(q) or {})), None)
        e = view.get(p)
        return at is not None and e is not None and not failing(e, e.get("through") or {})

    places = [p for p in d if not p.startswith("volume ")]
    return bool(places) and all(refused(p) for p in places)


def sibling_of(build):
    """The base image of the same writer, for a design that names none."""
    writer = (build.get("closed") or {}).get("writer") or "lnx"
    return SIBLING.get("srv" if writer == "server2025" else writer)


def one(slug):
    """(rows, problems, agreement) of an image."""
    design_file = CATALOG / "designs" / f"{slug}.json"
    if not (IMAGES / f"{slug}.manifest.json").is_file() or not (IMAGES / f"{slug}.build.json").is_file():
        return [], [f"{slug}: not a finished fixture"], None
    design = json.loads(design_file.read_text(encoding="utf-8"))
    aimed = {c["id"] for c in json.loads((IMAGES / f"{slug}.manifest.json").read_text(encoding="utf-8"))["expect"]["cases"]}
    cases = sorted(set(design.get("shows") or {}) & aimed)   # a case the build did not introduce has no entry to prove
    f = stored(slug)
    if f is None:
        return [], [f"{slug}: image not found"], None
    x = module()
    rows, bad = [], []
    build = json.loads((IMAGES / f"{slug}.build.json").read_text(encoding="utf-8"))
    sibling = design.get("base_fixture") or sibling_of(build)
    with tempfile.TemporaryDirectory(prefix="wrong-") as work:
        img = fl.unpack_image(f, Path(work) / "raw")
        agreement = against_view(slug, img)
        right = x.everything(img)
        base = None
        if sibling and sibling != slug and (IMAGES / f"{sibling}.manifest.json").is_file():   # a base whose own fixture is gone: no comparison
            base = fl.unpack_image(stored(sibling), Path(work) / "base")
        rbase = x.everything(base) if base else None
        careless = "tree" in right and not any("fails" in o for o in right["tree"].values())
        for c in cases:
            named = mistakes.of(slug, c)
            if not named:
                bad.append(f"{slug}: {c}: no line in mistakes.py")
            for m in named:
                if m.startswith("judged"):
                    rows.append((slug, c, "-", "judged", m.partition(": ")[2]))
                    continue
                if m == "no-replay":
                    diff = agreement or []
                    rows.append((slug, c, m, "other data" if diff else "nothing differs",
                                 clean("our reader against the Windows view: " + "; ".join(diff[:4])) if diff else ""))
                    continue
                if m not in mistakes.ALL:
                    bad.append(f"{slug}: {c}: unknown mistake {m}")
                    continue
                try:
                    wrong = module(m, careless).everything(img)
                    d = differences(right, wrong)
                    names = fl.case_folder(build, c)   # a disk keeps the folder names of the day it was built
                    under = lambda p: any(p == f"/cases/{n}" or p.startswith(f"/cases/{n}/") for n in names)
                    if "tree" in right and "tree" in wrong and any(under(p) for p in right["tree"]):
                        mine = {p: v for p, v in d.items() if under(p) or p.startswith("volume")}
                        d = mine or d
                    kind = kind_of(d, right, wrong, rbase if design.get("base_fixture") else None)
                    shows = said(d, wrong) if d else ""
                    if base and kind in ("other data", "too strict", "silent", "does not end", "gate"):
                        if not ordinary_agree(rbase, module(m, careless).everything(base), names):
                            kind = "no sibling"
                    elif slug == sibling and kind in ("other data", "too strict", "silent"):
                        shows = "(a base image: nothing to compare with) " + shows
                    if kind in PROVEN:
                        kind, shows = confirmed(slug, c, img, m, careless, d, kind, shows)
                    if kind in PROVEN and explained(slug, c) and rule_only(slug, img, right, d):
                        kind, shows = RULE_ONLY, "only the record's rule refuses; Windows Server 2025 reads it with no error: " + shows
                except Exception as e:  # noqa: BLE001  (a fault of the mistake itself is no proof)
                    kind, shows = "judged", f"the wrong reader itself failed: {type(e).__name__}: {e}"
                    bad.append(f"{slug}: {c}: {m}: {type(e).__name__}")
                rows.append((slug, c, m, kind, clean(shows)))
    return rows, bad, agreement


def table(path, head, rows):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_NONE, quotechar=None, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--raw", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    if a.raw:
        img, *names = a.slugs
        right = module().everything(img)
        for m in names or mistakes.ALL:
            wrong = module(m).everything(img)
            if d := differences(right, wrong):
                print(f"{m}: {clean(said(d, wrong))}")
        return 0
    slugs = sorted(p.name[:-len(".manifest.json")] for p in IMAGES.glob("*.manifest.json"))
    slugs = [s for s in slugs if not a.slugs or any(fnmatch.fnmatch(s, w) for w in a.slugs)]
    rows, bad, agree = [], [], []
    with ProcessPoolExecutor(a.jobs) as pool:
        for s, (r, b, g) in zip(slugs, pool.map(one, slugs)):
            rows += r
            bad += b
            agree.append((s, "no view" if g is None else len(g), "" if not g else clean("; ".join(g[:5]))))
    if a.slugs:
        for r in rows:
            print(*r, sep="\t")
        for r in agree:
            print("agreement", *r, sep="\t")
    else:
        table(CATALOG / "proof-kinds.tsv", ("image", "case", "mistake", "kind", "shows"), rows)
        table(CATALOG / "reader-agreement.tsv", ("image", "differences from the Windows view", "first of them"), agree)
    best = {}
    rank = lambda k: ORDER.index(k) if k in ORDER else len(ORDER)
    for s, c, m, k, _ in rows:
        best[s, c] = min(best.get((s, c), k), k, key=rank)
    count = {k: sum(v == k for v in best.values()) for k in sorted(set(best.values()), key=rank)}
    print(*bad, sep="\n", end="\n" if bad else "")
    print(f"{len(slugs)} image(s), {len(best)} case(s) aimed: " + ", ".join(f"{n} {k}" for k, n in count.items()))
    proofs = [r for r in rows if r[3] in PROVEN]
    on_base = {r[:2] for r in proofs if r[4].startswith("(a base image")} - {r[:2] for r in proofs if not r[4].startswith("(a base image")}
    print(f"proven {len({r[:2] for r in proofs})}, of which on a base image alone (no sibling to compare with) {len(on_base)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
