#!/usr/bin/env python3
"""Whether each image catches the mistakes that its cases are about: a reader that is wrong in that one way must give another answer than the accepted ones.

Usage: mistakes.py WORK [SLUG ...]     without a slug: every image of the set; the finished files are taken from the image store
The wrong readers are diskread.py with switches; the design names them for each case (`mistakes`), and the reader that gives a second right answer (`lenient_by`). The right answers
are the view and the case's `lenient` and `may_refuse` in expect.tsv. A wrong reader whose answer is the lenient one of a wrong checksum, or of an unknown value whose refusal has no basis (class CHK), gets the kind `choice`, which proves nothing. On a broken image each wrong reader must also be right on the disk without the
edit, which WORK/routes undoes. Writes proof-kinds.tsv, from which expect.py takes whether a case is proved. Prints a line per case that is not proved; exit 1 when there is one."""
import hashlib, json, sys
import place
import designs, diskread, forms, pages, seekzstd
import fixturelib as fl
CASES = {r["id"]: r for l in open(place.ROOT / "catalog/vmdk/cases.jsonl", encoding="utf-8") for r in [json.loads(l)]}


def load(path):
    """a stored file as a pages.Image"""
    i = pages.Image(seekzstd.total(path)); at = 0
    for b in seekzstd.content(path):
        if b.count(0) != len(b): i.put(at, b)
        at += len(b)
    return i.clean()


def differs(files, first, switches, view):
    """(kind, what the reader shows) against a listing: ("right", ""), ("refused", why), ("ends", crash or loop), ("other", the first difference)"""
    try:
        d = diskread.open_disk(files, first, switches)
        if "bytes" not in view[0]["disk"]: return "other", f"opens a disk of {d.size} bytes"
        if d.size != view[0]["disk"]["bytes"]: return "other", f"a disk of {d.size} bytes"
        if d.sector != view[0]["disk"].get("sector_size", d.sector): return "other", f"sectors of {d.sector} bytes"
        for l in view[1:]:
            at, n = l["range"]; parts = d.read(at, n); kinds = {k for k, *_ in parts}
            if "errors" in l: good = kinds == {"error"}
            elif "error" in kinds: good = False
            elif "zeros" in l: good = all(k == "zero" or b.count(0) == len(b) for k, b in parts)
            else: h = hashlib.sha256(); [h.update(bytes(b) if k == "zero" else b) for k, b in parts]; good = h.hexdigest() == l["sha256"]
            if not good: return "other", f"{at}+{n}: " + ("no error" if "errors" in l else "an error" if "error" in kinds else "other data")
        return "right", ""
    except diskread.Refused as e: return "refused", str(e)
    except diskread.Endless as e: return "ends", f"a loop: {e}"
    except (RecursionError, MemoryError, ArithmeticError, LookupError, ValueError, __import__("struct").error) as e: return "ends", f"a crash: {type(e).__name__}: {e}"


def checksum(c):
    """a check whose second answer may be the mistake itself: a wrong checksum, or an unknown value whose refusal has no basis yet"""
    r = CASES[c]; kind = r.get("check", {}).get("kind"); return kind == "checksum" or kind == "unknown" and "basis" not in r["expected"]
def one(work, slug):
    folder = place.ROOT / "images/vmdk"; m = json.loads((folder / f"{slug}.manifest.json").read_text(encoding="utf-8")); store = fl.image_dir("vmdk"); rows, bad = [], []
    x0 = designs.FIX[slug]; files = {i["place"]: load(store / (i["file"] + ".zst")) for i in m["images"]}; first = m["images"][0]["place"]
    if full := m["images"][0].get("full_path"): files[full["placeholder"]] = files[full["names"]]      # the lookup intercepted
    view = [json.loads(l) for l in open(folder / f"{slug}.view.jsonl", encoding="utf-8")]; listed = "bytes" in view[0]["disk"]
    said = {}
    for l in (place.ROOT / "catalog/vmdk/expect.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        f, c, k, v = l.split("\t")[:4]
        if f == slug: said.setdefault(c, {})[k] = v
    sound = None
    if designs.FIX[slug]["before"]:
        sound = forms.undo_all(files, json.load(open(f"{work}/routes/{slug}.json"))["edits"])
        for p in x0["gone"]: sound[p] = pages.Image.load(f"{work}/made/{x0['base']}/{p}")
        d = designs.FIX[slug]["before"]; plain = [{"disk": {"bytes": d.size}}, *designs.listing(d)]
        if (r := differs(sound, first, (), plain))[0] != "right": bad.append(f"{slug}: the right reader on the disk without the edit: {r}")
    kind, text = differs(files, first, (), view)
    for c in json.loads((folder / f"{slug}.tally.json").read_text(encoding="utf-8"))["cases"]:
        x = said.get(c, {}); right = {"right"} if listed else {"refused"}; changes = json.loads(x["lenient"]) if "lenient" in x else None; other = designs.relaxed(view, changes) if changes else None
        if x.get("result") == "refuses" or "may_refuse" in x: right.add("refused")
        if kind not in right: bad.append(f"{slug}: {c}: the right reader: {kind} {text}")
        if changes and (r := differs(files, first, x0["lenient_by"][c].split(","), other))[0] != "right": bad.append(f"{slug}: {c}: the lenient reader: {r}")
        if changes == [] and c in x0["lenient_by"] and (r := differs(files, first, x0["lenient_by"][c].split(","), view))[0] != "right": bad.append(f"{slug}: {c}: the lenient reader: {r}")
        for w in x0["mistakes"][c].split("|"):
            k, t = differs(files, first, w.split(","), view)
            if (k in right or other and differs(files, first, w.split(","), other)[0] == "right") and (checksum(c) or c in x0["choice"]): rows.append("\t".join((slug, c, w, "choice", "gives the lenient answer"))); continue
            if k in right or other and differs(files, first, w.split(","), other)[0] == "right": bad.append(f"{slug}: {c}: a reader with {w} passes: {k} {t}"); continue
            if sound and (r := differs(sound, first, w.split(","), plain))[0] != "right": bad.append(f"{slug}: {c}: a reader with {w} is wrong without the edit too: {r}"); continue
            rows.append("\t".join((slug, c, w, {"other": "other data", "refused": "too strict", "ends": "does not end"}[k], t)))
    return rows, bad


if __name__ == "__main__":
    work, *slugs = sys.argv[1:]; folder = place.ROOT / "images/vmdk"; there = {p.name[:-14] for p in folder.glob("*.manifest.json")}; slugs = designs.chosen(slugs) if slugs else sorted(there & set(designs.FIX)); new = []; bad = []
    for s in slugs: r, b = one(work, s); new += r; bad += b
    path = place.ROOT / "catalog/vmdk/proof-kinds.tsv"; old = [l for l in path.read_text(encoding="utf-8").splitlines()[1:] if l.split("\t")[0] in there - set(slugs)] if path.is_file() else []
    path.write_text("image\tcase\tmistake\tkind\tshows\n" + "".join(l + "\n" for l in sorted(old + new)), encoding="utf-8", newline="\n"); [print(l) for l in bad]
    print(f"mistakes: {len(slugs)} image(s), {len(new)} wrong reader(s) caught, {len(bad)} problem(s)"); sys.exit(1 if bad else 0)
