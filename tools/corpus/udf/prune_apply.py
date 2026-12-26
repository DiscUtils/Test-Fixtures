#!/usr/bin/env python3
"""Applies catalog/udf/prune-proposal.tsv to the catalog (SI-111), once, after the user's yes. From the repository root.

A rule that goes is retired: `duplicate` with `moved_to` when its class is same-mistake, else `out-of-scope`. A break that goes from a
rule that stays is cut, the elements after it move up, and `expected` follows. Nothing is lost: catalog/udf/pruned.tsv has a line for
each, a retired record keeps its fields until renumber.py, and the cut breaks with their expected entries, break files and results
lie in tools/corpus/udf/buildcheck/pruned/. map.tsv: a list key named only by out-of-scope rules becomes not-relevant with the reason.
elements.tsv (id, old, new) says how the element numbers changed. Then run relink-retired.py and lint-catalog.py.
"""
import json
import os
import re
import subprocess
import sys

C, B = 'catalog/udf/', 'tools/corpus/udf/buildcheck/'
read = lambda p: open(p, encoding='utf-8').read()


def write(p, t):
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(t)


def main():
    rows = [l.split('\t') for l in read(C + 'prune-proposal.tsv').split('\n')[1:] if l]
    rule = {r[0]: r for r in rows if r[1] == '-'}
    gone = {i for i, r in rule.items() if r[3] != 'stays'}
    cut = {(r[0], int(r[1])): r for r in rows if r[1] != '-' and r[3] != 'stays' and r[0] not in gone}
    recs = [json.loads(l) for l in read(C + 'invariants.jsonl').split('\n') if l]
    new, kept, pruned = {}, [], []
    os.makedirs(B + 'pruned/breaks', exist_ok=True)
    for r in recs:
        i = r['id']
        if i not in rule:
            continue
        b = r['break'] if isinstance(r['break'], list) else [r['break']]
        ks = [k for k in range(len(b)) if (i, k) not in cut and i not in gone]
        for n, k in enumerate(ks):
            new[i, k] = n
        if i in gone:
            same = rule[i][2] == 'same-mistake'
            target = rule[i][5].split('/')[0]
            if same and (target in gone or target not in rule):
                sys.exit('%s: %s is not live' % (i, target))
            r.update(status='retired', retired_reason='duplicate' if same else 'out-of-scope', moved_to=target if same else None)
            r['notes'] = ('Pruned by the reader test (%s): %s. Kept instead: %s. %s' % (rule[i][2], rule[i][4], rule[i][5], r.get('notes', ''))).strip()
            r.pop('open', None)
            pruned.append((i, -1, rule[i], r.get('rule', '')))
            continue
        if len(ks) == len(b):
            continue
        ex = r.get('expected', {})
        for k in range(len(b)):
            if k in ks:
                continue
            kept.append({'id': i, 'element': k, 'break': b[k],
                         'expected': {s: [e for e in ex.get(s, []) if e.get('element', k) == k] for s in ('reader', 'checker')}})
            pruned.append((i, k, cut[i, k], r['rule']))
        r['break'] = [b[k] for k in ks] if len(ks) > 1 else b[ks[0]]
        for s in ('reader', 'checker'):
            out = []
            for e in ex.get(s, []):
                if 'element' in e:
                    if e['element'] not in ks:
                        continue
                    e['element'] = new[i, e['element']]
                    if len(ks) == 1:
                        del e['element']
                if e not in out:
                    out.append(e)
            if s in ex:
                ex[s] = out
    where = lambda k: '/'.join(k.split('/')[:1] + [str(new[k.split('/')[0], int(k.split('/')[1])])]) if '/' in k else k
    bad = [p[2][5] for p in pruned if '/' in p[2][5] and (p[2][5].split('/')[0], int(p[2][5].split('/')[1])) not in new]
    if bad:
        sys.exit('kept instead is not live: ' + ', '.join(bad))
    write(C + 'pruned.tsv', 'id\tclass\trule\treason\tkept_instead\n' + ''.join(
        '\t'.join([p[0] + ('/%d' % p[1] if p[1] >= 0 else ''), p[2][2], ' '.join(p[3].split()), p[2][4], where(p[2][5])]) + '\n'
        for p in sorted(pruned, key=lambda p: p[:2])))
    write(C + 'invariants.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in recs))
    write(B + 'pruned/breaks.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in kept))
    write(B + 'pruned/elements.tsv', 'id\told\tnew\n' + ''.join('%s\t%d\t%d\n' % (i, k, n) for (i, k), n in sorted(new.items()) if k != n))
    # break files: those that go move away, the others follow the numbers (upwards, so a name is free when it is taken)
    for f in sorted(os.listdir(B + 'breaks')):
        m = re.match(r'(UDF-INV-.+)-b(\d+)\.py$', f)
        if not m or m[1] not in rule:
            continue
        k = int(m[2])
        to = B + ('breaks/%s-b%d.py' % (m[1], new[m[1], k]) if (m[1], k) in new else 'pruned/breaks/' + f)
        if to != B + 'breaks/' + f:
            subprocess.run(['git', 'mv', B + 'breaks/' + f, to], check=True)
            if (m[1], k) in new:
                write(to, re.sub(r'ELEMENT = %d\b' % k, 'ELEMENT = %d' % new[m[1], k], read(to), count=1))
    head, *res = read(B + 'breaks-results.tsv').rstrip('\n').split('\n')
    stay, away = [], []
    for l in res:
        c = l.split('\t')
        if c[0] not in rule:
            stay.append(l)
        elif (c[0], int(c[1])) in new:
            stay.append('\t'.join([c[0], str(new[c[0], int(c[1])])] + c[2:]))
        else:
            away.append(l)
    write(B + 'breaks-results.tsv', '\n'.join([head] + stay) + '\n')
    write(B + 'pruned/breaks-results.tsv', '\n'.join([head] + away) + '\n')
    lines, moved = [], 0
    for l in read(C + 'map.tsv').rstrip('\n').split('\n'):
        c = l.split('\t')
        ids = c[2].split(',')
        if gone & set(ids):
            moved += 1
            left = list(dict.fromkeys(rule[i][5].split('/')[0] if i in gone and rule[i][2] == 'same-mistake' else i
                                      for i in ids if i not in gone or rule[i][2] == 'same-mistake'))
            c = c[:2] + ([','.join(left)] + c[3:] if left else
                         ['not-relevant', 'pruned by the reader test (pruned.tsv): ' + rule[ids[0]][4]])
        lines.append('\t'.join(c))
    write(C + 'map.tsv', '\n'.join(lines) + '\n')
    print('%d rules retired, %d breaks cut, %d rules and %d breaks left, %d pruned lines, %d map rows' % (
        len(gone), len(cut), len(rule) - len(gone), len(new), len(pruned), moved))


main()
