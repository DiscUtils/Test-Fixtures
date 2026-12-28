#!/usr/bin/env python3
"""The scripts around the reader test of corpus-invariants ("Which rules stay"): compact lines in, a checked proposal out. Only `apply` changes records.

  prune.py --fs FS lines [--per 120] [--pilot 60]   DIR/lines-<k>.txt (live invariants, siblings by structure together) and DIR/pilot.txt
  prune.py --fs FS check LINES OUT                  every rule and break of LINES classified once in OUT, words known, targets live
  prune.py --fs FS agree LINES OUT1 OUT2            share of breaks two blind units class alike, and of breaks both keep or drop; lists the rest
  prune.py --fs FS families OUT...                  kept `write-only` and `no-effect` rules per structure: more than one is for the merging unit
  prune.py --fs FS proposal OUT...                  catalog/<fs>/prune-proposal.tsv and the counts per class
  prune.py --fs FS apply                            once the user has approved it: retires the rules, drops the breaks, writes catalog/<fs>/pruned.tsv and
                                                    DIR/elements.tsv (rule, old index, new index); then run relink-retired.py and lint-catalog.py --fix-symmetric
DIR is .corpus-work/<fs>/prune. OUT is TSV: ID, break (index, or `-` for the rule as a whole), class, stays|goes, reason, kept instead, structure.
A rule stays when one of its breaks stays. Exit 0 ok, 1 problems found, 2 bad input. Python 3.9+, stdlib only.
"""
import argparse, collections, json, re, sys
from pathlib import Path

CLASSES = ("reads-wrong", "unsafe", "gate", "write-only", "no-effect", "same-mistake")
aslist = lambda x: x if isinstance(x, list) else [x] if x else []
short = lambda s, n: re.sub(r"\s+", " ", str(s or ""))[:n]


def live(fs):
    rows = (json.loads(l) for l in open(f"catalog/{fs}/invariants.jsonl", encoding="utf-8") if l.strip())
    return {r["id"]: r for r in rows if r.get("status") != "retired"}


def struct(r):
    e = [e for b in aslist(r.get("break")) for e in b.get("edits") or []]
    text = str(e[0].get("structure", "")) if e else ""
    m = re.search(r"[a-z]\w*_\w+", text)
    return m[0] if m else re.sub(r"\W+", " ", text).strip().lower()[:24]


def line(r):
    out = [f"## {r['id']}  {short(r.get('rule'), 400)}"]
    for n, b in enumerate(aslist(r.get("break"))):
        ed = "; ".join(f"{short(e.get('structure'), 60)} . {short(e.get('field'), 40)} = {short(e.get('value'), 60)}" for e in (b.get("edits") or [])[:4])
        out.append(f"  {n}: {ed or short(b.get('how'), 160)} [checksum {b.get('checksum')}]" + (f" -- {short(b.get('how'), 160)}" if ed else ""))
    x = r.get("expected") or {}
    acts = lambda k, t: "; ".join(f"{e.get(t)} {e.get('action')}" + (f" ({short(e.get('problem') or e.get('depends_on') or e.get('exercises'), 50)})"
                                  if e.get("problem") or e.get("depends_on") or e.get("exercises") else "") for e in aslist(x.get(k)) if isinstance(e, dict))
    out.append(f"  reader: {acts('reader', 'path')[:350]} | checker: {acts('checker', 'tool')[:200]}")
    return "\n".join(out) + "\n"


def load(p):
    rows = []
    for l in open(p, encoding="utf-8"):
        if l.strip() and not l.startswith(("#", "ID\t")):
            c = [x.strip() for x in l.rstrip("\r\n").split("\t")]
            rows.append(c + [""] * (7 - len(c)))
    return rows


def ids(p):
    return re.findall(r"^## (\S+)", Path(p).read_text(encoding="utf-8"), re.M)


def problems(rows, want, L):
    bad, seen = [], collections.Counter((r[0], r[1]) for r in rows)
    need = {(i, k) for i in want for k in ["-", *map(str, range(len(aslist(L[i].get("break")))))]}
    bad += [f"missing: {i} {k}" for i, k in sorted(need - set(seen))] + [f"not asked for: {i} {k}" for i, k in sorted(set(seen) - need)]
    bad += [f"twice: {i} {k}" for (i, k), n in seen.items() if n > 1]
    stay = {r[0] for r in rows if r[1] != "-" and r[3] == "stays"}
    for i, k, c, v, why, inst, st in rows:
        if c not in CLASSES: bad.append(f"{i} {k}: class {c!r}")
        if v not in ("stays", "goes"): bad.append(f"{i} {k}: verdict {v!r}")
        if not why: bad.append(f"{i} {k}: no reason")
        if k == "-" and i in L and aslist(L[i].get("break")) and (v == "stays") != (i in stay): bad.append(f"{i}: the rule {v}, its breaks say otherwise")
        if v == "goes" and c in ("reads-wrong", "unsafe", "gate"): bad.append(f"{i} {k}: {c} stays by definition; a repeat is same-mistake")
        if c == "same-mistake" and v == "stays" and k != "-": bad.append(f"{i} {k}: same-mistake goes")
        if v == "goes" and c == "same-mistake" and not inst: bad.append(f"{i} {k}: names nothing kept instead")
        t = re.search(r"[A-Z0-9]+-INV-[A-Z0-9-]+-\d+", inst)
        if t and t[0] not in L: bad.append(f"{i} {k}: kept instead {t[0]} is not live")
        if t and t[0] in {r[0] for r in rows} and t[0] not in stay: bad.append(f"{i} {k}: kept instead {t[0]} goes too")
        if c in ("write-only", "no-effect") and not st: bad.append(f"{i} {k}: {c} names no structure")
    return bad


REF = re.compile(r"([A-Z0-9]+-INV-[A-Z0-9-]+-\d+)?( ?break (\d+))?")


def drop(r, gone):
    """take the elements in `gone` out of the break, renumber `element`, and drop the checker entries only they exercised
    (a reader entry without `element` holds for every element, so it stays and an element that is kept exercises it); {old index: new index}"""
    br = aslist(r["break"])
    keep = [n for n in range(len(br)) if n not in gone]
    new = {o: n for n, o in enumerate(keep)}
    says = lambda ns: {x for n in ns for x in aslist(br[n].get("exercises"))}
    lost = says(gone) - says(keep)
    for role, name in (("reader", "path"), ("checker", "problem")):
        out = []
        for e in aslist(r.get("expected", {}).get(role)):
            if "element" in e and e["element"] not in new:
                continue
            if "element" in e:
                e["element"] = new[e["element"]]
            elif e.get(name) in lost and role == "checker":
                continue
            elif e.get(name) in lost:
                br[keep[0]]["exercises"] = [e[name]] + [x for x in aslist(br[keep[0]].get("exercises")) if x != e[name]]
            out.append(e)
        if role in r.get("expected", {}):
            r["expected"][role] = out
    r["break"] = [br[n] for n in keep]
    return new


def apply(fs, L):
    cat, D = Path(f"catalog/{fs}"), Path(f".corpus-work/{fs}/prune")
    rows, all_ = load(cat / "prune-proposal.tsv"), [json.loads(l) for l in open(cat / "invariants.jsonl", encoding="utf-8") if l.strip()]
    by, idx, out = {r["id"]: r for r in all_}, {}, []
    todo = [r for r in rows if r[3] == "goes"]
    rules = {r[0]: r for r in todo if r[1] == "-"}
    old = {i: aslist(by[i].get("break"))[:] for i in {r[0] for r in todo}}
    bad = [i for i in {r[0] for r in rows} if i not in L] + [r[0] for r in rules.values() if (m := REF.match(r[5])[1]) and (m in rules or m not in L)]
    if bad:
        print("not live, or kept instead goes too:", *bad)
        return 1
    for i in sorted({r[0] for r in todo} - set(rules)):
        idx[i] = drop(by[i], {int(r[1]) for r in todo if r[0] == i})
        if not by[i]["break"] or not by[i]["expected"].get("reader"):
            print(f"{i}: nothing left of its break or its reader entries")
            return 1
    for i, k, c, _, why, inst, *_ in todo:
        m = REF.match(inst)
        own = m[1] or i
        n = idx.get(own, {}).get(int(m[3]), None) if m[3] and own in idx else m[3]
        if m[3] and (n is None or own in rules):
            print(f"{i} {k}: kept instead {inst}, which goes")
            return 1
        inst = " ".join(x for x in (own if m[1] or m[3] else "", f"break {n}" if m[3] else "") if x) or inst
        if k == "-":
            s = by[i]
            dup = c == "same-mistake"
            s.update(status="retired", retired_reason="duplicate" if dup else "out-of-scope")
            s.pop("open", None)
            if dup:
                s["moved_to"] = m[1]
            s["notes"] = (f"Retired by the reader test ({c}): {why}" + (f" Kept instead: {inst}." if inst else "") + " " + str(s.get("notes") or "")).strip()
            text = short(s.get("rule"), 400)
        elif i in rules:
            continue
        else:
            text = "; ".join(f"{short(e.get('structure'), 90)} . {short(e.get('field'), 50)} = {short(e.get('value'), 80)}" for e in old[i][int(k)].get("edits") or [])
        out.append([i if k == "-" else f"{i} break {k}", c, text, why, inst])
    cases = [json.loads(l) for l in open(cat / "cases.jsonl", encoding="utf-8") if l.strip()]
    follow = 0   # a record merged earlier into a rule that is out of scope now is out of scope with it
    more = True
    while more:
        more = False
        for s in all_ + cases:
            t = by.get(s.get("moved_to"))
            if s.get("status") == "retired" and t and t.get("status") == "retired" and t.get("retired_reason") == "out-of-scope" and not t.get("moved_to"):
                s["notes"] = (f"Merged into {s.pop('moved_to')} ({s['retired_reason']}), which the reader test retired. " + str(s.get("notes") or "")).strip()
                s["retired_reason"] = "out-of-scope"
                follow, more = follow + 1, True
    (cat / "cases.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in cases), encoding="utf-8", newline="\n")
    kept = [r[:5] for r in load(cat / "pruned.tsv") if r[0] == "whole rule"] if (cat / "pruned.tsv").is_file() else []   # stubs that never had a record (assemble-stubs.py)
    out = kept + out
    (cat / "pruned.tsv").write_text("ID\tclass\trule in one line (or the edit of a dropped break)\treason\tkept instead\n" + "".join("\t".join(x) + "\n" for x in out),
                                    encoding="utf-8", newline="\n")
    (D / "elements.tsv").write_text("".join(f"{i}\t{o}\t{n}\n" for i, m in sorted(idx.items()) for o, n in m.items()), encoding="utf-8", newline="\n")
    (cat / "invariants.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in all_), encoding="utf-8", newline="\n")
    print(f"retired {len(rules)} rules, dropped {len(out) - len(kept) - len(rules)} breaks of {len(idx)} rules that stay, {follow} earlier retirements follow; {sum(r.get('status') != 'retired' for r in all_)} live rules, "
          f"{sum(len(aslist(r.get('break'))) for r in all_ if r.get('status') != 'retired')} breaks")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("cmd", choices=("lines", "check", "agree", "families", "proposal", "apply"))
    ap.add_argument("files", nargs="*")
    ap.add_argument("--per", type=int, default=120)
    ap.add_argument("--pilot", type=int, default=60)
    a = ap.parse_args()
    L, D = live(a.fs), Path(f".corpus-work/{a.fs}/prune")
    if a.cmd == "lines":
        D.mkdir(parents=True, exist_ok=True)
        size, where = collections.Counter(map(struct, L.values())), collections.defaultdict(collections.Counter)
        area = lambda i: i.rsplit("-", 1)[0]
        key = lambda r: struct(r) if size[struct(r)] >= 4 else ""
        for i, r in L.items():
            where[key(r)][area(i)] += 1
        order = sorted(L, key=lambda i: (where[key(L[i])].most_common(1)[0][0] if key(L[i]) else area(i), key(L[i]), i))
        n = max(1, round(len(order) / a.per))
        cut = [order[len(order) * k // n:len(order) * (k + 1) // n] for k in range(n)]
        for k, c in enumerate(cut, 1):
            (D / f"lines-{k}.txt").write_text("".join(line(L[i]) for i in c), encoding="utf-8", newline="\n")
        run = 10   # the pilot takes runs of neighbours, so that siblings are judged as siblings
        g = max(1, a.pilot // run)
        pick = [i for k in range(g) for i in order[(2 * k + 1) * len(order) // (2 * g) - run // 2:][:run]]
        (D / "pilot.txt").write_text("".join(line(L[i]) for i in pick), encoding="utf-8", newline="\n")
        print(f"{len(order)} rules in {n} file(s) of {', '.join(str(len(c)) for c in cut)}; pilot {len(pick)}")
        return 0
    if a.cmd == "apply":
        return apply(a.fs, L)
    if a.cmd == "check":
        bad = problems(load(a.files[1]), ids(a.files[0]), L)
        print("\n".join(bad[:60] + [f"{len(bad)} problem(s)"]))
        return bool(bad)
    if a.cmd == "agree":
        x, y = ({(r[0], r[1]): r for r in load(p) if r[1] != "-"} for p in a.files[1:3])
        k = sorted(set(x) & set(y))
        same, verd = [q for q in k if x[q][2] == y[q][2]], [q for q in k if x[q][3] == y[q][3]]
        for q in k:
            if q not in same or q not in verd:
                print(f"{q[0]} {q[1]}: {x[q][2]} {x[q][3]} ({x[q][4][:110]}) | {y[q][2]} {y[q][3]} ({y[q][4][:110]})")
        rx, ry = ({q[0] for q in z if z[q][3] == "stays"} for z in (x, y))
        rules = {q[0] for q in k}
        print(f"{len(k)} breaks: class {len(same) / len(k):.0%}, stays or goes {len(verd) / len(k):.0%}; {len(rules)} rules: stays or goes "
              f"{sum((i in rx) == (i in ry) for i in rules) / len(rules):.0%}")
        return 0
    rows = [r for p in a.files for r in load(p)]
    if a.cmd == "families":
        f = collections.defaultdict(set)
        for r in rows:
            if r[3] == "stays" and r[2] in ("write-only", "no-effect") and r[1] != "-":
                f[(r[2], r[6].lower())].add(r[0])
        for (c, s), v in sorted(f.items()):
            print(f"{c}\t{s}\t{len(v)}\t{' '.join(sorted(v))}")
        return 0
    bad = problems(rows, list(L), L)
    if bad:
        print("\n".join(bad[:60] + [f"{len(bad)} problem(s); nothing written"]))
        return 1
    rows.sort(key=lambda r: (r[0], -1 if r[1] == "-" else int(r[1])))
    Path(f"catalog/{a.fs}/prune-proposal.tsv").write_text("ID\tbreak\tclass\tverdict\treason\tkept instead\n" + "".join("\t".join(r[:6]) + "\n" for r in rows),
                                                          encoding="utf-8", newline="\n")
    for t, sel in (("rules", [r for r in rows if r[1] == "-"]), ("breaks", [r for r in rows if r[1] != "-"])):
        c = collections.Counter((r[2], r[3]) for r in sel)
        print(f"{t}: {len(sel)}, stay {sum(r[3] == 'stays' for r in sel)}; " + ", ".join(f"{k} {c[k, 'stays']}+{c[k, 'goes']}" for k in CLASSES) + " (stay+go)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
