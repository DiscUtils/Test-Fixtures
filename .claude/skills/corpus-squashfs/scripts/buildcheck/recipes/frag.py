"""SQUASHFS-FRAG: fragment blocks, the fragment table, tails and the inode fields that name them."""

import buildcheck
from buildcheck import not_checkable, route

NONE32, NONE64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
MK = ('mksquashfs', 'src', 'out.sqfs', '-noappend')


def nonzero(ctx, n, seed):
    """n incompressible bytes without a zero byte."""
    return ctx.random(n, seed).replace(b'\0', b'\x01')


def tree(ctx, files, where='src'):
    ctx.mkdir(where)
    for name, data in files.items():
        ctx.file(f'{where}/{name}', data)


def tar(ctx, files):
    ctx.tar('in.tar', [ctx.member(n, data=d) for n, d in files.items()])


def build(ctx, tool, files, *opts):
    """The image of `files` by the route's writer with these options."""
    if tool in ('sqfstar', 'tar2sqfs'):
        tar(ctx, files)
        ctx.run(tool, *opts, 'out.sqfs', stdin='in.tar')
    else:
        tree(ctx, files)
        if tool == 'mksquashfs':
            ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *[o for o in opts if o != '-noappend'])
        else:
            ctx.run('gensquashfs', *opts, '-D', 'src', 'out.sqfs')
    return ctx.image()


def inodes(img, names):
    """{path: inode}; the root is listed once, so that a thousand names stay quick."""
    root = {e.name.decode(): e for e in img.dir(img.root).entries}
    return {p: img.entry_inode(root[p]) if p in root else img.lookup(p) for p in names}


def reads(ctx, img, files):
    found = inodes(img, files)
    bad = [p for p, data in files.items() if img.content(found[p]) != data]
    ctx.check('files that do not read back byte-exact', [], bad[:5])


def at(ctx, img, path, fragment, offset):
    ino = img.lookup(path)
    ctx.check(f'/{path}: (fragment, offset)', (fragment, offset), (ino.fragment, ino.offset))
    return ino


def table(ctx, img, n):
    """n fragment entries in full metadata blocks, fragment_table_start at the index of their positions."""
    ctx.need('superblock fragments', n, img.sb.fragments)
    t = img.fragments
    k = (n * 16 + 8191) // 8192
    ctx.check('index words', k, len(t.words))
    ctx.check('metadata block payload lengths', [8192] * (k - 1) + [n * 16 - 8192 * (k - 1)], [len(b.data) for b in t.stream.blocks])
    ctx.check('fragment_table_start is the index array', img.sb.fragment_table_start, t.word_pos)
    ctx.check('the index names the blocks', [b.pos for b in t.stream.blocks], t.words)
    ctx.check('the index follows the last block', t.stream.blocks[-1].end, img.sb.fragment_table_start)
    return t


def stored(entry):
    return entry.size & 0xFFFFFF


def mount(ctx):
    ctx.unchecked('what the mounted reader does')


# ----------------------------------------------------------------


def one_fragment(ctx, img, files, name):
    t = table(ctx, img, 1)
    e = t.entries[0]
    ctx.check('entry 0: start_block', 96, e.start_block)
    ctx.check('entry 0: unused', 0, e.unused)
    ctx.check('entry 0: the stored size reaches to the inode table', img.sb.inode_table_start, 96 + stored(e))
    at(ctx, img, name, 0, 0)
    reads(ctx, img, files)
    mount(ctx)
    return e


def compressed_entry(ctx, tool):
    files = {'f': b'a' * 4096}
    e = one_fragment(ctx, build(ctx, tool, files), files, 'f')
    ctx.check('size word bit 24', 0, e.size >> 24 & 1)
    ctx.expect('the stored length is a few tens of bytes', 0 < e.size < 100, e.size)


@route('SQUASHFS-FRAG-004', 0)
def compressed(ctx):
    compressed_entry(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-004', 1)
def compressed_tng(ctx):
    compressed_entry(ctx, 'gensquashfs')


@route('SQUASHFS-FRAG-005', 0)
def raw_no_gain(ctx):
    files = {'f': ctx.random(200, 5)}
    e = one_fragment(ctx, build(ctx, 'mksquashfs', files), files, 'f')
    ctx.check('entry size word', 16777416, e.size)


def raw_table(ctx, img):
    b = img.fragments.stream.blocks[0]
    ctx.check('fragment table block header', 0x8010, b.hdr)


@route('SQUASHFS-FRAG-005', 1)
def raw_nof(ctx):
    files = {'f': b'a' * 100}
    img = build(ctx, 'mksquashfs', files, '-noF')
    e = one_fragment(ctx, img, files, 'f')
    ctx.check('entry size word', 0x01000064, e.size)
    raw_table(ctx, img)
    ctx.check('UNCOMPRESSED_FRAGMENTS', True, img.flag('NOF'))


@route('SQUASHFS-FRAG-005', 2)
def raw_tng(ctx):
    files = {'f': ctx.random(200, 5)}
    e = one_fragment(ctx, build(ctx, 'gensquashfs', files), files, 'f')
    ctx.check('(bit 24, stored length)', (1, 200), (e.size >> 24 & 1, stored(e)))


# ---------------------------------------------------------------- many fragments

def many(ctx, tool, n, *opts, rand=False, width=4):
    make = nonzero if rand else (lambda c, size, seed: c.text(size, seed))
    files = {f'f{i:0{width}d}': make(ctx, 2049, f'f{i:0{width}d}') for i in range(n)}
    ctx.check('distinct contents', n, len(set(files.values())))
    img = build(ctx, tool, files, *opts)
    ctx.check('block_size', 4096, img.sb.block_size)
    t = table(ctx, img, n)
    ctx.check('entries that are not (i, 0)', [],
              [(p, i.fragment, i.offset) for k, (p, i) in enumerate(inodes(img, files).items()) if (i.fragment, i.offset) != (k, 0)][:5])
    for b in t.stream.blocks:
        ctx.expect('table block header is compressed below 8192 or raw', b.stored < 8192 if b.compressed else b.hdr == 0x8000 | len(b.data), hex(b.hdr))
    reads(ctx, img, files)
    mount(ctx)
    return img, t


B = ('-b', '4096')


@route('SQUASHFS-FRAG-006', 0)
def t512(ctx):
    _, t = many(ctx, 'mksquashfs', 512, *B, width=3)
    ctx.check('index bytes', 8, 8 * len(t.words))


@route('SQUASHFS-FRAG-006', 1)
def t512_tng(ctx):
    _, t = many(ctx, 'gensquashfs', 512, *B, width=3)
    ctx.check('index bytes', 8, 8 * len(t.words))


def spill(ctx, tool, n, pointers, *opts):
    img, t = many(ctx, tool, n, *opts)
    ctx.check('index words', pointers, len(t.words))
    ctx.check('index bytes', pointers * 8, 8 * len(t.words))
    following = (img.export or img.ids).words[0]
    ctx.expect('table[0] < fragment_table_start and the index ends before the next table',
               t.words[0] < img.sb.fragment_table_start and img.sb.fragment_table_start + 8 * pointers <= following,
               (t.words, img.sb.fragment_table_start, following))


@route('SQUASHFS-FRAG-007', 0)
@route('SQUASHFS-FRAG-007', 2)
def t513(ctx):
    spill(ctx, 'mksquashfs', 513, 2, *B)


@route('SQUASHFS-FRAG-007', 1)
def t513_tng(ctx):
    spill(ctx, 'gensquashfs', 513, 2, *B)


@route('SQUASHFS-FRAG-007', 3)
def t513_tng_long(ctx):
    spill(ctx, 'gensquashfs', 513, 2, '--block-size', '4096')


# ---------------------------------------------------------------- the table block and field edits

def base100(ctx):
    files = {'f': b'a' * 100}
    img = build(ctx, 'mksquashfs', files, '-noF')
    table(ctx, img, 1)
    raw_table(ctx, img)
    ctx.check('entry size word', 0x01000064, img.fragments.entries[0].size)
    return img, files


@route('SQUASHFS-FRAG-009', 0)
def unused_field(ctx):
    img, files = base100(ctx)
    e = img.fragments.entries[0]
    ctx.check('unused is at block start + 2 + 12', img.fragments.stream.blocks[0].pos + 14, e.byte_pos(12))
    size = img.size
    img = ctx.edit(img, 0, e, bytes.fromhex('04030201'))
    ctx.check('unused', 0x01020304, img.fragments.entries[0].unused)
    ctx.check('image length', size, img.size)
    reads(ctx, img, files)
    ctx.check('sqfscat /f', files['f'], ctx.run('sqfscat', 'out.sqfs', 'f').out)
    mount(ctx)


# ----------------------------------------------------------------

def two_tails(ctx, tool, *opts):
    files = {'a_big': nonzero(ctx, 131172, 'a'), 'b_big': nonzero(ctx, 131572, 'b')}
    img = build(ctx, tool, files, *opts)
    table(ctx, img, 1)
    for p, off in (('a_big', 0), ('b_big', 100)):
        i = at(ctx, img, p, 0, off)
        ctx.check(f'{p}: block words', 1, len(i.block_list))
        ctx.check(f'{p}: offsets of fragment, offset, file_size', [20, 24, 28], [i.layout[x][0] for x in ('fragment', 'offset', 'file_size')])
    ctx.check('uncompressed length of the fragment block', 600, len(img.fragment_data(0)))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-012', 0)
def two_tails_mk(ctx):
    two_tails(ctx, 'mksquashfs', '-always-use-fragments')


@route('SQUASHFS-FRAG-012', 1)
def two_tails_sqfstar(ctx):
    two_tails(ctx, 'sqfstar', '-force')


@route('SQUASHFS-FRAG-012', 2)
def two_tails_tng(ctx):
    two_tails(ctx, 'gensquashfs')


@route('SQUASHFS-FRAG-012', 3)
def two_tails_tar2sqfs(ctx):
    two_tails(ctx, 'tar2sqfs')


def full_block(ctx, tool, *opts):
    files = {n: ctx.random(s, n) for n, s in (('f1', 1000), ('f2', 1000), ('f3', 2096))}
    img = build(ctx, tool, files, *opts)
    table(ctx, img, 1)
    for p, off in zip(files, (0, 1000, 2000)):
        at(ctx, img, p, 0, off)
    ctx.check('uncompressed length of the fragment block', 4096, len(img.fragment_data(0)))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-013', 0)
def full_mk(ctx):
    full_block(ctx, 'mksquashfs', *B)


@route('SQUASHFS-FRAG-013', 1)
def full_tng(ctx):
    full_block(ctx, 'gensquashfs', *B)


@route('SQUASHFS-FRAG-013', 2)
def full_sqfstar(ctx):
    full_block(ctx, 'sqfstar', '-force', *B)


# ----------------------------------------------------------------


def extremes(ctx, tool, *opts):
    files = {'max': nonzero(ctx, 4095, 'm'), 'one': b'A'}
    img = build(ctx, tool, files, *opts)
    table(ctx, img, 1)
    ctx.check('tail lengths i_size & (block_size-1)', [4095, 1], [img.lookup(p).file_size & (img.sb.block_size - 1) for p in files])
    ctx.check('uncompressed length of the fragment block', 4096, len(img.fragment_data(0)))
    reads(ctx, img, files)
    mount(ctx)
    return img


@route('SQUASHFS-FRAG-024', 0)
def extremes_mk(ctx):
    img = extremes(ctx, 'mksquashfs', *B)
    at(ctx, img, 'max', 0, 0)
    at(ctx, img, 'one', 0, 4095)


@route('SQUASHFS-FRAG-024', 1)
def extremes_tng(ctx):
    extremes(ctx, 'gensquashfs', '--block-size', '4096')


for _k in (0, 1):
    not_checkable('SQUASHFS-FRAG-028', _k, 'huge size', 'needs a source file of 4.2 GiB and an image above 4 GiB: route 2 has a gap in its place')
route('SQUASHFS-FRAG-028', 2)(buildcheck.load('file').past_4g)


def middle_hole(ctx, tool, *opts):
    a, b = nonzero(ctx, 4096, 'h0'), nonzero(ctx, 4096, 'h2')
    ctx.sparse('src/h', 12288, [(0, a), (8192, b)])
    if tool == 'mksquashfs':
        ctx.run(*MK, *opts)
    else:
        ctx.run('gensquashfs', *opts, '-D', 'src', 'out.sqfs')
    img = ctx.image()
    h = img.lookup('h')
    ctx.check('(type, fragment, sparse, words)', (9, NONE32, 4096, 3), (h.inode_type, h.fragment, getattr(h, 'sparse', None), len(h.block_list)))
    ctx.check('word 1', 0, h.block_list[1])
    bl = img.blocks(h)
    ctx.check('no bytes for the hole', bl[0].pos + bl[0].stored, bl[2].pos)
    reads(ctx, img, {'h': a + bytes(4096) + b})
    mount(ctx)


@route('SQUASHFS-FRAG-032', 0)
def hole_mk(ctx):
    middle_hole(ctx, 'mksquashfs', *B)


@route('SQUASHFS-FRAG-032', 1)
def hole_tng(ctx):
    middle_hole(ctx, 'gensquashfs', '--block-size', '4096')


# ----------------------------------------------------------------


def short_blocks(ctx, img, path):
    i = img.lookup(path)
    ctx.check(f'{path}: (fragment, data block lengths)', (NONE32, [131072, 68928]), (i.fragment, [b.length for b in img.blocks(i)]))


@route('SQUASHFS-FRAG-042', 0)
def no_tailend_x(ctx):
    files = {n: nonzero(ctx, 200000, n) for n in 'xy'}
    img = build(ctx, 'mksquashfs', files, '-always-use-fragments', '-action', 'no-tailend@name(x)')
    ctx.check('flags', 0x00E0, img.sb.flags)
    table(ctx, img, 1)
    short_blocks(ctx, img, 'x')
    y = at(ctx, img, 'y', 0, 0)
    ctx.check('y: (data block lengths, tail)', ([131072], 68928), ([b.length for b in img.blocks(y)], len(img.fragment_data(0))))
    reads(ctx, img, files)
    mount(ctx)


def all_blocks(ctx, tool, flags, *opts):
    files = {'x': nonzero(ctx, 200000, 'x')}
    img = build(ctx, tool, files, *opts)
    ctx.check('flags', flags, img.sb.flags)
    ctx.check('superblock fragments', 0, img.sb.fragments)
    short_blocks(ctx, img, 'x')
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-042', 1)
def both_bits(ctx):
    all_blocks(ctx, 'mksquashfs', 0x00F0, '-no-fragments', '-always-use-fragments')


@route('SQUASHFS-FRAG-042', 2)
def both_bits_sqfstar(ctx):
    all_blocks(ctx, 'sqfstar', 0x0070, '-no-fragments')


@route('SQUASHFS-FRAG-043', 0)
def sparse_fragment_block(ctx):
    ctx.file('src/z', bytes(1000))
    ctx.file('sort.txt', '0 [nosparse] z\n')
    ctx.run('gensquashfs', '--pack-dir', 'src', '--compressor', 'gzip', '--sort-file', 'sort.txt', 'out.sqfs')
    img = ctx.image()
    ctx.check('superblock fragments', 1, img.sb.fragments)
    ctx.check('entry 0 (start_block, size)', (0, 0), (img.fragments.entries[0].start_block, img.fragments.entries[0].size))
    ctx.check('inode_table_start', 96, img.sb.inode_table_start)
    z = img.lookup('/z')
    ctx.check('type, file_size, sparse, nlink, fragment, offset', (9, 1000, 1000, 1, 0, 0),
              (z.inode_type, z.file_size, z.sparse, z.nlink, z.fragment, z.offset))
    ctx.check('the surplus block word at 56, the next inode at', ('00000000', z.soff + 60), (z.raw(56, 4).hex(), img.root.soff))
    ctx.check('the word at byte 0 read as a metadata header', 0x7368, int.from_bytes(img.raw(0, 2), 'little'))
    mount(ctx)
