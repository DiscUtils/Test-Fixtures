#!/usr/bin/env python3
"""Compact the record IDs of one catalog: delete the retired records and renumber each prefix's live records 001...N.

Usage:
    python tools/corpus/common/renumber.py catalog/<fs> [--root DIR] [--dry-run] [--report FILE] [--strict]

What it does (user decision: retired records are deleted outright; later phases keep IDs consecutive and reuse freed numbers, and
this is the compaction step that makes them so):
  - reads every file under the catalog folder (traces/ included) as UTF-8 text; every `.jsonl` file is a record file, one JSON
    object per line, a record when it has a string `id`;
  - deletes each record with `"status": "retired"`; no file keeps it and no id-map is committed;
  - the prefix of an ID is everything before its final `-<digits>`; each prefix's live records are numbered 001...N in the order of
    their old numbers (zero-padded to 3 digits, wider only past 999);
  - rewrites every ID in every file, token-exact and in one pass (EXT4-DIR-01 never matches inside EXT4-DIR-010, a wildcard such as
    EXT4-XATTR-* is not an ID, old 005 -> 003 and old 003 -> 002 do not chain), the rest of each file byte-identical: a record
    file that was sorted by ID is re-sorted by the new IDs, a record that changes only in its IDs keeps its text;
  - never leaves an ID that could point at the wrong record, because numbers are reused. A mention of a deleted record becomes
    its SUCCESSOR's new ID, wherever the mention is (prose, a scalar field, a list element, a mixed cell). The successor is named
    by the deleted record's `moved_to`, `superseded_by`, `duplicate_of`, `merged_into`, `merged_to` or `replaced_by` (the first
    one present; a chain of retired successors is followed to the live record at its end). A list element or an ID-only cell entry
    that would then name the same record twice, or the record that holds it, is removed instead;
  - with no successor a mention becomes a neutral phrase that is not ID-shaped, `a removed case (<first words of its scenario>)`
    (`invariant` for an -INV- prefix, with the rule's first words); an element of a JSON list (a string, or an object whose only
    key is `case`) and an entry of an ID-only cell in a TSV file is removed instead; a `supersedes` or `superseded_by` value is
    set to null and a `moved_to` value is dropped (the retired chain is not a link worth keeping); a row of dups-decided.tsv
    (columns a, b) or map.tsv (columns cases, not_relevant_reason, when the cases cell empties and no reason is given) that names
    a deleted ID is dropped; a list or cell that becomes empty stays empty and is counted;
  - a DANGLING mention (an ID of a known prefix that no record had before the run) is treated as a mention without successor:
    `an unknown case` in prose, removed from a list;
  - checks the result before it writes anything: every ID-shaped token of a known prefix in every file names a live record and
    every changed JSON line still parses; otherwise exit 1 and nothing is written;
  - writes the id-map (old<TAB>new<TAB>kind, one row for every ID that was a record or was mentioned: `renamed` (also when old ==
    new), `successor` (deleted, mentions went to new), `neutral` (deleted, mentions became a phrase, new is `-`), `dangling` (never
    a record, new is `-`)) to <root>/.corpus-work/<fs>/id-map.tsv,
    root defaulting to the current directory, never into the catalog.

Options: --dry-run changes and writes nothing and prints the same counts; --report FILE writes every rename, removed link, emptied
field, dropped row, successor and neutral rewrite with file and line; --strict makes a mention of a deleted record that has no
successor an error.
Prints one line: `renumber ext4: 812 live, 37 deleted, 140 renamed, 22 links removed, 90 to successor, 41 neutral (6 dangling)`.
Exit codes: 0 done; 1 with --strict and a mention without successor, or when the result would be inconsistent (a duplicate new ID,
a record file no longer sorted, a changed record that does not round-trip through JSON, a token that names no live record):
nothing is written;
2 on unreadable input (a file that is not UTF-8, a line that is not JSON, a duplicate or malformed ID, a missing folder).
Stdlib only, Python 3.8 or later. Run lint-catalog.py on the catalog before and after.
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

# An ID: upper-case segments joined by '-', ending in -<digits>; not part of a longer word, not followed by a wildcard.
# A single `*` after the digits is a wildcard (EXT4-SB-07*), but `**` is Markdown bold (**EXT4-SB-072**) and the ID is a reference.
TOKEN = re.compile(r"(?<![A-Za-z0-9_-])[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+(?![A-Za-z0-9_]|\*(?!\*)|-[A-Za-z0-9*])")
SPLIT = re.compile(r"^(.*)-([0-9]+)$")
ID_LIST = re.compile(r"^\s*(?:[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+)(?:\s*[,;]\s*(?:[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+))*\s*$")
LIST_SEP = re.compile(r"\s*[,;]\s*")
SUCCESSOR_KEYS = ("moved_to", "superseded_by", "duplicate_of", "merged_into", "merged_to", "replaced_by")
PHRASE_WORDS = 6
NULLABLE = ("supersedes", "superseded_by")   # a link removed here leaves null
DROPPED_KEY = ("moved_to",)                  # a link removed here leaves no key
TEXT_SUFFIXES = (".jsonl", ".json", ".tsv", ".md", ".txt", ".csv")


class Fail(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class State:
    def __init__(self):
        self.new = {}          # old ID -> new ID, live records
        self.deleted = set()
        self.known = set()     # every ID of a record before the run
        self.prefixes = set()
        self.removed = 0
        self.rows_dropped = 0
        self.emptied = 0
        self.unresolved = 0    # mentions of a deleted record that has no successor
        self.dangling = 0      # mentions of an ID that no record had
        self.to_successor = 0
        self.neutral = 0       # mentions that became a phrase (no successor, and dangling)
        self.succ = {}         # deleted ID -> old ID of the live record that replaces it
        self.phrase = {}       # deleted ID -> neutral phrase
        self.owner = None      # old ID of the record being rewritten
        self.report = []

    def note(self, kind, where, text):
        self.report.append(f"{kind}\t{where}\t{text}")

    def gone(self, tok):
        """A token of a deleted record, or of a known prefix that no record had: it cannot stay as it is."""
        if tok in self.deleted:
            return True
        m = SPLIT.match(tok)
        return tok not in self.known and bool(m) and m.group(1) in self.prefixes and TOKEN.fullmatch(tok) is not None


def read_text(path):
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except UnicodeDecodeError as e:
        if path.suffix.lower() in TEXT_SUFFIXES:
            raise Fail(2, f"{path}: not UTF-8 ({e.reason} at byte {e.start})")
        return None


def parse_jsonl(path, text):
    """[(line text without the line break's \\r, cr, object or None)] for each line; None for a blank line."""
    out = []
    for number, line in enumerate(text.split("\n"), 1):
        cr = "\r" if line.endswith("\r") else ""
        body = line[:len(line) - len(cr)]
        if not body.strip():
            out.append((body, cr, None))
            continue
        try:
            obj = json.loads(body)
        except ValueError as e:
            raise Fail(2, f"{path}:{number}: not JSON ({e})")
        out.append((body, cr, obj))
    return out


def kind_word(rid):
    return "invariant" if "-INV-" in SPLIT.match(rid).group(1) + "-" else "case"


def make_phrase(rid, obj):
    """A neutral phrase for a deleted record: its kind and the first words of its scenario (a rule for an invariant)."""
    text = str(obj.get("scenario") or obj.get("rule") or "")
    text = re.sub(r"[`\\\"\t]", "", TOKEN.sub("", text))
    words = text.split()
    head = " ".join(words[:PHRASE_WORDS]).strip(" ,;:.-")
    if head.count("(") != head.count(")"):
        head = head.replace("(", "").replace(")", "")
    if head and len(words) > PHRASE_WORDS:
        head += " ..."
    return f"a removed {kind_word(rid)} ({head})" if head else f"a removed {kind_word(rid)}"


def resolve_successors(st, links):
    """links: deleted ID -> the ID its record names as successor. A chain of deleted records is followed to the live one."""
    for rid in st.deleted:
        seen, cur = {rid}, links.get(rid)
        while cur in st.deleted and cur not in seen:
            seen.add(cur)
            cur = links.get(cur)
        if cur in st.new:
            st.succ[rid] = cur


def number_ids(records):
    """records: [(id, live, object)] in file order. Returns the state's maps."""
    st = State()
    by_prefix = defaultdict(list)
    seen = set()
    links = {}
    for rid, live, obj in records:
        if not live:
            st.phrase[rid] = make_phrase(rid, obj)
            for key in SUCCESSOR_KEYS:
                v = obj.get(key)
                if isinstance(v, list) and v:
                    v = v[0]
                if isinstance(v, str) and TOKEN.fullmatch(v):
                    links[rid] = v
                    break
        if rid in seen:
            raise Fail(2, f"duplicate ID {rid}")
        seen.add(rid)
        m = SPLIT.match(rid)
        if not m or TOKEN.fullmatch(rid) is None:
            raise Fail(2, f"ID {rid!r} is not <PREFIX>-<digits> in upper case")
        st.known.add(rid)
        st.prefixes.add(m.group(1))
        if live:
            by_prefix[m.group(1)].append((int(m.group(2)), rid))
        else:
            st.deleted.add(rid)
    for prefix, items in by_prefix.items():
        items.sort()
        width = max(3, len(str(len(items))))
        for n, (_, rid) in enumerate(items, 1):
            st.new[rid] = f"{prefix}-{n:0{width}d}"
    resolve_successors(st, links)
    return st


def substitute(text, st, where_of, json_text=False):
    """Every ID-shaped token to its new ID: a live record's, a successor's, or a neutral phrase. where_of(offset) -> 'file:line'.
    json_text: the text is the inside of JSON strings, so a phrase is escaped."""
    def one(m):
        tok = m.group(0)
        if tok in st.new:
            return st.new[tok]
        if not st.gone(tok):
            return tok
        where = where_of(m.start())
        if tok in st.succ:
            st.to_successor += 1
            st.note("SUCCESSOR", where, f"{tok} -> {st.new[st.succ[tok]]}")
            return st.new[st.succ[tok]]
        if tok in st.deleted:
            st.unresolved += 1
            phrase = st.phrase[tok]
        else:
            st.dangling += 1
            phrase = f"an unknown {kind_word(tok)}"
        st.neutral += 1
        st.note("NEUTRAL" if tok in st.deleted else "DANGLING", where, f"{tok} -> {phrase}")
        return json.dumps(phrase, ensure_ascii=False)[1:-1] if json_text else phrase
    return TOKEN.sub(one, text)


def line_locator(name, text):
    starts = [0]
    for m in re.finditer("\n", text):
        starts.append(m.end())

    def where(offset):
        import bisect
        return f"{name}:{bisect.bisect_right(starts, offset)}"
    return where


def list_entry(el):
    """The ID of a list element that is one (a string, or an object whose only key is `case`), else None."""
    if isinstance(el, str) and TOKEN.fullmatch(el):
        return el
    if isinstance(el, dict) and list(el) == ["case"] and isinstance(el["case"], str) and TOKEN.fullmatch(el["case"]):
        return el["case"]
    return None


def walk(value, key, path, where, st):
    """Remove or replace the links to deleted records in the structured places of a parsed JSON value, in place.
    The mentions that remain (prose, a scalar field) are rewritten later in the text. Returns (value, changed)."""
    changed = False
    if isinstance(value, dict):
        for k in list(value):
            if k == "id" and path == "":
                continue
            v = value[k]
            sub = f"{path}.{k}" if path else k
            if isinstance(v, str) and (k in NULLABLE or k in DROPPED_KEY) and TOKEN.fullmatch(v) and st.gone(v):
                if k in NULLABLE:
                    value[k] = None
                else:
                    del value[k]
                st.removed += 1
                st.note("REMOVED", where, f"{v} (field {sub})")
                changed = True
            else:
                value[k], c = walk(v, k, sub, where, st)
                changed = changed or c
        return value, changed
    if isinstance(value, list):
        out, present = [], {list_entry(el) for el in value if list_entry(el) in st.new}
        for i, el in enumerate(value):
            sub = f"{path}[{i}]"
            tok = list_entry(el)
            if tok is not None and st.gone(tok):
                target = st.succ.get(tok)
                if target is None or target == st.owner or target in present:
                    st.removed += 1
                    st.note("REMOVED", where, f"{tok} (list {path})")
                else:
                    present.add(target)
                    st.to_successor += 1
                    st.note("SUCCESSOR", where, f"{tok} -> {st.new[target]} (list {path})")
                    out.append(target if isinstance(el, str) else {"case": target})
                changed = True
                continue
            el, c = walk(el, None, sub, where, st)
            changed = changed or c
            out.append(el)
        if value and not out:
            st.emptied += 1
            st.note("EMPTIED", where, f"list {path} has no entries left")
        value[:] = out
        return value, changed
    return value, changed


def rewrite_jsonl(name, text, entries, st):
    """The new text of a record file, or the lines kept. Records that are retired are dropped."""
    out, positions = [], []
    was_sorted, previous = True, None
    for number, (body, cr, obj) in enumerate(entries, 1):
        where = f"{name}:{number}"
        rid = obj.get("id") if isinstance(obj, dict) else None
        record = isinstance(rid, str)
        if record:
            if previous is not None and rid < previous:
                was_sorted = False
            previous = rid if previous is None or rid > previous else previous
            if rid in st.deleted:
                continue
        st.owner = rid if record else None
        if obj is not None:
            orig = json.dumps(obj, ensure_ascii=False)
            obj, changed = walk(obj, None, "", where, st)
            if changed:
                if orig != body:
                    raise Fail(1, f"{where}: line does not round-trip through JSON, so removing a link would reformat it")
                body = json.dumps(obj, ensure_ascii=False)
        body = substitute(body, st, lambda off, w=where: w, json_text=True)
        if obj is not None:
            try:
                json.loads(body)
            except ValueError as e:
                raise Fail(1, f"{where}: not JSON after the rewrite ({e})")
        if record:
            positions.append(len(out))
        out.append((body + cr, st.new.get(rid) if record else None))
    if was_sorted and positions:
        recs = sorted((out[p] for p in positions), key=lambda e: e[1])
        for p, e in zip(positions, recs):
            out[p] = e
    new_ids = [out[p][1] for p in positions]
    if was_sorted and new_ids != sorted(new_ids):
        raise Fail(1, f"{name}: not sorted by ID after renumbering")
    if len(set(new_ids)) != len(new_ids):
        raise Fail(1, f"{name}: duplicate IDs after renumbering")
    return "\n".join(e[0] for e in out), len(positions)


def clean_cell(cell, where, column, st):
    """Replace or remove the deleted IDs in a cell that holds only IDs. Returns (new cell, changed count) or None when the cell is
    not one."""
    if not ID_LIST.match(cell):
        return None
    toks = LIST_SEP.split(cell.strip())
    if not any(st.gone(t) for t in toks):
        return cell, 0
    kept, present, changed = [], {t for t in toks if t in st.new}, 0
    for t in toks:
        if not st.gone(t):
            kept.append(t)
            continue
        changed += 1
        target = st.succ.get(t)
        if target is None or target in present:
            st.removed += 1
            st.note("REMOVED", where, f"{t} (column {column})")
        else:
            present.add(target)
            kept.append(target)
            st.to_successor += 1
            st.note("SUCCESSOR", where, f"{t} -> {st.new[target]} (column {column})")
    sep = ", " if ", " in cell else ("," if "," in cell else ("; " if "; " in cell else ";" if ";" in cell else ", "))
    return sep.join(kept), changed


def rewrite_tsv(name, text, st):
    lines = text.split("\n")
    header = lines[0].rstrip("\r").split("\t") if lines else []
    mode = "map" if "cases" in header and "key" in header else ("pair" if header[:2] == ["a", "b"] else "plain")
    out = []
    for number, line in enumerate(lines, 1):
        where = f"{name}:{number}"
        cr = "\r" if line.endswith("\r") else ""
        cells = line[:len(line) - len(cr)].split("\t")
        if number > 1 and mode == "pair" and len(cells) >= 2 and (st.gone(cells[0]) or st.gone(cells[1])):
            for c in cells[:2]:
                if st.gone(c):
                    st.removed += 1
                    st.note("REMOVED", where, f"{c} (row of {name} dropped)")
            st.rows_dropped += 1
            continue
        emptied_cases = False
        for i, cell in enumerate(cells):
            if not any(st.gone(t) for t in TOKEN.findall(cell)):
                continue
            col = header[i] if i < len(header) else str(i)
            res = clean_cell(cell, where, col, st) if number > 1 else None
            if res is None:
                continue
            cells[i] = res[0]
            if not res[0].strip():
                if mode == "map" and col == "cases":
                    emptied_cases = True
                else:
                    st.emptied += 1
                    st.note("EMPTIED", where, f"column {col} has no entries left")
        if emptied_cases:
            reason = cells[header.index("not_relevant_reason")] if "not_relevant_reason" in header and len(cells) > header.index("not_relevant_reason") else ""
            if not reason.strip():
                st.rows_dropped += 1
                st.note("DROPPED-ROW", where, "its cases were all deleted and it gives no not-relevant reason")
                continue
            st.emptied += 1
            st.note("EMPTIED", where, "column cases has no entries left (the row has a reason)")
        out.append(substitute("\t".join(cells), st, lambda off, w=where: w) + cr)
    return "\n".join(out)


def rewrite_plain(name, text, st):
    return substitute(text, st, line_locator(name, text))


def post_check(new_texts, st):
    """Every ID-shaped token of a known prefix in the new texts must name a live record; else nothing may be written."""
    live, bad = set(st.new.values()), []
    for rel, text in new_texts.items():
        for m in TOKEN.finditer(text):
            tok = m.group(0)
            if tok not in live and SPLIT.match(tok).group(1) in st.prefixes:
                bad.append(f"{rel}:{text.count(chr(10), 0, m.start()) + 1} {tok}")
    if bad:
        raise Fail(1, f"{len(bad)} ID(s) name no live record after the rewrite, nothing written: " + "; ".join(bad[:5]))


def dangling_ids(texts, st):
    """Every ID of a known prefix that no record ever had and that some file mentions (before the run)."""
    return {m.group(0) for _, text in texts.values() for m in TOKEN.finditer(text) if st.gone(m.group(0)) and m.group(0) not in st.deleted}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("catalog", help="catalog/<fs>")
    ap.add_argument("--root", default=".", help="where .corpus-work/<fs>/ lives (default: the current directory)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report")
    ap.add_argument("--strict", action="store_true", help="a mention of a deleted record that has no successor is an error (exit 1)")
    args = ap.parse_args()
    try:
        return run(args)
    except Fail as e:
        print(f"renumber: {e}", file=sys.stderr)
        return e.code


def run(args):
    cat = Path(args.catalog)
    if not cat.is_dir():
        raise Fail(2, f"{cat}: not a folder")
    fmt = cat.resolve().name
    files = sorted(p for p in cat.rglob("*") if p.is_file() and not p.name.endswith(".tmp"))
    texts, parsed, records = {}, {}, []
    for p in files:
        text = read_text(p)
        if text is None:
            continue
        rel = p.relative_to(cat).as_posix()
        texts[rel] = (p, text)
        if p.suffix.lower() == ".jsonl":
            parsed[rel] = parse_jsonl(rel, text)
            for _, _, obj in parsed[rel]:
                if isinstance(obj, dict) and isinstance(obj.get("id"), str):
                    records.append((obj["id"], obj.get("status") != "retired", obj))
    st = number_ids(records)
    new_texts, live = {}, 0
    for rel, (p, text) in texts.items():
        if rel in parsed:
            new, n = rewrite_jsonl(rel, text, parsed[rel], st)
            live += n
        elif p.suffix.lower() == ".tsv":
            new = rewrite_tsv(rel, text, st)
        else:
            new = rewrite_plain(rel, text, st)
        new_texts[rel] = new
    renamed = {o: n for o, n in st.new.items() if o != n}
    if args.strict and st.unresolved:
        raise Fail(1, f"{st.unresolved} mention(s) of deleted records without a successor (--strict)")
    post_check(new_texts, st)
    line = (f"renumber {fmt}{' (dry run)' if args.dry_run else ''}: {live} live, {len(st.deleted)} deleted, {len(renamed)} renamed, "
            f"{st.removed} links removed, {st.to_successor} to successor, {st.neutral} neutral ({st.dangling} dangling)")
    if args.report:
        rows = [f"RENAMED\t{o}\t{n}" for o, n in sorted(renamed.items())]
        rows += [f"DELETED\t{o}\t{st.new[st.succ[o]] if o in st.succ else '-'}" for o in sorted(st.deleted)]
        rows += [f"{r}" for r in st.report]
        if st.rows_dropped:
            rows.append(f"SUMMARY\trows dropped\t{st.rows_dropped}")
        if st.emptied:
            rows.append(f"SUMMARY\tfields emptied\t{st.emptied}")
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    if not args.dry_run:
        for rel, new in new_texts.items():
            p, old = texts[rel]
            if new != old:
                tmp = p.with_name(p.name + ".tmp")
                tmp.write_text(new, encoding="utf-8", newline="")
                os.replace(tmp, p)
        out = Path(args.root) / ".corpus-work" / fmt / "id-map.tsv"
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = [f"{o}\t{n}\trenamed" for o, n in sorted(st.new.items())]
        rows += [f"{o}\t{st.new[st.succ[o]]}\tsuccessor" if o in st.succ else f"{o}\t-\tneutral" for o in sorted(st.deleted)]
        rows += [f"{o}\t-\tdangling" for o in sorted(dangling_ids(texts, st))]
        out.write_text("old\tnew\tkind\n" + "".join(r + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
