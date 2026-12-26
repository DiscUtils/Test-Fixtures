#!/usr/bin/env python3
"""Extract lvm2 reader-check sites (log_error/log_warn plus the failure or repair that follows) and
validation/import helper definitions.
Run: python -I reader-checks-lvm2.py --out X.tsv [--src-root ROOT] [--lvm2-tag v2_03_44]
Needs only Python 3 and the lvm2 source tree. Text-based: function = column-0 definition, condition = nearest
enclosing if/else/case/while/for line of smaller indent. Exits non-zero on missing input or failed self-check.
Self-check: per file, log-call count by a raw regex over comment-stripped text vs site rows written.
Rows carry no offset=/size= (reader sites test parsed values); exact offsets are left to elaboration."""
import argparse, os, re, sys, glob

ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
ap.add_argument('--lvm2-tag', default='v2_03_44')
ap.add_argument('--at-tag', default=None)
a = ap.parse_args()
tag = a.lvm2_tag
root = os.path.join(a.src_root, 'lvm2', tag)
if not os.path.isdir(root):
    sys.exit('missing source root ' + root)

GLOBS = ['lib/label/*.c', 'lib/device/*.c', 'lib/format_text/*.c', 'lib/config/config.c',
         'lib/metadata/*.c', 'lib/raid/*.c', 'lib/thin/*.c', 'lib/cache/*.c', 'lib/mirror/*.c',
         'lib/snapshot/*.c', 'lib/integrity/*.c', 'lib/writecache/*.c', 'lib/vdo/*.c']
SKIP = {'export.c', 'text_label.c'}  # writers only
LOG = re.compile(r'\b(log_error|log_warn|log_print_unless_silent|log_error_once|log_warn_suppress|log_print)\s*\(')
FUNC = re.compile(r'^(?:[A-Za-z_][\w 	\*]*?[ 	\*])?(\w+)\s*\(')
CTRL = re.compile(r'^\s*(?:\}\s*)?(else\s+if|if|while|for|switch|case|else)\b')
VALID = re.compile(r'(valid|check|verify|_read_|_import|_parse|_process|repair|_vsn1)', re.I)
WARNS = ('log_warn', 'log_print_unless_silent', 'log_print', 'log_warn_suppress')


def indent(s):
    p = s[:len(s) - len(s.lstrip('\t '))]
    return len(p) + 7 * p.count('\t')


def squash(s):
    return re.sub(r'\s+', ' ', s).strip()


rows, keys, counts, raw = [], set(), {}, {}
files = []
for g in GLOBS:
    files += sorted(glob.glob(os.path.join(root, g)))
files = [f for f in files if os.path.basename(f) not in SKIP]
if not files:
    sys.exit('no files')
suffix = '@' + a.at_tag if a.at_tag else ''


def add(item, group, value, ref, how, notes):
    base = f'{item}|{group}|{value}'
    k, n = base, 2
    while k in keys:
        k = f'{base}#{n}'
        n += 1
    keys.add(k)
    rows.append([item, group, str(value), k, ref + suffix, how, notes])
    counts[group] = counts.get(group, 0) + 1


for f in files:
    rel = os.path.relpath(f, root).replace('\\', '/')
    text = open(f, encoding='utf-8', errors='replace').read()
    L = text.split('\n')
    # comment-stripped copy keeping line count
    nc = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S).split('\n')
    raw[rel] = sum(1 for x in nc if LOG.search(x) and not x.lstrip().startswith(('#', '//')))
    func = None
    helpers = set()
    n = len(L)
    i = 0
    while i < n:
        ln = nc[i]
        if ln and not ln[0].isspace() and ln[0] not in '#}/*{':
            m = FUNC.match(ln)
            if m and not ln.rstrip().endswith(';') and m.group(1) not in ('if', 'for', 'while', 'switch', 'return', '__attribute__', 'sizeof', 'DM_LIST_INIT'):
                func = m.group(1)
                if VALID.search(func) and func not in helpers:
                    helpers.add(func)
                    add(func, rel, i + 1, f'lvm2:{rel}:{i+1} {func}', 'validation/import helper definition',
                        'function; sites listed separately')
        if LOG.search(ln) and not ln.lstrip().startswith(('#', '//')):
            j = i
            stmt = ln
            while ';' not in stmt and j + 1 < n and j - i < 8:
                j += 1
                stmt += ' ' + nc[j].strip()
            lit = re.findall(r'"((?:[^"\\]|\\.)*)"', stmt)
            msg = lit[0] if lit else ''
            kind = LOG.search(ln).group(1)
            ind = indent(ln)
            cond = ''
            for b in range(i - 1, max(i - 40, 0), -1):
                lb = nc[b]
                if lb.strip() and indent(lb) < ind and CTRL.match(lb):
                    c, k2 = lb, b
                    while c.count('(') > c.count(')') and k2 + 1 < i:
                        k2 += 1
                        c += ' ' + nc[k2].strip()
                    cond = squash(c)
                    break
            tail = ' '.join(x.strip() for x in nc[j + 1:j + 7])
            mm = re.search(r'\b(return[^;]*;|goto\s+\w+;|continue;|break;)', tail)
            out = squash(mm.group(1)) if mm else 'logs only'
            how = f'{cond or "(unconditional)"} -> {kind}("{msg[:140]}") then {out}'
            add(func or '(file scope)', rel, i + 1, f'lvm2:{rel}:{i+1} {func}', how,
                'warn' if kind in WARNS else 'error')
            i = j
        i += 1

site = {}
for r in rows:
    if r[5] != 'validation/import helper definition':
        site[r[1]] = site.get(r[1], 0) + 1
bad = [(g, c, site.get(g, 0)) for g, c in raw.items() if c != site.get(g, 0)]
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
with open(a.out, 'w', encoding='utf-8', newline='\n') as fh:
    fh.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
    for r in rows:
        fh.write('\t'.join(x.replace('\t', ' ').replace('\n', ' ') for x in r) + '\n')
ks = [r[3] for r in rows]
assert len(ks) == len(set(ks)) and all(r[4] for r in rows)
print(f'rows={len(rows)} groups={len(counts)} files={len(files)} sites={sum(site.values())} '
      f'selfcheck={"failed " + str(bad[:5]) if bad else "passed"}')
sys.exit(1 if bad else 0)
