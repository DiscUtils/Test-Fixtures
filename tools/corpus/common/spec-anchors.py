#!/usr/bin/env python3
"""Anchor lists from specification text (SI-067, recall aid only per SI-083: no dating, no claim checking).

Usage:
    python tools/corpus/common/spec-anchors.py --fs <fs> --source <name> [--version <v>] [--repo-root .]
           [--src-root "${CORPUS_SRC:-$HOME/.cache/corpus-src}"]

Reads the text files of a document source of catalog/<fs>/sources.json (the `paths` of the revision --version names, else the
source's `version`, else its last revision; files under <src-root>/<cache name>/<version>/) and writes two lists in the shape of
the other lists (`item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes`, key = `item|group|value`). No plug-in is used.
  .corpus-work/<fs>/lists/on-disk/spec-layout.tsv
        one row per layout-table row written `Name (N bytes): text` or `Name (N bits): text`: item = field name, group = the
        numbered section it is in, value = `<offset>:<size>` in bytes (`b<bit offset>:<bits>` for bit fields), the offset summed
        over the rows above it in the same section (a section whose rows do not start at offset 0, or that mixes structures, needs
        a reader's check; rows after a size that is not a number get offset `?`); notes = the row's text
  .corpus-work/<fs>/lists/invariant/spec-rules.tsv
        one row per sentence that uses MUST (NOT), SHALL (NOT), SHOULD (NOT) or MAY in capitals: item = `<section>#<n>` (n-th rule
        sentence of the section), group = the section, value = the keyword, notes = the sentence verbatim. The RFC 2119
        definition sentences (glossary) are left out.
ref = `<source>:<file>:<line>`; how = `text`. Section = the nearest numbered heading above (`2.2.1 Header`), `(front)` before the
first. These are recall lists, regenerated each run and not committed; their rows map in catalog/<fs>/map.tsv (unmapped-anchors.py). MUST and
SHALL sentences are rules; SHOULD and MAY sentences are leads (they may define a permitted variant: a class, not an invariant).
Exit 1 when no row is found (nothing is written), 2 on bad input. Python 3.9+, stdlib only.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gitrel  # noqa: E402

HEAD = re.compile(r"^(\d+(?:\.\d+)*)\s+([A-Z][^\t]{1,120})$")
FIELD = re.compile(r"^([A-Z][A-Za-z0-9_ /-]{0,60}?)\s*\((\d+|[A-Za-z]+)\s+(bytes?|bits?)\)\s*(?::\s*(.*))?$")
KEY = re.compile(r"\b(MUST NOT|MUST|SHALL NOT|SHALL|SHOULD NOT|SHOULD|MAY)\b")


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.;])\s+(?=[A-Z(])", text) if s.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fs", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--version")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--src-root")
    a = ap.parse_args()
    import os
    root = Path(a.src_root or os.environ.get("CORPUS_SRC") or Path.home() / ".cache" / "corpus-src")
    catalog = Path(a.repo_root) / "catalog" / a.fs
    data = json.loads((catalog / "sources.json").read_text(encoding="utf-8"))
    srcs = data.get("sources", data) if isinstance(data, dict) else data
    s = next((x for x in srcs if x.get("name") == a.source), None)
    if s is None:
        print(f"error: no source {a.source} in sources.json", file=sys.stderr)
        return 2
    revs = s.get("revisions") or []
    version = a.version or s.get("version") or (revs[-1]["version"] if revs else None)
    rev = next((r for r in revs if r.get("version") == version), None)
    paths = (rev or {}).get("paths") or s.get("paths")
    base = root / s["name"].lower() / str(version)
    if not version or not base.is_dir():
        print(f"error: {base}: no text of {a.source} version {version}", file=sys.stderr)
        return 2
    files = [base / p for p in paths] if paths else sorted(base.rglob("*.txt"))
    layout, rules = [], []
    for f in files:
        if not f.is_file():
            print(f"error: {f}: file not found", file=sys.stderr)
            return 2
        rel = f.relative_to(base).as_posix()
        section, offs, nrule = "(front)", {}, {}
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").removesuffix("\n").split("\n"), 1):
            ref = f"{a.source}:{rel}:{n}"
            h = HEAD.match(line.strip())
            if h and not line.rstrip().endswith(".") and len(line) < 130:
                section = f"{h.group(1)} {h.group(2).strip()}"
                continue
            m = FIELD.match(line.strip())
            if m and m.group(4) is not None:
                name, size, unit, text = m.group(1).strip(), m.group(2), m.group(3), m.group(4)
                bits = unit.startswith("bit")
                state = offs.setdefault(section, {"byte": 0, "bit": 0})
                if size.isdigit():
                    size = int(size)
                    if bits:
                        value = f"b{state['bit']}:{size}" if state["bit"] is not None else f"b?:{size}"
                        state["bit"] = None if state["bit"] is None else state["bit"] + size
                    else:
                        if state["bit"]:
                            # a byte-sized row after a bit field group starts after the bytes the group fills
                            state["byte"] = None if state["byte"] is None else state["byte"] + (state["bit"] + 7) // 8
                            state["bit"] = 0
                        value = f"{state['byte']}:{size}" if state["byte"] is not None else f"?:{size}"
                        state["byte"] = None if state["byte"] is None else state["byte"] + size
                else:
                    value = f"?:{size} {unit}"
                    state["bit" if bits else "byte"] = None
                layout.append((name, section, value, ref, "text", text[:300]))
            for snt in sentences(line):
                k = KEY.search(snt)
                if not k or "These terms" in snt or "statements of optional behavior" in snt or "RFC2119" in snt.replace(" ", ""):
                    continue
                nrule[section] = nrule.get(section, 0) + 1
                rules.append((f"{section.split()[0]}#{nrule[section]}", section, k.group(1), ref, "text", snt[:500]))
    if not (layout or rules):
        print(f"error: no layout row and no rule sentence in {len(files)} file(s) of {a.source} {version}; nothing written",
              file=sys.stderr)
        return 1
    for out, rows in ((gitrel.lists_dir(catalog, "on-disk") / "spec-layout.tsv", layout),
                      (gitrel.lists_dir(catalog, "invariant") / "spec-rules.tsv", rules)):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("item\tgroup\tvalue\tkey\tref\thow\tnotes\n" + "".join(
            "\t".join(c.replace("\t", " ") for c in r[:3] + ("|".join(r[:3]).replace("\t", " "),) + r[3:]) + "\n" for r in rows),
            encoding="utf-8", newline="\n")
    print(f"{len(layout)} layout row(s), {len(rules)} rule sentence(s) from {len(files)} file(s) of {a.source} {version} -> {gitrel.work_dir(catalog) / 'lists'}",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
