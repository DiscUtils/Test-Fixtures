#!/usr/bin/env python3
"""Extract damage tests: lvm2 test/shell scripts and thin-provisioning-tools #[test] fns.
Run: python -I checker-tests.py --out OUT.tsv [--src-root DIR] [--lvm2-tag T] [--tpt-tag T]
Needs only Python 3.  Self-check: recounts damage lines/#[test] by a second regex.
Rows: shell = one per damaging line (dd of=, aux corrupt/wipe, sed -i on metadata, pvck/vgck repair,
thin_repair etc.); rust = one per #[test] fn whose body or name signals damage/repair/error."""
import argparse, os, re, sys, glob
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
ap.add_argument('--lvm2-tag', default='v2_03_44')
ap.add_argument('--tpt-tag', default='v1.3.5')
ap.add_argument('--at-tag', default=None)
a = ap.parse_args()
L = os.path.join(a.src_root, 'lvm2', a.lvm2_tag)
T = os.path.join(a.src_root, 'thin-provisioning-tools', a.tpt_tag)
for d in (L, T):
    if not os.path.isdir(d): sys.exit('missing source ' + d)
UNITS = {'': 1, 'k': 1024, 'K': 1024, 'M': 1 << 20, 'G': 1 << 30, 'b': 512, 's': 512}
def num(s):
    m = re.fullmatch(r'(\d+)([kKMGbs]?)', s or '')
    return int(m.group(1)) * UNITS[m.group(2)] if m else None
rules = [
 ('dd-write', re.compile(r'\bdd\b.*\bof=(?!/dev/null)(\S+)')),
 ('aux-damage', re.compile(r'\baux\s+(corrupt\w*|wipefs\w*|zero_dev|error_dev|disable_dev|delay_dev|dd\w*|[a-z_]*corrupt[a-z_]*)\b')),
 ('text-edit', re.compile(r'\bsed\s+(-i|.*>\s*\S*(meta|vg|lvm))|\bxxd\s+-r\b|\bprintf .*\|\s*dd\b|\becho .*>\s*"?\$dev')),
 ('pvck-repair', re.compile(r'\bpvck\b.*--repair')),
 ('vgck-update', re.compile(r'\bvgck\b.*--updatemetadata')),
 ('vgcfgrestore', re.compile(r'\bvgcfgrestore\b')),
 ('lvconvert-repair', re.compile(r'\blvconvert\b.*--repair')),
 ('tpt-tool', re.compile(r'\b(thin_repair|thin_check|thin_restore|cache_repair|cache_check|cache_restore|era_check|era_repair|thin_generate_damage|cache_generate_damage)\b')),
 ('pvck-dump', re.compile(r'\bpvck\b.*--dump')),
]
asrt = re.compile(r'^\s*(not\b|fail\b|should\b|check\b|grep\b|aux check|lvm_)|\|\| *(die|return|skip)')
rows = []; keys = set(); exact = 0
def add(item, group, value, ref, how, notes):
    global exact
    key = f'{item}|{group}|{value}'
    n = 2
    while key in keys: key = f'{item}|{group}|{value}#{n}'; n += 1
    keys.add(key)
    if 'offset=' in how: exact += 1
    rows.append([item, group, str(value), key, ref, how, notes])
clean = lambda s: re.sub(r'\s+', ' ', s.replace('\t', ' ')).strip()[:300]
shell_hits = 0; shell_scripts = 0
files = sorted(glob.glob(os.path.join(L, 'test', 'shell', '*.sh')))
for f in files:
    name = os.path.basename(f)
    lines = open(f, encoding='utf-8', errors='replace').read().split('\n')
    hit = False
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if s.startswith('#') or not s: continue
        for cat, rx in rules:
            m = rx.search(s)
            if not m: continue
            if cat == 'dd-write':
                # skip plain copies of a device out to a scratch file
                tgt = m.group(1)
                if not re.search(r'\$dev|\$\{?dev|\$lv|LVM_TEST|/dev/|\$d\d|\$\(|\$PV|\$vg|\$\{?pv|"\$[a-z0-9_]+"', tgt) and 'conv=notrunc' not in s: continue
            how = clean(s)
            if cat == 'dd-write':
                bs = num((re.search(r'\bbs=(\S+)', s) or [0, None])[1]) if re.search(r'\bbs=', s) else 512
                ibs = bs
                sk = re.search(r'\bseek=(\w+)', s); ct = re.search(r'\bcount=(\w+)', s)
                seek = int(sk.group(1)) if sk and sk.group(1).isdigit() else (0 if not sk else None)
                cnt = int(ct.group(1)) if ct and ct.group(1).isdigit() else None
                if bs and seek is not None:
                    how += f' [offset={seek*bs}' + (f' size={cnt*bs}' if cnt is not None else '') + ' bytes]'
                src = re.search(r'\bif=(\S+)', s)
                if src: how += ' src=' + src.group(1)
            # expected outcome: next asserting lines
            exp = []
            for j in range(i, min(i + 8, len(lines))):
                t = lines[j].strip()
                if t and not t.startswith('#') and asrt.search(t): exp.append(clean(t)[:120])
                if len(exp) >= 2: break
            add(name, cat, i, f'lvm2:test/shell/{name}:{i} {cat}', how, 'expect: ' + ' ; '.join(exp) if exp else 'expect: (none within 8 lines)')
            shell_hits += 1; hit = True
            break
    shell_scripts += hit
# Rust
KW = re.compile(r'corrupt|damage|bad|invalid|zero|overwrite|repair|broken|error|fail|missing|unaligned|wrong|checksum|garbage|truncat', re.I)
rust_n = 0; rust_total = 0; rust_second = 0
for f in sorted(glob.glob(os.path.join(T, 'src', '**', '*.rs'), recursive=True)):
    txt = open(f, encoding='utf-8', errors='replace').read()
    rust_second += len(re.findall(r'#\[test\]', txt))
    rel = os.path.relpath(f, T).replace(os.sep, "/")
    lines = txt.split('\n')
    i = 0
    while i < len(lines):
        if lines[i].strip() == '#[test]':
            j = i + 1
            while j < len(lines) and not re.match(r'\s*(async\s+)?fn\s+\w+', lines[j]): j += 1
            if j >= len(lines): break
            fn = re.match(r'\s*(?:async\s+)?fn\s+(\w+)', lines[j]).group(1)
            k = j; depth = 0; started = False
            while k < len(lines):
                depth += lines[k].count('{') - lines[k].count('}')
                if '{' in lines[k]: started = True
                if started and depth <= 0: break
                k += 1
            body = '\n'.join(lines[j:k + 1]); rust_total += 1
            if KW.search(body) or KW.search(fn):
                kws = sorted(set(m.lower() for m in KW.findall(body + ' ' + fn)))
                asr = [clean(l)[:100] for l in lines[j:k + 1] if re.search(r'assert|expect\(|unwrap_err|is_err|should_panic|bail|Err\(', l)][:2]
                add(fn, rel, j + 1, f'thin-provisioning-tools:{rel}:{j+1} {fn}', 'keywords: ' + ','.join(kws), 'expect: ' + ' ; '.join(asr) if asr else 'expect: (no assertion line found)')
                rust_n += 1
            i = k
        i += 1
# self-check
second = 0
for f in files:
    for ln in open(f, encoding='utf-8', errors='replace'):
        s = ln.strip()
        if s.startswith('#'): continue
        if re.search(r'\bdd\b.*\bof=|--repair|--updatemetadata|\baux (corrupt|wipefs)|thin_repair|cache_repair|thin_check|cache_check|vgcfgrestore|pvck.*--dump|\bsed -i|\bxxd -r', s): second += 1
ok = rust_total == rust_second and second >= shell_hits * 0.5
with open(a.out, 'w', encoding='utf-8', newline='\n') as o:
    o.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
    for r in rows: o.write('\t'.join(x.replace('\t', ' ') for x in r) + '\n')
print('rows=%d shell=%d scripts=%d/%d rust=%d/%d exact=%d selfcheck=%s (second count shell=%d rust=%d)' % (len(rows), shell_hits, shell_scripts, len(files), rust_n, rust_total, exact, 'passed' if ok else 'FAILED', second, rust_second))
sys.exit(0 if ok else 1)
