#!/usr/bin/env python3
"""Whether the original system's own answer to each disk passes as a right one (`right`, `also`, `lenient`, `may_refuse`), by expect.judge: names, types, sizes,
times, content, attributes, short names, the volume's fields and its space. Where it fails, our answer is wrong, a second one is right too, the field is a mere
convention (`not_compared`), or the case calls a mistake what the system does, and then the case is wrong.

    system-view.py <catalog> [SLUG ...]            a line for each difference: fixture, case, what. Exit 1 when one is not in system-view-ok.tsv
    system-view.py <catalog> --own                 the stored view instead: what Linux says of FAT and exFAT, for information
    system-view.py <catalog> --walk FIXTURE JSON   takes a listing of walk.ps1 (JSON and the JSONL beside it) into the observations
    system-view.py <catalog> --disks ANSWERS PLAN  takes the answers of corpus-vhd's vhdlab and the plan of what it was asked

catalog/<catalog>/system-view.jsonl has the observations: a line with fixture, system and the SHA-256 of the images it read, `opens`, then the lines of the
listing in the form of a view, with what the system said and no more. An observation of other images than the manifest's is not used and reported. A set whose
views the system itself wrote (NTFS) has no such file: the view is the observation.
system-view-ok.tsv: fixture, what (the start of the message, `*` at the end), why it stands. Python 3.9+, standard library only."""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import expect  # noqa: E402

ATTRS = ((1, "ro"), (2, "hidden"), (4, "sys"), (8, "volume"), (16, "dir"), (32, "arch"))
WIN = {2: "ENOENT", 3: "ENOENT", 5: "EACCES", 123: "EINVAL"}


def root(catalog):
    top = Path.cwd()
    if not (top / "catalog" / catalog).is_dir():
        sys.exit(f"run it from the root of the checkout that has catalog/{catalog}")
    return top


def manifest_of(top, catalog, slug):
    m = json.loads((top / "images" / catalog / f"{slug}.manifest.json").read_text(encoding="utf-8"))
    view = [json.loads(x) for x in (top / "images" / catalog / f"{slug}.view.jsonl").read_text(encoding="utf-8").splitlines()]
    return m, view


def observations(path):
    """{fixture: [head, line, ...]}"""
    out = {}
    for x in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        x = json.loads(x)
        if "fixture" in x:
            at = out[x["fixture"]] = []
        at.append(x)
    return out


def write(path, seen):
    path.write_text("".join(json.dumps(x, ensure_ascii=True) + "\n" for k in sorted(seen) for x in seen[k]), encoding="utf-8", newline="\n")


def instant(text):
    """walk.ps1's time with nine digits."""
    return text and f"{text[:-1]}00Z" if not text or text.startswith(tuple("012")) else text


def walked(catalog, head, objects):
    """The lines of a walk: {"volume": ...} and the objects."""
    v = head["volume"]
    volume = {"label": v["label"] or None}
    if v.get("cluster"):
        volume.update({f"{catalog}:statfs_bsize": v["cluster"], f"{catalog}:statfs_blocks": v["total"] // v["cluster"], f"{catalog}:statfs_bfree": v["free"] // v["cluster"],
                       "space": {"size": v["total"], "free": v["free"]}})
    if catalog == "fat":
        volume.update({"uuid": bytes.fromhex(v["serial"])[::-1].hex(), "fat:volume_id": int(v["serial"], 16)})
    else:
        volume["exfat:serial"] = v["serial"]
    lines, failed = [{"volume": volume}, {"path": "/", "type": "dir"}], {}
    asked, names = set(), {}
    for x in objects:
        if "folder" in x:
            at = "/" + x["folder"].strip("/")
            asked.add(at)
            if "error" in x and (at, x["error"]) != ("/", 2):          # an empty root: no file is found, and no error
                failed[at] = {"readdir": WIN.get(x["error"], f"error {x['error']}")}
        if "path" not in x:
            continue
        o = {"path": x["path"], "type": x["type"], "mtime": instant(x["modified"]), "atime": instant(x["accessed"]), "btime": instant(x["created"]),
             f"{catalog}:attributes": [n for b, n in ATTRS if x["attr"] & b], "short": x["short"]}
        if "other_case" in x:
            o["other"] = x["other_case"]
        k = names[x["path"].lower()] = names.get(x["path"].lower(), 0) + 1
        if x["type"] == "file":
            o["size"] = x["size"]
            if k > 1:                                                  # opened by its name, which leads to the first
                o.pop("other", None)
            elif "open_error" in x or "read_error" in x:
                k = "open" if "open_error" in x else "read"
                o["errors"] = {k: WIN.get(x[k + "_error"], f"error {x[k + '_error']}")}
            else:
                o["sha256"] = x["sha256"]
        lines.append(o)
    for x in lines[1:]:
        if x["path"] in failed:
            x["errors"] = failed[x["path"]]
        elif x["type"] == "dir" and asked and x["path"] not in asked:
            x["unlisted"] = True                                       # the walk ended before it
    return lines


def whole(line, prefix):
    """The SHA-256 of the whole content of a view's line that has one hole, at its end; prefix(SHA-256, length) gives the bytes before it."""
    c, n = line["content"], line["size"]
    if not c.get("holes"):
        return c["sha256"]
    (at, length), *more = c["holes"]
    if more or at + length != n:
        return None
    h = hashlib.sha256(prefix(c["sha256"], at) if at else b"")
    for k in range(0, length, 1 << 20):
        h.update(bytes(min(1 << 20, length - k)))
    return h.hexdigest()


def as_view(catalog, seen, right, prefix):
    """The observation in the words of the right answer, where it says the same in other ones."""
    by = expect.grouped(right or [{}])
    used, out = {}, []
    for x in seen:
        x = dict(x)
        if "path" in x:
            if x["path"] not in by:                                    # half of a pair is no text, and a reader shows a sign for it
                x["path"] = x["path"].encode("utf-16", "surrogatepass").decode("utf-16", "replace")
            k = used[x["path"]] = used.get(x["path"], -1) + 1
            w = (by.get(x["path"]) or [{}])[k:k + 1] or [{}]
            w, name = w[0], x["path"].rsplit("/", 1)[1]
            short, other, sha = x.pop("short", None), x.pop("other", None), x.pop("sha256", None)
            if x.pop("unlisted", False) and w.get("errors"):
                x["errors"] = w["errors"]
            for k in ("mtime", "atime", "btime"):
                if x.get(k) and w.get(k) and not w[k].endswith("Z"):   # a local time of no known zone; the system's clock stood at UTC
                    x[k] = x[k].rstrip("Z")
            if short is not None and catalog == "fat":
                mine = w.get("fat:short_name")
                x["fat:short_name"] = short or (mine if mine and mine.lower() == name.lower() else name)   # Windows leaves it out where the long name is the short one
            if other is not None:
                mine = w.get(f"{catalog}:other_case_opens")
                x[f"{catalog}:other_case_opens"] = "ENOENT" if other else mine if mine in ("itself", "another") else "itself"
            if sha:
                c = w.get("content")
                x["content"] = c if c and sha == whole(w, prefix) else {"sha256": sha}
        out.append(x)
    return out


def finder(catalog, slug):
    """prefix(): the bytes before a hole, looked up on the disk by their hash."""
    def prefix(sha, n):
        import fixturelib as fl
        data = b"".join(fl.kept_content(fl.image_dir(catalog) / f"{slug}-img0.vhdx"))
        return next((data[k:k + n] for k in range(0, len(data), 512) if hashlib.sha256(data[k:k + n]).hexdigest() == sha), b"?")
    return prefix


def judged(top, catalog, slug, seen):
    """[(case or '-', what)] and what the observation does not have; None: no observation of these images."""
    m, view = manifest_of(top, catalog, slug)
    block = m["expect"]
    if seen is None and "disk" in view[0]:
        return []                                                      # a designer's listing, of no system
    if seen is None:
        return [(c or "-", t) for c, t in expect.judge(block, view, view if opened(view) else None)]
    if seen[0]["images"] != [i["sha256"] for i in m["images"]]:
        return None
    if not seen[0]["opens"]:
        return expect.judge(block, view, None) if "disk" in view[0] else [(c or "-", t) for c, t in expect.judge(block, view, None)]
    if "disk" in view[0]:
        return expect.judge(block, view, seen[1:])
    got = as_view(catalog, seen[1:], expect.answer(block, view, True), finder(catalog, slug))
    return [(c or "-", t) for c, t in expect.judge(block, view, got)]


def opened(view):
    head = expect.record(view[0])
    return not ("disk" in view[0] and "bytes" not in head) and head.get("state") not in expect.fl.UNOPENED


def take_disks(top, catalog, answers, plan, seen):
    """The writable open where Windows gives no read-only one, since the disk has a log to write back."""
    asked = {p["id"]: [[int(k) for k in x.split()] for x in p["ranges"].splitlines()] for p in map(json.loads, Path(plan).read_text(encoding="utf-8").splitlines())}
    for a in map(json.loads, Path(answers).read_text(encoding="utf-8-sig").splitlines()):
        slug = a["id"]
        if not slug.startswith(catalog + "-"):
            continue
        m, _ = manifest_of(top, catalog, slug)
        x = a["ro"] if a["ro"].get("open") == "ok" and a["ro"].get("attach") == "ok" else a["rw"]
        head = {"fixture": slug, "system": "Windows Server 2025 10.0.26100.32230", "images": [i["sha256"] for i in m["images"]], "opens": x.get("open") == "ok" and x.get("attach") == "ok"}
        lines = [head]
        if head["opens"]:
            lines.append({"disk": {"format": catalog, "bytes": x["bytes"], "sector_size": x["sector"]}})
            for at, got in zip(asked[slug], x["ranges"]):
                lines.append({"range": at, **({"errors": {"read": f"error {got['win32']}"}} if isinstance(got, dict) else {"sha256": got})})
        seen[slug] = lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("catalog")
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--own", action="store_true")
    ap.add_argument("--walk", nargs=2, metavar=("FIXTURE", "JSON"))
    ap.add_argument("--disks", nargs=2, metavar=("ANSWERS", "PLAN"))
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    top = root(a.catalog)
    file = top / "catalog" / a.catalog / "system-view.jsonl"
    seen = observations(file)
    if a.walk:
        slug, path = a.walk[0], Path(a.walk[1])
        head, beside = json.loads(path.read_text(encoding="utf-8-sig")), path.with_suffix(".jsonl")
        head = {**head, **head["result"]} if isinstance(head.get("result"), dict) else head
        m, _ = manifest_of(top, a.catalog, slug)
        up = bool(head["volume"]["mounted"])
        seen[slug] = [{"fixture": slug, "system": "Windows Server 2025 10.0.26100.32230", "images": [i["sha256"] for i in m["images"]], "opens": up}]
        if up:
            seen[slug] += walked(a.catalog, head, [json.loads(x) for x in beside.read_text(encoding="utf-8").splitlines()])
        write(file, seen)
        return 0
    if a.disks:
        take_disks(top, a.catalog, *a.disks, seen)
        write(file, seen)
        return 0
    allowed = {}
    ok = file.with_name("system-view-ok.tsv")
    for r in csv.DictReader(ok.open(encoding="utf-8", newline=""), delimiter="\t", quoting=csv.QUOTE_NONE) if ok.is_file() else []:
        allowed.setdefault(r["fixture"], []).append(r["what"])
    left = known = without = 0
    slugs = sorted(p.name[:-len(".manifest.json")] for p in (top / "images" / a.catalog).glob("*.manifest.json"))
    for slug in a.slugs or slugs:
        mine = None if a.own or not file.is_file() else seen.get(slug, [])
        found = judged(top, a.catalog, slug, mine) if mine != [] else None
        if found is None:
            without += 1
            found = [("-", "no observation of these images")]
        for case, what in found:
            if any(what == w or w.endswith("*") and what.startswith(w[:-1]) for w in allowed.get(slug, [])) and not a.own:
                known += 1
            else:
                left += 1
                print(slug, case, what, sep="\t")
    print(f"{a.catalog}: {len(a.slugs or slugs)} disks, {without} without an observation, {left} difference(s), {known} more in {ok.name}")
    return 1 if left and not a.own else 0


if __name__ == "__main__":
    sys.exit(main())
