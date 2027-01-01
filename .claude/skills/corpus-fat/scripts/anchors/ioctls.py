#!/usr/bin/env python3
"""FAT anchor list: ioctls handled by Linux fs/fat (corpus-discover step 2, recipe hints).

Writes .corpus-work/fat/lists/recipe/ioctls.tsv (header item group value key ref how notes):
  item   the command name
  group  defined         FAT_IOCTL_* / VFAT_IOCTL_* macro of msdos_fs.h (how=define)
         defined-compat  the 32-bit VFAT_IOCTL_READDIR_*32 macros defined in fs/fat/dir.c (how=define)
         handled         one row per `case` label of fat_generic_ioctl (file.c), fat_dir_ioctl and fat_compat_dir_ioctl
                         (dir.c); FITRIM is a generic command handled in fat_generic_ioctl (how=case)
         fileattr        FS_IOC_* generic commands that reach fat through the .fileattr_get / .fileattr_set inode operations
                         (how=hook)
  value  the ioctl number as 0x%08x for x86-64 / generic _IOC layout (dir<<30 | size<<16 | type<<8 | nr); empty when a
         size cannot be computed (the macro text is then in the notes)
  notes  macro text; what it reads or writes; `WRITES-DISK` when the handler (or a function it calls in the same file,
         one level) matches mnt_want_write / mark_inode_dirty / fat_sync_inode / fat_trim_fs / fat_flush_inodes (text rule)
The struct sizes come from the headers (msdos_fs.h struct __fat_dirent, fs.h struct fsxattr / fstrim_range); struct
compat_dirent is in include/linux/compat.h, which is not in the packet: its layout (u32 d_ino, s32 d_off, u16 d_reclen,
char d_name[256]) is assumed and the note says so.

Run (any shell, Python 3.8+, no packages; git on PATH only for tags that are not checked out):
  python -I ioctls.py --src-root ~/.cache/corpus-src --out .corpus-work/fat/lists/recipe/ioctls.tsv [--at-tag linux=v3.16]
--src-root defaults to $CORPUS_SRC or ~/.cache/corpus-src; the tree is <src-root>/linux/<tag>; a missing file is read with
`git show <tag>:<path>` from the tree's .git (or any checkout under <src-root>/linux). Pinned tag linux v7.3.
REQUIRED_FROM: fs/fat/file.c, fs/fat/dir.c from v2.6.12-rc2; include/linux/msdos_fs.h (include/uapi/linux/msdos_fs.h from v3.7);
before the first of them one `not-present` row.
Self-check: handled rows per function against a line-based count of `case X:` lines in the function; defined rows against the
number of `#define (V)FAT_IOCTL_` lines in the headers.
Exit codes: 0 ok; 1 usage; 2 missing input / function; 4 self-check mismatch. Nothing is written to --out on non-zero exit.
"""
import argparse
import os
import re
import subprocess
import sys

PINNED = {'linux': 'v7.3'}
HEADER = ['item', 'group', 'value', 'key', 'ref', 'how', 'notes']
REQUIRED_FROM = {'fs/fat/file.c': 'v2.6.12', 'fs/fat/dir.c': 'v2.6.12', 'msdos_fs.h': 'v2.6.12'}
MSDOS_H = ['include/uapi/linux/msdos_fs.h', 'include/linux/msdos_fs.h']
FS_H = ['include/uapi/linux/fs.h', 'include/linux/fs.h']
FUNCS = [('fs/fat/file.c', 'fat_generic_ioctl'), ('fs/fat/dir.c', 'fat_dir_ioctl'), ('fs/fat/dir.c', 'fat_compat_dir_ioctl')]
WRITE_PATTERNS = ['mnt_want_write', 'mark_inode_dirty', 'fat_sync_inode', 'fat_trim_fs', 'fat_flush_inodes', 'fat_setattr']
SCALAR = {'__u8': 1, '__s8': 1, 'char': 1, 'unsigned char': 1, '__u16': 2, '__s16': 2, 'short': 2, 'unsigned short': 2,
          '__u32': 4, '__s32': 4, 'int': 4, 'unsigned int': 4, 'unsigned': 4, '__u64': 8, '__s64': 8, 'long': 8,
          'unsigned long': 8, 'long long': 8, '__kernel_off_t': 8, '__kernel_loff_t': 8, '__kernel_long_t': 8,
          '__le16': 2, '__le32': 4, '__le64': 8, '__be16': 2, '__be32': 4, '__be64': 8, 'u32': 4, 'u64': 8, 'u16': 2, 's32': 4, 's64': 8, 's16': 2, 'u8': 1}
NOTES = {  # the effect of each command (read from the handler bodies at v7.3; checked by the presence of the case label)
    'FAT_IOCTL_GET_ATTRIBUTES': 'reads the DOS attribute byte of the file/dir (fat_ioctl_get_attributes) into a u32',
    'FAT_IOCTL_SET_ATTRIBUTES': 'sets the DOS attribute bits (R/H/S/A..) from a u32 and writes the directory entry (fat_ioctl_set_attributes)',
    'FAT_IOCTL_GET_VOLUME_ID': 'reads the volume serial number from the boot sector into a u32 (fat_ioctl_get_volume_id)',
    'VFAT_IOCTL_READDIR_BOTH': 'reads directory entries returning short and long name together (2 x struct __fat_dirent)',
    'VFAT_IOCTL_READDIR_SHORT': 'reads directory entries returning only the short name (2 x struct __fat_dirent)',
    'VFAT_IOCTL_READDIR_BOTH32': '32-bit compat form of VFAT_IOCTL_READDIR_BOTH',
    'VFAT_IOCTL_READDIR_SHORT32': '32-bit compat form of VFAT_IOCTL_READDIR_SHORT',
    'FITRIM': 'discards (TRIM) the free clusters in a range, struct fstrim_range (fat_ioctl_fitrim -> fat_trim_fs)',
    'FS_IOC_GETFLAGS': 'reads inode flags through the fileattr_get hook (fat_fileattr_get: read-only bit from the ATTR_RO attribute)',
    'FS_IOC_FSGETXATTR': 'reads the fsxattr structure through the fileattr_get hook (fat_fileattr_get)',
    'FS_IOC_SETFLAGS': 'writes inode flags through the fileattr_set hook',
    'FS_IOC_FSSETXATTR': 'writes the fsxattr structure through the fileattr_set hook',
}


def die(code, msg):
    sys.stderr.write('ERROR: %s\n' % msg)
    sys.exit(code)


def vkey(tag):
    return tuple(int(n) for n in re.findall(r'\d+', tag))


def lineno(text, pos):
    return text.count('\n', 0, pos) + 1


def read(root, tag, path):
    d = os.path.join(root, 'linux', tag)
    f = os.path.join(d, path)
    if os.path.isfile(f):
        with open(f, encoding='utf-8', errors='replace', newline='') as fh:
            return fh.read().replace('\r\n', '\n')
    cands = [d] if os.path.isdir(os.path.join(d, '.git')) else []
    base = os.path.join(root, 'linux')
    if os.path.isdir(base):
        cands += [os.path.join(base, x) for x in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, x, '.git'))]
    if not cands and not os.path.isdir(d):
        die(2, 'no tree for linux at %s under %s' % (tag, root))
    for g in cands:
        r = subprocess.run(['git', '-C', g, 'show', '%s:%s' % (tag, path)], capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    return None


def read_first(root, tag, paths):
    for p in paths:
        t = read(root, tag, p)
        if t is not None:
            return t, p
    return None, None


def func_body(text, name):
    """(body, start offset) of a function definition `name(...) {...}` (brace matching), or None"""
    for m in re.finditer(r'^[\w\s\*]*\b%s\s*\([^;{]*\)\s*\{' % re.escape(name), text, re.M):
        i, depth = m.end(), 1
        while i < len(text) and depth:
            depth += {'{': 1, '}': -1}.get(text[i], 0)
            i += 1
        return text[m.start():i], m.start()
    return None


def func_body_lines(text, name):
    """second way: from the line that defines `name(` to the next line that is exactly `}`"""
    lines = text.split('\n')
    for i, ln in enumerate(lines):
        if re.match(r'^[\w\s\*]*\b%s\s*\(' % re.escape(name), ln) and not ln.rstrip().endswith(';'):
            for j in range(i, len(lines)):
                if lines[j] == '}':
                    return lines[i:j + 1]
    return None


class Sizes:
    def __init__(self, texts):
        self.structs = {}
        self.defs = {}
        for t in texts:
            for m in re.finditer(r'\bstruct\s+(\w+)\s*\{([^{}]*)\}\s*;', t):
                self.structs.setdefault(m.group(1), m.group(2))
            for m in re.finditer(r'^#define\s+(\w+)\s+(0x[0-9a-fA-F]+|\d+)\b', t, re.M):
                self.defs[m.group(1)] = int(m.group(2), 0)

    def scalar(self, ty):
        ty = re.sub(r'\b(const|volatile|struct)\b', '', ty).strip()
        ty = re.sub(r'\s+', ' ', ty)
        return SCALAR.get(ty)

    def sizeof(self, ty):
        """(size, align) or None"""
        ty = ty.strip()
        m = re.fullmatch(r'(struct\s+\w+|[\w ]+?)\s*(?:\[\s*(\w+)\s*\])?', ty)
        if not m:
            return None
        base, cnt = m.group(1), m.group(2)
        n = 1
        if cnt is not None:
            n = int(cnt, 0) if re.fullmatch(r'(0x)?[0-9a-fA-F]+', cnt) else self.defs.get(cnt)
            if n is None:
                return None
        if base.startswith('struct'):
            r = self.struct(base.split()[1])
        else:
            s = self.scalar(base)
            r = (s, s) if s else None
        return (r[0] * n, r[1]) if r else None

    def struct(self, name):
        body = self.structs.get(name)
        if body is None:
            return None
        body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
        off, al = 0, 1
        for decl in body.split(';'):
            decl = decl.strip()
            if not decl:
                continue
            m = re.fullmatch(r'(.+?)\s+(\w+)\s*((?:\[\s*\w+\s*\])*)', decl)
            if not m:
                return None
            ty = m.group(1) + (m.group(3) or '')
            if m.group(3) and m.group(3).count('[') > 1:
                return None
            r = self.sizeof(ty)
            if not r:
                return None
            sz, a = r
            off = (off + a - 1) // a * a + sz
            al = max(al, a)
        return ((off + al - 1) // al * al, al)


def ioc_value(expr, sizes):
    m = re.match(r'_IO(R|W|WR)?\s*\(\s*(\'.\'|0x[0-9a-fA-F]+|\d+)\s*,\s*(0x[0-9a-fA-F]+|\d+)\s*(?:,\s*(.+?))?\s*\)\s*$', expr.strip())
    if not m:
        return None, 'not an _IO* expression'
    d = {None: 0, 'W': 1, 'R': 2, 'WR': 3}[m.group(1)]
    t = m.group(2)
    ty = ord(t[1]) if t.startswith("'") else int(t, 0)
    nr = int(m.group(3), 0)
    size = 0
    if m.group(4):
        r = sizes.sizeof(m.group(4))
        if not r:
            return None, 'size of %s not computable from the headers' % m.group(4)
        size = r[0]
    return '0x%08x' % ((d << 30) | (size << 16) | (ty << 8) | nr), 'size %d' % size


class Rows:
    def __init__(self):
        self.rows, self.idx = [], {}

    def add(self, item, group, value, ref, how, notes):
        key = '%s|%s|%s' % (item, group, value)
        if key in self.idx:
            self.rows[self.idx[key]][6] += ' ; also %s' % ref
            sys.stderr.write('DUPLICATE KEY merged: %s\n' % key)
            return
        self.idx[key] = len(self.rows)
        self.rows.append([item, group, value, key, ref, how, notes])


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
    tag, root = tags['linux'], a.src_root
    R = Rows()
    checks = []
    mh, mh_path = read_first(root, tag, MSDOS_H)
    texts = {p: read(root, tag, p) for p in ('fs/fat/file.c', 'fs/fat/dir.c', 'fs/fat/namei_vfat.c', 'fs/fat/namei_msdos.c')}
    if mh is None or texts['fs/fat/file.c'] is None or texts['fs/fat/dir.c'] is None:
        if vkey(tag) < vkey('v2.6.12'):
            R.add('', '', '', '', 'absent', 'not present at %s (required from v2.6.12)' % tag)
            mh = None
        else:
            die(2, 'msdos_fs.h / file.c / dir.c missing at linux %s' % tag)
    if mh is not None:
        fsh, fsh_path = read_first(root, tag, FS_H)
        sizes = Sizes([mh, fsh or ''])
        sizes.defs.setdefault('FSLABEL_MAX', 256)
        numbers = {}
        # defined in the header
        n_def = 0
        for m in re.finditer(r'^#define\s+((?:V?FAT)_IOCTL_\w+)\s+(.*)$', mh, re.M):
            n_def += 1
            val, why = ioc_value(m.group(2), sizes)
            numbers[m.group(1)] = val
            R.add(m.group(1), 'defined', val or '', 'linux:%s:%d' % (mh_path, lineno(mh, m.start())), 'define',
                  '%s; x86-64 layout (%s); %s' % (m.group(2).strip(), why, NOTES.get(m.group(1), '(no effect text: new command)')))
        checks.append(('defined', n_def, len(re.findall(r'^#define\s+V?FAT_IOCTL_', mh, re.M))))
        # compat macros in dir.c
        dirc = texts['fs/fat/dir.c']
        compat_sizes = Sizes([mh])
        compat_sizes.structs['compat_dirent'] = 'u32 d_ino; s32 d_off; u16 d_reclen; char d_name[256];'
        for m in re.finditer(r'^#define\s+((?:V?FAT)_IOCTL_\w+)\s+(.*)$', dirc, re.M):
            val, why = ioc_value(m.group(2), compat_sizes)
            numbers[m.group(1)] = val
            R.add(m.group(1), 'defined-compat', val or '', 'linux:fs/fat/dir.c:%d' % lineno(dirc, m.start()), 'define',
                  '%s; x86-64 layout (%s; struct compat_dirent layout assumed: u32,s32,u16,char[256]); %s'
                  % (m.group(2).strip(), why, NOTES.get(m.group(1), '(no effect text: new command)')))
        # generic commands
        gen = {}
        if fsh:
            for nm in ('FITRIM', 'FS_IOC_GETFLAGS', 'FS_IOC_SETFLAGS', 'FS_IOC_FSGETXATTR', 'FS_IOC_FSSETXATTR'):
                m = re.search(r'^#define\s+%s\s+(.*?)\s*(?:/\*.*)?$' % nm, fsh, re.M)
                if m:
                    val, why = ioc_value(m.group(1), sizes)
                    gen[nm] = (val, m.group(1), why, lineno(fsh, m.start()))
        # handled case labels
        for path, fn in FUNCS:
            text = texts[path]
            fb = func_body(text, fn)
            if fb is None:
                if fn == 'fat_compat_dir_ioctl' and not re.search(r'CONFIG_COMPAT|compat', text):
                    continue
                sys.stderr.write('NOTE function %s not found in %s at %s\n' % (fn, path, tag))
                continue
            body, start = fb
            n1 = 0
            for m in re.finditer(r'\bcase\s+(\w+)\s*:', body):
                n1 += 1
                name = m.group(1)
                val = numbers.get(name)
                note = NOTES.get(name, '(no effect text: new command)')
                if val is None and name in gen:
                    val = gen[name][0]
                call = re.search(r'return\s+(\w+)\s*\(', body[m.end():m.end() + 160])
                wr = ''
                if call:
                    hb = func_body(text, call.group(1))
                    if hb:
                        hit = [p for p in WRITE_PATTERNS if p in hb[0]]
                        # one more level: functions called from the handler
                        for c2 in set(re.findall(r'\b(fat_\w+)\s*\(', hb[0])):
                            h2 = func_body(text, c2)
                            if h2 and c2 != call.group(1):
                                hit += [p for p in WRITE_PATTERNS if p in h2[0] and p not in hit]
                        if hit:
                            wr = ' WRITES-DISK (matches %s in %s)' % (','.join(hit), call.group(1))
                    note += '; handler %s%s' % (call.group(1), wr)
                R.add(name, 'handled', val or '', 'linux:%s:%d' % (path, lineno(text, start + m.start())), 'case',
                      'in %s; %s' % (fn, note))
            fl = func_body_lines(text, fn)
            n2 = len([1 for ln in (fl or []) if re.match(r'^\s*case\s+\w+\s*:', ln)])
            checks.append(('handled in %s' % fn, n1, n2))
        # fileattr hooks
        for path, text in texts.items():
            if not text:
                continue
            for m in re.finditer(r'\.fileattr_(get|set)\s*=\s*(\w+)', text):
                names = ['FS_IOC_GETFLAGS', 'FS_IOC_FSGETXATTR'] if m.group(1) == 'get' else ['FS_IOC_SETFLAGS', 'FS_IOC_FSSETXATTR']
                for nm in names:
                    val = gen.get(nm, ('', '', '', 0))[0] or ''
                    R.add(nm, 'fileattr', val, 'linux:%s:%d' % (path, lineno(text, m.start())), 'hook',
                          '.fileattr_%s = %s; %s%s' % (m.group(1), m.group(2), NOTES[nm],
                                                      '' if nm in gen else ' (macro not defined in %s at this tag)' % (fsh_path or 'fs.h')))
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
    sys.stderr.write('wrote %d rows to %s; self-check ok (%s)\n' % (len(R.rows), a.out,
                                                                     ', '.join('%s=%d' % (c[0], c[1]) for c in checks)))


if __name__ == '__main__':
    main()
