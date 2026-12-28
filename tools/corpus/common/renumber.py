#!/usr/bin/env python3
"""Compact the record IDs of one catalog: delete the retired records and renumber each prefix's live records 001...N.

Usage:
    python tools/corpus/common/renumber.py catalog/<fs> [--root DIR] [--dry-run] [--report FILE] [--strict]
                                           [--follow PATH ...] [--leave-outside] [--keep-map]

What it does (user decision: retired records are deleted outright; later phases keep IDs consecutive and reuse freed numbers, and
this is the compaction step that makes them so):
  - reads every file under the catalog folder (traces/ included) as UTF-8 text; every `.jsonl` file is a record file, one JSON
    object per line, a record when it has a string `id`;
  - deletes each record with `"status": "retired"`; no file keeps it, and an id-map is committed only with --keep-map;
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
  - a break file breaks/<invariant ID>-<n>.json follows its record: its name and its `"id"` get the new ID, and the file of a deleted record goes;
  - refuses a format that has files in images/<fs>, or whose README says `IDs are permanent`: images hold the IDs as names;
  - writes the id-map (old<TAB>new<TAB>kind, one row for every ID that was a record or was mentioned: `renamed` (also when old ==
    new), `successor` (deleted, mentions went to new), `neutral` (deleted, mentions became a phrase, new is `-`), `dangling` (never
    a record, new is `-`)) to <root>/.corpus-work/<fs>/id-map.tsv,
    root defaulting to the current directory.

Before anything else it looks for SHORT FORMS, because it rewrites full IDs only and a short form would name another record after
the run. It refuses (exit 1, also with --dry-run) while one is left in the catalog, in the format's own skill
(.claude/skills/corpus-<fs>) or in a --follow file, and lists each with file and line in <root>/.corpus-work/<fs>/short-forms.tsv:
  - `area`: an ID without the format's prefix (DIRIDX-008, INV-VOLUME-024, VOLUME-024);
  - `list`: a number that goes on from an ID or a short form (EXT4-DIR-007, -014 and -021; FRAG-006/007; EXT4-SB-002 to 005;
    EXT4-DIR-007-014);
  - `bare`: three digits that start with 0 and stand alone ((021), "rule 024", #021, -021);
  - `built`: code that puts an ID together (f'EXT4-SB-{n:03d}', "EXT4-SB-$n", f'{fs}-SB-012') and a wildcard over digits (EXT4-SB-07*).
An `area` row also names the records it can mean; with two of them (INODE-005: a case and a rule) the sentence decides.
Not seen: a bare number from 100 up outside a list, and code that joins an ID from separate values. A hit that is no ID goes into
catalog/<fs>/not-ids.tsv (file or `*` for every file, text, reason): the text, copied from that line, must cover the hit; a text
under 12 characters must occur once in its file and cannot have `*`, and a row that matches nothing is an error.
In a catalog that was renumbered BEFORE, a short form from before that run still has the old number: look it up in that run's map,
not in today's records, and check the subject of the sentence against the record. A saved id-map.tsv can come from a later run that
changed little; when in doubt rebuild the map by comparing the records before and after the commit that renumbered.
It also lists the full IDs outside the catalog (.claude, tools, docs) that the run renames or deletes, in
<root>/.corpus-work/<fs>/outside.tsv. The format's own skill is always rewritten with the catalog; the run refuses while another
file names an ID that changes, until --follow names it or --leave-outside says that all of them may stay (history, for example).
A row of pruned.tsv whose first column is a record that this run deletes is refused: write the rule's text there, since the
successor's ID would say that a live rule was pruned. Delete a prune-proposal.tsv before the run.

Options: --follow PATH ... rewrites the renamed IDs in these files or folders too (paths from the root; repeat or list them); a
mention of a deleted record there is an error, to be settled by hand first, since code that names it needs more than a new ID;
--leave-outside goes on although files outside keep IDs that change;
--keep-map also adds the id-map without its `dangling` rows to catalog/<fs>/renumbered.tsv (columns old, new, kind, run: the date),
a file no run rewrites: a new ID there is the one of that run;
--dry-run changes no catalog or --follow file, writes no id-map and prints the same counts; --report FILE writes every rename, removed link, emptied
field, dropped row, successor and neutral rewrite with file and line; --strict makes a mention of a deleted record that has no
successor an error.
Prints one line, `renumber ext4: 812 live, 37 deleted, 140 renamed, 22 links removed, 90 to successor, 41 neutral (6 dangling)`,
and a second one when files outside the catalog name IDs that change.
Exit codes: 0 done; 1 with short forms left, IDs outside that would go stale, a followed file that names a deleted record, --strict and a mention without successor,
or when the result would be inconsistent (a duplicate new ID, a record file no longer sorted, a changed record that does not
round-trip through JSON, a token that names no live record): the catalog and the --follow files stay as they are;
2 on unreadable input (a file that is not UTF-8, a .tmp file left by a broken run, a line that is not JSON, a duplicate or malformed ID, a missing folder).
Stdlib only, Python 3.8 or later. Run lint-catalog.py on the catalog before and after.
"""
import argparse
import datetime
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

# An ID: upper-case segments joined by '-', ending in -<digits>; not part of a longer word, not followed by a wildcard.
# A single `*` after the digits is a wildcard (EXT4-SB-07*), but `**` is Markdown bold (**EXT4-SB-070**) and the ID is a reference.
TOKEN = re.compile(r"(?<![A-Za-z0-9_-])[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+(?![A-Za-z0-9_]|\*(?!\*)|-[A-Za-z0-9*])")
SPLIT = re.compile(r"^(.*)-([0-9]+)$")
ID_LIST = re.compile(r"^\s*(?:[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+)(?:\s*[,;]\s*(?:[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+))*\s*$")
LIST_SEP = re.compile(r"\s*[,;]\s*")
BREAK_FILE = re.compile(r"^(breaks/)(.+-[0-9]+)(-[0-9]+\.json)$")
SUCCESSOR_KEYS = ("moved_to", "superseded_by", "duplicate_of", "merged_into", "merged_to", "replaced_by")
PHRASE_WORDS = 6
NULLABLE = ("supersedes", "superseded_by")   # a link removed here leaves null
KEPT_MAP = "renumbered.tsv"                 # old IDs on purpose: never read or rewritten
NOT_IDS = "not-ids.tsv"
SHORT_TEXT = 12                             # a shorter text in not-ids.tsv must occur once
OUTSIDE = (".claude", "tools", "docs")
TEXT_SUFFIXES = (".jsonl", ".json", ".tsv", ".md", ".txt", ".csv")
CODE_SUFFIXES = TEXT_SUFFIXES + (".py", ".ps1", ".sh", ".c", ".h", ".yaml", ".yml", ".toml")
DROPPED_KEY = ("moved_to",)                  # a link removed here leaves no key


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


# ---------------------------------------------------------------- short forms and mentions outside the catalog

LIST_NEXT = re.compile(r"(?:\s*(?:,|;|&|\u2013|\.\.|,?\s+(?:and|or|to|through))\s*(?:-[0-9]{2,4}|0[0-9]{2}|[1-9][0-9]{2}(?=\s*(?:[,;.)\]\"|]|$|and\b|or\b|to\b)))"
                       r"|/-?[0-9]{2,4}|\s+-[0-9]{3})(?![A-Za-z0-9_%]|[.:][0-9]|-[0-9A-Za-z])", re.M)
BARE = re.compile(r"(?:(?<![A-Za-z0-9_\-+/\\#])(?<![0-9][.:,])|(?<![^\s(,;/])[-#])0(?!00)[0-9]{2}(?:-0[0-9]{2})?(?![A-Za-z0-9_\-%]|[.:,][0-9])")

GROUPED = re.compile(r"(?<![0-9])[1-9][0-9]{0,2}(?: [0-9]{3})+(?![0-9])")          # 2 081 280 is one number


def short_forms(text, prefixes):
    """[(offset, end, kind)] of the ID mentions that are not full IDs, in order. prefixes: those of the records (EXT4-INV-DIR)."""
    areas = {p.split("-", 1)[1] for p in prefixes if "-" in p}
    areas |= {a[4:] for a in areas if a.startswith("INV-")}
    formats = "|".join(sorted({re.escape(p.split("-", 1)[0]) for p in prefixes}))
    names = "|".join(sorted(map(re.escape, areas), key=lambda a: (-len(a), a)))
    full = "|".join(sorted(map(re.escape, prefixes), key=lambda a: (-len(a), a)))
    out = []
    if areas:
        out += [(m.start(), m.end(), "area") for m in re.finditer(rf"(?<![A-Za-z0-9_-])(?:{names})-[0-9]{{2,4}}(?![A-Za-z0-9_]|-[A-Za-z0-9])", text)]
        out += [(m.start(), m.end(), "list") for m in re.finditer(rf"(?<![A-Za-z0-9_-])(?:{names})(?:-[0-9]{{2,4}}){{2,}}(?![A-Za-z0-9_-])", text)]
        out += [(m.start(), m.end(), "built") for m in re.finditer(rf"[}}s]-(?:{names})-(?:[0-9{{%$])", text)]
    out += [(m.start(), m.end(), "list") for m in re.finditer(rf"(?<![A-Za-z0-9_-])(?:{full})(?:-[0-9]{{2,4}}){{2,}}(?![A-Za-z0-9_-])", text)]
    out += [(m.start(), m.end(), "built") for m in re.finditer(
        rf"(?<![A-Za-z0-9_-])(?:(?:{full})-(?:\{{|%|\$|['\"]\s*[+%]|[0-9]+(?:\*(?!\*)|\[|\\d))|(?:{formats})-(?:\{{|%[sd]|\$))", text)]
    anchors = [e for _, e, k in out if k == "area"] + [m.end() for m in TOKEN.finditer(text) if SPLIT.match(m.group(0)).group(1) in prefixes]
    seen = set()
    for end in anchors:
        while True:
            m = LIST_NEXT.match(text, end)
            if not m:
                break
            digits = re.search(r"-?[0-9]+$", m.group(0))
            seen.add((m.start() + digits.start(), m.end()))
            end = m.end()
    out += [(a, b, "list") for a, b in seen]
    taken = [(a, b) for a, b, _ in out] + [m.span() for rx in (TOKEN, GROUPED) for m in rx.finditer(text)]
    inside = set()
    for a, b in taken:
        inside.update(range(a, b))
    out += [(m.start(), m.end(), "bare") for m in BARE.finditer(text) if m.start() not in inside]
    return sorted(out)


def not_ids(cat):
    """{file or '*': [text]} of catalog/<fs>/not-ids.tsv: numbers that look like a short form and are none."""
    path, out = cat / NOT_IDS, defaultdict(list)
    if path.is_file():
        for line in read_text(path).splitlines()[1:]:
            cells = line.split("\t")
            if len(cells) < 3 or not cells[1].strip() or not cells[2].strip():
                if line.strip():
                    raise Fail(2, f"{path}: a row needs file, text and reason: {line!r}")
                continue
            if cells[0] == "*" and len(cells[1]) < SHORT_TEXT:
                raise Fail(2, f"{path}: {cells[1]!r} is too short for every file: name the file or take a longer text")
            out[cells[0]].append(cells[1])
    return out


def find_short(name, text, prefixes, accepted, used=None):
    """[(file, line number, kind, form, context)], without the hits that a text of `accepted` covers. used: collects the texts found."""
    cover = set()
    for snippet in accepted:
        at, first = text.find(snippet), True
        while at >= 0:
            if not first and len(snippet) < SHORT_TEXT:
                raise Fail(2, f"{NOT_IDS}: {snippet!r} occurs more than once in {name}: take a longer text")
            if used is not None:
                used.add(snippet)
            cover.update(range(at, at + len(snippet)))
            at, first = text.find(snippet, at + 1), False
    if name.endswith(".jsonl") or "\\" in text:
        text = re.sub(r"\\[ntr]", "  ", text)          # an escape must not hide the number after it; same length
    if name == "map.tsv":                                 # its key column holds source text, not IDs
        text = re.sub(r"(?m)^[^\t\n]*\t[^\t\n]*", lambda m: " " * len(m.group(0)), text)
    out = []
    for a, b, kind in short_forms(text, prefixes):
        if all(i in cover for i in range(a, b)):
            continue
        around = re.sub(r"\s+", " ", text[max(0, a - 60):b + 30])
        out.append((name, text.count("\n", 0, a) + 1, kind, text[a:b], around))
    return out


def candidates(form, kind, st, heads):
    """The records that an area form can mean, each with the first words of its scenario or rule."""
    if kind != "area":
        return ""
    ids = sorted({f"{f}-{i}{form}" for f in {p.split("-", 1)[0] for p in st.prefixes} for i in ("", "INV-")} & st.known)
    return " | ".join(f"{i}: {heads[i]}" for i in ids) or "no record has it today"


def code_files(path):
    if path.is_file():
        return [path]
    return sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in CODE_SUFFIXES
                  and not {"__pycache__", ".corpus-work", "worktrees", "node_modules"} & set(p.relative_to(path).parts))


def outside_mentions(root, cat, st):
    """[(file, line, old, new or 'deleted')] of the full IDs outside the catalog that this run changes."""
    out = []
    for top in OUTSIDE:
        for p in code_files(root / top) if (root / top).is_dir() else []:
            if cat.resolve() in p.resolve().parents:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            for m in TOKEN.finditer(text):
                tok = m.group(0)
                if tok in st.deleted or st.new.get(tok, tok) != tok:
                    out.append((p.relative_to(root).as_posix(), text.count("\n", 0, m.start()) + 1, tok, st.new.get(tok, "deleted")))
    return out


def write_rows(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join("\t".join(map(str, r)) for r in [header, *rows]) + "\n", encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("catalog", help="catalog/<fs>")
    ap.add_argument("--root", default=".", help="where .corpus-work/<fs>/ lives (default: the current directory)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report")
    ap.add_argument("--strict", action="store_true", help="a mention of a deleted record that has no successor is an error (exit 1)")
    ap.add_argument("--follow", nargs="+", action="extend", default=[], metavar="PATH", help="files or folders outside the catalog to rewrite too")
    ap.add_argument("--leave-outside", action="store_true", help="go on although files outside keep IDs that change")
    ap.add_argument("--keep-map", action="store_true", help=f"write the id-map to the catalog too ({KEPT_MAP})")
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
    root = Path(args.root)
    readme, images = cat / "README.md", root / "images" / fmt
    if readme.is_file() and re.search(r"\bIDs\s+are\s+permanent\b", readme.read_text(encoding="utf-8", errors="replace"), re.I):
        raise Fail(1, f"{fmt}: its README says that the IDs are permanent, nothing written")
    if images.is_dir() and any(images.iterdir()):
        raise Fail(1, f"{fmt}: it has images, which hold the IDs as names, so the IDs stay; nothing written")
    work = root / ".corpus-work" / fmt
    broken = sorted(cat.rglob("*.tmp"))
    if broken:
        raise Fail(2, f"{broken[0]}: left by a run that broke off; restore the catalog from git first")
    files = sorted(p for p in cat.rglob("*") if p.is_file() and not p.name.endswith(".tmp") and p.name not in (KEPT_MAP, NOT_IDS))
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
    skill = root / ".claude" / "skills" / f"corpus-{fmt}"
    follow = {p.relative_to(root).as_posix(): p for p in code_files(skill)} if skill.is_dir() else {}
    for name in args.follow:
        if not (root / name).exists():
            raise Fail(2, f"--follow {name}: not found under {root}")
        follow.update({p.relative_to(root).as_posix(): p for p in code_files(root / name)})
    follow = {rel: p for rel, p in follow.items() if cat.resolve() not in p.resolve().parents}
    accepted, short, used = not_ids(cat), [], set()
    for rel, (_, text) in texts.items():
        if rel in parsed:                                 # a retired record goes, and its short forms with it
            text = "\n".join("" if isinstance(o, dict) and o.get("id") in st.deleted else body for body, _, o in parsed[rel])
        short += find_short(rel, text, st.prefixes, accepted["*"] + accepted[rel], used)
    for rel, p in sorted(follow.items()):
        short += find_short(rel, p.read_text(encoding="utf-8", errors="replace"), st.prefixes, accepted["*"] + accepted[rel], used)
    unused = [t for ts in accepted.values() for t in ts if t not in used]
    if unused:
        raise Fail(2, f"{NOT_IDS}: {len(unused)} text(s) found nowhere, first {unused[0]!r}: correct or delete the row")
    lists = {"short": work / "short-forms.tsv", "outside": work / "outside.tsv"}
    for p in lists.values():
        if p.is_file():
            p.unlink()                                    # an old list must not look like today's
    if short:
        heads = {rid: " ".join(str(o.get("scenario") or o.get("rule") or "").split()[:12]) for rid, _, o in records}
        write_rows(lists["short"], ("file", "line", "kind", "form", "context", "can mean"), [r + (candidates(r[3], r[2], st, heads),) for r in short])
        kinds = ", ".join(f"{sum(r[2] == k for r in short)} {k}" for k in ("area", "list", "bare", "built"))
        raise Fail(1, f"{len(short)} short form(s) of IDs left ({kinds}), nothing written: {lists['short'].as_posix()}; "
                      f"first: {short[0][0]}:{short[0][1]} {short[0][3]}")
    outside = outside_mentions(root, cat, st)
    if outside:
        write_rows(lists["outside"], ("file", "line", "old", "new"), outside)
    left = [r for r in outside if r[0] not in follow]
    if left and not args.leave_outside:
        raise Fail(1, f"{len(left)} mention(s) outside the catalog of IDs that change, in {len({r[0] for r in left})} file(s), nothing written: "
                      f"{lists['outside'].as_posix()}; first: {left[0][0]}:{left[0][1]} {left[0][2]}. Name the files with --follow, or pass --leave-outside")
    if "pruned.tsv" in texts:
        for number, line in enumerate(texts["pruned.tsv"][1].split("\n"), 1):
            m = TOKEN.search(line.split("\t")[0])
            if number > 1 and m and m.group(0) in st.deleted:
                raise Fail(1, f"pruned.tsv:{number}: {m.group(0)} is deleted by this run, nothing written: put the rule's text in its place")
    followed = {}
    for rel, p in follow.items():
        try:
            text = p.read_bytes().decode("utf-8")
        except UnicodeDecodeError as e:
            raise Fail(2, f"{rel}: not UTF-8 ({e.reason} at byte {e.start})")
        gone = [m for m in TOKEN.finditer(text) if m.group(0) in st.deleted]
        if gone:
            raise Fail(1, f"{rel}:{text.count(chr(10), 0, gone[0].start()) + 1} names {gone[0].group(0)}, which this run deletes "
                          f"({len(gone)} such mention(s) in the file), nothing written: settle it by hand first")
        new = TOKEN.sub(lambda m: st.new.get(m.group(0), m.group(0)), text)
        if new != text:
            followed[rel] = (p, new)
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
    if args.strict and st.unresolved:
        raise Fail(1, f"{st.unresolved} mention(s) of deleted records without a successor (--strict), nothing written; --report FILE lists them as NEUTRAL")
    post_check(new_texts, st)
    moves = {}  # break files: old relative path -> new one, or None when the record is deleted
    for rel in new_texts:
        m = BREAK_FILE.match(rel)
        if not m:
            continue
        old, new = m[2], st.new.get(m[2])
        if new is None and old not in st.deleted:
            raise Fail(1, f"{rel}: no record {old}")
        moves[rel] = m[1] + new + m[3] if new else None
        if new and new != old:
            num = m[3][:-len(".json")]
            if new_texts[rel].count(f'"{old}{num}"') != 1:
                raise Fail(1, f'{rel}: "id" is not {old}{num}')
            new_texts[rel] = new_texts[rel].replace(f'"{old}{num}"', f'"{new}{num}"')
    if not args.dry_run:
        rows = [f"{o}\t{n}\trenamed" for o, n in sorted(st.new.items())]
        rows += [f"{o}\t{st.new[st.succ[o]]}\tsuccessor" if o in st.succ else f"{o}\t-\tneutral" for o in sorted(st.deleted)]
        dangling = [f"{o}\t-\tdangling" for o in sorted(dangling_ids(texts, st))]
        write_rows(work / "id-map.tsv", ("old", "new", "kind"), [(r,) for r in rows + dangling])     # first: a broken run can be traced
        changed = [(texts[rel][0], new) for rel, new in new_texts.items() if new != texts[rel][1] and moves.get(rel, rel) == rel]
        changed += [(cat / to, new_texts[rel]) for rel, to in moves.items() if to and to != rel] + list(followed.values())
        if args.keep_map:
            kept, today = cat / KEPT_MAP, datetime.date.today().isoformat()
            before = read_text(kept).rstrip("\n") if kept.is_file() else "old\tnew\tkind\trun"
            changed.append((kept, "\n".join([before, *(f"{r}\t{today}" for r in rows)]) + "\n"))
        ready = []
        try:
            for p, new in changed:                        # every new text is on disk before the first file is replaced
                tmp = p.with_name(p.name + ".tmp")
                ready.append((tmp, p))
                tmp.write_bytes(new.encode("utf-8"))
        except OSError as e:
            for tmp, _ in ready:
                if tmp.is_file():
                    tmp.unlink()
            raise Fail(1, f"cannot write ({e}), nothing replaced")
        for rel, to in moves.items():                     # all aside first: a new name may be another file's old one
            if to != rel:
                texts[rel][0].unlink()
        for tmp, p in ready:
            os.replace(tmp, p)
    print(line)
    if outside:
        print(f"outside the catalog: {len(outside)} mention(s) that change, {len(outside) - len(left)} in the skill and --follow files, {len(left)} left as they are: "
              f"{(work / 'outside.tsv').as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
