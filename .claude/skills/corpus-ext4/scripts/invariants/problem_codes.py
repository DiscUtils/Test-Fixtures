#!/usr/bin/env python3
"""problem_codes.py - list every e2fsck problem code (PR_* in e2fsck/problem.h) joined with
its entry in the problem_table[] initializer in e2fsck/problem.c.

Run:   python problem_codes.py [--src-root DIR] [--e2fsprogs-tag v1.47.4] [--linux-tag v7.3] --out FILE.tsv
Needs: Python 3.8+ and git (git is used only when <src-root>/e2fsprogs/<tag> is absent: then
       `git show <tag>:<path>` is run in any git checkout found under <src-root>/e2fsprogs/).
Source root: --src-root, else $CORPUS_SRC, else ~/.cache/corpus-src.
--linux-tag is accepted for a uniform command line; this list reads only e2fsprogs.

TSV columns: item, group, value, key (item|group|value, unique), ref, how, notes; --at-tag NAME=TAG pins a source tag. Sorted by group, then item.
Every row is read by text pass (how = text-only): problem.h is a list of one-line #defines and
problem_table[] is one brace-balanced initializer, so no C parser is needed.

Group rule: the pass is taken from bits 12 and up of the code value (0x0pp000), the same ranges
problem.h puts under its "Pass N errors" comments:
  0x00xxxx pass0 (pre-pass 1), 0x010xxx pass1, 0x011xxx pass1b,
  0x012xxx pass1c, 0x013xxx pass1d, 0x014xxx pass1e, 0x02xxxx pass2, 0x030xxx pass3,
  0x031xxx pass3a, 0x04xxxx pass4, 0x05xxxx pass5, 0x06xxxx post (post-pass 5).
The group is cross-checked against the symbol's own PR_<n>_ prefix; a disagreement is an error.
Latch defines (PR_LATCH_*), the PR_LATCH(x) macro and PRL_* flags are not codes (rule: a code is
`#define PR_<digit>...` with a numeric value).

Exit status: non-zero on a missing file, a table that cannot be parsed, a timeout, a define whose
group disagrees with its prefix, or a self-check mismatch (define count vs table entry count,
defines without an entry, entries without a define). It never prints a default in place of an error.
"""
import argparse, os, re, subprocess, sys, time

FILE_LIMIT = 60
TOTAL_LIMIT = 600
T0 = time.time()

GROUPS = {0x000: 'pass0', 0x010: 'pass1', 0x011: 'pass1b', 0x012: 'pass1c', 0x013: 'pass1d',
          0x014: 'pass1e', 0x020: 'pass2', 0x030: 'pass3', 0x031: 'pass3a', 0x040: 'pass4',
          0x050: 'pass5', 0x060: 'post'}
PREFIX = {'0': 'pass0', '1': 'pass1', '1B': 'pass1b', '1C': 'pass1c', '1D': 'pass1d', '1E': 'pass1e',
          '2': 'pass2', '3': 'pass3', '3A': 'pass3a', '4': 'pass4', '5': 'pass5', '6': 'post'}


EXPLAINED_NO_ENTRY = {
    'PR_1_ALLOCATE_CASEFOLDED_DIRLIST': ('e2fsck/pass1.c', 'allocation-failure code for the casefolded directory list'),
}


def die(msg):
    sys.stderr.write('problem_codes.py: ERROR: ' + msg + '\n')
    sys.exit(2)


def read_source(root, name, tag, path):
    if time.time() - T0 > TOTAL_LIMIT:
        die('total time limit exceeded')
    tree = os.path.join(root, name, tag)
    full = os.path.join(tree, path)
    if os.path.isdir(tree):
        if not os.path.isfile(full):
            die('missing file %s' % full)
        with open(full, encoding='utf-8', errors='replace', newline='') as f:
            return f.read()
    base = os.path.join(root, name)
    if not os.path.isdir(base):
        die('source root has no %s directory: %s' % (name, base))
    for d in sorted(os.listdir(base)):
        g = os.path.join(base, d)
        if os.path.exists(os.path.join(g, '.git')):
            r = subprocess.run(['git', '-C', g, 'show', '%s:%s' % (tag, path)], capture_output=True,
                               timeout=FILE_LIMIT)
            if r.returncode == 0:
                return r.stdout.decode('utf-8', 'replace')
    die('file %s not found at tag %s in %s (no tree and no git checkout has it)' % (path, tag, base))


def blank_comments(text):
    """Replace comments by spaces (newlines kept) so line numbers survive; strings are skipped."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == '\\' else 1
            out.append(text[i:j + 1]); i = j + 1
        elif text.startswith('/*', i):
            j = text.find('*/', i + 2)
            if j < 0:
                die('unterminated comment')
            out.append(re.sub(r'[^\n]', ' ', text[i:j + 2])); i = j + 2
        elif text.startswith('//', i):
            j = text.find('\n', i)
            j = n if j < 0 else j
            out.append(' ' * (j - i)); i = j
        else:
            out.append(c); i += 1
    return ''.join(out)


def parse_defines(h):
    codes = {}
    clean = blank_comments(h)
    for ln, line in enumerate(clean.split('\n'), 1):
        m = re.match(r'\s*#\s*define\s+(PR_[0-9][0-9A-Z]*_\w+)\s+(0x[0-9A-Fa-f]+)\s*$', line)
        if m:
            sym = m.group(1)
            if sym in codes:
                die('duplicate define %s' % sym)
            codes[sym] = (int(m.group(2), 16), m.group(2), ln)
    return codes


def split_top(s):
    """Split on commas at paren/brace depth 0, outside strings."""
    parts, depth, cur, i = [], 0, [], 0
    while i < len(s):
        c = s[i]
        if c == '"':
            j = i + 1
            while s[j] != '"':
                j += 2 if s[j] == '\\' else 1
            cur.append(s[i:j + 1]); i = j + 1; continue
        if c in '({':
            depth += 1
        elif c in ')}':
            depth -= 1
        if c == ',' and depth == 0:
            parts.append(''.join(cur)); cur = []
        else:
            cur.append(c)
        i += 1
    tail = ''.join(cur)
    if tail.strip():
        parts.append(tail)
    return parts


def message_text(arg):
    lits = re.findall(r'"((?:[^"\\]|\\.)*)"', arg)
    return ''.join(lits)


def parse_table(c):
    clean = blank_comments(c)
    m = re.search(r'static\s+struct\s+e2fsck_problem\s+problem_table\s*\[\s*\]\s*=\s*\{', clean)
    if not m:
        die('problem_table[] initializer not found in problem.c')
    start = m.end()
    i, n, entries = start, len(clean), []
    while i < n:
        ch = clean[i]
        if ch.isspace() or ch == ',':
            i += 1
        elif ch == '}':
            break
        elif ch == '{':
            depth, j = 1, i + 1
            while depth:
                if j >= n:
                    die('unbalanced braces in problem_table')
                if clean[j] == '"':
                    j += 1
                    while clean[j] != '"':
                        j += 2 if clean[j] == '\\' else 1
                elif clean[j] == '{':
                    depth += 1
                elif clean[j] == '}':
                    depth -= 1
                j += 1
            body = clean[i + 1:j - 1]
            line = clean.count('\n', 0, i) + 1
            entries.append((line, split_top(body)))
            i = j
        else:
            die('unexpected text in problem_table at line %d: %r' % (clean.count('\n', 0, i) + 1, clean[i:i + 30]))
    else:
        die('problem_table[] has no closing brace')
    if not entries or entries[-1][1] and entries[-1][1][0].strip() != '0':
        die('problem_table[] does not end with the { 0 } terminator')
    return entries[:-1]


def one_line(s):
    return re.sub(r'\s+', ' ', s).strip().replace('\t', ' ')


HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes\n"


def keyed_rows(rows, fail):
    """(item, group, value, ref, how, notes) rows -> rows with the key column `item|group|value` after value.
    Calls fail() on a tab/newline in item, group or value, and on a key that is not unique within the list."""
    out, seen, dups = [], set(), []
    for r in rows:
        r = tuple(r)
        if any(c in x for x in r[:3] for c in "\t\n\r"):
            fail("tab or newline in item/group/value: %r" % (r[:3],))
        key = "%s|%s|%s" % r[:3]
        if key in seen:
            dups.append(key)
        seen.add(key)
        out.append(r[:3] + (key,) + r[3:])
    if dups:
        fail("%d duplicate key(s), first: %s" % (len(dups), "; ".join(dups[:5])))
    return out


def apply_at_tag(a, fail):
    for spec in a.at_tag:
        name, _, tag = spec.partition("=")
        if name == "linux" and tag:
            a.linux_tag = tag
        elif name == "e2fsprogs" and tag:
            a.e2fsprogs_tag = tag
        else:
            fail("--at-tag wants linux=TAG or e2fsprogs=TAG, got %r" % spec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    ap.add_argument('--linux-tag', default='v7.3')
    ap.add_argument('--e2fsprogs-tag', default='v1.47.4')
    ap.add_argument('--out', default='.corpus-work/ext4/lists/invariant/problem-codes.tsv')
    ap.add_argument('--at-tag', action='append', default=[], metavar='NAME=TAG',
                    help='pin a source tag: linux=TAG or e2fsprogs=TAG (repeatable; overrides --linux-tag/--e2fsprogs-tag)')
    a = ap.parse_args()
    apply_at_tag(a, die)
    root, tag = a.src_root, a.e2fsprogs_tag

    h = read_source(root, 'e2fsprogs', tag, 'e2fsck/problem.h')
    c = read_source(root, 'e2fsprogs', tag, 'e2fsck/problem.c')
    codes = parse_defines(h)
    entries = parse_table(c)

    table = {}
    for line, parts in entries:
        if len(parts) < 3:
            die('problem.c:%d table entry has %d fields' % (line, len(parts)))
        code = parts[0].strip()
        if not re.fullmatch(r'PR_\w+', code):
            die('problem.c:%d entry does not start with a PR_ symbol: %r' % (line, code))
        if code in table:
            die('problem.c:%d duplicate table entry %s' % (line, code))
        table[code] = (line, parts)

    # self-check: second count = plain regex over the raw text
    raw_defs = len(re.findall(r'(?m)^[ \t]*#[ \t]*define[ \t]+PR_[0-9][0-9A-Z]*_\w+[ \t]+0x[0-9A-Fa-f]+', h))
    raw_ents = len(re.findall(r'(?m)^[ \t]*\{[ \t]*PR_[0-9]\w*[ \t]*,', c))
    problems = []
    if raw_defs != len(codes):
        problems.append('define count: regex %d vs parser %d' % (raw_defs, len(codes)))
    if raw_ents != len(table):
        problems.append('table entry count: regex %d vs parser %d' % (raw_ents, len(table)))
    no_entry = sorted(s for s in codes if s not in table)
    # A define with no table entry is accepted only when listed here with its reason AND the
    # script confirms the symbol is used by a fix_problem call in the named file.
    explained = {}
    for sym, (usefile, why) in EXPLAINED_NO_ENTRY.items():
        if sym in no_entry:
            src = read_source(root, 'e2fsprogs', tag, usefile)
            m = re.search(r'fix_problem\(\s*ctx\s*,\s*%s(?![A-Za-z0-9_])' % sym, src)
            if not m:
                problems.append('%s: expected a fix_problem call in %s' % (sym, usefile))
                continue
            explained[sym] = '%s; used at %s:%d with no problem_table entry' % (why, usefile, src.count(chr(10), 0, m.start()) + 1)
    no_entry = [s for s in no_entry if s not in explained]
    no_define = sorted(s for s in table if s not in codes)
    if no_entry:
        problems.append('defines with no table entry: %s' % ', '.join(no_entry))
    if no_define:
        problems.append('table entries with no define: %s' % ', '.join(no_define))
    if len(codes) - len(explained) != len(table):
        problems.append('#define PR_<n> code lines %d (minus %d explained) != table entries %d' % (len(codes), len(explained), len(table)))
    values = {}
    for s, (v, _, _) in codes.items():
        if v in values:
            problems.append('value %#x used by %s and %s' % (v, values[v], s))
        values[v] = s

    rows = []
    for sym, (v, vtxt, ln) in codes.items():
        g = GROUPS.get(v >> 12)
        if g is None:
            problems.append('%s value %s is in no known pass range' % (sym, vtxt)); continue
        pre = re.match(r'PR_([0-9][0-9A-Z]*)_', sym).group(1)
        if PREFIX.get(pre) != g:
            problems.append('%s: prefix says %s, value %s says %s' % (sym, PREFIX.get(pre), vtxt, g))
        if sym in table:
            tl, p = table[sym]
            p = [x.strip() for x in p] + [''] * 7
            flags = [f.strip() for f in p[3].split('|')] if p[3] else []
            latch = [f for f in flags if f.startswith('PR_LATCH_')]
            other = [f for f in flags if not f.startswith('PR_LATCH_')]
            note = 'prompt=%s; flags=%s; latch=%s; second_code=%s; count=%s; max_count=%s; message="%s"; table=problem.c:%d' % (
                p[2] or 'none', ' | '.join(other) or '0', ' | '.join(latch) or 'none', p[4] or '0', p[5] or '0',
                p[6] or '0', one_line(message_text(p[1])), tl)
        else:
            note = 'defined in problem.h, no problem_table entry' + ('; ' + explained[sym] if sym in explained else '')
        rows.append((sym, g, vtxt, 'e2fsprogs:e2fsck/problem.h:%d' % ln, 'text-only', note))
    for sym in no_define:
        tl, p = table[sym]
        rows.append((sym, 'none', '', 'e2fsprogs:e2fsck/problem.c:%d' % tl, 'text-only',
                     'problem_table entry with no #define in problem.h'))
    rows.sort(key=lambda r: (r[1], r[0]))
    rows = keyed_rows(rows, die)

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8', newline='') as f:
        f.write(HEADER)
        for r in rows:
            f.write('\t'.join(r) + '\n')
    sys.stderr.write('rows=%d defines=%d table=%d\n' % (len(rows), len(codes), len(table)))
    if problems:
        for p in problems:
            sys.stderr.write('SELF-CHECK FAIL: ' + p + '\n')
        sys.exit(1)
    sys.stderr.write('self-check ok: %d code defines == %d table entries\n' % (len(codes), len(table)))


if __name__ == '__main__':
    main()
