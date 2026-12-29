"""Struct fields of the MBR, GPT and APM structures -> struct-fields.tsv (libclang).
Run:  python -I struct_fields.py [--src-root DIR] --out FILE [--at-tag linux=TAG]
Needs the libclang package and the pinned sources (CORPUS_SRC or --src-root).
value = OFFSET:SIZE in bytes (bit fields: covering bytes, bit position in notes).
Self-check: field count per struct by a text scan must equal libclang's; known struct sizes must match."""
import argparse, os, re, subprocess, sys
import clang.cindex as ci

PINS = {'linux': 'v7.3', 'util-linux': 'v2.42.4', 'edk2': 'edk2-stable202611', 'IOStorageFamily': 'IOStorageFamily-337.100.1',
        'pdisk': 'pdisk-10', 'freebsd-src': 'release-15.2.0'}
# (tree, path, {struct: expected size or None}, old-tag path or None when not present before the pin)
FILES = [
 ('linux', 'include/linux/msdos_partition.h', {'msdos_partition': 16}, None),
 ('linux', 'block/partitions/efi.h', {'gpt_header': 92, 'gpt_entry_attributes': 8, 'gpt_entry': 128, 'gpt_mbr_record': 16, 'legacy_mbr': 512}, 'fs/partitions/efi.h'),
 ('linux', 'block/partitions/mac.h', {'mac_partition': None, 'mac_driver_desc': None}, 'fs/partitions/mac.h'),
 ('util-linux', 'include/pt-mbr.h', {'dos_partition': 16}, ''),
 ('util-linux', 'libfdisk/src/gpt.c', {'gpt_guid': 16, 'gpt_entry': 128, 'gpt_header': None, 'gpt_record': 16, 'gpt_legacy_mbr': 512}, ''),
 ('edk2', 'MdePkg/Include/Uefi/UefiGpt.h', {'EFI_PARTITION_TABLE_HEADER': 92, 'EFI_PARTITION_ENTRY': 128}, ''),
 ('edk2', 'MdePkg/Include/IndustryStandard/Mbr.h', {'MBR_PARTITION_RECORD': 16, 'MASTER_BOOT_RECORD': 512}, ''),
 ('IOStorageFamily', 'IOApplePartitionScheme.h', {'DPME': 512, 'DDMap': 8, 'Block0': 512}, ''),
 ('IOStorageFamily', 'IOFDiskPartitionScheme.h', {'fdisk_part': 16, 'disk_blk0': 512}, ''),
 ('IOStorageFamily', 'IOGUIDPartitionScheme.h', {'gpt_hdr': None, 'gpt_ent': 128}, ''),
 ('pdisk', 'dpme.h', {'Block0': 512, 'DDMap': 8, 'dpme': 512}, ''),
 ('freebsd-src', 'sys/sys/disk/gpt.h', {'gpt_uuid': 16, 'gpt_hdr': None, 'gpt_ent': 128}, ''),
 ('freebsd-src', 'sys/sys/disk/mbr.h', {'dos_partition': 16}, ''),
 ('freebsd-src', 'sys/sys/disk/apm.h', {'apm_ddr': 8, 'apm_ent': None}, ''),
]
PRELUDE = r'''
typedef unsigned char u8, UINT8, uint8_t, __u8; typedef unsigned short u16, UINT16, uint16_t, UInt16, __le16, __be16, CHAR16, efi_char16_t;
struct partition { u8 old_tag_genhd[16]; };
typedef unsigned int u32, UINT32, uint32_t, UInt32, __le32, __be32; typedef unsigned long long u64, UINT64, uint64_t, __le64, __be64, EFI_LBA;
typedef unsigned char UInt8; typedef unsigned char uuid_t[16];
typedef struct { u8 b[16]; } efi_guid_t; typedef efi_guid_t EFI_GUID;
typedef struct { UINT64 Signature; UINT32 Revision, HeaderSize, CRC32, Reserved; } EFI_TABLE_HEADER;
#define __packed __attribute__((packed))
struct gpt_uuid; typedef struct gpt_uuid gpt_uuid_t;
'''

def strip_comments(t):
    return re.sub(r'/\*.*?\*/|//[^\n]*', lambda m: re.sub(r'[^\n]', ' ', m.group()), t, flags=re.S)

def blocks(t):
    for m in re.finditer(r'\b(typedef\s+)?struct\b\s*(\w*)\s*\{', t):
        d, i = 0, m.end() - 1
        while True:
            d += {'{': 1, '}': -1}.get(t[i], 0)
            if d == 0: break
            i += 1
        end = t.index(';', i)
        tail = re.sub(r'__attribute__\s*\(\(.*?\)\)|__packed', '', t[i + 1:end]).strip()
        name = (tail if m.group(1) else '') or m.group(2)
        yield name, m.start(), end + 1, t[m.end():i]

def count_text(body):
    body = re.sub(r'(?ms)^[ \t]*#if 0\b.*?^[ \t]*#endif', '', body)
    body = re.sub(r'(?m)^[ \t]*#.*$', '', body)
    return sum(s.count(',') + 1 for s in body.split(';') if s.strip())

def read(root, tree, path, tag, oldpath):
    if tag == PINS[tree]:
        p = os.path.join(root, tree, tag, path)
        if not os.path.isfile(p): sys.exit('missing input ' + p)
        return open(p, encoding='utf-8', errors='replace').read(), path
    if oldpath is None: return None, path
    r = subprocess.run(['git', '-C', os.path.join(root, tree, PINS[tree]), 'show', f'{tag}:{oldpath}'], capture_output=True)
    if r.returncode: sys.exit(f'git show {tag}:{oldpath} failed')
    return r.stdout.decode('utf-8', 'replace'), oldpath

def main():
    a = argparse.ArgumentParser()
    a.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    a.add_argument('--out', required=True); a.add_argument('--at-tag', default='')
    a = a.parse_args()
    tags = dict(PINS); tags.update(x.split('=') for x in a.at_tag.split(',') if x)
    rows, n_text, n_clang, bad = [], 0, 0, []
    for tree, path, structs, old in FILES:
        pre = '' if tree == 'linux' else tree + ':'
        raw, rpath = read(a.src_root, tree, path, tags[tree], old)
        if raw is None:
            for s in structs: rows.append((pre + s, '-', '-', f'{tree}:{path}:0', 'libclang', f'not present at {tags[tree]}'))
            continue
        t = strip_comments(raw)
        found = {n: (s, e, b) for n, s, e, b in blocks(t) if n in structs}
        if set(found) != set(structs):
            if tags[tree] == PINS[tree]: sys.exit(f'{tree}:{rpath}: structs not found {set(structs) - set(found)}')
            for s in set(structs) - set(found): rows.append((pre + s, '-', '-', f'{tree}:{rpath}:0', 'libclang', f'not present at {tags[tree]}'))
            structs = {k: v for k, v in structs.items() if k in found}
        keep, cont, pos = [], False, 0
        for line in t.split('\n'):
            d = cont or re.match(r'\s*#\s*(define|pragma)', line)
            inside = any(s < pos + len(line) + 1 and pos < e for s, e, _ in found.values())
            keep.append(line if (d or inside) else '')
            cont = bool(d) and line.rstrip().endswith('\\')
            pos += len(line) + 1
        src = PRELUDE + '\n'.join(keep)
        offset = PRELUDE.count('\n')
        tu = ci.Index.create().parse('u.c', args=['-target', 'x86_64-linux-gnu', '-w'], unsaved_files=[('u.c', src)])
        err = [str(d) for d in tu.diagnostics if d.severity >= 3]
        if err: sys.exit(f'{tree}:{rpath}: parse failed: {err[:3]}')
        first = {}
        for c in tu.cursor.walk_preorder():
            if c.kind in (ci.CursorKind.STRUCT_DECL,) and c.is_definition() or c.kind == ci.CursorKind.TYPEDEF_DECL:
                ty = c.type.get_canonical()
                if c.spelling in structs and ty.kind == ci.TypeKind.RECORD: first.setdefault(c.spelling, ty)
        for s, size in structs.items():
            if s not in first: sys.exit(f'{tree}:{rpath}: libclang lacks {s}')
            ty = first[s]
            if size and tags[tree] == PINS[tree] and ty.get_size() != size: bad.append(f'{tree}:{s} size {ty.get_size()} != {size}')
            fields = list(ty.get_fields())
            n_clang += len(fields); n_text += count_text(found[s][2])
            if len(fields) != count_text(found[s][2]): bad.append(f'{tree}:{s} fields {len(fields)} != text {count_text(found[s][2])}')
            for f in fields:
                bit = ty.get_offset(f.spelling)
                note = f'struct size {ty.get_size()}; type {f.type.spelling}'
                if f.is_bitfield():
                    w = f.get_bitfield_width()
                    val = f'{bit // 8}:{(bit + w - 1) // 8 - bit // 8 + 1}'; note += f'; bit {bit} width {w}'
                else:
                    val = f'{bit // 8}:{f.type.get_size()}'
                if f.type.spelling == 'EFI_TABLE_HEADER': note += '; EFI_TABLE_HEADER is not in the pinned sources: layout from the script prelude'
                # physical line in the in-memory unit, minus the prelude
                rows.append((pre + s, f.spelling, val, f'{tree}:{rpath}:{f.location.line - offset}', 'libclang', note))
    if bad: sys.exit('self-check failed: ' + '; '.join(bad))
    keys = [f'{r[0]}|{r[1]}|{r[2]}' for r in rows]
    if len(set(keys)) != len(keys): sys.exit('duplicate keys')
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
        for r, k in zip(rows, keys): f.write('\t'.join((r[0], r[1], r[2], k) + r[3:]) + '\n')
    print(f'struct-fields rows={len(rows)} libclang={n_clang} text={n_text} self-check ok')
main()
