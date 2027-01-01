#!/usr/bin/env python3
"""Anchor lists from Microsoft's published NTFS structures (win32 DevNotes) and [MS-FSCC].

Usage: python spec-ms.py <src-root> <repo-root>
Writes under <repo-root>/.corpus-work/ntfs/lists/:
  on-disk/spec-ms.tsv      struct members (offsets computed from the C declaration with natural alignment),
                           DevNotes value tables and flags, the reserved MFT segment numbers, and from ms-fscc:
                           attribute names, reserved file and stream names, file attributes, reparse tag bits,
                           reparse tags, reparse data buffer fields and values.
  invariant/spec-rules.tsv DevNotes sentences with must/should/shall (value MUST/SHOULD/SHALL), and the other
                           constraint sentences (always, cannot, no two; value ALWAYS/CANNOT/NO-TWO).
Self-check: C members are counted a second way (the member list of the page), fscc table rows against their
header lines, every list non-empty, keys unique. Exit non-zero on anything else. Python 3.9+, stdlib only.
"""
import re
import sys
from pathlib import Path

WIN32 = "bc82a65f74ef2c4f2f44a3d7db5f7cfebfdc3583"
FSCC = "251121"
PAGES = ["attribute-list-entry", "attribute-record-header", "file-name", "file-record-segment-header",
         "mft-segment-reference", "multi-sector-header", "standard-information", "master-file-table"]
# type -> (size, alignment); UPDATE_SEQUENCE_ARRAY is variable
TYPES = {"UCHAR": (1, 1), "WCHAR": (2, 2), "USHORT": (2, 2), "ULONG": (4, 4), "ATTRIBUTE_TYPE_CODE": (4, 4),
         "LONGLONG": (8, 8), "ULONGLONG": (8, 8), "VCN": (8, 8), "MFT_SEGMENT_REFERENCE": (8, 4),
         "FILE_REFERENCE": (8, 4), "MULTI_SECTOR_HEADER": (8, 2), "UPDATE_SEQUENCE_ARRAY": (None, 2)}
ROWS, RULES = [], []


def die(msg):
    sys.exit("spec-ms: " + msg)


def add(item, group, value, ref, notes=""):
    notes = re.sub(r"\s+", " ", notes).strip()[:400]
    ROWS.append((item, group, value, "%s|%s|%s" % (item, group, value), ref, "text", notes))


def plain(s):
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = s.replace("**", "").replace("\\_", "_").replace("\\[", "[").replace("\\]", "]").replace("\\*", "*").replace("\\", "\\")
    return re.sub(r"\s+", " ", s).strip()


def struct(page, lines, rel):
    start = next((i for i, l in enumerate(lines) if l.startswith("typedef struct")), None)
    if start is None:
        return 0
    name = re.search(r"struct\s+_(\w+)", lines[start]).group(1)
    end = next(i for i in range(start, len(lines)) if lines[i].startswith("}"))
    off, stack, count = 0, [], 0
    for i in range(start + 1, end):
        l = lines[i].strip()
        m = re.match(r"(union|struct)\s*\{$", l)
        if m:
            align = 8 if m.group(1) == "union" else 1
            off = (off + 7) // 8 * 8 if m.group(1) == "union" else off
            stack.append((m.group(1), off, []))
            continue
        m = re.match(r"\}\s*(\w+);$", l)
        if m:
            kind, base, _ = stack.pop()
            if kind == "struct":
                off = base  # members of a union start at the same offset
            continue
        m = re.match(r"(\w+)\s+(\w+)(?:\[(\w+)\])?;$", l)
        if not m:
            die("%s: cannot parse member line %d: %r" % (page, i + 1, l))
        typ, member, n = m.group(1), m.group(2), m.group(3)
        if typ not in TYPES:
            die("%s: unknown type %s" % (page, typ))
        size, al = TYPES[typ]
        off = (off + al - 1) // al * al
        inner = [s for s in stack if s[0] == "struct"]
        prefix = ("Resident." if member.startswith("Value") and inner else "")
        if inner:
            prefix = "Resident." if re.search(r"Resident\b", " ".join(lines[start:end])) else ""
            later = next(x for x in lines[i:end] if re.match(r"\s*\}\s*\w+;", x))
            prefix = later.strip().strip("};").strip() + "."
        if size is None:
            val = "%d:var" % off
        elif n:
            cnt = int(n, 0)
            if member.endswith("Name") and cnt == 1:
                val = "%d:var" % off
            else:
                val = "%d:%d" % (off, size * cnt)
        else:
            val = "%d:%d" % (off, size)
        add(prefix + member, name, val, "%s:%d" % (rel, i + 1), "type %s%s; offset computed from the declaration"
            % (typ, "[%s]" % n if n else ""))
        count += 1
        if size is not None:
            off += size * (int(n, 0) if n else 1)
    text = "\n".join(lines)
    described = set(re.findall(r"^\*\*(\w+)\*\*\s*$", text, re.M)) - {"Form", "Resident", "Nonresident"}
    declared = {r[0].split(".")[-1] for r in ROWS if r[1] == name}
    if described - declared or declared - described - {"Reserved"}:
        die("%s: declaration and member list differ: %s / %s" % (page, described - declared, declared - described))
    return count


def values(page, lines, rel):
    member = None
    group = None
    for l in lines:
        m = re.search(r"struct\s+_(\w+)", l)
        if m:
            group = m.group(1)
            break
    for i, l in enumerate(lines):
        m = re.match(r"^\*\*(\w+)\*\*\s*$", l)
        if m:
            member = m.group(1)
        m = re.search(r"<dt>\*\*(\$?[\w\\]+)\*\*</dt>\s*<dt>(0x[0-9A-Fa-f]+)</dt>", l)
        if m and l.startswith("|"):
            cols = l.split("|")
            add(plain(m.group(1)), "%s.%s values" % (group, member), m.group(2), "%s:%d" % (rel, i + 1), plain(cols[2]))
        m = re.search(r"\*\*(FILE\\?_[\w\\]+|ATTRIBUTE\\?_[\w\\]+)\*\*\s*\((0x[0-9A-Fa-f]+)\)", l)
        if m:
            add(plain(m.group(1)), "%s.%s values" % (group, member), m.group(2), "%s:%d" % (rel, i + 1))
        m = re.match(r"^-\s+(\d+): (.+)$", l)
        if m and page == "master-file-table":
            add(plain(m.group(2)), "MFT reserved segments", m.group(1), "%s:%d" % (rel, i + 1))
        if page == "master-file-table" and "0xFFFFFFFF ($END)" in l:
            add("$END", "attribute list terminator", "0xFFFFFFFF", "%s:%d" % (rel, i + 1))


def rules(page, lines, rel):
    fence, front, n = False, 0, 0
    for i, l in enumerate(lines):
        if l.strip() == "---" and front < 2:
            front += 1
            continue
        if front < 2:
            continue
        if l.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        for s in re.split(r"(?<=[.:])\s+(?=[A-Z])", plain(l)):
            m = re.search(r"\b(must|should|shall|always|cannot|no two)\b", s, re.I)
            if m:
                n += 1
                RULES.append(("%s#%d" % (page, n), page, m.group(1).upper().replace(" ", "-"), "%s:%d" % (rel, i + 1), s))


def fscc(path, rel):
    lines = path.read_text(encoding="utf-8").split("\n")
    heads = [(i, m.group(1), m.group(2)) for i, m in
             ((i, re.match(r"^#+ (\d+(?:\.\d+)*) (.+)$", l)) for i, l in enumerate(lines)) if m]

    def section(num):
        for k, (i, n, t) in enumerate(heads):
            if n == num:
                return i, (heads[k + 1][0] if k + 1 < len(heads) else len(lines)), "%s %s" % (n, t)
        die("ms-fscc: section %s not found" % num)

    def pipe_rows(num, pattern, group_suffix, fn):
        a, b, title = section(num)
        got = 0
        for i in range(a, b):
            if " | " not in lines[i]:
                continue
            left, right = lines[i].split(" | ", 1)
            m = re.match(pattern, left.strip())
            if m:
                fn(m, right, i, title + group_suffix)
                got += 1
        want = sum(1 for i in range(a, b) if " | " in lines[i] and not re.match(
            r"(Value|Attribute Name|Filename|NTFS Internal Stream Names|\d) \|", lines[i]) and re.match(r"[A-Z$\\]", lines[i])
            and not lines[i].startswith(("M | R", "ReparseDataLength |", "SubstituteNameOffset |", "PrintNameOffset |")))
        if got != want or not got:
            die("ms-fscc %s: %d rows matched, %d table lines" % (num, got, want))

    ref = lambda i: "%s:%d" % (rel, i + 1)
    for num, pat in (("5.2", r"(\$\w+)$"), ("5.3", r"(\\\$[\w\\$.]+)$"), ("5.4", r"(\$\w+)$")):
        pipe_rows(num, pat, "", lambda m, r, i, g: add(m.group(1), g, "name", ref(i), r))
    pipe_rows("2.6", r"(FILE_ATTRIBUTE_\w+) (0x[0-9A-Fa-f]+)$", "",
              lambda m, r, i, g: add(m.group(1), g, m.group(2), ref(i), r))
    pipe_rows("2.1.2.1", r"(IO_REPARSE_TAG_\w+) (0x[0-9A-Fa-f]+)$", "",
              lambda m, r, i, g: add(m.group(1), g, m.group(2), ref(i), r))
    a, b, title = section("2.1.2.1")
    bit = 0
    for i in range(a, b):
        m = re.match(r"(M|R|N|D|Reserved|Value) \((\d+) (bits?|bytes)\): (.*)$", lines[i])
        if m:
            width = int(m.group(2)) * (8 if m.group(3) == "bytes" else 1)
            high = 31 - bit
            add(m.group(1), title + " tag bits", "b%d:%d" % (high - width + 1, width), ref(i), m.group(4))
            bit += width
    if bit != 32:
        die("ms-fscc: reparse tag bits add to %d, not 32" % bit)
    for num in ("2.1.2.2", "2.1.2.3", "2.1.2.4", "2.1.2.5", "2.1.2.6", "2.1.2.7"):
        a, b, title = section(num)
        off, got, first = 0, 0, None
        for i in range(a, b):
            m = re.match(r"(\w+)\s+\((\d+|variable)(?: bytes?)?\):\s*(.*)$", lines[i])
            if m:
                name, size, text = m.groups()
                first = first or name
                add(name, title, "%s:%s" % ("?" if off is None else off, "var" if size == "variable" else size), ref(i), text)
                got += 1
                if size == "variable":
                    # GenericReparseBuffer is a container: its Type field starts where it starts
                    off = off if name == "GenericReparseBuffer" else None
                elif off is not None:
                    off += int(size)
            m = re.match(r"((?:SYMLINK|NFS_SPECFILE)_\w+ )?(0x[0-9A-Fa-f]{8,16}) \| (.*)$", lines[i])
            if m:
                add((m.group(1) or "(no flag)").strip(), title + " values", m.group(2), ref(i), m.group(3))
        if first != "ReparseTag":
            die("ms-fscc %s: first field is %s" % (num, first))


def main():
    if len(sys.argv) != 3:
        die("usage: spec-ms.py <src-root> <repo-root>")
    src, repo = Path(sys.argv[1]), Path(sys.argv[2])
    base = src / "win32" / WIN32 / "desktop-src/DevNotes"
    for page in PAGES:
        p = base / (page + ".md")
        if not p.is_file():
            die("missing " + str(p))
        lines = p.read_text(encoding="utf-8-sig").split("\n")
        rel = "win32:desktop-src/DevNotes/%s.md" % page
        n = struct(page, lines, rel)
        if not n and page != "master-file-table":
            die("%s: no struct" % page)
        values(page, lines, rel)
        rules(page, lines, rel)
    f = src / "ms-fscc" / FSCC / "ms-fscc.txt"
    if not f.is_file():
        die("missing " + str(f))
    fscc(f, "ms-fscc:ms-fscc.txt")
    keys = [r[3] for r in ROWS]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    if dup:
        die("duplicate keys: %s" % dup[:5])
    if not RULES:
        die("no rules")
    lists = repo / ".corpus-work/ntfs/lists"
    for sub, name, head, rows in (("on-disk", "spec-ms.tsv", "item\tgroup\tvalue\tkey\tref\thow\tnotes", ROWS),
                                  ("invariant", "spec-rules.tsv", "item\tgroup\tvalue\tkey\tref\thow\tnotes",
                                   [(a, b, c, "%s|%s|%s" % (a, b, c), d, "text", e) for a, b, c, d, e in RULES])):
        (lists / sub).mkdir(parents=True, exist_ok=True)
        (lists / sub / name).write_text(head + "\n" + "".join("\t".join(r) + "\n" for r in rows),
                                        encoding="utf-8", newline="\n")
    print("spec-ms: %d layout rows, %d rule sentences" % (len(ROWS), len(RULES)))


if __name__ == "__main__":
    main()
