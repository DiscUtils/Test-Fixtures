"""SQUASHFS-FILE: regular file inodes, block lists, tails and data blocks."""
import ctypes
import random
import struct
import zlib

import buildcheck

NONE = 0xFFFFFFFF
BS = 131072
RAW = 0x1000000                     # bit 24 of a block list word: stored uncompressed
ALL_RAW = ('-noI', '-noD', '-noF', '-noX')
NOAP = '-noappend'


def route(case, index):
    """buildcheck.route, and `unchecked` for what only a mount shows where the recipe names nothing itself."""
    def wrap(f):
        def run(ctx):
            f(ctx)
            if not any(n.startswith('unchecked:') for n in ctx.notes):
                ctx.unchecked("what a mounted reader returns (the record's expected)")
        buildcheck.route(case, index)(run)
        return f
    return wrap


# ---------------------------------------------------------------- helpers

def tree(ctx, files, where='src'):
    """The sources: {name: bytes}."""
    ctx.mkdir(where)
    for name, data in files.items():
        ctx.file(f'{where}/{name}', data)


def tar(ctx, files):
    return ctx.tar('in.tar', [ctx.member(n, data=d) for n, d in files.items()])


def mk(ctx, *options, **kw):
    ctx.run('mksquashfs', 'src', 'out.sqfs', *options, **kw)
    return ctx.image()


def gens(ctx, *options):
    ctx.run('gensquashfs', '-D', 'src', *options, 'out.sqfs')
    return ctx.image()


def star(ctx, files, *options):
    ctx.run('sqfstar', *options, 'out.sqfs', stdin=tar(ctx, files))
    return ctx.image()


def reg(ctx, img, path, size, frag=None, off=None, words=None, data=None, start=None, typ=2):
    """A file inode. frag: None = not checked, NONE = no fragment, 'valid' = some fragment."""
    ino = img.lookup(path)
    ctx.need(f'{path}: inode_type', typ, ino.inode_type)
    ctx.check(f'{path}: file_size', size, ino.file_size)
    if typ == 2:
        ctx.check(f'{path}: (offset, size) of start_block, fragment, offset, file_size',
                  [(16, 4), (20, 4), (24, 4), (28, 4)], [ino.layout[k] for k in ('start_block', 'fragment', 'offset', 'file_size')])
    else:
        ctx.check(f'{path}: (offset, size) of start_block, file_size, sparse, nlink, fragment, offset, xattr',
                  [(16, 8), (24, 8), (32, 8), (40, 4), (44, 4), (48, 4), (52, 4)],
                  [ino.layout[k] for k in ('start_block', 'file_size', 'sparse', 'nlink', 'fragment', 'offset', 'xattr')])
    if frag == 'valid':
        ctx.expect(f'{path}: fragment index is valid', img.fragments is not None and ino.fragment < len(img.fragments.entries),
                   ino.fragment)
    elif frag is not None:
        ctx.check(f'{path}: fragment', frag, ino.fragment)
    if off is not None:
        ctx.check(f'{path}: fragment offset field', off, ino.offset)
    if words is not None:
        ctx.check(f'{path}: block list words', words, len(ino.block_list))
        ctx.check(f'{path}: inode size', (32 if typ == 2 else 56) + 4 * words, ino.nbytes)
    if start is not None:
        ctx.check(f'{path}: start_block', start, ino.start_block)
    if data is not None:
        ctx.expect(f'{path}: reads back the source bytes', img.content(ino) == data, f'{len(data)} bytes differ')
    return ino


def words(ino):
    return [f'{w:#010x}' for w in ino.block_list]


def nfrags(ctx, img, n):
    ctx.check('superblock fragments', n, img.sb.fragments)
    ctx.check('fragment table entries', n, len(img.fragments.entries) if img.fragments else 0)


def one(ctx, data, path='f'):
    tree(ctx, {path: data})


# ---------------------------------------------------------------- sizes around the block size

def empty(ctx, img, tools_ng=False):
    i = reg(ctx, img, '/empty', 0, frag=NONE, words=0, data=b'')
    ctx.check('start_block', 0, i.start_block)
    ctx.check('fragment offset field', NONE if tools_ng else 0, i.offset)
    nfrags(ctx, img, 0)
    ctx.unchecked('stat and cat on a mount (nlink 1 is what a basic inode gives)')


@route('SQUASHFS-FILE-001', 0)
def empty_mk(ctx):
    one(ctx, b'', 'empty')
    empty(ctx, mk(ctx, NOAP))


@route('SQUASHFS-FILE-001', 1)
def empty_gen(ctx):
    one(ctx, b'', 'empty')
    empty(ctx, gens(ctx), True)


def one_byte(ctx, img):
    reg(ctx, img, '/f', 1, frag=0, off=0, words=0, data=b'x')
    nfrags(ctx, img, 1)


@route('SQUASHFS-FILE-002', 0)
def byte_mk(ctx):
    one(ctx, b'x')
    one_byte(ctx, mk(ctx, NOAP))


@route('SQUASHFS-FILE-002', 1)
def byte_gen(ctx):
    one(ctx, b'x')
    one_byte(ctx, gens(ctx))


@route('SQUASHFS-FILE-002', 2)
def byte_star(ctx):
    one_byte(ctx, star(ctx, {'f': b'x'}))


def full_block(ctx, img, d):
    i = reg(ctx, img, '/f', BS, frag=NONE, words=1, data=d, start=96)
    ctx.check('block word (raw, 131072)', ['0x01020000'], words(i))
    ctx.check('no compressor options block', False, img.flag('COMP_OPT'))


@route('SQUASHFS-FILE-003', 0)
def block_mk(ctx):
    d = ctx.random(BS, 'f003')
    one(ctx, d)
    full_block(ctx, mk(ctx, NOAP), d)


@route('SQUASHFS-FILE-003', 1)
def block_gen(ctx):
    d = ctx.random(BS, 'f003')
    one(ctx, d)
    img = gens(ctx)
    full_block(ctx, img, d)
    ctx.check('fragment offset field', NONE, img.lookup('/f').offset)


@route('SQUASHFS-FILE-003', 2)
def block_star(ctx):
    d = ctx.random(BS, 'f003')
    full_block(ctx, star(ctx, {'f': d}), d)


def plus_one(ctx, img, d):
    reg(ctx, img, '/f', BS + 1, frag=0, off=0, words=1, data=d)
    nfrags(ctx, img, 1)


@route('SQUASHFS-FILE-004', 0)
def plus_mk(ctx):
    d = ctx.random(BS + 1, 'f004')
    one(ctx, d)
    plus_one(ctx, mk(ctx, '-always-use-fragments', NOAP), d)


@route('SQUASHFS-FILE-004', 1)
def plus_star(ctx):
    d = ctx.random(BS + 1, 'f004')
    plus_one(ctx, star(ctx, {'f': d}), d)


@route('SQUASHFS-FILE-004', 2)
def plus_gen(ctx):
    d = ctx.random(BS + 1, 'f004')
    one(ctx, d)
    plus_one(ctx, gens(ctx), d)


def minus_one(ctx, build, tail_build=None, tail_frags=2):
    d = ctx.random(BS - 1, 'f005')
    img = build({'f': d})
    reg(ctx, img, '/f', BS - 1, frag=0, off=0, words=0, data=d)
    nfrags(ctx, img, 1)
    ctx.check('bytes in the fragment block', BS - 1, len(img.fragment_data(0)))
    for n, want in ((1, 1), (2, 2)):        # "only a further whole small file of 2 bytes or more no longer fits"
        with ctx.variant(f'plus a {n}-byte file'):
            img = build({'f': d, 'g': b'yz'[:n]})
            ctx.check(f'fragments with a further {n}-byte file', want, img.sb.fragments)
    with ctx.variant('tail of a file with full blocks'):
        # expected: separate with mksquashfs -always-use-fragments and sqfstar; gensquashfs packs them into the same one
        img = (tail_build or build)({'a': ctx.random(BS + 100, 'a'), 'b': ctx.random(1000, 'b')})
        ctx.check('fragment blocks for a tail of a file with full blocks and a whole small file', tail_frags, img.sb.fragments)


def mk_of(ctx, *options):
    def build(files):
        tree(ctx, files)
        return mk(ctx, *options)
    return build


def gen_of(ctx, *options):
    def build(files):
        tree(ctx, files)
        return gens(ctx, *options)
    return build


@route('SQUASHFS-FILE-005', 0)
def minus_mk(ctx):
    build = mk_of(ctx, NOAP)
    minus_one(ctx, build, mk_of(ctx, NOAP, '-always-use-fragments'))


@route('SQUASHFS-FILE-005', 1)
def minus_gen(ctx):
    minus_one(ctx, gen_of(ctx), tail_frags=1)


@route('SQUASHFS-FILE-005', 2)
def minus_star(ctx):
    minus_one(ctx, lambda files: star(ctx, files))


def three_blocks(ctx, img, d):
    i = reg(ctx, img, '/f', 3 * BS, frag=NONE, words=3, data=d, start=96)
    ctx.check('inode is 44 bytes', 44, i.nbytes)
    ctx.check('block list offset', 32, i.list_off)
    nfrags(ctx, img, 0)


@route('SQUASHFS-FILE-006', 0)
def three_mk(ctx):
    d = ctx.random(3 * BS, 'f006')
    one(ctx, d)
    three_blocks(ctx, mk(ctx, NOAP), d)


@route('SQUASHFS-FILE-006', 1)
def three_gen(ctx):
    d = ctx.random(3 * BS, 'f006')
    one(ctx, d)
    img = gens(ctx)
    three_blocks(ctx, img, d)
    ctx.check('fragment offset field', NONE, img.lookup('/f').offset)


@route('SQUASHFS-FILE-006', 2)
def three_star(ctx):
    d = ctx.random(3 * BS, 'f006')
    three_blocks(ctx, star(ctx, {'f': d}), d)


def short_last(ctx, img, d, offset):
    i = reg(ctx, img, '/f', 200000, frag=NONE, off=offset, words=2, data=d)
    ctx.check('decoded block lengths', [BS, 68928], [b.length for b in img.blocks(i)])
    ctx.check('decoded bytes of the short block', 68928, len(img.block_data(img.blocks(i)[-1])))
    ctx.check('NO_FRAG flag (0x0010)', True, img.flag('NO_FRAG'))
    nfrags(ctx, img, 0)


@route('SQUASHFS-FILE-007', 0)
def nofrag_mk(ctx):
    d = ctx.random(200000, 'f007')
    one(ctx, d)
    short_last(ctx, mk(ctx, '-no-fragments', NOAP), d, 0)


@route('SQUASHFS-FILE-007', 1)
def nofrag_gen(ctx):
    d = ctx.random(200000, 'f007')
    one(ctx, d)
    ctx.file('list', 'file /f 0644 0 0 f\n')
    ctx.file('sort', '0 [dont_fragment] f\n')
    ctx.run('gensquashfs', '-D', 'src', '-F', 'list', '-S', 'sort', 'out.sqfs')
    short_last(ctx, ctx.image(), d, NONE)


# ---------------------------------------------------------------- huge sizes and offsets

def zeros(ctx, size, name='big'):
    ctx.mkdir('src')
    ctx.sparse(f'src/{name}', size)
    ctx.note(f'the source is {size} bytes of zeros, sparse on tmpfs')


def big(ctx, rel, size, seed):
    """size bytes: a 1 MiB random chunk of its own, repeated (no repeat inside a block or the gzip window)."""
    chunk = ctx.random(1 << 20, seed)
    with open(ctx.path(rel), 'wb') as f:
        for at in range(0, size, len(chunk)):
            f.write(chunk[:size - at])
    ctx.attrs(rel, mode=0o644, mtime=1_000_000_000)


def huge_zero_file(ctx, img, path, size, typ):
    i = reg(ctx, img, path, size, frag=NONE, words=32768, start=96, typ=typ)
    bl = img.blocks(i)
    ctx.check('blocks that are sparse (word 0)', 0, sum(b.hole for b in bl))
    ctx.check('blocks stored compressed', 32768, sum(b.compressed for b in bl))
    ctx.check('decoded length of the last block', size - 32767 * BS, len(img.block_data(bl[-1])))
    ctx.expect('first block decodes to zeros', img.block_data(bl[0]) == bytes(BS))
    last_meta = img.inode_table.ref(i.soff + i.nbytes - 1)[0]
    ctx.check('metadata blocks the inode spans', 17,
              1 + [b.start for b in img.inode_table.blocks].index(last_meta)
              - [b.start for b in img.inode_table.blocks].index(i.ref[0]))
    ctx.unchecked('stat and reading on a mount')
    return i


@route('SQUASHFS-FILE-008', 0)
def max32(ctx):
    zeros(ctx, NONE)
    img = mk(ctx, '-no-sparse', NOAP, timeout=800)
    i = huge_zero_file(ctx, img, '/big', NONE, 2)
    ctx.check('block list bytes', 131072, 4 * len(i.block_list))
    ctx.check('inode size', 131104, i.nbytes)


def lreg_4g(ctx, img, tools_ng):
    i = huge_zero_file(ctx, img, '/big', 1 << 32, 9)
    ctx.check('sparse', 0, i.sparse)
    ctx.check('nlink', 1, i.nlink)
    ctx.check('xattr', NONE, i.xattr)
    return i


@route('SQUASHFS-FILE-009', 0)
def four_g_mk(ctx):
    zeros(ctx, 1 << 32)
    lreg_4g(ctx, mk(ctx, '-no-sparse', NOAP, timeout=800), False)


@route('SQUASHFS-FILE-009', 1)
def four_g_gen(ctx):
    zeros(ctx, 1 << 32)
    ctx.file('sort', '0 [nosparse] big\n')
    ctx.run('gensquashfs', '--sort-file', 'sort', '-D', 'src', 'out.sqfs', timeout=800)
    lreg_4g(ctx, ctx.image(), True)


@route('SQUASHFS-FILE-030', 0)
def four_g_030(ctx):
    zeros(ctx, 1 << 32)
    img = mk(ctx, NOAP, '-no-sparse', timeout=800)
    i = lreg_4g(ctx, img, False)
    ctx.check('inode size', 131128, i.nbytes)
    ctx.check('block list offset', 56, i.list_off)
    ctx.expect('image about 4.5 MB', 3.5e6 < img.sb.bytes_used < 5.5e6, f'bytes_used {img.sb.bytes_used}')


@route('SQUASHFS-FILE-011', 0)
def five_g(ctx):
    head = ctx.random(4096, 'f011')
    ctx.mkdir('src')
    ctx.sparse('src/big', 5 << 30, [(0, head)])
    img = mk(ctx, NOAP, timeout=800)
    i = reg(ctx, img, '/big', 5368709120, frag=NONE, words=40960, typ=9)
    ctx.check('sparse', 5368578048, i.sparse)
    ctx.check('xattr', NONE, i.xattr)
    ctx.expect('block word 0 is a data block', i.block_list[0] != 0, words(i)[:1])
    ctx.check('non-zero words among 1..40959', 0, sum(w != 0 for w in i.block_list[1:]))
    ctx.check('data block 0', head + bytes(BS - 4096), img.block_data(img.blocks(i)[0]))
    ctx.check('start_block', 96, i.start_block)
    ctx.unchecked('stat (size, i_blocks) and reading on a mount')


def raw_big_tree(ctx, sizes):
    ctx.mkdir('src')
    for name, size in sizes.items():
        if size > 1 << 20:
            big(ctx, f'src/{name}', size, name)
        else:
            ctx.file(f'src/{name}', ctx.random(size, name))


@route('SQUASHFS-FILE-012', 0)
def start_above_4g(ctx):
    sizes = {'a1': 1 << 30, 'a2': 1 << 30, 'a3': 1 << 30, 'a4': 1 << 30, 'a5': 100 << 20, 'z': 4096}
    raw_big_tree(ctx, sizes)
    img = mk(ctx, NOAP, *ALL_RAW, '-no-fragments', timeout=800)
    start = 96 + sum(sizes.values()) - 4096
    i = reg(ctx, img, '/z', 4096, frag=NONE, words=1, typ=9, start=start, data=ctx.random(4096, 'z'))
    ctx.expect('start_block is above 2^32', i.start_block >= 1 << 32, i.start_block)
    ctx.expect('bytes_used is above 4 GiB and holds the block', img.sb.bytes_used > 1 << 32
               and i.start_block + 4096 <= img.sb.bytes_used, img.sb.bytes_used)
    ctx.unchecked('mount and reading z')


@route('SQUASHFS-FILE-013', 0)
def start_below_4g(ctx):
    raw_big_tree(ctx, {'a_stuff': 4294967000, 'b_target': 4096})
    img = mk(ctx, NOAP, *ALL_RAW, '-no-fragments', timeout=800)
    a = reg(ctx, img, '/a_stuff', 4294967000, frag=NONE, words=32768, start=96)
    ctx.check('a_stuff: full raw blocks and the last word', (32767, RAW | 130776),
              (sum(w == RAW | BS for w in a.block_list), a.block_list[-1]))
    b = reg(ctx, img, '/b_target', 4096, frag=NONE, words=1, start=4294967096, data=ctx.random(4096, 'b_target'))
    ctx.expect('the block lies within bytes_used', b.start_block + 4096 <= img.sb.bytes_used, img.sb.bytes_used)
    ctx.unchecked('reading on a mount')


@route('SQUASHFS-FILE-032', 0)
def data_past_4g(ctx):
    raw_big_tree(ctx, {'a': 1 << 32, 'b': 100000})
    img = mk(ctx, NOAP, '-noD', '-no-fragments', timeout=800)
    a = reg(ctx, img, '/a', 1 << 32, frag=NONE, words=32768, start=96, typ=9)
    ctx.check('a: blocks stored raw', 32768, sum(w == RAW | BS for w in a.block_list))
    b = reg(ctx, img, '/b', 100000, frag=NONE, words=1, start=4294967392, typ=9, data=ctx.random(100000, 'b'))
    ctx.check('b: nlink', 1, b.nlink)
    ctx.expect('image over 4 GiB', img.sb.bytes_used > 1 << 32, img.sb.bytes_used)
    ctx.unchecked('reading and stat on a mount')


GAP_LOW = 16384                     # what lies before the gap: the data of /a


def past_4g(ctx):
    """A small image with a gap of 2^32 - 16384 bytes behind the data of its first file. Each place cut to 32 bits leads into that file's data"""
    a, m, t = ctx.random(GAP_LOW, 'past4g a'), ctx.random(8192, 'past4g m'), ctx.random(100, 'past4g t')
    ctx.file('src/a', a)
    ctx.file('src/m', m, xattrs={'user.k': 'v'})
    ctx.file('src/t', t)
    img = mk(ctx, NOAP, *ALL_RAW, '-noId', '-b', '4096')
    reg(ctx, img, '/m', 8192, frag=NONE, words=2, start=96 + GAP_LOW, typ=9)
    ctx.check('the fragment block follows the data', 96 + GAP_LOW + 8192, img.fragments.entries[0].start_block)
    img = ctx.gap(img, 96 + GAP_LOW, (1 << 32) - GAP_LOW)
    reg(ctx, img, '/a', GAP_LOW, frag=NONE, words=4, start=96, data=a)
    i = reg(ctx, img, '/m', 8192, frag=NONE, words=2, start=(1 << 32) + 96, typ=9, data=m)
    ctx.check('/m: nlink, sparse', (1, 0), (i.nlink, i.sparse))
    reg(ctx, img, '/t', 100, frag=0, off=0, words=0, data=t)
    ctx.check('fragment 0: start_block', (1 << 32) + 96 + 8192, img.fragments.entries[0].start_block)
    sb = img.sb
    ctx.expect('bytes_used and every table start are above 2^32', min(sb.bytes_used, sb.inode_table_start, sb.directory_table_start, sb.fragment_table_start,
               sb.lookup_table_start, sb.id_table_start, sb.xattr_id_table_start) > 1 << 32, sb)
    ctx.unchecked('reading on a mount')


for _c in ('SQUASHFS-FILE-012', 'SQUASHFS-FILE-032'):           # frag.py and sb.py take it too
    route(_c, 1)(past_4g)


@route('SQUASHFS-FILE-013', 1)
def gap_below_4g(ctx):
    """The gap ends 65536 bytes below 2^32: the file's data starts there, and the whole image ends below 2^32"""
    a, z = ctx.random(4096, 'below4g a'), ctx.random(4096, 'below4g z')
    ctx.file('src/a', a)
    ctx.file('src/z', z)
    img = mk(ctx, NOAP, *ALL_RAW, '-noId', '-no-fragments')
    reg(ctx, img, '/z', 4096, frag=NONE, words=1, start=4192)
    img = ctx.gap(img, 4192, 0xFFFF0000 - 4192)
    reg(ctx, img, '/a', 4096, frag=NONE, words=1, start=96, data=a)
    reg(ctx, img, '/z', 4096, frag=NONE, words=1, start=0xFFFF0000, data=z)
    ctx.expect('the image ends below 2^32', img.sb.bytes_used < 1 << 32, img.sb.bytes_used)
    ctx.unchecked('reading on a mount')


@route('SQUASHFS-FILE-046', 0)
def across_4g(ctx):
    """The gap ends 4096 bytes below 2^32: of the file's three blocks the first lies there, the others behind the limit"""
    a, z = ctx.random(4096, 'across4g a'), ctx.random(12288, 'across4g z')
    ctx.file('src/a', a)
    ctx.file('src/z', z)
    img = mk(ctx, NOAP, *ALL_RAW, '-noId', '-no-fragments', '-b', '4096')
    reg(ctx, img, '/z', 12288, frag=NONE, words=3, start=4192)
    img = ctx.gap(img, 4192, 0xFFFFF000 - 4192)
    reg(ctx, img, '/a', 4096, frag=NONE, words=1, start=96, data=a)
    reg(ctx, img, '/z', 12288, frag=NONE, words=3, start=0xFFFFF000, data=z)
    ctx.unchecked('reading on a mount')


# ---------------------------------------------------------------- extended inodes

def same_inode(ctx, img, a, b):
    ctx.check(f'{a} and {b} reference one inode', img.lookup(a).ref, img.lookup(b).ref)


def linked_pair(ctx, img, a, b, data, frag_words=0):
    i = reg(ctx, img, a, len(data), frag='valid', words=frag_words, typ=9, data=data)
    ctx.check('nlink', 2, i.nlink)
    ctx.check('xattr', NONE, i.xattr)
    ctx.check('sparse', 0, i.sparse)
    same_inode(ctx, img, a, b)
    ctx.check('both entries have one inode number', img.entry(a).number, img.entry(b).number)
    return i


@route('SQUASHFS-FILE-010', 0)
def small_hardlink(ctx):
    with ctx.variant('hard link (nlink 2)'):
        d = ctx.text(100, 'f010')
        one(ctx, d, 'a')
        ctx.hardlink('src/b', 'src/a')
        linked_pair(ctx, mk(ctx, NOAP), '/a', '/b', d)


@route('SQUASHFS-FILE-010', 1)
def small_xattr(ctx):
    with ctx.variant('xattr (xattr index set)'):
        d = ctx.text(100, 'f010')
        tree(ctx, {})
        ctx.file('src/a', d, xattrs={'user.k': 'v'})
        img = mk(ctx, '-xattrs', NOAP)
        i = reg(ctx, img, '/a', 100, frag='valid', words=0, typ=9, data=d)
        ctx.check('xattr index', 0, i.xattr)
        ctx.check('nlink', 1, i.nlink)
        ctx.check('xattrs', {b'user.k': b'v'}, {e.full: e.value for e in img.xattr_list(i)})


@route('SQUASHFS-FILE-010', 2)
def small_sparse(ctx):
    with ctx.variant('sparse (sparse field > 0)'):
        head = ctx.random(4096, 'f010')
        ctx.mkdir('src')
        ctx.sparse('src/s', 1 << 20, [(0, head)])
        ctx.choice('the non-zero block at the start is 4096 bytes')
        img = mk(ctx, NOAP)
        i = reg(ctx, img, '/s', 1 << 20, frag=NONE, words=8, typ=9, data=head + bytes((1 << 20) - 4096))
        ctx.check('inode size', 88, i.nbytes)
        ctx.check('nlink', 1, i.nlink)
        ctx.expect('sparse > 0', i.sparse > 0, i.sparse)
        ctx.check('xattr', NONE, i.xattr)


@route('SQUASHFS-FILE-014', 0)
def nlink2(ctx):
    with ctx.variant('2 or more'):
        d = ctx.random(6000, 'f')
        one(ctx, d)
        ctx.hardlink('src/g', 'src/f')
        linked_pair(ctx, mk(ctx, NOAP, *ALL_RAW), '/f', '/g', d)


def holed(ctx, img, path='/s', xattr=NONE):
    d = bytes(262143) + b'x'
    i = reg(ctx, img, path, 262144, frag=NONE, words=2, typ=9, data=d)
    ctx.check(f'{path}: the first block is a hole', 0, i.block_list[0])
    ctx.expect(f'{path}: sparse != 0', i.sparse != 0, i.sparse)
    ctx.check(f'{path}: nlink', 1, i.nlink)
    ctx.check(f'{path}: xattr', xattr, i.xattr)
    return i


def sparse_s(ctx, name='s', **attrs):
    ctx.mkdir('src')
    ctx.sparse(f'src/{name}', 262144, [(262143, b'x')], **attrs)


@route('SQUASHFS-FILE-014', 1)
def nlink1(ctx):
    with ctx.variant('1'):
        sparse_s(ctx)
        holed(ctx, mk(ctx, NOAP, *ALL_RAW))


@route('SQUASHFS-FILE-014', 2)
def nlink_edit(ctx):
    with ctx.variant('2 or more'):
        sparse_s(ctx)
        img = mk(ctx, NOAP, *ALL_RAW)
        img = ctx.edit(img, 0, holed(ctx, img), b'\x05\0\0\0')
        ctx.check('nlink after the edit', 5, img.lookup('/s').nlink)
        ctx.expect('content unchanged', img.content(img.lookup('/s')) == bytes(262143) + b'x')
        ctx.unchecked('stat st_nlink on a mount')


def xattr_pair(ctx):
    sparse_s(ctx, xattrs={'user.k': 'v'})
    ctx.sparse('src/t', 262144, [(262143, b'x')])
    img = mk(ctx, NOAP, *ALL_RAW)
    with ctx.variant('a valid xattr id'):
        s = holed(ctx, img, '/s', 0)
        ctx.check('s: xattrs', {b'user.k': b'v'}, {e.full: e.value for e in img.xattr_list(s)})
    with ctx.variant('0xFFFFFFFF (none)'):
        holed(ctx, img, '/t')
    return img, s


@route('SQUASHFS-FILE-015', 0)
def xattr_index(ctx):
    xattr_pair(ctx)
    ctx.unchecked('listxattr and getfattr on a mount')


@route('SQUASHFS-FILE-015', 1)
def xattr_none_edit(ctx):
    img, s = xattr_pair(ctx)
    img = ctx.edit(img, 0, s, b'\xff\xff\xff\xff')
    ctx.check('s: xattr after the edit', NONE, img.lookup('/s').xattr)
    ctx.expect('the xattr table stays', img.xattrs is not None and len(img.xattrs.entries) == 1)
    ctx.unchecked('listxattr on a mount')


@route('SQUASHFS-FILE-031', 0)
def xattr_small(ctx):
    d = ctx.random(1000, 'f031')
    tree(ctx, {})
    ctx.file('src/file', d, xattrs={'user.k': 'v'})
    img = mk(ctx, NOAP, '-xattrs')
    i = reg(ctx, img, '/file', 1000, frag=0, off=0, words=0, typ=9, data=d, start=0)
    ctx.check('xattr', 0, i.xattr)
    ctx.check('sparse', 0, i.sparse)
    ctx.check('nlink', 1, i.nlink)
    ctx.check('inode size', 56, i.nbytes)
    ctx.check('NO_XATTRS flag clear', False, img.flag('NO_XATTR'))
    ctx.expect('xattr_id_table_start valid', img.sb.xattr_id_table_start != (1 << 64) - 1, img.sb.xattr_id_table_start)
    ctx.check('xattrs', {b'user.k': b'v'}, {e.full: e.value for e in img.xattr_list(i)})
    ctx.unchecked('getfattr on a mount')


def link_tar(ctx, tool, *options):
    d = ctx.text(5000, 'a')
    ctx.tar('in.tar', [ctx.member('a', data=d), ctx.member('b', 'hardlink', link='a')])
    ctx.run(tool, *options, 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    linked_pair(ctx, img, '/a', '/b', d)
    ctx.unchecked('st_nlink and inode number on a mount')


@route('SQUASHFS-FILE-037', 0)
def link_star(ctx):
    link_tar(ctx, 'sqfstar', '-force')


@route('SQUASHFS-FILE-037', 1)
def link_mk(ctx):
    d = ctx.text(5000, 'a')
    one(ctx, d, 'a')
    ctx.hardlink('src/b', 'src/a')
    linked_pair(ctx, mk(ctx, NOAP), '/a', '/b', d)


@route('SQUASHFS-FILE-037', 2)
def link_mk_1000(ctx):
    d = ctx.text(1000, 'f')
    one(ctx, d, 'f.txt')
    ctx.hardlink('src/g.txt', 'src/f.txt')
    linked_pair(ctx, mk(ctx), '/f.txt', '/g.txt', d)


@route('SQUASHFS-FILE-037', 3)
def link_tar2sqfs(ctx):
    link_tar(ctx, 'tar2sqfs')


# ---------------------------------------------------------------- fragments

def tails(ctx, build, files, at, nfr=1):
    """files {name: size}; `at` {name: (fragment, offset)}."""
    data = {n: ctx.random(s, n) for n, s in files.items()}
    img = build(data)
    for n, (frag, off) in at.items():
        reg(ctx, img, '/' + n, files[n], frag=frag, off=off, words=0, data=data[n])
    nfrags(ctx, img, nfr)
    return img


@route('SQUASHFS-FILE-016', 0)
def off0_mk(ctx):
    tails(ctx, mk_of(ctx, NOAP), {'f': 1000}, {'f': (0, 0)})


@route('SQUASHFS-FILE-016', 1)
def off0_gen(ctx):
    tails(ctx, gen_of(ctx), {'f': 1000}, {'f': (0, 0)})


def second(ctx, build):
    tails(ctx, build, {'a_first': 1000, 'b_second': 700}, {'a_first': (0, 0), 'b_second': (0, 1000)})


@route('SQUASHFS-FILE-017', 0)
def second_mk(ctx):
    second(ctx, mk_of(ctx, NOAP))


@route('SQUASHFS-FILE-017', 1)
def second_gen(ctx):
    second(ctx, gen_of(ctx))


def exact(ctx, build):
    img = tails(ctx, build, {'a_first': 100000, 'b_second': 31072}, {'a_first': (0, 0), 'b_second': (0, 100000)})
    ctx.check('decompressed fragment length', BS, len(img.fragment_data(0)))


@route('SQUASHFS-FILE-018', 0)
def exact_mk(ctx):
    exact(ctx, mk_of(ctx, NOAP))


@route('SQUASHFS-FILE-018', 1)
def exact_gen(ctx):
    exact(ctx, gen_of(ctx))


@route('SQUASHFS-FILE-019', 0)
def last_fragment(ctx):
    tails(ctx, mk_of(ctx, NOAP, '-b', '4096'), {f'f{i}': 3000 for i in (1, 2, 3)},
          {f'f{i}': (i - 1, 0) for i in (1, 2, 3)}, 3)


def two_small(ctx, build):
    img = tails(ctx, build, {'a': 100, 'b': 300}, {'a': (0, 0), 'b': (0, 100)})
    ctx.check('start_block of both', [0, 0], [img.lookup(p).start_block for p in ('/a', '/b')])


@route('SQUASHFS-FILE-029', 0)
def small2_mk(ctx):
    two_small(ctx, mk_of(ctx, NOAP))


@route('SQUASHFS-FILE-029', 1)
def small2_gen(ctx):
    two_small(ctx, gen_of(ctx))


@route('SQUASHFS-FILE-029', 2)
def small2_tar2sqfs(ctx):
    def build(files):
        ctx.run('tar2sqfs', 'out.sqfs', stdin=tar(ctx, files))
        return ctx.image()
    two_small(ctx, build)


def small1(ctx, build):
    img = tails(ctx, build, {'f': 100}, {'f': (0, 0)})
    ctx.check('start_block', 0, img.lookup('/f').start_block)


@route('SQUASHFS-FILE-029', 3)
def small1_mk(ctx):
    small1(ctx, mk_of(ctx, NOAP))


@route('SQUASHFS-FILE-029', 4)
def small1_gen(ctx):
    small1(ctx, gen_of(ctx))


@route('SQUASHFS-FILE-034', 0)
def page_tails(ctx):
    sizes = {'p4096': 4096, 'p8192': 8192, 'mid': 4097, 'mid2': 6000}
    data = {n: ctx.random(s, n) for n, s in sizes.items()}
    tree(ctx, data)
    img = mk(ctx, NOAP)
    for value, rest in (('0', False), ('non-zero', True)):
        with ctx.variant(value):
            for n, s in sizes.items():
                if bool(s % 4096) == rest:
                    reg(ctx, img, '/' + n, s, frag='valid', words=0, data=data[n])
    ctx.unchecked('page padding on a mount')


@route('SQUASHFS-FILE-039', 0)
def readahead_mk(ctx):
    tails(ctx, mk_of(ctx, NOAP), {'s': 10000}, {'s': (0, 0)})
    ctx.unchecked('the readahead path on a mount')


@route('SQUASHFS-FILE-039', 1)
def readahead_gen(ctx):
    tails(ctx, gen_of(ctx), {'s': 10000}, {'s': (0, 0)})
    ctx.unchecked('the readahead path on a mount')


def full_and_tail(ctx, img, a, b):
    ia = reg(ctx, img, '/a', 300000, frag=0, off=0, words=2, data=a, start=96)
    ib = reg(ctx, img, '/b', 1000, frag=0, off=37856, words=0, data=b, start=0)
    ctx.check('compressor gzip, no options block', (1, False), (img.sb.compression, img.flag('COMP_OPT')))
    ctx.check('block_size', BS, img.sb.block_size)
    nfrags(ctx, img, 1)
    ctx.check('the fragment block follows /a\'s blocks', 96 + sum(x.stored for x in img.blocks(ia)),
              img.fragments.entries[0].start_block)
    ctx.check('nlink: basic inodes', [2, 2], [ia.inode_type, ib.inode_type])


@route('SQUASHFS-FILE-036', 0)
def ng_blocks_gen(ctx):
    a, b = ctx.random(300000, 'a'), ctx.random(1000, 'b')
    tree(ctx, {'a': a, 'b': b})
    full_and_tail(ctx, gens(ctx, '-c', 'gzip'), a, b)


@route('SQUASHFS-FILE-036', 1)
def ng_blocks_tar(ctx):
    a, b = ctx.random(300000, 'a'), ctx.random(1000, 'b')
    ctx.run('tar2sqfs', '-c', 'gzip', 'out.sqfs', stdin=tar(ctx, {'a': a, 'b': b}))
    full_and_tail(ctx, ctx.image(), a, b)


# ---------------------------------------------------------------- block words and block sizes

def raw_block(ctx, img, d):
    i = reg(ctx, img, '/r', BS, frag=NONE, words=1, data=d)
    ctx.check('word', ['0x01020000'], words(i))


@route('SQUASHFS-FILE-020', 0)
def raw_mk(ctx):
    d = ctx.text(BS, 'r')
    one(ctx, d, 'r')
    raw_block(ctx, mk(ctx, NOAP, '-noD'), d)


@route('SQUASHFS-FILE-020', 1)
def raw_gen(ctx):
    d = ctx.text(BS, 'r')
    one(ctx, d, 'r')
    ctx.file('sort.txt', '0 [dont_compress] r\n')
    raw_block(ctx, gens(ctx, '-S', 'sort.txt'), d)


def raw_tail(ctx, img, d, offset):
    i = reg(ctx, img, '/f', 136072, frag=NONE, off=offset, words=2, data=d)
    ctx.check('words', ['0x01020000', '0x01001388'], words(i))


@route('SQUASHFS-FILE-021', 0)
def raw_tail_nod(ctx):
    d = ctx.random(136072, 'f021')
    one(ctx, d)
    raw_tail(ctx, mk(ctx, NOAP, '-noD'), d, 0)


@route('SQUASHFS-FILE-021', 1)
def raw_tail_random(ctx):
    d = ctx.random(136072, 'f021')
    one(ctx, d)
    raw_tail(ctx, mk(ctx, NOAP), d, 0)


@route('SQUASHFS-FILE-021', 2)
def raw_tail_gen(ctx):
    d = ctx.text(136072, 'f021')
    one(ctx, d)
    ctx.file('sort', '0 [dont_compress,dont_fragment] f\n')
    raw_tail(ctx, gens(ctx, '-S', 'sort'), d, NONE)


def mib_raw(ctx, img, d):
    i = reg(ctx, img, '/f', 1 << 20, frag=NONE, words=1, data=d)
    ctx.check('word', ['0x01100000'], words(i))
    ctx.check('block_size, block_log', (1 << 20, 20), (img.sb.block_size, img.sb.block_log))


@route('SQUASHFS-FILE-022', 0)
def mib_mk(ctx):
    d = ctx.random(1 << 20, 'f022')
    one(ctx, d)
    mib_raw(ctx, mk(ctx, NOAP, '-b', '1048576'), d)


@route('SQUASHFS-FILE-022', 1)
def mib_gen(ctx):
    d = ctx.random(1 << 20, 'f022')
    one(ctx, d)
    mib_raw(ctx, gens(ctx, '--block-size', '1048576'), d)


def gzip_4095(ctx):
    """4096 bytes that zlib level 9 (mksquashfs's gzip default) turns into 4095."""
    base = ctx.random(4096, 'f023')
    for n in range(3, 200):
        for at in (100, 1000, 2000):
            d = base[:at] + bytes(n) + base[at + n:]
            if len(zlib.compress(d, 9)) == 4095:
                return d
    ctx.fail('no content with a 4095-byte gzip stream was found')


@route('SQUASHFS-FILE-023', 0)
def one_below(ctx):
    d = gzip_4095(ctx) + ctx.random(4096, 'f023b')
    ctx.choice('block 0 is random bytes with a short run of zeros, found by a search')
    one(ctx, d)
    img = mk(ctx, NOAP, '-b', '4096', '-comp', 'gzip')
    i = reg(ctx, img, '/f', 8192, frag=NONE, words=2, data=d)
    ctx.check('words', ['0x00000fff', '0x01001000'], words(i))


def mixed(ctx, img, d):
    i = reg(ctx, img, '/f', 3 * BS, frag=NONE, words=3, data=d)
    for k in (0, 2):
        ctx.expect(f'word {k}: compressed, below block_size', 0 < i.block_list[k] < BS, words(i)[k])
    ctx.check('word 1', '0x01020000', words(i)[1])


def mixed_data(ctx):
    return ctx.text(BS, 'x') + ctx.random(BS, 'f024') + ctx.text(BS, 'y')


@route('SQUASHFS-FILE-024', 0)
def mixed_mk(ctx):
    d = mixed_data(ctx)
    one(ctx, d)
    mixed(ctx, mk(ctx, NOAP), d)


@route('SQUASHFS-FILE-024', 1)
def mixed_mk2(ctx):
    d = mixed_data(ctx)
    one(ctx, d)
    mixed(ctx, mk(ctx, NOAP), d)


@route('SQUASHFS-FILE-024', 2)
def mixed_gen(ctx):
    d = mixed_data(ctx)
    one(ctx, d)
    mixed(ctx, gens(ctx), d)


def two_plus_tail(ctx, img, d, bs, log, flags):
    i = reg(ctx, img, '/f', len(d), frag=0, off=0, words=len(d) // bs, data=d, start=96)
    ctx.check('block_size, block_log', (bs, log), (img.sb.block_size, img.sb.block_log))
    ctx.check('decoded block lengths', [bs] * (len(d) // bs), [len(img.block_data(b)) for b in img.blocks(i)])
    ctx.check('superblock flags', hex(flags), hex(img.sb.flags))
    nfrags(ctx, img, 1)


def sized(ctx, bs, log, size, use_star=False):
    d = ctx.random(size, 'f025')
    if use_star:
        two_plus_tail(ctx, star(ctx, {'f': d}, '-b', str(bs)), d, bs, log, 0x60)
    else:
        one(ctx, d)
        two_plus_tail(ctx, mk(ctx, NOAP, '-b', str(bs), '-always-use-fragments'), d, bs, log, 0xE0)


@route('SQUASHFS-FILE-025', 0)
def bs4k_mk(ctx):
    sized(ctx, 4096, 12, 9192)


@route('SQUASHFS-FILE-025', 1)
def bs4k_star(ctx):
    sized(ctx, 4096, 12, 9192, True)


@route('SQUASHFS-FILE-026', 0)
def bs128k_mk(ctx):
    sized(ctx, 131072, 17, 263144)


@route('SQUASHFS-FILE-026', 1)
def bs128k_star(ctx):
    sized(ctx, 131072, 17, 263144, True)


@route('SQUASHFS-FILE-027', 0)
def bs1m_mk(ctx):
    sized(ctx, 1048576, 20, 2098152)


@route('SQUASHFS-FILE-027', 1)
def bs1m_star(ctx):
    sized(ctx, 1048576, 20, 2098152, True)


@route('SQUASHFS-FILE-028', 0)
def middle(ctx):
    for bs, log, size in ((8192, 13, 25576), (524288, 19, 1573864)):
        with ctx.variant(str(bs)):
            sized(ctx, bs, log, size)


# ---------------------------------------------------------------- long lists

@route('SQUASHFS-FILE-033', 0)
def meta_index(ctx):
    size = 2049 * BS + 1000
    ctx.check('the size is the record\'s', 268567528, size)
    d = ctx.text(size, 'big')
    one(ctx, d, 'big')
    img = mk(ctx, NOAP, '-b', '131072', timeout=800)
    i = reg(ctx, img, '/big', size, frag=NONE, words=2050)
    ctx.check('list bytes, inode size', (8200, 8232), (4 * len(i.block_list), i.nbytes))
    ctx.check('the inode starts the inode table', 0, i.soff)
    ctx.expect('the list crosses a metadata block boundary', i.soff + i.nbytes > 8192, i.nbytes)
    ctx.check('last block decodes to 1000 bytes', 1000, len(img.block_data(img.blocks(i)[-1])))
    ctx.expect('the file reads back', img.content(i) == d)
    ctx.unchecked('the metadata index on a mount')


@route('SQUASHFS-FILE-035', 0)
def both_paths(ctx):
    for bs, size in ((8192, 25576), (65536, 197608)):
        with ctx.variant(str(bs)):
            d = ctx.random(size, 'f')
            one(ctx, d)
            img = mk(ctx, NOAP, '-no-fragments', '-b', str(bs))
            i = reg(ctx, img, '/f', size, frag=NONE, words=4, data=d)
            ctx.check('block_size', bs, img.sb.block_size)
            ctx.check('decoded block lengths', [bs] * 3 + [1000], [len(img.block_data(b)) for b in img.blocks(i)])
    ctx.unchecked('reading on a FILE_CACHE and a FILE_DIRECT kernel')


@route('SQUASHFS-FILE-040', 0)
def straddle(ctx):
    d = ctx.random(65536, 'f054')
    tree(ctx, {f'e{i:03d}': b'' for i in range(254)} | {'f': d})
    img = mk(ctx, NOAP, '-b', '4096', '-no-xattrs')
    i = reg(ctx, img, '/f', 65536, frag=NONE, words=16, data=d)
    ctx.check('empty files are 32-byte basic inodes at 0..8127', [(2, 32, 32 * k) for k in range(254)],
              [(x.inode_type, x.nbytes, x.soff) for x in img.inodes[:254]])
    ctx.check('stream offset of f', 8128, i.soff)
    ctx.check('block list stream bytes', (8160, 8223), (i.soff + i.list_off, i.soff + i.nbytes - 1))
    block0 = len(img.inode_table.blocks[0].data)
    ctx.check('payload of the first metadata block', 8192, block0)
    ctx.check('words in the first block', 8, (block0 - i.soff - i.list_off) // 4)
    ctx.check('the root directory inode follows', i.soff + i.nbytes, img.root.soff)
    ctx.unchecked('reading on a mount')


@route('SQUASHFS-FILE-041', 0)
def list_2048(ctx):
    d = ctx.text(8388608, 'f055')
    one(ctx, d)
    img = mk(ctx, NOAP, '-b', '4096')
    i = reg(ctx, img, '/f', 8388608, frag=NONE, words=2048, data=d)
    ctx.check('inode: stream offset, size', (0, 8224), (i.soff, i.nbytes))
    ctx.check('list stream bytes', (32, 8223), (i.soff + i.list_off, i.soff + i.nbytes - 1))
    ctx.check('words 2040..2047 in the second metadata block', [True] + [False],
              [i.list_off + 4 * 2040 >= 8192, i.list_off + 4 * 2039 >= 8192])
    ctx.check('sparse words', 0, sum(w == 0 for w in i.block_list))
    ctx.unchecked('no metadata index on a mount')


# ---------------------------------------------------------------- field edits

@route('SQUASHFS-FILE-038', 0)
def nofrag_offset_gen(ctx):
    d = ctx.random(BS, 'f')
    one(ctx, d)
    reg(ctx, gens(ctx), '/f', BS, frag=NONE, off=NONE, words=1, data=d)


@route('SQUASHFS-FILE-038', 1)
def nofrag_offset_edit(ctx):
    d = ctx.random(BS, 'f')
    one(ctx, d)
    img = mk(ctx, NOAP, '-noI')
    i = reg(ctx, img, '/f', BS, frag=NONE, off=0, words=1, data=d)
    ctx.check('stream offset of the inode', 0, i.soff)
    img = ctx.edit(img, 0, i, 291)
    ctx.check('fragment, offset after the edit', (NONE, 291), (img.lookup('/f').fragment, img.lookup('/f').offset))
    ctx.expect('the content is unchanged', img.content(img.lookup('/f')) == d)
    ctx.unchecked('reading on a mount')


def gen056(ctx):
    """The record's source bytes and zlib stream."""
    lit = ctx.random(4082, 'gen056')
    d = lit + lit[-1:] * 14
    bits, n = 0, 0

    def put(v, width, huffman=False):
        nonlocal bits, n
        if huffman:                 # Huffman codes go most significant bit first
            v = int(f'{v:0{width}b}'[::-1], 2)
        bits |= v << n
        n += width
    put(1, 1)                       # BFINAL
    put(1, 2)                       # fixed Huffman
    put(266 - 256, 7, True)         # length code 266: 13..14, one extra bit
    put(1, 1)                       # 14
    put(0, 5, True)                 # distance 1
    put(0, 7, True)                 # end of block
    stream = (b'\x78\x01\x00' + struct.pack('<HH', 4082, 4082 ^ 0xFFFF) + lit + bits.to_bytes((n + 7) // 8, 'little')
              + struct.pack('>I', zlib.adler32(d)))
    return d, stream


@route('SQUASHFS-FILE-042', 0)
def full_compressed(ctx):
    d, stream = gen056(ctx)
    ctx.check('the zlib stream is 4096 bytes', 4096, len(stream))
    ctx.expect('the stream starts 78 01 00 f2 0f 0d f0', stream[:7] == bytes.fromhex('780100f20f0df0'), stream[:7])
    ctx.expect('the stream inflates to the source', zlib.decompress(stream) == d)
    one(ctx, d)
    img = mk(ctx, NOAP, '-b', '4096', '-comp', 'gzip', '-noD', '-noI', '-no-fragments', '-no-xattrs')
    i = reg(ctx, img, '/f', 4096, frag=NONE, words=1, data=d, start=96)
    ctx.check('word before the edits', ['0x01001000'], words(i))
    img = ctx.edit(img, 0, img.at(0), stream)
    img = ctx.edit(img, 1, img.lookup('/f'), b'\x00\x10\x00\x00')
    i = img.lookup('/f')
    ctx.check('word after the edits', ['0x00001000'], words(i))
    ctx.expect('the block inflates to the source', img.content(i) == d)
    ctx.unchecked('reading on a mount')


def lz4_4096(ctx):
    """4096 bytes whose LZ4_compress_default output is 4096 bytes."""
    lz4 = ctypes.CDLL('liblz4.so.1')
    out = ctypes.create_string_buffer(8192)
    base = ctx.random(4096, 'f043')
    for n in range(8, 80):
        d = base[:2000] + base[1000:1000 + n] + base[2000 + n:]
        if lz4.LZ4_compress_default(d, out, 4096, 8192) == 4096:
            return d
    ctx.fail('no content with a 4096-byte lz4 stream was found')


@route('SQUASHFS-FILE-042', 1)
def full_lz4(ctx):
    d = lz4_4096(ctx)
    ctx.choice('random bytes with one repeat, found by a search')
    one(ctx, d)
    img = gens(ctx, '--compressor', 'lz4', '--block-size', '4096')
    i = reg(ctx, img, '/f', 4096, frag=NONE, words=1, data=d)
    ctx.check('word', ['0x00001000'], words(i))


@route('SQUASHFS-FILE-045', 0)
def raw_tail_long(ctx):
    big_, z = ctx.random(132072, 'big'), ctx.random(4096, 'z')
    tree(ctx, {'big': big_, 'z': z})
    img = mk(ctx, NOAP, '-noI', '-noD', '-no-fragments')
    i = reg(ctx, img, '/big', 132072, frag=NONE, words=2, data=big_)
    ctx.check('words', ['0x01020000', '0x010003e8'], words(i))
    ctx.check('z follows the last block of big', i.start_block + BS + 1000, img.lookup('/z').start_block)
    img = ctx.edit(img, 0, i, bytes.fromhex('D0070001'))
    i = img.lookup('/big')
    ctx.check('word 1 after the edit', '0x010007d0', words(i)[1])
    ctx.expect('the 2000 bytes lie within bytes_used', i.start_block + BS + 2000 <= img.sb.bytes_used, img.sb.bytes_used)
    ctx.check('the extra bytes are the start of z', z[:1000], img.raw(i.start_block + BS + 1000, 1000))
    ctx.unchecked('what either kernel read path gives')


# ----------------------------------------------------------------

@route('SQUASHFS-FILE-043', 0)
def compressors(ctx):
    d = ctx.text(307200, 'f057')
    for comp, cid in (('gzip', 1), ('lzo', 3), ('lz4', 5), ('xz', 4), ('zstd', 6)):
        with ctx.variant(comp):
            one(ctx, d)
            img = mk(ctx, NOAP, '-comp', comp)
            i = reg(ctx, img, '/f', 307200, frag=NONE, words=3, data=d)
            ctx.check('compressor id', cid, img.sb.compression)
            ctx.check('compression options flag', comp == 'lz4', img.flag('COMP_OPT'))
            ctx.expect('every block is compressed', all(0 < w < RAW for w in i.block_list), words(i))
    ctx.unchecked('mount')


@route('SQUASHFS-FILE-044', 0)
def aligned(ctx):
    files = {f'f{k}': ctx.random(10000, k) for k in (1, 2, 3)}
    tree(ctx, files)
    img = mk(ctx, NOAP, '-noD', '-action', 'align(4K)@true')
    for (n, d), start in zip(files.items(), (4096, 16384, 28672)):
        i = reg(ctx, img, '/' + n, 10000, frag=NONE, words=1, data=d, start=start)
        ctx.check(f'{n}: word', [f'{RAW | 10000:#010x}'], words(i))
    ctx.check('zero padding 96..4095', bytes(4000), img.raw(96, 4000))
    ctx.check('zero padding between the files', [bytes(2288)] * 2, [img.raw(14096, 2288), img.raw(26384, 2288)])
    ctx.unchecked('reading on a mount')
