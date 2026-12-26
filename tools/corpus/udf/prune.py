#!/usr/bin/env python3
"""The reader test of the invariants (corpus-invariants, "Which rules stay", SI-111): cuts packets, checks and merges the answers.

From the repository root:
  python tools/corpus/udf/prune.py lines [--runs RESULTS.tsv]     packets for the units of UNITS, <WORK>/<unit>-in/lines.md, and index.tsv
  python tools/corpus/udf/prune.py check <lines.md> <classes.tsv>  one unit's answer: complete, valid words, consistent
  python tools/corpus/udf/prune.py compare <a.tsv> <b.tsv>         agreement of two answers per break, and the differences
  python tools/corpus/udf/prune.py merge <classes.tsv>...          catalog/udf/prune-proposal.tsv and the counts; exit 1 on a contradiction
A classes.tsv has a header and the columns of HEAD; break is '-' for the rule's own line, then 0, 1, ...
"""
import json
import os
import re
import sys
from collections import Counter

WORK, CATALOG = '.corpus-work/udf/prune', 'catalog/udf'
HEAD = ['id', 'break', 'class', 'verdict', 'reason', 'kept_instead']
CLASSES = ('reads-wrong', 'unsafe', 'gate', 'write-only', 'no-effect', 'same-mistake')
# area words of the IDs, by structure: siblings are in one packet
UNITS = {'u1': 'ANCHOR VRS VDS VOLSET SPEC REV TAG MISC BLOCK'.split(), 'u2': 'PMAP SPARING META VAT'.split(),
         'u3': 'LVID SPACE FSD UNIQUE FE EFE ICB FTYPE FILE AD'.split(), 'u4': 'FID DIRECTORY NAME PATH SYMLINK STREAM EA'.split(),
         'pilot': 'SPACE FSD FID SYMLINK FTYPE'.split()}


def short(x, n):
    x = ' '.join(str(x).split())
    return x if len(x) <= n else x[:n - 3] + '...'


def as_list(x):
    return x if isinstance(x, list) else [x]


def area(i):
    return i.split('-')[2]


def live():
    with open(CATALOG + '/invariants.jsonl', encoding='utf-8') as f:
        return [r for r in map(json.loads, f) if r['status'] != 'retired']


def table(path):
    with open(path, encoding='utf-8-sig') as f:
        return [(l.rstrip('\n').split('\t') + [''] * 6)[:max(6, l.count('\t') + 1)] for l in f if l.strip()][1:]


def expected(r):
    e = r['expected']
    out = ['%s=%s%s' % (x['path'], x['action'], ' (%s)' % short(x['depends_on'], 60) if x.get('depends_on') else '') for x in e.get('reader') or []]
    return '; '.join(out), '; '.join('%s%s' % (x['action'], ' "%s"' % short(x['problem'], 90) if x.get('problem') else '') for x in e.get('checker') or [])


def block(r, runs):
    reader, checker = expected(r)
    out = ['## ' + r['id'], 'rule: ' + short(r['rule'], 700), 'reader: %s | udfinfo: %s' % (reader, checker),
           'code: ' + short('; '.join(p.split(':', 1)[-1] for p in r['pointers']), 260)]
    if r.get('notes'):
        out.append('notes: ' + short(r['notes'], 420))
    for i, b in enumerate(as_list(r['break'])):
        edits = '; '.join('%s . %s @%s+%s = %s' % (short(e.get('structure'), 90), e.get('field'), e.get('offset'), e.get('size'), short(e.get('value'), 110)) for e in b['edits'][:4])
        out.append('- b%d on %s: %s%s | checksum %s | %s' % (i, b['base'], edits, ' (+%d edits)' % (len(b['edits']) - 4) if len(b['edits']) > 4 else '', b['checksum'], short(b.get('how', ''), 230)))
        for row in runs.get((r['id'], str(i)), []):
            if row[2] in ('reader', 'checker'):
                out.append('  ran, %s %s: %s | %s' % (row[2], row[4], row[6], short(re.sub(r'edit: .*?(?=ro mount|rw mount|$)', '', row[9]), 260)))
    return '\n'.join(out)


def lines(args):
    runs = {}
    if args[:1] == ['--runs']:
        for row in table(args[1]):
            runs.setdefault((row[0], row[1]), []).append(row)
    rs = live()
    lost = {area(r['id']) for r in rs} - {a for u in UNITS if u != 'pilot' for a in UNITS[u]}
    if lost:
        sys.exit('no unit for ' + ' '.join(lost))
    os.makedirs(WORK, exist_ok=True)
    with open(WORK + '/index.tsv', 'w', encoding='utf-8', newline='\n') as f:
        for r in rs:
            f.write('\t'.join([r['id'], short(r['rule'], 200), expected(r)[0]]) + '\n')
    for u, areas in UNITS.items():
        mine = sorted((r for r in rs if area(r['id']) in areas), key=lambda r: (areas.index(area(r['id'])), r['id']))
        os.makedirs('%s/%s-in' % (WORK, u), exist_ok=True)
        text = '\n\n'.join(block(r, runs) for r in mine) + '\n'
        with open('%s/%s-in/lines.md' % (WORK, u), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        print('%s: %d rules, %d breaks, %d with a run, %d KB' % (u, len(mine), sum(len(as_list(r['break'])) for r in mine),
              sum((r['id'], str(i)) in runs for r in mine for i in range(len(as_list(r['break'])))), len(text) // 1024))


def faults(rows, want, known):
    """want: {id: number of breaks}; known: ids that kept_instead may name besides these rows' own."""
    out, seen = [], {}
    for r in rows:
        k = (r[0], r[1])
        if k in seen:
            out.append('%s/%s twice' % k)
        seen[k] = r
        if r[2] not in CLASSES or r[3] not in ('stays', 'goes') or not r[4].strip():
            out.append('%s/%s: class, verdict or reason: %s %s' % (*k, r[2], r[3]))
    keys = {(i, b) for i, n in want.items() for b in ['-'] + [str(x) for x in range(n)]}
    out += ['missing %s/%s' % k for k in sorted(keys - set(seen))] + ['not asked for %s/%s' % k for k in sorted(set(seen) - keys)]
    for (i, b), r in seen.items():
        if (i, b) not in keys:
            continue
        if b == '-':
            subs = [seen[i, str(x)][3] for x in range(want[i]) if (i, str(x)) in seen]
            if (r[3] == 'stays') != ('stays' in subs):
                out.append('%s: the rule %s but its breaks: %s' % (i, r[3], ' '.join(subs)))
        if r[3] == 'goes' and re.search(r'\(unclear:? *(unsafe|reads-wrong|gate)', r[4]):
            out.append('%s/%s goes in doubt: it stays, in the class of the doubt' % (i, b))
        if r[3] == 'goes':
            m = re.fullmatch(r'(UDF-INV-[A-Z]+-\d+)(?:/b?(\d+))?', r[5].strip())
            if not m:
                out.append('%s/%s goes without a kept_instead' % (i, b))
            elif m[1] in want:
                to = seen.get((m[1], m[2] or '-'))
                if to is None or to[3] != 'stays':
                    out.append('%s/%s: kept_instead %s does not stay' % (i, b, r[5]))
            elif m[1] not in known:
                out.append('%s/%s: no such live rule %s' % (i, b, r[5]))
        elif r[2] == 'same-mistake':
            out.append('%s/%s: same-mistake stays' % (i, b))
    return out


def wanted(path):
    want, cur = {}, None
    with open(path, encoding='utf-8') as f:
        for l in f:
            if l.startswith('## '):
                cur = l[3:].strip()
                want[cur] = 0
            elif re.match(r'- b\d+ on ', l):
                want[cur] += 1
    return want


def check(args):
    out = faults(table(args[1]), wanted(args[0]), {r['id'] for r in live()})
    print('\n'.join(out[:40] + ['%d faults' % len(out)]))
    return bool(out)


def compare(args):
    a, b = ({(r[0], r[1]): r for r in table(p) if r[1] != '-'} for p in args)
    both = [k for k in a if k in b]
    n, cls, ver = len(both), sum(a[k][2] == b[k][2] for k in both), sum(a[k][3] == b[k][3] for k in both)
    print('%d breaks (only in one: %d); same class %d (%.0f%%); same verdict %d (%.0f%%)' % (n, len(set(a) ^ set(b)), cls, 100 * cls / n, ver, 100 * ver / n))
    print(Counter((a[k][2], b[k][2]) for k in both if a[k][2] != b[k][2]).most_common())
    for k in both:
        if a[k][2:4] != b[k][2:4]:
            print('%s/%s\n   a %s\n   b %s' % (*k, ' | '.join(a[k][2:6]), ' | '.join(b[k][2:6])))


def merge(args):
    rows = [r[:6] for p in args for r in table(p)]
    rs = live()
    out = faults(rows, {r['id']: len(as_list(r['break'])) for r in rs}, set())
    rows.sort(key=lambda r: (r[0], -1 if r[1] == '-' else int(r[1])))
    with open(CATALOG + '/prune-proposal.tsv', 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join('\t'.join(r) for r in [HEAD] + rows) + '\n')
    for name, pick in (('rules', lambda r: r[1] == '-'), ('breaks', lambda r: r[1] != '-')):
        c, mine = Counter((r[2], r[3]) for r in rows if pick(r)), [r for r in rows if pick(r)]
        print('%s: %d, stay %d, go %d; ' % (name, len(mine), sum(r[3] == 'stays' for r in mine), sum(r[3] == 'goes' for r in mine))
              + ', '.join('%s %d+%d' % (k, c[k, 'stays'], c[k, 'goes']) for k in CLASSES))
    print('\n'.join(out[:60] + ['%d faults' % len(out)]))
    return bool(out)


if __name__ == '__main__':
    do = {'lines': lines, 'check': check, 'compare': compare, 'merge': merge}.get((sys.argv[1:] or [''])[0])
    sys.exit(do(sys.argv[2:]) if do else __doc__)
