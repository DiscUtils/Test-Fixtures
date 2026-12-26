"""SQUASHFS-SB: the superblock."""
import os
import struct
import time

import buildcheck
import subprocess
import threading
from buildcheck import route, not_checkable

NONE64 = 0xFFFFFFFFFFFFFFFF
BS = 131072
BIG = BS + 1000                       # the records' "131072 + 1000 bytes"
RAW = ('-noI', '-noD', '-noF', '-noX')


# ---------------------------------------------------------------- sources

SMALL = {'a': (100, 1), 'b': (200, 2), 'd/c': (300, 3)}


def small(ctx):
    """"small tree: a directory with a few small files, each with distinct content"."""
    return {p: ctx.text(*v) for p, v in SMALL.items()}


def bigs(ctx, n=1):
    return {f'big{i}': ctx.text(BIG, 10 + i) for i in range(n)}


def put(ctx, files, dirs=(), where='src', xattrs=None):
    ctx.mkdir(where)
    for d in dirs:
        ctx.mkdir(f'{where}/{d}')
    for p, data in files.items():
        ctx.file(f'{where}/{p}', data, xattrs=(xattrs or {}).get(p))
    return files


def tar(ctx, files, dirs=(), rel='in.tar', xattrs=None):
    top = sorted({p.rsplit('/', 1)[0] for p in files if '/' in p} | set(dirs))
    members = [ctx.member(d, 'dir', mode=0o755) for d in top]
    members += [ctx.member(p, data=v, xattrs=(xattrs or {}).get(p)) for p, v in files.items()]
    ctx.tar(rel, members)


def build(ctx, tool, files, opts=(), dirs=(), xattrs=None, out='out.sqfs', env=None):
    """Sources (a tree, or in.tar), then `tool` with `opts`; returns the parsed image."""
    if tool in ('sqfstar', 'tar2sqfs'):
        tar(ctx, files, dirs, xattrs=xattrs)
        ctx.run(tool, *opts, out, stdin='in.tar', env=env)
    else:
        put(ctx, files, dirs, xattrs=xattrs)
        if tool == 'gensquashfs':
            ctx.run(tool, '-D', 'src', *opts, out, env=env)
        else:
            ctx.run(tool, 'src', out, *opts, env=env)
    return ctx.image(out)


def mk(ctx, files, *opts, **kw):
    return build(ctx, 'mksquashfs', files, ('-noappend', *opts), **kw)


# ---------------------------------------------------------------- checks

def raw(ctx, img, label, pos, hexes):
    ctx.check(label, hexes.replace(' ', '').lower(), img.raw(pos, len(bytes.fromhex(hexes))).hex())


def flags(ctx, img, want, label='flags'):
    ctx.check(label, f'{want:#06x}', f'{img.sb.flags:#06x}')


def tree(img):
    """{path: content} of the regular files."""
    return {p.decode()[1:]: img.content(i) for p, i in img.walk() if i.inode_type in (2, 9)}


def reads(ctx, img, files):
    ctx.check('the files read back (names)', sorted(files), sorted(tree(img)))
    ctx.check('the files read back (contents differing)', [], [p for p, v in tree(img).items() if files.get(p) != v])


def mount(ctx, img):
    """The sanity checks of squashfs_fill_super (linux v7.3 super.c, id.c, export.c, fragment.c, xattr_id.c)."""
    s, bad = img.sb, []
    size = img.size // 512 * 512
    if s.magic != 0x73717368 or s.s_major != 4 or (s.s_minor != 0 and s.s_minor < 0x8000):
        bad.append('magic or version')
    if s.bytes_used > size:
        bad.append('bytes_used beyond the device')
    if not (4096 <= s.block_size <= 1 << 20 and s.block_log <= 20 and s.block_size == 1 << s.block_log):
        bad.append('block size')
    if s.root_inode & 0xFFFF > 8192:
        bad.append('root offset')
    nxt = s.bytes_used
    if s.xattr_id_table_start != NONE64:
        h = img.xattrs.header
        if (h.xattr_ids * 16 + 8191) // 8192 * 8 != s.bytes_used - (s.xattr_id_table_start + 16):
            bad.append('xattr id index length')
        nxt = h.xattr_table_start
    if not s.no_ids or (s.no_ids * 4 + 8191) // 8192 * 8 != nxt - s.id_table_start:
        bad.append(f'id index length (next table {nxt}, id_table_start {s.id_table_start})')
    nxt = img.ids.words[0]
    if s.lookup_table_start != NONE64:
        if not s.inodes or (s.inodes * 8 + 8191) // 8192 * 8 != nxt - s.lookup_table_start:
            bad.append('export index length')
        nxt = img.export.words[0]
    if s.fragments:
        if s.fragment_table_start + (s.fragments * 16 + 8191) // 8192 * 8 > nxt:
            bad.append('fragment index runs into the next table')
        nxt = img.fragments.words[0]
    if s.directory_table_start > nxt or s.inode_table_start >= s.directory_table_start:
        bad.append('directory or inode table start')
    ctx.check("the kernel's mount-time checks (modelled from super.c) that fail", [], bad)
    ctx.check('parser errors', [], img.errors)


def valid(ctx, img, files):
    mount(ctx, img)
    reads(ctx, img, files)
    ctx.unchecked('the mount itself (its checks are modelled from super.c)')


def xattrs_of(img, path):
    return {e.full.decode(): e.value for e in img.xattr_list(img.lookup(path))}


# ---------------------------------------------------------------- magic, version

def magic(ctx, img):
    raw(ctx, img, 'bytes 0..3', 0, '68 73 71 73')
    ctx.check('le32 magic', 0x73717368, img.sb.magic)


def version(ctx, img):
    ctx.check('s_major, s_minor', (4, 0), (img.sb.s_major, img.sb.s_minor))
    ctx.check('(offset, size) of s_major, s_minor', ((28, 2), (30, 2)), (img.sb.layout['s_major'], img.sb.layout['s_minor']))
    raw(ctx, img, 'bytes 28..31', 28, '04 00 00 00')


def register_plain(case, index, tool, opts, checker):
    @route(case, index)
    def f(ctx):
        files = small(ctx)
        img = build(ctx, tool, files, opts)
        checker(ctx, img)
        valid(ctx, img, files)


for i, (tool, opts) in enumerate((('mksquashfs', ('-noappend',)), ('sqfstar', ()), ('gensquashfs', ()), ('tar2sqfs', ()))):
    register_plain('SQUASHFS-SB-001', i, tool, opts, magic)
    register_plain('SQUASHFS-SB-002', i, tool, opts, version)


@route('SQUASHFS-SB-001', 4)
def magic_libsquashfs(ctx):
    prefix = buildcheck.PINS['squashfs-tools-ng']
    ctx.file('w.c', LIBSQUASHFS_C)
    ctx.run('gcc', '-Wall', '-o', 'w', 'w.c', f'-I{prefix}/include', f'{prefix}/lib/libsquashfs.a',
            '-l:libz.so.1', '-l:liblzma.so.5', '-l:liblzo2.so.2', '-l:liblz4.so.1', '-l:libzstd.so.1', '-lpthread', ok=None)
    r = ctx.runs[-1]
    ctx.need('the program compiles', 0, r.rc) if r.rc else None
    import subprocess
    p = subprocess.run([os.path.join(ctx.tmp, 'w'), 'out.sqfs'], cwd=ctx.tmp, capture_output=True, timeout=60)
    ctx.need('the program runs', (0, b''), (p.returncode, p.stderr))
    ctx.choice('a program that writes an empty root with sqfs_super_init, the id table, the meta writers and sqfs_super_write')
    img = ctx.image()
    magic(ctx, img)
    s = img.sb
    ctx.check('file length: bytes_used padded to a multiple of 4096', (s.bytes_used + 4095) // 4096 * 4096, img.size)
    ctx.check('the padding is zeros', bytes(img.size - s.bytes_used).hex(), img.raw(s.bytes_used, img.size - s.bytes_used).hex())
    valid(ctx, img, {})


LIBSQUASHFS_C = r'''
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include "sqfs/super.h"
#include "sqfs/io.h"
#include "sqfs/compressor.h"
#include "sqfs/id_table.h"
#include "sqfs/meta_writer.h"
#include "sqfs/dir_writer.h"
#include "sqfs/inode.h"
#define CK(x) do { int e = (x); if (e) { fprintf(stderr, "line %d: %d\n", __LINE__, e); return 1; } } while (0)
int main(int argc, char **argv)
{
	sqfs_super_t super; sqfs_compressor_config_t cfg; sqfs_compressor_t *cmp; sqfs_file_t *file;
	sqfs_id_table_t *ids; sqfs_meta_writer_t *im, *dm; sqfs_dir_writer_t *dw; sqfs_inode_generic_t *ino;
	sqfs_u64 block; sqfs_u32 off; sqfs_u16 idx;
	CK(sqfs_super_init(&super, 131072, 0, SQFS_COMP_GZIP));
	CK(sqfs_compressor_config_init(&cfg, SQFS_COMP_GZIP, 131072, 0));
	CK(sqfs_compressor_create(&cfg, &cmp));
	file = sqfs_open_file(argv[1], SQFS_FILE_OPEN_OVERWRITE); CK(!file);
	CK(sqfs_super_write(&super, file));
	ids = sqfs_id_table_create(0); CK(!ids); CK(sqfs_id_table_id_to_index(ids, 0, &idx));
	im = sqfs_meta_writer_create(file, cmp, 0);
	dm = sqfs_meta_writer_create(file, cmp, SQFS_META_WRITER_KEEP_IN_MEMORY);
	dw = sqfs_dir_writer_create(dm, 0); CK(!im || !dm || !dw);
	CK(sqfs_dir_writer_begin(dw, 0));
	CK(sqfs_dir_writer_end(dw));
	ino = sqfs_dir_writer_create_inode(dw, 0, 0xFFFFFFFF, 2); CK(!ino);
	ino->base.mode = S_IFDIR | 0755; ino->base.inode_number = 1; ino->base.uid_idx = idx; ino->base.gid_idx = idx;
	super.inode_table_start = file->get_size(file);
	sqfs_meta_writer_get_position(im, &block, &off);
	super.root_inode_ref = (block << 16) | off;
	CK(sqfs_meta_writer_write_inode(im, ino));
	CK(sqfs_meta_writer_flush(im));
	CK(sqfs_meta_writer_flush(dm));
	super.directory_table_start = file->get_size(file);
	CK(sqfs_meta_write_write_to_file(dm));
	super.inode_count = 1;
	CK(sqfs_id_table_write(ids, file, &super, cmp));
	super.bytes_used = file->get_size(file);
	CK(sqfs_super_write(&super, file));
	static char pad[4096];
	CK(file->write_at(file, super.bytes_used, pad, 4096 - super.bytes_used % 4096));
	return 0;
}
'''


# ---------------------------------------------------------------- block sizes

def block(ctx, tool, value, log, hexes, opts, files=None):
    files = files or small(ctx)
    img = build(ctx, tool, files, (('-noappend',) if tool == 'mksquashfs' else ()) + opts)
    ctx.check('block_size', value, img.sb.block_size)
    ctx.check('block_log', log, img.sb.block_log)
    ctx.check('(offset, size) of block_size, block_log', ((12, 4), (22, 2)),
              (img.sb.layout['block_size'], img.sb.layout['block_log']))
    if hexes:
        raw(ctx, img, 'bytes of block_size', 12, hexes)
    valid(ctx, img, files)


BLOCKS = {'SQUASHFS-SB-003': (131072, 17, '00 00 02 00'),
          'SQUASHFS-SB-004': (4096, 12, '00 10 00 00'),
          'SQUASHFS-SB-005': (1048576, 20, '00 00 10 00')}
ORDER = ('mksquashfs', 'gensquashfs', 'sqfstar', 'tar2sqfs')


def register_block(case, index, tool):
    @route(case, index)
    def f(ctx):
        value, log, hexes = BLOCKS[case]
        option = '-b' if tool in ('mksquashfs', 'sqfstar') else '--block-size'
        block(ctx, tool, value, log, hexes, (option, str(value)))


def register_blocks(index, tool):
    @route('SQUASHFS-SB-006', index)
    def f(ctx):
        option = '-b' if tool in ('mksquashfs', 'sqfstar') else '--block-size'
        for value, log in ((8192, 13), (65536, 16), (262144, 18), (524288, 19)):
            with ctx.variant(str(value)):
                block(ctx, tool, value, log, None, (option, str(value)))


for i, tool in enumerate(ORDER):
    for case in BLOCKS:
        register_block(case, i, tool)
    register_blocks(i, tool)


# ---------------------------------------------------------------- uncompressed bits

@route('SQUASHFS-SB-007', 0)
@route('SQUASHFS-SB-007', 1)
def noi(ctx):
    tool, want = (('mksquashfs', 0xC1), ('sqfstar', 0x61))[ctx.index]
    files = small(ctx)
    img = mk(ctx, files, '-noI') if ctx.index == 0 else build(ctx, tool, files, ('-noI',))
    flags(ctx, img, want)
    ctx.check('inode table blocks with a clear uncompressed bit', [], [b.pos for b in img.inode_table.blocks if b.compressed])
    valid(ctx, img, files)


@route('SQUASHFS-SB-008', 0)
@route('SQUASHFS-SB-008', 1)
def nod(ctx):
    tool, want = (('mksquashfs', 0xC2), ('sqfstar', 0x62))[ctx.index]
    files = {**small(ctx), 'big': ctx.text(BIG, 'nod')}
    img = mk(ctx, files, '-noD') if ctx.index == 0 else build(ctx, tool, files, ('-noD',))
    if ctx.index == 0:
        ctx.check('the large file has two data blocks', 2, len(img.lookup('/big').block_list))
    flags(ctx, img, want)
    words = [w for i in img.inodes if i.inode_type in (2, 9) for w in i.block_list]
    ctx.expect('scenario: data blocks are stored (uncompressed): the image has at least one data block', words,
               f'no inode has a block list word; fragments = {img.sb.fragments}')
    ctx.check('data block size words without bit 24', [], [w for w in words if not w & 0x1000000])
    valid(ctx, img, files)


def nof_check(ctx, img, files, want):
    flags(ctx, img, want)
    ctx.expect('at least one fragment block', img.sb.fragments >= 1, img.sb.fragments)
    ctx.check('fragment blocks without bit 24', [], [f.size for f in img.fragments.entries if not f.size & 0x1000000]
              if img.fragments else [])
    valid(ctx, img, files)


@route('SQUASHFS-SB-009', 0)
def nof_mk(ctx):
    files = small(ctx)
    nof_check(ctx, mk(ctx, files, '-noF'), files, 0xC8)


@route('SQUASHFS-SB-009', 1)
def nof_tar(ctx):
    files = small(ctx)
    nof_check(ctx, build(ctx, 'sqfstar', files, ('-noF',)), files, 0x68)


@route('SQUASHFS-SB-009', 2)
def nof_gen(ctx):
    files = {f'r{i}': ctx.random(200 + i, i) for i in range(3)}
    nof_check(ctx, build(ctx, 'gensquashfs', files), files, 0x268)


# ---------------------------------------------------------------- no fragments

def nofrag_check(ctx, img, files, want, minus_one):
    flags(ctx, img, want)
    ctx.check('fragments', 0, img.sb.fragments)
    if minus_one:
        ctx.check('fragment_table_start', NONE64, img.sb.fragment_table_start)
    else:
        ctx.expect('fragment_table_start is a write position, not -1',
                   img.sb.directory_table_start < img.sb.fragment_table_start <= img.sb.id_table_start,
                   img.sb.fragment_table_start)
    ctx.check('inodes that use a fragment', [], [i.inode_number for i in img.inodes
                                                 if i.inode_type in (2, 9) and i.fragment != 0xFFFFFFFF])
    valid(ctx, img, files)


@route('SQUASHFS-SB-010', 0)
def nofrag_mk(ctx):
    files = small(ctx)
    nofrag_check(ctx, mk(ctx, files, '-no-fragments'), files, 0xD0, False)


@route('SQUASHFS-SB-010', 1)
def nofrag_sqfstar(ctx):
    files = small(ctx)
    nofrag_check(ctx, build(ctx, 'sqfstar', files, ('-no-fragments',)), files, 0x70, False)


@route('SQUASHFS-SB-010', 2)
@route('SQUASHFS-SB-010', 3)
def nofrag_ng(ctx):
    files = bigs(ctx)
    img = build(ctx, 'gensquashfs' if ctx.index == 2 else 'tar2sqfs', files, ('--no-tail-packing',))
    ctx.check('the tail is a short last data block', 2, len(img.lookup('/big0').block_list))
    nofrag_check(ctx, img, files, 0x250, True)


# ---------------------------------------------------------------- duplicates bit

@route('SQUASHFS-SB-011', 0)
def dup_mk(ctx):
    files = small(ctx)
    img = mk(ctx, files)
    flags(ctx, img, 0xC0)
    valid(ctx, img, files)


@route('SQUASHFS-SB-011', 1)
def dup_gen(ctx):
    ctx.choice('a tree of one empty directory, so that there are no fragments as the how states')
    img = build(ctx, 'gensquashfs', {}, dirs=('d',))
    flags(ctx, img, 0x250)
    ctx.check('fragments', 0, img.sb.fragments)
    valid(ctx, img, {})


# ---------------------------------------------------------------- export table

def export_common(ctx, img, files, want=None):
    if want is not None:
        flags(ctx, img, want)
    ctx.check('flag EXPORT 0x80', True, img.flag('EXPORT'))
    ctx.expect('lookup_table_start is a real offset', img.sb.lookup_table_start != NONE64)
    ctx.need('an export table', True, img.export is not None)
    ctx.check('export entries that are no inode reference', [],
              [n for n, e in enumerate(img.export.entries) if img.inode_ref(e.ref).inode_number != n + 1])
    valid(ctx, img, files)


@route('SQUASHFS-SB-012', 0)
def export_mk(ctx):
    files = {f'f{i}': ctx.text(50, i) for i in range(4)}
    img = mk(ctx, files, '-exports')
    ctx.check('inodes', 5, img.sb.inodes)
    ctx.check('export payload bytes', 40, sum(len(b.data) for b in img.export.stream.blocks))
    ctx.check('export metadata blocks', 1, len(img.export.stream.blocks))
    b = img.export.stream.blocks[0]
    ctx.expect('the block is compressed, shorter than 40 bytes on disk', b.compressed and b.stored < 40,
               f'stored {b.stored}, compressed {b.compressed}')
    ctx.check('lookup_table_start = the index after the block', b.end, img.sb.lookup_table_start)
    ctx.check('index bytes', 8, len(img.export.words) * 8)
    export_common(ctx, img, files, 0xC0)


@route('SQUASHFS-SB-012', 1)
def export_sqfstar(ctx):
    files = small(ctx)
    export_common(ctx, build(ctx, 'sqfstar', files, ('-exports',)), files, 0xE0)


@route('SQUASHFS-SB-012', 2)
@route('SQUASHFS-SB-012', 3)
def export_ng(ctx):
    ctx.choice('a tree of one empty directory: no fragments, no xattrs')
    img = build(ctx, 'gensquashfs' if ctx.index == 2 else 'tar2sqfs', {}, ('--exportable',), dirs=('d',))
    export_common(ctx, img, {}, 0x2D0)
    ctx.check('order: inode, directory, export, id', True,
              img.sb.inode_table_start < img.sb.directory_table_start < img.export.words[0] < img.sb.id_table_start
              and img.sb.lookup_table_start < img.ids.words[0])


# ---------------------------------------------------------------- NOX

X = {'file': {'user.k': 'v'}}


def nox_check(ctx, img, files, want):
    flags(ctx, img, want)
    ctx.need('an xattr table', True, img.xattrs is not None)
    ctx.check('xattr data blocks without header bit 15', [], [b.pos for b in img.xattr_table.blocks if b.compressed])
    ctx.check('xattr id blocks without header bit 15', [], [b.pos for b in img.xattrs.stream.blocks if b.compressed])
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/file'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-013', 0)
@route('SQUASHFS-SB-013', 2)
def nox_mk(ctx):
    files = {'file': ctx.text(100)}
    nox_check(ctx, mk(ctx, files, '-noX', xattrs=X), files, 0x1C0)


@route('SQUASHFS-SB-013', 1)
def nox_sqfstar(ctx):
    files = {'file': ctx.text(100)}
    nox_check(ctx, build(ctx, 'sqfstar', files, ('-noX',), xattrs=X), files, 0x160)


# ---------------------------------------------------------------- NO_XATTR

def noxattr_check(ctx, img, files, want):
    flags(ctx, img, want)
    ctx.check('xattr_id_table_start', NONE64, img.sb.xattr_id_table_start)
    valid(ctx, img, files)


@route('SQUASHFS-SB-014', 0)
@route('SQUASHFS-SB-014', 1)
def noxattr_ng(ctx):
    img = build(ctx, ('gensquashfs', 'tar2sqfs')[ctx.index], {}, dirs=('d',))
    noxattr_check(ctx, img, {}, 0x250)


@route('SQUASHFS-SB-014', 2)
def noxattr_mk(ctx):
    files = small(ctx)
    noxattr_check(ctx, mk(ctx, files, '-no-xattrs'), files, 0x2C0)


# ---------------------------------------------------------------- compressor options

def options_block(ctx, img, hdr=0x8008):
    ctx.check('flag COMP_OPT 0x400', True, img.flag('COMP_OPT'))
    ctx.check('u16 header at 96', f'{hdr:#06x}', f"{struct.unpack('<H', img.raw(96, 2))[0]:#06x}")
    ctx.need('options block parsed', True, img.comp_opts is not None)
    ctx.check('data starts at', 106, img.data_start)


@route('SQUASHFS-SB-015', 0)
def opts_mk(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-comp', 'lz4', '-Xhc')
    flags(ctx, img, 0x4C0)
    options_block(ctx, img)
    ctx.check('lz4 version, flags', (1, 1), (img.comp_opts.version, img.comp_opts.flags))
    ctx.check('the first thing after the options block (fragment block)', 106, img.fragments.entries[0].start_block)
    valid(ctx, img, files)


@route('SQUASHFS-SB-015', 1)
def opts_gen(ctx):
    img = build(ctx, 'gensquashfs', {}, ('--compressor', 'lz4'), dirs=('d',))
    flags(ctx, img, 0x650)
    options_block(ctx, img)
    ctx.check('the first thing after the options block (inode table)', 106, img.sb.inode_table_start)
    valid(ctx, img, {})


def lz4_empty(ctx, tool):
    files = {f'e{i}': b'' for i in range(3)}
    img = build(ctx, tool, files, (('-noappend', '-comp', 'lz4') if tool == 'mksquashfs'
                                   else ('--force', '--compressor', 'lz4')))
    options_block(ctx, img)
    ctx.check('options payload bytes (version, flags)', 8, img.comp_opts.nbytes)
    ctx.check('inode_table_start', 106, img.sb.inode_table_start)
    valid(ctx, img, files)


@route('SQUASHFS-SB-032', 0)
def lz4_gen(ctx):
    lz4_empty(ctx, 'gensquashfs')


@route('SQUASHFS-SB-032', 1)
def lz4_mk(ctx):
    lz4_empty(ctx, 'mksquashfs')


# ---------------------------------------------------------------- NOID

def noid_check(ctx, img, files, want):
    flags(ctx, img, want)
    ctx.check('no_ids', 1, img.sb.no_ids)
    ctx.check('id metadata blocks', 1, len(img.ids.stream.blocks))
    b = img.ids.stream.blocks[0]
    ctx.check('id block header', '0x8004', f'{b.hdr:#06x}')
    ctx.check('id_table_start = 6 bytes after the block', b.pos + 6, img.sb.id_table_start)
    ctx.check('flag NOI', False, img.flag('NOI'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-016', 0)
@route('SQUASHFS-SB-016', 2)
def noid_mk(ctx):
    files = small(ctx)
    noid_check(ctx, mk(ctx, files, '-noId'), files, 0x8C0)


@route('SQUASHFS-SB-016', 1)
def noid_sqfstar(ctx):
    files = small(ctx)
    noid_check(ctx, build(ctx, 'sqfstar', files, ('-noId',)), files, 0x860)


# ---------------------------------------------------------------- field edits of flags, inodes, mkfs_time

def fresh(ctx, *opts, base_flags=0xC0, files=None):
    """The records' fresh base: mksquashfs -noappend of a small tree."""
    files = small(ctx) if files is None else files
    img = mk(ctx, files, *opts)
    flags(ctx, img, base_flags, 'base flags')
    return img, files


def flag_edit(ctx, img, files, value):
    ctx.expect('base: fragments > 0', img.sb.fragments > 0, img.sb.fragments)
    img = ctx.edit(img, 0, img.sb, value)
    valid(ctx, img, files)
    return img


@route('SQUASHFS-SB-017', 0)
def bit_check(ctx):
    img, files = fresh(ctx)
    flags(ctx, flag_edit(ctx, img, files, 0xC4), 0xC4)


@route('SQUASHFS-SB-018', 0)
def bit_unknown(ctx):
    img, files = fresh(ctx)
    flags(ctx, flag_edit(ctx, img, files, 0xF0C0), 0xF0C0)


@route('SQUASHFS-SB-019', 0)
def flags_zero(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-no-duplicates', '-no-exports')
    flags(ctx, img, 0)
    ctx.expect('fragments > 0', img.sb.fragments > 0, img.sb.fragments)
    ctx.check('lookup_table_start', NONE64, img.sb.lookup_table_start)
    valid(ctx, img, files)


@route('SQUASHFS-SB-020', 0)
def contra_action(ctx):
    files = {'x': ctx.text(1000)}
    img = mk(ctx, files, '-no-fragments', '-action', 'fragments@name(x)')
    ctx.check('fragments', 1, img.sb.fragments)
    flags(ctx, img, 0xD0)
    valid(ctx, img, files)


@route('SQUASHFS-SB-020', 1)
def contra_nofrag(ctx):
    img, files = fresh(ctx)
    img = flag_edit(ctx, img, files, 0xD0)
    flags(ctx, img, 0xD0)


@route('SQUASHFS-SB-020', 2)
def contra_export_set(ctx):
    img, files = fresh(ctx, '-no-exports', base_flags=0x40)
    ctx.check('base lookup_table_start', NONE64, img.sb.lookup_table_start)
    img = ctx.edit(img, 0, img.sb, 0xC0)
    flags(ctx, img, 0xC0)
    valid(ctx, img, files)


@route('SQUASHFS-SB-020', 3)
def contra_export_clear(ctx):
    img, files = fresh(ctx)
    ctx.expect('base: export table present', img.sb.lookup_table_start != NONE64)
    img = ctx.edit(img, 0, img.sb, 0x40)
    flags(ctx, img, 0x40)
    valid(ctx, img, files)


@route('SQUASHFS-SB-023', 0)
def inodes_max(ctx):
    img, files = fresh(ctx, '-no-exports', base_flags=0x40)
    ctx.check('base lookup_table_start', NONE64, img.sb.lookup_table_start)
    img = ctx.edit(img, 0, img.sb, 0xFFFFFFFF)
    ctx.check('inodes', 0xFFFFFFFF, img.sb.inodes)
    reads(ctx, img, files)
    ctx.unchecked('the mount')


# ---------------------------------------------------------------- counts

@route('SQUASHFS-SB-021', 0)
def one_mk(ctx):
    img = mk(ctx, {})
    ctx.check('inodes', 1, img.sb.inodes)
    ctx.check('fragments', 0, img.sb.fragments)
    ctx.check('export payload bytes', 8, sum(len(b.data) for b in img.export.stream.blocks))
    ctx.check('export blocks', 1, len(img.export.stream.blocks))
    b = img.export.stream.blocks[0]
    ctx.check('export block bytes on disk (2+8)', 10, b.end - b.pos)
    ctx.check('8-byte index follows', (b.end, 8), (img.sb.lookup_table_start, 8 * len(img.export.words)))
    ctx.check('root listing', [], img.dir(img.root).names)
    valid(ctx, img, {})


@route('SQUASHFS-SB-021', 1)
@route('SQUASHFS-SB-021', 2)
def one_ng(ctx):
    img = build(ctx, ('gensquashfs', 'tar2sqfs')[ctx.index - 1], {})
    ctx.check('inodes', 1, img.sb.inodes)
    ctx.check('root listing', [], img.dir(img.root).names)
    if ctx.index == 1:
        ctx.check('no export table', NONE64, img.sb.lookup_table_start)
    valid(ctx, img, {})


def six_hundred(ctx, img, files):
    ctx.check('inodes', 601, img.sb.inodes)
    basics = [i for i in img.inodes if i.inode_type == 2]
    ctx.check('basic regular inodes, their bytes', (600, 19200), (len(basics), sum(i.nbytes for i in basics)))
    ctx.check('root inode type (extended directory)', 8, img.root.inode_type)
    ctx.check('inode metadata blocks', 3, len(img.inode_table.blocks))
    ctx.check('the first two payloads', [8192, 8192], [len(b.data) for b in img.inode_table.blocks[:2]])
    ctx.check('inode blocks the directory headers name', [b.start for b in img.inode_table.blocks],
              sorted({h.start_block for h in img.dir(img.root).headers}))
    valid(ctx, img, files)


@route('SQUASHFS-SB-022', 0)
def many_mk(ctx):
    files = {f'f{i:03d}': b'' for i in range(600)}
    img = mk(ctx, files)
    ctx.check('export payload bytes', 4808, sum(len(b.data) for b in img.export.stream.blocks))
    ctx.check('export blocks', 1, len(img.export.stream.blocks))
    ctx.check('export index bytes', 8, 8 * len(img.export.words))
    six_hundred(ctx, img, files)


@route('SQUASHFS-SB-022', 1)
def many_gen(ctx):
    files = {f'f{i:03d}': b'' for i in range(600)}
    put(ctx, files)
    ctx.file('src/list', ''.join(f'file /{n} 0644 0 0\n' for n in files))
    ctx.run('gensquashfs', '-F', 'src/list', 'out.sqfs')
    six_hundred(ctx, ctx.image(), files)


def root_zero(ctx, img):
    ctx.check('root_inode', 0, img.sb.root_inode)
    ctx.check('(offset, size) of root_inode', (32, 8), img.sb.layout['root_inode'])
    ctx.check('the only inode', 1, len(img.inodes))
    ctx.check('root listing', [], img.dir(img.root).names)
    valid(ctx, img, {})


@route('SQUASHFS-SB-028', 0)
def empty_mk(ctx):
    root_zero(ctx, mk(ctx, {}))


@route('SQUASHFS-SB-028', 1)
def empty_gen(ctx):
    put(ctx, {})
    ctx.run('gensquashfs', '--pack-dir', 'src', '--force', 'out.sqfs')
    root_zero(ctx, ctx.image())


@route('SQUASHFS-SB-028', 2)
def empty_sqfstar(ctx):
    root_zero(ctx, build(ctx, 'sqfstar', {}, ('-force',)))


def empties(n):
    return {f'f{i:05d}': b'' for i in range(n)}


def lookup_blocks(ctx, img, inodes, blocks):
    ctx.check('inodes', inodes, img.sb.inodes)
    ctx.need('an export table', True, img.export is not None)
    ctx.check('export payload bytes', inodes * 8, sum(len(b.data) for b in img.export.stream.blocks))
    ctx.check('export metadata blocks', blocks, len(img.export.stream.blocks))
    ctx.check('next_table - lookup_table_start', blocks * 8, img.ids.words[0] - img.sb.lookup_table_start)
    ctx.check('index words more than 8194 apart', [],
              [(a, b) for a, b in zip(img.export.words, img.export.words[1:]) if b - a > 8194])


def spill(ctx, tool):
    for n, blocks in ((1023, 1), (1024, 2)):
        with ctx.variant(str(n + 1)):
            files = {f'f{i:04d}': b'' for i in range(n)}
            if tool == 'mksquashfs':
                img = mk(ctx, files)
            else:
                put(ctx, files)
                ctx.file('src/list', ''.join(f'file /{p} 0644 0 0\n' for p in files))
                ctx.run('gensquashfs', '--exportable', '-F', 'src/list', 'out.sqfs')
                img = ctx.image()
            lookup_blocks(ctx, img, n + 1, blocks)
            valid(ctx, img, files)


@route('SQUASHFS-SB-042', 0)
def spill_mk(ctx):
    spill(ctx, 'mksquashfs')


@route('SQUASHFS-SB-042', 1)
def spill_gen(ctx):
    spill(ctx, 'gensquashfs')


@route('SQUASHFS-SB-043', 0)
def many_inodes(ctx):
    files = empties(70000)
    img = mk(ctx, files)
    lookup_blocks(ctx, img, 70001, 69)
    ctx.check('index array bytes', 552, 8 * len(img.export.words))
    mount(ctx, img)
    ctx.check('names in the root', 70000, len(img.dir(img.root).names))
    ctx.unchecked('the mount and stat -f')


@route('SQUASHFS-SB-043', 1)
def inodes_max_edit(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-no-exports')
    ctx.check('base lookup_table_start', NONE64, img.sb.lookup_table_start)
    img = ctx.edit(img, 0, img.sb, 0xFFFFFFFF)
    ctx.check('inodes', 4294967295, img.sb.inodes)
    ctx.check('lookup_table_start', NONE64, img.sb.lookup_table_start)
    reads(ctx, img, files)
    ctx.unchecked('the mount and stat -f')


def ids65535(ctx, img):
    ctx.check('no_ids', 65535, img.sb.no_ids)
    raw(ctx, img, 'bytes at 26', 26, 'ff ff')
    sizes = [len(b.data) for b in img.ids.stream.blocks]
    ctx.check('id table payload bytes', 262140, sum(sizes))
    ctx.check('id blocks', [8192] * 31 + [8188], sizes)
    ctx.check('index bytes = next_table - id_table_start', (256, 256),
              (8 * len(img.ids.words), img.sb.bytes_used - img.sb.id_table_start))
    ctx.check('inodes', 65535, img.sb.inodes)
    ids = [e.id for e in img.ids.entries]
    wrong = [e.name for e in img.dir(img.root).entries
             for i in [img.entry_inode(e)] if (ids[i.uid], ids[i.guid]) != (int(e.name[1:]), int(e.name[1:]))]
    ctx.check('directories d<n> not owned by n:n', [], wrong[:5])
    mount(ctx, img)
    ctx.unchecked('the mount and ls -ln')


@route('SQUASHFS-SB-050', 0)
def ids_gen(ctx):
    ctx.file('list', ''.join(f'dir d{n} 0755 {n} {n}\n' for n in range(1, 65535)))
    ctx.choice('the root keeps the default owner 0:0, no --defaults given')
    ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs')
    ids65535(ctx, ctx.image())


@route('SQUASHFS-SB-050', 1)
def ids_mk(ctx):
    ctx.mkdir('src', uid=0, gid=0)
    ctx.file('defs', ''.join(f'd{n} d 755 {n} {n}\n' for n in range(1, 65535)))
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-pf', 'defs')
    ids65535(ctx, ctx.image())


# ---------------------------------------------------------------- mkfs_time

def mtimes(img):
    return {i.mtime for i in img.inodes}


def time_check(ctx, img, files, value=0):
    ctx.check('mkfs_time', value, img.sb.mkfs_time)
    ctx.check('(offset, size) of mkfs_time', (8, 4), img.sb.layout['mkfs_time'])
    valid(ctx, img, files)


@route('SQUASHFS-SB-024', 0)
def t0_option(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-mkfs-time', '0')
    ctx.check('inode mtimes of the files keep the source time', {1000000000},
              {i.mtime for i in img.inodes if i.inode_type == 2})
    time_check(ctx, img, files)


@route('SQUASHFS-SB-024', 1)
def t0_env(ctx):
    files = small(ctx)
    img = mk(ctx, files, env={'SOURCE_DATE_EPOCH': '0'})
    ctx.check('how: inode_time = 0 too', {0}, mtimes(img))
    time_check(ctx, img, files)


@route('SQUASHFS-SB-024', 2)
def t0_sqfstar(ctx):
    files = small(ctx)
    time_check(ctx, build(ctx, 'sqfstar', files, ('-mkfs-time', '0')), files)


@route('SQUASHFS-SB-024', 3)
@route('SQUASHFS-SB-024', 4)
def t0_ng(ctx):
    files = small(ctx)
    time_check(ctx, build(ctx, ('gensquashfs', 'tar2sqfs')[ctx.index - 3], files), files)


@route('SQUASHFS-SB-025', 0)
def t_now(ctx):
    files = small(ctx)
    before = int(time.time())
    img = mk(ctx, files)
    ctx.expect('mkfs_time is the build time', before <= img.sb.mkfs_time <= int(time.time()), img.sb.mkfs_time)
    valid(ctx, img, files)


@route('SQUASHFS-SB-025', 1)
@route('SQUASHFS-SB-051', 0)
def t_max_option(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-mkfs-time', '4294967295')
    raw(ctx, img, 'mkfs_time bytes', 8, 'ff ff ff ff')
    time_check(ctx, img, files, 0xFFFFFFFF)
    if ctx.case == 'SQUASHFS-SB-051':
        printed(ctx)


def printed(ctx):
    r = ctx.run('unsquashfs', '-mkfs-time', 'out.sqfs')
    ctx.check('unsquashfs -mkfs-time prints', '4294967295', r.out.decode().strip())
    text = ctx.run('unsquashfs', '-s', 'out.sqfs').text
    ctx.expect('unsquashfs -s prints the date (UTC)', 'Sun Feb  7 06:28:15 2106' in text, text[:200])


@route('SQUASHFS-SB-025', 2)
@route('SQUASHFS-SB-051', 1)
def t_max_edit(ctx):
    img, files = fresh(ctx)
    img = ctx.edit(img, 0, img.sb, 0xFFFFFFFF)
    time_check(ctx, img, files, 0xFFFFFFFF)
    if ctx.case == 'SQUASHFS-SB-051':
        printed(ctx)


# ---------------------------------------------------------------- bytes_used and the file length

def exact(ctx, tool, args, src, stdin_tar, unit=4096, size=5000):
    """Build, lengthen the one file by the gap to `unit`, rebuild; repeat while compressed tables still shift bytes_used."""
    for attempt in range(8):
        data = ctx.random(size, 7)
        if stdin_tar:
            tar(ctx, {'f': data})
            ctx.run(tool, *args, 'out.sqfs', stdin='in.tar')
        else:
            put(ctx, {'f': data})
            ctx.run(tool, *src, *args)
        img = ctx.image()
        gap = (unit - img.sb.bytes_used % unit) % unit
        if not gap:
            break
        previous = img.sb.bytes_used
        size += gap
        ctx.need('the file stays below 131072 bytes', True, size < BS)
    ctx.note(f'{attempt + 1} builds, file of {size} bytes')
    if tool == 'mksquashfs':
        ctx.check('the how: one rebuild is enough (bytes_used grows by exactly the added bytes)', 1, attempt)
    ctx.check('bytes_used == file length', img.size, img.sb.bytes_used)
    ctx.check(f'bytes_used % {unit}', 0, img.sb.bytes_used % unit)
    ctx.check('it is a multiple of 4096', unit == 4096, img.sb.bytes_used % 4096 == 0)
    ctx.check('(offset, size) of bytes_used', (40, 8), img.sb.layout['bytes_used'])
    valid(ctx, img, {'f': data})


@route('SQUASHFS-SB-026', 0)
def exact_mk(ctx):
    exact(ctx, 'mksquashfs', (), ('src', 'out.sqfs', '-noappend', '-nopad', '-no-fragments', *RAW, '-noId'), False, 1024, 4000)


@route('SQUASHFS-SB-026', 1)
def exact_sqfstar(ctx):
    exact(ctx, 'sqfstar', ('-force', '-nopad'), (), True)


@route('SQUASHFS-SB-026', 2)
def exact_gen(ctx):
    exact(ctx, 'gensquashfs', (), ('--pack-dir', 'src', '--force', '--no-pad', 'out.sqfs'), False)


@route('SQUASHFS-SB-026', 3)
def exact_tar2sqfs(ctx):
    exact(ctx, 'tar2sqfs', ('--force', '--no-pad'), (), True)


def padded(ctx, img, files):
    bu = img.sb.bytes_used
    ctx.expect('bytes_used is no multiple of 4096', bu % 4096, bu)
    ctx.check('file length = bytes_used padded to 4096', (bu + 4095) // 4096 * 4096, img.size)
    ctx.expect('1..4095 zero bytes follow', 0 < img.size - bu < 4096 and not any(img.raw(bu, img.size - bu)), img.size - bu)
    valid(ctx, img, files)


@route('SQUASHFS-SB-027', 0)
@route('SQUASHFS-SB-039', 1)
def pad_mk(ctx):
    files = small(ctx)
    padded(ctx, mk(ctx, files), files)


@route('SQUASHFS-SB-027', 1)
def pad_sqfstar(ctx):
    files = small(ctx)
    padded(ctx, build(ctx, 'sqfstar', files, ('-force',)), files)


@route('SQUASHFS-SB-027', 2)
def pad_gen(ctx):
    files = put(ctx, small(ctx))
    ctx.run('gensquashfs', '--pack-dir', 'src', '--force', 'out.sqfs')
    padded(ctx, ctx.image(), files)


@route('SQUASHFS-SB-027', 3)
def pad_tar2sqfs(ctx):
    files = small(ctx)
    padded(ctx, build(ctx, 'tar2sqfs', files, ('--force',)), files)


@route('SQUASHFS-SB-039', 0)
def trailing(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-nopad')
    ctx.check('file length before the append = bytes_used', img.sb.bytes_used, img.size)
    bu = img.sb.bytes_used
    with open(img.path, 'ab') as f:
        f.write(b'\xa5' * 4096)
    img = ctx.image()
    ctx.check('file length', bu + 4096, img.size)
    ctx.check('bytes_used untouched', bu, img.sb.bytes_used)
    valid(ctx, img, files)


# ---------------------------------------------------------------- root and table starts

def root260(ctx, img, files):
    ctx.check('inode bytes before the root (260 * 32)', 8320, img.root.soff)
    ctx.check('root offset', 128, img.sb.root_inode & 0xFFFF)
    ctx.expect('root block start is nonzero', img.sb.root_inode >> 16, img.sb.root_inode)
    ctx.check('the root is written last', img.inodes[-1].soff, img.root.soff)
    ctx.check('the files list', 260, len(img.dir(img.root).names))
    valid(ctx, img, files)


@route('SQUASHFS-SB-029', 0)
def root_mk(ctx):
    files = {f'f{i:03d}': b'' for i in range(260)}
    img = mk(ctx, files, *RAW)
    ctx.check('root_inode', 0x20020080, img.sb.root_inode)
    ctx.check('root_inode in decimal', 537002112, img.sb.root_inode)
    ctx.check('block start', 8194, img.sb.root_inode >> 16)
    root260(ctx, img, files)


@route('SQUASHFS-SB-029', 1)
def root_gen(ctx):
    files = put(ctx, {f'f{i:03d}': b'' for i in range(260)})
    ctx.run('gensquashfs', '--pack-dir', 'src', '--force', 'out.sqfs')
    root260(ctx, ctx.image(), files)


def order(ctx, img):
    s = img.sb
    starts = [s.inode_table_start, s.directory_table_start, s.fragment_table_start, s.lookup_table_start, s.id_table_start,
              s.xattr_id_table_start]
    ctx.expect('starts rise: inode < directory < fragment < export < id < xattr', all(a < b for a, b in zip(starts, starts[1:]))
               and starts[-1] < NONE64, starts)
    ctx.check('the last table ends at bytes_used', s.bytes_used, s.xattr_id_table_start + 16 + 8 * len(img.xattrs.words))


K = {'a': {'user.k': 'v'}}


def layout(ctx, img, numbers):
    """numbers: {label: (record, image)} pairs for the worked layout."""
    for label, (want, got) in numbers.items():
        ctx.check(label, want, got)


def extent(table_blocks):
    return table_blocks[0].pos, table_blocks[-1].end


@route('SQUASHFS-SB-030', 0)
def order_mk(ctx):
    files = {'a': b'hello'}
    img = mk(ctx, files, '-exports', *RAW, xattrs=K)
    s = img.sb
    order(ctx, img)
    ctx.need('fragments', 1, s.fragments)
    f = img.fragments.entries[0]
    layout(ctx, img, {
        'fragment block 96..101': ((96, 101), (f.start_block, f.start_block + (f.size & 0xFFFFFF))),
        'ext reg inode + root dir inode bytes': ([56, 32], [i.nbytes for i in img.inodes]),
        'inode table 101..191': ((101, 191), extent(img.inode_table.blocks)),
        'inode_table_start': (101, s.inode_table_start),
        'directory table 191..214': ((191, 214), extent(img.dir_table.blocks)),
        'directory_table_start': (191, s.directory_table_start),
        'fragment metadata 214..232': ((214, 232), extent(img.fragments.stream.blocks)),
        'fragment_table_start': (232, s.fragment_table_start),
        'export metadata 240..258': ((240, 258), extent(img.export.stream.blocks)),
        'lookup_table_start': (258, s.lookup_table_start),
        'id metadata 266..272': ((266, 272), extent(img.ids.stream.blocks)),
        'id_table_start': (272, s.id_table_start),
        'xattr kv block 280..292': ((280, 292), extent(img.xattr_table.blocks)),
        'xattr_table_start': (280, img.xattrs.header.xattr_table_start),
        'xattr id entry block 292..310': ((292, 310), extent(img.xattrs.stream.blocks)),
        'xattr_id_table_start': (310, s.xattr_id_table_start),
        'bytes_used': (334, s.bytes_used),
    })
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-030', 1)
def order_gen(ctx):
    files = put(ctx, {'a': b'hello'}, xattrs=K)
    ctx.run('gensquashfs', '--pack-dir', 'src', '--force', '--exportable', '--keep-xattr', 'out.sqfs')
    img = ctx.image()
    order(ctx, img)
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-031', 0)
@route('SQUASHFS-SB-031', 1)
@route('SQUASHFS-SB-031', 2)
def start96(ctx):
    files = {f'e{i}': b'' for i in range(3)}
    if ctx.index == 0:
        img = mk(ctx, files, '-comp', 'gzip')
    elif ctx.index == 1:
        put(ctx, files)
        ctx.run('gensquashfs', '--pack-dir', 'src', '--force', '--compressor', 'gzip', 'out.sqfs')
        img = ctx.image()
    else:
        img = build(ctx, 'tar2sqfs', files, ('--force', '--compressor', 'gzip'))
    ctx.check('inode_table_start', 96, img.sb.inode_table_start)
    ctx.check('(offset, size) of inode_table_start', (64, 8), img.sb.layout['inode_table_start'])
    ctx.check('flag COMP_OPT', False, img.flag('COMP_OPT'))
    valid(ctx, img, files)


def no_frag_table(ctx, img, files):
    ctx.check('fragments', 0, img.sb.fragments)
    ctx.check('fragment_table_start', NONE64, img.sb.fragment_table_start)
    ctx.check('(offset, size) of fragments, fragment_table_start', ((16, 4), (80, 8)),
              (img.sb.layout['fragments'], img.sb.layout['fragment_table_start']))
    ctx.check('flag NO_FRAG 0x10', True, img.flag('NO_FRAG'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-033', 0)
@route('SQUASHFS-SB-033', 1)
def nft_empty(ctx):
    files = {f'e{i}': b'' for i in range(3)}
    if ctx.index == 0:
        put(ctx, files)
        ctx.run('gensquashfs', '--pack-dir', 'src', '--force', 'out.sqfs')
        img = ctx.image()
    else:
        img = build(ctx, 'tar2sqfs', files, ('--force',))
    no_frag_table(ctx, img, files)


@route('SQUASHFS-SB-033', 2)
@route('SQUASHFS-SB-033', 3)
def nft_exact_block(ctx):
    files = {'f': ctx.text(BS)}
    img = build(ctx, 'gensquashfs' if ctx.index == 2 else 'tar2sqfs', files, dirs=('d',))
    no_frag_table(ctx, img, files)


@route('SQUASHFS-SB-033', 4)
def nft_edit(ctx):
    files = {'f': ctx.text(1000)}
    img = mk(ctx, files, '-no-fragments')
    ctx.check('base fragments', 0, img.sb.fragments)
    ctx.expect('base fragment_table_start is not -1', img.sb.fragment_table_start != NONE64)
    img = ctx.edit(img, 0, img.sb, NONE64)
    ctx.check('fragment_table_start', NONE64, img.sb.fragment_table_start)
    valid(ctx, img, files)


def no_table(ctx, img, files, bit=True):
    ctx.check('xattr_id_table_start', NONE64, img.sb.xattr_id_table_start)
    ctx.check('(offset, size) of xattr_id_table_start', (56, 8), img.sb.layout['xattr_id_table_start'])
    if bit:
        ctx.check('flag 0x200 NO_XATTRS', True, img.flag('NO_XATTR'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-034', 0)
def nx_option_with_xattrs(ctx):
    files = small(ctx)
    ctx.choice('the source carries user.k on a file')
    no_table(ctx, mk(ctx, files, '-no-xattrs', xattrs=K), files)


@route('SQUASHFS-SB-034', 4)
def nx_option(ctx):
    files = small(ctx)
    no_table(ctx, mk(ctx, files, '-no-xattrs'), files)


@route('SQUASHFS-SB-034', 1)
def nx_gen(ctx):
    files = put(ctx, small(ctx), xattrs=K)
    ctx.run('gensquashfs', '--pack-dir', 'src', '--force', 'out.sqfs')
    no_table(ctx, ctx.image(), files)


@route('SQUASHFS-SB-034', 5)
def nx_gen_short(ctx):
    files = small(ctx)
    no_table(ctx, build(ctx, 'gensquashfs', files, xattrs=K), files)


@route('SQUASHFS-SB-034', 2)
def nx_tar(ctx):
    files = small(ctx)
    no_table(ctx, build(ctx, 'tar2sqfs', files, ('--force',)), files)


@route('SQUASHFS-SB-034', 6)
def nx_tar_short(ctx):
    files = small(ctx)
    no_table(ctx, build(ctx, 'tar2sqfs', files), files)


@route('SQUASHFS-SB-034', 3)
def nx_40(ctx):
    files = put(ctx, small(ctx), xattrs=K)
    ctx.choice('the source carries user.k on a file ("any source tree")')
    ctx.run('mksquashfs@4.0', 'src', 'out.sqfs', '-noappend')
    no_table(ctx, ctx.image(), files, bit=False)


@route('SQUASHFS-SB-035', 0)
def xt_mk(ctx):
    files = {'a': b''}
    img = mk(ctx, files, '-no-exports', *RAW, xattrs=K)
    s = img.sb
    layout(ctx, img, {
        'inode table 96..186': ((96, 186), extent(img.inode_table.blocks)),
        'ext reg inode + dir inode bytes': ([56, 32], [i.nbytes for i in img.inodes]),
        'inode_table_start': (96, s.inode_table_start),
        'directory table 186..209': ((186, 209), extent(img.dir_table.blocks)),
        'fragment_table_start (zero length)': (209, s.fragment_table_start),
        'lookup_table_start': (NONE64, s.lookup_table_start),
        'id block 209..215': ((209, 215), extent(img.ids.stream.blocks)),
        'id_table_start': (215, s.id_table_start),
        'xattr kv block 223..235': ((223, 235), extent(img.xattr_table.blocks)),
        'xattr_table_start': (223, img.xattrs.header.xattr_table_start),
        'xattr id entries 235..253': ((235, 253), extent(img.xattrs.stream.blocks)),
        'xattr_id_table_start': (253, s.xattr_id_table_start),
        'index 269..277': (269, img.xattrs.word_pos),
        'bytes_used': (277, s.bytes_used),
    })
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-035', 1)
def xt_gen(ctx):
    files = put(ctx, {'a': b''}, xattrs=K)
    ctx.run('gensquashfs', '--pack-dir', 'src', '--force', '--keep-xattr', 'out.sqfs')
    img = ctx.image()
    ctx.need('an xattr table', True, img.xattrs is not None)
    ctx.expect('the id table comes before the xattr tables', img.sb.id_table_start < img.xattrs.header.xattr_table_start)
    ctx.check('the header and index are last', img.sb.bytes_used, img.sb.xattr_id_table_start + 16 + 8 * len(img.xattrs.words))
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


# ---------------------------------------------------------------- the typical images

def typical(ctx):
    files = small(ctx)
    ctx.deviation("the record requires -b 131072 and -comp gzip; its how says no other option, and both are the defaults")
    img = mk(ctx, files)
    s = img.sb
    raw(ctx, img, 'magic bytes at 0', 0, '68 73 71 73')
    version(ctx, img)
    ctx.check('block_size, block_log', (131072, 17), (s.block_size, s.block_log))
    ctx.check('compression (gzip)', 1, s.compression)
    flags(ctx, img, 0xC0)
    ctx.check('file length = ceil(bytes_used/4096)*4096', (s.bytes_used + 4095) // 4096 * 4096, img.size)
    ctx.expect('order: inode < directory < fragment < lookup < id', s.inode_table_start < s.directory_table_start
               < s.fragment_table_start < s.lookup_table_start < s.id_table_start < NONE64, s.values)
    ctx.expect('the data/fragment blocks come first', s.inode_table_start > 96, s.inode_table_start)
    valid(ctx, img, files)


route('SQUASHFS-SB-036', 0)(typical)


def init_image(ctx, img):
    flags(ctx, img, 0x250)
    s = img.sb
    ctx.check('lookup, xattr, fragment table starts', (NONE64,) * 3,
              (s.lookup_table_start, s.xattr_id_table_start, s.fragment_table_start))
    ctx.expect('inode, directory and id tables have real starts',
               all(x < s.bytes_used for x in (s.inode_table_start, s.directory_table_start, s.id_table_start)), s.values)
    ctx.check('fragments', 0, s.fragments)
    valid(ctx, img, {})


@route('SQUASHFS-SB-037', 0)
@route('SQUASHFS-SB-037', 1)
def sq_init(ctx):
    init_image(ctx, build(ctx, ('gensquashfs', 'tar2sqfs')[ctx.index], {}, dirs=('d', 'd/e')))


def no_export(ctx, img, files):
    ctx.check('lookup_table_start', NONE64, img.sb.lookup_table_start)
    ctx.check('(offset, size)', (88, 8), img.sb.layout['lookup_table_start'])
    ctx.check('flag bit 7 (0x80)', False, img.flag('EXPORT'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-038', 0)
def ne_sqfstar(ctx):
    files = small(ctx)
    img = build(ctx, 'sqfstar', files)
    ctx.check('flag 0x20 ALWAYS_FRAG', True, img.flag('ALWAYS_FRAG'))
    no_export(ctx, img, files)


@route('SQUASHFS-SB-038', 1)
def ne_mk(ctx):
    files = small(ctx)
    no_export(ctx, mk(ctx, files, '-no-exports'), files)


@route('SQUASHFS-SB-038', 2)
def ne_gen(ctx):
    files = small(ctx)
    no_export(ctx, build(ctx, 'gensquashfs', files), files)


# ---------------------------------------------------------------- streamed images

def streamed(ctx, tool, args, files, nopad):
    if tool == 'sqfstar':
        tar(ctx, files)
        r = ctx.run('sqfstar', *args, stdin='in.tar')
    else:
        put(ctx, files)
        r = ctx.run('mksquashfs', 'src', '-', *args)
    ctx.file('out.sqfs', r.out)
    data = r.out
    ctx.need('something is streamed to stdout', True, len(data) > 96)
    ctx.check('placeholder magic at 0', struct.pack('<I', 0x53515348).hex(), data[:4].hex())
    ctx.check('the rest of the placeholder is zero', bytes(92), data[4:96])
    at = data.rfind(struct.pack('<I', 0x73717368))
    ctx.need('a real superblock follows', True, at > 0)
    bu = struct.unpack_from('<Q', data, at + 40)[0]
    if nopad:
        ctx.check('the real superblock is at bytes_used', bu, at)
        ctx.check('file length = bytes_used + 96', bu + 96, len(data))
        ctx.expect('bytes_used % 4096 != 0', bu % 4096, bu)
    else:
        ctx.check('the real superblock is at ceil(D/4096)*4096', (bu + 4095) // 4096 * 4096, at)
    # the stored positions count from byte 0: put the real superblock there to parse and read the tree
    ctx.file('moved.sqfs', data[at:at + 96] + data[96:at])
    img = ctx.image('moved.sqfs')
    ctx.check('parser errors', [], img.errors)
    reads(ctx, img, files)
    ctx.note('the streamed file is not parsed as written; the tree is read from a copy with the real superblock at 0')
    os.remove(ctx.path('out.sqfs'))
    ctx.unchecked('the mount refusing the streamed file (offset 0 has no hsqs magic, super.c)')
    return img


@route('SQUASHFS-SB-040', 0)
def stream_mk(ctx):
    streamed(ctx, 'mksquashfs', ('-stream',), small(ctx), False)


@route('SQUASHFS-SB-040', 1)
def stream_sqfstar(ctx):
    streamed(ctx, 'sqfstar', ('-stream',), small(ctx), False)


@route('SQUASHFS-SB-059', 0)
def stream_nopad_mk(ctx):
    img = streamed(ctx, 'mksquashfs', ('-stream', '-nopad'), {'f': ctx.random(5000, 3)}, True)
    flags(ctx, img, 0x80)


@route('SQUASHFS-SB-059', 1)
def stream_nopad_sqfstar(ctx):
    img = streamed(ctx, 'sqfstar', ('-stream', '-nopad'), {'f': ctx.random(5000, 3)}, True)
    flags(ctx, img, 0x20)


# ---------------------------------------------------------------- xattr bits against the sentinel

@route('SQUASHFS-SB-041', 0)
def xbits_mk(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-noX')
    flags(ctx, img, 0x1C0)
    ctx.check('flag NO_XATTR', False, img.flag('NO_XATTR'))
    ctx.check('xattr_id_table_start', NONE64, img.sb.xattr_id_table_start)
    valid(ctx, img, files)


@route('SQUASHFS-SB-041', 1)
def xbits_nox(ctx):
    img, files = fresh(ctx)
    img = ctx.edit(img, 0, img.sb, 0x1C0)
    flags(ctx, img, 0x1C0)
    ctx.check('xattr_id_table_start', NONE64, img.sb.xattr_id_table_start)
    valid(ctx, img, files)


@route('SQUASHFS-SB-041', 2)
def xbits_noxattr(ctx):
    files = {'a': ctx.text(100)}
    img = mk(ctx, files, xattrs=K)
    ctx.choice('the named base is a fresh mksquashfs -noappend image of one file with user.k')
    flags(ctx, img, 0xC0, 'base flags')
    ctx.need('base has an xattr table', True, img.sb.xattr_id_table_start != NONE64)
    img = ctx.edit(img, 0, img.sb, 0x2C0)
    flags(ctx, img, 0x2C0)
    ctx.check('user.k is still in the table', {'user.k': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


# ---------------------------------------------------------------- id table bounded by the xattr table

def id_bound(ctx, img, files, path):
    ctx.check('no_ids', 1, img.sb.no_ids)
    ctx.need('an xattr table', True, img.xattrs is not None)
    ctx.check('one xattr', 1, img.xattrs.header.xattr_ids)
    ctx.check('id index words', 1, len(img.ids.words))
    ctx.check('id_table_start + 8 = xattr_table_start', img.sb.id_table_start + 8, img.xattrs.header.xattr_table_start)
    ctx.check('the index array ends at bytes_used', img.sb.bytes_used,
              img.sb.xattr_id_table_start + 16 + 8 * len(img.xattrs.words))
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, path))
    valid(ctx, img, files)


@route('SQUASHFS-SB-044', 0)
def bound_mk(ctx):
    files = {'a': ctx.text(100)}
    img = mk(ctx, files, '-p', 'a x user.k=v')
    ctx.expect('lookup table before the id table', img.sb.lookup_table_start < img.sb.id_table_start)
    id_bound(ctx, img, files, '/a')


@route('SQUASHFS-SB-044', 1)
def bound_gen(ctx):
    files = put(ctx, {'a': ctx.text(100)})
    ctx.file('map', '# file: a\nuser.k="v"\n')
    ctx.run('gensquashfs', '-D', 'src', '--xattr-file', 'map', 'out.sqfs')
    img = ctx.image()
    ctx.expect('the header is last but the index', img.sb.xattr_id_table_start > img.xattrs.header.xattr_table_start
               if img.xattrs else False)
    id_bound(ctx, img, files, '/a')


# ---------------------------------------------------------------- appending

@route('SQUASHFS-SB-045', 0)
def append(ctx):
    a = put(ctx, {'a1': ctx.text(100, 1), 'a2': ctx.text(200, 2)}, where='dirA')
    b = put(ctx, {'b1': ctx.text(300, 3)}, where='dirB')
    ctx.run('mksquashfs', 'dirA', 'img.sqfs')
    old = ctx.image('img.sqfs')
    ctx.check('inodes after step 1', 3, old.sb.inodes)
    before = old.sb.values
    old_data_end = old.sb.inode_table_start
    ctx.run('mksquashfs', 'dirB', 'img.sqfs', '-no-recovery')
    img = ctx.image('img.sqfs')
    ctx.check('inodes', 4, img.sb.inodes)
    ctx.check('the root keeps inode number', 3, img.root.inode_number)
    ctx.check('the new file gets', 4, img.lookup('/b1').inode_number)
    for k in ('flags', 'block_size', 'compression'):
        ctx.check(f'{k} from the old superblock', before[k], img.sb.values[k])
    ctx.expect('bytes_used grows', img.sb.bytes_used > before['bytes_used'], img.sb.bytes_used)
    ctx.check('new data starts at the old inode_table_start', old_data_end,
              min(f.start_block for f in img.fragments.entries if f.start_block >= old_data_end))
    ctx.check('no_ids', before['no_ids'], img.sb.no_ids)
    valid(ctx, img, {**a, **b})


not_checkable('SQUASHFS-SB-046', 0, 'huge size', 'needs a 4352 MiB source file and an image of the same size (above 4 GiB): route 1 has a gap in its place')
route('SQUASHFS-SB-046', 1)(buildcheck.load('file').past_4g)


# ---------------------------------------------------------------- a few ids

def owners(img):
    ids = [e.id for e in img.ids.entries]
    return {p.decode(): (ids[i.uid], ids[i.guid]) for p, i in img.walk()}


def owned_tree(ctx):
    files = put(ctx, {'f': ctx.text(100), 'd/g': ctx.text(50)})
    ctx.attrs('src/f', uid=1000, gid=2000)
    ctx.attrs('src/d/g', uid=0, gid=0)
    ctx.attrs('src/d', uid=1000, gid=1000)
    ctx.attrs('src', uid=0, gid=0)
    ctx.choice('a further file inside the directory is owned by 0:0')
    return files


@route('SQUASHFS-SB-047', 0)
def ids3(ctx):
    files = owned_tree(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    img = ctx.image()
    ctx.check('no_ids', 3, img.sb.no_ids)
    ctx.check('(offset, size) of no_ids', (26, 2), img.sb.layout['no_ids'])
    ctx.check('ids', [0, 1000, 2000], sorted(e.id for e in img.ids.entries))
    ctx.check('id table bytes, blocks, index words', (12, 1, 1),
              (sum(len(b.data) for b in img.ids.stream.blocks), len(img.ids.stream.blocks), len(img.ids.words)))
    ctx.check('owners', {'/': (0, 0), '/f': (1000, 2000), '/d': (1000, 1000), '/d/g': (0, 0)}, owners(img))
    valid(ctx, img, files)


@route('SQUASHFS-SB-047', 1)
def ids1(ctx):
    files = owned_tree(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-all-root')
    img = ctx.image()
    ctx.check('no_ids', 1, img.sb.no_ids)
    ctx.check('owners', {(0, 0)}, set(owners(img).values()))
    valid(ctx, img, files)


# ---------------------------------------------------------------- tools-ng with every table

@route('SQUASHFS-SB-048', 0)
@route('SQUASHFS-SB-048', 1)
def all_ng(ctx):
    files = small(ctx)
    x = {'a': {'user.t': 'v'}}
    if ctx.index == 0:
        put(ctx, files, xattrs=x)
        ctx.run('gensquashfs', '--exportable', '--keep-xattr', '--pack-dir', 'src', 'out.sqfs')
        img = ctx.image()
    else:
        img = build(ctx, 'tar2sqfs', files, ('--exportable',), xattrs=x)
    s = img.sb
    ctx.expect('inode_table_start > 96', s.inode_table_start > 96, s.inode_table_start)
    starts = [s.inode_table_start, s.directory_table_start, s.fragment_table_start, s.lookup_table_start, s.id_table_start,
              s.xattr_id_table_start]
    ctx.expect('the six starts rise', all(a < b for a, b in zip(starts, starts[1:])) and starts[-1] < NONE64, starts)
    want = 0xE0 if any(f.size & 0x1000000 == 0 for f in img.fragments.entries) else 0xE8
    flags(ctx, img, want)
    ctx.check('the xattr reads back', {'user.t': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


# ---------------------------------------------------------------- compressor ids

IDS = {'gzip': 1, 'lzma': 2, 'lzo': 3, 'xz': 4, 'lz4': 5, 'zstd': 6}


def comp(ctx, tool, name):
    files = small(ctx)
    img = mk(ctx, files, '-comp', name) if tool == 'mksquashfs' else build(ctx, tool, files, ('-c', name))
    ctx.check('compression id', IDS[name], img.sb.compression)
    ctx.check('(offset, size) of compression', (20, 2), img.sb.layout['compression'])
    reads(ctx, img, files)
    if name == 'lz4':
        ctx.check('lz4 carries an options block', True, img.comp_opts is not None)


@route('SQUASHFS-SB-049', 0)
def comp_mk(ctx):
    for name in ('gzip', 'lzo', 'xz', 'lz4', 'zstd'):
        with ctx.variant(name):
            comp(ctx, 'mksquashfs', name)
    ctx.unchecked('the mounts')


@route('SQUASHFS-SB-049', 1)
def comp_gen(ctx):
    for name in ('lzma', 'gzip', 'lzo', 'xz', 'lz4', 'zstd'):
        with ctx.variant(name):
            comp(ctx, 'gensquashfs', name)
    ctx.unchecked('the mounts; lzma refused by the kernel')


# ---------------------------------------------------------------- COMP_OPT cleared

@route('SQUASHFS-SB-052', 0)
def compopt_clear(ctx):
    img = mk(ctx, {}, '-comp', 'gzip', '-Xcompression-level', '1', dirs=('d', 'e'))
    flags(ctx, img, 0x4C0, 'base flags')
    ctx.check('base options block header', '0x8008', f"{struct.unpack('<H', img.raw(96, 2))[0]:#06x}")
    ctx.check('base inode_table_start', 106, img.sb.inode_table_start)
    block_before = img.raw(96, 10)
    img = ctx.edit(img, 0, img.sb, b'\xc0\x00')
    flags(ctx, img, 0xC0)
    ctx.check('the options block stays', block_before, img.raw(96, 10))
    ctx.check('inode_table_start stays', 106, img.sb.inode_table_start)
    ctx.check('the listing', [b'd', b'e'], img.dir(img.root).names)
    ctx.unchecked('the mount')


# ---------------------------------------------------------------- absent optional tables

def chain57(ctx, img, files, minus_one):
    s = img.sb
    ctx.check('fragments', 0, s.fragments)
    if minus_one:
        ctx.check('fragment_table_start', NONE64, s.fragment_table_start)
    else:
        ctx.expect('fragment_table_start is not -1', s.fragment_table_start != NONE64)
    ctx.need('an export table', True, img.export is not None)
    ctx.check('export length = next_table - lookup_table_start', (s.inodes * 8 + 8191) // 8192 * 8,
              img.ids.words[0] - s.lookup_table_start)
    ctx.expect('directory_table_start <= lookup_table[0]', s.directory_table_start <= img.export.words[0])
    valid(ctx, img, files)


@route('SQUASHFS-SB-053', 0)
def c57_mk(ctx):
    files = small(ctx)
    chain57(ctx, mk(ctx, files, '-no-fragments'), files, False)


@route('SQUASHFS-SB-053', 1)
def c57_gen(ctx):
    files = bigs(ctx, 3)
    chain57(ctx, build(ctx, 'gensquashfs', files, ('--exportable', '--no-tail-packing')), files, True)


@route('SQUASHFS-SB-053', 2)
def c57_sqfstar(ctx):
    files = small(ctx)
    chain57(ctx, build(ctx, 'sqfstar', files, ('-exports', '-no-fragments')), files, False)


def chain58(ctx, img, files):
    s = img.sb
    ctx.check('fragments', 0, s.fragments)
    ctx.check('lookup_table_start, fragment_table_start', (NONE64, NONE64), (s.lookup_table_start, s.fragment_table_start))
    flags(ctx, img, 0x50)
    ctx.need('an xattr table', True, img.xattrs is not None)
    ctx.check('id table ends at xattr_table_start', img.xattrs.header.xattr_table_start,
              s.id_table_start + 8 * len(img.ids.words))
    ctx.expect('directory_table_start <= id_table[0]', s.directory_table_start <= img.ids.words[0])
    ctx.check('user.a', {'user.a': b'1'}, xattrs_of(img, '/big0'))
    valid(ctx, img, files)


@route('SQUASHFS-SB-054', 0)
def c58_gen(ctx):
    files = put(ctx, bigs(ctx, 3))
    ctx.file('src/list', ''.join(f'file /{p} 0644 0 0\n' for p in files))
    ctx.file('map', '# file: big0\nuser.a="1"\n')
    ctx.run('gensquashfs', '-F', 'src/list', '--xattr-file', 'map', '--no-tail-packing', 'out.sqfs')
    chain58(ctx, ctx.image(), files)


@route('SQUASHFS-SB-054', 1)
def c58_tar(ctx):
    files = bigs(ctx, 3)
    chain58(ctx, build(ctx, 'tar2sqfs', files, ('--no-tail-packing',), xattrs={'big0': {'user.a': '1'}}), files)


def chain60(ctx, img, files, minus_one):
    flags(ctx, img, 0xD0)
    ctx.need('an xattr table', True, img.xattrs is not None)
    ctx.check('id table ends at xattr_table_start', img.xattrs.header.xattr_table_start,
              img.sb.id_table_start + 8 * len(img.ids.words))
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/' + sorted(files)[0]))
    chain57(ctx, img, files, minus_one)


@route('SQUASHFS-SB-056', 0)
def c60_mk(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-exports', '-no-fragments', xattrs=K)
    chain60(ctx, img, files, False)


@route('SQUASHFS-SB-056', 1)
def c60_gen(ctx):
    files = bigs(ctx, 3)
    img = build(ctx, 'gensquashfs', files, ('--exportable', '--no-tail-packing', '--keep-xattr'),
                xattrs={'big0': {'user.k': 'v'}})
    chain60(ctx, img, files, True)


# ---------------------------------------------------------------- a gap after the fragment index

@route('SQUASHFS-SB-055', 0)
def gap(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-exports', xattrs=K)
    s = img.sb
    ctx.need('base: fragments, export, xattr', (True, True, True),
             (s.fragments > 0, img.export is not None, img.xattrs is not None))
    ctx.check('base: each index has one word', (1, 1, 1, 1), tuple(
        len(t.words) for t in (img.fragments, img.export, img.ids, img.xattrs)))
    old = dict(s.values)
    xs = old['xattr_id_table_start']
    values = (img.word(img.export, 0).word, img.word(img.ids, 0).word, img.xattrs.header.xattr_table_start,
              img.xattrs.words[0])
    export_at, id_at = old['lookup_table_start'], old['id_table_start']
    img = ctx.insert(img, 0, old['fragment_table_start'] + 8, bytes(16))
    for k, field in enumerate(('lookup_table_start', 'id_table_start', 'xattr_id_table_start', 'bytes_used'), 1):
        img = ctx.edit(img, k, img.sb, old[field] + 16)
    for k, (pos, value) in enumerate(zip((export_at, id_at, xs, xs + 16), values), 5):
        img = ctx.edit(img, k, img.at(pos + 16), value + 16)
    ctx.check('the 16 bytes after the fragment index are zero', bytes(16), img.raw(old['fragment_table_start'] + 8, 16))
    ctx.check('slack: fragment index end + 16 = first export block', old['fragment_table_start'] + 24, img.export.words[0])
    ctx.check('file length at least bytes_used', True, img.size >= img.sb.bytes_used)
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


# ---------------------------------------------------------------- ignored superblock bits

@route('SQUASHFS-SB-057', 0)
@route('SQUASHFS-SB-057', 1)
def minor(ctx):
    img = ctx.base('SQUASHFS-SB-030')
    before = tree(img)
    value = (b'\xff\xff', b'\x00\x80')[ctx.index]
    img = ctx.edit(img, 0, img.sb, value)
    ctx.check('s_major', 4, img.sb.s_major)
    ctx.expect('s_minor negative as signed short', struct.unpack('<h', img.raw(30, 2))[0] < 0)
    ctx.check('contents as the base', before, tree(img))
    ctx.check('parser errors other than the version', [], [e for e in img.errors if 'version' not in e])
    ctx.unchecked('the mount (super.c reads s_minor as short, so minor > 0 is false)')


@route('SQUASHFS-SB-058', 0)
def root_high(ctx):
    img = ctx.base('SQUASHFS-SB-036')
    before, value = tree(img), img.sb.root_inode
    ctx.check('base: bits 48-63 are zero', 0, value >> 48)
    img = ctx.edit(img, 0, img.sb, 1)
    ctx.check('root_inode', value | 0x0001000000000000, img.sb.root_inode)
    ctx.check('the block the kernel takes, (unsigned int)(root_inode >> 16)', value >> 16,
              (img.sb.root_inode >> 16) & 0xFFFFFFFF)
    root = img.inode_ref(img.sb.root_inode & 0xFFFFFFFFFFFF)
    ctx.check('the root listing', sorted(n for n in (b'a', b'b', b'd')), img.dir(root).names)
    ctx.check('contents as the base', sorted(before), sorted(SMALL))
    ctx.check('every other byte as the base', True, img.raw(96, img.size - 96) == open(ctx.path('base.sqfs'), 'rb').read()[96:])
    ctx.unchecked('the mount')


# ---------------------------------------------------------------- a filesystem at an offset

@route('SQUASHFS-SB-060', 0)
@route('SQUASHFS-SB-060', 1)
def offset(ctx):
    files = small(ctx)
    tool = ('mksquashfs', 'sqfstar')[ctx.index]
    if ctx.index == 0:
        put(ctx, files)
        ctx.run(tool, 'src', 'out.sqfs', '-noappend', '-offset', '4096')
        ctx.run(tool, 'src', 'zero.sqfs', '-noappend')
    else:
        tar(ctx, files)
        ctx.run(tool, '-offset', '4096', 'out.sqfs', stdin='in.tar')
        ctx.run(tool, 'zero.sqfs', stdin='in.tar')
    img = ctx.image('out.sqfs', offset=4096)
    zero = ctx.image('zero.sqfs')
    with open(ctx.path('out.sqfs'), 'rb') as f:
        data = f.read()
    ctx.check('bytes 0..4095 are zero', bytes(4096), data[:4096])
    ctx.check('length = 4096 + bytes_used rounded up to 4096', 4096 + (img.sb.bytes_used + 4095) // 4096 * 4096, len(data))
    strip = lambda s: {k: v for k, v in s.values.items() if k != 'mkfs_time'}
    ctx.check('superblock as at offset 0 (all fields but mkfs_time)', strip(zero.sb), strip(img.sb))
    valid(ctx, img, files)


CUT_SB = {4: '00000000', 16: '00000000', 24: '5002', 26: '0000', 32: '00' * 8, 40: '60' + '00' * 7, 48: 'ff' * 48}


def cut_superblock(ctx, sb):
    ctx.check('magic', b'hsqs', sb[:4])
    for off, want in CUT_SB.items():
        ctx.check(f'superblock bytes at {off}', want, sb[off:off + len(want) // 2].hex())
    ctx.unchecked('the refused mount')


@route('SQUASHFS-SB-061', 0)
def cut_by_edit(ctx):
    ctx.file('src/f', ctx.random(100000, 1))
    ctx.run('gensquashfs', '--pack-dir', 'src', '--compressor', 'gzip', '--no-pad', 'out.sqfs')
    img = ctx.image()
    ctx.check('data starts at', 96, img.fragments.entries[0].start_block)
    ctx.check('no xattr and no export table', 'ff' * 16, img.raw(56, 8).hex() + img.raw(88, 8).hex())
    for k in range(len(ctx.route['edits'])):
        img = ctx.edit(img, k, img.sb, bytes.fromhex(ctx.route['edits'][k]['value']))
    cut_superblock(ctx, img.raw(0, 96))


def killed(ctx, tool, args, feed=b''):
    """Start a writer, wait until the image has data and stops growing (or 1 MiB is written), and kill it."""
    import buildcheck
    argv = [f'{buildcheck.PINS["squashfs-tools-ng"]}/bin/{tool}', *args, 'out.sqfs']
    out = ctx.path('out.sqfs')
    p = subprocess.Popen(argv, cwd=ctx.tmp, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         preexec_fn=buildcheck._die_with_parent)
    try:
        threading.Thread(target=lambda: feed and (p.stdin.write(feed), p.stdin.flush()), daemon=True).start()
        size, still = -1, 0
        for _ in range(600):
            time.sleep(0.05)
            now = os.path.getsize(out) if os.path.exists(out) else 0
            still = still + 1 if now == size and now > 96 else 0
            size = now
            if still > 20 or (not feed and size > 1 << 20) or p.poll() is not None:
                break
        ctx.check('the writer still ran when it was killed', None, p.poll())
    finally:
        p.kill()
        p.wait()
    ctx.runs.append(buildcheck.Result(0, b'', b'', [tool, *args, 'out.sqfs']))
    ctx.expect('data blocks were written', os.path.getsize(out) > 96, os.path.getsize(out))
    with open(out, 'rb') as f:
        cut_superblock(ctx, f.read(96))


@route('SQUASHFS-SB-061', 1)
def cut_tar2sqfs(ctx):
    ctx.tar('in.tar', [ctx.member('f', data=ctx.random(8 << 20, 1))])
    with open(ctx.path('in.tar'), 'rb') as f:
        head = f.read(4 << 20)
    killed(ctx, 'tar2sqfs', ['--block-size', '131072', '--compressor', 'gzip', '--num-jobs', '1'], head)


@route('SQUASHFS-SB-061', 2)
def cut_gensquashfs(ctx):
    ctx.choice('a tree of 256 MiB in place of 4 GiB: the writer is killed as soon as 1 MiB is written')
    for i in range(4):
        ctx.file(f'src/f{i}', ctx.random(64 << 20, i))
    killed(ctx, 'gensquashfs', ['--pack-dir', 'src', '--compressor', 'gzip'])
