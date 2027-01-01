#!/usr/bin/env python3
"""Compare the build text of every record of a set with the disk that its first image is: the build log, the view and the manifest's entry;
rewrite what the log settles.

Usage: python tools/corpus/common/build-text.py <fs> [--root WORKTREE] [--write] [--out FILE]
  default   prints one line of counts; the proposed changes go to FILE (default: <root>/.corpus-work/<fs>/build-text.tsv) as TSV:
            case image what field text_says disk_has proposed   (`proposed` empty: the log does not settle it, a person does)
  --write   applies every row with `proposed` to catalog/<fs>/cases.jsonl (only those lines change) and still writes the TSV
Exit 0; 2 when the set has no record with an image, or no view of any of its images.

Only the first route is compared (record-format 3). What is looked at, and what is rewritten:
  size        an image size the route's `how` states (`truncate -s N`, `N MiB image`, `mkfs ... on N MiB`) that no `truncate -s` of the log has:
              rewritten to the log's size (fixturelib.log_configuration) where the log has one
  tool        a format program named in `writer` or `how` that the log never runs, where it runs another (reported: a writer's options differ
              too, and a damage names the program whose bytes it copies)
  option      an option in the route's `options` that no command of the log has (reported)
  path-moved  a path in `how`, an edit's `structure`, `scenario`, `mistake` or `expected` (but `shows`: shows-text.py) that the disk holds under one of the case's own
              folders (the manifest's `paths`): rewritten to the path on the disk
  path        such a path that neither the view nor the log has (reported)
  fill        bytes the text says files are filled with, where the log writes the content generator's (reported)
  value       an edit's value that the manifest's `edit` does not name (reported)
Program names come from sources.json's writers, keys.tsv's tools, the format's plug-in and the set's own format commands: no list per set.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixturelib as fl  # noqa: E402
import settext as T  # noqa: E402

SHOWN = ("scenario", "mistake")


def numbers(v):
    """The integers a value can stand for."""
    s, out = str(v), set()
    for t in re.findall(r"0x[0-9A-Fa-f]+|\b\d+\b", s):
        out.add(int(t, 0) if t.startswith("0x") else int(t))
    h = re.sub(r"[\s_]", "", s)
    if re.fullmatch(r"(?:[0-9A-Fa-f]{2})+", h):
        out |= {int(h, 16), int.from_bytes(bytes.fromhex(h), "little")}
    return out


def edit_numbers(text):
    out = set()
    for t in re.findall(r"(?:0x)?[0-9A-Fa-f]+", text or ""):
        b = t[2:] if t.startswith("0x") else t
        out.add(int(b, 16))
        if b.isdigit():
            out.add(int(b))
        if len(b) % 2 == 0:
            out.add(int.from_bytes(bytes.fromhex(b), "little"))
    return out


def text_fields(r):
    """[(field, text)] of the build text and the prose of a record that may name paths."""
    b0 = (r.get("build") or [{}])[0]
    out = [("build.0.how", b0.get("how") or "")]
    out += [(f"build.0.edits.{i}.structure", e.get("structure") or "") for i, e in enumerate(b0.get("edits") or [])]
    out += [(f, r.get(f) or "") for f in SHOWN]
    out += [(f"expected.{k}", v) for k, v in (r.get("expected") or {}).items() if isinstance(v, str) and k != "shows"]   # `shows`: shows-text.py
    return out


def check(s, cid, r, slug, tools):
    """[(what, field, says, has, proposed)] of one record on one image. proposed: the field's new text, or ''."""
    rows = []
    b0 = (r.get("build") or [{}])[0]
    how = b0.get("how") or ""
    runs, notes = s.log_text(slug)
    build = s.build(slug) or {}
    ent = s.entry(slug, cid)

    # size
    have = {T.size_of(n + u) for n, u in re.findall(r"truncate -s (\d+)([KMGTkmgt]?)\b", runs)}
    last = T.size_of(fl.log_configuration(build).get("size")) if have else None
    new, bad = how, []
    for start, end, b, tok in reversed(T.stated_sizes(how)):
        if b not in have and b >= 1 << 20 and str(b) not in runs:
            bad.append(tok)
            if last:
                new = new[:start] + (T.human(last) if "B" in tok else fl.log_configuration(build)["size"]) + new[end:]
    if bad:
        rows.append(("size", "build.0.how", ", ".join(reversed(bad)), ", ".join(T.human(x) for x in sorted(have)), new if last else ""))
        how = new if last else how

    # tool
    word = lambda t: r"(?<![\w.-])" + re.escape(t) + r"(?![\w-]|\.\w)"  # noqa: E731
    named = sorted(t for t in tools if re.search(word(t), (b0.get("writer") or "") + " " + how))
    ran = sorted(t for t in tools if re.search(word(t), runs))
    if named and ran and not set(named) & set(ran):   # a route's writer, or the program a damage names, is for a person: its options differ too
        rows.append(("tool", "build.0.how", ", ".join(named), ", ".join(ran), ""))

    # option
    flat = runs.replace("=", " ").replace("'", "").replace('"', "")
    for o in b0.get("options") or []:
        o = (o if isinstance(o, str) else str(o.get("value") or o.get("option") or "")).strip("`")
        if any(t not in flat for t in re.findall(r"(?<!\S)--?[A-Za-z][\w-]*", o)):
            rows.append(("option", "build.0.options", o, "; ".join(x[:140] for x in runs.split("\n") if any(re.search(word(t), x) for t in tools))[:300], ""))
            break

    # paths
    view = s.view(slug)
    if view is not None and len(view[0]) > 1:
        paths = view[0]
        own = [p for p in ent.get("paths") or [] if p.startswith("/cases/")]
        mounted = runs.replace("$MOUNT", " ")

        def there(p):
            return p in paths or re.search(r"(?<![\w])" + re.escape(p) + r"(?![\w.])", mounted) is not None
        for field, text in text_fields(r):
            if field == "build.0.how":
                text = how
            moved, miss, new, several = [], [], text, []
            for p in T.stated_paths(text):
                if p in paths or p == "/" or ":" + p in text:
                    continue
                under = [o for o in own if o + p in paths]
                if len(under) == 1:
                    moved.append(p)
                    new = T.replace_path(new, p, under[0] + p)
                elif under:
                    several.append(p)
                elif not there(p) and not any(q.endswith(p) for q in paths if any(q.startswith(o + "/") for o in own)):
                    miss.append(p)
            what = "path" if field.startswith("build.") else "path-shown"
            if moved:
                rows.append((what + "-moved", field, " ".join(moved[:8]), " ".join(own[:3]) + "/...", new))
                if field == "build.0.how":
                    how = new
            if several:   # under more than one of the case's folders: which one the text means is for a person
                rows.append((what + "-moved", field, " ".join(several[:8]), " ".join(own[:3]) + "/... (each)", ""))
            if miss:
                rows.append((what, field, " ".join(miss[:8]), " ".join(sorted(own)[:4]) or f"{len(paths)} paths", ""))

    # fill
    if "content.py" in runs or "$CONTENT" in runs or "content stream" in notes:
        for field, text in [("build.0.how", how)] + [(f, t) for f, t in text_fields(r) if not f.startswith("build.")]:
            f = sorted(set(re.findall(r"(?:[Ff]ill(?:ed|s|er)?(?: \w+){0,4} (?:with|by) |\ball (?:are |bytes )?|\bbytes are |\bfill(?:er|ed)? )(0x[0-9A-Fa-f]{2}\b|'[A-Z]')", text)))
            if f and not any(re.search(r"(?:fill|yes|tr |printf).*" + re.escape(x.strip("'")), runs) for x in f):
                rows.append(("fill" if field.startswith("build.") else "fill-shown", field, " ".join(f), "seeded content (content.py)", ""))

    # value
    if b0.get("by") == "field-edit" and ent.get("edit"):
        en = edit_numbers(ent["edit"])
        for i, e in enumerate(b0.get("edits") or []):
            v = numbers(e.get("value"))
            hexed = re.sub(r"[^0-9a-f]", "", re.sub(r"0x|u\d+[lb]e", "", str(e.get("value")).lower()))
            if v and not v & en and not (len(hexed) >= 2 and hexed in re.sub(r"[\s_]", "", ent["edit"].lower())):
                rows.append(("value", f"build.0.edits.{i}.value", f"{e.get('structure')} {e.get('field')} = {e.get('value')}", ent["edit"], ""))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fs")
    ap.add_argument("--root", help="the worktree that holds catalog/<fs> and images/<fs> (default: this repository)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    try:
        s = T.Set(a.fs, a.root)
    except fl.Fatal as e:
        print(f"build-text: {e}")
        return 2
    tools = s.tools()
    rows, changed, seen, viewed = [], {}, 0, 0
    for cid, r in s.records.items():
        slugs = [x for x in s.where.get(cid, []) if s.build(x)][:1]
        for slug in slugs:
            seen += 1
            viewed += s.view(slug) is not None
            for what, field, says, has, proposed in check(s, cid, r, slug, tools):
                rows.append((cid, slug, what, field, says, has, proposed))
                if proposed and a.write:
                    rec = changed.setdefault(cid, __import__("copy").deepcopy(r))
                    T.put(rec, field, proposed)
    if not seen or not viewed:
        print(f"build-text {a.fs}: {seen} records with an image, {viewed} with a view: nothing to compare (exit 2)")
        return 2
    out = Path(a.out) if a.out else s.root / ".corpus-work" / a.fs / "build-text.tsv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("case\timage\twhat\tfield\ttext_says\tdisk_has\tproposed\n"
                   + "".join("\t".join(T.tsv_cell(x, 2000 if i == 6 else 300) for i, x in enumerate(row)) + "\n" for row in rows), encoding="utf-8", newline="\n")
    n = T.write_records(s.folder, changed) if a.write else 0
    by = Counter(x[2] for x in rows)
    settled = sum(1 for x in rows if x[6])
    print(f"build-text {a.fs}: {len({x[0] for x in rows})} of {seen} records with an image differ ({len(s.records)} records), {len(rows)} rows "
          f"({settled} settled by the log, {len(rows) - settled} for a person) {dict(sorted(by.items()))}; "
          + (f"{n} records rewritten in cases.jsonl" if a.write else "nothing written to cases.jsonl") + f"; rows in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
