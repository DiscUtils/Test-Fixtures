#!/usr/bin/env python3
"""Seed one wave of adversarial auditors for a catalog (corpus-audit): slices, starting points and one brief per auditor.

Usage, from the repository root:
    python tools/corpus/common/audit-seed.py --fs <fs> --wave <n> --auditors <k> [--seed <int>] [--twins F]
        [--record-share 0.3] [--lines-per-auditor 2500] [--slice-lines 1500] [--records-per-auditor 25]
        [--first-match REGEX] [--skip-list FILE] [--records-match REGEX] [--sources-match REGEX]   (a targeted wave on chosen areas)
        [--records-first FILE]   (record IDs the record auditors get before the random ones)
        [--noise none|name] [--model sonnet]
        [--include-skipped] [--repo-root .] [--src-root "${CORPUS_SRC:-$HOME/.cache/corpus-src}"]
        [--template .claude/skills/corpus-audit/auditor-brief.md]

Python 3.9+, stdlib only; runs coverage.py once (git sources need git).

Two kinds of auditor:
  source  gets slices of the sources: every file coverage.py lists for the catalog (not the ones only in sources-skipped.tsv unless
          --include-skipped; not build-system files or files under --min-file-lines), cut into slices of at most --slice-lines lines
          (at numbered headings for document sources, at blank lines for code), and asked what in them the catalog gets wrong or
          lacks. Slices no wave has attacked come first, then those attacked least (.corpus-work/<fs>/audit/slices.tsv keeps the count), so waves
          spread over the sources before they repeat; among equals, the slices the catalog cites most (citations over the square root
          of the slice's length), with the authority
          source (sources.json `authority`) counted double. Uncited slices of a definition-only source (one with its own
          `authority` entry, such as an RFC cited for one checksum) are left out. Once every slice was attacked, the authority's
          slices count as attacked only every --authority-passes (default 3) times, so they lead again with new lenses. The counts carry
          over when --slice-lines changes. Slice size is measured
          in reading lines of 40 characters, so a specification of long paragraphs is cut as finely as code.
  records gets --records-per-auditor live records drawn at random from cases, invariants and writer recipes, and asked to prove each
          wrong from the sources. --record-share of the auditors are of this kind.
--twins (default 0.2 in wave 1, 0 later; SI-096) of the source auditors are twins: they get exactly the slices of another auditor of the wave, with a different starting point.
How often twins find the same problem estimates how much the auditors miss (audit-check.py --stats).

Starting points: every auditor gets a seeded random name (--noise name, the default; none gives the auditor ID), a lens (the angle it
attacks from) and a reading order. The noise passage was dropped (user, 2026-12-12, SI-096). Lens and order are
always given: they are the part of the starting point that does work.

Writes .corpus-work/<fs>/audit/wave-<n>/wave.json (the seed and every auditor's assignment) and, per auditor,
.corpus-work/<fs>/audit/wave-<n>/<auditor>/brief.md from --template, whose {placeholders} are filled: {auditor} {name} {fs} {wave}
{lens} {order} {noise} {assignment} {folder} {kind_rules}. Also writes .corpus-work/<fs>/audit/index.tsv (one line per live
record: ID, scenario, build summary, pointers), which source auditors Grep instead of the record views, and for each record
auditor <auditor>/records.jsonl and <auditor>/packet/ (packets.py --excerpt-lines -1 --variation rows: its records with their anchor and
variation rows, no source excerpts, so it reads them in one turn, not one view each; SI-104). Refuses an existing wave folder. Exit 2 on bad input.
"""
import argparse
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path

NAMES = """Abel Ada Agnes Alma Amos Anna Arne Astrid Bao Bea Bjorn Carmen Cyrus Dagny Dara Edda Elias Emeka Enzo Esther Ezra Farah
Femi Freya Gaspard Greta Hana Hiro Idris Ilse Ines Ivo Jonah Juno Kaito Kari Leif Lena Levi Lior Luca Mads Maren Mila Mina Nadia
Nils Noor Oda Omar Orla Pavel Pia Quinn Rafael Rhea Rumi Saga Selma Sigrid Soren Tariq Thea Tove Ulla Vera Wanjiru Yara Yusuf Zora""".split()

LENSES = [
    "a fuzzer author looking for the byte values the catalog never mentions",
    "a forensic examiner who meets volumes that were cut off, half-written or interrupted mid-update",
    "an implementer writing a second, independent reader from the catalog alone, who notices every claim that would mislead them",
    "the maintainer of the checker, who knows every problem it reports and repairs",
    "someone porting the reader to a big-endian machine, checking every size, offset, byte order and bit position",
    "a historian of the format, checking the version claims your material can settle (release notes, version checks, feature "
    "flags with their compat class) and leaving alone those it cannot",
    "an image-builder who must produce each case with the stated tools and options, and finds the steps that cannot work",
    "a reviewer who distrusts every boundary: zero, one, the maximum, one past the maximum, and the largest supported size",
    "someone who reads only the error paths: every check that rejects, warns, clamps or repairs",
    "someone who reads only the structure definitions and flag lists, field by field",
    "a writer of a competing implementation who knows where the official tools disagree with each other",
    "an engineer migrating old volumes, looking at upgrades, conversions, feature toggles and mixed-version states",
]

ORDERS = [
    "Read your material from the top down.",
    "Read your material from the bottom up: start with the last part and work backwards.",
    "Start in the middle of your material, work to the end, then go back to the start.",
    "Start with the definitions (structures, constants, flags, tables), then read the code or text that uses them.",
    "Start with the checks and error paths, then read what they protect.",
    "Start with whatever looks least important, and leave the obvious parts for last.",
]

HEADING_DOC = re.compile(r"^\s*\d+(\.\d+)*\.?\s+\S")


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


def source_roots(sources, src_root):
    roots = {}
    for s in sources.get("sources", []):
        name = s.get("name")
        for ver in (s.get("tag"), s.get("version"), s.get("commit")):
            if name and ver and (src_root / name / str(ver)).is_dir():
                roots[name] = (src_root / name / str(ver), s.get("kind"))
                break
    return roots


LINE_CHARS = 40  # a "line" of reading: long paragraph lines (a specification) count as several


def weight(lines):
    return sum(max(1.0, len(ln) / LINE_CHARS) for ln in lines)


def cut(lines, limit, document):
    """Split a file's lines into (start, end) 1-based slices of at most `limit` reading lines (weight), at headings or blank
    lines: a specification of long paragraph lines is cut as finely as code of the same length in characters."""
    out, start, n = [], 1, len(lines)
    while start <= n:
        end, w = start - 1, 0.0
        while end < n and (w + max(1.0, len(lines[end]) / LINE_CHARS) <= limit or end < start):
            w += max(1.0, len(lines[end]) / LINE_CHARS)
            end += 1
        if end < n:
            half = start + (end - start) // 2
            for i in range(end, half, -1):
                ln = lines[i - 1]
                if (document and HEADING_DOC.match(ln)) or (not document and not ln.strip()):
                    end = i - 1 if document else i
                    break
        out.append((start, end))
        start = end + 1
    return out


def coverage_files(repo, fs, src_root, include_skipped):
    rep = repo / ".corpus-work" / fs / "audit" / "coverage.tsv"
    rep.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([sys.executable, "-X", "utf8", str(Path(__file__).resolve().parent / "coverage.py"), "--fs", fs,
                        "--repo-root", str(repo), "--src-root", str(src_root), "--report-out", str(rep)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not rep.exists():
        die("coverage.py wrote no report:\n" + p.stderr[-2000:])
    files = []
    for ln in rep.read_text(encoding="utf-8").splitlines()[1:]:
        tree, path, status = ln.split("\t")
        if "skipped" in status.split(",") and not include_skipped:
            continue
        if BUILD_FILE.search(path.rsplit("/", 1)[-1]):
            continue
        files.append((tree, path))
    return files


BUILD_FILE = re.compile(r"^(Android\.bp|Android\.mk|Makefile.*|.*\.am|.*\.mk|CMakeLists\.txt|configure.*|Kconfig.*|.*\.gitignore|"
                        r".*\.results?|.*\.expect.*|.*\.cfg|.*\.mod)$", re.I)


PTR = re.compile(r"(?:\b([a-z0-9][\w.-]*):)?((?:[\w.+-]+/)*[\w.+-]+\.\w+):(\d+)")


def cited_lines(cat):
    """path -> [(tree or None, line)] for every `[tree:]path:line` pointer in the catalog's records."""
    out = {}
    for fn in ("cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl", "ledger.jsonl"):
        p = cat / fn
        if p.exists():
            for tree, path, line in PTR.findall(p.read_text(encoding="utf-8")):
                out.setdefault(path, []).append((tree or None, int(line)))
    return out


def write_view(cat, view):
    """One pretty-printed file per live record, so auditors without a shell can Grep and Read a record whole."""
    view.mkdir(parents=True, exist_ok=True)
    for old in view.glob("*.json"):
        old.unlink()
    n = 0
    for fn in ("cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl", "ledger.jsonl"):
        p = cat / fn
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                if r.get("status") != "retired":
                    (view / f"{r['id']}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
                    n += 1
    return n


def summary(r):
    """One short build summary per route: the writer and its options, or the edited fields with offsets."""
    out = []
    routes = r.get("build") or []
    for b in (routes if isinstance(routes, list) else [routes]):      # one route or a list of routes
        if not isinstance(b, dict):
            continue
        if b.get("by") == "field-edit":
            ed = b.get("edits") or []
            out.append("edit " + str(b.get("base", "?"))[:30] + ": " + ", ".join(
                f"{e.get('field', '?')}@{e.get('offset', '?')}" for e in ed[:3]) + (" ..." if len(ed) > 3 else ""))
        else:
            out.append(f"{b.get('writer') or b.get('by', '?')} {' '.join(map(str, b.get('options') or []))}".strip())
    return "; ".join(out)[:160]


def write_index(cat, path):
    """One line per live record (ID, scenario, build summary, first pointers): source auditors Grep this, not the views."""
    rows = []
    for fn in ("cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl", "ledger.jsonl"):
        p = cat / fn
        if not p.exists():
            continue
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                if r.get("status") != "retired":
                    ptr = r.get("pointers") or []
                    ptr = ptr if isinstance(ptr, list) else [ptr]
                    cells = [r["id"], r.get("scenario") or r.get("rule") or r.get("summary") or "", summary(r),
                             " ".join(str(x) for x in ptr[:2])]
                    rows.append("\t".join(re.sub(r"\s+", " ", str(c)) for c in cells))
    path.write_text("id\tscenario\tbuild\tpointers\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return len(rows)


def record_packet(repo, src_root, fs, cat, ids, folder):
    """A record auditor's packet: its records with their anchor and variation rows, no source excerpts (packets.py)."""
    want, recs = set(ids), []
    for fn in ("cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl", "ledger.jsonl"):
        p = cat / fn
        if p.exists():
            recs += [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and json.loads(l).get("id") in want]
    rf = folder / "records.jsonl"
    rf.write_text("\n".join(recs) + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "packets.py"), "--fs", fs, "--records", str(rf),
                        "--out-dir", str(folder / "packet"), "--excerpt-lines", "-1", "--variation", "rows",
                        "--repo-root", str(repo), "--src-root", str(src_root)],
                       capture_output=True, text=True)
    return p.returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--wave", type=int, required=True)
    ap.add_argument("--auditors", type=int, required=True)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--twins", type=float)
    ap.add_argument("--record-share", type=float, default=0.3)
    ap.add_argument("--lines-per-auditor", type=int, default=2500)
    ap.add_argument("--slice-lines", type=int, default=1500)
    ap.add_argument("--min-file-lines", type=int, default=20)
    ap.add_argument("--authority-passes", type=int, default=3)
    ap.add_argument("--records-match", help="targeted wave: only record IDs matching this regex")
    ap.add_argument("--skip-list", help="TSV of `tree:path[:first-last]<TAB>reason`: uncited slices mostly inside these are left out")
    ap.add_argument("--first-match", help="source slices whose tree:path matches this regex come first among those never attacked")
    ap.add_argument("--sources-match", help="targeted wave: only source slices whose tree:path, or tree:path:first-last, matches this regex")
    ap.add_argument("--records-per-auditor", type=int, default=25)
    ap.add_argument("--records-first", help="file of record IDs, one per line, assigned before the random ones")
    ap.add_argument("--noise", choices=["none", "name"], default="name")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--include-skipped", action="store_true")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC", str(Path.home() / ".cache/corpus-src")))
    ap.add_argument("--template", default=".claude/skills/corpus-audit/auditor-brief.md")
    a = ap.parse_args()

    repo, src_root = Path(a.repo_root).resolve(), Path(a.src_root)
    cat = repo / "catalog" / a.fs
    work = repo / ".corpus-work" / a.fs / "audit"
    wave_dir = work / f"wave-{a.wave}"
    if wave_dir.exists():
        die(f"{wave_dir} exists; waves are not reseeded")
    tpl_path = repo / a.template
    if not tpl_path.exists():
        die(f"no template {tpl_path}")
    if a.twins is None:
        a.twins = 0.2 if a.wave == 1 else 0.0   # twins in the first wave only (SI-096)

    seed = a.seed if a.seed is not None else random.SystemRandom().randrange(1 << 31)
    rng = random.Random(seed)
    sources = json.loads((cat / "sources.json").read_text(encoding="utf-8"))
    roots = source_roots(sources, src_root)

    # slices of the sources, least attacked first
    counts_path = work / "slices.tsv"
    counts = {}
    if counts_path.exists():
        for ln in counts_path.read_text(encoding="utf-8").splitlines()[1:]:
            k, c = ln.rsplit("\t", 1)
            counts[k] = int(c)
    stored, spans = dict(counts), {}
    for k, c in counts.items():
        f, r = k.rsplit(":", 1)
        spans.setdefault(f, []).append((*map(int, r.split("-")), c))
    by_file = []
    for tree, path in coverage_files(repo, a.fs, src_root, a.include_skipped):
        if tree not in roots:
            continue
        root, kind = roots[tree]
        f = root / path
        if not f.is_file():
            continue
        lines = f.read_text(encoding="utf-8", errors="replace").removesuffix("\n").split("\n")  # as Read and grep count: splitlines() also breaks at the form feeds of a PDF text
        if len(lines) < a.min_file_lines:
            continue
        by_file.append([{"key": f"{tree}:{path}:{s}-{e}", "path": str(f), "lines": round(weight(lines[s - 1:e]))}
                        for s, e in cut(lines, a.slice_lines, kind == "document")])
    if not by_file:
        die("no source slices found; check --src-root and sources.json")
    # Relevance: how densely the catalog cites a slice, doubled for the format's authority source. Uncited slices of a
    # definition-only source (one with its own `authority` entry, e.g. an RFC cited for one checksum) are left out; other
    # uncited slices come last, the authority's before the rest. Order: least attacked, then most relevant.
    cites = cited_lines(cat)
    auth = (sources.get("authority") or {}).get("name")
    definition_only = {s["name"] for s in sources.get("sources", []) if s.get("authority")}
    rng.shuffle(by_file)
    skips = {}   # tree:path -> line ranges --skip-list leaves out
    for ln in Path(a.skip_list).read_text(encoding="utf-8").splitlines() if a.skip_list else []:
        k = ln.split("\t")[0]
        m = re.fullmatch(r"(.+):(\d+)-(\d+)", k)
        skips.setdefault(m[1] if m else k, []).append((int(m[2]), int(m[3])) if m else (1, 10**9))
    left_out, slices = 0, []
    src_re = re.compile(a.sources_match) if a.sources_match else None
    for f in by_file:
        for x in f:
            tree, path, rng_s = x["key"].split(":", 2)
            if src_re and not (src_re.search(f"{tree}:{path}") or src_re.search(x["key"])):
                continue
            s, e = map(int, rng_s.split("-"))
            n = sum(1 for (t, ln) in cites.get(path, ()) if s <= ln <= e and t in (None, tree))
            if not n and tree in definition_only:
                continue
            sk = skips.get(f"{tree}:{path}", ())   # a cited slice is never left out
            if not n and 2 * sum(any(fs <= ln <= fe for fs, fe in sk) for ln in range(s, e + 1)) > e - s + 1:
                left_out += 1
                continue
            if x["key"] not in stored:   # another --slice-lines than before: the count of most of its lines carries over
                per = sorted(sum(c for fs, fe, c in spans.get(f"{tree}:{path}", ()) if fs <= ln <= fe) for ln in range(s, e + 1))
                if per[len(per) // 2]:
                    counts[x["key"]] = per[len(per) // 2]
            x["cites"] = n
            # citations over the square root of the length: a heavily cited long slice beats a short page with a few pointers
            x["score"] = (n / x["lines"] ** 0.5 if n else (0.001 if tree == auth else 0)) * (2 if tree == auth else 1)
            slices.append(x)
    # the authority's slices are wanted --authority-passes times before other slices are attacked a second time
    # (once no slice is left that no wave attacked); --first-match puts sources first that the catalog does not cite, such as a format document
    first = re.compile(a.first_match) if a.first_match else None
    slices.sort(key=lambda x: (counts.get(x["key"], 0) > 0, not (first and first.search(x["key"].rsplit(":", 1)[0])),
                               (counts.get(x["key"], 0) // a.authority_passes) if x["key"].split(":", 1)[0] == auth
                               else counts.get(x["key"], 0), -x["score"]))

    # live records for record auditors
    records = []
    for fn in ("cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl"):
        p = cat / fn
        if p.exists():
            for ln in p.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    r = json.loads(ln)
                    if r.get("status") != "retired" and (not a.records_match or re.search(a.records_match, r["id"])):
                        records.append(r["id"])
    if not slices:
        die("no source slices left; check --sources-match")
    rng.shuffle(records)
    if a.records_first:
        first = [x.strip() for x in Path(a.records_first).read_text(encoding="utf-8").split() if x.strip()]
        led = cat / "ledger.jsonl"   # ledger lines are record views too: asked for by ID, never drawn at random
        asked = [json.loads(ln) for ln in (led.read_text(encoding="utf-8").splitlines() if led.exists() else []) if ln.strip()]
        unknown = [x for x in first if x not in set(records) | {r["id"] for r in asked if r.get("status") != "retired"}]
        if unknown:
            die(f"--records-first: not a live record: {' '.join(unknown[:5])}")
        records = list(dict.fromkeys(first)) + [x for x in records if x not in set(first)]

    n_rec = round(a.auditors * a.record_share) if records else 0
    n_src = a.auditors - n_rec
    n_twin = min(n_src // 2, round(n_src * a.twins))
    n_primary = n_src - n_twin
    names = rng.sample(NAMES, min(len(NAMES), a.auditors)) + [f"Auditor{i}" for i in range(max(0, a.auditors - len(NAMES)))]

    auditors, si, ri = [], 0, 0
    for i in range(n_primary):
        got, total = [], 0
        while total < a.lines_per_auditor and si < len(slices):
            got.append(slices[si])
            total += slices[si]["lines"]
            si += 1
        if not got:
            break
        auditors.append({"kind": "source", "slices": got})
    for i in range(min(n_twin, len(auditors))):
        auditors.append({"kind": "source", "slices": auditors[i]["slices"], "twin_of": i})
    n_rec += a.auditors - n_rec - len(auditors)  # slices ran out (a targeted wave): the rest attack records
    for i in range(n_rec):
        got = records[ri:ri + a.records_per_auditor]
        ri += a.records_per_auditor
        if not got:
            break
        auditors.append({"kind": "records", "records": got})

    view = work / "view"
    n_view = write_view(cat, view)
    index = work / "index.tsv"
    write_index(cat, index)
    attacked_before = sum(1 for x in slices if counts.get(x["key"], 0) > 0)
    tpl = tpl_path.read_text(encoding="utf-8")
    kind_rules = {
        "source": "You start from the sources. For each thing your material defines or decides that a reader of the format can meet "
                  "on disk (a field, flag, value, limit, layout, check, repair, version difference), find what the catalog says "
                  "about it (Grep the record index `{index}`, one line per live record, by name, offset or constant; open a record's view "
                  "`{view}/<ID>.json` only when its index line is a candidate) and report where the catalog is wrong or silent.",
        "records": "You start from the records. Read your packet first, all its files in one turn: `{folder}/packet/` holds your "
                   "records with their anchor and variation rows, in one or two files. Then, for each record, read the sources it points "
                   "to by line range (a few lines around each pointer first, more only where that does not settle it), the "
                   "trace section its build names (Grep `catalog/{fs}/traces/` for the heading, then read that section only), and "
                   "any others that decide the same thing, and try to prove it wrong: offsets, sizes, values, "
                   "versions, placement (case or invariant), writers, options and build steps, expected reader and checker "
                   "behaviour.",
    }
    wave_dir.mkdir(parents=True)
    manifest = {"fs": a.fs, "wave": a.wave, "seed": seed, "noise": a.noise,
                "model": a.model, "auditors": []}
    for i, au in enumerate(auditors):
        aid = f"a{i + 1:02d}"
        mode = au["mode"] = a.noise
        name = names[i] if mode != "none" else aid
        lens, order = rng.choice(LENSES), rng.choice(ORDERS)
        noise = ""
        if au["kind"] == "source":
            assignment = "Your material (source slices, `tree:path:first-last` and the file on disk):\n" + "\n".join(
                f"- `{x['key']}` ({x['path']})" for x in au["slices"])
            if "twin_of" in au:
                assignment += "\n\n(Another auditor has the same material; work independently.)"
        else:
            assignment = "Your records:\n" + "\n".join(f"- {r}" for r in au["records"])
        folder = wave_dir / aid
        folder.mkdir()
        if au["kind"] == "records" and not record_packet(repo, src_root, a.fs, cat, au["records"], folder):
            die(f"packets.py failed for {aid}")
        brief = tpl
        for k, v in {"auditor": aid, "name": name, "fs": a.fs, "wave": str(a.wave), "lens": lens, "order": order,
                     "noise": noise, "assignment": assignment, "folder": str(folder), "view": str(view),
                     "kind_rules": kind_rules[au["kind"]].replace("{view}", str(view)).replace("{index}", str(index))
                     .replace("{folder}", str(folder)).replace("{fs}", a.fs)}.items():
            brief = brief.replace("{" + k + "}", v)
        if not noise:
            brief = re.sub(r"<!-- noise -->.*?<!-- /noise -->\n?", "", brief, flags=re.S)
        (folder / "brief.md").write_text(brief, encoding="utf-8")
        entry = {"auditor": aid, "name": name, "noise_mode": mode, "kind": au["kind"], "lens": lens, "order": order, "model": a.model,
                 "brief": str(folder / "brief.md")}
        if au["kind"] == "source":
            entry["slices"] = [x["key"] for x in au["slices"]]
            if "twin_of" in au:
                entry["twin_of"] = f"a{au['twin_of'] + 1:02d}"
            for x in au["slices"]:
                counts[x["key"]] = counts.get(x["key"], 0) + 1
        else:
            entry["records"] = au["records"]
        manifest["auditors"].append(entry)
    (wave_dir / "wave.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    cut_now = {x["key"] for x in slices}   # slices of an older --slice-lines are replaced by this cut of the same file
    files_now = {k.rsplit(":", 1)[0] for k in cut_now}
    counts = {k: v for k, v in counts.items() if k in cut_now or k.rsplit(":", 1)[0] not in files_now}
    counts_path.write_text("slice\tattacked\n" + "".join(f"{k}\t{v}\n" for k, v in sorted(counts.items())), encoding="utf-8")
    if a.skip_list:
        print(f"{len(slices)} slices ({sum(1 for x in slices if x['cites'])} cited) after {left_out} left out by {a.skip_list}")
    print(f"wave {a.wave}: {len(manifest['auditors'])} auditors ({sum(1 for x in manifest['auditors'] if x['kind'] == 'source')} "
          f"source, {n_twin} of them twins; {sum(1 for x in manifest['auditors'] if x['kind'] == 'records')} records), seed {seed}; "
          f"{n_view} record views; slices attacked before this wave {attacked_before}/{len(slices)}, after it "
          f"{sum(1 for x in slices if counts.get(x['key'], 0) > 0)}; source lines {sum(x['lines'] for x in slices)}, "
          f"not yet assigned {sum(x['lines'] for x in slices if not counts.get(x['key']))}")


if __name__ == "__main__":
    main()
