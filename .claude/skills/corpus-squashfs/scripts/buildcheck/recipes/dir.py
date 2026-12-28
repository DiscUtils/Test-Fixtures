"""SQUASHFS-DIR: directory inodes, headers and entries."""
import struct

from buildcheck import route

RAW = ('-noI', '-noD', '-noF', '-noX')


# ---------------------------------------------------------------- shared helpers

def files(ctx, where, names):
    """Empty regular files."""
    ctx.mkdir(where)
    for n in names:
        ctx.file(f'{where}/{n}')


def numbered(n, fmt='f{:03d}'):
    return [fmt.format(i) for i in range(n)]


def mk(ctx, *opts, src='src'):
    ctx.run('mksquashfs', src, 'out.sqfs', '-noappend', *opts)
    return ctx.image()


def gen(ctx, *opts):
    ctx.run('gensquashfs', *(opts or ('-D', 'src')), 'out.sqfs')
    return ctx.image()


def sub(img, path='/'):
    d = img.dir(img.lookup(path))
    return d


def parsed(ctx, d, what='listing'):
    ctx.need(f'the {what} parses', None, d.error)


def counts(d):
    """The stored header count fields."""
    return [h.count for h in d.headers]


def heads(d):
    return [h.lpos for h in d.headers]


def names_of(d):
    return [e.name.decode() for e in d.entries]


def basic(ctx, d, what='d'):
    ctx.check(f'{what}: inode_type (basic directory)', 1, d.inode.inode_type)


def extended(ctx, d, what='d'):
    ctx.need(f'{what}: inode_type (extended directory)', 8, d.inode.inode_type)


def lists(ctx, d, names, what='readdir'):
    """Exactly these names, in bytewise order, as stored."""
    parsed(ctx, d, what)
    ctx.check(f'{what}: the names listed', sorted(names), names_of(d))


def found(ctx, img, d, names, state='found', label='modelled lookup'):
    bad = [n for n in names if img.kernel_lookup(d.inode, n)[2] != state]
    ctx.check(f'{label}: names that are not {state}', [], bad[:5])
    ctx.unchecked('lookup on a mount (modelled from namei.c)')


def index(d):
    return [(x.index, x.start_block, x.size, x.name.decode()) for x in d.inode.index]


def types(d):
    return [e.type for e in d.entries]


# ----------------------------------------------------------------

def empty_dir(ctx, img):
    root = img.root
    ino = img.lookup('/empty')
    ctx.check('empty: inode_type', 1, ino.inode_type)
    ctx.check('empty: file_size', 3, ino.file_size)
    ctx.check('empty: nlink', 2, ino.nlink)
    ctx.check("empty: parent_inode is the parent's inode number", root.inode_number, ino.parent_inode)
    d = img.dir(ino)
    ctx.check('empty: entries', [], d.names)
    ctx.unchecked('ls -la on a mount')


@route('SQUASHFS-DIR-001', 0)
def empty_mk(ctx):
    ctx.mkdir('src/empty')
    empty_dir(ctx, mk(ctx))


@route('SQUASHFS-DIR-001', 1)
def empty_gen(ctx):
    ctx.mkdir('src/empty')
    empty_dir(ctx, gen(ctx))


F40 = numbered(100, 'f{:039d}')


def later_tree(ctx):
    for d in ('d1', 'd2', 'd3'):
        files(ctx, f'src/{d}', F40)
    files(ctx, 'src/z', ['z'])


def later_dirs(ctx, img, offset):
    ds = {n: sub(img, '/' + n) for n in ('d1', 'd2', 'd3', 'z')}
    for n, d in ds.items():
        lists(ctx, d, F40 if n != 'z' else ['z'], n)
        basic(ctx, d, n)
    d3 = ds['d3']
    ctx.expect('d3: start_block is not 0', d3.inode.start_block != 0, d3.inode.start_block)
    ctx.check('d3: offset', offset, d3.inode.offset)
    ctx.check('d3: start_block is the stored size of block 0 + 2', img.dir_table.blocks[0].stored + 2,
              d3.inode.start_block)
    return ds


@route('SQUASHFS-DIR-004', 0)
def later_mk(ctx):
    later_tree(ctx)
    img = mk(ctx, *RAW)
    ds = later_dirs(ctx, img, 1432)
    ctx.check('listing stream offsets of d1, d2, d3, z', [0, 4812, 9624, 14448], [ds[n].soff for n in ('d1', 'd2', 'd3', 'z')])
    ctx.check('listing bytes of d1, d2, d3', [4812, 4812, 4824], [ds[n].length for n in ('d1', 'd2', 'd3')])
    ctx.check('d3: start_block', 8194, ds['d3'].inode.start_block)


@route('SQUASHFS-DIR-004', 1)
def later_gen(ctx):
    later_tree(ctx)
    img = gen(ctx)
    ds = later_dirs(ctx, img, 1444)
    ctx.check('d2: listing bytes (split at the block edge)', 4824, ds['d2'].length)
    ctx.check('d3: listing stream offset', 9636, ds['d3'].soff)
    ctx.check('d3: start_block', 582, ds['d3'].inode.start_block)
    ctx.expect('d3: start_block is not 8194', ds['d3'].inode.start_block != 8194, ds['d3'].inode.start_block)
    ctx.note(f"listing stream offsets {[d.soff for d in ds.values()]}, bytes {[d.length for d in ds.values()]}, "
             f"d3 start_block {ds['d3'].inode.start_block} offset {ds['d3'].inode.offset}")


@route('SQUASHFS-DIR-005', 0)
def basic_max(ctx):
    long = ['a' * 252 + f'{i:03d}' for i in range(248)]
    names = long + ['z' * 120]
    files(ctx, 'src/big', names)
    d = sub(gen(ctx), '/big')
    lists(ctx, d, names)
    ctx.check('entries', 249, len(d.entries))
    basic(ctx, d, 'big')
    ctx.check('headers', 15, len(d.headers))
    ctx.check('listing bytes without the last entry (the 248 long names)', 65404, d.entries[-1].lpos)
    ctx.check('the last entry joins the last run', 15, len({h.lpos for h in d.headers}))
    ctx.check('dir_size', 65532, d.length)
    ctx.check('file_size', 65535, d.inode.file_size)


N255 = ['n' * 252 + f'{i:03d}' for i in range(300)]


def huge_listing(ctx, img):
    d = sub(img, '/big')
    lists(ctx, d, N255)
    extended(ctx, d, 'big')
    ctx.expect('file_size is above 65535', d.inode.file_size > 65535, d.inode.file_size)
    ctx.note(f'listing {d.length} bytes, {len(d.headers)} headers, file_size {d.inode.file_size}, i_count {d.inode.i_count}')
    return d


@route('SQUASHFS-DIR-009', 0)
def huge_mk(ctx):
    files(ctx, 'src/big', N255)
    d = huge_listing(ctx, mk(ctx))
    ctx.check('i_count (about 9)', 9, d.inode.i_count)


@route('SQUASHFS-DIR-009', 1)
def huge_gen(ctx):
    files(ctx, 'src/big', N255)
    d = huge_listing(ctx, gen(ctx))
    ctx.check('one index entry per header', heads(d), [x.index for x in d.inode.index])


# ----------------------------------------------------------------

def run256(ctx, img, itype):
    d = sub(img, '/d')
    lists(ctx, d, numbered(256))
    ctx.check('inode_type', itype, d.inode.inode_type)
    ctx.check('header count fields', [255], counts(d))
    ctx.check('listing bytes', 3084, d.length)
    ctx.check('file_size', 3087, d.inode.file_size)
    return d


@route('SQUASHFS-DIR-010', 0)
def run256_mk(ctx):
    files(ctx, 'src/d', numbered(256))
    img = mk(ctx)
    d = run256(ctx, img, 1)
    inodes = [img.entry_inode(e) for e in d.entries]
    ctx.check('file inodes fill inode block 0: offsets', list(range(0, 8192, 32)), [i.soff for i in inodes])
    ctx.check("all entries' header start_block", {0}, {h.start_block for h in d.headers})


@route('SQUASHFS-DIR-010', 1)
def run256_gen(ctx):
    files(ctx, 'src/d', numbered(256))
    run256(ctx, gen(ctx), 8)


def two_runs(ctx, img):
    d = sub(img, '/d')
    lists(ctx, d, numbered(257))
    extended(ctx, d)
    ctx.check('header count fields', [255, 0], counts(d))
    ctx.check('start_block of both headers', [0, 0], [h.start_block for h in d.headers])
    ctx.check('listing bytes', 3108, d.length)
    ctx.check('file_size', 3111, d.inode.file_size)


@route('SQUASHFS-DIR-011', 0)
def two_runs_mk(ctx):
    for n in numbered(257):
        ctx.node(f'src/d/{n}', 'fifo')
    two_runs(ctx, mk(ctx))


@route('SQUASHFS-DIR-011', 1)
def two_runs_gen(ctx):
    ctx.file('list', 'dir /d 0755 0 0\n' + ''.join(f'pipe /d/{n} 644 0 0\n' for n in numbered(257)))
    two_runs(ctx, gen(ctx, '--pack-file', 'list'))


def block_split(ctx, img, cnt):
    d = sub(img, '/b')
    lists(ctx, d, numbered(100), 'b')
    ctx.check('header count fields', cnt, counts(d))
    ctx.check('start_block of run 1', 0, d.headers[0].start_block)
    ctx.check('start_block of run 2: stored size of inode block 0 + 2', img.inode_table.blocks[0].stored + 2,
              d.headers[-1].start_block)
    ctx.check('every entry leads to the inode with its number',
              [e.number for e in d.entries], [img.entry_inode(e).inode_number for e in d.entries])
    return d


@route('SQUASHFS-DIR-012', 0)
def split_mk(ctx):
    files(ctx, 'src/a', numbered(200))
    files(ctx, 'src/b', numbered(100))
    d = block_split(ctx, mk(ctx, '-noI'), [54, 44])
    ctx.check('start_block of run 2', 8194, d.headers[1].start_block)
    ctx.check('offset of the first entry of run 2', 0, d.headers[1].entries[0].offset)


@route('SQUASHFS-DIR-012', 1)
def split_gen(ctx):
    files(ctx, 'src/a', numbered(200))
    files(ctx, 'src/b', numbered(100))
    d = block_split(ctx, gen(ctx), [55, 43])
    ctx.note(f'start_block of run 2 is {d.headers[-1].start_block}')


SEVEN = ['b', 'c', 'f', 'l', 'p', 's', 'sub']


def seven(ctx, img):
    d = img.dir(img.root)
    lists(ctx, d, SEVEN)
    ctx.check('entry types b, c, f, l, p, s, sub', [4, 5, 2, 3, 6, 7, 1], types(d))
    ctx.check('inode types', [4, 5, 2, 3, 6, 7, 1], [img.entry_inode(e).inode_type for e in d.entries])
    ctx.unchecked('readdir d_type and ls -la on a mount')


@route('SQUASHFS-DIR-018', 0)
def seven_mk(ctx):
    ctx.mkdir('src/sub')
    ctx.file('src/f', 'x\n')
    ctx.symlink('src/l', 'f')
    ctx.node('src/b', 'block', 8, 1)
    ctx.node('src/c', 'char', 1, 3)
    ctx.node('src/p', 'fifo')
    ctx.node('src/s', 'socket')
    seven(ctx, mk(ctx))


@route('SQUASHFS-DIR-018', 1)
def seven_gen(ctx):
    ctx.file('in/f', 'x\n')
    ctx.file('in/list', 'dir /sub 0755 0 0\nfile /f 0644 0 0\nslink /l 0777 0 0 f\nnod /b 0644 0 0 b 8 1\n'
                        'nod /c 0644 0 0 c 1 3\npipe /p 0644 0 0\nsock /s 0644 0 0\n')
    seven(ctx, gen(ctx, '--pack-file', 'in/list'))


# ----------------------------------------------------------------


@route('SQUASHFS-DIR-021', 0)
def type_0(ctx):
    files(ctx, 'src/d', ['a', 'b'])
    img = mk(ctx, *RAW)
    d = sub(img, '/d')
    lists(ctx, d, ['a', 'b'])
    ctx.check('entry 0 at listing offset', 12, d.entries[0].lpos)
    img = ctx.edit(img, 0, d.entries[0], 0)
    d = sub(img, '/d')
    lists(ctx, d, ['a', 'b'], 'after the edit')
    ctx.check('entry types', [0, 2], types(d))
    ctx.check('inode type of /d/a', 2, img.lookup('/d/a').inode_type)
    found(ctx, img, d, [b'a'])
    ctx.unchecked('d_type on a mount')


# ----------------------------------------------------------------

def padded(n, width):
    return [f'n{i:03d}'.ljust(width, 'x') for i in range(n)]


EDGE = {'fixed part straddles the boundary (4 bytes in each block)': padded(158, 44),
        'fixed part ends exactly at the boundary, name in the next block': padded(137, 52),
        'entry ends exactly at the boundary': padded(156, 44) + ['z'.ljust(60, 'x')]}


def edges(ctx, writer):
    sizes = {'mk': [None, None, 8195], 'gen': [8243, 8247, 8195]}[writer]
    for i, (value, names) in enumerate(EDGE.items()):
        with ctx.variant(value):
            files(ctx, 'src/d', names)
            img = mk(ctx) if writer == 'mk' else gen(ctx)
            d = sub(img, '/d')
            lists(ctx, d, names)
            ctx.check('the listing is first in the directory table', 0, d.soff)
            if i < 2:
                second = [8176, 8172][i]
                ctx.check('header positions', [0, second], heads(d))
                e = d.headers[1].entries[0]
                ctx.check('entry after header 2: listing bytes of fixed part and name',
                          [(8188, 8196), (8184, 8192)][i], (e.lpos, e.lpos + 8))
            else:
                ctx.check('one header', [0], heads(d))
                e = d.entries[-1]
                ctx.check('the last entry ends at', 8192, e.lpos + e.nbytes)
            found(ctx, img, d, [e.name])
            if writer == 'mk' and i < 2:
                extended(ctx, d)
                ctx.check('index entry positions', heads(d)[1:], [x.index for x in d.inode.index])
            else:
                basic(ctx, d)
                ctx.check('file_size', sizes[i], d.inode.file_size)


@route('SQUASHFS-DIR-029', 0)
def edges_mk(ctx):
    edges(ctx, 'mk')


@route('SQUASHFS-DIR-029', 1)
def edges_gen(ctx):
    edges(ctx, 'gen')


FEW = numbered(8, 'a-compressible-file-name-{}')


def stored(ctx, img, compressed):
    d = sub(img, '/d')
    lists(ctx, d, FEW)
    ctx.check('entry types', [2] * 8, types(d))
    for b in img.dir_table.blocks:
        ctx.check('bit 15 of the block header is clear (compressed)', compressed, b.compressed)


@route('SQUASHFS-DIR-030', 0)
def stored_compressed(ctx):
    ctx.choice('8 files with long similar names, so that the listing shrinks')
    for comp in ('gzip', 'lzo', 'xz', 'lz4', 'zstd'):
        with ctx.variant(comp):
            files(ctx, 'src/d', FEW)
            img = mk(ctx, '-comp', comp) if comp != 'gzip' else mk(ctx)
            stored(ctx, img, True)


@route('SQUASHFS-DIR-030', 1)
def stored_raw(ctx):
    files(ctx, 'src/d', FEW)
    img = mk(ctx, '-noI')
    stored(ctx, img, False)
    b = img.dir_table.blocks[0]
    ctx.check('header word is 0x8000 | length', 0x8000 | len(b.data), b.hdr)


@route('SQUASHFS-DIR-030', 2)
def stored_gen(ctx):
    files(ctx, 'src/d', FEW)
    stored(ctx, gen(ctx), True)


@route('SQUASHFS-DIR-035', 0)
def wide_fields(ctx):
    files(ctx, 'src/a', numbered(70000, 'f{:05d}'))
    for n in numbered(70000, 'd{:05d}'):
        ctx.mkdir(f'src/b/{n}')
    img = mk(ctx, '-noI')
    a, b = sub(img, '/a'), sub(img, '/b')
    lists(ctx, a, numbered(70000, 'f{:05d}'), 'a')
    lists(ctx, b, numbered(70000, 'd{:05d}'), 'b')
    extended(ctx, a, 'a')
    extended(ctx, b, 'b')
    ctx.check('b: nlink', 70002, b.inode.nlink)
    ctx.check('b: file_size', 984743, b.inode.file_size)
    ctx.check('b: headers', 395, len(b.headers))
    ctx.check('b: i_count', 120, b.inode.i_count)
    ctx.check('b: parent_inode, root number', (140003, 140003), (b.inode.parent_inode, img.root.inode_number))
    ctx.check('a: listing stream offset, bytes, headers', (0, 984608, 384), (a.soff, a.length, len(a.headers)))
    ctx.check('b: start_block, offset', (983280, 1568), (b.inode.start_block, b.inode.offset))
    ctx.unchecked('stat on a mount')


# ----------------------------------------------------------------


def abz(ctx):
    """The tree of SQUASHFS-DIR-045 and SQUASHFS-DIR-048, uncompressed, with the layout the records state."""
    ctx.file('src/a/f1', ctx.text(60, 'f1'))
    ctx.mkdir('src/b')
    ctx.file('src/z', ctx.text(60, 'z'))
    img = mk(ctx, *RAW)
    a, b, r = (sub(img, p) for p in ('/a', '/b', '/'))
    lists(ctx, a, ['f1'], 'a')
    lists(ctx, r, ['a', 'b', 'z'], 'root')
    ino = [img.lookup(p) for p in ('/a', '/a/f1', '/b', '/z', '/')]
    ctx.check('inode numbers a, f1, b, z, root', [1, 2, 3, 4, 5], [i.inode_number for i in ino])
    ctx.check('inode stream offsets f1, a, b, z, root', [0, 32, 64, 96, 128], [ino[k].soff for k in (1, 0, 2, 3, 4)])
    ctx.check("a's listing: offset, bytes; root's: offset, bytes", (0, 22, 22, 39), (a.soff, a.length, r.soff, r.length))
    ctx.check('directory table: bytes, blocks', (61, 1), (img.dir_table.length, len(img.dir_table.blocks)))
    ctx.check('file_size, nlink, parent of a', (25, 2, 5), (a.inode.file_size, a.inode.nlink, a.inode.parent_inode))
    ctx.check('file_size, nlink, parent of b', (3, 2, 5), (b.inode.file_size, b.inode.nlink, b.inode.parent_inode))
    ctx.check('file_size, nlink, parent of the root', (42, 4, 6), (r.inode.file_size, r.inode.nlink, r.inode.parent_inode))
    ctx.check('f1 and z are in the fragment block', True, all(i.fragment != 0xFFFFFFFF for i in (ino[1], ino[3])))
    return img


@route('SQUASHFS-DIR-044', 0)
def bad_type(ctx):
    img = abz(ctx)
    img = ctx.edit(img, 0, img.dir(img.root).entries[0], 2)
    d = img.dir(img.root)
    ctx.check('entry a: type', 2, d.entries[0].type)
    ctx.check('inode type of /a', 1, img.lookup('/a').inode_type)
    lists(ctx, sub(img, '/a'), ['f1'], 'a')
    ctx.unchecked('d_type, stat and lookup on a mount')


def header_value(ctx, value, numbers):
    img = abz(ctx)
    d = img.dir(img.root)
    ctx.check('header inode_number, differences', (1, [0, 2, 3]),
              (d.headers[0].inode_number, [e.inode_number for e in d.entries]))
    img = ctx.edit(img, 0, d.headers[0], value)
    d = img.dir(img.root)
    lists(ctx, d, ['a', 'b', 'z'], 'after the edit')
    ctx.check('computed numbers a, b, z (32 bits)', numbers, [e.number & 0xFFFFFFFF for e in d.entries])
    ctx.unchecked('d_ino, lookup and stat on a mount')


@route('SQUASHFS-DIR-045', 0)
def header_zero(ctx):
    header_value(ctx, 0, [0, 2, 3])


@route('SQUASHFS-DIR-045', 1)
def header_wrap(ctx):
    header_value(ctx, 0xFFFFFFFF, [0xFFFFFFFF, 1, 2])


F12 = b'\xff\xff\xff\xffzzzzzzzz'


@route('SQUASHFS-DIR-047', 0)
def zero_run(ctx):
    ctx.file(b'src/d0/' + F12)
    ctx.file('src/d1/x')
    img = mk(ctx, *RAW)
    d0, d1 = sub(img, '/d0'), sub(img, '/d1')
    ctx.check("d0's listing: offset, bytes, name", (0, 32, [F12]), (d0.soff, d0.length, d0.names))
    ctx.check("d1's listing: offset, bytes; offset field, file_size", (32, 21, 32, 24),
              (d1.soff, d1.length, d1.inode.offset, d1.inode.file_size))
    img = ctx.edit(img, 0, d1.inode, 36)
    img = ctx.edit(img, 1, img.lookup('/d1'), 20)
    ino = img.lookup('/d1')
    ctx.check('file_size, offset read', (36, 20), (ino.file_size, ino.offset))
    s = img.dir_table.read(ino.offset, ino.file_size - 3)
    ctx.check('the first header: count', 0xFFFFFFFF, struct.unpack_from('<I', s, 0)[0])
    ctx.check('the second header and entry: count, name size field, name', (0, 0, b'x'),
              (struct.unpack_from('<I', s, 12)[0], struct.unpack_from('<H', s, 30)[0], s[32:]))
    ctx.check('d0 is unchanged', [F12], sub(img, '/d0').names)
    ctx.unchecked('listing d1 on a mount (the parser refuses a count field above 255)')


@route('SQUASHFS-DIR-048', 0)
def shared_dir(ctx):
    img = abz(ctx)
    e = img.dir(img.root).entries[1]
    ctx.check('entry b: offset, difference', (64, 2), (e.offset, e.inode_number))
    img = ctx.edit(img, 0, e, 32)
    img = ctx.edit(img, 1, img.dir(img.root).entries[1], 0)
    d = img.dir(img.root)
    lists(ctx, d, ['a', 'b', 'z'], 'root')
    a, b = img.lookup('/a'), img.lookup('/b')
    ctx.check('both names lead to one inode, number 1', (a.soff, 1, 1), (b.soff, a.inode_number, d.entries[1].number))
    ctx.check('entry types of a, b', [1, 1], types(d)[:2])
    lists(ctx, sub(img, '/b'), ['f1'], 'b')
    ctx.unchecked('the dentry moves on a mount')


@route('SQUASHFS-DIR-049', 0)
def size_below_3(ctx):
    for value in (0, 1, 2):
        with ctx.variant(str(value)):
            ctx.mkdir('src/empty')
            ctx.file('src/f', 'x\n')
            img = mk(ctx, *RAW)
            ino = img.lookup('/empty')
            ctx.check('file_size before', 3, ino.file_size)
            if value:
                ctx.deviation("the record's variants and `how` give 1 and 2 as further values")
            img = ctx.edit(img, 0, ino, value)
            ino = img.lookup('/empty')
            ctx.check('file_size read', value, ino.file_size)
            ctx.check('entries', [], img.dir(ino).names)
            ctx.unchecked('mount, ls and lookup')
