"""constants.tsv (signatures, MBR types, boot flag, GPT attributes, revisions, limits, APM status and types) and
spec-rules.tsv (must/shall/should/may sentences of the three document sources).
Run:  python -I lists.py [--src-root DIR] --out-dir LISTS_DIR [--at-tag linux=TAG]   (writes on-disk/constants.tsv, invariant/spec-rules.tsv)
Needs the pinned sources and git (old tags, and include/linux/blkdev.h which is outside the sparse checkout).
A missing constant or pattern at the pinned tag is an error. Self-check: pattern families are counted again by plain text scan."""
import argparse, os, re, subprocess, sys

PINS = {'linux': 'v7.3', 'util-linux': 'v2.42.4', 'edk2': 'edk2-stable202611', 'IOStorageFamily': 'IOStorageFamily-337.100.1',
        'pdisk': 'pdisk-10', 'freebsd-src': 'release-15.2.0', 'efi-spec': '1.10', 'ms-disks': '2009-10-08', 'inside-macintosh-devices': '1994'}
OLD = {'block/partitions/': 'fs/partitions/', 'include/linux/msdos_partition.h': None, 'include/linux/blkdev.h': None}
EFI, MAC, MSD = 'block/partitions/efi.h', 'block/partitions/mac.h', 'block/partitions/msdos.c'
MP, UM, UG = 'include/linux/msdos_partition.h', 'include/pt-mbr.h', 'libfdisk/src/gpt.c'
MBR, UEFI = 'MdePkg/Include/IndustryStandard/Mbr.h', 'MdePkg/Include/Uefi/UefiGpt.h'
AP, FD, GP = 'IOApplePartitionScheme.h', 'IOFDiskPartitionScheme.h', 'IOGUIDPartitionScheme.h'
FG, FM, FA = 'sys/sys/disk/gpt.h', 'sys/sys/disk/mbr.h', 'sys/sys/disk/apm.h'
# names defined by #define or in an enum
NAMES = [
 ('linux', MP, 'signatures', 'MSDOS_LABEL_MAGIC'), ('linux', EFI, 'signatures', 'MSDOS_MBR_SIGNATURE GPT_HEADER_SIGNATURE'),
 ('linux', MSD, 'signatures', 'MSDOS_LABEL_MAGIC1 MSDOS_LABEL_MAGIC2 AIX_LABEL_MAGIC1 AIX_LABEL_MAGIC2 AIX_LABEL_MAGIC3 AIX_LABEL_MAGIC4'),
 ('linux', MAC, 'signatures', 'MAC_PARTITION_MAGIC MAC_DRIVER_MAGIC'),
 ('linux', MP, 'mbr-type', 'DOS_EXTENDED_PARTITION LINUX_EXTENDED_PARTITION WIN98_EXTENDED_PARTITION'),
 ('linux', EFI, 'mbr-type', 'EFI_PMBR_OSTYPE_EFI EFI_PMBR_OSTYPE_EFI_GPT'),
 ('linux', EFI, 'pmbr-kind', 'GPT_MBR_PROTECTIVE GPT_MBR_HYBRID'),
 ('linux', EFI, 'revision', 'GPT_HEADER_REVISION_V1'), ('linux', EFI, 'limits', 'GPT_PRIMARY_PARTITION_TABLE_LBA'),
 ('linux', 'include/linux/blkdev.h', 'limits', 'DISK_MAX_PARTS'),
 ('linux', MAC, 'apm-status', 'MAC_STATUS_BOOTABLE'), ('linux', MAC, 'apm-type', 'APPLE_AUX_TYPE'),
 ('util-linux', UG, 'signatures', 'GPT_HEADER_SIGNATURE MSDOS_MBR_SIGNATURE'),
 ('util-linux', UM, 'mbr-type', 'MBR_EMPTY_PARTITION MBR_DOS_EXTENDED_PARTITION MBR_W95_EXTENDED_PARTITION MBR_LINUX_EXTENDED_PARTITION MBR_GPT_PARTITION MBR_EFI_SYSTEM_PARTITION'),
 ('util-linux', UG, 'mbr-type', 'EFI_PMBR_OSTYPE'), ('util-linux', UG, 'pmbr-kind', 'GPT_MBR_PROTECTIVE GPT_MBR_HYBRID'),
 ('util-linux', UG, 'revision', 'GPT_HEADER_REVISION_V1_02 GPT_HEADER_REVISION_V1_00 GPT_HEADER_REVISION_V0_99'),
 ('util-linux', UG, 'gpt-attr', 'GPT_ATTRBIT_REQ GPT_ATTRBIT_NOBLOCK GPT_ATTRBIT_LEGACY GPT_ATTRBIT_GUID_FIRST GPT_ATTRBIT_GUID_COUNT GPT_ATTRSTR_REQ GPT_ATTRSTR_REQ_TYPO GPT_ATTRSTR_NOBLOCK GPT_ATTRSTR_LEGACY'),
 ('util-linux', UG, 'limits', 'GPT_HEADER_MINSZ GPT_PMBR_LBA GPT_PRIMARY_PARTITION_TABLE_LBA GPT_PART_NAME_LEN GPT_NPARTITIONS GPT_NPARTITIONS_MAX'),
 ('util-linux', 'libfdisk/src/fdiskP.h', 'limits', 'FDISK_GPT_NPARTITIONS_DEFAULT'),
 ('util-linux', UM, 'limits', 'MBR_PT_OFFSET MBR_PT_BOOTBITS_SIZE'),
 ('edk2', MBR, 'signatures', 'MBR_SIGNATURE'), ('edk2', UEFI, 'signatures', 'EFI_PTAB_HEADER_ID'),
 ('edk2', MBR, 'mbr-type', 'EXTENDED_DOS_PARTITION EXTENDED_WINDOWS_PARTITION PMBR_GPT_PARTITION EFI_PARTITION'),
 ('edk2', MBR, 'limits', 'MAX_MBR_PARTITIONS MBR_SIZE'), ('edk2', UEFI, 'limits', 'PRIMARY_PART_HEADER_LBA EFI_GPT_PART_ENTRY_MIN_SIZE'),
 ('IOStorageFamily', AP, 'signatures', 'BLOCK0_SIGNATURE DPME_SIGNATURE'), ('IOStorageFamily', FD, 'signatures', 'DISK_SIGNATURE'),
 ('IOStorageFamily', GP, 'signatures', 'GPT_HDR_SIG'), ('IOStorageFamily', GP, 'revision', 'GPT_HDR_REVISION'),
 ('IOStorageFamily', GP, 'gpt-attr', 'GPT_ENT_ATTR_PLATFORM'),
 ('IOStorageFamily', FD, 'limits', 'DISK_BOOTSZ DISK_NPART'), ('IOStorageFamily', AP, 'limits', 'DPISTRLEN'),
 ('IOStorageFamily', AP, 'apm-status', ' '.join('DPME_FLAGS_' + n for n in 'VALID ALLOCATED IN_USE BOOTABLE READABLE WRITABLE OS_PIC_CODE OS_SPECIFIC_2 OS_SPECIFIC_1 RESERVED_2'.split())),
 ('pdisk', 'dpme.h', 'signatures', 'BLOCK0_SIGNATURE DPME_SIGNATURE'), ('pdisk', 'dpme.h', 'limits', 'DPISTRLEN'),
 ('pdisk', 'partition_map.c', 'apm-type', 'kFreeType kMapType kUnixType kHFSType kPatchType'),
 ('freebsd-src', FM, 'signatures', 'DOSMAGIC'), ('freebsd-src', FA, 'signatures', 'APM_DDR_SIG APM_ENT_SIG'), ('freebsd-src', FG, 'signatures', 'GPT_HDR_SIG'),
 ('freebsd-src', FM, 'mbr-type', 'DOSPTYP_EXT DOSPTYP_EXTLBA DOSPTYP_PMBR DOSPTYP_EFI'),
 ('freebsd-src', FG, 'revision', 'GPT_HDR_REVISION'),
 ('freebsd-src', FG, 'gpt-attr', 'GPT_ENT_ATTR_PLATFORM GPT_ENT_ATTR_BOOTME GPT_ENT_ATTR_BOOTONCE GPT_ENT_ATTR_BOOTFAILED'),
 ('freebsd-src', FM, 'limits', 'DOSBBSECTOR DOSDSNOFF DOSPARTOFF DOSPARTSIZE NDOSPART DOSMAGICOFFSET'),
 ('freebsd-src', FG, 'limits', 'GPT_MIN_RESERVED'), ('freebsd-src', FA, 'limits', 'APM_ENT_NAMELEN APM_ENT_TYPELEN'),
 ('freebsd-src', FA, 'apm-type', 'APM_ENT_TYPE_SELF APM_ENT_TYPE_UNUSED APM_ENT_TYPE_APPLE_BOOT APM_ENT_TYPE_APPLE_HFS APM_ENT_TYPE_APPLE_UFS'),
]
# literals in code: (tree, path, group, item, value or None = group 1 of the regex, regex, every match)
CODE = [
 ('linux', MSD, 'boot-flag', 'boot_ind valid values', '0x00,0x80', r'boot_ind != 0 && p->boot_ind != 0x80'),
 ('linux', MP, 'boot-flag', 'boot_ind active', '0x80', r'0x80 - active'),
 ('linux', 'block/partitions/mac.c', 'apm-type', 'Linux_RAID', 'Linux_RAID', r'"Linux_RAID"'),
 ('linux', 'block/partitions/mac.c', 'apm-type', 'Linux prefix', 'Linux', r'strncasecmp\(part->type, "Linux", 5\)'),
 ('linux', 'block/partitions/mac.c', 'apm-type', 'Linux_swap', 'Linux_swap', r'"Linux_swap"'),
 ('linux', 'block/partitions/efi.c', 'limits', 'entry array size maximum', 'KMALLOC_MAX_SIZE', r'pt_size > KMALLOC_MAX_SIZE'),
 ('IOStorageFamily', 'IOFDiskPartitionScheme.cpp', 'mbr-type', 'extended types', '0x05,0x0f,0x85', r'partition->systid == 0x05 \|\|'),
 ('IOStorageFamily', 'IOApplePartitionScheme.cpp', 'apm-type', None, None, r'strncmp\(\s*\w+->dpme_type, "(Apple_[^"]*)"'),
]
OTHER = [('util-linux', 'include/pt-mbr-partnames.h', 'mbr-type', 'other types', 'name table'),
         ('util-linux', 'include/pt-gpt-partnames.h', 'gpt-type', 'other types', 'name table (type GUIDs)'),
         ('freebsd-src', FA, 'apm-type', 'other types', 'type name defines')]

def main():
    a = argparse.ArgumentParser()
    a.add_argument('--src-root', default=os.environ.get('CORPUS_SRC') or os.path.expanduser('~/.cache/corpus-src'))
    a.add_argument('--out-dir', required=True); a.add_argument('--at-tag', default='')
    a = a.parse_args()
    tags = dict(PINS); tags.update(x.split('=') for x in a.at_tag.split(',') if x)
    cache = {}
    def read(tree, path):
        if (tree, path) in cache: return cache[tree, path]
        tag, rpath = tags[tree], path
        f = os.path.join(a.src_root, tree, tag, path)
        if tag == PINS[tree] and os.path.isfile(f):
            text = open(f, encoding='utf-8', errors='replace').read()
        else:
            if tag != PINS[tree]:
                if path in OLD: rpath = OLD[path]
                elif path.startswith('block/partitions/'): rpath = 'fs/partitions/' + path.split('/')[-1]
            if rpath is None: cache[tree, path] = (None, path); return cache[tree, path]
            r = subprocess.run(['git', '-C', os.path.join(a.src_root, tree, PINS[tree]), 'show', f'{tag}:{rpath}'], capture_output=True)
            if r.returncode: sys.exit(f'missing input {tree}:{tag}:{rpath}')
            text = r.stdout.decode('utf-8', 'replace')
        cache[tree, path] = (text, rpath); return cache[tree, path]
    nocomment = lambda t: re.sub(r'/\*.*?\*/|//[^\n]*', lambda m: re.sub(r'[^\n]', ' ', m.group()), t, flags=re.S)
    line = lambda t, pos: t.count('\n', 0, pos) + 1

    env = {}
    def evaluate(tree, expr):
        e = expr.strip()
        if e.startswith('"'): return e.strip('"')
        m = re.match(r'SIGNATURE_64\s*\((.*)\)$', e)
        if m:
            return hex(int.from_bytes(bytes(c.strip().strip("'").encode()[0] if c.strip() != "' '" else 32 for c in m.group(1).split(',')), 'little'))
        e = e.replace('sizeof(uint16_t)', '2').replace('sizeof(struct gpt_entry)', '128').replace('(size_t)', '')
        e = re.sub(r'\b(0x[0-9a-fA-F]+|\d+)(ULL|LL|UL|U|L)\b', r'\1', e).replace('/', '//')
        names = set(re.findall(r'\b[A-Za-z_]\w*', re.sub(r'\b0x[0-9a-fA-F]+', '', e)))
        for n in names:
            if (tree, n) not in env: sys.exit(f'cannot evaluate {expr!r}: {n}')
            e = re.sub(rf'\b{n}\b', str(env[tree, n]), e)
        v = eval(e, {'__builtins__': {}})
        return hex(v) if re.search(r'0x|<<', expr) else str(v)

    rows = []
    # evaluate FDISK default first: gpt.c refers to it
    for tree, path, group, names in sorted(NAMES, key=lambda x: 'fdiskP' not in x[1]):
        text, rpath = read(tree, path)
        pre = '' if tree == 'linux' else tree + ':'
        for n in names.split():
            m = None
            if text is not None:
                t = nocomment(text)
                for pat, how in ((rf'(?m)^[ \t]*#[ \t]*define[ \t]+{n}[ \t]+([^\n]+)', 'define'),
                                 (rf'(?m)^[ \t]*{n}[ \t]*=[ \t]*([^,\n]+)', 'table'),
                                 (rf'(?m)^const char \*\s*{n}\s*=\s*([^;]+)', 'table')):
                    m = re.search(pat, t)
                    if m: break
            if not m:
                if tags[tree] == PINS[tree]: sys.exit(f'{tree}:{path}: {n} not found')
                rows.append((n, pre + group, '-', f'{tree}:{rpath or path}:0', 'define', f'not present at {tags[tree]}')); continue
            expr = m.group(1).strip()
            v = evaluate(tree, expr)
            if re.fullmatch(r'-?(0x[0-9a-fA-F]+|\d+)', v): env[tree, n] = int(v, 0)
            note = f'expr: {expr}'
            if group == 'gpt-attr' and n.startswith('GPT_ATTRBIT'): note += '; a bit number, not a mask'
            if n == 'DISK_MAX_PARTS': note += '; mac.c refuses map_count >= this; file is outside the sources.json paths, read by git show'
            rows.append((n, pre + group, v, f'{tree}:{rpath}:{line(t, m.start(1))}', how, note))
    for tree, path, group, item, value, rx in CODE:
        text, rpath = read(tree, path)
        pre = '' if tree == 'linux' else tree + ':'
        ms = list(re.finditer(rx, text)) if text is not None else []
        if not ms:
            if tags[tree] == PINS[tree]: sys.exit(f'{tree}:{path}: pattern {rx} not found')
            rows.append((item or rx, pre + group, '-', f'{tree}:{rpath or path}:0', 'code', f'not present at {tags[tree]}')); continue
        seen = set()
        for m in ms if item is None else ms[:1]:
            it, v = item or m.group(1), value or m.group(1)
            if it in seen: continue
            seen.add(it)
            rows.append((it, pre + group, v, f'{tree}:{rpath}:{line(text, m.start())}', 'code', 'literal in code'))
    # pdisk status bits are set through bit-field macros
    text, rpath = read('pdisk', 'dpme.h')
    bits = list(re.finditer(r'(?m)^#define\s+(dpme_\w+)_set\(p, v\)\s+bitfield_set\(&p->dpme_flags, (\d+), 1, v\)', text))
    for m in bits:
        rows.append((m.group(1), 'pdisk:apm-status', hex(1 << int(m.group(2))), f'pdisk:{rpath}:{line(text, m.start())}', 'define', f'bit {m.group(2)}'))
    for tree, path, group, item, note in OTHER:
        if read(tree, path)[0] is None: sys.exit('missing ' + path)
        rows.append((item, f'{tree}:{group}', '', f'{tree}:{path}:1', 'table', f'one row for all other types: {note}; not listed one by one'))

    # self-check: families counted by a plain line scan
    def scan(tree, path, rx): return sum(1 for l in read(tree, path)[0].split('\n') if re.match(rx, l))
    fams = [('DPME_FLAGS_', 'IOStorageFamily:apm-status', scan('IOStorageFamily', AP, r'#define DPME_FLAGS_')),
            ('GPT_ENT_ATTR_', 'freebsd-src:gpt-attr', scan('freebsd-src', FG, r'#define\s+GPT_ENT_ATTR_')),
            ('GPT_ATTR', 'util-linux:gpt-attr', scan('util-linux', UG, r'(#define\s+GPT_ATTRSTR_|\s+GPT_ATTRBIT_\w+\s*=)')),
            ('GPT_HEADER_REVISION', 'util-linux:revision', scan('util-linux', UG, r'#define GPT_HEADER_REVISION')),
            ('dpme_', 'pdisk:apm-status', scan('pdisk', 'dpme.h', r'#define\s+dpme_\w+_set\(')),
            ('AIX_LABEL_MAGIC', 'signatures', scan('linux', MSD, r'#define AIX_LABEL_MAGIC'))]
    chk = []
    for p, g, n in fams:
        got = sum(1 for r in rows if r[1] == g and r[0].startswith(p) and r[2] != '-')
        if tags['linux'] == PINS['linux'] or g != 'signatures':
            chk.append(f'{g}:{got}/{n}')
            if got != n: sys.exit(f'self-check: {g} {p} rows {got}, scan {n}')

    spec = []
    ELIDE = re.compile(r'^\s*(\d+-\d+\s+\d\d/\d\d/\d\d\s+Version.*|Version 1\.10\s+\d\d/\d\d/\d\d\s+\d+-\d+|Protocols\s+-+.*|CHAPTER 3|SCSI Manager|.*SCSI Manager\s+3-\d+|3-\d+\s.*)\s*$')
    DOCS = [('efi-spec', 'efi-1.10.txt', 16750, 17200), ('ms-disks', 'how-basic-disks-work.txt', 226, 1081),
            ('inside-macintosh-devices', 'scsi-manager.txt', 465, 660), ('inside-macintosh-devices', 'scsi-manager.txt', 1172, 1414)]
    n_scan = n_found = 0
    used = {}
    for tree, path, lo, hi in DOCS:
        lines = read(tree, path)[0].split('\n')[lo - 1:hi]
        paras, cur = [], []
        for no, l in enumerate(lines, lo):
            if ELIDE.match(l): continue
            if not l.strip() or l.startswith('#'):
                if cur: paras.append(cur); cur = []
            else: cur.append((no, l.strip()))
        if cur: paras.append(cur)
        for para in paras:
            joined, starts = '', []
            for no, l in para:
                starts.append((len(joined), no)); joined += l + ' '
            pos = 0
            for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])', joined):
                at = joined.index(s, pos); pos = at + len(s)
                kw = re.findall(r'(?i)\b(must|shall|should|may)\b', s)
                n_found += len(kw)
                if not kw: continue
                no = [n for o, n in starts if o <= at][-1]
                if tree == 'efi-spec': g = 'mbr' if 17104 <= no < 17180 else 'gpt'
                elif tree == 'inside-macintosh-devices': g = 'apm'
                elif no < 310: g = 'gpt' if 'GPT' in s and 'MBR' not in s else 'mbr'
                else: g = 'gpt' if 770 <= no or 655 <= no < 665 else 'mbr'
                item = f'{path}:{no}'
                used[item] = used.get(item, 0) + 1
                if used[item] > 1: item += f'#{used[item]}'
                note = re.sub(r'\s+', ' ', s).strip()
                if tree == 'efi-spec' and 17075 <= no < 17104: note = '[El Torito section, not a partition table] ' + note
                spec.append((item, g, kw[0].lower(), f'{tree}:{path}:{no}', 'table', note))
        n_scan += sum(len(re.findall(r'(?i)\b(must|shall|should|may)\b', l)) for l in lines if not ELIDE.match(l))
    if n_scan != n_found: sys.exit(f'self-check: keywords in sentences {n_found}, in lines {n_scan}')

    for sub, name, data in (('on-disk', 'constants.tsv', rows), ('invariant', 'spec-rules.tsv', spec)):
        keys = [f'{r[0]}|{r[1]}|{r[2]}' for r in data]
        dup = {k for k in keys if keys.count(k) > 1}
        if dup: sys.exit(f'{name}: duplicate keys {dup}')
        os.makedirs(os.path.join(a.out_dir, sub), exist_ok=True)
        with open(os.path.join(a.out_dir, sub, name), 'w', encoding='utf-8', newline='\n') as f:
            f.write('item\tgroup\tvalue\tkey\tref\thow\tnotes\n')
            for r, k in zip(data, keys): f.write('\t'.join((r[0], r[1], r[2], k) + r[3:]) + '\n')
    by = lambda d: ' '.join(f'{g}={sum(r[1] == g for r in d)}' for g in sorted({r[1] for r in d}))
    print(f'constants={len(rows)} spec-rules={len(spec)} ({by(spec)}) self-check ok {" ".join(chk)} keywords {n_found}/{n_scan}')
    print(by(rows))
main()
