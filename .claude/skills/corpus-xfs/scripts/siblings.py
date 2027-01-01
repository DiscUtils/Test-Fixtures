#!/usr/bin/env python3
"""The proofs of the valid cases: which careless reader fails on a case, and where the same reader is right though its changed line runs.

Usage (from the repository root, on Windows or in WSL as root):
  python .claude/skills/corpus-xfs/scripts/siblings.py survey [-j N] [SLUG...]   every reader of wrong-readers.py on every case of the images; kept in
                                                                                 .corpus-work/xfs/siblings/SLUG.json (a new build is read again)
  python .claude/skills/corpus-xfs/scripts/siblings.py show CASE...              the readers that fail on a case, with their siblings
  python .claude/skills/corpus-xfs/scripts/siblings.py table                     catalog/xfs/siblings.tsv, from the readers that the designs' `shows` name, and
                                                                                 proof-kinds.tsv, a line for each case of an image
A sibling is the nearest case folder where the changed line of the reader runs (its lines in the right reader are watched) and nothing comes out wrong:
the one whose volume and folder share the most facts of the tally with the failing one. For a reader of the log, whose lines run for the whole volume, it
is an image whose replay it gets right as a whole, or a folder of the same image; for a question about the whole volume (VOLUME_READERS) it is an image.
Kinds: `too strict` (the reader is one of REFUSES: it refuses what Linux reads), `other data` (it shows, loses or fails to find something, because it reads
wrongly); these two are proofs. No proof: `no sibling`, `judged` (the mistake is described and no reader has it), `nothing differs` (no reader of files can
go wrong), `Linux refuses`.
Exit 1 when a named reader has no sibling, or fails nowhere in the case."""
import argparse
import ast
import collections
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
ROOT = HERE.parents[4]
KEPT = ROOT / ".corpus-work/xfs/siblings"
TABLE, KINDS = ROOT / "catalog/xfs/siblings.tsv", ROOT / "catalog/xfs/proof-kinds.tsv"
sys.path.insert(0, str(ROOT / "tools/corpus/common"))
import casebook  # noqa: E402
spec = importlib.util.spec_from_file_location("wrong_readers", HERE.with_name("wrong-readers.py"))
wr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wr)
ALL = {**wr.READERS, **wr.RIGHT_READERS, **wr.LOG_READERS, **wr.VOLUME_READERS}
TOLD = {"flags-in-a-row": lambda o: o.get("flags"), "special-is-file": lambda o: o.get("type") in ("chardev", "blockdev", "fifo", "socket"),
        "link-header": lambda o: o.get("type") == "symlink" and o.get("size", 0) > 900,   # in a block, with a header or without
        **{n: lambda o: any(k.startswith(b"system.posix_acl") for k in o.get("xattrs") or ()) for n in ("acl-as-in-memory", "acl-no-names", "acl-no-default")},
        "folder-short": lambda o: o.get("type") == "dir",
        "rtstart": lambda o: "realtime" in (o.get("flags") or ())}   # the changed line of these is a table or stands in a branch: it counts where its answer is used

ALWAYS = {"list-first-block", "state-in-data"}   # the changed line stands in a branch: a tree of one block, a log on the same disk, is the form where it does no harm


def right_text():
    return (wr.COMMON / "xfs_disk.py").read_text(encoding="utf-8") + wr.READ + wr.CHECKS.read_text(encoding="utf-8").split('"""', 2)[2]


def lines_of(text):
    """{reader: the lines of the right reader whose statement it changes}."""
    spans = []
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, ast.stmt) and not isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            body = getattr(n, "body", None)
            spans.append((n.lineno, body[0].lineno - 1 if body else n.end_lineno))
    out = {}
    for name, (_, patches, *_) in ALL.items():
        got = set()
        for old, _ in patches:
            at = text.index(old)
            first = text.count("\n", 0, at + len(old) - len(old.lstrip())) + 1
            a = max((s for s in spans if s[0] <= first <= max(s[1], s[0])), default=(first, first))
            got |= set(range(a[0], max(a) + 1))
        out[name] = got
    return out


class Watch:
    """The lines of one module that ran."""
    ID = 3

    def __init__(self, name, wanted):
        self.name, self.wanted, self.hit, mon = name, wanted, set(), sys.monitoring
        mon.use_tool_id(self.ID, "siblings")
        mon.register_callback(self.ID, mon.events.LINE, self.line)
        mon.set_events(self.ID, mon.events.LINE)

    def line(self, code, n):
        if code.co_filename == self.name and n in self.wanted:
            self.hit.add(n)
        return sys.monitoring.DISABLE

    def fresh(self):
        self.hit = set()
        sys.monitoring.restart_events()

    def close(self):
        sys.monitoring.set_events(self.ID, 0)
        sys.monitoring.free_tool_id(self.ID)


def stamp(slug):
    b = json.loads((ROOT / "images/xfs" / f"{slug}.manifest.json").read_text(encoding="utf-8"))
    return json.dumps(b, sort_keys=True)[:4000]


def mark(name):
    """What the reader is: a changed one is surveyed again, the others stay. (After a change of the right reader empty the folder.)"""
    return hashlib.sha256((repr(ALL[name][1]) + " told" * (name in TOLD or name in ALWAYS)).encode()).hexdigest()[:12]


def due(slug):
    """The readers that the kept survey of the image lacks."""
    p = KEPT / f"{slug}.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    return set(ALL) if d.get("stamp") != stamp(slug) else {n for n in ALL if d.get("of", {}).get(n) != mark(n)}


def survey(slugs):
    import fixturelib as fl
    import tally as tl
    text = right_text()
    lines, mods = lines_of(text), {}
    right, failed = wr.module(), 0
    for slug in slugs:
        design = json.loads((ROOT / "catalog/xfs/designs" / f"{slug}.json").read_text(encoding="utf-8"))
        cases = sorted({c for s in design["steps"] for c in s.get("case") or []} | set(design.get("shows") or {})
                       | set(re.findall(r"@(XFS-[A-Z]+-[A-Z0-9]+-[0-9]+)", " ".join((design.get("shows") or {}).values()))))
        work = Path(wr.WORK) / ("s-" + slug)
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        names, p = due(slug), KEPT / f"{slug}.json"
        for n in names - set(mods):
            mods[n] = wr.module(n)
        out = {} if len(names) == len(ALL) else {n: g for n, g in json.loads(p.read_text(encoding="utf-8"))["readers"].items() if n in ALL and n not in names}
        try:
            disks = wr.disks_of(slug, work, fl, tl)
            watch = Watch("right", set().union(*lines.values()))
            try:
                v = right.Volume(*disks)
                inodes, _ = {}, None
                whole = watch.hit
                wr.tree(right, v, v.sb["rootino"], inodes=inodes)
                folder = wr.folders_of(slug, fl)
                folders, seen, ran = {c: folder(c, inodes) for c in cases}, {}, {}
                folders = {c: f for c, f in folders.items() if f in inodes}
                for c, f in folders.items():
                    watch.fresh()
                    seen[c] = wr.tree(right, right.Volume(*disks), inodes[f], f)
                    ran[c] = watch.hit
                sure, strict = {}, {}
                if names & set(wr.RIGHT_READERS):
                    for c, f in folders.items():
                        watch.fresh()
                        sure[c] = wr.tree(right, right.Right(*disks, skip=wr.Loose(), mount=False), inodes[f], f)
                        strict[c] = watch.hit
                replayed = wr.replays(slug) or any(f"[{n}]" in t for t in (design.get("shows") or {}).values() for n in wr.LOG_READERS)
                if replayed and names & set(wr.LOG_READERS):
                    watch.fresh()
                    sound = wr.replayed_tree(right, disks, work)
                    log_ran = watch.hit
            finally:
                watch.close()
            asked = {}
            for name in sorted(names & set(wr.VOLUME_READERS)):
                what = wr.VOLUME_READERS[name][2]
                if what not in asked:
                    watch = Watch("right", set().union(*lines.values()))
                    try:
                        fresh = right.Volume(*disks)
                        watch.fresh()
                        asked[what] = wr.answer(right, fresh, name), watch.hit
                    finally:
                        watch.close()
                    if "error" in asked[what][0]:
                        print(f"siblings: {slug}: {what}: the right reader fails: {asked[what][0]}", flush=True)
                sound_, ran_ = asked[what]
                try:
                    k = wr.answers_differ(sound_, wr.answer(mods[name], mods[name].Volume(*disks), name))
                except Exception:  # noqa: BLE001
                    k = "too strict"
                if "error" not in sound_ and (k or ran_ & lines[name] or name in ALWAYS):
                    out[name] = {"image": k}
            for name in sorted(names & set(wr.RIGHT_READERS)):
                w = mods[name].Right(*disks, skip=wr.Loose(), mount=False)
                out[name] = {}
                for c, f in folders.items():
                    k = wr.tree_outcome(sure[c], wr.tree(mods[name], w, inodes[f], f))
                    if k or (any(TOLD[name](o) for o in sure[c].values()) if name in TOLD else strict[c] & lines[name]):
                        out[name][c] = k
            for name in sorted(names & set(wr.READERS)):
                m, got = mods[name], {}
                try:
                    w = m.Volume(*disks)
                except Exception:  # noqa: BLE001
                    w = None
                for c, f in folders.items():
                    r = any(TOLD[name](o) for o in seen[c].values()) if name in TOLD else bool(ran[c] & lines[name] or whole & lines[name] and not ran[c])
                    if name.startswith("root-is"):
                        r, k = True, "too strict" if w is None else wr.tree_outcome(seen[c], {q: o for q, o in wr.tree(m, w, w.sb["rootino"]).items() if q == f or q.startswith(f + b"/")})
                    else:
                        try:
                            k = "too strict" if w is None else wr.tree_outcome(seen[c], wr.tree(m, w, inodes[f], f))
                        except MemoryError:   # a wrong length on a disk of terabytes
                            k = "too strict"
                    if r or k:
                        got[c] = k
                out[name] = got
            for name in sorted(names & set(wr.LOG_READERS)) if replayed else ():
                if not log_ran & lines[name]:
                    continue
                w = wr.replayed_tree(mods[name], disks, work)
                got = {c: wr.outcome(sound, w, folder(c, sound[0])) for c in cases}
                got["volume"] = wr.outcome(sound, w, "volume")
                got["all"] = "" if (sound[0], sound[1]) == (w[0], w[1]) else "differs"
                out[name] = got
            KEPT.mkdir(parents=True, exist_ok=True)
            tmp = KEPT / f"{slug}.tmp"
            tmp.write_text(json.dumps({"stamp": stamp(slug), "of": {n: mark(n) for n in ALL}, "readers": out}), encoding="utf-8")
            os.replace(tmp, KEPT / f"{slug}.json")
        except (Exception, SystemExit) as e:  # noqa: BLE001: the others go on, and the image has no survey, which `table` says
            failed += 1
            if os.environ.get("TRACE"):
                raise
            print(f"siblings: {slug}: {type(e).__name__}: {e}", flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return failed


def load():
    return {p.stem: json.loads(p.read_text(encoding="utf-8"))["readers"] for p in sorted(KEPT.glob("*.json")) if (ROOT / "images/xfs" / f"{p.stem}.manifest.json").is_file()}


FACTS = {}
FOLDERS = {}   # (image, case): its folder's path on that disk
ROWS = []      # names.tsv


def case_of(name, slug):
    """The case that a folder under /cases is, today: names.tsv, this image's row first."""
    if not ROWS:
        ROWS.extend(casebook.names(ROOT / "catalog/xfs"))
    mine = sorted((r for r in ROWS if r["old"] == name and r["new"] not in ("", "-")), key=lambda r: (r["new_image"] != slug, r["reason"].startswith("merged")))
    return mine[0]["new"] if mine else name


def facts(slug):
    """What the tally says of an image: ({fact: value} of the volume, {folder: {fact: value} of all that lies below}). A list, a time or a number of an
    object is no form, so only the fact counts and not its value."""
    if slug not in FACTS:
        d, vol, under = json.loads((ROOT / "images/xfs" / f"{slug}.tally.json").read_text(encoding="utf-8")), set(), collections.defaultdict(set)
        for image in d["images"]:
            vol |= {(k, v if isinstance(v, (str, bool)) or k.startswith("xfs:sb.") and k.endswith(("size", "count", "extsize", "start")) else None) for k, v in (image.get("volume") or {}).items()
                    if not k.startswith(("xfs:sb.uuid", "xfs:sb.fname", "xfs:sb.meta_uuid", "xfs:crc"))}
            for path, o in (image.get("objects") or {}).items():
                m = re.match(r"/cases/(XFS-[A-Z0-9-]+)", path)
                if m:
                    case = case_of(m.group(1), slug)
                    FOLDERS.setdefault((slug, case), m.group(0))
                    under[case] |= {(k, v if isinstance(v, bool) or isinstance(v, str) and "time" not in k else None) for k, v in o.items()}
        FACTS[slug] = vol, under
    return FACTS[slug]


def alike(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def sibling(data, slug, name, at=None):
    """(image, folder or answer) nearest to the failing one where the reader's line runs and nothing is wrong, or None. Near is what shares the most
    facts of the tally: of the volume, and of the folder when a folder failed."""
    whole = name in wr.LOG_READERS or name in wr.VOLUME_READERS
    key = "all" if name in wr.LOG_READERS else "image"
    vol, under = facts(slug)
    best = []
    for s in data:
        got = data[s].get(name, {})
        if whole and got.get(key) == "" and s != slug:
            best.append((-alike(vol, facts(s)[0]), s, "the whole replay" if key == "all" else wr.VOLUME_READERS[name][2]))
        elif not whole or s == slug and name in wr.LOG_READERS:   # folders of one replayed image stand beside each other
            v = alike(vol, facts(s)[0])
            for c, k in got.items():
                if not k and c.startswith("XFS-") and c != at:
                    best.append((-v - alike(under.get(at, set()), facts(s)[1].get(c, set())) - (1 if whole else 0), s, FOLDERS.get((s, c), "/cases/" + c)))
    return min(best)[1:] if best else None


def named():
    """(slug, case, [reader, place]) of the designs' shows lines."""
    for p in sorted((ROOT / "catalog/xfs/designs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        for c, t in (d.get("shows") or {}).items():
            m = re.match(r"\[([A-Za-z0-9_|@-]+)\] ", t)
            for n in m.group(1).split("|") if m else ():
                name, _, at = n.partition("@")
                yield p.stem, c, name, at or ("image" if name in wr.VOLUME_READERS else c)


def table():
    data, rows, bad = load(), collections.defaultdict(list), []
    for slug, case, name, at in named():
        kind = wr.kind_of(name, data.get(slug, {}).get(name, {}).get(at))
        if slug not in data or name in wr.STORED:
            bad.append(f"{slug} {case} [{name}]: " + ("no survey" if slug not in data else "compares what is stored, and is no reader"))
        elif not kind:
            bad.append(f"{slug} {case} [{name}]: nothing comes out wrong")
        else:
            rows[slug, name, kind, at].append(case)
    out, proof = ["image\tmistake\tcases\tkind\tsibling\tholds"], {}
    for (slug, name, kind, at), cases in sorted(rows.items()):
        s = sibling(data, slug, name, at if at.startswith("XFS-") else None)
        if s is None:
            bad.append(f"{slug} [{name}]: no sibling ({' '.join(sorted(cases))})")
        for c in cases:   # one that proves counts before one that does not
            if (slug, c) not in proof or s and proof[slug, c][1] == "no sibling":
                proof[slug, c] = name, kind if s else "no sibling"
        out.append("\t".join([slug, name, " ".join(sorted(cases)), kind, *(s or ("-", "-"))]))
    TABLE.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    lines = []
    for p in sorted((ROOT / "catalog/xfs/designs").glob("*.json")):
        d = json.loads(p.read_text(encoding="utf-8")) if "-val-" in p.stem else {}
        for c, text in sorted((d.get("shows") or {}).items()):
            none = "nothing differs" if text.startswith("nothing differs") else "Linux refuses" if d.get("refuses") else "judged"
            lines.append((p.stem, c, *proof.get((p.stem, c), ("-", none))))
    KINDS.write_text("".join("\t".join(x) + "\n" for x in [("image", "case", "mistake", "kind"), *lines]), encoding="utf-8", newline="\n")
    print(f"proof-kinds: {len(lines)} lines, {dict(collections.Counter(x[3] for x in lines).most_common())}")
    count = collections.Counter(k for (_, _, k, _), cs in rows.items() for _ in cs)
    print("\n".join(bad))
    print(f"siblings: {len(out) - 1} rows, {dict(count)}, {len(bad)} without a proof")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("survey", "show", "table"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("-j", type=int, default=1)
    a = ap.parse_args()
    if a.what == "table":
        return table()
    if a.what == "show":
        data = load()
        for c in a.names:
            for slug in data:
                for name, got in data[slug].items():
                    if got.get(c):
                        s = sibling(data, slug, name, c)
                        print(c, slug, name, wr.kind_of(name, got[c]), "sibling " + " ".join(s) if s else "no sibling", sep="\t")
        return 0
    if os.name == "nt":
        return subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "--cd", str(ROOT), "-e", "nice", "-n", "19", "python3", HERE.relative_to(ROOT).as_posix(), *sys.argv[1:]],
                              stdout=sys.stdout, stderr=sys.stderr, creationflags=subprocess.CREATE_NO_WINDOW).returncode
    slugs = a.names or [p.stem for p in sorted((ROOT / "catalog/xfs/designs").glob("*.json")) if "-val-" in p.stem and (ROOT / "images/xfs" / f"{p.stem}.manifest.json").is_file()]
    todo = [s for s in slugs if due(s)]
    if a.j > 1 and len(todo) > 1:
        kids = [subprocess.Popen([sys.executable, str(HERE), "survey", *todo[k::a.j]]) for k in range(min(a.j, len(todo)))]
        return max(k.wait() for k in kids)
    return 1 if survey(todo) else 0


if __name__ == "__main__":
    sys.exit(main())
