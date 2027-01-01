"""SQUASHFS-COMP: compressor ids, compressor options blocks, stored and compressed blocks."""
import struct

from buildcheck import route, not_checkable

IDS = {'gzip': 1, 'lzma': 2, 'lzo': 3, 'xz': 4, 'lz4': 5, 'zstd': 6}
BS = 131072


def tree(ctx, where='src'):
    """A compressible file of two blocks and a tail, a small file and enough names that the metadata compresses."""
    files = {'/big': ctx.text(300000), '/small': ctx.text(1000, 1)}
    files.update({f'/e{i:02d}': b'x' for i in range(40)})
    for p, data in files.items():
        ctx.file(where + p, data)
    return files


def tar_tree(ctx):
    files = tree(ctx, 'unused')
    ctx.tar('in.tar', [ctx.member(p[1:], data=d) for p, d in files.items()])
    return files


def pack(ctx, tool, *opts, files=None):
    """Pack tree() (or the files already made in src) with a writer; returns (image, files)."""
    if tool == 'mksquashfs':
        files = files or tree(ctx)
        ctx.run(tool, 'src', 'out.sqfs', '-noappend', *opts)
    elif tool == 'gensquashfs':
        files = files or tree(ctx)
        ctx.run(tool, '-D', 'src', *opts, 'out.sqfs')
    else:
        files = files or tar_tree(ctx)
        ctx.run(tool, *opts, 'out.sqfs', stdin='in.tar')
    return ctx.image(), files


def readback(ctx, img, files):
    bad = []
    for p, data in files.items():
        try:
            if img.content(img.lookup(p)) != data:
                bad.append(p)
        except Exception as e:                  # noqa: BLE001, a damaged block is the finding
            bad.append(f'{p}: {e}')
    ctx.check('files that do not read back (decoded by sqfs.py)', [], bad[:5])
    ctx.unchecked('mount')


def words(img, path):
    return img.lookup(path).block_list


def meta_blocks(img):
    return img.inode_table.blocks + img.dir_table.blocks


def options(ctx, img, payload, label='options block'):
    """A stored options block with exactly these bytes at byte 96."""
    ctx.check('superblock flag bit 10 (COMP_OPT)', True, img.flag('COMP_OPT'))
    ctx.check(f'{label}: header word at byte 96', (0x8000 | len(payload)).to_bytes(2, 'little').hex(), img.raw(96, 2).hex())
    ctx.check(f'{label}: payload', payload.hex(), img.raw(98, len(payload)).hex())


def data_starts(ctx, img, at):
    ctx.check('first data block', at, min(i.start_block for i in img.inodes if i.type == 'reg' and i.block_list))


def lz4opt(version=1, flags=0):
    return struct.pack('<II', version, flags)


# ---- the compressor ids

def ident(ctx, tool, name):
    opts = ('-c', name) if tool == 'gensquashfs' else ('-comp', name)
    img, files = pack(ctx, tool, *opts)
    ctx.check('compression id', IDS[name], img.sb.compression)
    ctx.check('compression field (offset, size)', (20, 2), img.sb.layout['compression'])
    ctx.check('metadata blocks that are stored raw', [], [b.pos for b in meta_blocks(img) if not b.compressed])
    w = words(img, '/big')
    ctx.expect('the data blocks are compressed', w and all(x and not x & 0x1000000 for x in w), w)
    readback(ctx, img, files)
    ctx.unchecked('the decompressor of the kernel build')


def _ident(case, name):
    for k, tool in enumerate(('mksquashfs', 'sqfstar', 'gensquashfs')):
        route(case, k)(lambda ctx, tool=tool: ident(ctx, tool, name))


_ident('SQUASHFS-VAL-COMPRESS-001', 'gzip')
_ident('SQUASHFS-VAL-COMPRESS-002', 'xz')
route('SQUASHFS-VAL-COMPRESS-013', 0)(lambda ctx: ident(ctx, 'mksquashfs', 'zstd'))
route('SQUASHFS-VAL-COMPRESS-014', 0)(lambda ctx: ident(ctx, 'mksquashfs', 'lzo'))


@route('SQUASHFS-VAL-COMPRESS-003', 0)
def lzma(ctx):
    img, files = pack(ctx, 'gensquashfs', '-c', 'lzma')
    ctx.check('compression id', 2, img.sb.compression)
    ctx.check('no options block', False, img.flag('COMP_OPT'))
    ctx.check('data starts at 96', 96, img.lookup('/big').start_block)
    ctx.expect('lzma-alone streams: the first data block starts with properties byte and dictionary size, not xz magic',
               img.raw(96, 6) != b'\xfd7zXZ\0', img.raw(96, 13).hex())
    w = words(img, '/big')
    ctx.expect('the data blocks are compressed', all(not x & 0x1000000 for x in w), w)
    readback(ctx, img, files)
    ctx.unchecked('the kernel refuses the mount')


not_checkable('SQUASHFS-VAL-COMPRESS-003', 1, 'special tool build', 'mksquashfs needs LZMA_XZ_SUPPORT=1')


@route('SQUASHFS-VAL-COMPRESS-002', 3)
def xz_min_block(ctx):
    with ctx.variant('block size 4096 with xz'):
        img, files = pack(ctx, 'mksquashfs', '-b', '4096', '-comp', 'xz')
        ctx.check('block_size, block_log, compression', (4096, 12, IDS['xz']), (img.sb.block_size, img.sb.block_log, img.sb.compression))
        ctx.check('no options block', False, img.flag('COMP_OPT'))
        readback(ctx, img, files)
    ctx.unchecked('the default block size: the other routes')


# ---- xz dictionaries

def xz(ctx, tool, dict_size, opts):
    img, files = pack(ctx, tool, *opts)
    ctx.check('compression id', 4, img.sb.compression)
    options(ctx, img, struct.pack('<II', dict_size, 0))
    readback(ctx, img, files)
    return img, files


def kernel_shape(size):
    n = (size & -size).bit_length() - 1
    return size > 0 and size in (1 << n, (1 << n) + (1 << n + 1))


def edit_dict(ctx, value, size):
    img, _ = xz(ctx, 'mksquashfs', 65536, ('-comp', 'xz', '-Xdict-size', '50%'))
    ctx.check('base dictionary_size', 65536, img.comp_opts.dictionary_size)
    img = ctx.edit(img, 0, img.comp_opts, bytes.fromhex(value))
    ctx.check('dictionary_size read', size, img.comp_opts.dictionary_size)
    ctx.check('flags', 0, img.comp_opts.flags)
    ctx.check('header word at byte 96', '0880', img.raw(96, 2).hex())
    ctx.expect('the kernel shape test accepts it', kernel_shape(size), size)
    ctx.check('block size', BS, img.sb.block_size)
    ctx.unchecked('mount and reads with this dictionary')


route('SQUASHFS-VAL-COMPRESS-004', 2)(lambda ctx: edit_dict(ctx, '00000300', 196608))


@route('SQUASHFS-VAL-COMPRESS-004', 0)
def xz_three_mk(ctx):
    img, _ = xz(ctx, 'mksquashfs', 196608, ('-comp', 'xz', '-b', '262144', '-Xdict-size', '196608'))
    ctx.check('block size', 262144, img.sb.block_size)
    ctx.expect('the kernel shape test accepts it', kernel_shape(196608))


@route('SQUASHFS-VAL-COMPRESS-004', 1)
def xz_three_gs(ctx):
    img, _ = xz(ctx, 'gensquashfs', 196608, ('-b', '262144', '--compressor', 'xz', '--comp-extra', 'dictsize=196608'))
    ctx.check('block size', 262144, img.sb.block_size)


# ---- lz4 options

def lz4(ctx, tool, hc):
    ng = tool in ('gensquashfs', 'tar2sqfs')
    opts = ('--compressor', 'lz4') if ng else ('-comp', 'lz4')
    if hc:
        opts += ('--comp-extra', 'hc') if ng else ('-Xhc',)
    img, files = pack(ctx, tool, *opts)
    ctx.check('compression id', 5, img.sb.compression)
    options(ctx, img, lz4opt(1, hc))
    data_starts(ctx, img, 106)
    readback(ctx, img, files)


for _k, _tool in enumerate(('mksquashfs', 'sqfstar', 'gensquashfs', 'tar2sqfs')):
    route('SQUASHFS-VAL-COMPRESS-005', _k)(lambda ctx, tool=_tool: lz4(ctx, tool, 1))


# ---- gzip options

GZIP = struct.pack('<IHH', 6, 12, 2)


def gzip_all(ctx, tool, *opts):
    img, files = pack(ctx, tool, *opts)
    ctx.check('compression id', 1, img.sb.compression)
    ctx.check('the block bytes are 06000000 0c00 0200', '060000000c000200', GZIP.hex())
    options(ctx, img, GZIP)
    readback(ctx, img, files)


MK15 = ('-comp', 'gzip', '-Xcompression-level', '6', '-Xwindow-size', '12', '-Xstrategy', 'filtered')
route('SQUASHFS-VAL-COMPRESS-006', 0)(lambda ctx: gzip_all(ctx, 'mksquashfs', *MK15))
route('SQUASHFS-VAL-COMPRESS-006', 1)(lambda ctx: gzip_all(ctx, 'sqfstar', *MK15))

@route('SQUASHFS-VAL-COMPRESS-006', 2)
def gzip_gs(ctx):
    ctx.deviation('--comp-extra takes one comma list: level=6, window=12 and filtered are given in one word')
    gzip_all(ctx, 'gensquashfs', '--compressor', 'gzip', '--comp-extra', 'level=6,window=12,filtered')


# ---- zstd and lzo levels

def zstd(ctx, tool, level, *opts):
    img, files = pack(ctx, tool, *opts)
    ctx.check('compression id', 6, img.sb.compression)
    options(ctx, img, struct.pack('<i', level))
    data_starts(ctx, img, 102)
    readback(ctx, img, files)


@route('SQUASHFS-VAL-COMPRESS-007', 0)
def zstd_mk(ctx):
    for level in (19, -1, 1, 22):
        with ctx.variant(str(level)):
            zstd(ctx, 'mksquashfs', level, '-comp', 'zstd', '-Xcompression-level', str(level))


route('SQUASHFS-VAL-COMPRESS-007', 1)(lambda ctx: zstd(ctx, 'gensquashfs', 19, '-c', 'zstd', '-X', 'level=19'))


@route('SQUASHFS-VAL-COMPRESS-008', 0)
def lzo_level(ctx):
    for level in (9, 1, 7):
        with ctx.variant(str(level)):
            img, files = pack(ctx, 'mksquashfs', '-comp', 'lzo', '-Xcompression-level', str(level))
            options(ctx, img, struct.pack('<II', 4, level))
            data_starts(ctx, img, 106)
            readback(ctx, img, files)


# ---- data blocks

def one(ctx, tool, data, *opts, name='f'):
    ctx.file('src/' + name, data)
    img, _ = pack(ctx, tool, *opts, files={'/' + name: data})
    ino = img.lookup('/' + name)
    readback(ctx, img, {'/' + name: data})
    return img, ino


# ---- stored blocks among compressed ones


@route('SQUASHFS-VAL-COMPRESS-009', 0)
def expanded_tail(ctx):
    data = ctx.random(132072)
    img, ino = one(ctx, 'gensquashfs', data, '--compressor', 'lz4', '--no-tail-packing')
    ctx.check('inode basic: file_size, fragment', (2, 132072, 0xFFFFFFFF), (ino.inode_type, ino.file_size, ino.fragment))
    ctx.check('block words', ['0x1020000', '0x3ed'], [hex(w) for w in ino.block_list])
    ctx.expect('the last block is stored larger than its 1000 bytes', ino.block_list[-1] > 1000, ino.block_list)
    ctx.unchecked('kernel readahead of the last block')
