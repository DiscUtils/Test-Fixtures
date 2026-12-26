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


def no_options(ctx, img):
    ctx.check('superblock flag bit 10 (COMP_OPT)', False, img.flag('COMP_OPT'))
    ctx.check('data starts at byte 96', 96, min(i.start_block for i in img.inodes if i.type == 'reg' and i.block_list))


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


for _case, _name in (('SQUASHFS-COMP-001', 'gzip'), ('SQUASHFS-COMP-002', 'lzo'), ('SQUASHFS-COMP-003', 'xz'),
                     ('SQUASHFS-COMP-004', 'lz4'), ('SQUASHFS-COMP-005', 'zstd')):
    _ident(_case, _name)


@route('SQUASHFS-COMP-006', 0)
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


not_checkable('SQUASHFS-COMP-006', 1, 'special tool build', 'mksquashfs needs LZMA_XZ_SUPPORT=1')


# ---- no options block

def at_defaults(ctx, tool, comp, *extra):
    opts = (('-c', comp) if tool == 'gensquashfs' else ('-comp', comp)) + extra
    img, files = pack(ctx, tool, *opts)
    ctx.check('compression id', IDS[comp], img.sb.compression)
    no_options(ctx, img)
    ctx.check('byte 96 starts the first data block (decodes)', files['/big'][:BS], img.block_data(img.blocks(img.lookup('/big'))[0])
              if img.lookup('/big').start_block == 96 else img.content(img.lookup(min(
                  (p for p in files), key=lambda p: img.lookup(p).start_block if img.lookup(p).block_list else 1 << 62)))[:BS])
    readback(ctx, img, files)


@route('SQUASHFS-COMP-007', 0)
def defaults_mksquashfs(ctx):
    for comp in ('gzip', 'xz', 'lzo', 'zstd'):
        with ctx.variant(comp):
            at_defaults(ctx, 'mksquashfs', comp)


@route('SQUASHFS-COMP-007', 1)
def explicit_defaults(ctx):
    extra = {'gzip': ('-Xcompression-level', '9', '-Xwindow-size', '15'), 'xz': (), 'lzo': (),
             'zstd': ('-Xcompression-level', '15')}
    for comp, x in extra.items():
        with ctx.variant(comp):
            at_defaults(ctx, 'mksquashfs', comp, *x)


@route('SQUASHFS-COMP-007', 2)
def defaults_gensquashfs(ctx):
    for comp in ('gzip', 'xz', 'lzo', 'zstd'):
        with ctx.variant(comp):
            at_defaults(ctx, 'gensquashfs', comp)
    with ctx.variant('gzip -X level=9,window=15'):
        at_defaults(ctx, 'gensquashfs', 'gzip', '-X', 'level=9,window=15')


# ---- an options block

@route('SQUASHFS-COMP-008', 0)
def block_mksquashfs(ctx):
    cases = {'lz4': ((), lz4opt()), 'xz': (('-Xdict-size', '65536'), struct.pack('<II', 65536, 0)),
             'gzip': (('-Xcompression-level', '1'), struct.pack('<IHH', 1, 15, 0)),
             'zstd': (('-Xcompression-level', '10'), struct.pack('<I', 10)),
             'lzo': (('-Xalgorithm', 'lzo1x_1'), struct.pack('<II', 0, 0))}
    for comp, (x, payload) in cases.items():
        with ctx.variant(comp):
            img, files = pack(ctx, 'mksquashfs', '-comp', comp, *x)
            options(ctx, img, payload)
            data_starts(ctx, img, 96 + 2 + len(payload))
            readback(ctx, img, files)


@route('SQUASHFS-COMP-008', 1)
def block_xz(ctx):
    img, files = pack(ctx, 'mksquashfs', '-comp', 'xz', '-Xdict-size', '65536')
    options(ctx, img, struct.pack('<II', 0x10000, 0))
    data_starts(ctx, img, 106)
    readback(ctx, img, files)


def block_ng(ctx, tool, flag):
    img, files = pack(ctx, tool, flag, 'lz4')
    options(ctx, img, lz4opt())
    data_starts(ctx, img, 106)
    readback(ctx, img, files)


route('SQUASHFS-COMP-008', 2)(lambda ctx: block_ng(ctx, 'gensquashfs', '-c'))
route('SQUASHFS-COMP-008', 3)(lambda ctx: block_ng(ctx, 'tar2sqfs', '--compressor'))


# ---- options blocks the kernel ignores

def ignored(ctx, payload, tool, *opts):
    img, files = pack(ctx, tool, *opts)
    options(ctx, img, payload)
    data_starts(ctx, img, 98 + len(payload))
    readback(ctx, img, files)


route('SQUASHFS-COMP-009', 0)(lambda ctx: ignored(ctx, struct.pack('<IHH', 1, 15, 0), 'mksquashfs', '-comp', 'gzip',
                                                  '-Xcompression-level', '1'))
route('SQUASHFS-COMP-009', 1)(lambda ctx: ignored(ctx, struct.pack('<I', 10), 'mksquashfs', '-comp', 'zstd',
                                                  '-Xcompression-level', '10'))


@route('SQUASHFS-COMP-009', 2)
def ignored_lzo(ctx):
    img, files = pack(ctx, 'mksquashfs', '-comp', 'lzo', '-Xalgorithm', 'lzo1x_1')
    ctx.check('header word at byte 96', '0880', img.raw(96, 2).hex())
    ctx.check('options flag', True, img.flag('COMP_OPT'))
    ctx.check('second word of the lzo block (level)', 0, struct.unpack('<I', img.raw(102, 4))[0])
    ctx.note(f'algorithm index stored: {struct.unpack("<I", img.raw(98, 4))[0]}')
    readback(ctx, img, files)


route('SQUASHFS-COMP-009', 3)(lambda ctx: ignored(ctx, struct.pack('<IHH', 1, 15, 0), 'gensquashfs', '-c', 'gzip',
                                                  '-X', 'level=1'))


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


@route('SQUASHFS-COMP-010', 0)
def xz_extreme(ctx):
    img, _ = xz(ctx, 'gensquashfs', BS, ('--compressor', 'xz', '--comp-extra', 'extreme'))
    ctx.check('block size', BS, img.sb.block_size)


def edit_dict(ctx, value, size):
    img = ctx.base('SQUASHFS-COMP-012', 0)
    ctx.check('base dictionary_size', 65536, img.comp_opts.dictionary_size)
    img = ctx.edit(img, 0, img.comp_opts, bytes.fromhex(value))
    ctx.check('dictionary_size read', size, img.comp_opts.dictionary_size)
    ctx.check('flags', 0, img.comp_opts.flags)
    ctx.check('header word at byte 96', '0880', img.raw(96, 2).hex())
    ctx.expect('the kernel shape test accepts it', kernel_shape(size), size)
    ctx.check('block size', BS, img.sb.block_size)
    ctx.unchecked('mount and reads with this dictionary')


route('SQUASHFS-COMP-010', 1)(lambda ctx: edit_dict(ctx, '00000200', BS))
route('SQUASHFS-COMP-011', 2)(lambda ctx: edit_dict(ctx, '00000300', 196608))


@route('SQUASHFS-COMP-011', 0)
def xz_three_mk(ctx):
    img, _ = xz(ctx, 'mksquashfs', 196608, ('-comp', 'xz', '-b', '262144', '-Xdict-size', '196608'))
    ctx.check('block size', 262144, img.sb.block_size)
    ctx.expect('the kernel shape test accepts it', kernel_shape(196608))


@route('SQUASHFS-COMP-011', 1)
def xz_three_gs(ctx):
    img, _ = xz(ctx, 'gensquashfs', 196608, ('-b', '262144', '--compressor', 'xz', '--comp-extra', 'dictsize=196608'))
    ctx.check('block size', 262144, img.sb.block_size)


route('SQUASHFS-COMP-012', 0)(lambda ctx: xz(ctx, 'mksquashfs', 65536, ('-comp', 'xz', '-Xdict-size', '50%')))
route('SQUASHFS-COMP-012', 1)(lambda ctx: xz(ctx, 'gensquashfs', 65536, ('--compressor', 'xz', '--comp-extra',
                                                                          'dictsize=65536')))


@route('SQUASHFS-COMP-016', 0)
def xz_long(ctx):
    img, files = xz(ctx, 'mksquashfs', 65536, ('-comp', 'xz', '-Xdict-size', '65536'))
    tail = img.raw(106, 8)
    data_starts(ctx, img, 106)
    img = ctx.edit(img, 0, img.at(96), bytes.fromhex('1080'))
    ctx.check('header bytes at 96..97', '1080', img.raw(96, 2).hex())
    ctx.check('dictionary_size (bytes 98..101)', 65536, struct.unpack('<I', img.raw(98, 4))[0])
    ctx.check('bytes 106..113 are unchanged, the start of the first data block', tail.hex(), img.raw(106, 8).hex())
    ctx.check('superblock flag bit 10', True, img.flag('COMP_OPT'))
    readback(ctx, img, files)


@route('SQUASHFS-COMP-024', 0)
def xz_refused(ctx):
    img, files = pack(ctx, 'gensquashfs', '--compressor', 'xz', '--comp-extra', 'dictsize=114688')
    ctx.check('block size', BS, img.sb.block_size)
    ctx.check('header word at byte 96', '0880', img.raw(96, 2).hex())
    ctx.check('image bytes 98..101', '00c00100', img.raw(98, 4).hex())
    ctx.check('image bytes 102..105', '00000000', img.raw(102, 4).hex())
    ctx.expect('the kernel shape test refuses it', not kernel_shape(114688))
    ctx.unchecked('mount fails with -EIO')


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
    route('SQUASHFS-COMP-013', _k)(lambda ctx, tool=_tool: lz4(ctx, tool, 0))
    route('SQUASHFS-COMP-014', _k)(lambda ctx, tool=_tool: lz4(ctx, tool, 1))


# ---- gzip options

GZIP = struct.pack('<IHH', 6, 12, 2)


def gzip_all(ctx, tool, *opts):
    img, files = pack(ctx, tool, *opts)
    ctx.check('compression id', 1, img.sb.compression)
    ctx.check('the block bytes are 06000000 0c00 0200', '060000000c000200', GZIP.hex())
    options(ctx, img, GZIP)
    readback(ctx, img, files)


MK15 = ('-comp', 'gzip', '-Xcompression-level', '6', '-Xwindow-size', '12', '-Xstrategy', 'filtered')
route('SQUASHFS-COMP-015', 0)(lambda ctx: gzip_all(ctx, 'mksquashfs', *MK15))
route('SQUASHFS-COMP-015', 1)(lambda ctx: gzip_all(ctx, 'sqfstar', *MK15))

@route('SQUASHFS-COMP-015', 2)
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


@route('SQUASHFS-COMP-017', 0)
def zstd_mk(ctx):
    for level in (19, -1, 1, 22):
        with ctx.variant(str(level)):
            zstd(ctx, 'mksquashfs', level, '-comp', 'zstd', '-Xcompression-level', str(level))


route('SQUASHFS-COMP-017', 1)(lambda ctx: zstd(ctx, 'gensquashfs', 19, '-c', 'zstd', '-X', 'level=19'))


@route('SQUASHFS-COMP-018', 0)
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


def shrunk(ctx, img, ino):
    w = ino.block_list
    ctx.check('one block word', 1, len(w))
    ctx.expect('bit 24 clear and the size below the block size', not w[0] & 0x1000000 and 0 < w[0] < BS, w)


def full_shrunk(ctx, tool):
    img, ino = one(ctx, tool, ctx.text(BS))
    ctx.check('compression id (default)', 1 if tool == 'mksquashfs' else 4, img.sb.compression)
    shrunk(ctx, img, ino)


route('SQUASHFS-COMP-019', 0)(lambda ctx: full_shrunk(ctx, 'mksquashfs'))


@route('SQUASHFS-COMP-019', 1)
def full_shrunk_gs(ctx):
    img, ino = one(ctx, 'gensquashfs', ctx.text(BS))
    shrunk(ctx, img, ino)


@route('SQUASHFS-COMP-019', 2)
def two_shrunk(ctx):
    img, ino = one(ctx, 'mksquashfs', ctx.text(262144), name='c')
    ctx.check('compression id', 1, img.sb.compression)
    ctx.check('inode: basic', 2, ino.inode_type)
    ctx.check('start_block, file_size, fragment', (96, 262144, 0xFFFFFFFF), (ino.start_block, ino.file_size, ino.fragment))
    ctx.expect('two words, bit 24 clear, below the block size',
               len(ino.block_list) == 2 and all(0 < w < BS for w in ino.block_list), ino.block_list)


def raw_random(ctx, tool, *opts):
    img, ino = one(ctx, tool, ctx.random(BS), *opts)
    ctx.check('block list', ['0x1020000'], [hex(w) for w in ino.block_list])
    ctx.check('fragment (no tail)', 0xFFFFFFFF, ino.fragment)
    ctx.check('the stored bytes are the file', True, img.raw(ino.start_block, BS) == ctx.random(BS))
    return img


route('SQUASHFS-COMP-020', 0)(lambda ctx: raw_random(ctx, 'mksquashfs'))
route('SQUASHFS-COMP-020', 2)(lambda ctx: raw_random(ctx, 'gensquashfs'))
route('SQUASHFS-COMP-021', 0)(lambda ctx: raw_random(ctx, 'mksquashfs'))


@route('SQUASHFS-COMP-020', 1)
def raw_forced(ctx):
    img, ino = one(ctx, 'mksquashfs', ctx.text(BS), '-noD')
    ctx.check('block list: length | 1<<24', ['0x1020000'], [hex(w) for w in ino.block_list])
    ctx.check('superblock flag bit 1 (UNCOMPRESSED_DATA)', True, img.flag('NOD'))


@route('SQUASHFS-COMP-022', 0)
def min_block(ctx):
    for comp in ('gzip', 'lzo', 'xz', 'lz4', 'zstd'):
        with ctx.variant(comp):
            img, files = pack(ctx, 'mksquashfs', '-b', '4096', '-comp', comp)
            ctx.check('block_size, block_log, compression', (4096, 12, IDS[comp]),
                      (img.sb.block_size, img.sb.block_log, img.sb.compression))
            ctx.check('(offset, size) of block_size, compression, block_log', [(12, 4), (20, 2), (22, 2)],
                      [img.sb.layout[n] for n in ('block_size', 'compression', 'block_log')])
            if comp == 'lz4':
                options(ctx, img, lz4opt())
            elif comp == 'xz':
                ctx.check('xz: no options block', False, img.flag('COMP_OPT'))
            readback(ctx, img, files)


@route('SQUASHFS-COMP-022', 1)
def min_block_gs(ctx):
    img, files = pack(ctx, 'gensquashfs', '-b', '4096', '-c', 'xz')
    ctx.check('block_size, block_log', (4096, 12), (img.sb.block_size, img.sb.block_log))
    options(ctx, img, struct.pack('<II', 8192, 0))
    readback(ctx, img, files)


def lz4_raw_block(ctx, tool, flag):
    img, files = pack(ctx, tool, flag, 'lz4')
    ctx.check('compression id', 5, img.sb.compression)
    options(ctx, img, lz4opt())
    data_starts(ctx, img, 106)
    blocks = img.blocks(img.lookup('/big'))
    ctx.expect('compressed blocks without the LZ4 frame magic',
               all(b.compressed and img.raw(b.pos, 4) != b'\x04\x22\x4d\x18' for b in blocks[:2]),
               [(b.word, img.raw(b.pos, 4).hex()) for b in blocks])
    readback(ctx, img, files)


route('SQUASHFS-COMP-023', 0)(lambda ctx: lz4_raw_block(ctx, 'mksquashfs', '-comp'))
route('SQUASHFS-COMP-023', 1)(lambda ctx: lz4_raw_block(ctx, 'gensquashfs', '-c'))


# ---- option field edits

@route('SQUASHFS-COMP-025', 0)
def lz4_flags(ctx):
    for value in (2, 0xFFFFFFFF):
        with ctx.variant(str(value)):
            img, files = pack(ctx, 'mksquashfs', '-comp', 'lz4')
            options(ctx, img, lz4opt(1, 0))
            if value != 2:
                ctx.deviation('the second variant value replaces the edit value 2')
            img = ctx.edit(img, 0, img.comp_opts, value)
            ctx.check('version, flags', (1, value), (img.comp_opts.version, img.comp_opts.flags))
            ctx.check('flags at image bytes 102..105', value.to_bytes(4, 'little').hex(), img.raw(102, 4).hex())
            readback(ctx, img, files)


@route('SQUASHFS-COMP-026', 0)
def xz_flags(ctx):
    for value in (0x100, 0x200, 0xFFFFFFFF):
        with ctx.variant(hex(value)):
            img, files = xz(ctx, 'mksquashfs', 65536, ('-comp', 'xz', '-Xdict-size', '65536'))
            if value != 0x100:
                ctx.deviation('another variant value than the edit value 0x100')
            img = ctx.edit(img, 0, img.comp_opts, value)
            ctx.check('dictionary_size, flags', (65536, value), (img.comp_opts.dictionary_size, img.comp_opts.flags))
            ctx.check('flags at image bytes 102..105', value.to_bytes(4, 'little').hex(), img.raw(102, 4).hex())
            readback(ctx, img, files)


@route('SQUASHFS-COMP-027', 0)
def xz_big(ctx):
    data = ctx.text(262144)
    img, ino = one(ctx, 'mksquashfs', data, '-comp', 'xz', '-Xdict-size', '65536', name='text')
    ctx.check('two full blocks, no fragment', (2, 0xFFFFFFFF), (len(ino.block_list), ino.fragment))
    ctx.expect('both compressed', all(not w & 0x1000000 for w in ino.block_list), ino.block_list)
    img = ctx.edit(img, 0, img.comp_opts, 0x04000000)
    ctx.check('dictionary_size at image bytes 98..101', '00000004', img.raw(98, 4).hex())
    ctx.expect('the kernel shape test accepts it', kernel_shape(1 << 26))
    readback(ctx, img, {'/text': data})


# ---- options block with NOI

def noi(ctx, tool, flags):
    opts = ('-noI', '-comp', 'gzip', '-Xcompression-level', '1')
    if tool == 'mksquashfs':
        ctx.mkdir('src/d/e')
        ctx.symlink('src/d/l', 'target')
        ctx.run(tool, 'src', 'out.sqfs', '-noappend', *opts)
    else:
        ctx.tar('in.tar', [ctx.member('d', 'dir', mode=0o755), ctx.member('d/e', 'dir', mode=0o755),
                           ctx.member('d/l', 'symlink', link='target')])
        ctx.run(tool, '-force', *opts, 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    options(ctx, img, struct.pack('<IHH', 1, 15, 0))
    ctx.check('inode_table_start', 106, img.sb.inode_table_start)
    ctx.check('flags', hex(flags), hex(img.sb.flags))
    b = img.inode_table.blocks[0]
    ctx.check('first inode block at 106 with header 0x8000|len', (106, False), (b.pos, b.compressed))
    ctx.check('the tree', [b'e', b'l'], img.dir(img.lookup('/d')).names)
    ctx.unchecked('mount')


route('SQUASHFS-COMP-028', 0)(lambda ctx: noi(ctx, 'mksquashfs', 0x04C1))
route('SQUASHFS-COMP-028', 1)(lambda ctx: noi(ctx, 'sqfstar', 0x0461))


# ---- compression id changed under the options block

def all_raw(ctx, img):
    ctx.check('metadata blocks that are compressed', [], [b.pos for b in meta_blocks(img) if b.compressed])
    for name in ('fragments', 'ids', 'export'):
        t = getattr(img, name)
        if t:
            ctx.check(f'compressed {name} blocks', [], [b.pos for b in t.stream.blocks if b.compressed])
    ctx.check('compressed data and fragment words', [],
              [w for i in img.inodes if i.type == 'reg' for w in i.block_list if not w & 0x1000000]
              + [f.size for f in (img.fragments.entries if img.fragments else []) if not f.size & 0x1000000])


def swapped(ctx, k, new_id, payload, *opts):
    img, files = pack(ctx, 'mksquashfs', '-no-compression', *opts)
    options(ctx, img, payload)
    all_raw(ctx, img)
    img = ctx.edit(img, k, img.sb, new_id)
    ctx.check('compression id', new_id, img.sb.compression)
    ctx.check('options bytes untouched', payload.hex(), img.raw(98, len(payload)).hex())
    all_raw(ctx, img)
    readback(ctx, img, files)


@route('SQUASHFS-COMP-029', 0)
def id_xz(ctx):
    payload = struct.pack('<IHH', 1, 15, 0)
    swapped(ctx, 0, 4, payload, '-comp', 'gzip', '-Xcompression-level', '1')
    ctx.expect('le32 at offset 0 (= 1) passes the kernel shape test', kernel_shape(struct.unpack_from('<I', payload)[0]))


@route('SQUASHFS-COMP-029', 1)
def id_others(ctx):
    for new_id in (1, 3, 6):
        with ctx.variant(str(new_id)):
            if new_id != 1:
                ctx.deviation('the variant ids 3 and 6 replace the edit value 1')
            swapped(ctx, 0, new_id, struct.pack('<II', 65536, 0), '-comp', 'xz', '-Xdict-size', '50%')


# ---- stored blocks among compressed ones

def targets(ctx):
    alphabet = bytes(c for c in range(1, 256) if c != ord('/'))
    return [bytes(alphabet[b % len(alphabet)] for b in ctx.random(255, 100 + i)) for i in range(40)]


def mixed_tree(ctx, tail):
    files = {'/raw1': ctx.random(BS, 1), '/raw2': ctx.random(BS, 2), '/tail': ctx.random(tail, 3), '/text': ctx.text(262144)}
    for p, d in files.items():
        ctx.file('src' + p, d)
    links = targets(ctx)
    for i, t in enumerate(links):
        ctx.symlink(f'src/l{i:02d}', t)
    return files, links


def mixed(ctx, img, comp, files, links, fragment_word, id_header):
    ctx.check('compression id', IDS[comp], img.sb.compression)
    for p in ('/raw1', '/raw2'):
        ctx.check(f'{p}: words', ['0x1020000'], [hex(w) for w in words(img, p)])
    w = words(img, '/text')
    ctx.expect('/text: two compressed words', len(w) == 2 and all(0 < x < BS for x in w), w)
    ctx.check('fragment entry sizes', [hex(fragment_word)], [hex(f.size) for f in img.fragments.entries])
    ctx.expect('inode blocks are compressed (header bit 15 clear)', all(b.compressed for b in img.inode_table.blocks),
               [hex(b.hdr) for b in img.inode_table.blocks])
    ctx.expect('the symlinks span inode blocks', len(img.inode_table.blocks) > 1, len(img.inode_table.blocks))
    if id_header is None:
        b = img.ids.stream.blocks[0]
        ctx.expect('the 4-byte id block is stored compressed, larger than its input', b.compressed and b.stored > 4, hex(b.hdr))
    else:
        ctx.check('id table block header', hex(id_header), hex(img.ids.stream.blocks[0].hdr))
    ctx.check('symlink targets that differ', [], [i for i, t in enumerate(links) if img.lookup(f'/l{i:02d}').symlink != t])
    readback(ctx, img, files)


@route('SQUASHFS-COMP-030', 0)
def mixed_mk(ctx):
    for comp in ('gzip', 'xz', 'lzo', 'lz4', 'zstd'):
        with ctx.variant(comp):
            files, links = mixed_tree(ctx, 3000)
            ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-comp', comp, '-all-root')
            mixed(ctx, ctx.image(), comp, files, links, 0x01000BB8, 0x8004)


@route('SQUASHFS-COMP-030', 1)
def mixed_gs(ctx):
    for comp in ('gzip', 'xz', 'lzo', 'lz4', 'zstd'):
        with ctx.variant(comp):
            lz = comp == 'lz4'
            files, links = mixed_tree(ctx, 131000 if lz else 3000)
            extra = ()
            value = ctx.random(20000, 9)
            if lz:
                import base64
                ctx.file('map', b'# file: raw1\nuser.r=0s' + base64.b64encode(value) + b'\n')
                extra = ('-A', 'map')
            ctx.run('gensquashfs', '-D', 'src', '--compressor', comp, '--all-root', *extra, 'out.sqfs')
            img = ctx.image()
            mixed(ctx, img, comp, files, links, 0x0101FFB8 if lz else 0x01000BB8, None if lz else 0x8004)
            if lz:
                ctx.expect('a raw 8192-byte xattr block (header 0xA000)',
                           img.xattr_table is not None and 0xA000 in [b.hdr for b in img.xattr_table.blocks],
                           img.xattr_table and [hex(b.hdr) for b in img.xattr_table.blocks])
                got = {e.full: e.value for e in img.xattr_list(img.lookup('/raw1'))}
                ctx.check('the xattr reads back', True, got == {b'user.r': value})


@route('SQUASHFS-COMP-031', 0)
def expanded_tail(ctx):
    data = ctx.random(132072)
    img, ino = one(ctx, 'gensquashfs', data, '--compressor', 'lz4', '--no-tail-packing')
    ctx.check('inode basic: file_size, fragment', (2, 132072, 0xFFFFFFFF), (ino.inode_type, ino.file_size, ino.fragment))
    ctx.check('block words', ['0x1020000', '0x3ed'], [hex(w) for w in ino.block_list])
    ctx.expect('the last block is stored larger than its 1000 bytes', ino.block_list[-1] > 1000, ino.block_list)
    ctx.unchecked('kernel readahead of the last block')


def small_dictionary(ctx, tool):
    names = [f'f{i:03d}' for i in range(200)]
    opts = ('-b', '4096', '-comp', 'xz', '-Xbcj', 'x86', '-no-xattrs')
    if tool == 'mksquashfs':
        for n in names:
            ctx.file('src/' + n, b'')
        ctx.run(tool, 'src', 'out.sqfs', '-noappend', *opts)
    else:
        ctx.tar('in.tar', [ctx.member(n) for n in names])
        ctx.run(tool, *opts, 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    options(ctx, img, bytes.fromhex('0010000001000000'))
    ctx.check('inode_table_start', 106, img.sb.inode_table_start)
    blocks = img.inode_table.blocks
    ctx.check('inode blocks: compressed, bytes', [(True, 6432)], [(b.compressed, len(b.data)) for b in blocks])
    stream = img.raw(108, 40)
    ctx.check('xz magic of the inode block', 'fd377a585a00', stream[:6].hex())
    # block header at 12: size, flags, the two sizes (flag bits 6 and 7), then the filters: id, size of properties, properties
    ctx.check('flags: both sizes, one filter', 0xC0, stream[13])
    at = 14
    for _ in range(2):
        while stream[at] & 0x80:
            at += 1
        at += 1
    ctx.check('LZMA2 (0x21), 1 property byte, 2 = a dictionary of 8192', '210102', stream[at:at + 3].hex())
    ctx.unchecked('the refused mount')


@route('SQUASHFS-COMP-032', 0)
def small_dictionary_mk(ctx):
    small_dictionary(ctx, 'mksquashfs')


@route('SQUASHFS-COMP-032', 1)
def small_dictionary_star(ctx):
    small_dictionary(ctx, 'sqfstar')
