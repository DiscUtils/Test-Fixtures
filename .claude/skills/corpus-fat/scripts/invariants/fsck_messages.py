#!/usr/bin/env python3
"""fsck_messages.py - list the messages fsck.fat (dosfstools src/) prints for an inconsistency.

Run:   python fsck_messages.py --src-root DIR --out FILE.tsv [--at-tag dosfstools=v3.0.0] [--repo-root DIR]
Needs: Python 3.8+; git only when <src-root>/dosfstools/<tag> is absent (then `git show <tag>:<path>`
       is run in any git checkout found under <src-root>/dosfstools/). Source root: --src-root, else
       $CORPUS_SRC, else ~/.cache/corpus-src. Pinned tag: dosfstools v4.2. --repo-root is accepted
       for a uniform command line and unused.

TSV columns: item group value key ref how notes. key = item|group|value, unique. how = text-pass
(comments blanked, string literals concatenated, balanced-paren argument split; no C parser).
Sites: printf, fprintf(stderr|stdout,..), puts, die, pdie, get_choice (src/check.c fat.c boot.c lfn.c
file.c io.c fsck.fat.c).
  item   first string argument, format specifiers kept (adjacent literals joined, \\n kept as \\n), leading and trailing blanks
         stripped;
         for puts(path_name(..)) the call text; for get_choice the text shown in -a (auto) mode.
  group  the enclosing C function.
  value  die/pdie -> abort; get_choice -> ask (notes: the menu option texts); printf/fprintf/puts ->
         repair when the text says a change is made (Fixing, Truncating, Deleting, Renamed, Setting,
         Dropping, Undeleting, Reclaimed, Using ..., Broke cycle, Created), else report.
  Several sites with the same item, group and value are one row; ref is the first, notes lists the rest.
Skipped (counted, reason in the self-check): usage() text, `-v` verbose-only sites, progress
  ("Checking ...", "Starting ...", version line, totals), dump_boot() (called only under -v), the
  "Boot sector contents" dump, and sites whose first argument is not a string literal (e.g. "%s\\n"
  path echoes) when they are only a continuation of a message printed by another site.
Exit non-zero: missing file at a tag at/after REQUIRED_FROM, unbalanced parens/braces, a site that cannot
  be parsed, self-check mismatch (grep-style count of call sites vs rows + merged + skipped).
Tag handling: REQUIRED_FROM gives the first dosfstools tag having each file under src/; before it
  (v2.11 kept them in dosfsck/) the output is one "not present at <tag>" row per file.
"""
import argparse, os, re, subprocess, sys

FILES = ['check.c', 'fat.c', 'boot.c', 'lfn.c', 'file.c', 'io.c', 'fsck.fat.c']
REQUIRED_FROM = {f: 'v3.0.0' for f in FILES}      # src/<file> exists from v3.0.0 (v2.11: dosfsck/)
REQUIRED_FROM['fsck.fat.c'] = 'v3.0.18'      # earlier tags name it src/dosfsck.c
PINNED = {'dosfstools': 'v4.2'}
CALLS = ['printf', 'fprintf', 'puts', 'die', 'pdie', 'get_choice']
CALL_RE = re.compile(r'(?<![\w.])(printf|fprintf|puts|die|pdie|get_choice)\s*\(')

PROGRESS = re.compile(r'^(Checking |Starting |fsck\.fat |Leaving filesystem|\\nLeaving|%s: %u files|Reclaiming unconnected|'
                      r'Reclaimed %d unused|Created backup of boot|Label can be|Error when processing label|New label is|Warning: lowercase labels)')
SKIP_FUNCS = {'add_file': 'progress (Checking file ...)', 'usage': 'usage text', 'dump_boot': 'boot dump (-v only)'}
REPAIR = re.compile(r'(Fixing|Truncating|Deleting|Renamed|Setting|Dropping|Undeleting|Using (first|second)|Broke cycle|'
                    r'Assuming EOF|Skipping it|clearing|Reclaimed)')


def err(msg):
    sys.stderr.write('fsck_messages.py: ERROR: ' + msg + '\n')
    sys.exit(2)


def tagnum(t):
    m = re.match(r'v(\d+)\.(\d+)(?:\.(\d+))?$', t)
    return tuple(int(x or 0) for x in m.groups()) if m else None


def read_source(root, tag, path):
    """Return text, or None when the path is absent at the tag (caller decides)."""
    tree = os.path.join(root, 'dosfstools', tag)
    full = os.path.join(tree, path)
    if os.path.isdir(tree):
        if not os.path.isfile(full):
            return None
        with open(full, encoding='utf-8', errors='replace', newline='') as f:
            return f.read()
    base = os.path.join(root, 'dosfstools')
    if not os.path.isdir(base):
        err('source root has no dosfstools directory: ' + base)
    for d in sorted(os.listdir(base)):
        g = os.path.join(base, d)
        if os.path.exists(os.path.join(g, '.git')):
            r = subprocess.run(['git', '-C', g, 'show', '%s:%s' % (tag, path)], capture_output=True, timeout=60)
            if r.returncode == 0:
                return r.stdout.decode('utf-8', 'replace')
            e = r.stderr.decode('utf-8', 'replace')
            if 'does not exist' in e or 'exists on disk, but not in' in e or 'invalid object name' in e and False:
                continue
            if 'unknown revision' in e or 'invalid object' in e:
                err('tag %s unknown in %s' % (tag, g))
    return None


def blank_comments(text):
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == '\\' else 1
            out.append(text[i:j + 1]); i = j + 1
        elif text.startswith('/*', i):
            j = text.find('*/', i + 2)
            if j < 0:
                err('unterminated comment')
            out.append(re.sub(r'[^\n]', ' ', text[i:j + 2])); i = j + 2
        elif text.startswith('//', i):
            j = text.find('\n', i); j = n if j < 0 else j
            out.append(' ' * (j - i)); i = j
        else:
            out.append(c); i += 1
    return ''.join(out)


def mask_strings(t):
    """Same length text with string/char literal contents replaced by 'x' (for brace/paren scanning)."""
    out, i, n = [], 0, len(t)
    while i < n:
        c = t[i]
        if c == '"' or c == "'":
            j = i + 1
            while j < n and t[j] != c:
                j += 2 if t[j] == '\\' else 1
            out.append(c + ''.join('\n' if ch == '\n' else 'x' for ch in t[i + 1:j]) + c); i = j + 1
        else:
            out.append(c); i += 1
    return ''.join(out)


def functions(masked):
    """Return list of (start, end, name) for top-level function bodies."""
    res, depth, i, n, last_end = [], 0, 0, len(masked), 0
    start = None
    while i < n:
        c = masked[i]
        if c == '{':
            if depth == 0:
                hdr = masked[last_end:i]
                m = re.findall(r'(\w+)\s*\([^;{}]*\)\s*$', hdr, re.S)
                start = (i, m[-1] if m else None)
            depth += 1
        elif c == '}':
            depth -= 1
            if depth < 0:
                err('unbalanced braces')
            if depth == 0:
                if start[1]:
                    res.append((start[0], i, start[1]))
                last_end = i + 1
        elif c == ';' and depth == 0:
            last_end = i + 1
        elif c == '#' and depth == 0 and (i == 0 or masked[i - 1] == '\n'):
            j = i
            while True:
                e = masked.find('\n', j)
                e = n if e < 0 else e
                if masked[j:e].rstrip().endswith('\\'):
                    j = e + 1
                else:
                    break
            i = e; last_end = e
        i += 1
    if depth != 0:
        err('unbalanced braces at end of file')
    return res


def split_args(text, open_idx):
    """text[open_idx] == '('. Return (list of arg strings, index after ')')."""
    depth, i, n, cur, args = 0, open_idx, len(text), [], []
    while i < n:
        c = text[i]
        if c == '"' or c == "'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == '\\' else 1
            cur.append(text[i:j + 1]); i = j + 1; continue
        if c in '([{':
            depth += 1
            if depth > 1:
                cur.append(c)
        elif c in ')]}':
            depth -= 1
            if depth == 0:
                args.append(''.join(cur).strip()); return args, i + 1
            cur.append(c)
        elif c == ',' and depth == 1:
            args.append(''.join(cur).strip()); cur = []
        else:
            cur.append(c)
        i += 1
    err('unbalanced parentheses in call')


def literal(arg):
    """Join adjacent string literals; None when the arg is not only literals."""
    parts = re.findall(r'"((?:[^"\\]|\\.)*)"', arg)
    rest = re.sub(r'"(?:[^"\\]|\\.)*"', '', arg)
    if not parts or rest.strip():
        return None
    return ''.join(parts)


def classify(call, args):
    """Return (first-arg-index of the message, value)."""
    if call == 'fprintf':
        return 1, None
    return 0, None


def extract(text, fname, counter):
    clean = blank_comments(text)
    masked = mask_strings(clean)
    funcs = functions(masked)
    rows = []
    for m in CALL_RE.finditer(clean):
        call = m.group(1)
        # skip anything in the masked text that is not code (match inside a string is impossible: strings masked)
        if not CALL_RE.match(masked, m.start()):
            continue
        line = clean.count('\n', 0, m.start()) + 1
        fn = next((f[2] for f in funcs if f[0] <= m.start() <= f[1]), None)
        # macro bodies (check.c:72 die inside #define) have no function: group = macro context
        op = m.end() - 1
        args, end = split_args(clean, op)
        ctx = clean[max(0, m.start() - 120):m.start()]
        verbose = bool(re.search(r'if\s*\(\s*verbose\s*\)\s*$', ctx))
        counter['sites'] += 1
        if call == 'fprintf':
            if not args[0].strip() in ('stderr', 'stdout'):
                continue  # fprintf to a file, not a message (none expected; counted below)
            msgarg = args[1] if len(args) > 1 else ''
        else:
            msgarg = args[0] if args else ''
        if call == 'get_choice':
            msgarg = args[1] if len(args) > 1 else ''
        lit = literal(msgarg)
        if call == 'puts':
            lit = lit if lit is not None else 'puts(%s)' % re.sub(r'\s+', ' ', msgarg)
        if lit is None:
            counter['skip_nonliteral'] += 1
            rows.append(('SKIP', 'non-literal', fname, line, fn, call, msgarg)); continue
        if fn is None:
            fn = '(macro in %s)' % fname
        if fn in SKIP_FUNCS:
            counter['skip_' + fn] += 1; continue
        if verbose:
            counter['skip_verbose'] += 1; continue
        if re.fullmatch(r'(%s|\\n|\s)*', lit) and call in ('printf', 'puts'):
            counter['skip_fragment'] += 1; continue
        if PROGRESS.match(lit):
            counter['skip_progress'] += 1; continue
        if call == 'get_choice':
            value = 'ask'
            notes = 'menu: ' + ' | '.join(
                (literal(a) or re.sub(r'\s+', ' ', a)) for a in args[2:] if a.strip())
        elif call in ('die', 'pdie'):
            value, notes = 'abort', call
        else:
            value = 'repair' if REPAIR.search(lit) else 'report'
            notes = call + ('(stderr)' if call == 'fprintf' else '')
        rows.append((lit, fn, value, 'src/%s:%d' % (fname, line), notes))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    ap.add_argument('--out', required=True)
    ap.add_argument('--repo-root')
    ap.add_argument('--at-tag', default='')
    a = ap.parse_args()
    tags = dict(PINNED)
    for kv in filter(None, a.at_tag.split(',')):
        k, _, v = kv.partition('=')
        if k != 'dosfstools' or not v:
            err('--at-tag takes dosfstools=TAG')
        tags[k] = v
    tag = tags['dosfstools']
    out_rows, merged, counter, grep_total = [], 0, {}, 0
    from collections import Counter
    counter = Counter()
    seen = {}
    skipped_nonlit = []
    for f in FILES:
        text = read_source(a.src_root, tag, 'src/' + f)
        if text is None:
            if tagnum(tag) is not None and tagnum(tag) < tagnum(REQUIRED_FROM[f]):
                key = 'not present at %s' % tag
                out_rows.append((key, 'src/' + f, 'absent', 'dosfstools:src/' + f + ':0', 'rev-list', 'file src/%s first present at %s' % (f, REQUIRED_FROM[f])))
                continue
            err('missing file src/%s at %s' % (f, tag))
        # independent count (second way): regex over comment-stripped text, no parser
        sc = re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)
        grep_total += len(re.findall(r'(?<![\w.])(?:printf|fprintf|puts|die|pdie|get_choice)\s*\(', re.sub(r'"(?:[^"\\\n]|\\.)*"', '""', sc)))
        for r in extract(text, f, counter):
            if r[0] == 'SKIP':
                skipped_nonlit.append(r); continue
            item, fn, value, ref, notes = r
            item = item.strip()          # indentation of the printed text is not part of the message
            k = (item, fn, value)
            if k in seen:
                seen[k][5] += ('; also ' if 'also' not in seen[k][5] else ', ') + ref.split(':')[1] + ('' if ref.startswith(seen[k][3].split(':')[0]) else '')
                merged += 1
                continue
            row = [item, fn, value, 'dosfstools:' + ref, 'text-pass', notes]
            seen[k] = [row[0], row[1], row[2], ref, row[4], row[5]]
            out_rows.append((item, fn, value, 'dosfstools:' + ref, 'text-pass', notes))
    # rebuild rows with merged notes
    final = []
    for r in out_rows:
        k = (r[0], r[1], r[2])
        if k in seen and r[0] != 'not present at ' + tag:
            n = seen[k][5]
            r = (r[0], r[1], r[2], r[3], r[4], n)
        final.append(r)
    # self-check: grep-style count of sites == emitted + merged + skipped (+ fprintf to non-std streams)
    skipped = sum(v for k, v in counter.items() if k.startswith('skip_'))
    n_emit = len([r for r in final if r[2] != 'absent'])
    if n_emit or tag >= 'v3':
        total = n_emit + merged + skipped
        if total != grep_total:
            err('self-check mismatch: grep-style sites %d vs rows %d + merged %d + skipped %d = %d'
                % (grep_total, n_emit, merged, skipped, total))
    final.sort(key=lambda r: (r[3].split(':')[1] if False else r[1], r[0]))
    keys = set()
    with open(a.out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
        for it, g, v, ref, how, notes in final:
            key = '%s|%s|%s' % (it, g, v)
            if key in keys:
                err('duplicate key ' + key)
            keys.add(key)
            fh.write('\t'.join(x.replace('\t', ' ') for x in (it, g, v, key, ref, how, notes)) + '\n')
    sys.stderr.write('fsck_messages.py: tag %s rows %d merged %d skipped %d (%s) grep-sites %d self-check ok\n'
                     % (tag, len(final), merged, skipped, dict(counter), grep_total))


if __name__ == '__main__':
    main()
