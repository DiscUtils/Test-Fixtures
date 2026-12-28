#!/usr/bin/env python3
"""Holds the designs of the built images against their records: what a record's route says and the design does not have.

    record-departures.py [SLUG or pattern ...]

An edit of a record must be among the editor's words of the design: the same kind of structure, the same offset in it and the same value; paths differ, since each case has a folder
of its own, and a location that the design gives by the name of a file counts as the record's number. For a writer's route the program must be the design's and every option of the
record in its command. A case agrees when one of its routes is wholly there; a broken image has the break that breaks.py keeps for it.
What departs is held against catalog/iso9660/departures.tsv (record, image, why): a line there settles it, `*` as the image: in all. Exit 1 when one is not settled. A line that
settles nothing is named. Python 3.10+, standard library only."""
import csv
import fnmatch
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import breaks  # noqa: E402
import records  # noqa: E402
from isoedit import FIELDS, packed  # noqa: E402

CATALOG = records.CATALOG
REPO = CATALOG.parents[1]
ANY = object()                                                 # a value or a place that the design tells by a name, or that a word works out
SAID = {"-as", "rockridge", "mkisofs", "xorriso", "on", "-J", "-R", "-rockridge", "-o", "-no_rc", "-outdev", "--norock"}   # what says nothing of the form, or what the case rule asks
PIECES = ("system use", "continuation area", "SL component", "TF stamps")


def kind(s):
    """A structure without its path, tree and number. The descriptors are one kind: a case's own may lie at another sector than the record's."""
    s = re.sub(r"( of (?:the )?directory record)?( of)? path /?.*", "", s)
    if re.search(r"path table", s):
        return "path table"
    if s.startswith("boot catalog"):
        return "boot catalog"
    if re.match(r"(the )?root directory record", s):
        return "root directory record"
    if re.search(r"descriptor|^sector \d+$", s):
        return "descriptor"
    return re.sub(r"^the | of$", "", s.strip())


def value(v, size):
    """The value as bytes; None: told by a place or in words."""
    v = re.sub(r" \([0-9a-f]+ hex\)$", "", str(v).strip())
    if v in ("00 fill", "fill 00"):
        return bytes(size)
    if m := re.fullmatch(r"(both|le|be)(16|32)[: ]\s*(\w+)", v):
        try:
            return packed(m[1] + m[2], int(m[3], 0))
        except ValueError:
            return None
    h = re.sub(r"^hex |\s", "", v)
    if re.fullmatch(r"[0-9a-fA-F]+", h) and len(h) == 2 * size:
        return bytes.fromhex(h)
    return v.encode("latin1", "replace") if len(v) == size else None


def words(design):
    """[(kind, offset, bytes)] of the editor's words of a design; ANY where the word works it out."""
    out = []
    for s in design.get("steps") or []:
        a = s.get("argv") or []
        if a[:1] != ["$ISOEDIT"]:
            continue
        group = []
        for x in a[2:] + ["+"]:
            if x not in ("+", "then"):
                group.append(x)
                continue
            w, b, group = group[0], group[1:], []
            if w == "put":
                v = value(b[3], int(b[2]))
                out.append((kind(b[0]), int(b[1]), ANY if v is None else v))
            elif w in ("record", "add"):
                for p in b[1 if w == "record" else 3:]:
                    k, _, v = p.partition("=")
                    at, form = FIELDS[k]
                    out.append(("directory record", at, ANY if v[:1] in "@+" else bytes.fromhex(v) if form == "hex" else packed(form, int(v, 0))))
            elif w == "rename":
                out += [("directory record identifier", 0, ANY if b[1].startswith("hex:") else b[1].encode()), ("directory record", 32, ANY), ("directory record", 0, ANY), ("extent", ANY, ANY)]
            elif w == "sections":
                out += [("directory record", 25, ANY), ("directory record identifier", ANY, ANY)]
            elif w == "use":
                out += [(k, ANY, ANY) for k in PIECES] + [("directory record", 0, ANY)]
            elif w == "tables":
                out.append(("path table", ANY, ANY))
            elif w == "blocks":
                out += [(k, ANY, ANY) for k in ("descriptor", "root directory record", "path table", "directory record", "extent")]
            elif w in ("order", "drop"):
                out.append(("extent", ANY, ANY))
            elif w in ("copy", "fill", "append"):
                out.append(("descriptor", ANY, ANY))
    return out


def there(e, have):
    k, at, v = kind(e["structure"]), int(e["offset"]), value(e["value"], int(e["size"]))
    for a, b, c in have:
        if k == a or k.startswith(a) and a in PIECES:
            if b is ANY or c is ANY and b == at or v is None and b == at:
                return True
            if c is not ANY and v is not None and b <= at and c[at - b:at - b + len(v)] == v:
                return True
    return False


def options(x):
    """The option words of a route; `on` is no value."""
    out = []
    for o in x.get("options") or []:
        name, value = (o["option"].split(":", 1)[-1], str(o.get("value", "on"))) if isinstance(o, dict) else (o, "on")
        out += [w for w in name.split() if w not in SAID]
        out += [w for w in value.split() if w not in SAID]
    return [w for w in out if not re.search(r"\w\.\w{3}$|/", w)]      # a file's name is the design's choice


def missing(x, design, have):
    if x.get("edits"):
        return [f"{e['structure']} +{e['offset']} = {str(e['value'])[:60]}" for e in x["edits"] if not there(e, have)]
    commands = [design["configuration"]["format"]] + [s["argv"] for s in design.get("steps") or [] if s["argv"][0] in ("xorriso", "mkisofs", "genisoimage")]
    said = " ".join(w for c in commands for w in c)
    out = [] if any(c[0] == x.get("writer") for c in commands) else [f"written by {x.get('writer')}"]
    return out + [o for o in options(x) if not re.search(r"(?<![\w-])" + re.escape(o) + r"(?![\w-])", said)]


def main():
    want, bad, n, used = sys.argv[1:], 0, 0, set()
    recs = records.load()
    p = CATALOG / "departures.tsv"
    settled = {(r["record"], r["image"]): r["why"] for r in csv.DictReader(p.open(encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE)} if p.is_file() else {}
    for m in sorted((REPO / "images" / "iso9660").glob("*.manifest.json")):
        slug = m.name.removesuffix(".manifest.json")
        if want and not any(fnmatch.fnmatch(slug, w) for w in want):
            continue
        design = json.loads((CATALOG / "designs" / f"{slug}.json").read_text(encoding="utf-8", errors="surrogateescape"))
        have = words(design)
        for c in design["shows"]:
            routes = records.routes(recs[c])
            if "-INV-" in c:
                k = re.search(r"-b(\d+)$", slug)
                routes = [routes[int(k[1]) if k else breaks.kept(c.replace("ISO9660-INV-", ""))[0]]]
            least = min((missing(x, design, have) for x in routes), key=len, default=[])
            n += 1
            if least:
                key = next((k for k in ((c, slug), (c, "*")) if k in settled), None)
                used.add(key)
                if not key:
                    bad += 1
                    print(f"{slug}: {c}: {'; '.join(least)}"[:400])
    idle = [k for k in settled if k not in used] if not want else []
    for k in idle:
        print(f"departures.tsv: {k[0]} {k[1]}: settles nothing")
    print(f"{n} case(s) held against their records, {bad} depart without a reason")
    return 1 if bad or idle else 0


if __name__ == "__main__":
    sys.exit(main())
