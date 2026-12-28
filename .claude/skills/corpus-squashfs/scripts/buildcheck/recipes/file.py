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


route('SQUASHFS-FILE-012', 1)(past_4g)                          # frag.py takes it too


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


# ---------------------------------------------------------------- block words and block sizes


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


# ---------------------------------------------------------------- long lists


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


# ---------------------------------------------------------------- field edits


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
