"""SQUASHFS-SPARSE: hole words, the sparse field, and the inode type that goes with them."""
import os

import buildcheck
from buildcheck import PINS

NONE32 = 0xFFFFFFFF
B = 131072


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


def mks(ctx, *opts):
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *opts)
    return ctx.image()


def blocks(ctx, kinds, size=B, seed='s'):
    """File contents by block: 'r' random, 't' text, '0'/'h' zeros ('h': to be left as a hole)."""
    out = []
    for i, k in enumerate(kinds):
        out.append(ctx.random(size, f'{seed}{i}') if k == 'r' else ctx.text(size, f'{seed}{i}') if k == 't' else bytes(size))
    return out


def make(ctx, rel, parts, holes=()):
    """Write `parts` one after another; the parts whose index is in `holes` stay unwritten."""
    data = b''.join(parts)
    at, written = 0, []
    for i, p in enumerate(parts):
        if i not in holes:
            written.append((at, p))
        at += len(p)
    ctx.sparse(rel, len(data), written)
    st = os.stat(ctx.path(rel))
    ctx.expect(f'{rel}: the source {"has holes" if holes else "is fully allocated"}',
               (st.st_blocks * 512 < st.st_size) == bool(holes), (st.st_blocks, st.st_size))
    return data


def word(kind, w, size=B):
    """Is list word `w` of the kind: 0 hole, 'raw' stored whole, 'c' compressed, 'nz' any stored."""
    if kind == 0:
        return w == 0
    if kind == 'raw':
        return w == 0x1000000 | size
    if kind == 'c':
        return 0 < w < size
    return w != 0


def reg(ctx, img, path, itype, data, words, sparse=None, frag=False, size=B, read=True):
    """The regular file at `path`: type, file_size, block list, fragment, sparse field, and its bytes."""
    ino = img.lookup(path)
    ctx.need(f'{path}: inode_type', itype, ino.inode_type)
    ctx.check(f'{path}: file_size', len(data) if isinstance(data, bytes) else data, ino.file_size)
    ctx.check(f'{path}: block list words', len(words), len(ino.block_list))
    bad = [(i, hex(w)) for i, (k, w) in enumerate(zip(words, ino.block_list)) if not word(k, w, size)]
    ctx.check(f'{path}: words that are not {sorted({str(k) for k in words})} as listed', [], bad[:6])
    if frag:
        ctx.check(f'{path}: fragment index', 0, ino.fragment)
    else:
        ctx.check(f'{path}: fragment', NONE32, ino.fragment)
    if itype == 9:
        ctx.check(f'{path}: sparse', sparse, ino.sparse)
        ctx.check(f'{path}: sparse is at offset 32, 8 bytes', (32, 8), ino.layout['sparse'])
    if read and isinstance(data, bytes):
        ctx.check(f'{path}: content reads back', True, img.content(ino) == data)
    return ino


def six(ctx, *opts):
    data = make(ctx, 'src/s6.bin', blocks(ctx, 'rhrhhr'), holes={1, 3, 4})
    img = mks(ctx, *opts)
    ino = reg(ctx, img, '/s6.bin', 9, data, ['nz', 0, 'nz', 0, 0, 'nz'], sparse=393216)
    ctx.check('inode size', 80, ino.nbytes)
    return data, img, ino


@route('SQUASHFS-SPARSE-004', 0)
def sparse_too_large(ctx):
    data, img, ino = six(ctx, '-noI')
    words = list(ino.block_list)
    img = ctx.edit(img, 0, ino, 1572864)
    ino = img.lookup('/s6.bin')
    ctx.check('the bytes written', '0000180000000000', ino.raw(32, 8).hex())
    ctx.check('sparse, file_size', (1572864, 786432), (ino.sparse, ino.file_size))
    ctx.check('the words are untouched', words, ino.block_list)
    ctx.check('content', True, img.content(ino) == data)
    ctx.check('st_blocks in u64 arithmetic', 36028797018962432, ((ino.file_size - ino.sparse + 511) % 2 ** 64) >> 9)
    ctx.unchecked('stat st_blocks on a mount')


@route('SQUASHFS-SPARSE-006', 0)
def all_holes(ctx):
    data = make(ctx, 'src/zz.bin', blocks(ctx, '000'))
    reg(ctx, mks(ctx), '/zz.bin', 2, data, [0, 0, 0])
    ctx.unchecked('lseek and st_blocks on a mount')


@route('SQUASHFS-SPARSE-009', 0)
def middle_hole(ctx):
    data = make(ctx, 'src/hm.bin', blocks(ctx, 'r0rr'))
    img = mks(ctx)
    ino = reg(ctx, img, '/hm.bin', 2, data, ['nz', 0, 'nz', 'nz'])
    ctx.check('start_block', 96, ino.start_block)
    b = img.blocks(ino)
    ctx.check('the hole adds 0 to the offsets', b[0].pos + b[0].stored, b[2].pos)


@route('SQUASHFS-SPARSE-010', 0)
def short_hole(ctx):
    data = make(ctx, 'src/ht.bin', blocks(ctx, 'rr') + [bytes(1000)])
    reg(ctx, mks(ctx), '/ht.bin', 2, data, ['nz', 'nz', 0])


def huge(ctx, rel, size, writes):
    ctx.sparse(rel, size, writes)


@route('SQUASHFS-SPARSE-012', 0)
def over_4g(ctx):
    size = 2 ** 32 + B
    huge(ctx, 'src/xl.bin', size, [(0, ctx.random(B, 1)), (32768 * B, ctx.random(B, 2))])
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', timeout=800)
    img = ctx.image()
    ino = reg(ctx, img, '/xl.bin', 9, 4295098368, ['nz'] + [0] * 32767 + ['nz'], sparse=4294836224)
    ctx.check('file_size field: offset, size', (24, 8), ino.layout['file_size'])
    ctx.check('inode size', 131132, ino.nbytes)
    b = img.blocks(ino)
    ctx.check('both data blocks read back', [True, True],
              [img.block_data(b[0]) == ctx.random(B, 1), img.block_data(b[-1]) == ctx.random(B, 2)])
    ctx.check('st_blocks by the formula', 512, (ino.file_size - ino.sparse + 511) >> 9)
