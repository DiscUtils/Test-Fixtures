#!/usr/bin/env python3
"""unsquashfs_checks.py - list the sites in squashfs-tools unsquashfs where bad on-disk data is detected and refused,
failed or warned about (list invariant/unsquashfs-checks).

Run:    python -I unsquashfs_checks.py --out OUT.tsv [--src-root DIR] [--squashfs-tools-tag 4.7.5]
                                       [--at-tag TAG | squashfs-tools=TAG]
        --at-tag reruns at another release (refs then carry @TAG). A file listed in REQUIRED_FROM and absent at an
        earlier tag gives one "not present at <tag>" row; at or after its tag a missing file exits non-zero.
Needs:  Python 3.8+, standard library only. Source tree at <src-root>/squashfs-tools/<tag>/squashfs-tools (src-root
        defaults to $CORPUS_SRC or ~/.cache/corpus-src).
Output: TSV  item group value key ref how notes ; key = item|group|value (item = function, group = source file,
        value = line number of the site). how = the enclosing condition and the message text. notes = site kind
        (ERROR / BAD_ERROR / EXIT_UNSQUASH / return FALSE) and a class: data (bad on-disk data), os (I/O, thread or
        system failure), mem (allocation; MEM_ERROR is listed only as class mem).
Method: text scan (no C parser needed: macro calls and `return FALSE` are found by name). Function = the col-0
        signature block before a col-0 `{` up to the col-0 `}`. Macro arguments are read to the balanced `)`. The
        condition is the nearest enclosing `if/else if/while/for/switch/case` line (lower indent), found by walking
        back. Skipped: command-line and option-parsing functions (SKIP_FUNCS) and code only for formats 1 to 3.
Self-check: a second count per file, by raw regex over the whole file with comments blanked, of
        ERROR( BAD_ERROR( MEM_ERROR( EXIT_UNSQUASH, `return FALSE` lines; must equal rows + skipped lines.
Exit:   0 ok; 1 on a missing file, no function found, self-check mismatch or timeout (60 s per file).
"""
import argparse, os, re, sys, time

FILES = ["unsquashfs.c", "unsquash-4.c", "unsquash-1234.c", "unsquash-34.c", "unsquashfs_xattr.c", "read_xattrs.c"]
REQUIRED_FROM = {f: "4.0" for f in FILES}   # all exist since 4.x; unsquash-34.c, unsquash-1234.c since 4.0
# command-line / option parsing / pseudo-file output: not on-disk data
SKIP_FUNCS = {"parse_number", "parse_numberll", "parse_number_percent", "parse_number_unsigned", "parse_options",
              "parse_cat_options", "option_with_arg", "check_pager", "check_sqfs_cmdline", "print_version",
              "process_extract_files", "process_exclude_files", "add_extract", "add_exclude", "parse_excludes",
              "resolve_symlinks", "process_filename", "generate_pseudo"}
# code only for formats 1-3 (4.0 read paths only are wanted)
FORMAT123_FUNCS = {"read_super_1", "read_super_2", "read_super_3", "squashfs_opendir_1", "squashfs_opendir_2",
                   "squashfs_opendir_3", "read_filesystem_tables_1", "read_filesystem_tables_2",
                   "read_filesystem_tables_3", "read_inode_1", "read_inode_2", "read_inode_3",
                   "read_uids_guids", "read_fragment_table_1", "read_fragment_table_2", "read_fragment_table_3"}
PER_FILE_S = 60
SITE = re.compile(r'\b(BAD_ERROR|MEM_ERROR|ERROR)\s*\(|\bEXIT_UNSQUASH\b|\breturn\s+FALSE\b')
RAW = re.compile(r'\b(?:BAD_ERROR|MEM_ERROR|ERROR)\s*\(|\bEXIT_UNSQUASH\b|\breturn\s+FALSE\b')
COND = re.compile(r'^\s*(?:\}\s*)?(if|else\s+if|while|for|switch|case|default)\b')


def die(msg):
    sys.stderr.write("unsquashfs_checks: " + msg + "\n")
    sys.exit(1)


def blank_comments(t):
    def rep(m):
        return re.sub(r'[^\n]', ' ', m.group(0))
    t = re.sub(r'/\*.*?\*/', rep, t, flags=re.S)
    t = re.sub(r'//[^\n]*', rep, t)
    return t


def indent(l):
    return len(l) - len(l.lstrip('\t '))  # tab counts 1, spaces counted too; files use tabs


def functions(lines):
    """list of (name, start_line_idx, end_line_idx) using col-0 '{' and '}'."""
    out = []
    i = 0
    n = len(lines)
    while i < n:
        if lines[i].startswith('{'):
            j = i - 1
            while j > 0 and lines[j - 1].strip() != '' and not lines[j - 1].startswith(('#', '}', '/', ' *')) \
                    and not lines[j - 1].rstrip().endswith(';'):
                j -= 1
            sig = ' '.join(lines[j:i])
            m = re.search(r'(\w+)\s*\(', sig)
            name = m.group(1) if m else None
            k = i + 1
            while k < n and not lines[k].startswith('}'):
                k += 1
            if name:
                out.append((name, i, k))
            i = k
        i += 1
    return out


def read_call(text_lines, idx, col):
    """text from the open paren at (idx,col) to the balanced close paren, joined on one line."""
    depth = 0
    buf = []
    i = idx
    c = col
    instr = False
    while i < len(text_lines):
        l = text_lines[i]
        while c < len(l):
            ch = l[c]
            if instr:
                buf.append(ch)
                if ch == '\\':
                    c += 1
                    if c < len(l):
                        buf.append(l[c])
                elif ch == '"':
                    instr = False
            else:
                if ch == '"':
                    instr = True
                    buf.append(ch)
                elif ch == '(':
                    depth += 1
                    buf.append(ch)
                elif ch == ')':
                    depth -= 1
                    buf.append(ch)
                    if depth == 0:
                        return re.sub(r'\s+', ' ', ''.join(buf))
                else:
                    buf.append(ch)
            c += 1
        buf.append(' ')
        i += 1
        c = 0
    return re.sub(r'\s+', ' ', ''.join(buf))


def enclosing_cond(lines, idx, fstart):
    """nearest enclosing condition header for line idx (walk back to lines with lower indent)."""
    cur = indent(lines[idx])
    chain = []
    j = idx - 1
    while j > fstart and len(chain) < 2:
        l = lines[j]
        if l.strip() and not l.lstrip().startswith(('#', '/*', '*')) and indent(l) < cur:
            if COND.match(l):
                # gather continuation lines of a multi-line condition
                k = j
                text = l.strip()
                while text.count('(') > text.count(')') and k + 1 < idx:
                    k += 1
                    text += ' ' + lines[k].strip()
                chain.append(re.sub(r'\s+', ' ', text).rstrip('{').strip())
                cur = indent(l)
                if re.match(r'^\s*(if|while|for|switch)\b', l) and not re.match(r'^\s*else', l):
                    pass
            elif l.strip() in ('{', '}') or l.strip().startswith('else'):
                cur = min(cur, indent(l)) if l.strip().startswith('else') else cur
        j -= 1
    return ' && '.join(reversed(chain)) if chain else ''


def classify(kind, msg, cond):
    if kind == 'MEM_ERROR':
        return 'mem'
    s = (msg + ' ' + cond).lower()
    if re.search(r'pthread|sigaction|signal|malloc|calloc|realloc|mmap|open\b|fstat|lseek|\bwrite\b|writing|'
                 r'chdir|mkdir|mknod|chmod|chown|symlink|link\b|unlink|utime|lsetxattr|setxattr|ioctl|'
                 r'getrlimit|terminal|thread|queue|cache|read failed|failed to read|read_fs_bytes|read_bytes', s) \
            and not re.search(r'corrupt|invalid|bad|too large|exceed', s):
        return 'os'
    return 'data'


def read_file(root, tag, fname, at_tag):
    path = os.path.join(root, fname)
    if not os.path.isfile(path):
        if at_tag and tag < REQUIRED_FROM[fname]:
            return None
        die("missing input %s" % path)
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def scan(fname, text, tag, suffix):
    t0 = time.time()
    clean = blank_comments(text)
    lines = clean.split('\n')
    funcs = functions(lines)
    if not funcs:
        die("no function found in %s" % fname)
    fmap = {}
    for name, s, e in funcs:
        for k in range(s, e + 1):
            fmap[k] = (name, s)
    rows = []
    skipped = 0
    for i, l in enumerate(lines):
        if time.time() - t0 > PER_FILE_S:
            die("timeout in %s" % fname)
        if not RAW.search(l):
            continue
        fn, fs = fmap.get(i, ("<file-scope>", 0))
        if fn in SKIP_FUNCS or fn in FORMAT123_FUNCS:
            skipped += 1
            continue
        kinds = []
        msgs = []
        for m in SITE.finditer(l):
            if m.group(1):
                kinds.append(m.group(1))
                msgs.append(read_call(lines, i, m.end() - 1))
            elif 'EXIT_UNSQUASH' in m.group(0):
                kinds.append('EXIT_UNSQUASH')
            else:
                kinds.append('return FALSE')
        if kinds == ['return FALSE'] and indent(l) <= 1:
            pass  # unconditional return FALSE at function top-level: still a failure exit; kept, flagged below
        cond = enclosing_cond(lines, i, fs)
        msg = ' | '.join(msgs)
        kind = '+'.join(dict.fromkeys(kinds))
        cls = classify(kinds[0] if kinds[0] == 'MEM_ERROR' else 'x', msg, cond)
        how = ('when: ' + cond if cond else 'unconditional at this level') + ((' ; ' + msg) if msg else '')
        note = '%s; class=%s' % (kind, cls)
        if kinds == ['return FALSE'] and not cond:
            note += '; no enclosing test found (return follows an earlier error site or is the plain failure return)'
        rows.append((fn, fname, str(i + 1), "%s:%s:%d %s%s" % ('squashfs-tools', 'squashfs-tools/' + fname, i + 1, fn, suffix), how, note))
    # second count: raw regex on the whole blanked text, per line
    second = sum(1 for l in lines if RAW.search(l))
    if second != len(rows) + skipped:
        die("self-check mismatch in %s: rows %d + skipped %d != raw lines %d" % (fname, len(rows), skipped, second))
    return rows, skipped, second


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    ap.add_argument('--squashfs-tools-tag', default='4.7.5')
    ap.add_argument('--at-tag', default=None)
    a = ap.parse_args()
    tag = a.squashfs_tools_tag
    at = None
    if a.at_tag:
        at = a.at_tag.split('=')[-1] if '=' in a.at_tag else a.at_tag
        if '=' in a.at_tag and a.at_tag.split('=')[0] != 'squashfs-tools':
            die("unknown source name in --at-tag")
        tag = at
    suffix = '@' + at if at else ''
    root = os.path.join(a.src_root, 'squashfs-tools', tag, 'squashfs-tools')
    if not os.path.isdir(root):
        die("source tree not found: " + root)
    allrows = []
    summary = []
    for f in FILES:
        text = read_file(root, tag, f, at)
        if text is None:
            allrows.append(('<file>', f, 'n/a', '<file>|%s|n/a' % f, 'squashfs-tools:squashfs-tools/%s%s' % (f, suffix),
                            'not present at %s' % tag, ''))
            continue
        rows, sk, sec = scan(f, text, tag, suffix)
        allrows.extend(rows)
        summary.append((f, len(rows), sk, sec))
    seen = set()
    outl = ["item\tgroup\tvalue\tkey\tref\thow\tnotes"]
    for fn, g, v, ref, how, note in [(r[0], r[1], r[2], r[3], r[4], r[5]) if False else (r[0], r[1], r[2], r[3], r[4], r[5]) for r in allrows]:
        pass
    for r in allrows:
        if len(r) == 7:
            item, g, v, key, ref, how, note = r
        else:
            item, g, v, ref, how, note = r
            key = "%s|%s|%s" % (item, g, v)
        if key in seen:
            die("duplicate key " + key)
        seen.add(key)
        outl.append('\t'.join(x.replace('\t', ' ').replace('\n', ' ') for x in (item, g, v, key, ref, how, note)))
    outl_sorted = [outl[0]] + sorted(outl[1:], key=lambda s: (s.split('\t')[1], int(s.split('\t')[2]) if s.split('\t')[2].isdigit() else 0))
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(outl_sorted) + '\n')
    for f, n, sk, sec in summary:
        print("%s rows=%d skipped=%d second-count=%d" % (f, n, sk, sec))
    print("selfcheck ok; rows=%d" % (len(outl_sorted) - 1))


if __name__ == '__main__':
    main()
