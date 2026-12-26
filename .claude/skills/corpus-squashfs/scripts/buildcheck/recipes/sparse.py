"""SQUASHFS-SPARSE: hole words, the sparse field, and the inode type that goes with them."""
import os
import subprocess

import buildcheck
from buildcheck import PINS

NONE32 = 0xFFFFFFFF
B = 131072
NOFRAG = NONE32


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


def gen(ctx, *opts):
    ctx.run('gensquashfs', '-D', 'src', *opts, 'out.sqfs')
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


@route('SQUASHFS-SPARSE-001', 0)
def xattr_lreg(ctx):
    data = ctx.random(200000, 1)
    ctx.file('src/f.bin', data, xattrs={'user.k': 'v'})
    img = mks(ctx)
    ino = reg(ctx, img, '/f.bin', 9, data, ['nz', 'nz'], sparse=0)
    ctx.check('inode size, nlink', (64, 1), (ino.nbytes, ino.nlink))
    ctx.check('xattrs', [(b'user.k', b'v')], [(e.full, e.value) for e in img.xattr_list(ino)])
    x = img.xattrs.entries[0]
    ctx.check('xattr id entry: ref, count, size', (0, 1, 8), (x.xattr, x.count, x.size))
    ctx.check('flags', '0xc0', hex(img.sb.flags))
    ctx.unchecked('st_blocks 392 on a mount')


@route('SQUASHFS-SPARSE-001', 1)
def linked_lreg(ctx):
    data = ctx.random(200000, 1)
    ctx.file('src/f.bin', data)
    ctx.hardlink('src/g.bin', 'src/f.bin')
    img = mks(ctx)
    ino = reg(ctx, img, '/f.bin', 9, data, ['nz', 'nz'], sparse=0)
    ctx.check('inode size, nlink', (64, 2), (ino.nbytes, ino.nlink))
    ctx.check('no xattrs', NONE32, ino.xattr)
    ctx.check('g.bin is the same inode', ino.ref, img.lookup('/g.bin').ref)
    ctx.check('flags', '0xc0', hex(img.sb.flags))
    ctx.unchecked('st_blocks 391 on a mount')


@route('SQUASHFS-SPARSE-002', 0)
def one_hole(ctx):
    data = make(ctx, 'src/h.bin', blocks(ctx, 'rhr'), holes={1})
    img = mks(ctx)
    ino = reg(ctx, img, '/h.bin', 9, data, ['nz', 0, 'nz'], sparse=B)
    ctx.check('inode size', 68, ino.nbytes)
    ctx.check('st_blocks by the formula', 512, (ino.file_size - ino.sparse + 511) >> 9)


def six(ctx, *opts):
    data = make(ctx, 'src/s6.bin', blocks(ctx, 'rhrhhr'), holes={1, 3, 4})
    img = mks(ctx, *opts)
    ino = reg(ctx, img, '/s6.bin', 9, data, ['nz', 0, 'nz', 0, 0, 'nz'], sparse=393216)
    ctx.check('inode size', 80, ino.nbytes)
    return data, img, ino


@route('SQUASHFS-SPARSE-003', 0)
def several_holes(ctx):
    _, _, ino = six(ctx)
    ctx.check('st_blocks by the formula', 768, (ino.file_size - ino.sparse + 511) >> 9)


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


@route('SQUASHFS-SPARSE-005', 0)
def basic_hole(ctx):
    data = make(ctx, 'src/z.bin', blocks(ctx, 'r0r'))
    img = mks(ctx)
    ino = reg(ctx, img, '/z.bin', 2, data, ['nz', 0, 'nz'])
    ctx.check('inode size', 44, ino.nbytes)


@route('SQUASHFS-SPARSE-006', 0)
def all_holes(ctx):
    data = make(ctx, 'src/zz.bin', blocks(ctx, '000'))
    reg(ctx, mks(ctx), '/zz.bin', 2, data, [0, 0, 0])
    ctx.unchecked('lseek and st_blocks on a mount')


@route('SQUASHFS-SPARSE-007', 0)
def first_written(ctx):
    data = make(ctx, 'src/hf.bin', blocks(ctx, '0rr'))
    img = mks(ctx)
    ino = reg(ctx, img, '/hf.bin', 2, data, [0, 'nz', 'nz'])
    ctx.check('start_block', 96, ino.start_block)
    ctx.unchecked('lseek and st_blocks on a mount')


@route('SQUASHFS-SPARSE-007', 1)
def first_hole(ctx):
    data = make(ctx, 'src/hf.bin', blocks(ctx, 'hrr'), holes={0})
    img = mks(ctx)
    ino = reg(ctx, img, '/hf.bin', 9, data, [0, 'nz', 'nz'], sparse=B)
    ctx.check('start_block', 96, ino.start_block)
    ctx.check('block list at offset 56', (56, 4), ino.layout['block_list[0]'])
    ctx.check('st_blocks by the formula', 512, (ino.file_size - ino.sparse + 511) >> 9)


@route('SQUASHFS-SPARSE-008', 0)
def hole_before_tail(ctx):
    data = make(ctx, 'src/hl.bin', blocks(ctx, 'r0') + [ctx.random(1000, 2)])
    img = mks(ctx, '-always-use-fragments')
    ino = reg(ctx, img, '/hl.bin', 2, data, ['nz', 0], frag=True)
    ctx.check('fragment offset', 0, ino.offset)
    ctx.check('flags', '0xe0', hex(img.sb.flags))
    after = img.inodes[img.inodes.index(ino) + 1]
    ctx.check('the next inode is the root', img.root.soff, after.soff)
    w = int.from_bytes(after.raw(0, 4), 'little')
    ctx.check('the word past the list: type 1 | mode 0x01ED << 16', hex(1 | 0x1ED << 16), hex(w))
    ctx.expect('it is below 2^25', 0 < w < 1 << 25, w)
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


@route('SQUASHFS-SPARSE-011', 0)
def long_list(ctx):
    parts = [ctx.random(4096, 1)] + [bytes(4096)] * 4094 + [ctx.random(4096, 2)]
    data = make(ctx, 'src/big.bin', parts)
    img = mks(ctx, '-b', '4096')
    ino = reg(ctx, img, '/big.bin', 2, data, ['nz'] + [0] * 4094 + ['nz'], size=4096)
    ctx.check('inode size', 16416, ino.nbytes)
    ctx.check('the inode starts the stream', 0, ino.soff)
    ctx.check('inode metadata blocks', 3, len(img.inode_table.blocks))
    ctx.check('the root inode is in block 2', img.inode_table.blocks[-1].start, img.root.ref[0])
    ctx.unchecked('reads through fill_meta_index on a mount')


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


@route('SQUASHFS-SPARSE-013', 0)
def zero_fragment(ctx):
    data = make(ctx, 'src/zt.bin', [bytes(1000)])
    img = mks(ctx, '-no-sparse')
    ino = reg(ctx, img, '/zt.bin', 2, data, [], frag=True)
    ctx.check('fragment offset', 0, ino.offset)


@route('SQUASHFS-SPARSE-013', 1)
def zero_tail_fragment(ctx):
    data = make(ctx, 'src/zt2.bin', blocks(ctx, 'r') + [bytes(1000)])
    img = mks(ctx, '-always-use-fragments', '-no-sparse')
    reg(ctx, img, '/zt2.bin', 2, data, ['nz'], frag=True)


@route('SQUASHFS-SPARSE-014', 0)
def stored_zeros(ctx):
    data = make(ctx, 'src/z', [bytes(B)])
    ino = reg(ctx, mks(ctx, '-no-sparse'), '/z', 2, data, ['c'])


@route('SQUASHFS-SPARSE-014', 1)
def stored_zeros_raw(ctx):
    data = make(ctx, 'src/z', [bytes(B)])
    ino = reg(ctx, mks(ctx, '-no-sparse', '-noD'), '/z', 2, data, ['raw'])


@route('SQUASHFS-SPARSE-014', 2)
def stored_zeros_gensquashfs(ctx):
    data = make(ctx, 'src/z', [bytes(B)])
    ctx.file('sort', '0 [nosparse] z\n')
    reg(ctx, gen(ctx, '--sort-file', 'sort'), '/z', 2, data, ['nz'])


PROGRAM = r'''
#include <sqfs/block.h>
#include <sqfs/block_processor.h>
#include <sqfs/block_writer.h>
#include <sqfs/compressor.h>
#include <sqfs/dir_writer.h>
#include <sqfs/frag_table.h>
#include <sqfs/id_table.h>
#include <sqfs/inode.h>
#include <sqfs/io.h>
#include <sqfs/meta_writer.h>
#include <sqfs/super.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define OK(x) do { int r_ = (x); if (r_) { fprintf(stderr, "line %d: %d\n", __LINE__, r_); exit(1); } } while (0)

int main(void)
{
    static char zero[131072];
    sqfs_compressor_config_t cfg;
    sqfs_compressor_t *cmp;
    sqfs_file_t *file;
    sqfs_super_t super;
    sqfs_block_writer_t *wr;
    sqfs_frag_table_t *tbl;
    sqfs_block_processor_t *proc;
    sqfs_id_table_t *ids;
    sqfs_meta_writer_t *im, *dm;
    sqfs_dir_writer_t *dirs;
    sqfs_inode_generic_t *inode = NULL, *root;
    sqfs_u64 ref, start;
    sqfs_u32 block, off;
    sqfs_u16 uid;

    OK(sqfs_compressor_config_init(&cfg, SQFS_COMP_GZIP, 131072, 0));
    OK(sqfs_compressor_create(&cfg, &cmp));
    file = sqfs_open_file("out.sqfs", SQFS_FILE_OPEN_OVERWRITE);
    OK(!file);
    OK(sqfs_super_init(&super, 131072, 0, SQFS_COMP_GZIP));
    OK(sqfs_super_write(&super, file));
    wr = sqfs_block_writer_create(file, 4096, 0);
    tbl = sqfs_frag_table_create(0);
    proc = sqfs_block_processor_create(131072, cmp, 1, 4, wr, tbl);
    ids = sqfs_id_table_create(0);
    OK(sqfs_block_processor_begin_file(proc, &inode, NULL, SQFS_BLK_IGNORE_SPARSE));
    OK(sqfs_block_processor_append(proc, zero, sizeof(zero)));
    OK(sqfs_block_processor_end_file(proc));
    OK(sqfs_block_processor_finish(proc));

    OK(sqfs_id_table_id_to_index(ids, 0, &uid));
    inode->base.mode = SQFS_INODE_MODE_REG | 0644;
    inode->base.inode_number = 1;
    im = sqfs_meta_writer_create(file, cmp, 0);
    dm = sqfs_meta_writer_create(file, cmp, SQFS_META_WRITER_KEEP_IN_MEMORY);
    dirs = sqfs_dir_writer_create(dm, 0);
    super.inode_table_start = file->get_size(file);
    sqfs_meta_writer_get_position(im, &start, &off);
    ref = (start << 16) | off;
    OK(sqfs_meta_writer_write_inode(im, inode));
    OK(sqfs_dir_writer_begin(dirs, 0));
    OK(sqfs_dir_writer_add_entry(dirs, "z", 1, ref, SQFS_INODE_MODE_REG | 0644));
    OK(sqfs_dir_writer_end(dirs));
    root = sqfs_dir_writer_create_inode(dirs, 0, 0xFFFFFFFF, 3);
    root->base.mode = SQFS_INODE_MODE_DIR | 0755;
    root->base.inode_number = 2;
    sqfs_meta_writer_get_position(im, &start, &off);
    super.root_inode_ref = (start << 16) | off;
    OK(sqfs_meta_writer_write_inode(im, root));
    OK(sqfs_meta_writer_flush(im));
    OK(sqfs_meta_writer_flush(dm));
    super.directory_table_start = file->get_size(file);
    OK(sqfs_meta_write_write_to_file(dm));
    super.inode_count = 2;
    OK(sqfs_frag_table_write(tbl, file, &super, cmp));
    OK(sqfs_id_table_write(ids, file, &super, cmp));
    super.bytes_used = file->get_size(file);
    OK(sqfs_super_write(&super, file));
    sqfs_destroy(file);
    return 0;
}
'''


@route('SQUASHFS-SPARSE-014', 3)
def stored_zeros_libsquashfs(ctx):
    pin = PINS['squashfs-tools-ng']
    ctx.file('z.c', PROGRAM)
    ctx.run('gcc', '-Wall', f'-I{pin}/include', 'z.c', f'-L{pin}/lib', '-lsquashfs', f'-Wl,-rpath,{pin}/lib', '-o', 'z')
    r = subprocess.run([os.path.join(ctx.tmp, 'z')], cwd=ctx.tmp, capture_output=True, timeout=60)
    ctx.need('the libsquashfs program', (0, b''), (r.returncode, r.stderr))
    ctx.choice('a gzip compressor; the program writes one file z and a root directory')
    reg(ctx, ctx.image(), '/z', 2, bytes(B), ['nz'])


@route('SQUASHFS-SPARSE-015', 0)
def one_zero_block(ctx):
    data = make(ctx, 'src/z', [bytes(B)], holes={0})
    img = mks(ctx)
    ino = reg(ctx, img, '/z', 9, data, [0], sparse=B - 1)
    ctx.check('block list at offset 56', (56, 4), ino.layout['block_list[0]'])
    ctx.check('no data block written: inode table right after the superblock', 96, img.sb.inode_table_start)


@route('SQUASHFS-SPARSE-015', 1)
def one_zero_block_gensquashfs(ctx):
    data = make(ctx, 'src/z', [bytes(B)], holes={0})
    img = gen(ctx)
    reg(ctx, img, '/z', 9, data, [0], sparse=B)
    ctx.check('no data block written', 96, img.sb.inode_table_start)


@route('SQUASHFS-SPARSE-016', 0)
def zero_tail_clamped(ctx):
    data = make(ctx, 'src/z', [bytes(B), bytes(100)], holes={0, 1})
    ino = reg(ctx, mks(ctx), '/z', 9, data, [0, 0], sparse=131171)
    ctx.check('block list at offset 56', (56, 4), ino.layout['block_list[0]'])


@route('SQUASHFS-SPARSE-017', 0)
def short_zeros_stored(ctx):
    data = make(ctx, 'src/z', [ctx.random(B, 'sparse019'), bytes(100)])
    reg(ctx, mks(ctx, '-no-sparse'), '/z', 2, data, ['nz', 'nz'])


@route('SQUASHFS-SPARSE-017', 1)
def short_zeros_stored_gensquashfs(ctx):
    data = make(ctx, 'src/z', [ctx.random(B, 'sparse019'), bytes(100)])
    ctx.file('sort', '0 [nosparse] z\n')
    reg(ctx, gen(ctx, '--no-tail-packing', '--sort-file', 'sort'), '/z', 2, data, ['nz', 'nz'])


def three_4k(ctx):
    return [ctx.random(4096, 's020a'), bytes(4096), ctx.random(4096, 's020c')]


def zero_middle(ctx, img, data):
    ino = reg(ctx, img, '/s', 9, data, ['nz', 0, 'nz'], sparse=4096, size=4096)
    ctx.check('block_size', 4096, img.sb.block_size)
    ctx.check('fragment at offset 44, block list at 56', ((44, 4), (56, 4)),
              (ino.layout['fragment'], ino.layout['block_list[0]']))
    ctx.check('st_blocks by the formula', 16, (ino.file_size - ino.sparse + 511) >> 9)


@route('SQUASHFS-SPARSE-018', 0)
def lib_sparse_gensquashfs(ctx):
    data = make(ctx, 'src/s', three_4k(ctx))
    zero_middle(ctx, gen(ctx, '--block-size', '4096'), data)


@route('SQUASHFS-SPARSE-018', 1)
def lib_sparse_tar2sqfs(ctx):
    data = b''.join(three_4k(ctx))
    ctx.tar('in.tar', [ctx.member('s', 'file', data)])
    ctx.run('tar2sqfs', '--block-size', '4096', 'out.sqfs', stdin='in.tar')
    zero_middle(ctx, ctx.image(), data)


@route('SQUASHFS-SPARSE-018', 2)
def host_hole_mksquashfs(ctx):
    data = make(ctx, 'src/s', three_4k(ctx), holes={1})
    zero_middle(ctx, mks(ctx, '-b', '4096'), data)


@route('SQUASHFS-SPARSE-018', 3)
def tar_sqfstar(ctx):
    data = b''.join(three_4k(ctx))
    ctx.tar('in.tar', [ctx.member('s', 'file', data)])
    ctx.run('sqfstar', '-b', '4096', 'out.sqfs', stdin='in.tar')
    zero_middle(ctx, ctx.image(), data)


def five_gib(ctx):
    ends = ctx.random(4096, 'h022a'), ctx.random(4096, 'h022b')
    huge(ctx, 'src/h', 5 * 2 ** 30, [(0, ends[0]), (5 * 2 ** 30 - B, ends[1])])
    return ends


def five_checks(ctx, img, ends):
    ino = reg(ctx, img, '/h', 9, 5368709120, ['nz'] + [0] * 40958 + ['nz'], sparse=5368446976)
    ctx.check('file_size', 0x140000000, ino.file_size)
    ctx.check('block list at offset 56', (56, 4), ino.layout['block_list[0]'])
    ctx.check('block list bytes', 163840, ino.nbytes - 56)
    b = img.blocks(ino)
    ctx.check('the end blocks read back', [True, True],
              [img.block_data(b[i]) == e + bytes(B - 4096) for i, e in zip((0, -1), ends)])


@route('SQUASHFS-SPARSE-019', 0)
def five_mksquashfs(ctx):
    ends = five_gib(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', timeout=800)
    five_checks(ctx, ctx.image(), ends)


@route('SQUASHFS-SPARSE-019', 1)
def five_gensquashfs(ctx):
    ends = five_gib(ctx)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs', timeout=800)
    five_checks(ctx, ctx.image(), ends)


@route('SQUASHFS-SPARSE-020', 0)
def run_of_holes(ctx):
    data = make(ctx, 'src/r', blocks(ctx, 'hhhttt', seed='r024'), holes={0, 1, 2})
    reg(ctx, mks(ctx), '/r', 9, data, [0, 0, 0, 'c', 'c', 'c'], sparse=393216)
    ctx.unchecked('readahead on a mount')


def mixed(ctx):
    return make(ctx, 'src/m', blocks(ctx, 'rht', seed='m025'), holes={1})


def mixed_checks(ctx, img, data):
    ino = reg(ctx, img, '/m', 9, data, ['raw', 0, 'c'], sparse=B)
    b = img.blocks(ino)
    ctx.check('block 2 lies at start_block + 131072 + 0', ino.start_block + B, b[2].pos)


@route('SQUASHFS-SPARSE-021', 0)
def mixed_mksquashfs(ctx):
    data = mixed(ctx)
    mixed_checks(ctx, mks(ctx), data)


@route('SQUASHFS-SPARSE-021', 1)
def mixed_gensquashfs(ctx):
    data = mixed(ctx)
    mixed_checks(ctx, gen(ctx), data)


@route('SQUASHFS-SPARSE-022', 0)
def basic_zero_word(ctx):
    data = make(ctx, 'src/z', [bytes(B)])
    reg(ctx, mks(ctx), '/z', 2, data, [0])


@route('SQUASHFS-SPARSE-023', 0)
def extended_sparse_zero(ctx):
    data = make(ctx, 'src/z', [bytes(B)])
    ctx.hardlink('src/z2', 'src/z')
    img = mks(ctx)
    ino = reg(ctx, img, '/z', 9, data, [0], sparse=0)
    ctx.check('nlink at offset 40', ((40, 4), 2), (ino.layout['nlink'], ino.nlink))
    ctx.check('block list at offset 56', (56, 4), ino.layout['block_list[0]'])
    ctx.check('z2 is the same inode', ino.ref, img.lookup('/z2').ref)


@route('SQUASHFS-SPARSE-024', 0)
def holes_and_tail(ctx):
    data = make(ctx, 'src/f', [bytes(B), bytes(B), ctx.random(100, 'f029')])
    img = mks(ctx, '-always-use-fragments')
    ino = reg(ctx, img, '/f', 2, data, [0, 0], frag=True)
    ctx.check('fragment, offset, file_size, list positions', [(20, 4), (24, 4), (28, 4), (32, 4)],
              [ino.layout[k] for k in ('fragment', 'offset', 'file_size', 'block_list[0]')])


@route('SQUASHFS-SPARSE-025', 0)
def small_zero_file(ctx):
    data = make(ctx, 'src/z', [bytes(1000)])
    img = mks(ctx)
    ino = reg(ctx, img, '/z', 2, data, [0])
    ctx.check('superblock fragments', 0, img.sb.fragments)
    ctx.check('fragment, file_size, block list positions', [(20, 4), (28, 4), (32, 4)],
              [ino.layout[k] for k in ('fragment', 'file_size', 'block_list[0]')])
    ctx.check('st_blocks by the formula', 2, ((ino.file_size - 1) >> 9) + 1)
