#!/usr/bin/env python3
"""catalog/ntfs/readers.tsv: what each reader returned for each stored image, one row per image, reader and bytes read.

    readers_table.py            write fix2/outside/answers.tsv, and the table where readers.tsv is not the one of the shared readers-table.py; exit 1 when a fixture has no read of the stored image

From the fixtures (images/ntfs/<slug>.manifest.json), the server reads (.corpus-work/ntfs/p2/reads/<slug>/: view.jsonl, check.txt of compare.py,
readers-read.txt, observation.txt) and the reads of the stored images (stored_read.py, .corpus-work/ntfs/fix2/outside/<slug>/).
Readers: "=" Windows Server 2025 (the answer: whether it opens, and its word per case); "job" the writer's own job log (compared with the server's view);
"records" our own reader of the records (rawntfs.py), which no outside program confirms; sleuthkit, libfsntfs, ntfs-3g (read-only mount), ntfs3.
Column read: "stored" the image as published, "after the mount" the volume the server's mount left (confirms nothing of the stored form).
verdict: same / differs / refuses / hangs / not run, against the server's view or, without one, against what the server did; "same" covers only the
`values` compared, and `not_reported` names what the reader does not give. answer: whether the reader gives the manifest's expected answer (`expect`,
`right` first) for the aimed objects, with the count of cases. A reader "cannot show" an answer when it lacks a field that `right` or the case needs,
when its refusal is one it also gives on objects the case does not aim at, when it does not give the descriptors, EAs, object ids or USN of the case's
own objects, or their named streams (ntfs3 as read here; also an error case whose answer may lie on one), or when the content of the case is
behind a filter it does not have. A case's `lenient` answer counts like the strict one. Where the case's `mistake` is to report a listed name as
missing, a lookup ENOENT or ENODATA for it is that mistake, not the error the answer asks for.
Python 3.10+, standard library only."""
import contextlib
import csv
import fnmatch
import io
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
IMAGES = REPO / "images" / "ntfs"
READS = REPO / ".corpus-work" / "ntfs" / "p2" / "reads"
OUT = REPO / "catalog" / "ntfs" / "readers.tsv"
OUTSIDE = REPO / ".corpus-work" / "ntfs" / "fix2" / "outside"
KNOWN_FILE = Path(__file__).resolve().parent.parent / "machines" / "server" / "known-differences.tsv"
sys.path.insert(0, str(KNOWN_FILE.parent))
import compare  # noqa: E402

READERS = ("job", "records", "sleuthkit", "libfsntfs", "ntfs3")
STORED = ("records", "sleuthkit", "libfsntfs", "ntfs-3g", "ntfs3")
NAMED = {"records": "records (our own)"}
# what a reader may give of an object, and the keys of its reading that show it
FIELDS = {"attributes": ("attributes",), "security descriptors": ("sd",), "EAs": ("eas",), "named streams": ("streams",), "reparse data": ("reparse",),
          "link targets": ("target", "link"), "short names": ("short",), "object ids": ("object_id",), "USN": ("usn",), "cluster runs": ("runs", "stream_places"),
          "allocated and valid sizes": ("allocated", "valid"), "index copies": ("index",), "times": ("mtime",), "link count": ("nlink", "stored_links"),
          "record numbers": ("object", "record"), "compression state": ("compression",), "case flag": ("case",)}

SUMMARY = re.compile(r"^(\w+): (\d+) values in (\d+) entries compared, (\d+) differ, (\d+) of them explained")
UNREAD = re.compile(r"^DIFF\s+(\S+)\s+unread: (.*)")
DIFF = re.compile(r"^DIFF\s+(\S+)\s+(volume [\w:.]+|error: .*?|refused .*?|index \S+|places of stream \S*|stream \S*|holes \S*|link text|\S+)\s*(.*)")
KNOWN = re.compile(r"^known (\S+)\s+(.*?)\s+(\d+) times \((.*?)\): (.*)")


def verdicts(text):
    """{reader: (verdict, compared, differ)} from the lines of compare.py check."""
    lines = text.splitlines()
    summary, fields, known, unread, paths = {}, {}, {}, {}, {}
    for line in lines:
        if m := SUMMARY.match(line):
            summary[m[1]] = (int(m[2]), int(m[4]), int(m[5]))
        elif m := UNREAD.match(line):
            unread[m[1]] = m[2]
        elif m := DIFF.match(line):
            field = m[2].split(":")[0]
            fields.setdefault(m[1], Counter())[field] += 1
            p = re.search(r"'(/[^']*)'", line)
            if p:
                paths.setdefault((m[1], field), p[1])
        elif m := KNOWN.match(line):
            known.setdefault(m[1], []).append(f"{m[2]} x{m[3]}")
    out = {}
    for r in READERS:
        if r in unread:
            out[r] = (f"cannot read: {unread[r][:150]}", "-", "-")
            continue
        if r not in summary and r not in fields:
            continue
        values, differ, explained = summary.get(r, (0, sum(fields.get(r, {}).values()), 0))
        shown = fields.get(r, Counter())
        if differ - explained <= 0 and not shown:
            word = "same" + (f" (known: {', '.join(known[r])[:120]})" if r in known else "")
        else:
            word = "differs: " + ", ".join(f"{f} {n} ({paths[r, f]})" if (r, f) in paths else f"{f} {n}" for f, n in shown.most_common(4))
            word += f" (and {len(shown) - 4} more fields)" if len(shown) > 4 else ""
        out[r] = (word[:260], str(values), str(max(differ - explained, 0)))
    return out


def server(slug, manifest):
    expect = manifest.get("expect") or {}
    words = Counter(c.get("result", "?") for c in expect.get("cases") or [])
    said = f"open {expect.get('open', '?')}"
    if words:
        said += "; cases: " + ", ".join(f"{n} {w}" for w, n in sorted(words.items()))
    return said


def load(path):
    return json.loads(path.read_text(encoding="utf-8", errors="surrogatepass")) if path.is_file() else None


def not_reported(entries):
    seen = {k for x in entries.values() for k, y in x.items() if y is not None}
    return ", ".join(name for name, keys in FIELDS.items() if not seen & set(keys)) or "-"


def known_rules():
    return [l.split("\t") for l in KNOWN_FILE.read_text(encoding="utf-8").splitlines() if l.strip() and l[0] != "#"]


def normalise(reader, entries, child):
    """What a reading says, in the view's words; the raw result files stay as the reader gave them."""
    if child and "/" in entries:        # the server listed a mounted child: the mount writes into the root folder, so its times are not the stored ones
        for k in ("mtime", "ctime", "atime"):
            entries["/"].pop(k, None)
    unsaid = 0
    if reader == "ntfs-3g":
        for x in entries.values():      # it answers EIO for a descriptor that lies in $Secure (ro and rw alike): not reported, not a difference
            if (x.get("refused") or {}).get("system.ntfs_acl") == "Input/output error":
                del x["refused"]["system.ntfs_acl"]
                unsaid += 1
                if not x["refused"]:
                    del x["refused"]
        for path, x in entries.items():
            n = x.pop("nlink", None)    # it counts a DOS name as a link, and says nothing of a folder's links
            if n is not None and x.get("type") != "dir":
                x["stored_links"] = n
            if x.get("short") is not None and x["short"].upper() == path.rpartition("/")[2].upper():
                del x["short"]          # a name that is both long and DOS: Windows gives no short name
            if path == "/":
                (x.get("refused") or {}).pop("system.ntfs_dos_name", None)
                if not x.get("refused"):
                    x.pop("refused", None)
    return unsaid


def explanation(reader, f, q, v, ours, facts, behind=None):
    """The line of known-differences.tsv that covers one difference, or None."""
    return next((k for k in known_rules() if fnmatch.fnmatch(reader, k[0]) and fnmatch.fnmatch(f, k[1]) and q in v
                 and compare.CONDITIONS[k[2]](v[q], (behind or {}).get(q, {}) if f == "missing" else ours.get(q, {}), facts)), None)


def against_view(reader, result, volume, v, child, records):
    """(verdict, values compared, differences left) of one reading against the server's view."""
    facts = dict((records or {}).get("volume") or {})
    ours = (records or {}).get("entries") or {}
    got = dict(result.get("volume") or {})
    shut = got.pop("shut", {})
    got.pop("sii_blocks", None)
    other = result["entries"]
    for path, x in other.items():     # an object for which the server gave no id has no record number to compare
        if path in v and v[path]["object"] is None:
            x.pop("record", None)
    with contextlib.redirect_stdout(io.StringIO()):
        diff, count = compare.compare(v, reader, other)
    behind = compare.excused(v, other, shut, ours)
    left, known = [], Counter()
    for f, q, a, b in diff:
        k = explanation(reader, f, q, v, ours, facts, behind)
        if k:
            known[k[1]] += 1
        else:
            left.append((f.split(":")[0], q))
    for key, value in got.items():
        if value is None or (child and key in ("ntfs:free_clusters", "ntfs:mft_valid_length", "ntfs:dirty") and volume.get(key) != value):
            continue
        count += 1
        if volume.get(key) != value:
            left.append(("volume " + key, f"{value}, the server {volume.get(key)}"))
    if not left:
        word = "same" + (f" (known: {', '.join(f'{f} x{n}' for f, n in known.items())})" if known else "")
    else:
        fields = Counter(f for f, _ in left)
        word = "differs: " + ", ".join(f"{f} {n} ({ascii(next(q for g, q in left if g == f))[1:-1]})" for f, n in fields.most_common(4))
        word += f" (and {len(fields) - 4} more fields)" if len(fields) > 4 else ""
    return word[:260], count, len(left)


def versions(folder):
    """{reader: the volume version it names} from info.txt."""
    text = (folder / "info.txt").read_text(encoding="utf-8", errors="replace") if (folder / "info.txt").is_file() else ""
    parts = dict((p.split("\n", 1) + [""])[:2] for p in text.split("== ")[1:])
    names = {"Windows NT": "1.2", "Windows 2000": "3.0", "Windows XP": "3.1"}
    out = {}
    if m := re.search(r"^Version: (Windows \w+)", parts.get("fsstat", ""), re.M):
        out["sleuthkit"] = names.get(m[1], m[1])
    if m := re.search(r"Version\s*:\s*(\d\.\d)", parts.get("fsntfsinfo", "")):
        out["libfsntfs"] = m[1]
    if m := re.search(r"Volume Version:\s*(\d\.\d)", parts.get("ntfsinfo -m", "")):
        out["ntfs-3g"] = m[1]
    if m := re.search(r"Log version:\s*(\d\.\d)", parts.get("ntfsinfo -m", "")):
        out["ntfs-3g ntfs:log_version"] = m[1]
    return out


def failed(x, security):
    """Whether the reading of one object says that something of it could not be read."""
    bad = lambda s: isinstance(s, str) and s.startswith(("error", "ends at", "a hole"))
    refused = [k for k in x.get("refused") or {} if security or "security" not in k and k != "system.ntfs_acl"]
    return "error" in x or bool(refused) or bad(x.get("content")) or any(bad(h) for _, h in (x.get("streams") or {}).values())


LINKS = ("mount_point", "symlink", "lx_symlink")
# a case about such a value is shown only by a program that reports it (column not_reported)
NEEDS = {"OID": ("object ids",), "SEC": ("security descriptors",), "EA": ("EAs",), "REP": ("reparse data", "link targets"), "USN": ("USN",)}
OWN = {"OID": "object_id", "SEC": "sd", "EA": "eas", "USN": "usn"}      # and it has to report them of the case's objects, not of others only
ABOUT = {"NTFS-VAL-ATTR-005": "OID", "NTFS-VAL-DATA-014": "USN"}      # sound cases about one of these outside its own area
AREAS = {"SECURITY": "SEC", "EA": "EA", "REPARSE": "REP"}
NO_STREAMS = ("ntfs3",)                                                  # the harness reads no named stream through this reader
FILTERS = set().union(*compare.DECODES.values()) | {"dedup"}


def objects(case, expect, v):
    """The view's objects that a case aims at, by path."""
    named = {r.get("path") for r in expect.get("right") or [] if r.get("case") == case["id"]}
    return {p: x for p, x in (v or {}).items() if p in named or any(p == q or p.startswith(q.rstrip("/") + "/") for q in case.get("paths") or [])}


def target_of(x, tag, expected):
    """The link target a reading gives for an object, in the words of `expected` (a substitute name); None when it gives none."""
    if x.get("target") is not None:
        return x["target"]
    tag = tag or x.get("tag")        # the server's view does not describe every reparse point
    if x.get("reparse") and tag in LINKS:
        d = bytes.fromhex(x["reparse"])
        if tag == "lx_symlink":
            return d[4:].decode("utf-8", "replace")
        offset, size = struct.unpack_from("<HH", d, 0)
        at = (8 if tag == "mount_point" else 12) + offset
        return compare.text(d[at:at + size].decode("utf-16-le", "surrogatepass"))
    if x.get("link") is not None:       # ntfs3: a Linux path; a junction becomes a path from the link to the volume's root, without the drive
        plain = lambda s: re.sub(r"^(\./|\.\./)+", "", re.sub(r"^\\\?\?\\[A-Za-z]:\\", "", s).replace("\\", "/")).lstrip("/")
        if expected is None or plain(x["link"]) == plain(expected):
            return expected
        return x["link"]
    return None


def intact_refusals(entries, aimed):
    """The refusals of a security descriptor that a reader gives on objects that the case does not aim at: they say nothing about the edit."""
    return {(k, m) for p, x in entries.items() if p not in aimed for k, m in (x.get("refused") or {}).items() if "security" in k or k == "system.ntfs_acl"}


def without(x, known):
    if not x or not x.get("refused"):
        return x
    return dict(x, refused={k: m for k, m in x["refused"].items() if (k, m) not in known})


def refused_entries(result, v, records):
    """libfsntfs names a refused entry by its folder and index only: the view's children missing from such a folder, if no more than it refused."""
    entries = dict(result["entries"])
    ours = (records or {}).get("entries") or {}
    for folder, n in ((result.get("volume") or {}).get("shut") or {}).items():
        gone = [p for p in v if p != "/" and (p.rpartition("/")[0] or "/") == folder and p not in entries]
        if len(gone) <= n:
            entries.update({p: {"error": "libfsntfs refuses the entry"} for p in gone if not ours.get(p, {}).get("split")})
    return entries


def right_value(row, x, facts, tag=None):
    """gives / other / cannot for one row of `right` with a value."""
    field, value = row["field"], row.get("value")
    if field == "label":
        got = facts.get("label")
        return "cannot" if got is None else "gives" if got == value else "other"
    if x is None:
        return "other"
    if field == "content":
        got, value = x.get("content"), value["sha256"]
    elif field == "ntfs:attributes":
        got, value = x.get("attributes"), sum(compare.BITS.get(n, 0) for n in value)
    elif field == "target":
        got = target_of(x, tag, value)
    else:
        got = x.get(field)
    return "cannot" if got is None else "gives" if got == value else "other"


MISSING = ("No such file or directory", "No data available")        # ENOENT, ENODATA


def reports_missing(case, entries):
    """Whether a reading shows the mistake "a listed name is reported as missing" (the case's `mistake` says so): a lookup that answers
    ENOENT or ENODATA for an entry or stream of the case that the reading itself lists."""
    if not re.search(r"\bas missing\b", case.get("mistake", "")):
        return False
    lost = lambda s: isinstance(s, str) and any(m in s for m in MISSING)
    return any(lost(x.get("error")) or any(lost(h) for _, h in (x.get("streams") or {}).values())
               for q, x in entries.items() if any(q == p or q.startswith(p.rstrip("/") + "/") for p in case.get("paths") or []))


def on_named_stream(case, v, records):
    """Whether the answer of a case may lie on a named stream: the mistake speaks of one, or an object it aims at has one."""
    if re.search(r"\bstream (s\d|ghost)|\bthe streams\b|-byte stream", case.get("mistake", "")):
        return True
    seen = list((v or {}).items()) + list(((records or {}).get("entries") or {}).items())
    return any(n and n != "WofCompressedData" for q, x in seen if q in (case.get("paths") or []) for n in x.get("streams") or {})


def less_base(result, base):
    """The reading without the refusals that the same reader gives on the same object of the unedited base image."""
    entries = {}
    for p, x in result["entries"].items():
        seen = ((base.get("entries") or {}).get(p) or {}).get("refused") or {}
        kept = {k: m for k, m in (x.get("refused") or {}).items() if seen.get(k) != m}
        entries[p] = dict(x, refused=kept) if x.get("refused") else x
    return dict(result, entries=entries)


def judge(case, expect, reader, result, v, version, records=None, base=None):
    """A reading that is the expected error only through a refusal the reader also gives on the unedited base image cannot show it."""
    w = judged(case, expect, reader, result, v, version, records)
    if w == "gives" and base and case.get("result") == "error-on-access" and "entries" in result:
        if judged(case, expect, reader, less_base(result, base), v, version, records) != "gives":
            return "cannot"
    return w


def judged(case, expect, reader, result, v, version, records=None):
    """judge_case against the strict answer and, where the case has one, the lenient one; then the two readings that are not an answer."""
    w = judge_case(case, expect, reader, result, v, version, records)
    if w != "gives" and case.get("lenient") and "entries" in result:
        other = dict(expect, right=[dict(r, case=case["id"]) for r in case["lenient"]])
        if judge_case(dict(case, result="reads-as-valid"), other, reader, result, v, version, records) == "gives":
            w = "gives"
    if case.get("result") == "error-on-access" and "entries" in result:
        if reader in NO_STREAMS and w == "other" and on_named_stream(case, v, records):
            return "cannot"
        if reports_missing(case, result["entries"]):
            return "other"
    return w


def judge_case(case, expect, reader, result, v, version, records=None):
    """gives / other / cannot / withheld (cannot show, whatever the verdict on the volume says): whether this reading is the manifest's
    expected answer for one case."""
    if "hangs" in result:
        return "other"
    refuses = expect.get("open") == "refuses" or case.get("result") == "refuses"
    if "refuses" in result:
        return "gives" if refuses else "other"
    if refuses:
        return "other"
    entries, facts = result["entries"], result.get("volume") or {}
    security = "-SECURITY-" in case["id"]
    needs = "sd" if security else "eas" if "-EA-" in case["id"] else None
    rows = [r for r in expect.get("right") or [] if r.get("case") == case["id"]]
    said = []
    paths = case.get("paths") or []
    under = lambda q: any(q == p or q.startswith(p.rstrip("/") + "/") for p in paths)
    named = {r.get("path") for r in rows}
    aimed_at = {p for p in set(entries) | set(v or {}) if p in named or under(p)}
    known_refusals = intact_refusals(entries, aimed_at)
    real = lambda x: failed(without(x, known_refusals), security)
    if reader == "libfsntfs" and v is not None and (case.get("result") == "error-on-access" or any(r.get("field") == "errors" for r in rows)):
        entries = refused_entries(result, v, records)
    wanted = set(re.findall(r"vol\.version=(\d\.\d)", case.get("holds", "")))
    for row in rows:
        path = row.get("path")
        x = entries.get(path)
        if path == "volume":        # a fact of the volume, not of an object
            got = version.get(reader if row["field"] == "ntfs:version" else f"{reader} {row['field']}")
            got = facts.get(row["field"]) if got is None else got
            said.append("cannot" if got is None else "gives" if got == row.get("value") else "other")
        elif row.get("absent"):
            said.append("gives" if x is None else "other")
        elif row.get("field") == "errors":
            parent = entries.get(path.rpartition("/")[0] or "/") or {}
            if row.get("value") is None:
                said.append("gives" if x is not None and not real(x) else "other")
            elif x is None:
                said.append("gives" if real(parent) else "other")
            elif real(x):
                said.append("gives")
            else:
                said.append("withheld" if failed(x, security) else "cannot" if needs and needs not in x else "other")
        else:
            said.append(right_value(row, x, facts, (v or {}).get(path, {}).get("tag")))
    errs = case.get("result") == "error-on-access"
    if not rows or errs and paths and all(r.get("absent") for r in rows):     # absent rows alone do not show the error on the case's path
        if wanted and not paths:
            said.append("cannot" if reader not in version else "gives" if version[reader] in wanted else "other")
        elif not paths:
            said.append("cannot")
        elif case.get("result") == "error-on-access":
            here = [(p, x) for p, x in entries.items() if under(p)]
            if any(real(x) for _, x in here):
                said.append("gives")
            elif any(failed(x, security) for _, x in here):
                said.append("withheld")
            elif not here:
                said.append("other")
            else:
                said.append("cannot" if needs and all(needs not in x for _, x in here) else "other")
        elif v is None:
            said.append("cannot")
        else:
            aimed = {p: x for p, x in v.items() if under(p)}
            mine = {p: x for p, x in json.loads(json.dumps(entries)).items() if under(p)}
            for p, x in mine.items():
                if p in aimed and aimed[p]["object"] is None:
                    x.pop("record", None)
            with contextlib.redirect_stdout(io.StringIO()):
                diff, count = compare.compare(aimed, reader, mine)
            ours, known = (records or {}).get("entries") or {}, dict((records or {}).get("volume") or {})
            diff = [d for d in diff if not explanation(reader, d[0], d[1], v, ours, known)]
            targets = []
            if "-REPARSE-" in case["id"]:       # link texts are held against the substitute name, not the print name that compare() takes
                diff = [d for d in diff if d[0] != "link text"]
                for p, x in aimed.items():
                    if x.get("tag") in LINKS and p in mine and "error" not in mine[p]:
                        got = target_of(mine[p], x["tag"], x.get("target"))
                        if got is None:
                            targets.append("withheld")
                        elif x.get("target") is not None and got != x["target"]:
                            targets.append("other")
            said.append("cannot" if not count and not diff else "other" if diff else "gives")
            said.extend(targets)
            if wanted and reader in version and version[reader] not in wanted:
                said[-1] = "other"
    if "other" in said:
        return "other"
    if case.get("result") == "reads-as-valid":      # content that the server reads through a filter
        for p, x in (v or {}).items():
            d = x.get("through")
            if d and (p in named or under(p)) and x["tag"] not in compare.DECODES.get(reader, ()) and (d.get("content") or {}).get("sha256") != x.get("content"):
                return "withheld"
    return "withheld" if "withheld" in said else "cannot" if "cannot" in said else "gives" if "gives" in said else "cannot"


def answers(expect, reader, result, v, version, records=None, same=False, report="", base=None):
    """(the column, [(case, word)]). same: the verdict on the whole volume; report: the column not_reported."""
    words = {"gives": "gives the expected answer", "other": "other", "cannot": "cannot show"}

    def one(c):
        w = judge(c, expect, reader, result, v, version, records, base)
        aimed = objects(c, expect, v)
        if w != "gives" and any(x.get("through") and x["tag"] in FILTERS and x["tag"] not in compare.DECODES.get(reader, ()) for x in aimed.values()):
            return "cannot"         # the case's content is behind a filter that this program does not have
        kind = ABOUT.get(c["id"]) or AREAS.get(c["id"].split("-")[2])
        stated = any(r.get("case") == c["id"] for r in expect.get("right") or [])
        if w == "cannot" and same and c.get("result") == "reads-as-valid" and not stated:     # a state of the volume: nothing of its own to show
            w = "gives"
        if w == "gives" and c.get("result") == "reads-as-valid" and c["id"] != "NTFS-VAL-REPARSE-006" and kind in NEEDS and all(n in report for n in NEEDS[kind]):
            w = "cannot"
        if w == "gives" and c.get("result") == "reads-as-valid" and "entries" in result:
            have = [(p, x) for p, x in aimed.items() if x.get(OWN.get(kind))]
            if any(not result["entries"].get(p, {}).get(OWN[kind]) for p, _ in have):
                w = "cannot"
            if reader in NO_STREAMS and any(n and n != "WofCompressedData" for x in aimed.values() for n in x.get("streams") or {}):
                w = "cannot"
        return "cannot" if w == "withheld" else w

    each = [(c["id"], one(c)) for c in expect.get("cases") or []]
    if not each:
        return "-", []
    n = Counter(w for _, w in each)
    top = "other" if n["other"] else "gives" if n["gives"] else "cannot"
    return f"{words[top]} ({n['gives']} gives, {n['other']} other, {n['cannot']} cannot show)", [(c, words[w]) for c, w in each]


def stored_row(slug, reader, result, expect, view_path, child, observation, records, version, base=None):
    """(verdict, values, differ, not_reported, answer, per case)."""
    volume, v = compare.view(view_path) if view_path else (None, None)
    seen = {p: compare.through(x, reader) for p, x in v.items()} if v else None
    if "entries" in result:
        unsaid = normalise(reader, result["entries"], child and seen is not None)
        report = not_reported(result["entries"])
        if unsaid:
            report = ", ".join(x for x in (report, f"security descriptors of {unsaid} objects (EIO)") if x != "-")
        if seen is not None:
            word, values, differ = against_view(reader, result, volume, v, child, records)
        else:
            word, values, differ = f"differs: it reads the volume; the server {observation}", 1, 1
    else:
        report, key = "everything", "hangs" if "hangs" in result else "refuses"
        word = f"{key}: {result[key]}"[:260]
        values, differ = ("-", "-") if seen is not None else (1, 0 if (key == "hangs") == ("hang" in observation) else 1)
        if seen is None and not differ:
            word = f"same ({key}, as the server: {observation})"[:260]
        if result.get("refuses", "").startswith("RecursionError"):
            word = "hangs: follows a folder loop without end (stopped at the depth limit)"
    column, each = answers(expect, reader, result, seen, version, records, word.startswith("same"), report, base)
    return word, str(values), str(differ), report, column, each


def base_reading(slug, reader):
    """The reading of the image that this one was edited from, or None."""
    build = load(IMAGES / f"{slug}.build.json") or {}
    base = (build.get("base_fixture") or {}).get("slug")
    if not base:
        return None
    result = load(OUTSIDE / base / f"{reader}.json")
    if reader == "ntfs3" and result is None:
        result = load(READS / base / "ntfs3.json")
    if result and "entries" in result:
        normalise(reader, result["entries"], False)
    return result


def rows():
    out, missing, per_case = [], [], []
    for f in sorted(IMAGES.glob("*.manifest.json")):
        slug = f.name[:-len(".manifest.json")]
        manifest = json.loads(f.read_text(encoding="utf-8"))
        expect = manifest.get("expect") or {}
        folder, mine = READS / slug, OUTSIDE / slug
        state = load(mine / "state.json")
        if not folder.is_dir() or not state or "failed" in state:
            missing.append(slug)
            continue
        text = lambda n: (folder / n).read_text(encoding="utf-8-sig", errors="replace").strip() if (folder / n).is_file() else ""
        out.append((slug, "=", server(slug, manifest), "-", "-", "-", "-", "-"))
        read = text("readers-read.txt")
        old = verdicts(text("check.txt"))
        if "job" in old:
            out.append((slug, "job", *old["job"], "-" if read != "the image" else "stored", "-", "-"))
        if read == "the volume after the mount":
            out.extend((slug, NAMED.get(r, r), *old[r], "after the mount", "-", "-") for r in READERS[1:] if r in old)
        view_path = folder / "view.jsonl" if (folder / "view.jsonl").is_file() else None
        observation = text("observation.txt") or "gave a view"
        child = text("mode") == "child"
        records = load(mine / "records.json")
        version = versions(mine)
        for reader in STORED:
            name = NAMED.get(reader, reader)
            result = load(mine / f"{reader}.json")
            if reader == "ntfs3" and result is None and read == "the image" and "ntfs3" in old and text("image.sha256") in (state["raw_sha256"], state["stored_sha256"]):
                result = load(folder / "ntfs3.json")        # the build VM's read of the server read, of the stored image
                if not result or "failed" in result:
                    result = {"reader": reader, "refuses": "it does not read the volume (the read of the build VM)"}
            if result is None:
                out.append((slug, name, "not run: no result file", "-", "-", "-", "everything", "-"))
                missing.append(slug)
                continue
            word, values, differ, report, column, each = stored_row(slug, reader, result, expect, view_path, child, observation, records, version,
                                                                base_reading(slug, reader))
            out.append((slug, name, word, values, differ, "stored", report, column))
            per_case.extend((slug, name, c, w) for c, w in each)
    return out, missing, per_case


def write(path, head, table):
    with path.open("w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_NONE, quotechar=None, escapechar="\\", lineterminator="\n")
        w.writerow(head)
        w.writerows(table)


def main():
    out, missing, per_case = rows()
    if not out:
        print(f"no server read in {READS} or no read of a stored image in {OUTSIDE}: nothing written", file=sys.stderr)
        return 1
    # readers.tsv with the columns of the shared readers-table.py is that tool's table: it is left as it is
    if not OUT.is_file() or OUT.read_text(encoding="utf-8").startswith("image\t"):
        write(OUT, ("image", "reader", "verdict", "values", "differ", "read", "not_reported", "answer"), out)
    if (OUTSIDE / "answers.tsv").is_file():        # an image that was not read here keeps its answers
        mine = {r[0] for r in per_case}
        old = [l.split("\t") for l in (OUTSIDE / "answers.tsv").read_text(encoding="utf-8").splitlines()[1:]]
        per_case = [r for r in old if r[0] not in mine] + per_case
    write(OUTSIDE / "answers.tsv", ("image", "reader", "case", "answer"), per_case)
    count = Counter((r[1], r[5], r[2].split(":")[0].split(" (")[0]) for r in out if r[1] not in ("=",))
    print(f"{len({r[0] for r in out})} image(s), {len(out)} row(s): " + ", ".join(f"{a} [{b}] {c} {n}" for (a, b, c), n in sorted(count.items())))
    for s in missing:
        print(f"{s}: no read of the stored image", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
