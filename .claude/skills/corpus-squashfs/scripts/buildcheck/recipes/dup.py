"""SQUASHFS-DUP: shared data blocks and fragments, deduplication on and off, overlapping ranges."""
import os

from buildcheck import route

BS = 131072
NONE = 0xFFFFFFFF
SB_DUP = 0x0040


def pack(ctx, tool, files, *opts, **kw):
    """Make `files` (name -> bytes, in this order) in src, or a tar of them, and pack with a writer."""
    if tool in ('mksquashfs', 'gensquashfs'):
        for name, data in files.items():
            ctx.file('src/' + name, data, **({'xattrs': kw['xattrs'][name]} if name in kw.get('xattrs', {}) else {}))
    else:
        ctx.tar('in.tar', [ctx.member(n, data=d) for n, d in files.items()])
    if tool == 'mksquashfs':
        ctx.run(tool, 'src', 'out.sqfs', '-noappend', *opts)
    elif tool == 'gensquashfs':
        ctx.run(tool, '-D', 'src', *opts, 'out.sqfs')
    else:
        ctx.run(tool, *opts, 'out.sqfs', stdin='in.tar')
    return ctx.image()


def inodes(img, *names):
    return [img.lookup('/' + n) for n in names]


def readback(ctx, img, files):
    ctx.check('files that do not read back (decoded by sqfs.py)', [],
              [n for n, d in files.items() if img.content(img.lookup('/' + n)) != d])
    ctx.unchecked('mount')


def stored(words):
    return sum(w & 0xFFFFFF for w in words)


def shared(ctx, nodes, start=96, words=None):
    ctx.check('start_block of each', [start] * len(nodes), [i.start_block for i in nodes])
    ctx.check('block lists are the same', [nodes[0].block_list] * len(nodes), [i.block_list for i in nodes])
    if words is not None:
        ctx.check('block words', words, len(nodes[0].block_list))


def area(ctx, img, size):
    """Nothing but `size` bytes of data between byte 96 and the inode table."""
    ctx.check('end of the data area (inode_table_start)', 96 + size, img.sb.inode_table_start)


def pair(data, names=('a.bin', 'b.bin')):
    return {n: data for n in names}


@route('SQUASHFS-DUP-001', 0)
def two(ctx):
    files = pair(ctx.text(12288))
    img = pack(ctx, 'mksquashfs', files, '-b', '4096', '-comp', 'gzip')
    a, b = inodes(img, *files)
    shared(ctx, [a, b], 96, 3)
    area(ctx, img, stored(a.block_list))
    ctx.check('no fragments', 0, img.sb.fragments)
    ctx.check('flag DUPLICATE', True, img.flag('DUPLICATE'))
    ctx.check('no options block', False, img.flag('COMP_OPT'))
    readback(ctx, img, files)


def tails(ctx, tool, *opts):
    files = pair(ctx.text(1000), ('a.txt', 'b.txt'))
    img = pack(ctx, tool, files, *opts)
    a, b = inodes(img, *files)
    ctx.check('(fragment, offset) of each', [(0, 0), (0, 0)], [(a.fragment, a.offset), (b.fragment, b.offset)])
    ctx.check('fragment entries', 1, len(img.fragments.entries))
    ctx.check('decoded fragment block length', 1000, len(img.fragment_data(0)))
    ctx.check('no block words', [[], []], [a.block_list, b.block_list])
    readback(ctx, img, files)


route('SQUASHFS-DUP-002', 0)(lambda ctx: tails(ctx, 'mksquashfs', '-b', '131072'))
route('SQUASHFS-DUP-002', 1)(lambda ctx: tails(ctx, 'gensquashfs'))


def abd(ctx):
    x, y, z = (ctx.text(4096, s) for s in (1, 2, 3))
    return {'a': x + y, 'b': z, 'd': x + y + z}


@route('SQUASHFS-DUP-003', 0)
def run_shared(ctx):
    files = abd(ctx)
    img = pack(ctx, 'gensquashfs', files, '--block-size', '4096', '--compressor', 'gzip')
    a, b, d = inodes(img, *files)
    ctx.check('d.start_block is a.start_block = 96', (96, 96), (a.start_block, d.start_block))
    ctx.check("d's words are a's two and b's one", a.block_list + b.block_list, d.block_list)
    ctx.check('b follows a', 96 + stored(a.block_list), b.start_block)
    area(ctx, img, stored(a.block_list) + stored(b.block_list))
    ctx.check('no fragments', 0, img.sb.fragments)
    readback(ctx, img, files)


@route('SQUASHFS-DUP-003', 1)
def run_edit(ctx):
    files = abd(ctx)
    img = pack(ctx, 'mksquashfs', files, '-b', '4096', '-noI', '-noD', '-noF', '-noX')
    a, b, d = inodes(img, *files)
    ctx.check('start_block of a, b, d', (96, 8288, 12384), (a.start_block, b.start_block, d.start_block))
    ctx.check('end of d', 24672, d.start_block + stored(d.block_list))
    img = ctx.edit(img, 0, d, bytes.fromhex('60000000'))
    d = img.lookup('/d')
    ctx.check('d.start_block', 96, d.start_block)
    ctx.check("d's words", [0x01001000] * 3, d.block_list)
    readback(ctx, img, files)


@route('SQUASHFS-DUP-004', 0)
def twice(ctx):
    files = pair(ctx.text(12288))
    img = pack(ctx, 'mksquashfs', files, '-no-duplicates', '-b', '4096', '-noD')
    a, b = inodes(img, *files)
    ctx.check('start_block of a, b', (96, 12384), (a.start_block, b.start_block))
    ctx.check('words', [[0x01001000] * 3] * 2, [a.block_list, b.block_list])
    ctx.check('flag DUPLICATE', False, img.flag('DUPLICATE'))
    readback(ctx, img, files)


@route('SQUASHFS-DUP-005', 0)
def flagged(ctx):
    files = pair(ctx.text(12288))
    img = pack(ctx, 'mksquashfs', files, '-b', '4096')
    shared(ctx, inodes(img, *files), 96, 3)
    ctx.check('superblock flags', '0xc0', hex(img.sb.flags))
    ctx.check('flags (offset, size)', (24, 2), img.sb.layout['flags'])
    readback(ctx, img, files)


@route('SQUASHFS-DUP-006', 0)
def three(ctx):
    files = pair(ctx.text(12288), ('a.bin', 'b.bin', 'c.bin'))
    img = pack(ctx, 'mksquashfs', files, '-b', '4096', '-comp', 'gzip')
    nodes = inodes(img, *files)
    shared(ctx, nodes, 96, 3)
    area(ctx, img, stored(nodes[0].block_list))
    ctx.check('distinct inode numbers', 3, len({i.inode_number for i in nodes}))
    readback(ctx, img, files)


@route('SQUASHFS-DUP-007', 0)
def basic_and_extended(ctx):
    files = pair(ctx.text(12288))
    img = pack(ctx, 'mksquashfs', files, '-b', '4096', '-xattrs', xattrs={'b.bin': {'user.k': b'v'}})
    a, b = inodes(img, *files)
    ctx.check('inode types', (2, 9), (a.inode_type, b.inode_type))
    ctx.check('start_block (offset, size)', [(16, 4), (16, 8)], [a.layout['start_block'], b.layout['start_block']])
    shared(ctx, [a, b], 96, 3)
    ctx.check('flag NO_XATTRS', False, img.flag('NO_XATTR'))
    ctx.check("b's xattrs", [(b'user.k', b'v')], [(e.full, e.value) for e in img.xattr_list(b)])
    readback(ctx, img, files)


@route('SQUASHFS-DUP-008', 0)
def holes(ctx):
    x, z = ctx.text(4096, 1), ctx.text(4096, 3)
    for n in 'ab':
        ctx.sparse('src/' + n, 12288, [(0, x), (8192, z)])
        ctx.expect(f'{n} has a hole on the host', os.stat(ctx.path('src/' + n)).st_blocks * 512 < 12288)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-b', '4096', '-noD')
    img = ctx.image()
    a, b = inodes(img, 'a', 'b')
    ctx.check('inode types', (9, 9), (a.inode_type, b.inode_type))
    ctx.check('words', [[0x01001000, 0, 0x01001000]] * 2, [a.block_list, b.block_list])
    ctx.check('(offset, size) of block_list[0], sparse', [(56, 4), (32, 8)], [a.layout['block_list[0]'], a.layout['sparse']])
    ctx.check('sparse', [4096, 4096], [a.sparse, b.sparse])
    shared(ctx, [a, b], 96)
    area(ctx, img, 8192)
    readback(ctx, img, pair(x + bytes(4096) + z, ('a', 'b')))


@route('SQUASHFS-DUP-009', 0)
def partial_written(ctx):
    x, y, p = (ctx.random(4096, k) for k in (1, 2, 3))
    files = {'a': x + y, 'a2': p, 'b': y + p}
    img = pack(ctx, 'gensquashfs', files, '--block-size', '4096', '--compressor', 'gzip')
    a, a2, b = inodes(img, 'a', 'a2', 'b')
    ctx.check('start_block of a, a2, b', (96, 8288, 4192), (a.start_block, a2.start_block, b.start_block))
    ctx.check("b's words", [0x01001000] * 2, b.block_list)
    area(ctx, img, 3 * 4096)
    readback(ctx, img, files)


@route('SQUASHFS-DUP-009', 1)
def partial(ctx):
    x, y, p, q = (ctx.text(4096, s) for s in (1, 2, 3, 4))
    files = {'a': x + y, 'b': p + q}
    img = pack(ctx, 'mksquashfs', files, '-b', '4096', '-noI', '-noD', '-noF', '-noX')
    a, b = inodes(img, 'a', 'b')
    ctx.check('start_block of a, b', (96, 8288), (a.start_block, b.start_block))
    ctx.check('end of b', 16480, b.start_block + stored(b.block_list))
    img = ctx.edit(img, 0, b, bytes.fromhex('60100000'))
    ctx.check('b.start_block', 4192, img.lookup('/b').start_block)
    readback(ctx, img, {'a': x + y, 'b': y + p})


def sortfile(ctx, *lines):
    ctx.file('sort', ''.join(line + '\n' for line in lines))


@route('SQUASHFS-DUP-010', 0)
def raw_and_packed(ctx):
    files = pair(ctx.text(BS), ('a', 'b'))
    sortfile(ctx, '0 [dont_compress] a', '0 b')
    ctx.file('list', 'file /a 0644 0 0\nfile /b 0644 0 0\n')
    img = pack(ctx, 'gensquashfs', files, '-F', 'list', '-S', 'sort', '--compressor', 'gzip')
    a, b = inodes(img, 'a', 'b')
    ctx.check("a's word", [0x01020000], a.block_list)
    ctx.expect("b's word is compressed", len(b.block_list) == 1 and 0 < b.block_list[0] < BS, b.block_list)
    ctx.expect('start_blocks differ', a.start_block != b.start_block, (a.start_block, b.start_block))
    area(ctx, img, stored(a.block_list) + stored(b.block_list))
    readback(ctx, img, files)


def empties(ctx, tool):
    files = {f'e{i:02d}': b'' for i in range(20)}
    files['full'] = ctx.text(1000)
    img = pack(ctx, tool, files)
    nodes = inodes(img, *[n for n in files if n != 'full'])
    ctx.check('(type, file_size, start_block, fragment, words) of the empty files', {(2, 0, 0, NONE, 0)},
              {(i.inode_type, i.file_size, i.start_block, i.fragment, len(i.block_list)) for i in nodes})
    ctx.check('(offset, size) of start_block, file_size', [(16, 4), (28, 4)],
              [nodes[0].layout['start_block'], nodes[0].layout['file_size']])
    ctx.check('distinct inode numbers', 20, len({i.inode_number for i in nodes}))
    readback(ctx, img, files)


route('SQUASHFS-DUP-011', 0)(lambda ctx: empties(ctx, 'mksquashfs'))
route('SQUASHFS-DUP-011', 1)(lambda ctx: empties(ctx, 'gensquashfs'))


def one_block(ctx, tool, *opts):
    files = pair(ctx.text(BS), ('a', 'b'))
    img = pack(ctx, tool, files, *opts)
    a, b = inodes(img, 'a', 'b')
    ctx.check('inode types', (2, 2), (a.inode_type, b.inode_type))
    shared(ctx, [a, b], 96, 1)
    ctx.check('fragment', [NONE, NONE], [a.fragment, b.fragment])
    area(ctx, img, stored(a.block_list))
    readback(ctx, img, files)


for _k, _tool in enumerate(('mksquashfs', 'sqfstar', 'gensquashfs', 'tar2sqfs')):
    _opts = () if _k < 2 else ('--compressor', 'gzip')
    route('SQUASHFS-DUP-012', _k)(lambda ctx, tool=_tool, opts=_opts: one_block(ctx, tool, *opts))


def block_and_tail(ctx, tool, *opts):
    head = ctx.text(BS)
    files = {'a': head + ctx.text(100, 1), 'b': head + ctx.text(100, 2)}
    img = pack(ctx, tool, files, *opts)
    a, b = inodes(img, 'a', 'b')
    shared(ctx, [a, b], 96, 1)
    ctx.check('same fragment index', a.fragment, b.fragment)
    ctx.check('fragment offsets', (0, 100), (a.offset, b.offset))
    ctx.check('(offset, size) of the fragment offset', (24, 4), a.layout['offset'])
    readback(ctx, img, files)


route('SQUASHFS-DUP-013', 0)(lambda ctx: block_and_tail(ctx, 'mksquashfs', '-always-use-fragments'))
route('SQUASHFS-DUP-013', 1)(lambda ctx: block_and_tail(ctx, 'gensquashfs'))


def sparse_pair(ctx, img):
    a, b = inodes(img, 'a', 'b')
    ctx.check('inode types', (9, 9), (a.inode_type, b.inode_type))
    ctx.check('(offset, size) of sparse, block_list[0]', [(32, 8), (56, 4)], [a.layout['sparse'], a.layout.get('block_list[0]')])
    ctx.check('sparse', [262143, 262143], [a.sparse, b.sparse])
    ctx.check('block lists', [[0, 0], [0, 0]], [a.block_list, b.block_list])
    ctx.check('same start_block', a.start_block, b.start_block)
    ctx.note(f'start_block {a.start_block}')
    readback(ctx, img, pair(bytes(262144), ('a', 'b')))


@route('SQUASHFS-DUP-014', 0)
def all_holes(ctx):
    for n in 'ab':
        ctx.sparse('src/' + n, 262144)
        ctx.check(f'host st_blocks of {n}', 0, os.stat(ctx.path('src/' + n)).st_blocks)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    sparse_pair(ctx, ctx.image())


@route('SQUASHFS-DUP-014', 1)
def all_holes_tar(ctx):
    for n in 'ab':
        ctx.sparse('src/' + n, 262144)
    ctx.run('tar', '--format=gnu', '--sparse', '-cf', 'in.tar', '-C', 'src', 'a', 'b')
    with open(ctx.path('in.tar'), 'rb') as f:
        head = f.read(512)
    ctx.check('the first member is a GNU sparse member', b'S', head[156:157])
    ctx.run('sqfstar', 'out.sqfs', stdin='in.tar')
    sparse_pair(ctx, ctx.image())


def prefix_files(ctx):
    head = ctx.random(BS, 1)
    return {'a': head, 'b': head + ctx.random(BS, 2)}


def prefix(ctx, img, files):
    a, b = inodes(img, 'a', 'b')
    ctx.check('file_size', (131072, 262144), (a.file_size, b.file_size))
    ctx.check('start_block of a, b', (96, 131168), (a.start_block, b.start_block))
    ctx.check('words', [[0x01020000], [0x01020000] * 2], [a.block_list, b.block_list])
    readback(ctx, img, files)


@route('SQUASHFS-DUP-015', 0)
def prefix_mk(ctx):
    files = prefix_files(ctx)
    prefix(ctx, pack(ctx, 'mksquashfs', files, '-noD'), files)


@route('SQUASHFS-DUP-015', 1)
def prefix_gs(ctx):
    files = prefix_files(ctx)
    sortfile(ctx, '0 [dont_compress] a', '0 [dont_compress] b')
    prefix(ctx, pack(ctx, 'gensquashfs', files, '--sort-file', 'sort'), files)


def two_blocks(ctx, tool):
    files = pair(ctx.text(262144), ('a', 'b'))
    img = pack(ctx, tool, files, '--compressor', 'gzip')
    a, b = inodes(img, 'a', 'b')
    ctx.check('inode types', (2, 2), (a.inode_type, b.inode_type))
    shared(ctx, [a, b], 96, 2)
    ctx.check('(offset, size) of block_list[0]', (32, 4), a.layout['block_list[0]'])
    area(ctx, img, stored(a.block_list))
    readback(ctx, img, files)


route('SQUASHFS-DUP-016', 0)(lambda ctx: two_blocks(ctx, 'gensquashfs'))
route('SQUASHFS-DUP-016', 1)(lambda ctx: two_blocks(ctx, 'tar2sqfs'))


@route('SQUASHFS-DUP-017', 0)
def no_dedup(ctx):
    files = pair(ctx.text(BS), ('a', 'b'))
    sortfile(ctx, '0 [dont_deduplicate,dont_compress] a', '0 [dont_deduplicate,dont_compress] b')
    img = pack(ctx, 'gensquashfs', files, '--sort-file', 'sort', '--compressor', 'gzip')
    a, b = inodes(img, 'a', 'b')
    ctx.check('start_block of a, b', (96, 131168), (a.start_block, b.start_block))
    ctx.check('words', [[0x01020000]] * 2, [a.block_list, b.block_list])
    ctx.note(f'flag DUPLICATE {img.flag("DUPLICATE")}')
    readback(ctx, img, files)


def yx_xx(ctx):
    y, x = ctx.text(BS, 1), ctx.text(BS, 2)
    return {'a': y + x, 'b': x + x}


def into_previous(ctx):
    files = yx_xx(ctx)
    img = pack(ctx, 'gensquashfs', files, '--block-size', '131072')
    a, b = inodes(img, 'a', 'b')
    ctx.check('start_block of a', 96, a.start_block)
    ctx.check("b.start_block is a's second block", 96 + (a.block_list[0] & 0xFFFFFF), b.start_block)
    ctx.check("b's two words are X's", [a.block_list[1]] * 2, b.block_list)
    area(ctx, img, stored(a.block_list) + (a.block_list[1] & 0xFFFFFF))
    ctx.check('no fragments', 0, img.sb.fragments)
    readback(ctx, img, files)


route('SQUASHFS-DUP-018', 0)(into_previous)


@route('SQUASHFS-DUP-018', 1)
def overlap_edit(ctx):
    ctx.deviation("the record's requires gensquashfs:--block-size is for route 0; this route's base is mksquashfs (same 131072)")
    a1, a2, b1, b2 = (ctx.text(BS, s) for s in (1, 2, 3, 4))
    files = {'a': a1 + a2, 'b': b1 + b2}
    img = pack(ctx, 'mksquashfs', files, '-noI', '-noD', '-noF', '-noX', '-noId')
    a, b = inodes(img, 'a', 'b')
    ctx.check('a: start, end; b: start, end', (96, 262240, 262240, 524384),
              (a.start_block, a.start_block + stored(a.block_list), b.start_block, b.start_block + stored(b.block_list)))
    ctx.check('words', [[0x01020000] * 2] * 2, [a.block_list, b.block_list])
    img = ctx.edit(img, 0, b, bytes.fromhex('60000200'))
    ctx.check('b.start_block', 131168, img.lookup('/b').start_block)
    readback(ctx, img, {'a': a1 + a2, 'b': a2 + b1})


@route('SQUASHFS-DUP-019', 0)
def frag_overlap(ctx):
    x, y = ctx.text(1000, 1), ctx.text(1000, 2)
    img = pack(ctx, 'mksquashfs', {'a': x, 'b': y}, '-noI', '-noX', '-noId')
    a, b = inodes(img, 'a', 'b')
    ctx.check('(fragment, offset) of a, b', ((0, 0), (0, 1000)), ((a.fragment, a.offset), (b.fragment, b.offset)))
    ctx.check('decoded fragment block length', 2000, len(img.fragment_data(0)))
    img = ctx.edit(img, 0, b, bytes.fromhex('F4010000'))
    ctx.check('b.offset', 500, img.lookup('/b').offset)
    readback(ctx, img, {'a': x, 'b': x[500:] + y[:500]})


@route('SQUASHFS-DUP-020', 0)
def hole_tail(ctx):
    x = ctx.random(BS)
    files = {'a': x + bytes(100), 'b': x + bytes(200)}
    img = pack(ctx, 'mksquashfs', files)
    a, b = inodes(img, 'a', 'b')
    ctx.check('inode types', (2, 2), (a.inode_type, b.inode_type))
    shared(ctx, [a, b], 96)
    ctx.check('block list', [0x01020000, 0], a.block_list)
    ctx.check('fragment', [NONE, NONE], [a.fragment, b.fragment])
    ctx.check('file_size', (131172, 131272), (a.file_size, b.file_size))
    ctx.check('(offset, size) of start_block, file_size, block_list[0]', [(16, 4), (28, 4), (32, 4)],
              [a.layout[n] for n in ('start_block', 'file_size', 'block_list[0]')])
    ctx.check('superblock fragments', 0, img.sb.fragments)
    readback(ctx, img, files)


@route('SQUASHFS-DUP-010', 1)
def raw_and_packed_mk(ctx):
    files = pair(ctx.text(BS), ('a', 'b'))
    img = pack(ctx, 'mksquashfs', files, '-comp', 'gzip', '-action', 'uncompressed@name(a)')
    a, b = inodes(img, 'a', 'b')
    ctx.check("a's word", [0x01020000], a.block_list)
    ctx.expect("b's word is compressed", len(b.block_list) == 1 and 0 < b.block_list[0] < BS, b.block_list)
    ctx.expect('start_blocks differ', a.start_block != b.start_block, (a.start_block, b.start_block))
    area(ctx, img, stored(a.block_list) + stored(b.block_list))
    readback(ctx, img, files)


def holes_apart(ctx, tool):
    x, y = ctx.random(4096, 1), ctx.random(4096, 2)
    files = {'a': x + y, 'b': x + bytes(4096) + y}
    img = pack(ctx, tool, files, '--block-size', '4096', '--compressor', 'gzip')
    a, b = inodes(img, 'a', 'b')
    ctx.check('type, start_block, size, words of a', (2, 96, 8192, [0x01001000] * 2),
              (a.inode_type, a.start_block, a.file_size, a.block_list))
    ctx.check('type, start_block, size, sparse, nlink, fragment, words of b',
              (9, 96, 12288, 4096, 1, NONE, [0x01001000, 0, 0x01001000]),
              (b.inode_type, b.start_block, b.file_size, b.sparse, b.nlink, b.fragment, b.block_list))
    ctx.check('block words at 32 in a, at 56 in b', ('00100001' * 2, '001000010000000000100001'), (a.raw(32, 8).hex(), b.raw(56, 12).hex()))
    area(ctx, img, 8192)
    readback(ctx, img, files)


@route('SQUASHFS-DUP-021', 0)
def holes_gen(ctx):
    holes_apart(ctx, 'gensquashfs')


@route('SQUASHFS-DUP-021', 1)
def holes_tar(ctx):
    holes_apart(ctx, 'tar2sqfs')


def fragment_as_data(ctx, tool):
    a, b, c = ctx.random(2048, 1), ctx.random(2048, 2), ctx.random(100, 3)
    files = {'a': a, 'b': b, 'c': c, 'd': a + b}
    img = pack(ctx, tool, files, '--block-size', '4096', '--compressor', 'gzip')
    nodes = inodes(img, *files)
    ctx.check('superblock fragments', 2, img.sb.fragments)
    ctx.check('fragment entries (start, size)', [(96, 0x01001000), (4192, 0x01000064)],
              [(e.start_block, e.size) for e in img.fragments.entries])
    ctx.check('(fragment, offset) of a, b, c', [(0, 0), (0, 2048), (1, 0)], [(i.fragment, i.offset) for i in nodes[:3]])
    d = nodes[3]
    ctx.check('type, start_block, words, fragment of d', (2, 96, [0x01001000], NONE),
              (d.inode_type, d.start_block, d.block_list, d.fragment))
    area(ctx, img, 4196)
    readback(ctx, img, files)


@route('SQUASHFS-DUP-022', 0)
def fragment_as_data_gen(ctx):
    fragment_as_data(ctx, 'gensquashfs')


@route('SQUASHFS-DUP-022', 1)
def fragment_as_data_tar(ctx):
    fragment_as_data(ctx, 'tar2sqfs')
