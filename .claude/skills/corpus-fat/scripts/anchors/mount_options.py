#!/usr/bin/env python3
"""FAT anchor list: Linux fs/fat mount options (corpus-discover step 2, recipe hints).

Writes .corpus-work/fat/lists/recipe/mount-options.tsv (header item group value key ref how notes):
  item   fat (options common to msdos and vfat), msdos (msdos only), vfat (vfat only)
  group  the option name as typed in the mount option string
  value  its enumerated values joined by `|` (shortname -> lower|win95|winnt|mixed), `bool` for a yes/no option, empty for flags
         and for options that take a number/string (the type is in the notes)
  notes  `type=...;` the effect in a few words; `CHANGES-DISK` marks options that change what is written on disk
  how    table (v5.x/v7.x: fs_parameter_spec arrays fat_param_spec / msdos_param_spec / vfat_param_spec, with constant_table
         enums) or tokens (before the fs_context conversion: match_table_t fat_tokens / msdos_tokens / vfat_tokens)
The effect texts and the CHANGES-DISK marks are written here (EFFECTS below); an option found in the source with no entry gets
`(no effect text: new option)` and a WARN on stderr, an entry never found at the tag is simply not emitted.

Run (any shell, Python 3.8+, no packages; git on PATH only for tags that are not checked out):
  python -I mount_options.py --src-root ~/.cache/corpus-src --out .corpus-work/fat/lists/recipe/mount-options.tsv
        [--at-tag linux=v3.16]
--src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src; the tree is <src-root>/linux/<tag>; a missing file is read with
`git show <tag>:<path>` from the tree's .git (or any checkout under <src-root>/linux). Pinned tag linux v7.3.
REQUIRED_FROM: fs/fat/inode.c from v2.6.12-rc2 on; before it one `not-present` row.
Self-check: the number of entries parsed from each table equals the number of `{"..."`/fsparam entries counted by a second
regex over the table body; every row's group is distinct per (item, group, value).
Exit codes: 0 ok; 1 usage; 2 missing input / table; 4 self-check mismatch. Nothing is written to --out on non-zero exit.
"""
import argparse
import os
import re
import subprocess
import sys

PINNED = {'linux': 'v7.3'}
HEADER = ['item', 'group', 'value', 'key', 'ref', 'how', 'notes']
REQUIRED_FROM = {'fs/fat/inode.c': 'v2.6.12'}
INODE = 'fs/fat/inode.c'

# name -> (changes-disk, effect).  Written from fs/fat/inode.c fat_parse_param / parse_options, namei_vfat.c, namei_msdos.c and
# Documentation/filesystems/vfat.rst.
EFFECTS = {
    'check': (False, 'file-name checking on lookup/create: relaxed, normal or strict (affects which names are accepted/created)'),
    'uid': (False, 'owner reported for every file (in-memory only)'),
    'gid': (False, 'group reported for every file (in-memory only)'),
    'umask': (False, 'permission mask applied to files and directories (in-memory only)'),
    'dmask': (False, 'permission mask for directories only'),
    'fmask': (False, 'permission mask for regular files only'),
    'allow_utime': (False, 'who besides the owner may set times (octal mask)'),
    'codepage': (True, 'DOS code page used to convert short (8.3) names; decides the OEM bytes written in short entries'),
    'usefree': (False, 'trust the FSINFO free-cluster count instead of recounting'),
    'nocase': (False, 'case-insensitive name matching (msdos)'),
    'quiet': (False, 'chmod/chown failures return success silently'),
    'showexec': (False, 'show .exe/.com/.bat files as executable'),
    'debug': (False, 'enable extra debug output / FAT_DEBUG behaviour'),
    'sys_immutable': (False, 'treat files with the SYSTEM attribute as immutable'),
    'flush': (True, 'write data out immediately (changes when FAT/data reach the disk)'),
    'tz': (True, 'tz=UTC: timestamps are kept in UTC instead of local time, so the time written to disk differs'),
    'time_offset': (True, 'minutes added to the on-disk timestamps; changes the time values written'),
    'errors': (False, 'action on a filesystem error: continue, panic or remount-ro'),
    'discard': (False, 'issue TRIM/discard when clusters are freed'),
    'nfs': (True, 'NFS export support: stale_rw keeps writes (builds inode numbers with i_pos hash), nostale_ro read-only'),
    'dos1xfloppy': (True, 'accept/fake a DOS 1.x floppy BPB (media-descriptor based geometry) when the boot sector is invalid'),
    'conv': (False, 'obsolete (accepted and ignored): binary/text/auto'),
    'fat': (False, 'obsolete (accepted and ignored)'),
    'blocksize': (False, 'obsolete (accepted and ignored)'),
    'cvf_format': (False, 'obsolete (accepted and ignored): compressed volume format'),
    'cvf_options': (False, 'obsolete (accepted and ignored): compressed volume options'),
    'posix': (False, 'obsolete (accepted and ignored)'),
    'dots': (False, 'msdos: show . and .. entries in directory listings'),
    'nodots': (False, 'msdos: hide . and .. entries (same as dots=no)'),
    'dotsOK': (False, 'msdos: dotsOK=yes shows . and .. (same as dots)'),
    'iocharset': (True, 'NLS charset used to convert long (UCS-2) names to the user charset; decides the long-name text written'),
    'shortname': (True, 'how short names are displayed and created (lower/win95/winnt/mixed): decides the case bits and the 8.3 form written'),
    'utf8': (True, 'convert long names to/from UTF-8 instead of iocharset; decides how long-name characters are written'),
    'uni_xlate': (True, 'encode unconvertible characters as :xxxx escapes in the long name'),
    'nonumtail': (True, 'do not add the ~1 numeric tail to a short name when no clash exists; changes the short name written'),
    'rodir': (False, 'allow the READONLY attribute on directories'),
}
# shown in the notes for each type kind
KIND = {'flag': 'flag', 'flag_no': 'flag (also no<name>)', 'bool': 'bool', 'enum': 'enum', 'uid': 'uid number', 'gid': 'gid number',
        'u32oct': 'octal number', 'u32': 'number', 's32': 'signed number', 'string': 'string'}


def die(code, msg):
    sys.stderr.write('ERROR: %s\n' % msg)
    sys.exit(code)


def vkey(tag):
    return tuple(int(n) for n in re.findall(r'\d+', tag))


def lineno(text, pos):
    return text.count('\n', 0, pos) + 1


def read(root, name, tag, path):
    d = os.path.join(root, name, tag)
    f = os.path.join(d, path)
    if os.path.isfile(f):
        with open(f, encoding='utf-8', errors='replace', newline='') as fh:
            return fh.read().replace('\r\n', '\n')
    cands = [d] if os.path.isdir(os.path.join(d, '.git')) else []
    base = os.path.join(root, name)
    if os.path.isdir(base):
        cands += [os.path.join(base, x) for x in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, x, '.git'))]
    if not cands and not os.path.isdir(d):
        die(2, 'no tree for %s at %s under %s' % (name, tag, root))
    for g in cands:
        r = subprocess.run(['git', '-C', g, 'show', '%s:%s' % (tag, path)], capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    return None


def table_body(text, decl):
    """(body, base position) of `<decl>[] = { ... };` -- None when absent"""
    m = re.search(r'\b%s\s*(?:\[\s*\])?\s*=\s*\{' % re.escape(decl), text)
    if not m:
        return None
    i, depth = m.end(), 1
    while i < len(text) and depth:
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1], m.end()


def enum_values(text, name):
    tb = table_body(text, name)
    if not tb:
        return None
    return re.findall(r'\{\s*"([^"]+)"', tb[0])


class Rows:
    def __init__(self):
        self.rows, self.idx = [], {}

    def add(self, item, group, value, ref, how, notes):
        key = '%s|%s|%s' % (item, group, value)
        if key in self.idx:
            r = self.rows[self.idx[key]]
            r[6] += ' ; also %s: %s' % (ref, notes)
            sys.stderr.write('DUPLICATE KEY merged: %s\n' % key)
            return
        self.idx[key] = len(self.rows)
        self.rows.append([item, group, value, key, ref, how, notes])


def note_for(group, kind, extra=''):
    ch, eff = EFFECTS.get(group, (False, '(no effect text: new option)'))
    if group not in EFFECTS:
        sys.stderr.write('WARN no effect text for option %s\n' % group)
    return '%stype=%s;%s %s' % ('CHANGES-DISK; ' if ch else '', kind, extra, eff)


def parse_specs(text, R, ref, checks):
    """fs_context era: fsparam_*("name", Opt, table) entries"""
    for item, decl in (('fat', 'fat_param_spec'), ('msdos', 'msdos_param_spec'), ('vfat', 'vfat_param_spec')):
        tb = table_body(text, decl)
        if not tb:
            die(2, '%s: table %s not found' % (INODE, decl))
        body, base = tb
        n_first = 0
        for m in re.finditer(r'(?:fsparam_(\w+)\s*\(\s*"([^"]+)"\s*,\s*(\w+)\s*(?:,\s*(\w+))?\s*\)'
                             r'|__fsparam\s*\(\s*(\w+)\s*,\s*"([^"]+)"\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*\))', body):
            n_first += 1
            ln = lineno(text, base + m.start())
            if m.group(2):
                kind, name, etab = m.group(1), m.group(2), m.group(4)
                dep = ''
            else:
                kind = {'fs_param_is_enum': 'enum', 'fs_param_is_u32': 'u32', 'fs_param_is_string': 'string',
                        'NULL': 'flag'}.get(m.group(5), m.group(5))
                name, etab, dep = m.group(6), m.group(9), ' deprecated;'
            vals = ''
            if kind == 'enum' and etab and etab != 'NULL':
                vs = enum_values(text, etab)
                if vs is None:
                    die(2, 'enum table %s not found in %s' % (etab, INODE))
                vals = '|'.join(vs)
            elif kind == 'bool':
                vals = 'bool'
            R.add(item, name, vals, '%s:%d' % (ref, ln), 'table', note_for(name, KIND.get(kind, kind), dep))
            if kind == 'flag_no':
                R.add(item, 'no' + name, '', '%s:%d' % (ref, ln), 'table', note_for(name, 'flag', ' negation of %s;' % name))
        n_second = len(re.findall(r'\bfsparam_\w+\s*\(|\b__fsparam\s*\(', body))
        checks.append(('%s %s' % (item, decl), n_first, n_second))


def parse_tokens(text, R, ref, checks):
    """match_table_t era: {Opt_x, "name=%u"} entries"""
    for item, decl in (('fat', 'fat_tokens'), ('msdos', 'msdos_tokens'), ('vfat', 'vfat_tokens')):
        tb = table_body(text, decl)
        if not tb:
            die(2, '%s: table %s not found' % (INODE, decl))
        body, base = tb
        groups = {}   # name -> {'enum': [], 'typed': set(), 'bare': ln, 'first': ln}
        n_first = 0
        for m in re.finditer(r'\{\s*(Opt_\w+)\s*,\s*(NULL|"([^"]*)")\s*\}', body):
            if m.group(2) == 'NULL':
                continue
            n_first += 1
            ln = lineno(text, base + m.start())
            tok = m.group(3)
            name, eq, arg = tok.partition('=')
            g = groups.setdefault(name, {'enum': [], 'typed': [], 'bare': None, 'ln': ln})
            if not eq:
                g['bare'] = g['bare'] or ln
            elif arg.startswith('%'):
                g['typed'].append(arg)
            else:
                g['enum'].append(arg)
        for name, g in groups.items():
            ref_ln = '%s:%d' % (ref, g['ln'])
            if g['bare'] and not g['enum'] and not g['typed']:
                R.add(item, name, '', ref_ln, 'tokens', note_for(name, 'flag'))
            if g['bare'] and (g['enum'] or g['typed']):
                R.add(item, name, '', ref_ln, 'tokens', note_for(name, 'flag', ' bare form;'))
            if g['enum']:
                R.add(item, name, '|'.join(g['enum']), ref_ln, 'tokens', note_for(name, 'enum'))
            if g['typed']:
                fmt = {'%u': 'number', '%o': 'octal number', '%d': 'signed number', '%s': 'string'}
                kinds = sorted(set(fmt.get(a, a) for a in g['typed']))
                R.add(item, name, '', ref_ln, 'tokens', note_for(name, '/'.join(kinds)))
        n_second = len(re.findall(r'\{\s*Opt_\w+\s*,\s*"', body))
        checks.append(('%s %s' % (item, decl), n_first, n_second))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.join(os.path.expanduser('~'), '.cache', 'corpus-src'))
    ap.add_argument('--out', required=True)
    ap.add_argument('--at-tag', default='')
    a = ap.parse_args()
    tags = dict(PINNED)
    for kv in filter(None, a.at_tag.split(',')):
        k, _, v = kv.partition('=')
        if k not in PINNED or not v:
            die(1, '--at-tag wants linux=TAG')
        tags[k] = v
    tag = tags['linux']
    text = read(a.src_root, 'linux', tag, INODE)
    R = Rows()
    checks = []
    if text is None:
        if vkey(tag) < vkey(REQUIRED_FROM[INODE]):
            R.add('fat', '', '', '', 'absent', 'not present at %s (required from %s)' % (tag, REQUIRED_FROM[INODE]))
        else:
            die(2, '%s missing at linux %s' % (INODE, tag))
    else:
        ref = 'linux:%s' % INODE
        if re.search(r'\bfat_param_spec\s*\[\s*\]', text):
            parse_specs(text, R, ref, checks)
        elif re.search(r'\bfat_tokens\b', text):
            parse_tokens(text, R, ref, checks)
        else:
            die(2, '%s at %s has neither fat_param_spec nor fat_tokens' % (INODE, tag))
        bad = [c for c in checks if c[1] != c[2]]
        for c in bad:
            sys.stderr.write('SELF-CHECK MISMATCH %s: parsed %d, second count %d\n' % c)
        if bad or not checks:
            die(4, 'self-check failed')
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\t'.join(HEADER) + '\n')
        for r in R.rows:
            f.write('\t'.join(re.sub(r'[\t\r\n]+', ' ', c) for c in r) + '\n')
    sys.stderr.write('wrote %d rows to %s; self-check ok (%s)\n' % (
        len(R.rows), a.out, ', '.join('%s=%d' % (c[0], c[1]) for c in checks)))


if __name__ == '__main__':
    main()
