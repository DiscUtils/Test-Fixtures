#!/usr/bin/env python3
"""FAT anchor list: tool options (corpus-discover step 2, recipe hints).

Writes .corpus-work/fat/lists/recipe/tool-options.tsv (header item group value key ref how notes):
  item   the program: mkfs.fat fsck.fat fatlabel (dosfstools), every mtools command that writes (mformat mlabel mattrib
         mcopy mmd mdel mdeltree mrd mmove mren mbadblocks mdoctorfat mpartition mzip mcat, aliases of the same source
         file get their own rows), `format` (FreeDOS), `mtools` (configuration variables and environment variables)
  group  the option as typed (-F, --codepage, /Q); `mtoolsrc` for mtools configuration keys; `env` for environment variables
  value  empty, or one fixed value per row where the code/man page enumerates them (mkfs.fat -F 12 / 16 / 32 ...)
  notes  `arg=none|required|optional;` then the option's meaning from the man page / texinfo / code comment
  how    getopt | getopt_long | table (config.c arrays) | define (getenv) | case (FreeDOS)
Sources: dosfstools src/*.c getopt strings + long_options tables, manpages/*.8.in; mtools *.c getopt strings, config.c tables,
getenv() calls, mtools.texi; FreeDOS format main.c getopt string, case labels, /F and /Z tables.

Run (any shell, Python 3.8+, no packages; git on PATH only for tags that are not checked out):
  python -I tool_options.py --src-root ~/.cache/corpus-src --out .corpus-work/fat/lists/recipe/tool-options.tsv
        [--at-tag dosfstools=v2.11,mtools=4.0.50,format=v0.92a]
--src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src; the tree of NAME is <src-root>/NAME/<tag>; a file missing there is
read with `git show <tag>:<path>` from the tree's .git (or any checkout under <src-root>/NAME). Pinned tags: dosfstools v4.2,
mtools 4.0.50, format v0.92a. REQUIRED_FROM gives per input the first tag that has it; before it a missing input is one
`not-present` row (how=absent), from it on an error (exit 2).
Self-check: per program the number of distinct (item, group) rows is compared with the option count parsed a second way
(getopt string characters + long_options entries); the man page / texinfo option set is compared with the getopt set and every
difference is printed on stderr as `MAN-DIFF` (reported, not an error).
Exit codes: 0 ok; 1 usage; 2 missing input; 4 self-check mismatch. Nothing is written to --out on non-zero exit.
"""
import argparse
import os
import re
import subprocess
import sys

PINNED = {'dosfstools': 'v4.2', 'mtools': '4.0.50', 'format': 'v0.92a'}
HEADER = ['item', 'group', 'value', 'key', 'ref', 'how', 'notes']

# input -> first tag that has it (dosfstools: fatlabel arrived in 3.0.28; src/ layout in 3.0.0; others always)
REQUIRED_FROM = {'dosfstools:fatlabel': 'v3.0.28', 'dosfstools:mkfs': 'v2.11', 'dosfstools:fsck': 'v2.11'}

DOSFS = [  # (item at the pinned layout, required key, [(program name, source path, man path)] tried in order)
    ('mkfs.fat', 'dosfstools:mkfs', [('mkfs.fat', 'src/mkfs.fat.c', 'manpages/mkfs.fat.8.in'),
                                     ('mkfs.fat', 'src/mkdosfs.c', 'manpages/mkdosfs.8.in'),
                                     ('mkdosfs', 'mkdosfs/mkdosfs.c', 'mkdosfs/mkdosfs.8')]),
    ('fsck.fat', 'dosfstools:fsck', [('fsck.fat', 'src/fsck.fat.c', 'manpages/fsck.fat.8.in'),
                                     ('dosfsck', 'src/dosfsck.c', 'manpages/dosfsck.8.in'),
                                     ('dosfsck', 'dosfsck/dosfsck.c', 'dosfsck/dosfsck.8')]),
    ('fatlabel', 'dosfstools:fatlabel', [('fatlabel', 'src/fatlabel.c', 'manpages/fatlabel.8.in')]),
]
# fixed values where the code enumerates them: (program, option) -> (values, evidence regex that must be in the source file)
DOSFS_VALUES = {
    ('mkfs.fat', '-F'): (['12', '16', '32'], r'conversion != 12 && conversion != 16 && conversion != 32'),
    ('mkfs.fat', '--mbr'): (['y', 'yes', 'n', 'no', 'a', 'auto'], r'OPT_MBR'),
    ('mkfs.fat', '--variant'): (['standard', 'atari'], r'OPT_VARIANT'),
    ('fsck.fat', '--variant'): (['standard', 'atari'], r'OPT_VARIANT'),
}
# mtools commands that write: (command, source file, texinfo section, the command whose getopt it shares)
MT_WRITERS = [('mattrib', 'mattrib.c', 'Mattrib'), ('mbadblocks', 'mbadblocks.c', 'Mbadblocks'), ('mcat', 'mcat.c', 'Mcat'),
              ('mcopy', 'mcopy.c', 'Mcopy'), ('mdel', 'mdel.c', 'Mdel'), ('mdeltree', 'mdel.c', 'Mdeltree'),
              ('mrd', 'mdel.c', 'Mrd'), ('mdoctorfat', 'mdoctorfat.c', 'Mdoctorfat'), ('mformat', 'mformat.c', 'Mformat'),
              ('mlabel', 'mlabel.c', 'Mlabel'), ('mmd', 'mmd.c', 'Mmd'), ('mmove', 'mmove.c', 'Mmove'),
              ('mren', 'mmove.c', 'Mren'), ('mpartition', 'mpartition.c', 'Mpartition'), ('mzip', 'mzip.c', 'Mzip')]
MT_ALIAS_OF = {'mdeltree': 'mdel', 'mrd': 'mdel', 'mren': 'mmove'}
MT_ALL_C = ['mattrib', 'mbadblocks', 'mcat', 'mcopy', 'mdel', 'mdoctorfat', 'mformat', 'mlabel', 'mmd', 'mmove', 'mpartition',
            'mzip', 'config', 'misc', 'floppyd', 'xdf_io']


def vkey(tag):
    return tuple(int(n) for n in re.findall(r'\d+', tag))


class Src:
    def __init__(self, root, tags):
        self.root, self.tags = root, tags

    def read(self, name, path):
        """text of <name>/<tag>/<path>, or None if the file does not exist at that tag"""
        tag = self.tags[name]
        d = os.path.join(self.root, name, tag)
        f = os.path.join(d, path)
        if os.path.isfile(f):
            with open(f, encoding='utf-8', errors='replace', newline='') as fh:
                return fh.read().replace('\r\n', '\n')
        cands = [d] if os.path.isdir(os.path.join(d, '.git')) else []
        base = os.path.join(self.root, name)
        if os.path.isdir(base):
            cands += [os.path.join(base, x) for x in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, x, '.git'))]
        for g in cands:
            r = subprocess.run(['git', '-C', g, 'show', '%s:%s' % (tag, path)], capture_output=True)
            if r.returncode == 0:
                return r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
        if not os.path.isdir(d) and not cands:
            die(2, 'no tree for %s at %s under %s' % (name, tag, self.root))
        return None


def die(code, msg):
    sys.stderr.write('ERROR: %s\n' % msg)
    sys.exit(code)


def lineno(text, pos):
    return text.count('\n', 0, pos) + 1


class Rows:
    def __init__(self):
        self.rows, self.idx = [], {}

    def add(self, item, group, value, ref, how, notes):
        clean = lambda s: re.sub(r'[\t\r\n]+', ' ', s).strip()
        item, group, value, notes = clean(item), clean(group), clean(value), clean(notes)
        key = '%s|%s|%s' % (item, group, value)
        if key in self.idx:
            r = self.rows[self.idx[key]]
            r[6] += ' [also %s]' % ref
            sys.stderr.write('DUPLICATE KEY merged: %s\n' % key)
            return
        self.idx[key] = len(self.rows)
        self.rows.append([item, group, value, key, ref, how, notes])


def parse_optstring(s):
    """-> list of (char, arg) arg in none/required/optional"""
    s = s.lstrip('+-:')
    out, i = [], 0
    while i < len(s):
        c = s[i]
        i += 1
        arg = 'none'
        if i < len(s) and s[i] == ':':
            arg, i = 'required', i + 1
            if i < len(s) and s[i] == ':':
                arg, i = 'optional', i + 1
        out.append((c, arg))
    return out


GETOPT_RE = re.compile(r'getopt(_long)?\s*\(\s*argc\s*,\s*argv\s*,\s*((?:"(?:[^"\\]|\\.)*"\s*)+)')
ARGV_RE = re.compile(r'strcmp\s*\(\s*argv\[\d+\]\s*,\s*"(--?[A-Za-z][\w-]*)"\s*\)')
LONG_RE = re.compile(r'\{\s*"([A-Za-z][\w-]*)"\s*,\s*(no_argument|required_argument|optional_argument)\s*,')


def getopt_of(text):
    m = GETOPT_RE.search(text)
    if not m:
        return None
    lits = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(2))
    return lineno(text, m.start()), m.group(1) is not None, ''.join(lits)


def long_opts(text):
    return [(m.group(1), m.group(2).split('_')[0].replace('no', 'none'), lineno(text, m.start())) for m in LONG_RE.finditer(text)]


def roff_clean(s):
    s = s.replace('\\-', '-').replace('\\(bu', '*').replace('\\&', '').replace('\\e', '\\')
    s = re.sub(r'\\f[BIRP]', '', s)
    s = re.sub(r'\\\(..', '', s)
    return re.sub(r'\s+', ' ', s).strip()


def man_options(text):
    """-> {option: description} from .IP/.TP headers whose text begins with \\fB-x"""
    lines = text.split('\n')
    out, i = {}, 0
    while i < len(lines):
        ln = lines[i]
        hdr = None
        if ln.startswith('.IP '):
            hdr = ln[4:]
        elif ln.startswith('.TP'):
            hdr = lines[i + 1] if i + 1 < len(lines) else ''
        if hdr is not None:
            h = hdr.replace('\\-', '-')
            opts = re.findall(r'\\fB(--?[A-Za-z0-9][A-Za-z0-9-]*)', h)
            j = i + 1
            body = []
            while j < len(lines) and not re.match(r'\.(IP|TP|SH|SS)\b', lines[j]):
                if not lines[j].startswith('.\\"'):
                    body.append(lines[j])
                j += 1
            if opts and h.lstrip('"').startswith('\\fB-'):
                d = roff_clean(' '.join(b for b in body if not b.startswith('.')))
                for o in opts:
                    out.setdefault(o, d[:240])
            i = j
            continue
        i += 1
    return out


def texi_clean(s):
    s = re.sub(r'@(?:code|var|samp|file|emph|strong|option|dfn|command|env|kbd)\{([^{}]*)\}', r'\1', s)
    s = re.sub(r'@(?:cindex|findex|vindex|pindex|opindex)\b[^\n]*', '', s)
    s = re.sub(r'@\w+\{([^{}]*)\}', r'\1', s)
    s = s.replace('@@', '@').replace('@{', '{').replace('@}', '}')
    return re.sub(r'\s+', ' ', s).strip()


def texi_section(text, name):
    m = re.search(r'^@section\s+%s\s*$' % re.escape(name), text, re.M | re.I)
    if not m:
        return None
    n = re.search(r'^@node\b', text[m.end():], re.M)
    return text[m.end():m.end() + n.start()] if n else text[m.end():]


def texi_items(sec, max_depth=1):
    """-> list of (name, desc, depth) for @item/@itemx inside @table blocks (depth counted from 1)"""
    out, depth, cur = [], 0, None
    for ln in sec.split('\n'):
        if re.match(r'@table\b', ln):
            depth += 1
            continue
        if re.match(r'@end table\b', ln):
            depth -= 1
            cur = None
            continue
        m = re.match(r'@item(x?)\s+(\S+)(.*)$', ln)
        if m and depth >= 1:
            if m.group(1) and cur is not None and cur[2] == depth:
                out.append([m.group(2), '', depth])
                cur = out[-1]
                out[-1][1] = ''
                continue
            out.append([m.group(2), m.group(3), depth])
            cur = out[-1]
            continue
        if cur is not None and depth == cur[2] and ln.strip():
            cur[1] += ' ' + ln
    return [(n, texi_clean(d), dp) for n, d, dp in out if dp <= max_depth]


def run(args):
    root = args.src_root
    tags = dict(PINNED)
    if args.at_tag:
        for kv in args.at_tag.split(','):
            if '=' not in kv or kv.split('=')[0] not in PINNED:
                die(1, '--at-tag wants NAME=TAG with NAME in %s' % sorted(PINNED))
            tags[kv.split('=')[0]] = kv.split('=')[1]
    S = Src(root, tags)
    R = Rows()
    expect = {}    # program -> expected distinct option count (second way)
    mandiff = []

    # ---- dosfstools ----
    dt = tags['dosfstools']
    for item, req, cands in DOSFS:
        text = None
        for prog, p, man in cands:
            text = S.read('dosfstools', p)
            if text is not None:
                break
        if text is None:
            if vkey(dt) < vkey(REQUIRED_FROM[req]):
                R.add(item, '', '', '', 'absent', 'not present at %s (required from %s)' % (dt, REQUIRED_FROM[req]))
                continue
            die(2, 'dosfstools %s: no source file among %s at %s' % (item, [c[1] for c in cands], dt))
        mtext = S.read('dosfstools', man) or ''
        mans = man_options(mtext) if mtext else {}
        g = getopt_of(text)
        ref = lambda ln: 'dosfstools:%s:%d' % (p, ln)
        names = {}
        if not g and ARGV_RE.search(text):
            # handled older form (fatlabel at dosfstools v3.0.x): argv is compared by hand, strcmp(argv[N], "-x")
            for m in ARGV_RE.finditer(text):
                names.setdefault(m.group(1), ('none', ref(lineno(text, m.start())), 'argv-strcmp'))
            # second way: every "-x" / "--xxx" literal on a line that has a strcmp(argv[
            n_second = len({s for l in text.split('\n') if re.search(r'strcmp\s*\(\s*argv\[', l)
                            for s in re.findall(r'"(--?[A-Za-z][\w-]*)"', l)})
        elif not g:
            die(2, '%s: no getopt call in %s' % (item, p))
        else:
            gl, is_long, optstr = g
            how = 'getopt_long' if is_long else 'getopt'
            for c, a in parse_optstring(optstr):
                names['-' + c] = (a, ref(gl), how)
            for n, a, ln in long_opts(text):
                names['--' + n] = (a, ref(ln), 'getopt_long')
            n_second = len(set(optstr.lstrip('+-:').replace(':', ''))) + len(set(n for n, _, _ in long_opts(text)))
        expect[prog] = n_second
        for o, (a, rf, hw) in names.items():
            desc = mans.get(o)
            note = 'arg=%s; %s' % (a, desc if desc else ('(not in man page)' if mtext else '(no man page at this tag)'))
            vals = DOSFS_VALUES.get((item, o))
            if vals and not re.search(vals[1], text):
                note += ' (fixed values not evidenced in this tag\'s source)'
                vals = None
            if vals:
                for v in vals[0]:
                    R.add(prog, o, v, rf, hw, note)
            else:
                R.add(prog, o, '', rf, hw, note)
        if mtext:
            a, b = set(names), set(mans)
            if a != b:
                mandiff.append('%s: getopt-only %s ; man-only %s' % (prog, sorted(a - b), sorted(b - a)))
        envs = re.findall(r'getenv\s*\(\s*"(\w+)"', text)
        for e in sorted(set(envs)):
            R.add(prog, e, '', ref(lineno(text, text.index('getenv("%s"' % e))), 'define', 'environment variable read by %s' % prog)

    # ---- mtools ----
    mt = tags['mtools']
    texi = S.read('mtools', 'mtools.texi')
    if texi is None:
        die(2, 'mtools.texi missing at %s' % mt)
    cache = {}
    for cmd, fname, sec in MT_WRITERS:
        if fname not in cache:
            t = S.read('mtools', fname)
            if t is None:
                die(2, 'mtools %s missing at %s' % (fname, mt))
            cache[fname] = t
        text = cache[fname]
        g = getopt_of(text)
        if not g:
            die(2, 'no getopt in %s' % fname)
        gl, _, optstr = g
        opts = parse_optstring(optstr)
        s_texi = texi_section(texi, sec)
        titems = {}
        sizes = []
        if s_texi:
            for n, d, dp in texi_items(s_texi, 2):
                if dp == 1 and re.fullmatch(r'-?[A-Za-z0-9/]', n):
                    titems[n.lstrip('-')] = d
                elif dp == 2 and cmd == 'mformat' and re.fullmatch(r'\d{3,4}', n):
                    sizes.append(n)
        expect[cmd] = len(set(optstr.replace(':', '')))
        for c, a in opts:
            d = titems.get(c)
            if d is None and c == 'i':
                d = 'image file (and offset) to use instead of the drive; accepted by all commands (mtools.texi Options and filenames)'
            if d is None and c == 'h':
                d = 'print usage / help (no texinfo entry)'
            note = 'arg=%s; %s%s' % (a, d if d else '(not in texinfo)',
                                     ' [shares %s with %s]' % (fname, MT_ALIAS_OF[cmd]) if cmd in MT_ALIAS_OF else '')
            rf = 'mtools:%s:%d' % (fname, gl)
            if cmd == 'mformat' and c == 'f' and sizes:
                for v in sizes:
                    R.add(cmd, '-f', v, rf, 'getopt', note)
            else:
                R.add(cmd, '-' + c, '', rf, 'getopt', note)
        if s_texi is None:
            mandiff.append('%s: no texinfo section %s' % (cmd, sec))
        else:
            a, b = set(c for c, _ in opts) - {'i'}, set(titems)
            if a != b:
                mandiff.append('%s: getopt-only %s ; texi-only %s' % (cmd, sorted(a - b), sorted(b - a)))

    # configuration variables and environment variables (config.c tables, getenv)
    cfg = S.read('mtools', 'config.c')
    if cfg is None:
        die(2, 'config.c missing')
    conf_sec = re.search(r'^@node Configuration.*?(?=^@node Commands)', texi, re.M | re.S)
    tdesc = {}
    if conf_sec:
        for n, d, dp in texi_items(conf_sec.group(0), 9):
            tdesc.setdefault(n.lower(), d)
    n_conf = 0
    for arr, kind in (('global_switches', 'global variable'), ('dswitches', 'per-drive variable'),
                      ('openflags', 'per-drive open flag'), ('misc_flags', 'per-drive flag')):
        m = re.search(r'static\s+\w+\s+%s\s*\[\s*\]\s*=\s*\{(.*?)\n\s*\};' % arr, cfg, re.S)
        if not m:
            die(2, 'config.c: table %s not found' % arr)
        body = m.group(1)
        base = m.start(1)
        found = [(mm.group(1), lineno(cfg, base + mm.start())) for mm in re.finditer(r'\{\s*"([^"]+)"', body)]
        for name, ln in found:
            if name == 'none' and arr == 'openflags':
                continue
            d = tdesc.get(name.lower())
            R.add('mtools', name, '', 'mtools:config.c:%d' % ln, 'table',
                  'mtoolsrc %s%s; %s' % (kind, ' (also read from the environment)' if arr == 'global_switches' else '',
                                         d if d else '(not in texinfo)'))
            n_conf += 1
    env_seen = {}
    for stem in MT_ALL_C:
        t = S.read('mtools', stem + '.c')
        if t is None:
            continue
        for mm in re.finditer(r'getenv\s*\(\s*"(\w+)"\s*\)', t):
            env_seen.setdefault(mm.group(1), 'mtools:%s.c:%d' % (stem, lineno(t, mm.start())))
    for e, rf in sorted(env_seen.items()):
        R.add('mtools', e, '', rf, 'define', 'environment variable read by mtools (%s)' % rf.split(':')[1])
    # global switches are also environment variables (config.c get_env_conf)
    gm = re.search(r'getenv\s*\(\s*global_switches\s*\[\s*i\s*\]\s*\.name\s*\)', cfg)
    gsw = [r for r in R.rows if r[0] == 'mtools' and r[5] == 'table' and 'global variable' in r[6]]
    envrows = []
    if gm:
        for r in gsw:
            envrows.append(('mtools', r[1], 'env', 'mtools:config.c:%d' % lineno(cfg, gm.start()), 'define',
                            'environment variable %s read by get_env_conf (overrides the same variable in mtoolsrc)' % r[1]))
    # regroup: table rows -> group mtoolsrc with the key name in value? keep one row per key: group=mtoolsrc, value=name
    for r in R.rows:
        if r[0] == 'mtools' and r[5] == 'table':
            r[2] = r[1]
            r[1] = 'mtoolsrc'
            r[3] = '%s|%s|%s' % (r[0], r[1], r[2])
        elif r[0] == 'mtools' and r[5] == 'define':
            r[2] = r[1]
            r[1] = 'env'
            r[3] = '%s|%s|%s' % (r[0], r[1], r[2])
    R.idx = {r[3]: i for i, r in enumerate(R.rows)}
    for item, name, grp, rf, how, note in envrows:
        if '%s|env|%s' % (item, name) in R.idx:
            R.rows[R.idx['%s|env|%s' % (item, name)]][6] += ' ; ' + note
        else:
            R.add(item, 'env', name, rf, how, note)

    # ---- FreeDOS format ----
    ft = S.read('format', 'main.c')
    if ft is None:
        die(2, 'format main.c missing at %s' % tags['format'])
    g = getopt_of(ft)
    if not g:
        die(2, 'format: no getopt call')
    gl, _, optstr = g
    pairs = parse_optstring(optstr)
    cases = {}
    for m in re.finditer(r"case\s+'(.)'\s*:\s*(?:/\*\s*(.*?)\s*\*/)?", ft):
        if lineno(ft, m.start()) >= gl:
            cases.setdefault(m.group(1).upper(), []).append((lineno(ft, m.start()), m.group(2)))
    fsizes = []
    fm = re.search(r'n\s*==\s*160.*?\)\s*\)\s*\n\s*\{', ft, re.S)
    if fm:
        fsizes = re.findall(r'n\s*==\s*(\d+)', fm.group(0))
    zkw = re.findall(r'catgets\(catalog,\s*5,\s*\d+,\s*"(\w+)"\)', ft)
    letters = {}
    for c, a in pairs:
        if c == '/':
            continue
        letters.setdefault(c.upper(), (a, c))
    expect['format'] = len(set(c.upper() for c, _ in pairs if c != '/'))
    for u, (a, c) in letters.items():
        cs = cases.get(u, [])
        cm = next((x for _, x in cs if x), '')
        rf = 'format:main.c:%d' % gl
        note = 'arg=%s; /%s or /%s (case-insensitive); %s' % (a, u, u.lower(), cm or ('case label at line %d' % cs[0][0] if cs else 'no case label'))
        if u == 'F' and fsizes:
            for v in fsizes:
                R.add('format', '/F', v, rf, 'getopt', note)
        elif u == 'Z' and zkw:
            for v in zkw[:4]:
                R.add('format', '/Z', v, rf, 'getopt', note + ' (keyword after /Z:)')
        else:
            R.add('format', '/' + u, '', rf, 'getopt', note)
    for u, cs in cases.items():
        if u not in letters and u not in ('?', '~'):
            R.add('format', '/' + u, '', 'format:main.c:%d' % cs[0][0], 'case',
                  'case label exists but the letter is not in the getopt string (unreachable from the command line); ' + (cs[0][1] or ''))

    # ---- self-check ----
    got = {}
    for r in R.rows:
        if r[5] in ('getopt', 'getopt_long', 'case', 'argv-strcmp') and r[1]:
            got.setdefault(r[0], set()).add(r[1])
    bad = []
    for prog, n in expect.items():
        have = len([g for g in got.get(prog, set())
                    if not (prog == 'format' and g in ('/D', ) and False)])
        if prog == 'format':
            have = len([g for g in got.get(prog, set())]) - len([1 for u in cases if u not in letters and u not in ('?', '~')])
        if have != n:
            bad.append('%s: %d option groups in rows, %d from the getopt string' % (prog, have, n))
    for d in mandiff:
        sys.stderr.write('MAN-DIFF %s\n' % d)
    if bad:
        for b in bad:
            sys.stderr.write('SELF-CHECK MISMATCH %s\n' % b)
        die(4, 'self-check failed')
    return R, expect


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.join(os.path.expanduser('~'), '.cache', 'corpus-src'))
    ap.add_argument('--out', required=True)
    ap.add_argument('--at-tag', default='')
    args = ap.parse_args()
    R, expect = run(args)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\t'.join(HEADER) + '\n')
        for r in R.rows:
            f.write('\t'.join(r) + '\n')
    sys.stderr.write('wrote %d rows to %s; self-check ok (%s)\n' % (
        len(R.rows), args.out, ', '.join('%s=%d' % kv for kv in sorted(expect.items()))))


if __name__ == '__main__':
    main()
