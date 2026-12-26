"""SQUASHFS-FRAG: fragment blocks, the fragment table, tails and the inode fields that name them."""
import string

import buildcheck
from buildcheck import not_checkable, route

NONE32, NONE64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
MK = ('mksquashfs', 'src', 'out.sqfs', '-noappend')
ACTION = ('-action', 'fragment(all)@true')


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


def no_table(ctx, img, start):
    ctx.check('superblock fragments', 0, img.sb.fragments)
    if start == 'end':
        ctx.check('fragment_table_start is the end of the directory table', img.dir_table.blocks[-1].end, img.sb.fragment_table_start)
    else:
        ctx.check('fragment_table_start', NONE64, img.sb.fragment_table_start)


def stored(entry):
    return entry.size & 0xFFFFFF


def mount(ctx):
    ctx.unchecked('what the mounted reader does')


# ----------------------------------------------------------------

@route('SQUASHFS-FRAG-001', 0)
def no_fragments(ctx):
    files = {f'f{i}': ctx.text(100, i) for i in range(3)}
    img = build(ctx, 'mksquashfs', files, '-no-fragments')
    no_table(ctx, img, 'end')
    ctx.check('flags', 0x00D0, img.sb.flags)
    for p in files:
        i = img.lookup(p)
        ctx.check(f'/{p}: fragment, block lengths', (NONE32, [100]), (i.fragment, [b.length for b in img.blocks(i)]))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-001', 1)
def no_fragments_tng(ctx):
    files = {'empty': b'', 'full': ctx.random(131072, 1)}
    img = build(ctx, 'gensquashfs', files)
    ctx.check('block_size', 131072, img.sb.block_size)
    no_table(ctx, img, -1)
    ctx.check('NO_FRAG', True, img.flag('NO_FRAG'))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-002', 0)
def no_tails(ctx):
    files = {'empty': b'', 'full': ctx.text(131072, 1)}
    img = build(ctx, 'mksquashfs', files)
    no_table(ctx, img, 'end')
    ctx.check('NO_FRAG', False, img.flag('NO_FRAG'))
    ctx.check('flags', 0x00C0, img.sb.flags)
    ctx.check('fragment fields', [NONE32, NONE32], [img.lookup(p).fragment for p in files])
    ctx.check('blocks of the full file', 1, len(img.lookup('full').block_list))
    reads(ctx, img, files)
    mount(ctx)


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


@route('SQUASHFS-FRAG-003', 0)
def one(ctx):
    files = {'f': b'a' * 100}
    one_fragment(ctx, build(ctx, 'mksquashfs', files), files, 'f')


@route('SQUASHFS-FRAG-003', 1)
def one_tng(ctx):
    files = {'f': b'a' * 100}
    img = build(ctx, 'gensquashfs', files)
    one_fragment(ctx, img, files, 'f')
    ctx.check('(NO_FRAG, ALWAYS_FRAG)', (False, True), (img.flag('NO_FRAG'), img.flag('ALWAYS_FRAG')))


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


@route('SQUASHFS-FRAG-008', 0)
def t1025(ctx):
    spill(ctx, 'mksquashfs', 1025, 3, *B)


@route('SQUASHFS-FRAG-008', 1)
def t1025_tng(ctx):
    spill(ctx, 'gensquashfs', 1025, 3, *B)


def t1024(ctx, tool):
    _, t = many(ctx, tool, 1024, *B, rand=True)
    ctx.check('index words', 2, len(t.words))


@route('SQUASHFS-FRAG-020', 0)
def t1024_mk(ctx):
    t1024(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-020', 1)
def t1024_tng(ctx):
    t1024(ctx, 'gensquashfs')


def both(ctx, tool):
    for n in (512, 513):
        with ctx.variant(str(n)):
            img, t = many(ctx, tool, n, *B, rand=True)
            ctx.check('index words', 1 if n == 512 else 2, len(t.words))
            if n == 513:
                ctx.check('entry 512 is at offset 0 of the second block', t.stream.blocks[1].soff, t.entries[512].soff)


@route('SQUASHFS-FRAG-021', 0)
def both_mk(ctx):
    both(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-021', 1)
def both_tng(ctx):
    both(ctx, 'gensquashfs')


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


def noflag(ctx, *opts):
    files = {'f': b'a' * 100}
    img = build(ctx, 'mksquashfs', files, *opts)
    e = one_fragment(ctx, img, files, 'f')
    ctx.check('entry size word', 0x01000064, e.size)
    raw_table(ctx, img)
    return img


@route('SQUASHFS-FRAG-010', 0)
def table_raw(ctx):
    img = noflag(ctx, '-noF')
    ctx.check('flags', 0x00C8, img.sb.flags)


@route('SQUASHFS-FRAG-010', 1)
def table_raw_nocomp(ctx):
    img = noflag(ctx, '-no-compression')
    ctx.check('(NOI, NOD, NOF, NOX)', (True,) * 4, tuple(img.flag(x) for x in ('NOI', 'NOD', 'NOF', 'NOX')))


def size_edit(ctx, k_value):
    img, _ = base100(ctx)
    img = ctx.edit(img, 0, img.fragments.entries[0], bytes.fromhex(k_value))
    ctx.check('entry size word', int.from_bytes(bytes.fromhex(k_value), 'little'), img.fragments.entries[0].size)
    ctx.unchecked('the mount succeeds and reading /f fails with EIO')
    return img


@route('SQUASHFS-FRAG-038', 0)
def size_bit24_only(ctx):
    size_edit(ctx, '00000001')


@route('SQUASHFS-FRAG-038', 1)
def size_zero(ctx):
    # the record has one route per element of `build`, each with one edit
    img = size_edit(ctx, '00000000')
    ctx.check('start_block', 96, img.fragments.entries[0].start_block)
    ctx.check('the first two data bytes', b'aa', img.raw(96, 2))
    ctx.expect('96+2+24929 is past bytes_used', 96 + 2 + 24929 > img.sb.bytes_used, img.sb.bytes_used)


# ---------------------------------------------------------------- ALWAYS_FRAG

def big_tail(ctx, tool, *opts):
    files = {'big': nonzero(ctx, 132072, 'big')}
    img = build(ctx, tool, files, *opts)
    table(ctx, img, 1)
    i = at(ctx, img, 'big', 0, 0)
    ctx.check('(block words, file_size)', (1, 132072), (len(i.block_list), i.file_size))
    ctx.check('the fragment holds the 1000-byte tail', files['big'][131072:], img.fragment_data(0))
    ctx.check('ALWAYS_FRAG', True, img.flag('ALWAYS_FRAG'))
    reads(ctx, img, files)
    mount(ctx)
    return img


@route('SQUASHFS-FRAG-011', 0)
def always_mk(ctx):
    img = big_tail(ctx, 'mksquashfs', '-always-use-fragments')
    ctx.check('flags', 0x00E0, img.sb.flags)


@route('SQUASHFS-FRAG-011', 1)
def always_sqfstar(ctx):
    big_tail(ctx, 'sqfstar')


@route('SQUASHFS-FRAG-011', 2)
def always_tng(ctx):
    big_tail(ctx, 'gensquashfs')


def small_and_big(ctx, tool, *opts):
    ctx.choice('small files a, b, c of 100, 200, 300 bytes and the large file z_big')
    files = {n: nonzero(ctx, s, n) for n, s in (('a', 100), ('b', 200), ('c', 300), ('z_big', 132072))}
    img = build(ctx, tool, files, *opts)
    reads(ctx, img, files)
    mount(ctx)
    return img


def two_blocks(ctx, img):
    table(ctx, img, 2)
    small = {img.lookup(n).fragment for n in 'abc'}
    ctx.check('fragment blocks used by the small files', 1, len(small))
    ctx.expect('the large tail is in the other block', img.lookup('z_big').fragment not in small, (small, img.lookup('z_big').fragment))


@route('SQUASHFS-FRAG-011', 3)
def always_mixed(ctx):
    img = small_and_big(ctx, 'mksquashfs', '-always-use-fragments')
    ctx.check('flags', 0x00E0, img.sb.flags)
    two_blocks(ctx, img)


@route('SQUASHFS-FRAG-011', 4)
def always_mixed_sqfstar(ctx):
    img = small_and_big(ctx, 'sqfstar')
    ctx.check('flags', 0x0060, img.sb.flags)
    two_blocks(ctx, img)


@route('SQUASHFS-FRAG-011', 5)
def always_mixed_tng(ctx):
    img = small_and_big(ctx, 'gensquashfs')
    raw = any(e.size & 0x1000000 for e in img.fragments.entries)
    ctx.check('flags (0x0260, plus 0x08 for a raw fragment block)', 0x0260 | (8 if raw else 0), img.sb.flags)
    ctx.check('NO_FRAG', False, img.flag('NO_FRAG'))
    ctx.check('the large file has a tail fragment', True, img.lookup('z_big').fragment != NONE32)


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


def exact(ctx, tool, offset, *opts):
    files = {'big_exact': ctx.random(262144, 'e')}
    img = build(ctx, tool, files, *opts)
    i = at(ctx, img, 'big_exact', NONE32, offset)
    ctx.check('data block lengths', [131072] * 2, [b.length for b in img.blocks(i)])
    no_table(ctx, img, 'end' if tool == 'mksquashfs' else -1)
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-014', 0)
def exact_mk(ctx):
    exact(ctx, 'mksquashfs', 0)


@route('SQUASHFS-FRAG-014', 1)
def exact_always(ctx):
    exact(ctx, 'mksquashfs', 0, '-always-use-fragments')


@route('SQUASHFS-FRAG-014', 2)
def exact_tng(ctx):
    exact(ctx, 'gensquashfs', NONE32)


@route('SQUASHFS-FRAG-014', 3)
def no_tail_packing(ctx):
    ctx.choice('a 100-byte file beside big_tail, for "a file <= block size still fragments"')
    files = {'big_tail': ctx.random(262844, 't'), 'small': ctx.text(100, 's')}
    img = build(ctx, 'gensquashfs', files, '--no-tail-packing')
    i = at(ctx, img, 'big_tail', NONE32, NONE32)
    ctx.check('data block lengths', [131072, 131072, 700], [b.length for b in img.blocks(i)])
    ctx.check('the small file has a fragment', 0, img.lookup('small').fragment)
    reads(ctx, img, files)
    mount(ctx)


def same_tail(ctx, tool, *opts):
    tail = nonzero(ctx, 600, 'T')
    files = {n: nonzero(ctx, 131072, n) + tail for n in 'ab'}
    img = build(ctx, tool, files, *opts)
    table(ctx, img, 1)
    a, b = at(ctx, img, 'a', 0, 0), at(ctx, img, 'b', 0, 0)
    ctx.check('offsets of fragment and offset in both inodes', [20, 24] * 2, [i.layout[x][0] for i in (a, b) for x in ('fragment', 'offset')])
    ctx.check('the fragment block is the tail once', tail, img.fragment_data(0))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-015', 0)
def same_tail_mk(ctx):
    same_tail(ctx, 'mksquashfs', '-always-use-fragments')


@route('SQUASHFS-FRAG-015', 1)
def same_tail_tng(ctx):
    same_tail(ctx, 'gensquashfs')


@route('SQUASHFS-FRAG-015', 2)
def same_tail_sqfstar(ctx):
    same_tail(ctx, 'sqfstar', '-force')


def sizes(ctx, tool, *opts):
    for bs, log in ((4096, 12), (1048576, 20)):
        with ctx.variant(str(bs)):
            files = {n: nonzero(ctx, s, n) for n, s in (('a', 500), ('b', 900), ('c', 1500))}
            img = build(ctx, tool, files, *opts, '-b', str(bs))
            ctx.check('(block_size, block_log)', (bs, log), (img.sb.block_size, img.sb.block_log))
            table(ctx, img, 1)
            for p, off in zip('abc', (0, 500, 1400)):
                at(ctx, img, p, 0, off)
            reads(ctx, img, files)
            mount(ctx)


@route('SQUASHFS-FRAG-016', 0)
def sizes_mk(ctx):
    sizes(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-016', 1)
def sizes_tng(ctx):
    sizes(ctx, 'gensquashfs')


@route('SQUASHFS-FRAG-016', 2)
def sizes_sqfstar(ctx):
    sizes(ctx, 'sqfstar', '-force')


def before_inodes(ctx, tool, *opts):
    files = {'a_small': ctx.text(100, 'a'), 'z_big': ctx.random(300000, 'z')}
    img = build(ctx, tool, files, *opts)
    table(ctx, img, 1)
    e = img.fragments.entries[-1]
    ctx.check('last fragment: start_block + stored size = inode_table_start', img.sb.inode_table_start, e.start_block + stored(e))
    at(ctx, img, 'a_small', 0, 0)
    ctx.check('the fragment block holds a_small only', files['a_small'], img.fragment_data(0))
    z = img.blocks(img.lookup('z_big'))
    ctx.check("z_big's data ends where the fragment block starts", z[-1].pos + z[-1].stored, e.start_block)
    reads(ctx, img, files)
    mount(ctx)
    return img


@route('SQUASHFS-FRAG-017', 0)
def before_inodes_mk(ctx):
    before_inodes(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-017', 1)
def before_inodes_tng(ctx):
    img = before_inodes(ctx, 'gensquashfs', '--no-tail-packing')
    z = img.lookup('z_big')
    ctx.check("z_big: (fragment, block lengths)", (NONE32, [131072, 131072, 37856]), (z.fragment, [b.length for b in img.blocks(z)]))


def linked(ctx, img, data):
    table(ctx, img, 1)
    for p in ('h1', 'h2'):
        i = at(ctx, img, p, 0, 0)
        ctx.check(f'{p}: (type, nlink, xattr)', (9, 2, NONE32), (i.inode_type, i.nlink, getattr(i, 'xattr', None)))
        ctx.check(f'{p}: offsets of fragment, offset, xattr, block_list', [44, 48, 52, 56],
                  [i.layout[x][0] for x in ('fragment', 'offset', 'xattr')] + [i.list_off])
    reads(ctx, img, {'h1': data, 'h2': data})
    mount(ctx)


@route('SQUASHFS-FRAG-018', 0)
def linked_mk(ctx):
    data = nonzero(ctx, 300, 'h')
    ctx.file('src/h1', data)
    ctx.hardlink('src/h2', 'src/h1')
    ctx.run(*MK)
    linked(ctx, ctx.image(), data)


@route('SQUASHFS-FRAG-018', 1)
def linked_tng(ctx):
    data = nonzero(ctx, 300, 'h')
    ctx.file('h.bin', data)
    ctx.file('list', 'file h1 0644 0 0 h.bin\nlink h2 0 0 0 h1\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    linked(ctx, ctx.image(), data)


def duplicate(ctx, tool, state, *opts):
    ctx.choice('two identical small files')
    files = {'a': b'a' * 100, 'b': b'a' * 100}
    img = build(ctx, tool, files, *opts)
    ctx.check('DUPLICATE flag', state, img.flag('DUPLICATE'))
    reads(ctx, img, files)
    mount(ctx)
    return img


@route('SQUASHFS-FRAG-019', 0)
def dup_set(ctx):
    img = duplicate(ctx, 'mksquashfs', True)
    ctx.check('flags', 0x00C0, img.sb.flags)


@route('SQUASHFS-FRAG-019', 1)
def dup_clear(ctx):
    img = duplicate(ctx, 'mksquashfs', False, '-no-duplicates')
    ctx.check('flags', 0x0080, img.sb.flags)


@route('SQUASHFS-FRAG-019', 2)
def dup_clear_sqfstar(ctx):
    duplicate(ctx, 'sqfstar', False, '-force', '-no-duplicates')


@route('SQUASHFS-FRAG-019', 3)
def dup_tng(ctx):
    img = duplicate(ctx, 'gensquashfs', True)
    ctx.check('it deduplicates: one location', 1, len({(img.lookup(p).fragment, img.lookup(p).offset) for p in 'ab'}))


# ----------------------------------------------------------------

def full_and_partial(ctx, tool, *opts):
    files = {n: ctx.random(s, n) for n, s in (('r1', 2048), ('r2', 2048), ('r3', 1000))}
    img = build(ctx, tool, files, *opts)
    t = table(ctx, img, 2)
    ctx.check('size words', ['0x1001000', '0x10003e8'], [hex(e.size) for e in t.entries])
    ctx.check('offset of size in the entry', 8, t.entries[0].layout['size'][0])
    for p, w in (('r1', (0, 0)), ('r2', (0, 2048)), ('r3', (1, 0))):
        at(ctx, img, p, *w)
    reads(ctx, img, files)
    mount(ctx)
    return img


@route('SQUASHFS-FRAG-022', 0)
def partial_mk(ctx):
    full_and_partial(ctx, 'mksquashfs', *B)


@route('SQUASHFS-FRAG-022', 1)
def partial_nof(ctx):
    img = full_and_partial(ctx, 'mksquashfs', *B, '-noF')
    ctx.expect('the fragment table is stored raw', not img.fragments.stream.blocks[0].compressed, img.fragments.stream.blocks[0])


@route('SQUASHFS-FRAG-022', 2)
def partial_tng(ctx):
    full_and_partial(ctx, 'gensquashfs', *B)


def three(ctx, tool, *opts):
    files = {n: nonzero(ctx, 3000, n) for n in 'abc'}
    img = build(ctx, tool, files, *opts)
    ctx.check('block_size', 4096, img.sb.block_size)
    table(ctx, img, 3)
    for k, p in enumerate('abc'):
        at(ctx, img, p, k, 0)
        ctx.check(f'{p}: no data blocks', 0, len(img.lookup(p).block_list))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-023', 0)
def three_mk(ctx):
    three(ctx, 'mksquashfs', *B)


@route('SQUASHFS-FRAG-023', 1)
def three_tng(ctx):
    three(ctx, 'gensquashfs', '--block-size', '4096')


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


def holed(ctx, tool, *opts):
    data = bytes(nonzero(ctx, 100, 'f'))
    ctx.sparse('src/f', 4196, [(4096, data)])
    if tool == 'mksquashfs':
        ctx.run(*MK, *opts)
    else:
        ctx.run('gensquashfs', *opts, '-D', 'src', 'out.sqfs')
    img = ctx.image()
    i = at(ctx, img, 'f', 0, 0)
    ctx.check('(type, block list, sparse, file_size)', (9, [0], 4096, 4196),
              (i.inode_type, i.block_list, getattr(i, 'sparse', None), i.file_size))
    reads(ctx, img, {'f': bytes(4096) + data})
    mount(ctx)


@route('SQUASHFS-FRAG-025', 0)
def holed_mk(ctx):
    holed(ctx, 'mksquashfs', *B, '-always-use-fragments')


@route('SQUASHFS-FRAG-025', 1)
def holed_tng(ctx):
    holed(ctx, 'gensquashfs', '--block-size', '4096')


@route('SQUASHFS-FRAG-025', 2)
def holed_action(ctx):
    a, d = ctx.text(300, 'a'), nonzero(ctx, 500, 'b')
    ctx.file('src/a_small', a)
    ctx.sparse('src/b_sparse', 131572, [(131072, d)])
    ctx.run(*MK, '-always-use-fragments', '-noI', '-noD', '-noF', '-noX', *ACTION)
    img = ctx.image()
    table(ctx, img, 1)
    at(ctx, img, 'a_small', 0, 0)
    i = at(ctx, img, 'b_sparse', 0, 300)
    ctx.check('(type, block list, sparse, file_size)', (9, [0], 131072, 131572),
              (i.inode_type, i.block_list, getattr(i, 'sparse', None), i.file_size))
    reads(ctx, img, {'a_small': a, 'b_sparse': bytes(131072) + d})
    ctx.unchecked('i_blocks = 1 on a mount')


def dirs(ctx, tool, *opts):
    files = {p: nonzero(ctx, s, p) for p, s in (('d1/a', 100), ('d2/b', 200), ('d3/c', 300))}
    img = build(ctx, tool, files, *opts)
    table(ctx, img, 1)
    for p, off in zip(files, (0, 100, 300)):
        at(ctx, img, p, 0, off)
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-026', 0)
def dirs_mk(ctx):
    dirs(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-026', 1)
def dirs_tng(ctx):
    dirs(ctx, 'gensquashfs')


def placed(ctx, tool, *opts):
    files = {n: nonzero(ctx, s, n) for n, s in (('0', 4096), ('a', 3000), ('b', 3000), ('c', 20000))}
    img = build(ctx, tool, files, *opts)
    t = table(ctx, img, 3)
    z = img.lookup('0')
    ctx.check('/0: block words (one full block, no tail)', 1, len(z.block_list))
    if tool == 'mksquashfs':
        ctx.check("/0's data block is at", 96, z.start_block)
    at(ctx, img, 'a', 0, 0)
    at(ctx, img, 'b', 1, 0)
    c = at(ctx, img, 'c', 2, 0)
    ctx.check('c: (full blocks, tail)', (4, 3616), (len(c.block_list), c.file_size % 4096))
    reads(ctx, img, files)
    mount(ctx)
    b = img.blocks(c)
    last = max(t.entries, key=lambda e: e.start_block)
    ctx.check('the last fragment block ends at the inode table', img.sb.inode_table_start, last.start_block + stored(last))
    ctx.expect("fragment 0 lies between /0's block and c's first block",
               img.blocks(z)[0].pos < t.entries[0].start_block < b[0].pos,
               (img.blocks(z)[0].pos, t.entries[0].start_block, b[0].pos))
    ctx.note(f'fragment starts {[e.start_block for e in t.entries]}, c blocks at {[x.pos for x in b]}')
    return t, b


@route('SQUASHFS-FRAG-027', 0)
def placed_mk(ctx):
    t, b = placed(ctx, 'mksquashfs', *B, '-always-use-fragments')
    ctx.check('fragment start_block values', [4192, 23576, 26576], [e.start_block for e in t.entries])
    ctx.check("c's blocks: first start and end", (7192, 23576), (b[0].pos, b[-1].pos + b[-1].stored))
    ctx.expect("fragments 1 and 2 follow c's data blocks", min(t.entries[1].start_block, t.entries[2].start_block) >= b[-1].pos + b[-1].stored,
               [e.start_block for e in t.entries])


@route('SQUASHFS-FRAG-027', 1)
def placed_tng(ctx):
    placed(ctx, 'gensquashfs', '--block-size', '4096')


for _k in (0, 1):
    not_checkable('SQUASHFS-FRAG-028', _k, 'huge size', 'needs a source file of 4.2 GiB and an image above 4 GiB: route 2 has a gap in its place')
route('SQUASHFS-FRAG-028', 2)(buildcheck.load('file').past_4g)


def index_array(ctx, tool):
    files = {'f': ctx.text(100, 1)}
    img = build(ctx, tool, files)
    t = table(ctx, img, 1)
    following = img.export if tool == 'mksquashfs' else img.ids
    ctx.check('an export table exists', tool == 'mksquashfs', img.export is not None)
    k = (img.sb.fragments * 16 + 8191) // 8192
    ctx.check('the next table starts right after the index', img.sb.fragment_table_start + 8 * k, following.words[0])
    ctx.expect('table[0] < fragment_table_start', t.words[0] < img.sb.fragment_table_start, t.words)
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-029', 0)
def index_mk(ctx):
    index_array(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-029', 1)
def index_tng(ctx):
    index_array(ctx, 'gensquashfs')


@route('SQUASHFS-FRAG-030', 0)
@route('SQUASHFS-FRAG-039', 0)
def sparse_tail(ctx):
    data = nonzero(ctx, 4096, 'z') + bytes(100)
    files = {'z': data}
    img = build(ctx, 'gensquashfs', files, '--block-size', '4096')
    z = img.lookup('z')
    ctx.check('z: fragment', NONE32, z.fragment)
    ctx.check('(type, words, sparse, file_size)', (9, 2, 100, 4196), (z.inode_type, len(z.block_list), getattr(z, 'sparse', None), z.file_size))
    ctx.check('the second word', 0, z.block_list[-1])
    ctx.check("the first word is block 0's stored size", img.blocks(z)[0].stored, z.block_list[0] & 0xFFFFFF)
    ctx.check('NO_FRAG', True, img.flag('NO_FRAG'))
    no_table(ctx, img, -1)
    reads(ctx, img, files)
    mount(ctx)


def last_partial(ctx, tool):
    ctx.choice('three files of 100, 200 and 300 bytes')
    files = {n: ctx.text(s, n) for n, s in (('a', 100), ('b', 200), ('c', 300))}
    img = build(ctx, tool, files)
    t = table(ctx, img, 1)
    e = t.entries[0]
    ctx.check('the block ends at the inode table', img.sb.inode_table_start, e.start_block + stored(e))
    ctx.expect('its size is below block_size', 0 < stored(e) < img.sb.block_size, hex(e.size))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-031', 0)
def last_mk(ctx):
    last_partial(ctx, 'mksquashfs')


@route('SQUASHFS-FRAG-031', 1)
def last_tng(ctx):
    last_partial(ctx, 'gensquashfs')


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


# ---------------------------------------------------------------- one compressor each

IDS = {'gzip': 1, 'lzo': 3, 'xz': 4, 'lz4': 5, 'zstd': 6}


def comp_files(ctx):
    return {n: ctx.text(200000 if n == 'big' else 3000, n) for n in ('a', 'b', 'big', 'c')}


def compressed_tails(ctx, img, files, comp, c_at):
    ctx.check('compression_id', IDS[comp], img.sb.compression)
    n = 1 if c_at == (0, 74928) else 2
    t = table(ctx, img, n)
    where = {'a': (0, 0), 'b': (0, 3000), 'c': c_at, 'big': (0, 6000) if n == 1 else (1, 0)}
    for p, w in where.items():
        at(ctx, img, p, *w)
    ctx.check('big: (block words, tail)', (1, 68928), (len(img.lookup('big').block_list), img.lookup('big').file_size - 131072))
    ctx.check('size word bit 24 of each fragment', [0] * n, [e.size >> 24 & 1 for e in t.entries])
    ctx.expect('each fragment shrank', all(stored(e) < len(img.fragment_data(k)) for k, e in enumerate(t.entries)), [stored(e) for e in t.entries])
    reads(ctx, img, files)
    mount(ctx)


def first_data(img):
    return min([img.lookup('big').start_block] + [e.start_block for e in img.fragments.entries])


def mk_comp(ctx, comp, *extra, header=None, flags=0x00E0):
    files = comp_files(ctx)
    img = build(ctx, 'mksquashfs', files, '-comp', comp, '-always-use-fragments', *extra, *ACTION)
    compressed_tails(ctx, img, files, comp, (0, 74928))
    ctx.check('flags', flags, img.sb.flags)
    if header:
        ctx.need('COMP_OPT', True, img.flag('COMP_OPT'))
        ctx.check('options block header at 96', header, img.comp_opts.block.hdr)
        ctx.check('the data blocks start at', 98 + (header & 0x7FFF), first_data(img))
    return img


def sqfstar_comp(ctx, comp):
    files = comp_files(ctx)
    img = build(ctx, 'sqfstar', files, '-comp', comp, '-force')
    compressed_tails(ctx, img, files, comp, (0, 6000))
    if comp == 'lz4':
        ctx.check('the data blocks start at', 106, first_data(img))


def tng_comp(ctx, comp):
    files = comp_files(ctx)
    img = build(ctx, 'gensquashfs', files, '--compressor', comp)
    compressed_tails(ctx, img, files, comp, (0, 74928))
    ctx.note(f'flags {img.sb.flags:#06x}')


def comp_case(case, comp, second, header2, first_header=None, first_flags=0x00E0):
    route(case, 0)(lambda ctx: mk_comp(ctx, comp, header=first_header, flags=first_flags) and None)

    def with_option(ctx):
        img = mk_comp(ctx, comp, *second, header=header2, flags=0x04E0)
        if comp == 'lz4':
            ctx.check('options flags word', 1, img.comp_opts.flags)

    route(case, 1)(with_option)
    route(case, 2)(lambda ctx: sqfstar_comp(ctx, comp))
    route(case, 3)(lambda ctx: tng_comp(ctx, comp))


comp_case('SQUASHFS-FRAG-033', 'gzip', ('-Xcompression-level', '1'), 0x8008)
comp_case('SQUASHFS-FRAG-034', 'lzo', ('-Xalgorithm', 'lzo1x_1'), 0x8008)
comp_case('SQUASHFS-FRAG-035', 'xz', ('-Xdict-size', '65536'), 0x8008)
comp_case('SQUASHFS-FRAG-036', 'lz4', ('-Xhc',), 0x8008, first_header=0x8008, first_flags=0x04E0)
comp_case('SQUASHFS-FRAG-037', 'zstd', ('-Xcompression-level', '19'), 0x8004)


# ----------------------------------------------------------------

@route('SQUASHFS-FRAG-040', 0)
def tailend_action(ctx):
    files = {n: nonzero(ctx, 132072, n) for n in ('big', 'other')}
    img = build(ctx, 'mksquashfs', files, '-action', 'tailend@name(big)')
    ctx.check('flags', 0x00C0, img.sb.flags)
    t = table(ctx, img, 1)
    b, o = at(ctx, img, 'big', 0, 0), img.lookup('other')
    ctx.check('big: (start_block, block list)', (96, [0x01020000]), (b.start_block, b.block_list))
    ctx.check('other: (start_block, block list, fragment)', (131168, [0x01020000, 0x010003E8], NONE32), (o.start_block, o.block_list, o.fragment))
    ctx.check('fragment 0: (start_block, size)', (263240, 0x010003E8), (t.entries[0].start_block, t.entries[0].size))
    reads(ctx, img, files)
    mount(ctx)


@route('SQUASHFS-FRAG-041', 0)
def not_ascending(ctx):
    files = {n: nonzero(ctx, s, n) for n, s in (('a', 1000), ('b', 7096), ('c', 7096))}
    img = build(ctx, 'mksquashfs', files, *B, '-always-use-fragments')
    t = table(ctx, img, 3)
    ctx.check('start_block values', [11288, 4192, 12288], [e.start_block for e in t.entries])
    ctx.check('size words', ['0x10003e8', '0x1000bb8', '0x1000bb8'], [hex(e.size) for e in t.entries])
    for k, p in enumerate('abc'):
        at(ctx, img, p, k, 0)
    ctx.check('b and c data blocks at', [96, 7192], [img.lookup(p).start_block for p in 'bc'])
    reads(ctx, img, files)
    mount(ctx)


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
