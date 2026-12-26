#!/usr/bin/env python3
"""Checker message table extractor (lvm catalog, inv-lists/checker-messages).
Run: python -I checker-messages.py --out OUT.tsv [--src-root DIR] [--thin-provisioning-tools-tag v1.3.5] [--lvm2-tag v2_03_44] [--at-tag TAG]
Needs: Python 3 only (Rust and C sources are parsed by text: enclosing function, macro calls with balanced parens,
string literals). Output columns: item group value key ref how notes. Exit non-zero on missing input or failed self-check.
Self-check: re-reads the written TSV, checks unique keys, non-empty refs, and that rows <= message-macro heads counted by regex."""
import argparse, os, re, sys

RUST_FILES = ["src/checksum.rs", "src/thin/check.rs", "src/thin/metadata_repair.rs", "src/thin/superblock.rs",
              "src/cache/check.rs", "src/cache/repair.rs", "src/cache/superblock.rs", "src/cache/mapping.rs", "src/cache/hint.rs",
              "src/pdata/btree_error.rs", "src/pdata/btree_walker.rs", "src/pdata/btree_layer_walker.rs",
              "src/pdata/btree_leaf_walker.rs", "src/pdata/btree.rs", "src/pdata/array.rs", "src/pdata/array_walker.rs",
              "src/pdata/bitset.rs", "src/pdata/unpack.rs", "src/pdata/space_map/checker.rs", "src/pdata/space_map/base.rs",
              "src/pdata/space_map/metadata.rs", "src/pdata/space_map/common.rs", "src/pdata/space_map/repairer.rs",
              "src/pdata/space_map/aggregator_load.rs", "src/commands/thin_check.rs", "src/commands/thin_repair.rs",
              "src/commands/cache_check.rs", "src/commands/cache_repair.rs", "src/commands/utils.rs"]
C_FILES = ["tools/pvck.c", "tools/vgck.c", "lib/label/label.c", "lib/format_text/format-text.c",
           "lib/format_text/text_label.c", "lib/format_text/archive.c"]
RUST_HEAD = re.compile(r'(?<![\w])(anyhow!|bail!|ensure!|eprintln!|println!|write!|writeln!|panic!|report\.(?:fatal|error|warn|info|debug)|\.context|\.with_context|io::Error::new|Error::new|Error::other)\s*\(')
C_HEAD = re.compile(r'\b(log_error|log_warn|log_print|log_print_unless_silent|log_error_once|log_warn_suppress|log_sys_error|log_errno)\s*\(')
STR = re.compile(r'"((?:[^"\\]|\\.)*)"')
FN_RUST = re.compile(r'^\s*(?:pub(?:\([a-z]+\))?\s+)?(?:async\s+)?fn\s+(\w+)')
FN_C = re.compile(r'^(?:static\s+)?(?:[\w\s\*]+?)\b(\w+)\s*\([^;]*$')
COND = re.compile(r'(\bif\b|\bmatch\b|=>|\belse\b|\bwhile\b|\bfor\b|\bErr\(|\bNone\b)')


def balanced(text, i):
    d = 0
    j = i
    instr = False
    while j < len(text):
        c = text[j]
        if instr:
            if c == '\\':
                j += 1
            elif c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == '(':
                d += 1
            elif c == ')':
                d -= 1
                if d == 0:
                    return j
        j += 1
    return -1


def strip_comments_c(t):
    return re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), t, flags=re.S)


def process(path, lang):
    raw = open(path, encoding='utf-8', errors='replace').read()
    txt = strip_comments_c(raw) if lang == 'c' else raw
    lines = txt.split('\n')
    starts = [0]
    for l in lines:
        starts.append(starts[-1] + len(l) + 1)

    def lineno(pos):
        lo, hi = 0, len(lines)
        while lo < hi:
            m = (lo + hi) // 2
            if starts[m + 1] <= pos:
                lo = m + 1
            else:
                hi = m
        return lo
    head = RUST_HEAD if lang == 'rust' else C_HEAD
    fn_at = []
    cur = '<top>'
    for l in lines:
        if lang == 'rust':
            m = FN_RUST.match(l)
            if m:
                cur = m.group(1)
        elif l and not l[0].isspace() and l[0] not in '#{}/*' and not l.rstrip().endswith(';'):
            m = FN_C.match(l)
            if m:
                cur = m.group(1)
        fn_at.append(cur)
    rows = []
    heads = 0
    for m in head.finditer(txt):
        ln = lineno(m.start())
        if lines[ln].lstrip().startswith('//'):
            continue
        heads += 1
        op = txt.index('(', m.start())
        cl = balanced(txt, op)
        if cl < 0:
            cl = min(len(txt) - 1, op + 400)
        strs = STR.findall(txt[op:cl + 1])
        if not strs:
            continue
        msg = (strs[0] if lang == 'rust' else ''.join(strs)).strip()
        if not re.search(r'[A-Za-z]{3}', msg):
            continue
        cond = ''
        for k in range(ln - 1, max(ln - 11, -1), -1):
            s = lines[k].strip()
            if COND.search(s) and not s.startswith('//'):
                cond = s
                break
        if not cond:
            cond = lines[ln].strip()
        rows.append((fn_at[ln], ln + 1, msg, m.group(1), cond))
    return rows, heads


def repair_note(rel, fn):
    r = rel.lower()
    f = fn.lower()
    if 'repair' in r or 'repair' in f or 'restore' in f:
        return 'repair: message from the repair/rewrite code'
    if r.endswith('pvck.c'):
        if 'repair' in f or 'update' in f or 'write' in f:
            return 'repair: pvck --repair / --repairtype path; see function'
        return 'repair: no (pvck report/dump only)'
    if r.endswith('vgck.c'):
        return 'repair: no (vgck reports; fix is vgcfgrestore or pvck --repair)'
    if r.endswith('.rs'):
        return 'repair: checker only reports; thin_repair/cache_repair rebuild from reachable data, not an in-place fix'
    return 'repair: lvm2 reader/validator; recovery is vgcfgrestore or pvck --repair'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    ap.add_argument('--thin-provisioning-tools-tag', default='v1.3.5')
    ap.add_argument('--lvm2-tag', default='v2_03_44')
    ap.add_argument('--at-tag', default=None)
    a = ap.parse_args()
    suffix = '@' + a.at_tag if a.at_tag else ''
    out = []
    seen = set()
    absent = []
    total_heads = 0
    counts = {}
    for source, tag, files, lang in (('thin-provisioning-tools', a.thin_provisioning_tools_tag, RUST_FILES, 'rust'),
                                     ('lvm2', a.lvm2_tag, C_FILES, 'c')):
        for rel in files:
            p = os.path.join(a.src_root, source, tag, rel)
            if not os.path.isfile(p):
                absent.append(f'{source}:{rel}')
                continue
            rows, heads = process(p, lang)
            total_heads += heads
            for fn, ln, msg, kind, cond in rows:
                item = msg.replace('\t', ' ').replace('\n', ' ')[:200]
                key = f'{item}|{rel}|{ln}'
                if key in seen:
                    continue
                seen.add(key)
                ref = f'{source}:{rel}:{ln} {fn}{suffix}'
                how = f'{kind} in {fn}; condition: {cond[:160]}'.replace('\t', ' ')
                counts[rel] = counts.get(rel, 0) + 1
                out.append((item, rel, str(ln), key, ref, how, repair_note(rel, fn)))
    if not out:
        print('no rows', file=sys.stderr)
        sys.exit(2)
    with open(a.out, 'w', encoding='utf-8', newline='') as f:
        f.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
        for r in out:
            f.write('\t'.join(r) + '\n')
    with open(a.out, encoding='utf-8') as f:
        rd = [l.rstrip('\n').split('\t') for l in f][1:]
    ok = (len(rd) == len(out) and len({r[3] for r in rd}) == len(rd) and all(len(r) == 7 and r[4] for r in rd)
          and len(rd) <= total_heads)
    print(f'rows={len(rd)} groups={len(counts)} heads_seen={total_heads} absent={len(absent)} selfcheck={"passed" if ok else "failed"}')
    for k, v in sorted(counts.items()):
        print(f'  {k}: {v}')
    if absent:
        print('absent: ' + ', '.join(absent))
    sys.exit(0 if ok else 3)


main()
