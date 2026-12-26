"""SQUASHFS-EXPORT: the export (NFS lookup) table."""
from buildcheck import route

NONE64 = 0xFFFFFFFFFFFFFFFF
EXPORTABLE = 0x80


def u64(img, pos):
    return int.from_bytes(img.raw(pos, 8), 'little')


def refs(img):
    """inode number -> 64-bit reference of the inode, from the inode table walk."""
    return {i.inode_number: i.ref[0] << 16 | i.ref[1] for i in img.inodes}


def table(ctx, img, count=None):
    """An export table: flag, one entry per inode number holding its reference, exact index length before the id table."""
    ctx.need('lookup_table_start is not -1', True, img.sb.lookup_table_start != NONE64)
    ctx.check('lookup_table_start (offset, size)', (88, 8), img.sb.layout['lookup_table_start'])
    ctx.check('superblock flag 0x0080', EXPORTABLE, img.sb.flags & EXPORTABLE)
    n = img.sb.inodes
    if count is not None:
        ctx.check('superblock inodes', count, n)
    ctx.check('inode numbers are 1..inodes', list(range(1, n + 1)), sorted(i.inode_number for i in img.inodes))
    ctx.check('entries', n, len(img.export.entries))
    want = refs(img)
    ctx.check('entry k is the reference of inode number k', [want.get(k) for k in range(1, n + 1)],
              [e.ref for e in img.export.entries])
    words = (n * 8 + 8191) // 8192
    ctx.check('index words', words, len(img.export.words))
    ctx.check('next_table (id_table[0]) - lookup_table_start', 8 * words, img.ids.words[0] - img.sb.lookup_table_start)
    ctx.check('the root entry equals root_inode', img.sb.root_inode, img.export.entries[img.root.inode_number - 1].ref)
    ctx.unchecked('mount, and lookup by NFS handle')


def small(ctx, where='src'):
    ctx.file(f'{where}/a', ctx.text(300, 'a'))
    ctx.file(f'{where}/b', ctx.text(400, 'b'))
    ctx.file(f'{where}/d/c', ctx.text(500, 'c'))
    ctx.symlink(f'{where}/l', 'a')


def tar_src(ctx):
    ctx.run('tar', '-C', 'src', '-cf', 'in.tar', '.')


# ---------------------------------------------------------------- present, absent

@route('SQUASHFS-EXPORT-001', 0)
def present_mksquashfs(ctx):
    small(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports')
    table(ctx, ctx.image(), 6)


@route('SQUASHFS-EXPORT-001', 1)
def present_sqfstar(ctx):
    small(ctx)
    tar_src(ctx)
    ctx.run('sqfstar', '-exports', 'out.sqfs', stdin='in.tar')
    table(ctx, ctx.image(), 6)


@route('SQUASHFS-EXPORT-001', 2)
def present_gensquashfs(ctx):
    small(ctx)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs', '--exportable')
    table(ctx, ctx.image(), 6)


@route('SQUASHFS-EXPORT-001', 3)
def present_tar2sqfs(ctx):
    small(ctx)
    tar_src(ctx)
    ctx.run('tar2sqfs', '--exportable', 'out.sqfs', stdin='in.tar')
    table(ctx, ctx.image(), 6)


def absent(ctx):
    img = ctx.image()
    ctx.check('lookup_table_start', NONE64, img.sb.lookup_table_start)
    ctx.check('superblock flag 0x0080', 0, img.sb.flags & EXPORTABLE)
    ctx.check('the tree is there', [b'a', b'b', b'd', b'l'], img.dir(img.root).names)
    ctx.unchecked('the mount sets no export ops')


@route('SQUASHFS-EXPORT-002', 0)
def absent_mksquashfs(ctx):
    small(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-no-exports')
    absent(ctx)


@route('SQUASHFS-EXPORT-002', 1)
def absent_sqfstar(ctx):
    small(ctx)
    tar_src(ctx)
    ctx.run('sqfstar', 'out.sqfs', stdin='in.tar')
    absent(ctx)


@route('SQUASHFS-EXPORT-002', 2)
def absent_gensquashfs(ctx):
    small(ctx)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs')
    absent(ctx)


@route('SQUASHFS-EXPORT-002', 3)
def absent_tar2sqfs(ctx):
    small(ctx)
    tar_src(ctx)
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    absent(ctx)


# ---------------------------------------------------------------- sizes

def empties(ctx, n):
    ctx.mkdir('src')
    for i in range(n):
        ctx.file(f'src/f{i:04d}')


def build(ctx, tool, *extra, out='out.sqfs'):
    if tool == 'mksquashfs':
        ctx.run('mksquashfs', 'src', out, '-noappend', '-exports', *extra)
    else:
        ctx.run('gensquashfs', '-D', 'src', out, '--exportable', *extra)
    return ctx.image(out)


def payloads(img):
    return [len(b.data) for b in img.export.stream.blocks]


def one_inode(ctx, tool):
    ctx.mkdir('src')
    img = build(ctx, tool)
    table(ctx, img, 1)
    ctx.check('inodes field (offset, size)', (4, 4), img.sb.layout['inodes'])
    ctx.check('the entry is root_inode', [img.sb.root_inode], [e.ref for e in img.export.entries])
    b = img.export.stream.blocks[0]
    ctx.check('block header', 0x8008, b.hdr)
    ctx.check('block bytes with header', 10, b.end - b.pos)
    ctx.check('lookup_table_start + 8 == id_table[0]', img.ids.words[0], img.sb.lookup_table_start + 8)


@route('SQUASHFS-EXPORT-003', 0)
def one_mksquashfs(ctx):
    one_inode(ctx, 'mksquashfs')


@route('SQUASHFS-EXPORT-003', 1)
def one_gensquashfs(ctx):
    one_inode(ctx, 'gensquashfs')


def full_block(ctx, tool):
    empties(ctx, 1023)
    img = build(ctx, tool)
    table(ctx, img, 1024)
    ctx.check('index words', 1, len(img.export.words))
    ctx.check('block payloads', [8192], payloads(img))
    ctx.check('next_table - lookup_table_start', 8, img.ids.words[0] - img.sb.lookup_table_start)


@route('SQUASHFS-EXPORT-004', 0)
def full_mksquashfs(ctx):
    full_block(ctx, 'mksquashfs')
    img = build(ctx, 'mksquashfs', '-noI', out='raw.sqfs')
    ctx.check('notes, -noI: stored bytes of the block', 8194, img.export.stream.blocks[0].end - img.export.words[0])
    ctx.check('notes, -noI: lookup_table_start - word 0', 8194, img.sb.lookup_table_start - img.export.words[0])


@route('SQUASHFS-EXPORT-004', 1)
def full_gensquashfs(ctx):
    full_block(ctx, 'gensquashfs')


def two_blocks(ctx, tool):
    empties(ctx, 1024)
    img = build(ctx, tool)
    table(ctx, img, 1025)
    ctx.check('block payloads', [8192, 8], payloads(img))
    ctx.check('index words', 2, len(img.export.words))
    ctx.check('next_table - lookup_table_start', 16, img.ids.words[0] - img.sb.lookup_table_start)
    step = img.export.words[1] - img.export.words[0]
    ctx.expect('0 < word 1 - word 0 <= 8194', 0 < step <= 8194, step)


@route('SQUASHFS-EXPORT-005', 0)
def two_mksquashfs(ctx):
    two_blocks(ctx, 'mksquashfs')
    img = build(ctx, 'mksquashfs', '-noI', out='raw.sqfs')
    ctx.check('notes, -noI: word 1 - word 0', 8194, img.export.words[1] - img.export.words[0])
    ctx.check('notes: the last block is raw 0x8008', 0x8008, img.export.stream.blocks[1].hdr)


@route('SQUASHFS-EXPORT-005', 1)
def two_gensquashfs(ctx):
    two_blocks(ctx, 'gensquashfs')


def many(ctx, tool):
    empties(ctx, 3000)
    img = build(ctx, tool)
    table(ctx, img, 3001)
    ctx.check('block payloads', [8192, 8192, 7624], payloads(img))
    ctx.check('index words', 3, len(img.export.words))
    ctx.check('next_table - lookup_table_start', 24, img.ids.words[0] - img.sb.lookup_table_start)
    ctx.check('words strictly increase', sorted(set(img.export.words)), img.export.words)


@route('SQUASHFS-EXPORT-006', 0)
def many_mksquashfs(ctx):
    many(ctx, 'mksquashfs')


@route('SQUASHFS-EXPORT-006', 1)
def many_gensquashfs(ctx):
    many(ctx, 'gensquashfs')


# ---------------------------------------------------------------- bound

def bound(ctx, img, xattrs):
    table(ctx, img)
    n = img.sb.inodes
    ctx.check('ceil(inodes*8/8192)*8 == id_table[0] - lookup_table_start', (n * 8 + 8191) // 8192 * 8,
              img.ids.words[0] - img.sb.lookup_table_start)
    ctx.check('fragment table, export, id order', True,
              img.fragments is not None and img.fragments.words[0] < img.sb.fragment_table_start
              <= img.export.words[0] < img.sb.lookup_table_start < img.ids.words[0] < img.sb.id_table_start)
    ctx.check('an xattr table is written', xattrs, img.xattrs is not None)
    if xattrs:
        ctx.expect('the xattr tables come after the id table',
                   img.sb.id_table_start + 8 <= img.xattrs.header.xattr_table_start < img.sb.xattr_id_table_start)


@route('SQUASHFS-EXPORT-007', 0)
def bound_mksquashfs(ctx):
    small(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports')
    bound(ctx, ctx.image(), False)


@route('SQUASHFS-EXPORT-007', 1)
def bound_gensquashfs(ctx):
    small(ctx)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs', '--exportable')
    bound(ctx, ctx.image(), False)


@route('SQUASHFS-EXPORT-007', 2)
def bound_xattr(ctx):
    small(ctx)
    ctx.attrs('src/a', xattrs={'user.k': 'v'})
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports')
    bound(ctx, ctx.image(), True)


# ---------------------------------------------------------------- entry values

@route('SQUASHFS-EXPORT-008', 0)
def entries_mksquashfs(ctx):
    empties(ctx, 1500)
    ctx.symlink('src/a', 'targetx')
    ctx.choice('one symlink a with a 7-byte target, sorted first: the file f0255 then starts at block offset 8191')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports', '-noI')
    img = ctx.image()
    table(ctx, img, 1502)
    e = [x.ref for x in img.export.entries]
    ctx.check('every block part is a multiple of 8194', [], [x >> 16 for x in e if (x >> 16) % 8194][:5])
    ctx.expect('an entry has offset 8191', any(x & 0xFFFF == 8191 for x in e), max(x & 0xFFFF for x in e))
    ctx.expect('offsets are within 0..8191', all(x & 0xFFFF <= 8191 for x in e), '')
    ctx.check('the root has the highest number', 1502, img.root.inode_number)
    ctx.check('the last entry equals root_inode', img.sb.root_inode, e[-1])
    ctx.check('root_inode (offset, size)', (32, 8), img.sb.layout['root_inode'])


@route('SQUASHFS-EXPORT-008', 1)
def entries_gensquashfs(ctx):
    empties(ctx, 1500)
    ctx.symlink('src/a', 'targetx')
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs', '--exportable')
    table(ctx, ctx.image(), 1502)


# ---------------------------------------------------------------- storage

def storage(ctx, tool, compressed, *extra):
    empties(ctx, 600)
    img = build(ctx, tool, *extra)
    table(ctx, img, 601)
    got = [b.compressed for b in img.export.stream.blocks]
    if compressed is None:
        ctx.note(f'export blocks compressed: {got}')
    else:
        ctx.check('export blocks compressed (header bit 15 clear)', [compressed], got)


@route('SQUASHFS-EXPORT-009', 0)
def compressed_mksquashfs(ctx):
    storage(ctx, 'mksquashfs', True)


@route('SQUASHFS-EXPORT-009', 1)
def stored_mksquashfs(ctx):
    storage(ctx, 'mksquashfs', False, '-noI')
    img = ctx.image()
    ctx.check('header is 0x8000 | length', 0x8000 | 601 * 8, img.export.stream.blocks[0].hdr)
    ctx.check('flag bit 0 (uncompressed inodes)', 1, img.sb.flags & 1)


@route('SQUASHFS-EXPORT-009', 2)
def either_gensquashfs(ctx):
    storage(ctx, 'gensquashfs', None)


# ---------------------------------------------------------------- all tables

def all_src(ctx):
    ctx.file('src/a', ctx.text(300, 'a'))
    ctx.file('src/b', ctx.text(400, 'b'))
    ctx.attrs('src/a', xattrs={'user.k': 'v'})


def chain(ctx, img):
    sb = img.sb
    ctx.check('fragments, inodes, no_ids', (1, 3, 1), (sb.fragments, sb.inodes, sb.no_ids))
    ctx.need('xattr table present', True, img.xattrs is not None)
    ctx.check('xattr_ids', 1, img.xattrs.header.xattr_ids)
    ctx.check('user.k of a', {b'user.k': b'v'}, {e.full: e.value for e in img.xattr_list(img.lookup('/a'))})
    table(ctx, img, 3)
    for name, off in (('xattr_id_table_start', 56), ('id_table_start', 48), ('fragment_table_start', 80),
                      ('lookup_table_start', 88)):
        ctx.check(f'{name} (offset, size)', (off, 8), sb.layout[name])
    h = img.xattrs.header
    order = [96, sb.inode_table_start, sb.directory_table_start, img.fragments.words[0], sb.fragment_table_start,
             img.export.words[0], sb.lookup_table_start, img.ids.words[0], sb.id_table_start, h.xattr_table_start,
             img.xattrs.words[0], sb.xattr_id_table_start]
    ctx.expect('data, inode, directory, fragment, export, id, xattr data, xattr id blocks, xattr header in this order',
               all(a < b for a, b in zip(order, order[1:])), order)
    ctx.check('the xattr index array ends at bytes_used', sb.bytes_used, sb.xattr_id_table_start + 16 + 8)
    ctx.check('the id index ends at xattr_table_start', h.xattr_table_start, sb.id_table_start + 8)
    ctx.check('the export index ends at id_table[0]', img.ids.words[0], sb.lookup_table_start + 8)
    ctx.check('the fragment index ends at lookup[0]', img.export.words[0], sb.fragment_table_start + 8)


@route('SQUASHFS-EXPORT-010', 0)
def all_mksquashfs(ctx):
    all_src(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports', '-all-root')
    chain(ctx, ctx.image())


@route('SQUASHFS-EXPORT-010', 1)
def all_gensquashfs(ctx):
    all_src(ctx)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs', '--exportable', '--keep-xattr')
    chain(ctx, ctx.image())


# ---------------------------------------------------------------- append

@route('SQUASHFS-EXPORT-011', 0)
def append(ctx):
    ctx.file('src1/a', ctx.text(300, 'a'))
    ctx.file('src1/b', ctx.text(400, 'b'))
    ctx.file('src2/c', ctx.random(200000, 'c'))
    ctx.file('src2/e', ctx.text(500, 'e'))
    ctx.run('mksquashfs', 'src1', 'out.sqfs', '-noappend', '-exports')
    old = ctx.image()
    table(ctx, old, 3)
    old_entries = [e.ref for e in old.export.entries]
    old_root, old_root_soff = old.root.inode_number, old.root.soff
    old_start = old.sb.inode_table_start
    ctx.run('mksquashfs', 'src2', 'out.sqfs')
    img = ctx.image()
    table(ctx, img, 5)
    new = [e.ref for e in img.export.entries]
    ctx.check('old entries other than the root are unchanged',
              [r for k, r in enumerate(old_entries, 1) if k != old_root],
              [new[k - 1] for k in range(1, len(old_entries) + 1) if k != old_root])
    ctx.check('the rewritten root keeps the old number', old_root, img.root.inode_number)
    ctx.check('the entry at the old root number is root_inode', img.sb.root_inode, new[old_root - 1])
    ctx.check('the added inodes are numbers 4 and 5', [4, 5],
              sorted(img.lookup(p).inode_number for p in ('/c', '/e')))
    ctx.check('the inode output restarts at the old root offset', old_root_soff,
              min(img.lookup(p).soff for p in ('/c', '/e')))
    ctx.check('new data starts at the old inode_table_start', old_start, img.lookup('/c').start_block)
    ctx.expect('the tables are rewritten after the new data',
               img.sb.inode_table_start >= img.lookup('/c').start_block + 200000, img.sb.inode_table_start)


# ---------------------------------------------------------------- field edits

@route('SQUASHFS-EXPORT-012', 0)
def unused_number(ctx):
    for n in 'abc':
        ctx.file(f'src/{n}')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports', '-noI', '-all-root', '-no-xattrs')
    img = ctx.image()
    sb = img.sb
    table(ctx, img, 4)
    ctx.check('inode table, directory table', (96, 226), (sb.inode_table_start, sb.directory_table_start))
    ctx.check('inode block bytes, directory block bytes', (130, 41),
              (img.inode_table.blocks[0].end - 96, img.dir_table.blocks[0].end - 226))
    ctx.check('export block at, header', (267, 0x8020), (img.export.words[0], img.export.stream.blocks[0].hdr))
    ctx.check('export index, id block, id index, bytes_used', (301, 309, 315, 323),
              (sb.lookup_table_start, img.ids.words[0], sb.id_table_start, sb.bytes_used))
    ctx.check('padded to', 4096, img.size)
    at = {k: img.at(p) for k, p in (('entry5', 301), ('index', 301), ('id', 315), ('block', 267))}
    plan = [('entry5', 0), ('index', 0x10b), ('id', bytes.fromhex('048000000000')), ('id', 0x13d), ('block', bytes.fromhex('2880'))]
    for k, (where, value) in enumerate(plan):
        img = ctx.edit(img, k, img.at(at[where]._off), value)
    for k, value in ((5, 5), (6, 0x14b), (7, 0x143), (8, 0x135)):
        img = ctx.edit(img, k, img.sb, value)
    ctx.check('superblock inodes', 5, img.sb.inodes)
    ctx.check('inodes in the inode table', [1, 2, 3, 4], sorted(i.inode_number for i in img.inodes))
    want = refs(img)
    ctx.check('entries', [want[k] for k in range(1, 5)] + [0], [e.ref for e in img.export.entries])
    ctx.check('one index word, id_table[0] - lookup_table_start', (1, 8),
              (len(img.export.words), img.ids.words[0] - img.sb.lookup_table_start))
    ctx.check('ids', [0], [e.id for e in img.ids.entries])
    ctx.check('the tree reads', [b'a', b'b', b'c'], img.dir(img.root).names)
    ctx.check('the only parser complaint is the inode count',
              ['inode table: the walk finds 4 inodes, the superblock says 5'], img.errors)
    ctx.unchecked('mount and NFS handle of number 5')


def flags_edit(ctx, export_option, before, after):
    small(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', export_option, '-no-xattrs')
    img = ctx.image()
    ctx.check('flags of the base', hex(before), hex(img.sb.flags))
    start = img.sb.lookup_table_start
    img = ctx.edit(img, 0, img.sb, after)
    ctx.check('flags after the edit', hex(after), hex(img.sb.flags))
    ctx.check('lookup_table_start unchanged', start, img.sb.lookup_table_start)
    ctx.check('the tree reads', [b'a', b'b', b'd', b'l'], img.dir(img.root).names)
    ctx.unchecked('what the mount does')
    return img


@route('SQUASHFS-EXPORT-013', 0)
def flag_without_table(ctx):
    img = flags_edit(ctx, '-no-exports', 0x240, 0x2c0)
    ctx.check('lookup_table_start', NONE64, img.sb.lookup_table_start)


@route('SQUASHFS-EXPORT-014', 0)
def table_without_flag(ctx):
    img = flags_edit(ctx, '-exports', 0x2c0, 0x240)
    ctx.check('the table is still there', img.sb.inodes, len(img.export.entries))


# ---------------------------------------------------------------- tools-ng layout

def ng_layout(ctx, img):
    table(ctx, img, 6)
    sb = img.sb
    ctx.need('a fragment table exists', True, img.fragments is not None)
    order = [sb.inode_table_start, sb.directory_table_start, img.fragments.words[0], sb.fragment_table_start,
             img.export.words[0], sb.lookup_table_start, img.ids.words[0], sb.id_table_start]
    ctx.expect('inode, directory, fragment, export, id in this order', all(a < b for a, b in zip(order, order[1:])), order)
    ctx.check('the root number is the last one', 6, img.root.inode_number)


@route('SQUASHFS-EXPORT-015', 0)
def ng_gensquashfs(ctx):
    small(ctx)
    ctx.run('gensquashfs', '--pack-dir', 'src', '--exportable', 'out.sqfs')
    ng_layout(ctx, ctx.image())


@route('SQUASHFS-EXPORT-015', 1)
def ng_tar2sqfs(ctx):
    small(ctx)
    tar_src(ctx)
    ctx.run('tar2sqfs', '--exportable', 'out.sqfs', stdin='in.tar')
    ng_layout(ctx, ctx.image())


# ---------------------------------------------------------------- hard link

def linked_src(ctx, where='src'):
    ctx.file(f'{where}/a', ctx.text(300, 'a'))
    ctx.hardlink(f'{where}/b', f'{where}/a')
    ctx.file(f'{where}/c', ctx.text(400, 'c'))


def linked(ctx, numbers=True):
    img = ctx.image()
    table(ctx, img, 3)
    a, b, c = (img.lookup('/' + n) for n in 'abc')
    ctx.check('a and b are one inode', a.ref, b.ref)
    ctx.check('entry numbers of a and b', [a.inode_number] * 2, [img.entry(p).number for p in ('/a', '/b')])
    ctx.check('nlink of the shared inode (stat shows 2)', 2, getattr(a, 'nlink', 'no nlink field (basic file)'))
    ctx.check('root entries', [b'a', b'b', b'c'], img.dir(img.root).names)
    ctx.check('export entries, blocks, index words', (3, 1, 1),
              (len(img.export.entries), len(img.export.stream.blocks), len(img.export.words)))
    if numbers:
        ctx.check('numbers of a, c, root', (1, 2, 3), (a.inode_number, c.inode_number, img.root.inode_number))
    else:
        ctx.note(f'numbers of a, c, root: {a.inode_number}, {c.inode_number}, {img.root.inode_number}')
    return a


@route('SQUASHFS-EXPORT-016', 0)
def linked_mksquashfs(ctx):
    linked_src(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports')
    ctx.check('the file inode is LREG', 9, linked(ctx).inode_type)


@route('SQUASHFS-EXPORT-016', 1)
def linked_sqfstar(ctx):
    linked_src(ctx)
    tar_src(ctx)
    ctx.run('sqfstar', '-exports', 'out.sqfs', stdin='in.tar')
    linked(ctx, numbers=False)


@route('SQUASHFS-EXPORT-016', 2)
def linked_gensquashfs(ctx):
    ctx.file('a', ctx.text(300, 'a'))
    ctx.file('c', ctx.text(400, 'c'))
    ctx.file('list', 'file a 0644 0 0\nlink b 0644 0 0 a\nfile c 0644 0 0\n')
    ctx.run('gensquashfs', '--pack-file', 'list', '--exportable', 'out.sqfs')
    linked(ctx)


@route('SQUASHFS-EXPORT-016', 3)
def linked_tar2sqfs(ctx):
    ctx.tar('in.tar', [ctx.member('a', data=ctx.text(300, 'a')), ctx.member('b', 'hardlink', link='a'),
                       ctx.member('c', data=ctx.text(400, 'c'))])
    ctx.run('tar2sqfs', '--exportable', 'out.sqfs', stdin='in.tar')
    linked(ctx)


# ---------------------------------------------------------------- numbers that disagree

def two_files(ctx):
    ctx.file('src/a', ctx.text(300, 'a'))
    ctx.file('src/b', ctx.text(400, 'b'))
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-exports', '-noI')
    img = ctx.image()
    table(ctx, img, 3)
    a, b = img.lookup('/a'), img.lookup('/b')
    ctx.check('numbers of a, b, root', (1, 2, 3), (a.inode_number, b.inode_number, img.root.inode_number))
    ctx.check('stream offsets of a, b, root', (0, 32, 64), (a.soff, b.soff, img.root.soff))
    ctx.check('data blocks of a and b', ([], []), (a.block_list, b.block_list))
    ctx.check('export entries', [0, 0x20, 0x40], [e.ref for e in img.export.entries])
    return img


@route('SQUASHFS-EXPORT-017', 0)
def wrong_entry(ctx):
    img = two_files(ctx)
    img = ctx.edit(img, 0, img.export.entries[0], 0x20)
    named = img.inode_ref(img.export.entries[0].ref)
    ctx.check('entry of number 1 points to the inode numbered', 2, named.inode_number)
    ctx.check('that inode is b', img.lookup('/b').ref, named.ref)


@route('SQUASHFS-EXPORT-017', 1)
def wrong_number(ctx):
    img = two_files(ctx)
    img = ctx.edit(img, 0, img.lookup('/b'), 5)
    ctx.check('number of b', 5, img.lookup('/b').inode_number)
    ctx.check('entry 1 (number 2) points to an inode numbered', 5, img.inode_ref(img.export.entries[1].ref).inode_number)
    ctx.unchecked('i_ino 5 in stat on a mount')


@route('SQUASHFS-EXPORT-018', 0)
def number_above(ctx):
    img = two_files(ctx)
    img = ctx.edit(img, 0, img.lookup('/a'), 100)
    ctx.check('number of a', 100, img.lookup('/a').inode_number)
    ctx.check('superblock inodes and entries', (3, 3), (img.sb.inodes, len(img.export.entries)))
    ctx.check('content of a', ctx.text(300, 'a'), img.content(img.lookup('/a')))
    ctx.unchecked('the handle lookup of number 100 on a mount')
