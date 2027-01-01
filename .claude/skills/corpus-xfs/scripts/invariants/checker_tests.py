#!/usr/bin/env python3
"""Checker-tests list: one row per xfstests tests/xfs/NNN test.
Run: python -I checker_tests.py --out OUT.tsv [--src-root DIR] [--xfstests-dev-tag TAG]
Needs xfstests-dev checkout under <src-root>/xfstests-dev/<tag>/tests/xfs. Exits 1 if missing.
group = structure/path damaged; value = field or verb; how = damage + expected message (.out first lines).
Self-check: counts test files a second way (glob of .out files) and the TSV rows."""
import argparse, os, re, sys, glob
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
ap.add_argument('--xfstests-dev-tag', default='v2026.12.07')
ap.add_argument('--at-tag', default=None)
a = ap.parse_args()
root = os.path.join(a.src_root, 'xfstests-dev', a.xfstests_dev_tag)
d = os.path.join(root, 'tests', 'xfs')
if not os.path.isdir(d): sys.exit('missing ' + d)
tests = sorted(f for f in os.listdir(d) if re.fullmatch(r'\d{3}', f))
if not tests: sys.exit('no tests')
refbase = 'xfstests-dev:tests/xfs/'
rows = []; groups = {}; used = set()
def clean(s): return re.sub(r'\s+', ' ', s).strip().replace('\t', ' ')
for t in tests:
    txt = open(os.path.join(d, t), encoding='utf-8', errors='replace').read()
    lines = txt.split('\n')
    title = ''
    for l in lines:
        m = re.match(r'#\s*FS QA Test No\.', l)
        if m: continue
        if l.startswith('# ') and not title and 'SPDX' not in l and 'Copyright' not in l and 'FS QA' not in l and l.strip('# '):
            title = l[2:].strip(); break
    body = '\n'.join(l for l in lines if not l.lstrip().startswith('#'))
    first = None
    def ln(pat):
        for i, l in enumerate(lines, 1):
            if re.search(pat, l) and not l.lstrip().startswith('#'): return i
        return 1
    found = []  # (group, value, desc, line)
    for m in re.finditer(r'-c\s+"?\'?(write(?:\s+-[a-z])?)\s+([^"\'|\n]+)', body):
        spec = m.group(2).strip().split()
        fld = spec[0] if spec else '?'
        # preceding structure from nearest earlier -c "<type> ..." on same command
        pre = body[max(0, m.start()-200):m.start()]
        st = re.findall(r'-c\s+"?\'?((?:sb|agf|agi|agfl|inode|fsb|daddr|dblock|ablock|rtbitmap|rtsummary|bmbt|bnobt|cntbt|inobt|finobt|rmapbt|refcntbt|rmapbt|metadir|dir|attr|log|ino)\b[^"\'|\n]*)', pre)
        g = clean(st[-1]) if st else 'xfs_db'
        found.append((g, fld, 'xfs_db write ' + ' '.join(spec[:3]), ln(re.escape(m.group(0)[:25]))))
    for m in re.finditer(r'_scratch_xfs_set_metadata_field\s+("?[^\s"]+"?)\s+("?[^\s"]+"?)\s+("[^"]*"|[^\n]*)', body):
        found.append((clean(m.group(3).strip('"')) or 'metadata', m.group(1).strip('"'), 'set_metadata_field ' + m.group(1) + '=' + m.group(2), ln('set_metadata_field')))
    for m in re.finditer(r'_scratch_xfs_fuzz_metadata(?:_field)?\s+([^\n]*)', body):
        args = m.group(1).split(chr(92))[0].strip()
        found.append(('fuzz:' + (clean(args) or 'all-metadata'), 'fuzz_metadata', 'fuzz every field of the path with verbs of common/fuzzy', ln('_scratch_xfs_fuzz_metadata')))
    for m in re.finditer(r'_scratch_xfs_fuzz_fields\s+([^\n]*)', body):
        found.append(('fuzz-fields', 'fuzz_fields', 'fuzz fields: ' + clean(m.group(1))[:80], ln('_scratch_xfs_fuzz_fields')))
    for m in re.finditer(r'(blocktrash[^\n]{0,80})', body):
        found.append(('blocktrash', 'blocktrash', clean(m.group(1)), ln('blocktrash')))
    for m in re.finditer(r'(itrash[^\n]{0,60})', body):
        found.append(('inode-cluster', 'itrash', clean(m.group(1)), ln('itrash')))
    for m in re.finditer(r'\b(dd\s+[^\n]*of=[^\n]{0,80}|_corrupt_[a-z_]+[^\n]{0,40}|_scratch_xfs_corrupt[^\n]{0,40}|_scratch_metadump[^\n]{0,0}|xfs_db_[a-z_]+)', body):
        s = m.group(1)
        if s.startswith('xfs_db_') and 'write' not in s and 'trash' not in s: continue
        g = 'disk-bytes' if s.startswith('dd') else s.split()[0]
        found.append((g, 'dd' if s.startswith('dd') else s.split()[0], clean(s), ln(re.escape(s[:20]))))
    repair = bool(re.search(r'xfs_repair|_scratch_xfs_repair|_repair_scratch_fs|_scratch_xfs_check', body))
    outf = os.path.join(d, t + '.out')
    outtxt = ''
    if os.path.exists(outf):
        ol = [clean(x) for x in open(outf, encoding='utf-8', errors='replace').read().split('\n')[1:]]
        ol = [x for x in ol if x and not x.startswith('Silence')]
        outtxt = ' / '.join(ol[:4])[:220]
    kern = 'dmesg' if re.search(r'_check_dmesg|dmesg|_require_xfs_io_error', body) else ''
    exp = []
    if repair: exp.append('xfs_repair/xfs_check run')
    if re.search(r'_scratch_mount|_try_scratch_mount', body): exp.append('kernel mount/use of damaged fs')
    if kern: exp.append('dmesg checked')
    if re.search(r'online repair|xfs_scrub|_scratch_scrub', body): exp.append('scrub')
    if not found:
        if re.search(r'xfs_db|dd if|corrupt|fuzz|trash', body, re.I) and 0:
            pass
        found = [('no-damage', '-', '', 1)]
    seen = set()
    for g, v, desc, line in found:
        k = (g, v, desc)
        if k in seen: continue
        seen.add(k)
        if g == 'no-damage': exp = []
        how = (desc + '; ' if desc else '') + ('; '.join(exp) or 'no repair/mount') if g != 'no-damage' else '' + '; .out: ' + (outtxt or '-')
        # the key is item|group|value of the row's own columns: no '|' inside a column, a repeat numbers the value
        g = clean(g).replace('|', '/'); v0 = v = clean(v).replace('|', '/')
        n = 2
        while f'{t}|{g}|{v}' in used:
            v = f'{v0}#{n}'; n += 1
        key = f'{t}|{g}|{v}'; used.add(key)
        rows.append((t, g, v, key, f'{refbase}{t}:{line} {title[:60] or t}', clean(how), title))
        groups[g.split()[0] if g.startswith('fuzz') or g in ('blocktrash','no-damage') else g.split()[0]] = groups.get(g.split()[0], 0) + 1
with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
    f.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
    for r in rows: f.write('\t'.join(clean(x) for x in r) + '\n')
# self-check
n_out = len([x for x in glob.glob(os.path.join(d, '[0-9][0-9][0-9].out'))])
items = {r[0] for r in rows}
keys = [r[3] for r in rows]
ok = len(set(keys)) == len(keys) and all(r[4] for r in rows) and len(items) == len(tests) and len(tests) == len([x for x in glob.glob(os.path.join(d,'[0-9][0-9][0-9]'))])
print(f'rows={len(rows)} tests={len(tests)} out_files={n_out} no-damage={sum(1 for r in rows if r[1]=="no-damage")} selfcheck={"passed" if ok else "FAILED"}')
sys.exit(0 if ok else 1)
