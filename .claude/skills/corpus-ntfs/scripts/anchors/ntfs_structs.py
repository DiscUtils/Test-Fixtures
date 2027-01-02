#!/usr/bin/env python
"""NTFS on-disk structs, flags and enums from the code witnesses (libclang).

Run:  python -I ntfs_structs.py --src-root DIR --out FILE.tsv [--at-tag linux=TAG,ntfs-3g=TAG]
      DIR holds <name>/<tag>/ (default $CORPUS_SRC or ~/.cache/corpus-src)
Needs: python package libclang. Kernel and ntfs-3g types are stubbed in this file, no system headers.
Self-check: fields, structs, enumerators and #defines are counted by a plain text scan as well;
a mismatch or an unclassified #define exits non-zero.
"""
import argparse, os, re, sys
import clang.cindex as ci

PINS = {'linux': 'v7.3', 'ntfs-3g': '2026.12.17'}
P1, P2 = 'fs/ntfs3/ntfs.h', 'fs/ntfs3/fslog.c'
L1, L2 = 'include/ntfs-3g/layout.h', 'include/ntfs-3g/logfile.h'
# every input is required at every tag from here on
REQUIRED_FROM = {P1: 'v5.15', P2: 'v5.15', L1: '2011_3_26', L2: '2011_3_26'}

PRE_LINUX = r'''
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64;
typedef signed char s8; typedef int s32; typedef long long s64;
typedef u16 __le16; typedef u32 __le32; typedef u64 __le64; typedef _Bool bool; typedef unsigned long size_t;
#define NULL ((void*)0)
#define cpu_to_le16(x) (x)
#define cpu_to_le32(x) (x)
#define cpu_to_le64(x) (x)
#define le16_to_cpu(x) (x)
#define le32_to_cpu(x) (x)
#define le64_to_cpu(x) (x)
#define static_assert(x) _Static_assert(x, "")
#define offsetof(t, m) __builtin_offsetof(t, m)
#define ALIGN(x, a) (((x) + (a) - 1) / (a) * (a))
#define Add2Ptr(p, o) ((void *)((char *)(p) + (o)))
#define PtrOffset(a, b) ((size_t)((char *)(b) - (char *)(a)))
#define size_add(a, b) ((a) + (b))
#define SECTOR_SHIFT 9
#define __packed __attribute__((packed))
#define _LINUX_NTFS3_DEBUG_H
int memcmp(const void *, const void *, size_t);
'''
PRE_3G = r'''
#define _NTFS_TYPES_H
#define _NTFS_ENDIANS_H
#define _NTFS_SUPPORT_H
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef unsigned long long u64;
typedef signed char s8; typedef short s16; typedef int s32; typedef long long s64;
typedef u16 le16; typedef u32 le32; typedef u64 le64; typedef u16 sle16; typedef u32 sle32; typedef u64 sle64; typedef u16 be16; typedef u32 be32; typedef u64 be64;
typedef le16 ntfschar; typedef s64 VCN; typedef sle64 leVCN; typedef s64 LCN; typedef sle64 leLCN;
typedef s64 LSN; typedef sle64 leLSN; typedef int BOOL; typedef struct ntfs_attr ntfs_attr;
#define const_cpu_to_le16(x) ((le16)(x))
#define const_cpu_to_le32(x) ((le32)(x))
#define const_cpu_to_le64(x) ((le64)(x))
'''

# primary: enum -> group
ENUMS = {'RECORD_NUM': 'system_record', 'ATTR_TYPE': 'attribute_type', 'FILE_ATTRIBUTE': 'file_attribute_flag',
         'NTFS_SIGNATURE': 'signature', 'RECORD_FLAG': 'record_flag', 'COLLATION_RULE': 'collation_rule',
         'IO_REPARSE_TAG': 'reparse_tag', 'transact_state': 'log_transaction_state',
         'NTFS_LOG_OPERATION': 'log_operation'}
# primary #defines: regex -> group; None = not an on-disk value (excluded on purpose)
DEFINES = [
    (r'NTFS3_CHECK_FREE_CLST|_LINUX_NTFS3_NTFS_H', None),
    (r'(RESIDENT|COMPRESSED|EOF|DELALLOC)_LCN', None),  # in-memory run values
    (r'MFTRECORD_FIXUP_OFFSET.*|MAX_BYTES_PER_NAME_ENTRY|IsReparseTag.*|INITIAL_NUMBER_TRANSACTIONS', None),
    (r'MinLogRecordPages|MaxLogFileSize|DefaultLogPageSize', 'log_limit'),
    (r'NTFS_(NAME_LEN|LINK_MAX|LABEL_MAX_LENGTH)|NTFS_LZNT_.*|Log2Of.*|SecurityDescriptor.*', 'limit'),
    (r'SPARSE_LCN(64)?', 'run_value'),
    (r'RESIDENT_FLAG_INDEXED', 'resident_flag'),
    (r'ATTR_FLAG_.*', 'attribute_flag'),
    (r'SIZEOF_.*', 'record_size'),
    (r'SECURITY_ID_.*', 'security_id'),
    (r'FILE_NAME_(POSIX|UNICODE|DOS|UNICODE_AND_DOS)', 'name_type'),
    (r'NTFS_IE_.*', 'index_entry_flag'),
    (r'NTFS_INDEX_HDR_HAS_SUBNODES', 'index_header_flag'),
    (r'VOLUME_FLAG_.*', 'volume_flag'),
    (r'NTFS_ATTR_.*', 'attrdef_flag'),
    (r'WOF_.*', 'wof'),
    (r'IO_REPARSE_TAG_RESERVED_RANGE|IO_REPARSE_TAG_VALID_VALUES', 'reparse_tag'),
    (r'SYMLINK_FLAG_RELATIVE', 'symlink_flag'),
    (r'FILE_NEED_EA', 'ea_flag'),
    (r'ACL_REVISION.*|SE_SELF_RELATIVE', 'security_descriptor'),
    (r'LFS_NO_CLIENT(_LE)?', 'log_client'),
    (r'RESTART_ENTRY_ALLOCATED(_LE)?', 'log_restart_table'),
    (r'LfsClient.*', 'log_record_type'),
    (r'LOG_RECORD_MULTI_PAGE', 'log_record_flag'),
    (r'LOG_PAGE_LOG_RECORD_END', 'log_page_flag'),
    (r'RESTART_SINGLE_PAGE_IO', 'log_restart_flag'),
]
SKIP_STRUCTS = {'cpu_str'}  # in-memory name
LEAF = {'MFT_REF', 'GUID'}  # not expanded inside other structs
SNOTES = {'ATTR_RESIDENT': 'offsets relative to ATTRIB+0x10; absolute ones are the ATTRIB res.* rows',
          'ATTR_NONRESIDENT': 'offsets relative to ATTRIB+0x10; absolute ones are the ATTRIB nres.* rows',
          'OPEN_ATTR_ENRTY': '64-bit layout; source comments give other offsets for some fields; ptr is a pointer',
          'ntfs-3g:STANDARD_INFORMATION': 'v1.2 form ends at 48 (reserved12 at 36); v3.x form ends at 72'}

# ntfs-3g: only what the primary lacks
STRUCTS_3G = ['STANDARD_INFORMATION', 'OBJ_ID_INDEX_DATA', 'QUOTA_CONTROL_ENTRY', 'QUOTA_O_INDEX_DATA',
              'EFS_ATTR_HEADER', 'EFS_DF_ARRAY_HEADER', 'EFS_DF_HEADER', 'EFS_DF_CREDENTIAL_HEADER',
              'EFS_DF_CERTIFICATE_THUMBPRINT_HEADER', 'INTX_FILE', 'RESTART_PAGE_HEADER']
ENUMS_3G = {'ATTR_TYPES': 'attribute_type', 'FILE_ATTR_FLAGS': 'file_attribute_flag', 'MFT_RECORD_FLAGS': 'record_flag',
            'ATTR_FLAGS': 'attribute_flag', 'COLLATION_RULES': 'collation_rule', 'FILE_NAME_TYPE_FLAGS': 'name_type',
            'PREDEFINED_REPARSE_TAGS': 'reparse_tag', 'VOLUME_FLAGS': 'volume_flag', 'ATTR_DEF_FLAGS': 'attrdef_flag',
            'QUOTA_FLAGS': 'quota_flag', 'PREDEFINED_OWNER_IDS': 'quota_owner_id', 'INTX_FILE_TYPES': 'intx_magic'}

def die(msg):
    sys.exit('ERROR: ' + msg)

def strip_comments(t):
    return re.sub(r'/\*.*?\*/|//[^\n]*', lambda m: '\n' * m.group().count('\n'), t, flags=re.S)

def blocks(text, kind):
    """(name, body) of every top-level `struct X {` / `typedef struct {...} X` (same for enum)."""
    out = []
    for m in re.finditer(r'(?m)^(typedef\s+)?%s(?:\s+(\w+))?\s*\{' % kind, text):
        d, i = 1, m.end()
        while d:
            d += {'{': 1, '}': -1}.get(text[i], 0)
            i += 1
        name = m.group(2)
        if m.group(1) or not name:
            t = re.match(r'[^;]*;', text[i:]).group()
            t = re.sub(r'__attribute__\s*\(\(\w+\)\)', '', t)
            n = re.search(r'\w+', t)
            name = n.group() if n else None
        out.append((name, text[m.end():i - 1]))
    return out

def text_field_count(body):
    b = re.sub(r'__attribute__\s*\(\(\w+\)\)|\b__packed\b', '', body)
    return b.count(';') - len(re.findall(r'\}\s*;', b))

class Unit:
    def __init__(self, main, files, args):
        tu = ci.Index.create().parse(main, args=args, unsaved_files=files,
                                     options=ci.TranslationUnit.PARSE_DETAILED_PROCESSING_RECORD)
        bad = [str(d) for d in tu.diagnostics if d.severity >= 3]
        if bad:
            die('parse of %s: %s' % (main, '; '.join(bad[:5])))
        self.structs, self.enums = {}, {}
        for c in tu.cursor.get_children():
            if c.kind == ci.CursorKind.STRUCT_DECL and c.is_definition() and c.spelling and '(' not in c.spelling:
                self.structs[c.spelling] = (c, c.type)
            elif c.kind == ci.CursorKind.ENUM_DECL and c.is_definition() and c.spelling and '(' not in c.spelling:
                self.enums[c.spelling] = c
            elif c.kind == ci.CursorKind.TYPEDEF_DECL:
                d = c.underlying_typedef_type.get_canonical().get_declaration()
                if d.kind == ci.CursorKind.STRUCT_DECL and d.is_definition():
                    self.structs[c.spelling] = (d, d.type)
                elif d.kind == ci.CursorKind.ENUM_DECL:
                    self.enums[c.spelling] = d
        self.tu = tu

def record_of(t):
    t = t.get_canonical()
    return t.get_declaration() if t.kind == ci.TypeKind.RECORD else None

def flat(decl, outer, base, prefix, out, top=None):
    """append (path, offset, size, cursor, direct) per field, into inline, nameless and typed members;
    direct = written in this struct body."""
    used = [f.type.get_canonical().get_declaration() for f in decl.get_children() if f.kind == ci.CursorKind.FIELD_DECL]
    top = top or decl.type  # offsets of nameless members' fields are asked of the enclosing named level
    for c in decl.get_children():
        if c.kind == ci.CursorKind.FIELD_DECL:
            off = top.get_offset(c.spelling)
            if off < 0 or off % 8:
                die('offset of %s%s' % (prefix, c.spelling))
            off = base + off
            size = max(c.type.get_size(), 0)
            out.append((prefix + c.spelling, off // 8, size, c, outer))
            t = c.type.get_canonical()
            if t.kind == ci.TypeKind.RECORD:
                d = t.get_declaration()
                inline = d.is_anonymous() or '(' in d.spelling or not d.spelling
                name = d.spelling
                if inline or name not in LEAF:
                    flat(d, outer and inline, off, prefix + c.spelling + '.', out)
        elif c.kind in (ci.CursorKind.STRUCT_DECL, ci.CursorKind.UNION_DECL) and c not in used and c.is_anonymous():
            flat(c, outer, base, prefix, out, top)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    ap.add_argument('--out', required=True)
    ap.add_argument('--at-tag', default='')
    a = ap.parse_args()
    tags = dict(PINS)
    tags.update(dict(x.split('=', 1) for x in a.at_tag.split(',') if x))
    roots = {n: os.path.join(a.src_root, n, t) for n, t in tags.items()}
    src = {}
    for name, paths in (('linux', (P1, P2)), ('ntfs-3g', (L1, L2))):
        for p in paths:
            f = os.path.join(roots[name], p)
            if not os.path.isfile(f):
                die('missing %s (tag %s)' % (f, tags[name]))
            src[p] = open(f, encoding='utf-8', errors='replace').read().replace('\r\n', '\n')

    # fslog.c: keep only the on-disk declarations, other lines blank so line numbers hold
    lines = src[P2].split('\n')
    def find(pat, start=0):
        for i in range(start, len(lines)):
            if re.match(pat, lines[i]):
                return i
        die('%s: no line matching %s' % (P2, pat))
    lo = find(r'#define MaxLogFileSize')
    op = find(r'enum NTFS_LOG_OPERATION')
    hi = find(r'\};', op)
    spf = find(r'#define RESTART_SINGLE_PAGE_IO')
    part = '\n'.join(l if lo <= i <= hi or i == spf else '' for i, l in enumerate(lines)) + '\n'
    text = {P1: strip_comments(src[P1]), P2: strip_comments(part)}

    defines = []  # (name, path, line, expr)
    for p in (P1, P2):
        joined = re.sub(r'\\\n', ' \x01', text[p])
        n = 0
        for l in joined.split('\n'):
            n += 1
            m = re.match(r'\s*#\s*define\s+(\w+)(\([^)]*\))?(.*)', l)
            if m:
                defines.append((m.group(1), p, n, ' '.join(m.group(3).replace('\x01', ' ').split()), bool(m.group(2))))
            n += l.count('\x01')
    wanted, unclassified, excluded = [], [], 0
    for name, p, line, expr, func in defines:
        for pat, group in DEFINES:
            if re.fullmatch(pat, name):
                if group is None:
                    excluded += 1
                else:
                    wanted.append((name, group, p, line, expr))
                break
        else:
            unclassified.append(name)
    if unclassified:
        die('unclassified #define: ' + ' '.join(unclassified))

    probe = PRE_LINUX + '#include "ntfs.h"\n#include "fslog_part.h"\n' + ''.join(
        'enum { __v_%s = (%s) };\n' % (n, n) for n, *_ in wanted)
    # virtual files beside the source (nothing is written there); kernel includes are blanked
    d3 = os.path.join(roots['linux'], 'fs', 'ntfs3')
    main1 = os.path.join(d3, '__probe.c')
    files = [(main1, probe), (os.path.join(d3, 'fslog_part.h'), part),
             (os.path.join(d3, 'ntfs.h'), re.sub(r'(?m)^#include <linux/.*$', '', src[P1]))]
    u = Unit(main1, files, ['--target=x86_64-linux-gnu', '-ferror-limit=0'])

    rows = []
    def add(item, group, value, path_tag, path, line, how, notes=''):
        rows.append([item, group, str(value), '%s|%s|%s' % (item, group, value),
                     '%s:%s:%d' % (path_tag, path, line), how, notes.replace('\t', ' ')])

    def path_of(c):
        n = c.location.file.name.replace('\\', '/')
        for p in (P1, L1, L2):
            if n.endswith(p.split('/')[-1]):
                return p
        if n.endswith('fslog_part.h'):
            return P2
        die('field from unknown file ' + n)

    def emit_struct(unit, name, item, tag, note):
        decl = unit.structs[name][0]
        out = []
        flat(decl, True, 0, '', out)
        for fpath, off, size, c, direct in out:
            notes = [note] if note else []
            if c.type.get_canonical().kind in (ci.TypeKind.INCOMPLETEARRAY,) or size == 0:
                notes.append('variable-length array')
            add(item, fpath, '%d:%d' % (off, size), tag, path_of(c), c.location.line, 'libclang', '; '.join(notes))
        return sum(1 for r in out if r[4])

    nfields_c = nfields_t = nstructs_c = nstructs_t = nenum_c = nenum_t = 0
    pstructs = [(n, b) for p in (P1, P2) for n, b in blocks(text[p], 'struct')]
    for name, body in pstructs:
        if name in SKIP_STRUCTS:
            continue
        nstructs_t += 1
        if name not in u.structs:
            die('struct %s not parsed' % name)
        nstructs_c += 1
        got = emit_struct(u, name, name, 'linux', SNOTES.get(name, ''))
        want = text_field_count(body)
        if got != want:
            die('field count %s: libclang %d, text %d' % (name, got, want))
        nfields_c += got
        nfields_t += want
    extra = set(u.structs) - {n for n, _ in pstructs}
    if extra:
        die('structs seen by libclang only: %s' % extra)

    def emit_enum(unit, ename, group, body, tag, prefix='', skip=None, note=''):
        nonlocal nenum_c, nenum_t
        consts = [c for c in unit.enums[ename].get_children() if c.kind == ci.CursorKind.ENUM_CONSTANT_DECL]
        want = len([x for x in body.split(',') if x.strip()])
        if len(consts) != want:
            die('enum %s: libclang %d, text %d' % (ename, len(consts), want))
        nenum_c += len(consts)
        nenum_t += want
        width = unit.enums[ename].enum_type.get_size() * 8
        for c in consts:
            v = c.enum_value & ((1 << max(width, 32)) - 1)
            if skip is not None and v in skip:
                continue
            add(prefix + c.spelling, group, '0x%X' % v, tag, path_of(c), c.location.line, 'libclang',
                (note + ' enum ' + ename).strip())

    penums = {n: b for p in (P1, P2) for n, b in blocks(text[p], 'enum')}
    if set(penums) != set(ENUMS):
        die('enum set differs: %s' % (set(penums) ^ set(ENUMS)))
    for ename, group in ENUMS.items():
        emit_enum(u, ename, group, penums[ename], 'linux')

    values = {}
    for c in u.tu.cursor.get_children():
        if c.kind == ci.CursorKind.ENUM_DECL:
            for k in c.get_children():
                if k.spelling.startswith('__v_'):
                    values[k.spelling[4:]] = k.enum_value & 0xFFFFFFFFFFFFFFFF
    for name, group, p, line, expr in wanted:
        if name not in values:
            die('no value for ' + name)
        v = values[name]
        if name == 'SPARSE_LCN':
            v &= 0xFFFFFFFF
        add(name, group, '0x%X' % v, 'linux', p, line, 'define', expr)

    # ntfs-3g
    inc = os.path.join(roots['ntfs-3g'], 'include/ntfs-3g')
    main3 = os.path.join(inc, '__probe.c')
    g = Unit(main3, [(main3, PRE_3G + '#include "layout.h"\n#include "logfile.h"\n')],
             ['--target=x86_64-linux-gnu', '-I' + inc, '-ferror-limit=0'])
    t3 = {p: strip_comments(src[p]) for p in (L1, L2)}
    s3 = {n: b for p in t3 for n, b in blocks(t3[p], 'struct')}
    e3 = {n: b for p in t3 for n, b in blocks(t3[p], 'enum')}
    for name in STRUCTS_3G:
        if name not in g.structs or name not in s3:
            die('ntfs-3g struct %s missing' % name)
        nstructs_t += 1
        nstructs_c += 1
        item = 'ntfs-3g:' + name
        got = emit_struct(g, name, item, 'ntfs-3g', SNOTES.get(item, ''))
        want = text_field_count(s3[name])
        if got != want:
            die('field count %s: libclang %d, text %d' % (name, got, want))
        nfields_c += got
        nfields_t += want
    have = {}
    for r in rows:
        if r[5] in ('define', 'libclang') and r[2].startswith('0x'):
            have.setdefault(r[1], set()).add(int(r[2], 16))
    for ename, group in ENUMS_3G.items():
        if ename not in g.enums or ename not in e3:
            die('ntfs-3g enum %s missing' % ename)
        emit_enum(g, ename, group, e3[ename], 'ntfs-3g', 'ntfs-3g:', have.get(group, set()), 'value not in ntfs3;')

    keys = [r[3] for r in rows]
    if len(keys) != len(set(keys)):
        die('duplicate keys: %s' % sorted({k for k in keys if keys.count(k) > 1})[:5])
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
        for r in rows:
            f.write('\t'.join(r) + '\n')
    nf = sum(1 for r in rows if not r[2].startswith('0x'))
    print('OK rows=%d field_rows=%d const_rows=%d | self-check libclang/text: structs %d/%d fields %d/%d '
          'enumerators %d/%d; defines %d=%d listed+%d excluded' %
          (len(rows), nf, len(rows) - nf, nstructs_c, nstructs_t, nfields_c, nfields_t, nenum_c, nenum_t,
           len(defines), len(wanted), excluded))

if __name__ == '__main__':
    main()
