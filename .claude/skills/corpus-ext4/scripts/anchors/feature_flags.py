#!/usr/bin/env python3
"""Extract the ext4 feature flag anchor list (corpus-discover step 2).

Run:   python -I .claude/skills/corpus-ext4/scripts/anchors/feature_flags.py --out feature-flags.tsv [--src-root DIR] [--linux-tag TAG]
                                                            [--e2fsprogs-tag TAG] [--at-tag TAG | NAME=TAG,NAME=TAG]
       --at-tag reruns at another release (a bare TAG applies to each source that has it; NAME is linux or e2fsprogs);
       refs then carry @TAG. The one input declared in REQUIRED_FROM (the journal feature name table) gives a
       "not present at <tag>" row before its tag; every other missing input exits non-zero.
Output: item group value key ref how notes (key = item|group|value, unique). Groups of e2fsprogs rows start with "e2fsprogs:".
Needs: Python 3 with the `clang` package (libclang bindings); git on PATH only for tags that are not
       checked out under <src-root>/<name>/<tag> (then `git show <tag>:<path>` from any checkout of that source).
       --src-root defaults to $CORPUS_SRC, else ~/.cache/corpus-src.

Sources read (one file each, narrowed by path before parsing):
  linux      fs/ext4/ext4.h            EXT4_FEATURE_{COMPAT,RO_COMPAT,INCOMPAT}_*  and the *_FEATURE_*_SUPP masks
  e2fsprogs  lib/ext2fs/ext2_fs.h      EXT[234]_FEATURE_*_*                        and the *_FEATURE_*_SUPP masks
  e2fsprogs  lib/e2p/feature.c         feature_list[] and jrnl_feature_list[] name tables
  e2fsprogs  lib/ext2fs/ext2fs.h       EXT2_LIB_FEATURE_*_SUPP library masks
  e2fsprogs  lib/ext2fs/kernel-jbd.h   JBD2_FEATURE_* (self-check only)

Rows: group compat | ro_compat | incompat (flag bits), e2p-name (user-visible name -> flag), supp-mask (mask -> flags),
e2p-jrnl-name (journal feature name -> JBD2 flag), lib-supp-mask (EXT2_LIB_FEATURE_*_SUPP -> flags).
`how` is `parsed` for rows read from libclang's macro records / token stream. The self-check counts the same
items a second way (plain regex over the source text) and the script exits non-zero on any mismatch, a missing
file, a parse failure (anything but a not-found #include, which cannot be resolved without the full tree) or
a timeout (60 s per file, 600 s in total).
"""
import argparse, multiprocessing, os, re, subprocess, sys, time

PER_FILE_S, TOTAL_S = 60, 600
# input -> release from which it exists (checked with git against the tags of e2fsprogs); before it one "not present" row
REQUIRED_FROM = {("e2fsprogs", "lib/e2p/feature.c", "jrnl_feature_list"): "v1.41.1"}
FLAG_RE = re.compile(r'^(EXT[234])_FEATURE_(RO_COMPAT|COMPAT|INCOMPAT)_([A-Z0-9_]+)$')
LIBSUPP_RE = re.compile(r'^EXT2_LIB_FEATURE_(RO_COMPAT|COMPAT|INCOMPAT)_SUPP$')
CLASS_GROUP = {'COMPAT': 'compat', 'RO_COMPAT': 'ro_compat', 'INCOMPAT': 'incompat'}


class Fail(Exception):
    pass


class Missing(Fail):
    """A file that is not in the tree at the tag."""


def fail(msg):
    print('feature_flags.py: ERROR: ' + msg, file=sys.stderr)
    sys.exit(1)


# ---- source access -------------------------------------------------------------------------------------------
def read_source(root, name, tag, path):
    """Return (text, label_path). Tree at <root>/<name>/<tag> if present, else git show from any checkout."""
    base = os.path.join(root, name)
    tree = os.path.join(base, tag)
    p = os.path.join(tree, path)
    if os.path.isfile(p):
        with open(p, 'rb') as f:
            return f.read().decode('utf-8', 'replace'), p
    if os.path.isdir(tree) and not os.path.exists(os.path.join(tree, '.git')):
        raise Missing('missing expected file %s:%s (tree %s)' % (name, path, tree))
    # no tree, or a tree with nothing (or not this file) checked out: git at the tag
    g = find_checkout(root, name, tag)
    if g:
        r = subprocess.run(['git', '-C', g, 'show', '%s:%s' % (tag, path)], capture_output=True)
        if r.returncode != 0:
            err = r.stderr.decode('utf-8', 'replace').strip()
            gone = 'does not exist in' in err or 'exists on disk, but not in' in err
            raise (Missing if gone else Fail)('git show %s:%s failed in %s: %s' % (tag, path, g, err))
        return r.stdout.decode('utf-8', 'replace'), os.path.join(g, '<%s>' % tag, path)
    raise Fail('no source tree, and no git checkout of %s under %s has tag %s' % (name, root, tag))


# ---- libclang worker (runs in a subprocess so it can be timed out) --------------------------------------------
def parse_worker(label, text, want_vars):
    import clang.cindex as ci
    from clang.cindex import TranslationUnit as T, CursorKind as K
    idx = ci.Index.create()
    tu = idx.parse(label, args=['-x', 'c', '-nostdinc', '-w', '-ferror-limit=0'], unsaved_files=[(label, text)],
                   options=T.PARSE_DETAILED_PROCESSING_RECORD | T.PARSE_SKIP_FUNCTION_BODIES)
    bad = [d.spelling for d in tu.diagnostics if d.severity >= 3 and 'file not found' not in d.spelling]
    if bad:
        return {'error': 'parse diagnostics: ' + '; '.join(bad[:3])}
    norm = lambda s: os.path.normcase(os.path.abspath(s))
    out = {'macros': [], 'vars': {}}
    for c in tu.cursor.get_children():
        if c.location.file is None or norm(c.location.file.name) != norm(label):
            continue
        if c.kind == K.MACRO_DEFINITION and 'FEATURE' in c.spelling:
            toks = [t.spelling for t in c.get_tokens()]
            out['macros'].append((c.spelling, toks, c.location.line))
    if want_vars:
        # The declaration's own extent stops before the initialiser when an unresolved #include leaves its
        # element type incomplete, so read the token stream of the file and cut `<var> [ ] = { ... }` out of it.
        toks = [(t.spelling, t.location.line) for t in tu.get_tokens(extent=tu.cursor.extent)
                if t.location.file is not None and norm(t.location.file.name) == norm(label)]
        names = [t[0] for t in toks]
        for i in range(len(names) - 3):
            if names[i] in want_vars and names[i + 1:i + 4] == ['[', ']', '=']:
                want_var = names[i]
                depth, j = 0, i + 3
                while True:
                    j += 1
                    if j >= len(toks):
                        return {'error': 'unterminated initialiser of ' + want_var}
                    if names[j] == '{':
                        depth += 1
                    elif names[j] == '}':
                        depth -= 1
                        if depth == 0:
                            break
                out['vars'][want_var] = toks[i + 3:j + 1]
    return out


def run_parse(pool, label, text, want_vars, deadline):
    t0 = time.time()
    left = deadline - t0
    if left <= 0:
        raise Fail('total time limit of %d s exceeded' % TOTAL_S)
    r = pool.apply_async(parse_worker, (label, text, want_vars))
    try:
        res = r.get(timeout=min(PER_FILE_S, left))
    except multiprocessing.TimeoutError:
        raise Fail('parse of %s exceeded the time limit' % label)
    if 'error' in res:
        raise Fail('%s: %s' % (label, res['error']))
    return res


# ---- extraction ----------------------------------------------------------------------------------------------
def line_comment(text_lines, line):
    m = re.search(r'/\*\s*(.*?)\s*\*/', text_lines[line - 1])
    return m.group(1) if m else ''


def flags_and_masks(src, macros, text, path, group_of_flags=True):
    lines = text.split('\n')
    flags, masks = [], []
    for name, toks, line in macros:
        body = toks[1:]
        lm = LIBSUPP_RE.match(name)
        if lm:
            ids = [t for t in body if FLAG_RE.match(t) or t.startswith('EXT4_LIB_')]
            if not ids:
                raise Fail('mask %s has no flags in %s' % (name, ' '.join(body)))
            masks.append((name, 'lib-supp-mask', '|'.join(ids), '%s:%s:%d' % (src, path, line), 'parsed',
                          'class ' + CLASS_GROUP[lm.group(1)]))
            continue
        m = FLAG_RE.match(name)
        if m and m.group(3) not in ('SUPP',) and not m.group(3).endswith('FUNCS'):
            if len(body) == 1 and re.match(r'^0[xX][0-9A-Fa-f]+$', body[0]):
                flags.append((name, CLASS_GROUP[m.group(2)], body[0], '%s:%s:%d' % (src, path, line), 'parsed',
                              line_comment(lines, line)))
        elif m and m.group(3) == 'SUPP':
            ids = [t for t in body if FLAG_RE.match(t)]
            if not ids and body != ['0']:
                raise Fail('mask %s has no flags in %s' % (name, ' '.join(body)))
            masks.append((name, 'supp-mask', '|'.join(ids) if ids else '0', '%s:%s:%d' % (src, path, line), 'parsed',
                          'class ' + CLASS_GROUP[m.group(2)]))
    return flags, masks


def e2p_rows(var_tokens, src, path, group):
    toks = var_tokens
    # initialiser: first '{' after '=' opens the table; each entry is { class, mask, "name" }
    try:
        start = [i for i, (s, _) in enumerate(toks) if s == '='][0] + 1
    except IndexError:
        raise Fail('feature_list has no initialiser')
    rows, i = [], start + 1
    while i < len(toks):
        if toks[i][0] == '{':
            j = i + 1
            ent, cur = [], []
            while toks[j][0] != '}':
                if toks[j][0] == ',':
                    ent.append(cur); cur = []
                else:
                    cur.append(toks[j])
                j += 1
            if cur:
                ent.append(cur)
            if len(ent) != 3:
                raise Fail('feature_list entry near line %d has %d fields' % (toks[i][1], len(ent)))
            cls, mask, nm = ent
            if len(mask) == 1 and mask[0][0] == '0' and len(nm) == 1 and nm[0][0] == '0':
                break  # sentinel { 0, 0, 0 }
            if len(nm) != 1 or not nm[0][0].startswith('"'):
                raise Fail('feature_list name not a string near line %d' % nm[0][1])
            rows.append((nm[0][0].strip('"'), group, mask[0][0], '%s:%s:%d' % (src, path, nm[0][1]), 'parsed',
                         'class ' + cls[0][0]))
            i = j
        i += 1
    return rows


# ---------------------------------------------------------------- tags, list file (same block in the six on-disk anchor extractors)
PINNED = {"linux": "v7.3", "e2fsprogs": "v1.47.4"}
LIST_HEADER = ["item", "group", "value", "key", "ref", "how", "notes"]


def tag_key(tag):
    """Sort key of a release tag (v2.6.28, v5.2, v1.47.4): its first four numbers."""
    n = [int(x) for x in re.findall(r"\d+", tag)]
    return tuple((n + [0, 0, 0, 0])[:4])


def find_checkout(root, name, tag):
    """A git checkout of source `name` that has `tag`: the directory of the tag first, then the others (a tag directory
    may be an empty repository); None when no checkout has it."""
    base = os.path.join(root, name)
    cands = [os.path.join(base, tag)] + [os.path.join(base, d) for d in (sorted(os.listdir(base)) if os.path.isdir(base) else [])]
    for g in cands:
        if os.path.exists(os.path.join(g, ".git")) and subprocess.run(
                ["git", "-C", g, "rev-parse", "-q", "--verify", tag + "^{commit}"], capture_output=True).returncode == 0:
            return g
    return None


def tag_exists(root, name, tag):
    return os.path.isdir(os.path.join(root, name, tag)) or find_checkout(root, name, tag) is not None


def tags_from_args(a):
    """Resolve --at-tag (TAG, or NAME=TAG[,NAME=TAG] with NAME linux or e2fsprogs) over --linux-tag/--e2fsprogs-tag.
    A bare TAG applies to every source that has that tag; the other source keeps its own tag. Returns {name: tag}."""
    tags = {"linux": a.linux_tag, "e2fsprogs": a.e2fsprogs_tag}
    for part in (a.at_tag or "").split(","):
        if not part.strip():
            continue
        name, _, tag = part.strip().rpartition("=")
        names = [name] if name else [n for n in PINNED if tag_exists(a.src_root, n, tag)]
        if not names or any(n not in PINNED for n in names) or not all(tag_exists(a.src_root, n, tag) for n in names):
            raise Fail("--at-tag %s: no such source or tag under %s" % (part, a.src_root))
        for n in names:
            tags[n] = tag
    return tags


def absent_row(tag, source, path, group, required_from):
    """The one row for an input that the extractor declares as required only from `required_from` and that is not at `tag`."""
    item, value = "not present at " + tag, "%s:%s" % (source, path)
    # the ref has no file to point at: it is the row's own key with spaces made "_", which the citation check accepts as an anchor key
    return (item, group, value, re.sub(r"\s+", "_", "%s|%s|%s" % (item, group, value)), "absent",
            "input declared as required from %s; not read at %s" % (required_from, tag))


def must_be_absent_ok(tag, required_from, what):
    """True when `what` may be absent at `tag` (before its declared tag); raises Fail when it was required there."""
    if tag_key(tag) < tag_key(required_from):
        return True
    raise Fail("%s is required from %s and is missing at %s" % (what, required_from, tag))


def write_list(path, rows, tags):
    """Write the list: header item group value key ref how notes. `rows` are (item, group, value, ref, how, notes).
    A ref into a source at a tag other than the pinned one gets @tag. Rows with one key from one source are merged (the first
    ref stays, the others go to notes); one key from two sources is a failure (the extractor must give them different groups).
    The file is read back and checked (header, 7 cells, key = item|group|value, keys unique). Returns the row count."""
    def clean(s):
        return re.sub(r"[\t\r\n]+", " ", str(s))
    out, by_key = [], {}
    for item, group, value, ref, how, notes in rows:
        item, group, value, ref, how, notes = (clean(x) for x in (item, group, value, ref, how, notes))
        m = re.match(r"^(linux|e2fsprogs):", ref)
        if m and "@" not in ref and tags[m.group(1)] != PINNED[m.group(1)]:
            ref += "@" + tags[m.group(1)]
        key = "%s|%s|%s" % (item, group, value)
        if key in by_key:
            first = by_key[key]
            if first[4].split(":")[0] != ref.split(":")[0]:
                raise Fail("duplicate key %r from two sources (%s, %s)" % (key, first[4], ref))
            first[6] = (first[6] + "; " if first[6] else "") + "also " + ref
            continue
        by_key[key] = [item, group, value, key, ref, how, notes]
        out.append(by_key[key])
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(LIST_HEADER) + "\n")
        for r in out:
            f.write("\t".join(r) + "\n")
    with open(path, encoding="utf-8", newline="") as f:
        lines = f.read().split("\n")
    seen = set()
    if lines[0].split("\t") != LIST_HEADER or lines[-1] != "" or len(lines) - 2 != len(out):
        raise Fail("%s: read-back differs from what was written" % path)
    for n, line in enumerate(lines[1:-1], 2):
        c = line.split("\t")
        if len(c) != 7 or c[3] != "|".join(c[:3]) or c[3] in seen:
            raise Fail("%s:%d: bad row or duplicate key after write: %r" % (path, n, line))
        seen.add(c[3])
    return len(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.join(os.path.expanduser('~'), '.cache', 'corpus-src'))
    ap.add_argument('--linux-tag', default=PINNED['linux'])
    ap.add_argument('--e2fsprogs-tag', default=PINNED['e2fsprogs'])
    ap.add_argument('--at-tag', help='TAG, or NAME=TAG[,NAME=TAG] (NAME linux or e2fsprogs): run at that release')
    ap.add_argument('--out', default='.corpus-work/ext4/lists/on-disk/feature-flags.tsv')
    a = ap.parse_args()
    deadline = time.time() + TOTAL_S
    try:
        tags = tags_from_args(a)
        a.linux_tag, a.e2fsprogs_tag = tags['linux'], tags['e2fsprogs']
        files = [('linux', a.linux_tag, 'fs/ext4/ext4.h', None),
                 ('e2fsprogs', a.e2fsprogs_tag, 'lib/ext2fs/ext2_fs.h', None),
                 ('e2fsprogs', a.e2fsprogs_tag, 'lib/ext2fs/ext2fs.h', None),
                 ('e2fsprogs', a.e2fsprogs_tag, 'lib/e2p/feature.c', ['feature_list', 'jrnl_feature_list'])]
        rows, texts, e2p, jrnl, flagsets, libm, absent = [], {}, [], [], {}, [], []
        with multiprocessing.Pool(1) as pool:
            for src, tag, path, var in files:
                text, label = read_source(a.src_root, src, tag, path)
                texts[(src, path)] = text
                res = run_parse(pool, label, text, var, deadline)
                if var:
                    for v in var:
                        if v not in res['vars']:
                            if v == 'jrnl_feature_list':
                                # declared in REQUIRED_FROM: e2fsprogs before the journal feature name table has no such table
                                must_be_absent_ok(tag, REQUIRED_FROM[(src, path, v)], '%s:%s table %s' % (src, path, v))
                                absent.append(absent_row(tag, src, path + '#' + v, 'e2fsprogs:e2p-jrnl-name', REQUIRED_FROM[(src, path, v)]))
                                continue
                            raise Fail('table %s not found in %s' % (v, path))
                    e2p = e2p_rows(res['vars']['feature_list'], src, path, 'e2p-name')
                    if 'jrnl_feature_list' in res['vars']:
                        jrnl = e2p_rows(res['vars']['jrnl_feature_list'], src, path, 'e2p-jrnl-name')
                else:
                    f, m = flags_and_masks(src, res['macros'], text, path)
                    if path.endswith('ext2fs.h'):
                        if f or len(m) != 3:
                            raise Fail('%s: expected 3 lib masks and no flag bits, got %d and %d' % (path, len(m), len(f)))
                        libm = m
                    else:
                        flagsets[src] = (f, m)
                    rows += f + m
        jb, _ = read_source(a.src_root, 'e2fsprogs', a.e2fsprogs_tag, 'lib/ext2fs/kernel-jbd.h')
        texts[('e2fsprogs', 'lib/ext2fs/kernel-jbd.h')] = jb
        rows += e2p + jrnl
        self_check(rows, flagsets, texts, e2p, jrnl, libm)
    except Fail as e:
        fail(str(e))
    # e2fsprogs rows live in their own groups, so that a name that both sources define is two rows with two keys
    rows = [(r[0], 'e2fsprogs:' + r[1] if r[3].startswith('e2fsprogs:') else r[1]) + tuple(r[2:]) for r in rows]
    rows.sort(key=lambda r: (r[1], r[0], r[3].split(':')[0]))
    try:
        n = write_list(a.out, rows + absent, tags)
    except Fail as e:
        fail(str(e))
    c = {}
    for r in rows:
        c[r[1]] = c.get(r[1], 0) + 1
    print('wrote %d rows to %s (%d merged as same-key duplicates): %s' % (n, a.out, len(rows) + len(absent) - n,
                                                                         ', '.join('%s=%d' % kv for kv in sorted(c.items()))))
    print('self-check: ok')


def self_check(rows, flagsets, texts, e2p, jrnl, libm):
    """Second way: plain regex counts over the source text."""
    flag_re = re.compile(r'^[ \t]*#[ \t]*define[ \t]+(EXT[234]_FEATURE_(?:RO_COMPAT|COMPAT|INCOMPAT)_(?!SUPP\b)[A-Z0-9_]+)[ \t]+0[xX][0-9A-Fa-f]+', re.M)
    supp_re = re.compile(r'^[ \t]*#[ \t]*define[ \t]+(EXT[234]_FEATURE_(?:RO_COMPAT|COMPAT|INCOMPAT)_SUPP)\b', re.M)
    for (src, path), text in texts.items():
        if path.endswith('.c') or path.endswith('/ext2fs.h') or path.endswith('kernel-jbd.h'):
            continue
        want_f = sorted(flag_re.findall(text))
        want_m = sorted(supp_re.findall(text))
        got_f = sorted(r[0] for r in flagsets[src][0])
        got_m = sorted(r[0] for r in flagsets[src][1])
        if want_f != got_f:
            raise Fail('self-check: %s flag rows differ from text count (text %d, rows %d): %s' % (
                src, len(want_f), len(got_f), sorted(set(want_f) ^ set(got_f))[:6]))
        if want_m != got_m:
            raise Fail('self-check: %s supp-mask rows differ from text count (text %d, rows %d)' % (src, len(want_m), len(got_m)))
        if not want_f:
            raise Fail('self-check: no flags counted in %s' % path)
    # e2p table: every row's flag exists among the e2fsprogs flag rows; names counted by text
    e2_flags = {r[0] for r in flagsets['e2fsprogs'][0]}
    for r in e2p:
        if r[2] not in e2_flags:
            raise Fail('self-check: e2p-name %s maps to %s which is not an e2fsprogs flag row' % (r[0], r[2]))
    ft = texts[('e2fsprogs', 'lib/e2p/feature.c')]
    m = re.search(r'feature_list\[\]\s*=\s*\{(.*?)\n\};', ft, re.S)
    if not m:
        raise Fail('self-check: feature_list not found by text')
    names = re.findall(r'"([^"]+)"\s*\}', m.group(1))
    if sorted(names) != sorted(r[0] for r in e2p):
        raise Fail('self-check: e2p-name rows differ from text count (text %d, rows %d)' % (len(names), len(e2p)))

    # journal table: names by text, flags must be #defined in kernel-jbd.h
    m = re.search(r'jrnl_feature_list\[\]\s*=\s*\{(.*?)\n\};', ft, re.S)
    if not m and jrnl:
        raise Fail('self-check: jrnl_feature_list not found by text')
    jn = re.findall(r'"([^"]+)"\s*\}', m.group(1)) if m else []
    if sorted(jn) != sorted(r[0] for r in jrnl) or (m and not jn):
        raise Fail('self-check: e2p-jrnl-name rows differ from text count (text %d, rows %d)' % (len(jn), len(jrnl)))
    jdef = set(re.findall(r'^[ 	]*#[ 	]*define[ 	]+((?:JBD2|JFS)_FEATURE_[A-Z0-9_]+)[ 	]+0[xX]', texts[('e2fsprogs', 'lib/ext2fs/kernel-jbd.h')], re.M))
    for r in jrnl:
        if r[2] not in jdef:
            raise Fail('self-check: e2p-jrnl-name %s maps to %s which kernel-jbd.h does not define' % (r[0], r[2]))
    # library masks: text count of the defines, and every flag they name is an e2fsprogs flag row (or EXT4_LIB_*)
    lt = texts[('e2fsprogs', 'lib/ext2fs/ext2fs.h')]
    # a mask defined in more than one #if branch is one name: the active definition is the row
    want = sorted(set(re.findall(r'^[ 	]*#[ 	]*define[ 	]+(EXT2_LIB_FEATURE_(?:RO_COMPAT|COMPAT|INCOMPAT)_SUPP)\b', lt, re.M)))
    if want != sorted(r[0] for r in libm):
        raise Fail('self-check: lib-supp-mask rows differ from text count (text %d, rows %d)' % (len(want), len(libm)))
    for r in libm:
        for t in r[2].split('|'):
            if t not in e2_flags and not t.startswith('EXT4_LIB_'):
                raise Fail('self-check: lib mask %s names %s which is not an e2fsprogs flag row' % (r[0], t))


if __name__ == '__main__':
    multiprocessing.freeze_support()
    main()
