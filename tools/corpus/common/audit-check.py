#!/usr/bin/env python3
"""Check, group and count one wave of adversarial auditors' findings (corpus-audit).

Usage, from the repository root:
    python tools/corpus/common/audit-check.py --fs <fs> --wave <n> [--batch 15] [--repo-root .]
        [--src-root "${CORPUS_SRC:-$HOME/.cache/corpus-src}"]
    python tools/corpus/common/audit-check.py --fs <fs> --wave <n> --stats [--repo-root .]
    --verbose: print the detail lines (dropped reasons in check mode; the full numbers in stats mode); by default they go to
    wave-<n>/dropped-reasons.txt and wave-<n>/stats.txt and the output is the summary line.

Python 3.9+, stdlib only.

Check mode reads every <auditor>/findings.jsonl of .corpus-work/<fs>/audit/wave-<n>/ (auditors without DONE are listed and skipped)
and checks each finding by script, before any judge sees it:
  - it parses and has the keys of its kind (`wrong`, `missing` or `silent`; see the auditor brief);
  - `record` exists in the catalog (required for `wrong`), and `catalog_says` occurs in that record (whitespace and case ignored);
  - `source` (`tree:path:line` or `tree:path:first-last`) names a file of a source in sources.json, and `quote` occurs in those lines,
    three lines of slack either side (whitespace ignored; no ellipsis).
  - the quote has at least 8 characters and a word of three letters or more (a brace or comment marker matches anywhere), and the record is not retired.
A finding that fails is dropped with its reason. The rest are grouped: `wrong` and `silent` by record and top-level field, `missing` by
source file and cited first line. Writes checked.jsonl (every finding with id, status, reason, group), groups.jsonl (one line per
group with its findings), judge/batch-<j>.jsonl (balanced batches of at most --batch groups) and judge/second-batch.jsonl (10% of
the groups, at least 5, drawn from the wave's seed, for the blind second judge, who writes judge/second-verdicts.jsonl). Each
auditor's examined.tsv is compared with its material: an item not marked `all` is reported and goes back into the slice pool.

Stats mode adds the judges' answers, judge/verdicts-<j>.jsonl (`{"group", "verdict": "confirmed"|"rejected"|"spec-silent",
"severity": "major"|"minor"|null, "why", "evidence"}`), and prints the wave's numbers: findings raw, dropped by check, groups,
confirmed (major, minor), rejected, spec-silent; confirmed per auditor kind, lens, noise mode and error type; material examined in
full per auditor; the second judge's agreement; and, over twin pairs, the confirmed groups each twin found and both found, with the
Chapman estimate of confirmed problems in those slices that neither found. Appends the
line to .corpus-work/<fs>/audit/waves.tsv. Exit 1 while a group has no verdict.
"""
import argparse
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

MIN_QUOTE = 8  # a short code line is real evidence (`if (!journal)`); a brace or comment marker is not
SRC = re.compile(r"^([^:]+):(.+?):(\d+)(?:-(\d+))?$")
KEYS = {"wrong": ("record", "field", "catalog_says", "source", "quote", "problem", "test_impact"),
        "missing": ("source", "quote", "problem", "test_impact"),
        "silent": ("record", "source", "quote", "problem")}


def norm(s):
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def load_jsonl(p):
    out = []
    if p.exists():
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                out.append(json.loads(ln))
    return out


def source_roots(cat, src_root):
    sources = json.loads((cat / "sources.json").read_text(encoding="utf-8"))
    roots = {}
    for s in sources.get("sources", []):
        name = s.get("name")
        for ver in (s.get("tag"), s.get("version"), s.get("commit")):
            if name and ver and (src_root / name / str(ver)).is_dir():
                roots[name] = src_root / name / str(ver)
                break
    return roots


def check(a):
    repo, src_root = Path(a.repo_root).resolve(), Path(a.src_root)
    cat = repo / "catalog" / a.fs
    wave_dir = repo / ".corpus-work" / a.fs / "audit" / f"wave-{a.wave}"
    manifest = json.loads((wave_dir / "wave.json").read_text(encoding="utf-8"))
    records = {}
    for fn in ("cases.jsonl", "invariants.jsonl", "writer-recipes.jsonl", "ledger.jsonl"):
        for r in load_jsonl(cat / fn):
            records[r["id"]] = r
    roots = source_roots(cat, src_root)
    file_cache = {}
    checked, not_done = [], []
    listed = {au["auditor"] for au in manifest["auditors"]}
    for p in sorted(wave_dir.glob("*/findings.jsonl")):   # the noticed-lines unit writes into an auditor folder of its own
        if p.parent.name not in listed and p.parent.name != "judge":
            manifest["auditors"].append({"auditor": p.parent.name, "kind": "noticed", "lens": "noticed lines"})
    for au in manifest["auditors"]:
        d = wave_dir / au["auditor"]
        if not (d / "DONE").exists() and not (d.parent.parent / f"{d.parent.name}-{d.name}" / "DONE").exists():
            not_done.append(au["auditor"])
            continue
        for k, ln in enumerate((d / "findings.jsonl").read_text(encoding="utf-8").splitlines() if (d / "findings.jsonl").exists() else []):
            if not ln.strip():
                continue
            f = {"id": f"{au['auditor']}-{k + 1}", "auditor": au["auditor"], "auditor_kind": au["kind"], "lens": au["lens"]}
            reason = None
            try:
                f.update(json.loads(ln))
            except ValueError:
                reason = "not JSON"
            kind = f.get("kind")
            if not reason and kind not in KEYS:
                reason = f"kind {kind!r}"
            if not reason:
                miss = [x for x in KEYS[kind] if not f.get(x)]
                if miss:
                    reason = "missing " + ",".join(miss)
            rec = f.get("record")
            if not reason and rec and rec not in records:
                reason = f"no record {rec}"
            if not reason and rec and records[rec].get("status") == "retired":
                reason = "record retired"
            if not reason and kind == "wrong" and norm(f["catalog_says"]) not in norm(json.dumps(records[rec], ensure_ascii=False)):
                reason = "catalog_says not in record"
            if not reason:
                m = SRC.match(str(f["source"]).strip())
                if not m or m.group(1) not in roots:
                    reason = "source not tree:path:line of a source"
                else:
                    p = roots[m.group(1)] / m.group(2)
                    if p not in file_cache:
                        file_cache[p] = p.read_text(encoding="utf-8", errors="replace").split("\n") if p.is_file() else None
                    lines = file_cache[p]
                    if lines is None:
                        reason = "no such file"
                    else:
                        s, e = int(m.group(3)), int(m.group(4) or m.group(3))
                        window = norm(" ".join(lines[max(0, s - 4):e + 3]))
                        q = norm(f["quote"])
                        if not q or q not in window:  # a shortened quote never matches; a dump or comment may hold "..." itself
                            reason = "quote not at the cited lines"
                        elif len(q) < MIN_QUOTE or not re.search(r"[a-z_][a-z0-9_]{2,}", q):
                            reason = f"quote too short or without a word (under {MIN_QUOTE} characters)"
                        f["_file"], f["_line"] = f"{m.group(1)}:{m.group(2)}", s
            if reason:
                f["status"], f["reason"] = "dropped", reason
            else:
                f["status"] = "kept"
                if kind == "missing":  # the same cited line; judges mark other duplicates
                    f["group"] = f"missing|{f['_file']}|{f['_line']}"
                else:
                    field = re.split(r"[.\[]", str(f.get("field") or "-"))[0]
                    f["group"] = f"{kind}|{rec}|{field}"
            f.pop("_file", None)
            f.pop("_line", None)
            checked.append(f)
    # `missing` findings within NEAR lines of each other in one file are one claim (wave 2: recovery.c:540 and :542 were judged
    # apart, one major and one minor)
    NEAR = 5
    by_file = defaultdict(list)
    for f in checked:
        if f["status"] == "kept" and f["group"].startswith("missing|"):
            _, fl, ln = f["group"].rsplit("|", 2)
            by_file[fl].append((int(ln), f))
    for fl, items in by_file.items():
        items.sort(key=lambda x: x[0])
        head = None
        for ln, f in items:
            if head is None or ln - head > NEAR:
                head = ln
            f["group"] = f"missing|{fl}|{head}"
    groups = defaultdict(list)
    for f in checked:
        if f["status"] == "kept":
            groups[f["group"]].append(f)
    (wave_dir / "checked.jsonl").write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in checked), encoding="utf-8")
    glines = [{"group": g, "findings": fs} for g, fs in sorted(groups.items())]
    (wave_dir / "groups.jsonl").write_text("".join(json.dumps(g, ensure_ascii=False) + "\n" for g in glines), encoding="utf-8")
    jd = wave_dir / "judge"
    jd.mkdir(exist_ok=True)
    for old in jd.glob("batch-*.jsonl"):
        old.unlink()
    # Batches of about --batch groups. Related groups go to one judge, so one mechanism gets one ruling (wave 2: five QUOTA findings
    # resting on one claim went to three judges, who ruled them both ways): groups on records of one family (ID without its
    # number) and `missing` groups on one source file are kept together.
    def family(g):
        kind, rest = g["group"].split("|", 1)
        if kind == "missing":
            return "file:" + rest.rsplit("|", 1)[0]
        return "fam:" + re.sub(r"-[0-9]+$", "", rest.split("|", 1)[0])
    clusters = defaultdict(list)
    for g in glines:
        clusters[family(g)].append(g)
    nb = max(1, -(-len(glines) // a.batch))
    bins = [[] for _ in range(nb)]
    for c in sorted(clusters.values(), key=len, reverse=True):  # largest first, each to the emptiest batch
        min(bins, key=len).extend(c)
    for j, part in enumerate(bins):
        if part:
            (jd / f"batch-{j + 1}.jsonl").write_text("".join(json.dumps(g, ensure_ascii=False) + "\n" for g in part),
                                                    encoding="utf-8")
    # coverage: every item of an auditor's material must be in its examined.tsv as `all`
    counts_path = wave_dir.parent / "slices.tsv"
    counts = {}
    if counts_path.exists():
        for ln in counts_path.read_text(encoding="utf-8").splitlines()[1:]:
            k, c = ln.rsplit("\t", 1)
            counts[k] = int(c)
    short = []
    for au in manifest["auditors"]:
        if au["kind"] == "noticed":
            continue
        items = au.get("slices") or au.get("records") or []
        ex = {}
        p = wave_dir / au["auditor"] / "examined.tsv"
        if p.exists():
            for ln in p.read_text(encoding="utf-8").splitlines():
                parts = ln.split("\t")
                if len(parts) >= 2:
                    ex[parts[0].strip().strip("`")] = parts[1].strip().lower()
        done = [i for i in items if ex.get(i, "").startswith("all")]
        first = "covered" not in au  # return items to the pool once, however often the check runs
        au["covered"] = f"{len(done)}/{len(items)}"
        if len(done) < len(items):
            short.append(f"{au['auditor']} {len(items) - len(done)} of {len(items)}")
            for i in items:  # an item not examined in full goes back to the pool
                if first and i in counts and i not in done:
                    counts[i] = max(0, counts[i] - 1)
    if counts_path.exists():
        counts_path.write_text("slice\tattacked\n" + "".join(f"{k}\t{v}\n" for k, v in sorted(counts.items())), encoding="utf-8")
    (wave_dir / "wave.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    reasons = Counter(f["reason"] for f in checked if f["status"] == "dropped")
    print(f"wave {a.wave}: {len(checked)} findings from {len(manifest['auditors']) - len(not_done)} auditors; "
          f"{sum(reasons.values())} dropped by check; {len(glines)} groups in {nb if glines else 0} judge batches")
    rl = [f"  dropped {c}: {r}" for r, c in reasons.most_common()]
    (wave_dir / "dropped-reasons.txt").write_text("\n".join(rl) + "\n" if rl else "", encoding="utf-8")
    if rl and a.verbose:
        print("\n".join(rl))
    elif rl:
        print(f"dropped reasons in {wave_dir / 'dropped-reasons.txt'}")
    if not_done:
        print("not done (skipped): " + " ".join(not_done))
    if short:
        print("material not examined in full (items back in the pool): " + ", ".join(short))
    # the blind second judge's sample: 10% of the groups, at least 5, drawn from the wave's seed
    rng = random.Random(manifest["seed"])
    k = min(len(glines), max(5, -(-len(glines) // 10)))
    second = rng.sample(glines, k) if glines else []
    (jd / "second-batch.jsonl").write_text("".join(json.dumps(g, ensure_ascii=False) + "\n" for g in second), encoding="utf-8")
    print(f"second judge: {k} groups in judge/second-batch.jsonl; its answers go to judge/second-verdicts.jsonl")


def chapman(n1, n2, m):
    return (n1 + 1) * (n2 + 1) / (m + 1) - 1


def stats(a):
    repo = Path(a.repo_root).resolve()
    audit = repo / ".corpus-work" / a.fs / "audit"
    wave_dir = audit / f"wave-{a.wave}"
    manifest = json.loads((wave_dir / "wave.json").read_text(encoding="utf-8"))
    checked = load_jsonl(wave_dir / "checked.jsonl")
    groups = {g["group"]: g for g in load_jsonl(wave_dir / "groups.jsonl")}
    verdicts = {}
    for p in sorted((wave_dir / "judge").glob("verdicts-*.jsonl")):
        if p.name.endswith(".first.jsonl"):
            continue
        for v in load_jsonl(p):
            verdicts[v["group"]] = v
    verdicts = {g: v for g, v in verdicts.items() if g in groups}  # rulings on groups a later check no longer has are ignored
    missing = [g for g in groups if g not in verdicts]
    conf = {g for g, v in verdicts.items() if v.get("verdict") == "confirmed"}
    sev = Counter(verdicts[g].get("severity") for g in conf)
    vc = Counter(v.get("verdict") for g, v in verdicts.items() if g in groups)
    by_kind, by_lens, found_by = Counter(), Counter(), defaultdict(set)
    for g in conf:
        auds = {f["auditor"] for f in groups[g]["findings"]}
        for f in groups[g]["findings"]:
            found_by[f["auditor"]].add(g)
        for k in {f["auditor_kind"] for f in groups[g]["findings"]}:
            by_kind[k] += 1
        for l in {f["lens"] for f in groups[g]["findings"]}:
            by_lens[l] += 1
    n1 = n2 = m = 0
    for au in manifest["auditors"]:
        if "twin_of" in au:
            A, B = found_by[au["twin_of"]], found_by[au["auditor"]]
            n1, n2, m = n1 + len(A), n2 + len(B), m + len(A & B)
    dropped = sum(1 for f in checked if f["status"] == "dropped")
    line = (f"wave {a.wave}\tauditors {len(manifest['auditors'])}\tfindings {len(checked)}\tdropped {dropped}\tgroups {len(groups)}\t"
            f"confirmed {len(conf)} (major {sev.get('major', 0)}, minor {sev.get('minor', 0)})\trejected {vc.get('rejected', 0)}\t"
            f"spec-silent {vc.get('spec-silent', 0)}\tunjudged {len(missing)}")
    det = []  # the detail lines: written to <wave>/stats.txt, printed with --verbose
    det.append(line.replace("\t", "; "))
    det.append("confirmed groups by auditor kind (a group found by both kinds counts in each): "
               + ", ".join(f"{k} {c}" for k, c in by_kind.most_common()))
    for l, c in by_lens.most_common():
        det.append(f"  lens {c}: {l}")
    # per noise mode: findings written, dropped by check, confirmed groups found (major), per auditor
    mode_of = {au["auditor"]: au.get("noise_mode", manifest.get("noise")) for au in manifest["auditors"]}
    per = defaultdict(lambda: [0, 0, 0, 0, 0])  # auditors, findings, dropped, confirmed, major
    for au, mode in mode_of.items():
        per[mode][0] += 1
        per[mode][3] += len(found_by[au])
        per[mode][4] += sum(1 for g in found_by[au] if verdicts[g].get("severity") == "major")
    for f in checked:
        per[mode_of[f["auditor"]]][1] += 1
        per[mode_of[f["auditor"]]][2] += f["status"] == "dropped"
    for mode, (n, fi, dr, co, ma) in sorted(per.items()):
        det.append(f"noise {mode}: {n} auditors, {fi} findings ({dr} dropped by check), {co} confirmed ({ma} major) summed over its "
                   f"auditors (a group two of them found counts twice), {co / n:.1f} confirmed per auditor")
    cov = [au.get("covered") for au in manifest["auditors"] if au.get("covered")]
    if cov:
        det.append("material examined in full: " + ", ".join(f"{au['auditor']} {au['covered']}" for au in manifest["auditors"]
                                                              if au.get("covered")))
    # what kind of error, among confirmed groups; the skill maps each to the Phase 1 step that should have caught it
    et = Counter((verdicts[g].get("error_type") or "?", verdicts[g].get("severity")) for g in conf)
    if et:
        det.append("confirmed by error type: " + ", ".join(f"{t} {s} {c}" for (t, s), c in sorted(et.items())))
    # the blind second judge
    sv = {v["group"]: v for v in load_jsonl(wave_dir / "judge" / "second-verdicts.jsonl")}
    first = {}  # the first judges' rulings as made, if a third judge replaced some (verdicts-<j>.first.jsonl)
    for p in sorted((wave_dir / "judge").glob("verdicts-*.first.jsonl")):
        for v in load_jsonl(p):
            first[v["group"]] = v
    if sv and first:
        same_first = sum(1 for g, v in sv.items() if g in first and
                         (v.get("verdict"), v.get("severity")) == (first[g].get("verdict"), first[g].get("severity")))
        det.append(f"second judge against the first rulings as made: same verdict and severity {same_first}/{len(sv)}")
    if sv:
        agree = sum(1 for g, v in sv.items() if g in verdicts and
                    (v.get("verdict"), v.get("severity")) == (verdicts[g].get("verdict"), verdicts[g].get("severity")))
        same_verdict = sum(1 for g, v in sv.items() if g in verdicts and v.get("verdict") == verdicts[g].get("verdict"))
        differ = [g for g, v in sv.items() if g in verdicts and
                  (v.get("verdict"), v.get("severity")) != (verdicts[g].get("verdict"), verdicts[g].get("severity"))]
        det.append(f"second judge: same verdict {same_verdict}/{len(sv)}, same verdict and severity {agree}/{len(sv)}"
                   + (f"; a third judge rules on {', '.join(differ)}" if differ else ""))
        if differ:
            print(f"a third judge rules on {', '.join(differ)}")
        line += f"\tsecond {same_verdict}/{len(sv)}"
    if n1 or n2:
        est = chapman(n1, n2, m)
        union = n1 + n2 - m
        det.append(f"twins: first twin {n1}, second twin {n2}, both {m}; estimated confirmed problems in the twins' slices {est:.1f}, "
                   f"of which neither found about {max(0.0, est - union):.1f}")
        line += f"\ttwins {n1}/{n2}/{m}\tmissed-est {max(0.0, est - union):.1f}"
    (wave_dir / "stats.txt").write_text("\n".join(det) + "\n", encoding="utf-8")
    if a.verbose:
        print("\n".join(det))
    else:
        print(line.replace("\t", "; ") + f"; details in {wave_dir / 'stats.txt'}")
    if not missing:
        wt = audit / "waves.tsv"
        old = [l for l in (wt.read_text(encoding="utf-8").splitlines() if wt.exists() else []) if not l.startswith(f"wave {a.wave}\t")]
        wt.write_text("\n".join(old + [line]) + "\n", encoding="utf-8")
    else:
        print(f"{len(missing)} group(s) without a verdict")
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fs", required=True)
    ap.add_argument("--wave", type=int, required=True)
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--batch", type=int, default=15)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--src-root", default=os.environ.get("CORPUS_SRC", str(Path.home() / ".cache/corpus-src")))
    a = ap.parse_args()
    (stats if a.stats else check)(a)


if __name__ == "__main__":
    main()
