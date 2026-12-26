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


def one_entry_dir(ctx, img):
    d = sub(img, '/d')
    lists(ctx, d, ['a.txt'])
    basic(ctx, d)
    ctx.check('listing bytes', 25, d.length)
    ctx.check('file_size', 28, d.inode.file_size)
    ctx.check('header count fields', [0], counts(d))
    ctx.check('entry size field, type', (4, 2), (d.entries[0].size, d.entries[0].type))


@route('SQUASHFS-DIR-002', 0)
def one_mk(ctx):
    ctx.file('src/d/a.txt', 'x\n')
    one_entry_dir(ctx, mk(ctx))


@route('SQUASHFS-DIR-002', 1)
def one_gen(ctx):
    ctx.file('src/d/a.txt', 'x\n')
    one_entry_dir(ctx, gen(ctx))


def offset_dir(ctx, img):
    s, r = sub(img, '/sub'), sub(img)
    lists(ctx, s, ['f'], 'sub')
    lists(ctx, r, ['sub'], 'root')
    ctx.check("sub's listing: start_block, offset, bytes", (0, 0, 21),
              (s.inode.start_block, s.inode.offset, s.length))
    basic(ctx, r, 'root')
    ctx.check('root: start_block, offset', (0, 21), (r.inode.start_block, r.inode.offset))
    ctx.check('superblock root_inode leads to the root', r.inode.ref,
              (img.sb.root_inode >> 16, img.sb.root_inode & 0xFFFF))


@route('SQUASHFS-DIR-003', 0)
def offset_mk(ctx):
    ctx.file('src/sub/f', 'x\n')
    offset_dir(ctx, mk(ctx))


@route('SQUASHFS-DIR-003', 1)
def offset_gen(ctx):
    ctx.file('src/sub/f', 'x\n')
    offset_dir(ctx, gen(ctx))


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


def parents(ctx, img):
    a, b, f = img.lookup('/a'), img.lookup('/a/b'), img.lookup('/a/b/f')
    ctx.check("a: parent_inode is the root's number", img.root.inode_number, a.parent_inode)
    ctx.check("b: parent_inode is a's number", a.inode_number, b.parent_inode)
    return a, b, f


@route('SQUASHFS-DIR-006', 0)
def parents_mk(ctx):
    ctx.file('src/a/b/f', 'x\n')
    img = mk(ctx)
    a, b, f = parents(ctx, img)
    ctx.check('inode numbers a, b, f, root', (1, 2, 3, 4),
              (a.inode_number, b.inode_number, f.inode_number, img.root.inode_number))
    ctx.check('parent_inode of a, b, root', (4, 1, 5), (a.parent_inode, b.parent_inode, img.root.parent_inode))


@route('SQUASHFS-DIR-006', 1)
def parents_gen(ctx):
    ctx.file('src/a/b/f', 'x\n')
    img = gen(ctx)
    parents(ctx, img)
    ctx.check("root: parent_inode", 0, img.root.parent_inode)


def nlink_tree(ctx):
    ctx.mkdir('src/p/s1')
    ctx.mkdir('src/p/s2')
    ctx.file('src/p/f', 'x\n')


@route('SQUASHFS-DIR-007', 0)
def nlink_mk(ctx):
    nlink_tree(ctx)
    img = mk(ctx)
    ctx.check('p: nlink (subdirectories + 2)', 4, img.lookup('/p').nlink)
    ctx.check('empty directories: nlink', (2, 2), (img.lookup('/p/s1').nlink, img.lookup('/p/s2').nlink))
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-DIR-007', 1)
def nlink_gen(ctx):
    nlink_tree(ctx)
    img = gen(ctx)
    ctx.check('empty directories: nlink', (2, 2), (img.lookup('/p/s1').nlink, img.lookup('/p/s2').nlink))
    n = img.lookup('/p').nlink
    ctx.expect('p: nlink above 2', n > 2, n)
    ctx.note(f'gensquashfs stores nlink {n} for p (2 subdirectories, 1 file)')
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-DIR-008', 0)
def no_index(ctx):
    names = numbered(257, '{:04d}')
    files(ctx, 'src/big', names)
    d = sub(mk(ctx), '/big')
    lists(ctx, d, names)
    extended(ctx, d, 'big')
    ctx.check('i_count', 0, d.inode.i_count)
    ctx.check('xattr', 0xFFFFFFFF, d.inode.xattr)
    ctx.check('listing bytes', 3108, d.length)
    ctx.check('file_size', 3111, d.inode.file_size)
    ctx.check('inode bytes', 40, d.inode.nbytes)
    ctx.check('header count fields', [255, 0], counts(d))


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


def linked(ctx, img, header, diffs, shown):
    d = sub(img, '/b')
    lists(ctx, d, ['g', 'h', 'i', 'j'], 'b')
    ctx.check('one header', 1, len(d.headers))
    ctx.check('header inode_number', header, d.headers[0].inode_number)
    ctx.check('entry differences g, h, i, j', diffs, [e.inode_number for e in d.entries])
    ctx.check('inode numbers shown g, h, i, j', shown, [e.number for e in d.entries])
    ctx.check('h is a/f', img.entry_inode(img.entry('/a/f')).soff, img.lookup('/b/h').soff)
    ctx.check('i is g', img.lookup('/b/g').soff, img.lookup('/b/i').soff)
    ctx.check('entry types', [2, 2, 2, 2], types(d))
    ctx.check('inode_type of g, h (extended file)', (9, 9), (img.lookup('/b/g').inode_type, img.lookup('/b/h').inode_type))
    ctx.check('inode block of all entries', 0, d.headers[0].start_block)
    ctx.unchecked('ls -i on a mount')
    return d


@route('SQUASHFS-DIR-013', 0)
def links_mk(ctx):
    for n, p in enumerate(('a/f', 'b/g', 'b/j')):
        ctx.file('src/' + p, ctx.text(50, n))
    ctx.hardlink('src/b/h', 'src/a/f')
    ctx.hardlink('src/b/i', 'src/b/g')
    img = mk(ctx)
    linked(ctx, img, 4, [0, -2, 0, 1], [4, 2, 4, 5])
    ctx.check('numbers of a, a/f, b, b/g, b/j', [1, 2, 3, 4, 5],
              [img.lookup(p).inode_number for p in ('/a', '/a/f', '/b', '/b/g', '/b/j')])


@route('SQUASHFS-DIR-013', 1)
def links_gen(ctx):
    for n, p in enumerate(('a/f', 'b/g', 'b/j')):
        ctx.file('in/' + p, ctx.text(50, n))
    ctx.file('in/list', 'file a/f 0644 0 0\nfile b/g 0644 0 0\nlink b/h 0 0 0 a/f\nlink b/i 0 0 0 b/g\n'
                        'file b/j 0644 0 0\n')
    img = gen(ctx, '--pack-file', 'in/list')
    linked(ctx, img, 2, [0, -1, 0, 1], [2, 1, 2, 3])
    ctx.check('numbers of a/f, b/g, b/j, a, b', [1, 2, 3, 4, 5],
              [img.lookup(p).inode_number for p in ('/a/f', '/b/g', '/b/j', '/a', '/b')])


@route('SQUASHFS-DIR-014', 0)
def number_distance(ctx):
    ctx.choice('a and b lie in /p; a directory /0pad before p holds 0 or 1 files so that a\'s inode starts an inode block')
    for n, pad in ((32766, 1), (32767, 0)):
        with ctx.variant(f'N={n}'):
            files(ctx, 'src/0pad', numbered(pad))
            files(ctx, 'src/p/a', numbered(n, 'f{:05d}'))
            ctx.file('src/p/b')
            img = mk(ctx)
            d = sub(img, '/p')
            lists(ctx, d, ['a', 'b'], 'p')
            a, b = img.lookup('/p/a'), img.lookup('/p/b')
            ctx.check("b's number - a's number", n + 1, b.inode_number - a.inode_number)
            ctx.check("a's and b's inodes are in one inode block", a.ref[0], b.ref[0])
            if n == 32766:
                ctx.check('one run', [1], counts(d))
                ctx.check('differences', [0, 32767], [e.inode_number for e in d.entries])
            else:
                ctx.check('two runs', [0, 0], counts(d))
                ctx.check('differences', [0, 0], [e.inode_number for e in d.entries])


@route('SQUASHFS-DIR-014', 1)
def number_extremes(ctx):
    files(ctx, 'src/d', ['x', 'y'])
    img = mk(ctx, *RAW)
    d = sub(img, '/d')
    lists(ctx, d, ['x', 'y'])
    with open(img.path, 'rb') as f:
        fresh = f.read()
    for i, value in enumerate((-32768, 32767)):
        if i:
            ctx.deviation("the second image takes the second value the edit's text names (FF 7F)")
            with open(img.path, 'wb') as f:
                f.write(fresh)
            img = ctx.image()
            d = sub(img, '/d')
        img = ctx.edit(img, 0, d.entries[1], value)
        d = sub(img, '/d')
        parsed(ctx, d)
        ctx.check(f'{value}: one header', 1, len(d.headers))
        ctx.check(f'{value}: difference read', value, d.entries[1].inode_number)
        ctx.check(f'{value}: number', d.headers[0].inode_number + value, d.entries[1].number)


@route('SQUASHFS-DIR-015', 0)
def offsets(ctx):
    files(ctx, 'src/d', numbered(300))
    img = mk(ctx, '-noI')
    d = sub(img, '/d')
    lists(ctx, d, numbered(300))
    ctx.check('header count fields', [255, 43], counts(d))
    ctx.check('header start_block', [0, 8194], [h.start_block for h in d.headers])
    ctx.check('entry offsets', [(i % 256) * 32 for i in range(300)], [e.offset for e in d.entries])
    ctx.check('entry 255 offset', 8160, d.entries[255].offset)
    ctx.check('every entry resolves to its inode', [e.number for e in d.entries],
              [img.entry_inode(e).inode_number for e in d.entries])
    ctx.unchecked('ls -l on a mount')


F20 = numbered(400, 'f{:019d}')


def crossing(ctx, img, h, cnt, end):
    d = sub(img, '/d')
    lists(ctx, d, F20)
    extended(ctx, d)
    ctx.check('the listing starts the directory table', 0, d.soff)
    ctx.check('header positions', h, heads(d))
    ctx.check('header count fields', cnt, counts(d))
    ctx.check('listing bytes', end, d.length)
    e = d.headers[2].entries[0]
    ctx.check('first entry of run 3: listing byte of fixed part and of name', (8184, 8192), (e.lpos, e.lpos + 8))
    found(ctx, img, d, [e.name])
    return d


@route('SQUASHFS-DIR-016', 0)
def crossing_mk(ctx):
    files(ctx, 'src/d', F20)
    d = crossing(ctx, mk(ctx), [0, 7180, 8172], [255, 34, 108], 11236)
    ctx.check('i_count', 1, d.inode.i_count)
    ctx.check('index positions', [8172], [x.index for x in d.inode.index])


@route('SQUASHFS-DIR-016', 1)
def crossing_gen(ctx):
    files(ctx, 'src/d', F20)
    d = crossing(ctx, gen(ctx), [0, 7180, 8172, 8212], [255, 34, 0, 107], 11248)
    ctx.check('file_size', 11251, d.inode.file_size)
    ctx.check('i_count', 4, d.inode.i_count)
    ctx.check('index positions', [0, 7180, 8172, 8212], [x.index for x in d.inode.index])


F100 = numbered(120, 'f{:099d}')


def size_split(ctx, img, h, cnt, itype):
    d = sub(img, '/d')
    lists(ctx, d, F100)
    ctx.check('d: inode_type', itype, d.inode.inode_type)
    ctx.check('header positions', h, heads(d))
    ctx.check('header count fields', cnt, counts(d))
    return d


@route('SQUASHFS-DIR-017', 0)
def size_mk(ctx):
    files(ctx, 'src/d', F100)
    d = size_split(ctx, mk(ctx), [0, 8112], [74, 44], 8)
    ctx.check('i_count', 1, d.inode.i_count)
    ctx.check('index entry: position, name', [(8112, F100[75])], [(x[0], x[3]) for x in index(d)])


@route('SQUASHFS-DIR-017', 1)
def size_gen(ctx):
    files(ctx, 'src/d', F100)
    d = size_split(ctx, gen(ctx), [0, 8112, 8232], [74, 0, 43], 1)
    ctx.check('no index (basic inode)', [], list(getattr(d.inode, 'index', [])))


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


@route('SQUASHFS-DIR-019', 0)
def extended_types_mk(ctx):
    files(ctx, 'src/big', numbered(257))
    ctx.file('src/x', 'x\n', xattrs={'user.k': 'v'})
    img = mk(ctx)
    d = img.dir(img.root)
    lists(ctx, d, ['big', 'x'])
    ctx.check('entry types of big, x', [1, 2], types(d))
    ctx.check('inode types of big, x', [8, 9], [img.entry_inode(e).inode_type for e in d.entries])


@route('SQUASHFS-DIR-019', 1)
def extended_types_gen(ctx):
    files(ctx, 'src/big', numbered(256))
    img = gen(ctx)
    d = img.dir(img.root)
    lists(ctx, d, ['big'])
    ctx.check('entry type of big', [1], types(d))
    ctx.check('inode type of big', 8, img.lookup('/big').inode_type)


# ----------------------------------------------------------------

@route('SQUASHFS-DIR-020', 0)
def type_8(ctx):
    ctx.file('src/a.txt', 'x\n')
    img = mk(ctx, *RAW)
    d = img.dir(img.root)
    lists(ctx, d, ['a.txt'])
    ctx.check('header, entry, type field: stream offsets', (0, 12, 16),
              (d.headers[0].soff, d.entries[0].soff, d.entries[0].soff + 4))
    img = ctx.edit(img, 0, d.entries[0], 8)
    d = img.dir(img.root)
    ctx.check('entry type read', [8], types(d))
    found(ctx, img, d, [b'a.txt'])
    ctx.unchecked('the short listing and the kernel message on a mount')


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


SORTED = {'onlydirs': (['sub-b', 'sub-a', 'Sub-c'], []),
          'onlyfiles': ([], ['b.txt', 'a.txt', 'B.txt']),
          'mixed': (['zdir', 'mdir'], ['afile', 'Mfile', 'Zfile'])}
ORDER = {'onlydirs': ['Sub-c', 'sub-a', 'sub-b'], 'onlyfiles': ['B.txt', 'a.txt', 'b.txt'],
         'mixed': ['Mfile', 'Zfile', 'afile', 'mdir', 'zdir']}


def sorted_tree(ctx):
    for top, (dirs, fs) in SORTED.items():
        ctx.mkdir(f'src/{top}')
        for n in dirs:
            ctx.mkdir(f'src/{top}/{n}')
        for n in fs:
            ctx.file(f'src/{top}/{n}', 'x\n')


def sorted_check(ctx, img):
    for top, want in ORDER.items():
        d = sub(img, '/' + top)
        parsed(ctx, d, top)
        ctx.check(f'{top}: stored order', want, names_of(d))
        ctx.check(f'{top}: entry types', [1 if n in SORTED[top][0] else 2 for n in want], types(d))
        found(ctx, img, d, d.names)


@route('SQUASHFS-DIR-022', 0)
def sorted_mk(ctx):
    sorted_tree(ctx)
    img = mk(ctx)
    sorted_check(ctx, img)
    ctx.check('nlink of onlydirs, onlyfiles', (5, 2), (img.lookup('/onlydirs').nlink, img.lookup('/onlyfiles').nlink))


@route('SQUASHFS-DIR-022', 1)
def sorted_gen(ctx):
    sorted_tree(ctx)
    sorted_check(ctx, gen(ctx))


@route('SQUASHFS-DIR-022', 2)
def sorted_sqfstar(ctx):
    members = []
    for top, (dirs, fs) in SORTED.items():
        members.append(ctx.member(top, 'dir', mode=0o755))
        members += [ctx.member(f'{top}/{n}', 'dir', mode=0o755) for n in dirs]
        members += [ctx.member(f'{top}/{n}', data='x\n') for n in fs]
    ctx.tar('src.tar', members)
    ctx.run('sqfstar', 'out.sqfs', stdin='src.tar')
    sorted_check(ctx, ctx.image())


D200 = numbered(200)


def two_block_tree(ctx):
    for i, n in enumerate(D200):
        ctx.file(f'src/d/{n}', ctx.random(16384, i))


def two_block(ctx, img):
    d = sub(img, '/d')
    lists(ctx, d, D200)
    basic(ctx, d)
    ctx.check('header count fields', [170, 28], counts(d))
    ctx.check('start_block of the runs', [0, img.inode_table.blocks[0].stored + 2], [h.start_block for h in d.headers])
    ctx.check('listing bytes', 2424, d.length)
    ctx.check('file_size', 2427, d.inode.file_size)
    inodes = [img.entry_inode(e) for e in d.entries]
    ctx.check('file inode sizes', {48}, {i.nbytes for i in inodes})
    ctx.check('file inode k starts at stream offset 48k', [48 * k for k in range(200)], [i.soff for i in inodes])
    ctx.check('every entry resolves to its inode', [e.number for e in d.entries], [i.inode_number for i in inodes])
    ctx.check('content of the first and last file', (ctx.random(16384, 0), ctx.random(16384, 199)),
              (img.content(inodes[0]), img.content(inodes[-1])))
    ctx.unchecked('readdir position across the second header on a mount')
    return d


@route('SQUASHFS-DIR-023', 0)
def two_block_mk(ctx):
    two_block_tree(ctx)
    img = mk(ctx, '-b', '4096', '-noI')
    d = two_block(ctx, img)
    ctx.check('start_block of run 2', 8194, d.headers[-1].start_block)
    ctx.check('header inode_numbers', [2, 173], [h.inode_number for h in d.headers])
    ctx.check('numbers of d and the root, parent of d', (1, 202, 202),
              (d.inode.inode_number, img.root.inode_number, d.inode.parent_inode))
    ctx.check('file numbers', list(range(2, 202)), [e.number for e in d.entries])
    ctx.check('entry offset of file 171', 16, d.entries[171].offset)


@route('SQUASHFS-DIR-023', 1)
def two_block_gen(ctx):
    two_block_tree(ctx)
    d = two_block(ctx, gen(ctx, '-b', '4096', '-D', 'src'))
    ctx.note(f'start_block of run 2 is {d.headers[-1].start_block}')


@route('SQUASHFS-DIR-024', 0)
def short_size(ctx):
    two_block_tree(ctx)
    img = mk(ctx, '-b', '4096', *RAW)
    d = two_block(ctx, img)
    ctx.check('run 1 bytes', 2064, d.headers[1].lpos)
    img = ctx.edit(img, 0, d.inode, 2067)
    d = sub(img, '/d')
    parsed(ctx, d)
    ctx.check('entries read', D200[:171], names_of(d))
    found(ctx, img, d, [n.encode() for n in D200[:171]])
    found(ctx, img, d, [n.encode() for n in D200[171:]], 'absent', 'names of run 2')


@route('SQUASHFS-DIR-025', 0)
def count_too_high(ctx):
    files(ctx, 'src', ['a', 'b', 'c'])
    img = mk(ctx, *RAW, '-no-exports', '-all-root')
    d = img.dir(img.root)
    lists(ctx, d, ['a', 'b', 'c'])
    ctx.check('header count fields', [2], counts(d))
    ctx.check('no export table', None, img.export)
    ctx.check('one id', 1, img.sb.no_ids)
    end = img.dir_table.blocks[-1].end
    ctx.check("the listing ends where its metadata block's payload ends", img.dir_table.length, d.soff + d.length)
    ctx.check('the next block is the id block, stored raw, 4 bytes', (end, 4, False),
              (img.ids.words[0], img.ids.stream.blocks[0].stored, img.ids.stream.blocks[0].compressed))
    ctx.check('the id index pointer follows it', img.ids.stream.blocks[0].end, img.sb.id_table_start)
    img = ctx.edit(img, 0, d.headers[0], 255)
    d = img.dir(img.root)
    ctx.check('header count read', [255], counts(d))
    ctx.check('entries read before the failure', ['a', 'b', 'c'], names_of(d)[:3])
    ctx.unchecked('the kernel message and short listing on a mount')


@route('SQUASHFS-DIR-026', 0)
def empty_root_mk(ctx):
    ctx.mkdir('emptydir')
    empty_root(ctx, mk(ctx, src='emptydir'))


def empty_root(ctx, img):
    r = img.root
    ctx.check('root: inode_type, file_size, nlink', (1, 3, 2), (r.inode_type, r.file_size, r.nlink))
    ctx.check('root: headers and entries', ([], []), (img.dir(r).headers, img.dir(r).entries))
    ctx.check('one inode', 1, len(img.inodes))
    ctx.check('no data blocks: the inode table starts at byte 96', 96, img.sb.inode_table_start)
    ctx.unchecked('mount and ls -la')


@route('SQUASHFS-DIR-026', 1)
def empty_root_gen(ctx):
    ctx.mkdir('emptydir')
    empty_root(ctx, gen(ctx, '-D', 'emptydir'))


@route('SQUASHFS-DIR-026', 2)
def empty_root_sqfstar(ctx):
    ctx.file('empty.tar', bytes(1024))
    ctx.run('sqfstar', 'out.sqfs', stdin='empty.tar')
    empty_root(ctx, ctx.image())


def twice(ctx, img):
    d = sub(img, '/d')
    lists(ctx, d, ['link', 'orig'])
    a, b = d.entries
    ctx.check('one run', 1, len(d.headers))
    ctx.check('equal inode_number differences and offsets', (a.inode_number, a.offset), (b.inode_number, b.offset))
    ino = img.entry_inode(a)
    ctx.check('inode_type 9, nlink 2', (9, 2), (ino.inode_type, ino.nlink))
    ctx.check('content', b'few bytes\n', img.content(ino))
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-DIR-027', 0)
def twice_mk(ctx):
    ctx.file('src/d/orig', 'few bytes\n')
    ctx.hardlink('src/d/link', 'src/d/orig')
    twice(ctx, mk(ctx))


@route('SQUASHFS-DIR-027', 1)
def twice_tar(ctx):
    ctx.tar('in.tar', [ctx.member('d/orig', data='few bytes\n'), ctx.member('d/link', 'hardlink', link='d/orig')])
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    twice(ctx, ctx.image())


CHAIN = [''] + ['/'.join(f'd{j}' for j in range(1, i + 1)) for i in range(1, 11)]


def chain_tree(ctx):
    for i in range(1, 11):
        ctx.mkdir('src/' + CHAIN[i])
    ctx.file(f'src/{CHAIN[1]}/x', 'x\n')
    ctx.file(f'src/{CHAIN[2]}/y', 'y\n')
    ctx.file(f'src/{CHAIN[10]}/bottom', 'b\n')


def chain(ctx, img, root_parent):
    ds = [sub(img, '/' + p) for p in CHAIN]
    for i, d in enumerate(ds):
        parsed(ctx, d, f'depth {i}')
        ctx.check(f'depth {i}: one header', 1, len(d.headers))
    ctx.check('parent_inode of d1..d10', [d.inode.inode_number for d in ds[:-1]], [d.inode.parent_inode for d in ds[1:]])
    ctx.check('parent_inode of the root', root_parent(img), img.root.parent_inode)
    ctx.check('each directory has its own listing', 11, len({d.soff for d in ds}))
    ctx.check("the root's listing is last", max(d.soff for d in ds), ds[0].soff)
    ctx.check('the deepest file', b'b\n', img.content(img.lookup(f'/{CHAIN[10]}/bottom')))
    return ds


@route('SQUASHFS-DIR-028', 0)
def chain_mk(ctx):
    chain_tree(ctx)
    img = mk(ctx)
    ds = chain(ctx, img, lambda i: i.sb.inodes + 1)
    ctx.check('inodes written deepest first', sorted((d.inode.soff for d in ds), reverse=True), [d.inode.soff for d in ds])
    ctx.check('root inode last', img.inodes[-1].soff, img.root.soff)


@route('SQUASHFS-DIR-028', 1)
def chain_gen(ctx):
    chain_tree(ctx)
    chain(ctx, gen(ctx), lambda i: 0)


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


def mixed(ctx, img):
    s, b = sub(img, '/small'), sub(img, '/big')
    lists(ctx, s, ['a', 'b', 'c'], 'small')
    lists(ctx, b, numbered(300), 'big')
    ctx.check('inode_type of small, big, root', (1, 8, 1), (s.inode.inode_type, b.inode.inode_type, img.root.inode_type))


def mixed_tree(ctx):
    files(ctx, 'src/small', ['a', 'b', 'c'])
    files(ctx, 'src/big', numbered(300))


@route('SQUASHFS-DIR-031', 0)
def mixed_mk(ctx):
    mixed_tree(ctx)
    mixed(ctx, mk(ctx))


@route('SQUASHFS-DIR-031', 1)
def mixed_gen(ctx):
    mixed_tree(ctx)
    mixed(ctx, gen(ctx))


@route('SQUASHFS-DIR-032', 0)
def threshold_mk(ctx):
    files(ctx, 'src/d256', numbered(256))
    files(ctx, 'src/c257', numbered(257))
    img = mk(ctx)
    for value, name, itype in (('256', 'd256', 1), ('257', 'c257', 8)):
        with ctx.variant(value):
            d = sub(img, f'/{name}')
            lists(ctx, d, numbered(int(value)))
            ctx.check('inode_type', itype, d.inode.inode_type)
            if value == '257':
                ctx.check('i_count', 0, d.inode.i_count)
                ctx.check('listing bytes', 3108, d.length)
                ctx.check('header count fields', [255, 0], counts(d))
                ctx.check('file inodes of c257 start at stream offset 0', 0, img.lookup('/c257/f000').soff)
            else:
                ctx.check('listing bytes (2 headers)', 3096, d.length)
                ctx.check('header count fields (254 entries, then 2)', [253, 1], counts(d))


@route('SQUASHFS-DIR-032', 1)
def threshold_gen(ctx):
    for value, n, itype in (('256', 256, 8), ('257', 257, 8)):
        with ctx.variant(value):
            files(ctx, 'src/d', numbered(n))
            d = sub(gen(ctx), '/d')
            lists(ctx, d, numbered(n))
            ctx.check('inode_type', itype, d.inode.inode_type)
            if n == 257:
                ctx.check('header count fields', [255, 0], counts(d))
    with ctx.variant('255'):
        files(ctx, 'src/d', numbered(255))
        d = sub(gen(ctx), '/d')
        lists(ctx, d, numbered(255))
        ctx.check('inode_type', 1, d.inode.inode_type)


@route('SQUASHFS-DIR-033', 0)
def bytes_switch(ctx):
    over = numbered(128, 'n{:055d}')
    under = numbered(127, 'n{:055d}') + ['z' * 55]
    files(ctx, 'src/over', over)
    files(ctx, 'src/under', under)
    img = mk(ctx)
    o, u = sub(img, '/over'), sub(img, '/under')
    lists(ctx, o, over, 'over')
    lists(ctx, u, under, 'under')
    ctx.check('byte_count of under, over', (8191, 8192),
              tuple(sum(8 + len(e.name) for e in d.entries) for d in (u, o)))
    basic(ctx, u, 'under')
    extended(ctx, o, 'over')
    ctx.check('over: i_count', 1, o.inode.i_count)
    ctx.check('over: index position and name', [(8140, over[127])], [(x[0], x[3]) for x in index(o)])
    ctx.check('over: header positions', [0, 8140], heads(o))
    ctx.check('over: inode bytes', 108, o.inode.nbytes)
    ctx.check('under: header positions', [0, 8012, 8152], heads(u))
    ctx.check("inode table: end of over's inode", 4204, o.inode.soff + o.inode.nbytes)
    ctx.check("under's 126th file inode", 8204, img.entry_inode(u.entries[125]).soff)


def five(ctx, img):
    d = img.dir(img.root)
    lists(ctx, d, list('abcde'))
    ctx.check('header count fields', [4], counts(d))
    ctx.check('header inode_number', 1, d.headers[0].inode_number)
    ctx.check('differences', [0, 1, 2, 3, 4], [e.inode_number for e in d.entries])
    ctx.check('entry offsets', [0, 32, 64, 96, 128], [e.offset for e in d.entries])


@route('SQUASHFS-DIR-034', 0)
def five_mk(ctx):
    files(ctx, 'src', list('cadeb'))
    five(ctx, mk(ctx))


@route('SQUASHFS-DIR-034', 1)
def five_gen(ctx):
    files(ctx, 'src', list('cadeb'))
    five(ctx, gen(ctx))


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


def dots(ctx, img):
    e, f = sub(img, '/empty'), sub(img, '/full')
    ctx.check('empty: file_size, entries', (3, []), (e.inode.file_size, e.names))
    lists(ctx, f, ['f'], 'full')
    ctx.check('full: file_size', 12 + 8 + 1 + 3, f.inode.file_size)
    ctx.expect('no stored . or ..', not {b'.', b'..'} & set(img.dir(img.root).names + f.names + e.names))
    ctx.check('parent_inode of empty, full', (img.root.inode_number,) * 2,
              (e.inode.parent_inode, f.inode.parent_inode))
    ctx.unchecked('ls -a on a mount')


def dots_tree(ctx):
    ctx.mkdir('src/empty')
    ctx.file('src/full/f', 'x\n')


@route('SQUASHFS-DIR-036', 0)
def dots_mk(ctx):
    dots_tree(ctx)
    img = mk(ctx)
    dots(ctx, img)
    ctx.check('root parent_inode', img.sb.inodes + 1, img.root.parent_inode)


@route('SQUASHFS-DIR-036', 1)
def dots_gen(ctx):
    dots_tree(ctx)
    img = gen(ctx)
    dots(ctx, img)
    ctx.check('root parent_inode', 0, img.root.parent_inode)


def only(ctx, img):
    d = img.dir(img.root)
    lists(ctx, d, ['only'])
    ctx.check('root: start_block, offset', (0, 0), (d.inode.start_block, d.inode.offset))
    ctx.check('header count fields', [0], counts(d))
    ctx.check('the file reads', b'x\n', img.content(img.lookup('/only')))


@route('SQUASHFS-DIR-037', 0)
def only_mk(ctx):
    ctx.file('src/only', 'x\n')
    only(ctx, mk(ctx))


@route('SQUASHFS-DIR-037', 1)
def only_gen(ctx):
    ctx.file('src/only', 'x\n')
    only(ctx, gen(ctx))


def all_one_type(ctx, writer):
    for value, top, etype in (('directory (type 1)', 'dirs', 1), ('regular file (type 2)', 'files', 2)):
        with ctx.variant(value):
            names = numbered(300, top[0] + '{:03d}')
            if top == 'dirs':
                for n in names:
                    ctx.mkdir(f'src/dirs/{n}')
            else:
                files(ctx, 'src/files', names)
            img = mk(ctx) if writer == 'mk' else gen(ctx)
            d = sub(img, '/' + top)
            lists(ctx, d, names)
            extended(ctx, d, top)
            ctx.check('header count fields', [255, 43], counts(d))
            ctx.check('entry types', {etype}, set(types(d)))
            ctx.check('listing bytes', 3624, d.length)
            ctx.check('directory metadata blocks', 1, len(img.dir_table.blocks))
            ctx.check('children start at inode stream offset 0, 32 bytes each', [32 * i for i in range(300)],
                      [img.entry_inode(e).soff for e in d.entries])
            if writer == 'mk':
                ctx.check('i_count', 0, d.inode.i_count)


@route('SQUASHFS-DIR-038', 0)
def all_mk(ctx):
    all_one_type(ctx, 'mk')


@route('SQUASHFS-DIR-038', 1)
def all_gen(ctx):
    all_one_type(ctx, 'gen')


# ----------------------------------------------------------------

@route('SQUASHFS-DIR-039', 0)
def header_number(ctx):
    files(ctx, 'src', ['a', 'b', 'c'])
    img = mk(ctx, *RAW)
    d = img.dir(img.root)
    lists(ctx, d, ['a', 'b', 'c'])
    ctx.check('header inode_number, differences', (1, [0, 1, 2]),
              (d.headers[0].inode_number, [e.inode_number for e in d.entries]))
    ctx.check('entry stream offsets', [12, 21, 30], [e.soff - d.soff for e in d.entries])
    img = ctx.edit(img, 0, d.headers[0], 0)
    for i in range(3):
        img = ctx.edit(img, i + 1, img.dir(img.root).entries[i], i + 1)
    d = img.dir(img.root)
    lists(ctx, d, ['a', 'b', 'c'], 'after the edit')
    ctx.check('header inode_number', 0, d.headers[0].inode_number)
    ctx.check('numbers', [1, 2, 3], [e.number for e in d.entries])
    ctx.unchecked('d_ino on a mount')


def abz(ctx):
    """The tree of SQUASHFS-DIR-040 to SQUASHFS-DIR-045 and SQUASHFS-DIR-048, uncompressed, with the layout the records state."""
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


@route('SQUASHFS-DIR-040', 0)
def cycle(ctx):
    img = abz(ctx)
    img = ctx.edit(img, 0, sub(img, '/a').entries[0], 128)
    img = ctx.edit(img, 1, sub(img, '/a').entries[0], 3)
    img = ctx.edit(img, 2, sub(img, '/a').entries[0], 1)
    d = sub(img, '/a')
    parsed(ctx, d)
    ctx.check('the entry: number, type', (5, 1), (d.entries[0].number, d.entries[0].type))
    ctx.check('/a/f1 is the root inode', img.root.soff, img.lookup('/a/f1').soff)
    ctx.unchecked('what the VFS does with the loop')


@route('SQUASHFS-DIR-041', 0)
def bad_offset(ctx):
    img = abz(ctx)
    img = ctx.edit(img, 0, img.lookup('/a'), 8192)
    ctx.check('offset read', 8192, img.lookup('/a').offset)
    ctx.check('the root listing is unchanged', [b'a', b'b', b'z'], img.dir(img.root).names)
    ctx.unchecked('readdir and lookup errors on a mount')


@route('SQUASHFS-DIR-041', 1)
def bad_start(ctx):
    img = abz(ctx)
    img = ctx.edit(img, 0, img.lookup('/a'), 0x01000000)
    v = img.lookup('/a').start_block
    ctx.check('start_block read', 0x01000000, v)
    ctx.expect('past bytes_used', img.sb.directory_table_start + v > img.sb.bytes_used)
    ctx.check('the root listing is unchanged', [b'a', b'b', b'z'], img.dir(img.root).names)
    ctx.unchecked('readdir and lookup errors on a mount')


@route('SQUASHFS-DIR-042', 0)
def truncated(ctx):
    img = abz(ctx)
    ctx.check('the table ends where the listing ends', 22 + 39, img.dir_table.length)
    img = ctx.edit(img, 0, img.root, 100)
    d = img.dir(img.root)
    ctx.check('file_size read', 100, d.inode.file_size)
    ctx.check('entries read before the failure', ['a', 'b', 'z'], names_of(d))
    ctx.expect('the second header cannot be read', d.error is not None and 'outside' in d.error, str(d.error))
    ctx.unchecked('the kernel message on a mount')


@route('SQUASHFS-DIR-043', 0)
def bad_nlink(ctx):
    img = abz(ctx)
    img = ctx.edit(img, 0, img.lookup('/a'), 7)
    ctx.check('nlink of a', 7, img.lookup('/a').nlink)
    lists(ctx, sub(img, '/a'), ['f1'], 'a')
    ctx.unchecked('stat on a mount')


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


@route('SQUASHFS-DIR-046', 0)
def four_runs(ctx):
    az = 'abcdefghijklmnopqrstuvwxyz'
    two = [a + b for a in 'abcdefghijk' for b in az] + ['l' + b for b in 'abcdef']
    three = ['o' + a + b for a in az[:18] for b in az] + ['os' + b for b in 'abcdefgh']
    four = numbered(256, 't{:03d}')
    names = two + three + four
    ctx.check('names of 2, 3, 4 bytes', (292, 476, 256), (len(two), len(three), len(four)))
    ctx.file(f'src/{names[0]}', 'one file\n')
    for n in names[1:]:
        ctx.hardlink(f'src/{n}', f'src/{names[0]}')
    img = mk(ctx, '-noI', '-no-progress')
    d = img.dir(img.root)
    lists(ctx, d, names)
    extended(ctx, d, 'root')
    ctx.check('header count fields', [255] * 4, counts(d))
    ctx.check('header positions', [0, 2572, 5364, 8192], heads(d))
    ctx.check('listing bytes', 11276, d.length)
    ctx.check('file_size', 11279, d.inode.file_size)
    ctx.check('i_count', 1, d.inode.i_count)
    ctx.check('index entry: index, start_block, size, name', [(8192, 8194, 3, 't000')], index(d))
    ctx.check('inode bytes', 56, d.inode.nbytes)
    ctx.check('directory blocks: payload bytes', [8192, 3084], [len(b.data) for b in img.dir_table.blocks])
    ino = img.lookup('/aa')
    ctx.check('the file: inode_type, nlink', (9, 1024), (ino.inode_type, ino.nlink))
    ctx.check('one inode for every entry', (1, {0}),
              (len({(e.header.start_block, e.offset) for e in d.entries}), {e.inode_number for e in d.entries}))
    found(ctx, img, d, d.names)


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


@route('SQUASHFS-DIR-050', 0)
def parent_past_the_root(ctx):
    ctx.run('mksquashfs', '-', 'out.sqfs', '-noappend', '-cpiostyle', '-p', 'newd d 755 0 0', stdin=b'.\n')
    img = ctx.image()
    newd, root = img.lookup('/newd'), img.root
    ctx.check('inode numbers of newd, root', (1, 2), (newd.inode_number, root.inode_number))
    ctx.check('superblock inodes', 2, img.sb.inodes)
    ctx.check('parent_inode of newd, root', (3, 3), (newd.parent_inode, root.parent_inode))
    ctx.check('parent_inode bytes of newd', '03000000', newd.raw(28, 4).hex())
    ctx.check('stream offsets', (0, 32), (newd.soff, root.soff))
    ctx.check('(file_size, nlink) of newd, root', [(3, 2), (27, 3)], [(i.file_size, i.nlink) for i in (newd, root)])
    ctx.unchecked('readdir of /newd on a mount')
