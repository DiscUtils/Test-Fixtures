#!/usr/bin/env python3
"""ext4 anchor list: ioctls (corpus-discover step 2).

Writes .corpus-work/ext4/lists/recipe/ioctls.tsv with the groups
  handled          one row per `case` label of the cmd switch in __ext4_ioctl and ext4_compat_ioctl
                   (libclang token stream of each function; no semantic analysis, the kernel headers are not present)
  handled          also the FS_IOC_{GET,SET}FLAGS, FS_IOC_FS{GET,SET}XATTR labels of do_vfs_ioctl in fs/ioctl.c that call the
                   file_attr.c wrappers reaching the ext4 hooks, and the two FS_IOC32_*FLAGS compat labels there
  handled-fileattr the ext4_fileattr_get / ext4_fileattr_set hooks (ioctls that reach ext4 through the VFS)
  defined          every EXT4_IOC* object-like macro (libclang preprocessing record, -D__KERNEL__ -DCONFIG_COMPAT) in fs/ext4/ext4.h and include/uapi/linux/ext4.h
  defined-uapi     every FS_IOC* object-like macro in the uapi fs.h, fscrypt.h, fsverity.h, fsmap.h, plus the
                   other command names a handled label uses that these headers define (FITRIM)
  changes-disk     yes/no per handled command, by a text rule (see RULE below); how = text-only

Run (Git Bash or any shell):
  ~/.venvs/corpus/Scripts/python .claude/skills/corpus-ext4/scripts/anchors/ioctls.py \
      [--src-root DIR] [--linux-tag v7.3] [--e2fsprogs-tag v1.47.4] --out .corpus-work/ext4/lists/recipe/ioctls.tsv

Needs: Python 3.8+, the `libclang` package (clang.cindex), git on PATH (only for tags with no checked-out tree).
--src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src; the tree is <root>/linux/<tag>. If that directory does
not exist the files are read with `git show <tag>:<path>` from any checkout under <root>/linux/. The e2fsprogs tag is
accepted for the common interface and is not read: no e2fsprogs file defines or handles a kernel ioctl case label
that this list needs.
--git-fallback lets a file that is missing inside an existing tree be read with `git show <tag>:<path>` from that
tree; the row's notes say so. Without it a missing file is an error.

Output shape (all four recipe lists): header `item<TAB>group<TAB>value<TAB>key<TAB>ref<TAB>how<TAB>notes`; key is the full
item|group|value and unique in the list (rows that share a key are merged, the others' refs go to the notes, and each merge is
reported on stderr as "DUPLICATE KEY merged"). `--at-tag TAG` reruns at another tag (a v1.* tag is an e2fsprogs tag, any other a
linux tag; `linux=TAG,e2fsprogs=TAG` sets both) and overrides --linux-tag / --e2fsprogs-tag. Every input has a "required from"
tag (REQUIRED_FROM): before it a missing input gives one `not-present` row (empty ref, how `absent`), from it on a failure.

Exit codes: 0 all checks pass and the TSV is written; 1 usage; 2 missing input file, function or macro;
3 parse failure or timeout; 4 self-check mismatch. Nothing is written to --out on a non-zero exit.
Per-file parse limit 60 s, total 600 s.

changes-disk RULE (text-only heuristic). For a handled command, take the text of its case group in __ext4_ioctl
(comments removed): from its label to the next label that starts a new group. The row is `yes` when any of these
patterns matches (R1) in the group text itself or (R2) in the body of a function whose name is called in the group
and that is defined in fs/ext4/*.c (one level of calls, all definitions of that name):
  P1 ext4_journal_start*(      P2 mnt_want_write*(      P3 a call to (fscrypt|fsverity)_ioctl_(set|enable)*(
Otherwise `no`. The notes of each row name the patterns that matched and where.
"""
import argparse
import multiprocessing as mp
import os
import re
import subprocess
import sys
import time

PER_FILE_S = 60
TOTAL_S = 600
T0 = time.time()

LINUX_FILES = {
    'ioctl': 'fs/ext4/ioctl.c',
    'ext4h': 'fs/ext4/ext4.h',
    'uext4': 'include/uapi/linux/ext4.h',
    'fs': 'include/uapi/linux/fs.h',
    'fscrypt': 'include/uapi/linux/fscrypt.h',
    'fsverity': 'include/uapi/linux/fsverity.h',
    'fsmap': 'include/uapi/linux/fsmap.h',
}
C_KEYWORDS = {'if', 'else', 'while', 'for', 'switch', 'return', 'sizeof', 'case', 'do', 'defined', 'typeof',
              'unlikely', 'likely', '__typeof__', 'BUILD_BUG_ON', 'WARN_ON', 'WARN_ON_ONCE', 'BUG_ON'}


# input -> tag from which it is required (first release that has it; found by probing the linux tags with git cat-file)
REQUIRED_FROM = {
    'ioctl': 'v2.6.19',     # fs/ext4/ioctl.c
    'ext4h': 'v2.6.26',     # fs/ext4/ext4.h
    'uext4': 'v6.4',        # include/uapi/linux/ext4.h
    'fs': 'v2.6.11',        # include/linux/fs.h until the uapi split, include/uapi/linux/fs.h from v3.7
    'fscrypt': 'v5.4',      # include/uapi/linux/fscrypt.h
    'fsverity': 'v5.4',     # include/uapi/linux/fsverity.h
    'fsmap': 'v4.12',       # include/uapi/linux/fsmap.h
}
FILE_ATTR_FROM = 'v6.17'    # fs/file_attr.c; before it the fileattr wrappers are in fs/ioctl.c


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


# ---------------------------------------------------------------- source access
class Tree:
    def __init__(self, root, name, tag, git_fallback):
        self.dir = os.path.join(root, name, tag)
        self.has_tree = os.path.isdir(self.dir)
        in_git = os.path.exists(os.path.join(self.dir, '.git'))
        if self.has_tree and in_git:
            # a git checkout is read as files only when its HEAD is this tag; otherwise through `git show <tag>:<path>`
            r = subprocess.run(['git', '-C', self.dir, 'rev-parse', 'HEAD', tag + '^{commit}'], capture_output=True, text=True)
            heads = r.stdout.split()
            self.has_tree = r.returncode == 0 and len(heads) == 2 and heads[0] == heads[1]
            # a sparse checkout of this tag: a file outside its worktree is read with git show (the same tag)
            git_fallback = True
        self.tag = tag
        self.git_fallback = git_fallback
        self.gitdir = None
        base = os.path.join(root, name)
        if self.has_tree:
            self.gitdir = self.dir
        elif os.path.isdir(base):
            for d in sorted(os.listdir(base)):
                if os.path.exists(os.path.join(base, d, '.git')):
                    self.gitdir = os.path.join(base, d)
                    break
        if self.gitdir is None:
            raise Fail(2, 'no source tree or git checkout for %s at %s' % (name, os.path.join(root, name)))

    def _git(self, *args):
        env = dict(os.environ, GIT_NO_LAZY_FETCH='1')
        r = subprocess.run(['git', '-C', self.gitdir] + list(args), capture_output=True, env=env)
        if r.returncode != 0:
            return None
        return r.stdout

    def read(self, rel):
        """Return (text, via_git)."""
        if self.has_tree:
            p = os.path.join(self.dir, rel)
            if os.path.isfile(p):
                with open(p, 'rb') as f:
                    return f.read().decode('utf-8', 'replace'), False
            if not self.git_fallback:
                raise Fail(2, 'missing expected file %s in %s' % (rel, self.dir))
        out = self._git('show', '%s:%s' % (self.tag, rel))
        if out is None:
            raise Fail(2, 'missing expected file %s at tag %s (git show failed in %s)' % (rel, self.tag, self.gitdir))
        return out.decode('utf-8', 'replace'), True

    def listdir(self, rel):
        if self.has_tree and os.path.isdir(os.path.join(self.dir, rel)):
            return sorted(os.listdir(os.path.join(self.dir, rel)))
        out = self._git('ls-tree', '--name-only', '%s:%s' % (self.tag, rel))
        if out is None:
            raise Fail(2, 'missing expected directory %s' % rel)
        return sorted(out.decode().split())


# ---------------------------------------------------------------- text helpers
def strip_comments(text):
    """Remove comments and string/char literal contents, keeping line structure."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith('/*', i):
            j = text.find('*/', i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r'[^\n]', ' ', text[i:j]))
            i = j
        elif text.startswith('//', i):
            j = text.find('\n', i)
            j = n if j < 0 else j
            out.append(' ' * (j - i))
            i = j
        elif c in '"\'':
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == '\\' else 1
            j = min(j + 1, n)
            out.append(c + re.sub(r'[^\n]', ' ', text[i + 1:j - 1]) + c)
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def func_defs(text, name):
    """All definitions of function `name` in text: list of (start_line, end_line, body_text_without_comments)."""
    clean = strip_comments(text)
    res = []
    for m in re.finditer(r'(?m)^(?:[A-Za-z_][\w \t\*]*[ \t\*])?%s[ \t]*\(' % re.escape(name), clean):
        k = m.end()
        depth = 1
        while k < len(clean) and depth:
            depth += {'(': 1, ')': -1}.get(clean[k], 0)
            k += 1
        rest = re.match(r'\s*(\{|;|,|\))', clean[k:])
        if not rest or rest.group(1) != '{':
            continue
        b = k + rest.start(1)
        depth, e = 0, b
        while e < len(clean):
            ch = clean[e]
            if ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    break
            e += 1
        if depth != 0:
            raise Fail(3, 'unbalanced braces in function %s' % name)
        res.append((clean.count('\n', 0, m.start()) + 1, clean.count('\n', 0, e) + 1, clean[m.start():e + 1]))
    return res


def line_of(text, off):
    return text.count('\n', 0, off) + 1


# ---------------------------------------------------------------- libclang workers (run in a child process)
def _clang_macros(args):
    path, text, wanted_re = args
    import clang.cindex as ci
    # A missing #include is a fatal error that ends preprocessing, so include lines are blanked (line numbers kept).
    ptext = re.sub(r'(?m)^[ 	]*#[ 	]*include\b.*$', '', text)
    tu = ci.Index.create().parse(
        path, args=['-x', 'c', '-nostdinc', '-w', '-D__KERNEL__', '-DCONFIG_COMPAT', '-DCONFIG_JBD2_DEBUG'],
        unsaved_files=[(path, ptext)],
        options=ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD | ci.TranslationUnit.PARSE_SKIP_FUNCTION_BODIES)
    rx = re.compile(wanted_re)
    out = []
    for c in tu.cursor.get_children():
        if c.kind != ci.CursorKind.MACRO_DEFINITION:
            continue
        if not rx.match(c.spelling):
            continue
        if c.location.file is None or c.location.file.name != path:
            continue
        toks = list(c.get_tokens())
        fn_like = (len(toks) > 1 and toks[1].spelling == '(' and toks[1].extent.start.offset == toks[0].extent.end.offset)
        ext = c.extent
        raw = ptext.encode('utf-8')[ext.start.offset:ext.end.offset].decode('utf-8', 'replace')
        raw = re.sub(r'\\\r?\n', ' ', raw)
        body = raw[len(c.spelling):].strip() if raw.startswith(c.spelling) else ' '.join(t.spelling for t in toks[1:])
        body = re.sub(r'/\*.*?\*/', ' ', body, flags=re.S)
        body = re.sub(r'\s+', ' ', body).strip()
        out.append((c.spelling, fn_like, body, c.location.line))
    return out


def _clang_cases(args):
    """Tokenise one function slice with clang's lexer and return the labels of its outer `switch (cmd)`.
    No semantic analysis is used: the slice is parsed without the kernel headers, so undeclared names would make
    the AST drop statements. Result: list of (label, line, group_start_line, group_end_line)."""
    path, text, first_line = args
    import clang.cindex as ci
    src = chr(10) * (first_line - 1) + text
    tu = ci.Index.create().parse(path, args=['-x', 'c', '-nostdinc', '-w'], unsaved_files=[(path, src)],
                                 options=ci.TranslationUnit.PARSE_SKIP_FUNCTION_BODIES)
    ext = tu.get_extent(path, (0, len(src.encode('utf-8'))))
    toks = [(t.spelling, t.location.line, t.kind.name) for t in tu.get_tokens(extent=ext)]
    n = len(toks)
    sw = None
    for i in range(n - 4):
        if toks[i][0] == 'switch' and toks[i + 1][0] == '(' and toks[i + 2][0] == 'cmd' and toks[i + 3][0] == ')'                 and toks[i + 4][0] == '{':
            sw = i + 4
            break
    if sw is None:
        raise RuntimeError('no switch (cmd) { found in %s' % path)
    depth, i = 0, sw
    labels = []          # (label, line, is_stacked_on_previous, depth1_index)
    close_line = None
    prev_was_label_end = False
    while i < n:
        tok, line, kind = toks[i]
        if tok == '{':
            depth += 1
        elif tok == '}':
            depth -= 1
            if depth == 0:
                close_line = line
                break
        elif depth == 1 and kind == 'KEYWORD' and tok in ('case', 'default'):
            j, pd = i + 1, 0
            while j < n and not (toks[j][0] == ':' and pd == 0):
                pd += {'(': 1, ')': -1}.get(toks[j][0], 0)
                j += 1
            if j >= n:
                raise RuntimeError('unterminated case label at line %d' % line)
            lab = ''.join(x[0] for x in toks[i + 1:j]) if tok == 'case' else 'default'
            labels.append((lab, line, prev_was_label_end))
            prev_was_label_end = True
            i = j + 1
            continue
        if depth >= 1 and tok not in ('{',):
            prev_was_label_end = False
        elif tok == '{':
            prev_was_label_end = False
        i += 1
    if close_line is None:
        raise RuntimeError('switch (cmd) body not closed in %s' % path)
    starts = [k for k, l in enumerate(labels) if not l[2]]
    res = []
    for gi, k in enumerate(starts):
        gs = labels[k][1]
        ge = (labels[starts[gi + 1]][1] - 1) if gi + 1 < len(starts) else close_line - 1
        k2 = starts[gi + 1] if gi + 1 < len(starts) else len(labels)
        for l in labels[k:k2]:
            if l[0] != 'default':
                res.append((l[0], l[1], gs, ge))
    return res


def _child(fn, args, q):
    try:
        q.put(('ok', fn(args)))
    except Exception as e:  # noqa
        q.put(('err', '%s: %s' % (type(e).__name__, e)))


def run_limited(fn, args, what):
    left = TOTAL_S - (time.time() - T0)
    if left <= 0:
        raise Fail(3, 'total time limit of %d s reached before %s' % (TOTAL_S, what))
    limit = min(PER_FILE_S, left)
    q = mp.Queue()
    p = mp.Process(target=_child, args=(fn, args, q))
    p.start()
    try:
        kind, val = q.get(timeout=limit)
    except Exception:
        p.terminate()
        p.join()
        raise Fail(3, 'parse of %s timed out after %d s' % (what, limit))
    p.join()
    if kind != 'ok':
        raise Fail(3, 'parse of %s failed: %s' % (what, val))
    return val


# ---------------------------------------------------------------- main extraction
def is_command_value(val, known_cmds):
    if re.match(r'_IO(R|W|WR)?\s*\(', val):
        return True
    return val in known_cmds


# ---------------------------------------------------------------- recipe-list output (shared by the four recipe extractors)
# Every recipe list has the header RECIPE_HEADER; `key` is the full item|group|value and is unique in the list. Rows that share
# a key are merged into one (the first ref stays, the others go to the notes as "also at ...") and counted on stderr.
RECIPE_HEADER = "item\tgroup\tvalue\tkey\tref\thow\tnotes"


def tag_tuple(tag):
    """Version tuple of a tag (v2.6.28 -> (2, 6, 28), v1.47.4 -> (1, 47, 4)); fails on a tag with no number."""
    nums = re.findall(r"\d+", tag)
    if not nums:
        raise ValueError("cannot read a version from tag %r" % tag)
    return tuple(int(n) for n in nums)


def required_at(tag, since):
    """True when an input that is required from tag `since` on is required at `tag`."""
    return tag_tuple(tag) >= tag_tuple(since)


def absent_row(path, tag, since):
    """The one row an input gives before the tag it is required from (instead of a failure); ref is empty on purpose."""
    return (path, "not-present", tag, "", "absent", "input required from %s; not present at %s" % (since, tag))


def resolve_at_tag(spec, linux_tag, e2fsprogs_tag):
    """--at-tag SPEC: `TAG` (a v1.* tag is an e2fsprogs tag, any other a linux tag) or `linux=TAG,e2fsprogs=TAG`."""
    for part in [p.strip() for p in spec.split(",") if p.strip()]:
        name, eq, tag = part.partition("=")
        if not eq:
            name, tag = ("e2fsprogs" if re.match(r"v1\.\d", part) else "linux"), part
        if name == "linux":
            linux_tag = tag
        elif name == "e2fsprogs":
            e2fsprogs_tag = tag
        else:
            raise ValueError("--at-tag: unknown source %r (linux or e2fsprogs)" % name)
    return linux_tag, e2fsprogs_tag


def write_recipe_tsv(path, rows):
    """rows: (item, group, value, ref, how, notes) tuples. Writes the list sorted by key and re-reads it as a self-check.
    Returns (row count, [(key, [refs])] of the keys that were merged)."""
    merged = {}
    for item, group, value, ref, how, notes in rows:
        for cell in (item, group, value, ref, how, notes):
            if "\t" in cell or "\n" in cell or "\r" in cell:
                raise ValueError("tab or line break in a cell: %r" % (cell,))
        key = "%s|%s|%s" % (item, group, value)
        merged.setdefault(key, []).append((ref, item, group, value, how, notes))
    out, dups = [], []
    for key in sorted(merged):
        group_rows = sorted(merged[key])
        ref, item, group, value, how, notes = group_rows[0]
        if len(group_rows) > 1:
            more = [r[0] for r in group_rows[1:] if r[0] and r[0] != ref]
            dups.append((key, [ref] + more))
            if more:
                notes = (notes + "; " if notes else "") + "also at " + ", ".join(more)
        out.append("\t".join((item, group, value, key, ref, how, notes)))
    tmp = path + ".tmp"
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(RECIPE_HEADER + "\n" + "\n".join(out) + "\n")
    # self-check of the written file: header, 7 cells, key == item|group|value, keys unique, count
    with open(tmp, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    if lines[-1] != "" or lines[0] != RECIPE_HEADER or len(lines) - 2 != len(merged):
        raise ValueError("self-check: the written list does not have the header and %d rows" % len(merged))
    seen = set()
    for ln in lines[1:-1]:
        c = ln.split("\t")
        if len(c) != 7 or c[3] != "|".join(c[:3]) or c[3] in seen:
            raise ValueError("self-check: bad or duplicate row %r" % ln[:80])
        seen.add(c[3])
    os.replace(tmp, path)
    return len(out), dups


def report_dups(dups):
    for key, refs in dups:
        print("DUPLICATE KEY merged: %s (%s)" % (key, ", ".join(refs)), file=sys.stderr)
    print("duplicate keys merged: %d" % len(dups), file=sys.stderr)



def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    ap.add_argument('--linux-tag', default='v7.3')
    ap.add_argument('--e2fsprogs-tag', default='v1.47.4')
    ap.add_argument('--at-tag', default=None,
                    help='run at this tag: TAG (a v1.* tag is e2fsprogs, any other linux) or linux=TAG,e2fsprogs=TAG; '
                         'overrides --linux-tag / --e2fsprogs-tag')
    ap.add_argument('--out', default='.corpus-work/ext4/lists/recipe/ioctls.tsv')
    ap.add_argument('--git-fallback', action='store_true')
    a = ap.parse_args()
    if a.at_tag:
        try:
            a.linux_tag, a.e2fsprogs_tag = resolve_at_tag(a.at_tag, a.linux_tag, a.e2fsprogs_tag)
        except ValueError as e:
            raise Fail(1, str(e))

    tree = Tree(a.src_root, 'linux', a.linux_tag, a.git_fallback)
    texts, via = {}, {}
    absent = []   # not-present rows of inputs read before the tag they are required from
    # Every input and the tag from which it is required (REQUIRED_FROM). Before that tag a missing input gives one
    # "not present" row; from it on a missing input is a failure. Before the uapi split (v3.7) the FS_IOC* macros are in
    # include/linux/fs.h, so the `fs` input has an alternative.
    for k in ('ioctl', 'ext4h', 'uext4', 'fs', 'fscrypt', 'fsverity', 'fsmap'):
        alts = [LINUX_FILES[k]] + (['include/linux/fs.h'] if k == 'fs' else [])
        for rel in alts:
            try:
                texts[k], via[k] = tree.read(rel)
                LINUX_FILES[k] = rel
                break
            except Fail:
                pass
        else:
            since = REQUIRED_FROM[k]
            if required_at(a.linux_tag, since):
                raise Fail(2, 'missing input %s (required from %s) at %s' % (' or '.join(alts), since, a.linux_tag))
            print('NOTE: input %s is not present at %s (required from %s): one not-present row' % (alts[0], a.linux_tag, since),
                  file=sys.stderr)
            absent.append(absent_row('linux:' + alts[0], a.linux_tag, since))
            del LINUX_FILES[k]
    if 'ioctl' not in texts or 'ext4h' not in texts:
        # nothing to parse: the ext4 ioctl source or header does not exist yet at this tag
        n, dups = write_recipe_tsv(a.out, absent)
        report_dups(dups)
        print('rows total %d (not-present only)' % n)
        return

    def ref(k, line):
        return 'linux:%s:%d' % (LINUX_FILES[k], line)

    def fb(k):
        return ' (file read with git show %s: it is outside the checked-out paths)' % a.linux_tag if via[k] else ''

    rows = []   # (item, group, value, ref, how, notes)

    # ---- defined / defined-uapi: libclang macro records, one file at a time
    macro_specs = [
        ('ext4h', r'^EXT4_IOC', 'defined'), ('uext4', r'^EXT4_IOC', 'defined'),
        ('fs', r'^(FS_IOC|FITRIM$)', 'defined-uapi'), ('fscrypt', r'^FS_IOC', 'defined-uapi'),
        ('fsverity', r'^FS_IOC', 'defined-uapi'), ('fsmap', r'^FS_IOC', 'defined-uapi'),
    ]
    macro_specs = [s for s in macro_specs if s[0] in LINUX_FILES]
    defs = {}   # name -> list of (group, value, file key, line)
    for k, rx, grp in macro_specs:
        macs = run_limited(_clang_macros, (LINUX_FILES[k], texts[k], rx), LINUX_FILES[k])
        for name, fn_like, body, line in macs:
            if fn_like:
                continue
            defs.setdefault(name, []).append((grp, body, k, line))
    # fs.h FITRIM was matched only so handled labels resolve; keep FITRIM, drop nothing else extra.

    # ---- handled: switch (cmd) labels, parsed
    ioctl = texts['ioctl']
    handled = []   # (label, line, func, group_start, group_end)
    # Old trees have the command switch directly in ext4_ioctl; when __ext4_ioctl exists it holds the switch.
    main_fn = '__ext4_ioctl' if func_defs(ioctl, '__ext4_ioctl') else 'ext4_ioctl'
    sw_funcs = [main_fn, 'ext4_compat_ioctl']
    func_text = {}
    # ext4_fileattr_get/set exist from v5.8 (the VFS fileattr hooks); before that the commands are plain cases.
    has_fileattr = bool(func_defs(ioctl, 'ext4_fileattr_get')) and bool(func_defs(ioctl, 'ext4_fileattr_set'))
    if not has_fileattr:
        print('SKIP: ext4_fileattr_get/ext4_fileattr_set are not in %s at %s (pre-fileattr tree): no handled-fileattr, '
              'routed or FS_IOC32 compat rows' % (LINUX_FILES['ioctl'], a.linux_tag), file=sys.stderr)
    for fname in sw_funcs + (['ext4_fileattr_get', 'ext4_fileattr_set'] if has_fileattr else []):
        d = func_defs(ioctl, fname)
        if not d:
            raise Fail(2, 'function %s not found in %s' % (fname, LINUX_FILES['ioctl']))
        func_text[fname] = d
    clean_ioctl_lines = strip_comments(ioctl).split('\n')
    raw_lines = ioctl.split('\n')
    for fname in sw_funcs:
        s, e, _ = func_text[fname][0]
        slice_text = '\n'.join(raw_lines[s - 1:e])
        for label, line, gs, ge in run_limited(_clang_cases, (LINUX_FILES['ioctl'], slice_text, s),
                                               '%s (%s)' % (LINUX_FILES['ioctl'], fname)):
            if label is None:
                raise Fail(3, 'case label without a constant in %s at line %d' % (fname, line))
            handled.append((label, line, fname, gs, ge))

    # ---- changes-disk machinery
    ext4_files = [f for f in tree.listdir('fs/ext4') if f.endswith('.c') or f.endswith('.h')]
    ext4_text = {}

    def ext4_src(f):
        if f not in ext4_text:
            if f == 'ioctl.c':
                ext4_text[f] = ioctl
            else:
                ext4_text[f] = tree.read('fs/ext4/' + f)[0]
        return ext4_text[f]

    def callee_bodies(name):
        out = []
        for f in ['ioctl.c'] + [x for x in ext4_files if x != 'ioctl.c']:
            t = ext4_src(f)
            if name not in t:
                continue
            for s, e, body in func_defs(t, name):
                out.append((f, s, body))
        return out

    P1 = re.compile(r'\bext4_journal_start\w*\s*\(')
    P2 = re.compile(r'\bmnt_want_write\w*\s*\(')
    P3 = re.compile(r'\b((?:fscrypt|fsverity)_ioctl_(?:set|enable)\w*)\s*\(')

    def decide(group_text, label):
        ev = []
        for rx, tag in ((P1, 'P1'), (P2, 'P2'), (P3, 'P3')):
            m = rx.search(group_text)
            if m:
                ev.append('%s %s in case group' % (tag, m.group(0).rstrip('( ').strip()))
        calls = []
        for m in re.finditer(r'\b([A-Za-z_]\w*)\s*\(', group_text):
            n = m.group(1)
            if n not in C_KEYWORDS and n not in calls:
                calls.append(n)
        ndef = 0
        for n in calls:
            for f, s, body in callee_bodies(n):
                ndef += 1
                for rx, tag in ((P1, 'P1'), (P2, 'P2'), (P3, 'P3')):
                    m = rx.search(body)
                    if m:
                        ev.append('%s %s in %s() fs/ext4/%s:%d' % (tag, m.group(0).rstrip('( ').strip(), n, f, s))
        return ev, ndef

    # ---- build rows
    cases_by_func = {}
    for label, line, fname, gs, ge in handled:
        cases_by_func.setdefault(fname, set()).add(label)

    def resolve(name):
        """value text and define citations for a command name; chains followed through the same tables."""
        seen, chain, cur = set(), [], name
        while cur in defs and cur not in seen:
            seen.add(cur)
            g, val, k, line = defs[cur][0]
            chain.append((cur, val, k, line, len(defs[cur])))
            cur = val if re.fullmatch(r'[A-Za-z_]\w*', val) else None
        return chain

    for label, line, fname, gs, ge in handled:
        chain = resolve(label)
        if not chain:
            raise Fail(4, 'handled label %s (%s:%d) has no #define in the scanned headers' % (label, fname, line))
        val0 = chain[0][1]
        notes = ['in %s' % fname]
        for nm, val, k, dl, cnt in chain:
            notes.append('define %s at %s%s%s' % (nm, ref(k, dl), '' if cnt == 1 else ' and %d more' % (cnt - 1), fb(k)))
        if fname == 'ext4_compat_ioctl':
            gtxt = '\n'.join(clean_ioctl_lines[gs - 1:ge])
            m = re.search(r'\bcmd\s*=\s*(\w+)\s*;', gtxt) if label.startswith(('EXT4_IOC32_',)) else None
            if m:
                tgt = m.group(1)
                inmain = tgt in cases_by_func.get('__ext4_ioctl', set())
                notes.append('translated to %s, which %s a case label in __ext4_ioctl' % (tgt, 'has' if inmain else 'has no'))
            elif label.startswith('EXT4_IOC32_GROUP_ADD'):
                notes.append('converted by compat code, then calls ext4_ioctl_group_add')
            else:
                notes.append('passed through to ext4_ioctl')
        rows.append((label, 'handled', val0, ref('ioctl', line), 'parsed', '; '.join(notes)))

    # fileattr hooks
    # The wrappers are in fs/file_attr.c since it was split out of fs/ioctl.c (v7.0 era); before that they are in fs/ioctl.c.
    vio, vio_via = tree.read('fs/ioctl.c')
    vio_clean = strip_comments(vio)
    vio_lines = vio_clean.split(chr(10))
    fa_rel = 'fs/ioctl.c'
    fa_text = vio
    if has_fileattr:
        try:
            fa_text = tree.read('fs/file_attr.c')[0]
            fa_rel = 'fs/file_attr.c'
        except Fail:
            if required_at(a.linux_tag, FILE_ATTR_FROM):
                raise Fail(2, 'missing input fs/file_attr.c (required from %s) at %s' % (FILE_ATTR_FROM, a.linux_tag))
            print('NOTE: fs/file_attr.c is not present at %s (required from %s); the fileattr wrappers are read in fs/ioctl.c'
                  % (a.linux_tag, FILE_ATTR_FROM), file=sys.stderr)
    fa_clean = strip_comments(fa_text)
    for fname, ops in ((('ext4_fileattr_get', 'fileattr_get'), ('ext4_fileattr_set', 'fileattr_set')) if has_fileattr else ()):
        s = func_text[fname][0][0]
        refs = []
        for rel in ('fs/ext4/file.c', 'fs/ext4/namei.c'):
            t = tree.read(rel)[0]
            m = re.search(r'\.%s\s*=\s*%s\b' % (ops, fname), t)
            if not m:
                raise Fail(2, 'inode_operations hook .%s = %s not found in %s' % (ops, fname, rel))
            refs.append('%s:%d' % (rel, line_of(t, m.start())))
        m = re.search(r'->%s\(' % ops, strip_comments(fa_text))
        if not m:
            raise Fail(2, 'call of ->%s( not found in %s' % (ops, fa_rel))
        wr = [w for w in ('ioctl_getflags', 'ioctl_setflags', 'ioctl_fsgetxattr', 'ioctl_fssetxattr')
              if not re.search(r'(?m)^(?:static )?int %s\(' % w, fa_text)]
        if wr:
            raise Fail(2, 'wrapper functions not found in %s: %s' % (fa_rel, wr))
        rows.append((fname, 'handled-fileattr', ops, ref('ioctl', s), 'parsed',
                     'inode_operations hook set at %s; called from linux:%s:%d (vfs_fileattr_*, reached by '
                     'ioctl_getflags, ioctl_setflags, ioctl_fsgetxattr, ioctl_fssetxattr%s); the commands that reach '
                     'the wrappers are the `handled` rows with ref linux:fs/ioctl.c'
                     % (' and '.join('linux:' + r for r in refs), fa_rel, line_of(fa_text, m.start()),
                        ' and the file_getattr and file_setattr syscalls' if fa_rel == 'fs/file_attr.c' else '')))

    # commands the VFS routes to the fileattr hooks: fs/ioctl.c do_vfs_ioctl labels whose group calls a fileattr wrapper
    wrappers = {}
    routed = []
    if has_fileattr:
        for w in ('ioctl_getflags', 'ioctl_setflags', 'ioctl_fsgetxattr', 'ioctl_fssetxattr'):
            mm = re.search(r'(?m)^(?:static )?int %s\(' % w, fa_clean)
            if not mm:
                raise Fail(2, 'wrapper %s not found in %s' % (w, fa_rel))
            wrappers[w] = line_of(fa_clean, mm.start())
        d = func_defs(vio, 'do_vfs_ioctl')
        if not d:
            raise Fail(2, 'function do_vfs_ioctl not found in fs/ioctl.c')
        vs, ve, _ = d[0]
        for label, line, gs, ge in run_limited(_clang_cases, ('fs/ioctl.c', chr(10).join(vio.split(chr(10))[vs - 1:ve]), vs),
                                               'fs/ioctl.c (do_vfs_ioctl)'):
            gtxt = chr(10).join(vio_lines[gs - 1:ge])
            for w in wrappers:
                if re.search(r'\b%s\s*\(' % w, gtxt):
                    routed.append((label, line, w))
    for label, line, w in routed:
        chain = resolve(label)
        if not chain:
            raise Fail(4, 'routed label %s has no #define in the scanned headers' % label)
        rows.append((label, 'handled', chain[0][1], 'linux:fs/ioctl.c:%d' % line, 'parsed',
                     'routed by do_vfs_ioctl in fs/ioctl.c:%d to %s (linux:%s:%d), which calls vfs_fileattr_*, '
                     'which calls the ext4 hook ext4_fileattr_%s; define %s at %s'
                     % (line, w, fa_rel, wrappers[w], 'get' if 'get' in w else 'set', chain[0][0], ref(chain[0][2], chain[0][3]))))
    for lab, tgt in ((('FS_IOC32_GETFLAGS', 'FS_IOC_GETFLAGS'), ('FS_IOC32_SETFLAGS', 'FS_IOC_SETFLAGS')) if has_fileattr else ()):
        mm = re.search(r'(?m)^[ 	]*case %s:' % lab, vio_clean)
        if not mm or not re.search(r'FS_IOC_GETFLAGS\s*:\s*FS_IOC_SETFLAGS', vio_clean):
            raise Fail(2, 'compat routing of %s not found in fs/ioctl.c' % lab)
        if tgt not in {r[0] for r in routed}:
            raise Fail(4, 'compat target %s is not a routed command' % tgt)
        chain = resolve(lab)
        rows.append((lab, 'handled', chain[0][1], 'linux:fs/ioctl.c:%d' % line_of(vio_clean, mm.start()), 'text-only',
                     'compat case in fs/ioctl.c rewrites cmd to %s, then calls do_vfs_ioctl; define %s at %s'
                     % (tgt, lab, ref(chain[0][2], chain[0][3]))))

    # defined / defined-uapi rows
    handled_names = {h[0] for h in handled}
    cmd_names = {n for n, lst in defs.items() if re.match(r'_IO(R|W|WR)?\s*\(', lst[0][1])}
    for name, lst in sorted(defs.items()):
        for grp, body, k, line in lst:
            if grp == 'defined-uapi' and not name.startswith('FS_IOC') and name not in handled_names:
                continue
            is_cmd = is_command_value(body, cmd_names | {n for n in defs if n.startswith(('FS_IOC', 'EXT4_IOC', 'FITRIM'))
                                                         and re.match(r'_IO', defs[n][0][1] or '')})
            note = 'ioctl command number' if is_cmd else 'argument or flag value, not an ioctl command number'
            rows.append((name, grp, body, ref(k, line), 'parsed', note + fb(k)))

    # changes-disk rows: one per distinct command in __ext4_ioctl, plus the fileattr_set hook
    gtext_by_label = {}
    for label, line, fname, gs, ge in handled:
        if fname == main_fn:
            gtext_by_label.setdefault(label, (line, '\n'.join(clean_ioctl_lines[gs - 1:ge])))
    for label, (line, gtxt) in sorted(gtext_by_label.items()):
        ev, ndef = decide(gtxt, label)
        rows.append((label, 'changes-disk', 'yes' if ev else 'no', ref('ioctl', line), 'text-only',
                     'rule P1/P2/P3 depth 1: ' + ('; '.join(ev) if ev else
                                                    'no match in the case group or in %d called function bodies in fs/ext4' % ndef)))
    if has_fileattr:
        s, e, body = func_text['ext4_fileattr_set'][0]
        ev, ndef = decide(body, 'ext4_fileattr_set')
        rows.append(('ext4_fileattr_set', 'changes-disk', 'yes' if ev else 'no', ref('ioctl', s), 'text-only',
                     'rule P1/P2/P3 depth 1: ' + ('; '.join(ev) if ev else 'no match in %d bodies' % ndef)))

    # ---------------------------------------------------------------- self-check (independent, plain text)
    errs = []
    n_case_text = sum(1 for ln in clean_ioctl_lines if re.match(r'\s*case\s+(EXT4_IOC_|FS_IOC_)\w*\s*:', ln))
    n_case_rows = sum(1 for r in rows if r[1] == 'handled' and r[3].startswith('linux:fs/ext4/ioctl.c:') and re.match(r'(EXT4_IOC_|FS_IOC_)', r[0]))
    if n_case_text != n_case_rows:
        errs.append('case EXT4_IOC_|FS_IOC_ lines %d != handled rows %d' % (n_case_text, n_case_rows))
    n_all_text = 0
    for fname in sw_funcs:
        s, e, _ = func_text[fname][0]
        n_all_text += sum(1 for ln in clean_ioctl_lines[s - 1:e] if re.match(r'\s*case\s+\w+\s*:', ln))
    n_all_rows = sum(1 for r in rows if r[1] == 'handled' and r[3].startswith('linux:fs/ext4/ioctl.c:'))
    if n_all_text != n_all_rows:
        errs.append('all case lines in the two switch functions %d != handled rows %d' % (n_all_text, n_all_rows))
    for r in rows:
        if r[1] == 'handled':
            if not any(x[1] in ('defined', 'defined-uapi') and x[0] == r[0] for x in rows):
                errs.append('handled item %s has no defined row' % r[0])
    for k, pat, grp in (('ext4h', r'EXT4_IOC\w*', 'defined'), ('uext4', r'EXT4_IOC\w*', 'defined'),
                        ('fs', r'FS_IOC\w*', 'defined-uapi'), ('fscrypt', r'FS_IOC\w*', 'defined-uapi'),
                        ('fsverity', r'FS_IOC\w*', 'defined-uapi'), ('fsmap', r'FS_IOC\w*', 'defined-uapi')):
        if k not in LINUX_FILES:
            continue
        cl = strip_comments(texts[k])
        cl = re.sub(r'\\\n', ' ', cl)
        n_txt = len(re.findall(r'(?m)^[ \t]*#[ \t]*define[ \t]+%s(?![\w(])' % pat, cl))
        n_rows = sum(1 for r in rows if r[1] == grp and r[3].startswith('linux:%s:' % LINUX_FILES[k]) and re.match(pat, r[0]))
        if n_txt != n_rows:
            errs.append('%s: plain #define count %d != %s rows %d' % (LINUX_FILES[k], n_txt, grp, n_rows))
    # routed commands: second pass, `case X:` followed by `return ioctl_<wrapper>(` in fs/ioctl.c
    n_rt_text = len(re.findall(r'case\s+\w+\s*:\s*return\s+ioctl_(?:getflags|setflags|fsgetxattr|fssetxattr)\s*\(', vio_clean))
    n_rt_rows = sum(1 for r in rows if r[1] == 'handled' and r[3].startswith('linux:fs/ioctl.c:') and r[4] == 'parsed')
    exp_rt = 4 if has_fileattr else 0
    if n_rt_text != n_rt_rows or n_rt_rows != exp_rt:
        errs.append('routed fileattr commands: text %d, rows %d (expected %d)' % (n_rt_text, n_rt_rows, exp_rt))
    n_c32 = sum(1 for r in rows if r[1] == 'handled' and r[0].startswith('FS_IOC32_'))
    exp_c32 = 2 if has_fileattr else 0
    if n_c32 != exp_c32:
        errs.append('FS_IOC32_ compat rows %d != %d' % (n_c32, exp_c32))
    nd = {r[0] for r in rows if r[1] == 'changes-disk'}
    nh = {h[0] for h in handled if h[2] == main_fn} | ({'ext4_fileattr_set'} if has_fileattr else set())
    if nd != nh:
        errs.append('changes-disk items differ from __ext4_ioctl labels: %s' % sorted(nd ^ nh))
    if errs:
        for m in errs:
            print('SELF-CHECK FAIL: ' + m, file=sys.stderr)
        raise Fail(4, 'self-check failed (%d)' % len(errs))

    rows.extend(absent)
    n_out, dups = write_recipe_tsv(a.out, [tuple(re.sub(r'[\t\r\n]+', ' ', str(x)) for x in r) for r in rows])
    report_dups(dups)
    by = {}
    for r in rows:
        by[(r[1], r[4])] = by.get((r[1], r[4]), 0) + 1
    print('SELF-CHECK PASS: case lines %d (EXT4_IOC_/FS_IOC_) = handled rows %d; all case lines %d = handled rows %d'
          % (n_case_text, n_case_rows, n_all_text, n_all_rows))
    for (g, h), n in sorted(by.items()):
        print('rows %-18s %-10s %d' % (g, h, n))
    print('rows total %d (after merging %d duplicate keys: %d)' % (len(rows), len(dups), n_out))


if __name__ == '__main__':
    mp.freeze_support()
    try:
        main()
    except Fail as e:
        print('ERROR: %s' % e, file=sys.stderr)
        sys.exit(e.code)
