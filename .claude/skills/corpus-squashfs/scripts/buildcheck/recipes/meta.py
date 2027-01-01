"""SQUASHFS-META: metadata blocks, their headers, the tables and the references into them."""

from buildcheck import route

NONE32, NONE64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF


def mks(ctx, *opts, src='src', out='out.sqfs'):
    ctx.run('mksquashfs', src, out, '-noappend', *opts)
    return ctx.image(out)


def names(prefix, width, n):
    return [f'{prefix}{i:0{width}d}' for i in range(n)]


def files(ctx, entries, data=b'', where='src'):
    ctx.mkdir(where)
    for n in entries:
        ctx.file(f'{where}/{n}', data)


def texts(ctx, sizes=(300, 700, 1500, 2500)):
    """A small tree of a few text files; returns {path: bytes}."""
    want = {f'/t{i}.txt': ctx.text(n, i) for i, n in enumerate(sizes)}
    for p, d in want.items():
        ctx.file('src' + p, d)
    return want


def reads(ctx, img, want):
    bad = [p for p, d in want.items() if img.content(img.lookup(p)) != d]
    ctx.check('files that do not read back byte for byte', [], bad[:5])


def listed(ctx, img, entries, path='/'):
    d = img.dir(img.lookup(path))
    ctx.check(f'{path}: listing error', None, d.error)
    ctx.check(f'{path}: names listed', sorted(n.encode() if isinstance(n, str) else n for n in entries), d.names)
    return d


def meta_blocks(img):
    """{table: [metadata blocks]} of every table present (the options block apart)."""
    out = {'inode': img.inode_table.blocks, 'directory': img.dir_table.blocks, 'id': img.ids.stream.blocks}
    for name, t in (('fragment', img.fragments), ('export', img.export), ('xattr id', img.xattrs)):
        if t:
            out[name] = t.stream.blocks
    if img.xattr_table:
        out['xattr'] = img.xattr_table.blocks
    return out


def all_raw(ctx, img, tables):
    mb = meta_blocks(img)
    for t in tables:
        ctx.need(f'the {t} table is there', True, t in mb and bool(mb[t]))
        ctx.check(f'{t} blocks: header == 0x8000|len', [0x8000 | len(b.data) for b in mb[t]], [b.hdr for b in mb[t]])


@route('SQUASHFS-VAL-META-001', 0)
def raw_noi(ctx):
    want = texts(ctx)
    img = mks(ctx, '-noI')
    all_raw(ctx, img, ['inode', 'directory'])
    for t in ('inode', 'directory'):
        ctx.expect(f'the final {t} block is below 8192', len(meta_blocks(img)[t][-1].data) < 8192)
    reads(ctx, img, want)


@route('SQUASHFS-VAL-META-001', 1)
def raw_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member('a', 'file', ctx.text(400)), ctx.member('b', 'file', ctx.text(900, 1))])
    ctx.run('sqfstar', '-no-compression', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    all_raw(ctx, img, ['inode', 'directory'])
    reads(ctx, img, {'/a': ctx.text(400), '/b': ctx.text(900, 1)})


@route('SQUASHFS-VAL-META-001', 2)
def raw_gensquashfs(ctx):
    want = texts(ctx)
    ctx.run('gensquashfs', '-c', 'gzip', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    ctx.check('one id', 1, img.sb.no_ids)
    ctx.check('id block header', 0x8004, img.ids.stream.blocks[0].hdr)
    ctx.check('flag NOI', False, img.flag('NOI'))
    reads(ctx, img, want)


@route('SQUASHFS-VAL-META-002', 0)
def full_raw(ctx):
    entries = names('f', 3, 600)
    files(ctx, entries)
    img = mks(ctx, '-noI')
    b = img.inode_table.blocks
    ctx.check('header bytes of block 0', '00a0', img.raw(b[0].pos, 2).hex())
    ctx.check('inode blocks', 3, len(b))
    ctx.check('payload of blocks 0 and 1', [8192, 8192], [len(x.data) for x in b[:2]])
    ctx.expect('the third is partial', len(b) > 2 and len(b[2].data) < 8192)
    ctx.check('file inode size', {32}, {i.nbytes for i in img.inodes if i.inode_type == 2})
    listed(ctx, img, entries)


@route('SQUASHFS-VAL-META-003', 0)
def one_byte_inode_block(ctx):
    want = {f's{i:03d}': ('t' * 9 if i == 127 else 't' * 40) for i in range(128)}
    for n, t in want.items():
        ctx.symlink('src/' + n, t)
    img = mks(ctx, '-noI', '-no-xattrs')
    blocks = img.inode_table.blocks
    ctx.check('inode blocks (header, bytes)', [(0xA000, 8192), (0x8001, 1)], [(b.hdr, len(b.data)) for b in blocks])
    ctx.check('inode table bytes', 8197, img.sb.directory_table_start - img.sb.inode_table_start)
    ctx.check('root: basic, at stream offset', (1, 8161), (img.root.inode_type, img.root.soff))
    listed(ctx, img, want)
    ctx.unchecked('mount')


@route('SQUASHFS-VAL-META-003', 1)
def one_byte(ctx):
    want = texts(ctx)
    img = mks(ctx, '-comp', 'gzip', '-Xcompression-level', '1')
    ctx.need('options block header on the base', 0x8008, img.comp_opts.block.hdr)
    first = min(img.lookup(p).start_block for p in want if img.lookup(p).block_list) if any(
        img.lookup(p).block_list for p in want) else img.fragments.entries[0].start_block
    ctx.check('data starts at 96+2+8', 106, first)
    img = ctx.edit(img, 0, img.at(96), b'\x01\x80')
    b = img.comp_opts.block
    ctx.check('options block: header, stored, raw, at 96', (0x8001, 1, False, 96), (b.hdr, b.stored, b.compressed, b.pos))
    ctx.check('the data start is unchanged', 106, img.fragments.entries[0].start_block)
    reads(ctx, img, want)
    ctx.unchecked('the reader outcome (unobserved in the record)')


@route('SQUASHFS-VAL-META-004', 0)
def offset_8191(ctx):
    entries = names('f', 3, 255)
    files(ctx, entries + ['h'])
    ctx.symlink('src/g', 'abcdefg')
    img = mks(ctx, '-noI')
    g, h = img.lookup('/g'), img.lookup('/h')
    ctx.check('g: stream offset, size', (8160, 31), (g.soff, g.nbytes))
    ctx.check('h: stream offset, size', (8191, 32), (h.soff, h.nbytes))
    ctx.check('h reference', (0, 8191), h.ref)
    ctx.check('f000 reference', (0, 0), img.lookup('/f000').ref)
    ctx.check('bytes of h in block 1', 31, h.soff + h.nbytes - len(img.inode_table.blocks[0].data))
    ctx.expect('the root inode is last', img.root.soff == img.inodes[-1].soff)
    listed(ctx, img, entries + ['g', 'h'])


# ---- out-of-line values in a later stored block

@route('SQUASHFS-VAL-META-005', 0)
def ool_blocks(ctx):
    letters = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    v = [bytes(letters[x % len(letters)] for x in ctx.random(5000, f'V{i}')) for i in range(3)]
    want = {'f1': ('a', v[0]), 'f2': ('b', v[1]), 'f3': ('c', v[2]), 'f4': ('d', v[2])}
    for i, n in enumerate(want):
        ctx.file('src/' + n, ctx.text(100, i))
    ctx.file('defs.txt', b''.join(f'{n} x user.{k}='.encode() + val + b'\n' for n, (k, val) in want.items()))
    img = mks(ctx, '-noX', '-xattrs', '-pf', 'defs.txt')
    lists = {n: img.xattr_list(img.lookup('/' + n)) for n in want}
    ctx.check('the xattrs', {n: [(f'user.{k}'.encode(), val)] for n, (k, val) in want.items()},
              {n: [(e.full, e.value) for e in x] for n, x in lists.items()})
    e = {n: x[0] for n, x in lists.items()}
    ctx.check('type flags', [0x100] * 4, [e[n].type for n in want])
    ctx.check('entry bytes', [17] * 4, [e[n].nbytes + e[n].val.nbytes for n in want])
    ctx.check('value record bytes', [5004] * 4, [e[n].ool_val.nbytes for n in want])
    ctx.check('stream offsets of the value records', [0, 5021, 10042, 10042], [e[n].ool_val.soff for n in want])
    ctx.check('refs of f3 and f4', [hex(8194 << 16 | 1850)] * 2, [hex(e[n].val.ref) for n in ('f3', 'f4')])
    ctx.check('kv and id table blocks raw', True,
              all(not b.compressed for b in img.xattr_table.blocks + img.xattrs.stream.blocks))
    ctx.unchecked('getfattr and listxattr on a mount')


# ---- short non-final inode blocks


@route('SQUASHFS-VAL-META-006', 0)
def nod_compressed(ctx):
    x, y = (b'abcdefgh' * 40000)[:300000], (b'ijklmnop' * 30000)[:200000]
    ctx.file('src/x', x)
    ctx.file('src/y', y)
    img = mks(ctx, '-noD', '-action', 'compressed@name(x)')
    ctx.check('flags', '0xc2', hex(img.sb.flags))
    a, b = img.lookup('/x'), img.lookup('/y')
    ctx.check('x: decoded block lengths, fragment', ([131072, 131072, 37856], NONE32),
              ([k.length for k in img.blocks(a)], a.fragment))
    ctx.check('x: bit 24 set on', [], [hex(w) for w in a.block_list if w & 0x1000000])
    ctx.check('y: words, fragment', (['0x1020000', '0x1010d40'], NONE32), ([hex(w) for w in b.block_list], b.fragment))
    reads(ctx, img, {'/x': x, '/y': y})


@route('SQUASHFS-VAL-META-007', 0)
def grown_id_block(ctx):
    want = {'/f': ctx.text(3000, 1)}
    ctx.file('src/f', want['/f'])
    ctx.run('gensquashfs', '--pack-dir', 'src', '--compressor', 'lz4', '--all-root', 'out.sqfs')
    img = ctx.image()
    b = img.ids.stream.blocks[0]
    ctx.check('id block: header, stored, content', (5, 5, 4), (b.hdr, b.stored, len(b.data)))
    ctx.check('id block bytes', '05004000000000', img.raw(b.pos, 7).hex())
    ctx.check('no_ids', 1, img.sb.no_ids)
    reads(ctx, img, want)
    ctx.unchecked('mount')
