"""SQUASHFS-META: metadata blocks, their headers, the tables and the references into them."""
import struct

from buildcheck import route

NONE32, NONE64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
RAW = ('-noI', '-noD', '-noF', '-noX')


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


def tar_of(ctx, entries, rel='in.tar', data=b'', fmt='pax'):
    ctx.tar(rel, [ctx.member(n, 'file', data) for n in entries], fmt)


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


@route('SQUASHFS-META-001', 0)
def typical(ctx):
    want = texts(ctx)
    img = mks(ctx)
    ctx.check('inode table blocks', 1, len(img.inode_table.blocks))
    b = img.inode_table.blocks[0]
    ctx.check('the header is at inode_table_start', img.sb.inode_table_start, b.pos)
    ctx.check('inode block compressed (bit 15 clear)', True, b.compressed)
    ctx.check('header = compressed length', b.stored, b.hdr)
    ctx.expect('it shrinks', b.stored < len(b.data), (b.stored, len(b.data)))
    ctx.check('id count', 1, img.sb.no_ids)
    i = img.ids.stream.blocks[0]
    ctx.check('id block: payload bytes, raw', (4, 0x8004), (len(i.data), i.hdr))
    ctx.check('fragment entries', 1, img.sb.fragments)
    ctx.check('the fragment block is compressed', 0, img.fragments.entries[0].size & 0x1000000)
    f = img.fragments.stream.blocks[0]
    ctx.check('fragment table block: payload bytes, compressed', (16, True), (len(f.data), f.compressed))
    reads(ctx, img, want)
    ctx.unchecked('the mounted driver')


@route('SQUASHFS-META-002', 0)
def raw_noi(ctx):
    want = texts(ctx)
    img = mks(ctx, '-noI')
    all_raw(ctx, img, ['inode', 'directory'])
    for t in ('inode', 'directory'):
        ctx.expect(f'the final {t} block is below 8192', len(meta_blocks(img)[t][-1].data) < 8192)
    reads(ctx, img, want)


@route('SQUASHFS-META-002', 1)
def raw_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member('a', 'file', ctx.text(400)), ctx.member('b', 'file', ctx.text(900, 1))])
    ctx.run('sqfstar', '-no-compression', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    all_raw(ctx, img, ['inode', 'directory'])
    reads(ctx, img, {'/a': ctx.text(400), '/b': ctx.text(900, 1)})


@route('SQUASHFS-META-002', 2)
def raw_gensquashfs(ctx):
    want = texts(ctx)
    ctx.run('gensquashfs', '-c', 'gzip', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    ctx.check('one id', 1, img.sb.no_ids)
    ctx.check('id block header', 0x8004, img.ids.stream.blocks[0].hdr)
    ctx.check('flag NOI', False, img.flag('NOI'))
    reads(ctx, img, want)


@route('SQUASHFS-META-003', 0)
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


@route('SQUASHFS-META-004', 0)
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


@route('SQUASHFS-META-004', 1)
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


@route('SQUASHFS-META-005', 0)
def flag_noi(ctx):
    want = texts(ctx)
    img = mks(ctx, '-noI')
    ctx.check('flags', '0xc1', hex(img.sb.flags))
    all_raw(ctx, img, ['inode', 'directory', 'id', 'export'])
    reads(ctx, img, want)


@route('SQUASHFS-META-006', 0)
def mixed_sqfstar(ctx):
    pool = bytes(x for x in range(1, 256) if x != 0x2F)
    rnd = ctx.random(40 * 255 * 2, 'names')
    entries = [bytes(pool[rnd[i * 510 + 2 * j] % len(pool)] for j in range(255)) for i in range(40)]
    ctx.tar('in.tar', [ctx.member(n.decode('utf-8', 'surrogateescape')) for n in entries], 'gnu')
    ctx.run('sqfstar', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    ctx.check('the names', sorted(entries), img.dir(img.root).names)
    ctx.check('flag NOI', False, img.flag('NOI'))
    ctx.check('inode blocks compressed', [True], sorted({b.compressed for b in img.inode_table.blocks}))
    ctx.check('id block header (raw)', 0x8004, img.ids.stream.blocks[0].hdr)
    full = [b.compressed for b in img.dir_table.blocks if len(b.data) == 8192]
    ctx.expect("the directory table's full 8192-byte block is compressed", full and all(full), full)
    ctx.note('directory blocks (payload, compressed): %s' % [(len(b.data), b.compressed) for b in img.dir_table.blocks])


@route('SQUASHFS-META-006', 1)
def mixed_edit(ctx):
    want = texts(ctx)
    img = mks(ctx, '-noI')
    ctx.need('base flags', '0xc1', hex(img.sb.flags))
    img = ctx.edit(img, 0, img.at(0), 0xC0)
    ctx.check('flags', '0xc0', hex(img.sb.flags))
    all_raw(ctx, img, ['inode', 'directory'])
    reads(ctx, img, want)


@route('SQUASHFS-META-007', 0)
def flag_nod(ctx):
    data = ctx.text(300000)
    ctx.file('src/big', data)
    img = mks(ctx, '-noD')
    ctx.check('flag NOD', True, img.flag('NOD'))
    words = img.lookup('/big').block_list
    ctx.check('first word: a full raw block', hex(0x1000000 | 131072), hex(words[0]))
    ctx.check('every word = len | 1<<24', [hex(0x1000000 | min(131072, 300000 - i * 131072)) for i in range(len(words))],
              [hex(w) for w in words])
    reads(ctx, img, {'/big': data})


def nof(ctx, img, want):
    ctx.check('flag NOF', True, img.flag('NOF'))
    ctx.need('a fragment table', True, img.fragments is not None and bool(img.fragments.entries))
    ctx.check('every fragment block has bit 24', True, all(e.size & 0x1000000 for e in img.fragments.entries))
    all_raw(ctx, img, ['fragment'])
    reads(ctx, img, want)


@route('SQUASHFS-META-008', 0)
def nof_mksquashfs(ctx):
    want = texts(ctx)
    nof(ctx, mks(ctx, '-noF'), want)


@route('SQUASHFS-META-008', 1)
def nof_gensquashfs(ctx):
    want = texts(ctx)
    ctx.file('sortfile', ''.join(f'0 [dont_compress] {p[1:]}\n' for p in want))
    ctx.run('gensquashfs', '-D', 'src', '-S', 'sortfile', 'out.sqfs')
    img = ctx.image()
    ctx.check('fragment table payload bytes', 16, len(img.fragments.stream.blocks[0].data))
    nof(ctx, img, want)


@route('SQUASHFS-META-009', 0)
def straddle(ctx):
    ctx.symlink('src/a_link', 'x')
    entries = [f'f{i:03d}' for i in range(1, 261)]
    files(ctx, entries)
    img = mks(ctx)
    link, f = img.lookup('/a_link'), img.lookup('/f256')
    ctx.check('symlink inode: offset, size', (0, 25), (link.soff, link.nbytes))
    ctx.check('file inode size', 32, f.nbytes)
    ctx.check('f256 starts and ends', (8185, 8217), (f.soff, f.soff + f.nbytes))
    ctx.check('f256 reference (block, offset)', (0, 8185), f.ref)
    ctx.check('payload of block 0', 8192, len(img.inode_table.blocks[0].data))
    ctx.check('block 1 follows block 0', img.inode_table.blocks[0].end, img.inode_table.blocks[1].pos)
    listed(ctx, img, entries + ['a_link'])


def header_straddles(ctx, img, data):
    f = img.lookup('/f')
    ctx.check('the data block word', hex(0x1000000 | 3999), hex(f.block_list[0]) if f.block_list else None)
    ctx.check('inode_table_start', 4095, img.sb.inode_table_start)
    ctx.check('the header bytes are at 4095 and 4096', 4095, img.inode_table.blocks[0].pos)
    reads(ctx, img, {'/f': data})


@route('SQUASHFS-META-010', 0)
def header_mksquashfs(ctx):
    data = ctx.text(3999)
    ctx.file('src/f', data)
    header_straddles(ctx, mks(ctx, '-no-fragments', '-noD'), data)


@route('SQUASHFS-META-010', 1)
def header_gensquashfs(ctx):
    data = ctx.text(3999)
    ctx.file('src/f', data)
    ctx.file('sort', '0 [dont_compress,dont_fragment] f\n')
    ctx.run('gensquashfs', '--pack-dir', 'src', '--sort-file', 'sort', 'out.sqfs')
    header_straddles(ctx, ctx.image(), data)


def two_files(ctx):
    want = {'/t': ctx.text(131072), '/r': ctx.random(131072, 'r')}
    for p, d in want.items():
        ctx.file('src' + p, d)
    return want


@route('SQUASHFS-META-011', 0)
def bit24(ctx):
    want = two_files(ctx)
    img = mks(ctx)
    t, r = img.lookup('/t'), img.lookup('/r')
    ctx.check('one word each, no fragment', (1, 1, NONE32, NONE32),
              (len(t.block_list), len(r.block_list), t.fragment, r.fragment))
    ctx.expect('text: bit 24 clear, compressed size', 0 < t.block_list[0] < 131072, t.block_list)
    ctx.check('random: the word', hex(0x01020000), hex(r.block_list[0]))
    reads(ctx, img, want)


@route('SQUASHFS-META-011', 1)
def bit24_nod(ctx):
    want = two_files(ctx)
    img = mks(ctx, '-noD')
    ctx.check('all words', ['0x1020000'] * 2, [hex(img.lookup(p).block_list[0]) for p in want])
    reads(ctx, img, want)


def mib(ctx):
    a = ctx.random(1048576, 'a')
    ctx.file('src/A', a)
    ctx.sparse('src/B', 1048576)
    return {'/A': a, '/B': bytes(1048576)}


def mib_checks(ctx, img, want, sparse):
    a, b = img.lookup('/A'), img.lookup('/B')
    ctx.check('A: words, fragment', (['0x1100000'], NONE32), ([hex(w) for w in a.block_list], a.fragment))
    ctx.check('B: words, fragment', ([0], NONE32), (b.block_list, b.fragment))
    ctx.check('B: inode type, sparse', (9, sparse), (b.inode_type, getattr(b, 'sparse', None)))
    reads(ctx, img, want)


@route('SQUASHFS-META-012', 0)
def mib_mksquashfs(ctx):
    want = mib(ctx)
    img = mks(ctx, '-b', '1048576')
    mib_checks(ctx, img, want, 1048575)
    ctx.check('st_blocks by the kernel formula', 1, (1048576 - getattr(img.lookup('/B'), 'sparse', 0) + 511) >> 9)


@route('SQUASHFS-META-012', 1)
def mib_gensquashfs(ctx):
    want = mib(ctx)
    ctx.run('gensquashfs', '--pack-dir', 'src', '--block-size', '1048576', 'out.sqfs')
    img = ctx.image()
    mib_checks(ctx, img, want, 1048576)


def full_400(ctx, img, entries):
    b = img.inode_table.blocks[0]
    ctx.check('first inode block header', '0xa000', hex(b.hdr))
    ctx.check('the root inode: type, size', (8, 40), (img.root.inode_type, img.root.nbytes))
    ctx.check('inode stream bytes', 12840, img.inode_table.length)
    ctx.check('directory blocks', ['0x92d8'], [hex(x.hdr) for x in img.dir_table.blocks])
    d = listed(ctx, img, entries)
    ctx.check('directory headers', 2, len(d.headers))


@route('SQUASHFS-META-013', 0)
def full_mksquashfs(ctx):
    entries = names('f', 3, 400)
    files(ctx, entries)
    full_400(ctx, mks(ctx, '-noI'), entries)


@route('SQUASHFS-META-013', 1)
def full_sqfstar(ctx):
    entries = names('f', 3, 400)
    tar_of(ctx, entries)
    ctx.run('sqfstar', '-force', '-noI', 'out.sqfs', stdin='in.tar')
    full_400(ctx, ctx.image(), entries)


def ends_at_boundary(ctx, img, entries, root=(1, 32)):
    ctx.check('file inodes end at 8192', 8192, max(i.soff + i.nbytes for i in img.inodes if i.inode_type in (2, 9)))
    ctx.check('file inode sizes', {32}, {i.nbytes for i in img.inodes if i.inode_type in (2, 9)})
    r = img.root
    ctx.check('root inode: type, size, stream offset', (*root, 8192), (r.inode_type, r.nbytes, r.soff))
    ctx.check('root reference: in-block offset, block 1', (0, img.inode_table.blocks[1].start), (r.ref[1], r.ref[0]))
    listed(ctx, img, entries)


@route('SQUASHFS-META-014', 0)
def boundary_mksquashfs(ctx):
    entries = names('f', 3, 256)
    files(ctx, entries)
    img = mks(ctx, '-noI')
    ends_at_boundary(ctx, img, entries)
    ctx.check('block 0: header', '0xa000', hex(img.inode_table.blocks[0].hdr))
    ctx.check('root_inode', hex(8194 << 16), hex(img.sb.root_inode))


@route('SQUASHFS-META-014', 1)
def boundary_gensquashfs(ctx):
    entries = names('f', 3, 256)
    files(ctx, entries)
    ctx.run('gensquashfs', '--pack-dir', 'src', 'out.sqfs')
    img = ctx.image()
    # the route claims the same stream form only, not the root inode's size
    ends_at_boundary(ctx, img, entries, root=(8, 56))
    ctx.note(f'gensquashfs: the root inode is type 8, 56 bytes, {len(img.root.index)} index entries; not the 32-byte basic directory')
    ctx.check('block 0 is compressed', True, img.inode_table.blocks[0].compressed)


@route('SQUASHFS-META-015', 0)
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


def everything_raw(ctx, img, want):
    all_raw(ctx, img, ['inode', 'directory', 'id', 'fragment', 'export'])
    reads(ctx, img, want)


@route('SQUASHFS-META-016', 0)
def raw_all(ctx):
    want = texts(ctx)
    img = mks(ctx, '-noI', '-noF')
    everything_raw(ctx, img, want)
    ctx.check('flags', '0xc9', hex(img.sb.flags))
    ctx.check('data: the fragment blocks raw by -noF only', True, img.flag('NOF') and not img.flag('NOD'))


@route('SQUASHFS-META-016', 1)
def raw_all_nc(ctx):
    want = texts(ctx)
    ctx.deviation('the case requires -noI and -noF; this route gives -no-compression, which sets both')
    img = mks(ctx, '-no-compression')
    everything_raw(ctx, img, want)
    ctx.check('flags', '0x1cb', hex(img.sb.flags))


@route('SQUASHFS-META-016', 2)
def raw_all_sqfstar(ctx):
    want = texts(ctx)
    ctx.tar('in.tar', [ctx.member(p[1:], 'file', d) for p, d in want.items()])
    ctx.run('sqfstar', '-noI', '-noF', '-exports', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    everything_raw(ctx, img, want)
    ctx.check('flags', '0xe9', hex(img.sb.flags))


@route('SQUASHFS-META-017', 0)
def one_table_raw(ctx):
    pool = bytes(x for x in range(1, 256) if x != 0x2F)

    def noise(n, seed):
        return bytes(pool[x % len(pool)] for x in ctx.random(n, seed))

    with ctx.variant('inode raw, directory compressed'):
        entries = [b'a' * 200 + b'0']
        for i, n in enumerate(entries):
            ctx.symlink(b'src/' + n, bytes(x or 1 for x in ctx.random(4000, i)))
        ctx.choice('one symlink: a 201-byte repetitive name, a 4000-byte random target')
        img = mks(ctx)
        ctx.check('inode blocks compressed', [False], [b.compressed for b in img.inode_table.blocks])
        ctx.check('directory blocks compressed', [True], [b.compressed for b in img.dir_table.blocks])
        listed(ctx, img, entries)
    with ctx.variant('directory raw, inode compressed'):
        entries = [noise(255, f'n{i}') for i in range(4)]
        for n in entries:
            ctx.node(b'src/' + n, 'fifo')
        ctx.choice('four fifos with random 255-byte names')
        img = mks(ctx)
        ctx.check('inode blocks compressed', [True], [b.compressed for b in img.inode_table.blocks])
        ctx.check('directory blocks compressed', [False], [b.compressed for b in img.dir_table.blocks])
        listed(ctx, img, entries)


@route('SQUASHFS-META-018', 0)
def export_two(ctx):
    entries = names('f', 4, 1100)
    files(ctx, entries)
    img = mks(ctx)
    ctx.check('inodes', 1101, img.sb.inodes)
    ctx.check('export blocks: payload', [8192, 77 * 8], [len(b.data) for b in img.export.stream.blocks])
    ctx.check('index words', 2, len(img.export.words))
    ctx.check('lookup_table_start points at the index, after the blocks', img.export.stream.blocks[-1].end,
              img.sb.lookup_table_start)
    ctx.check('index words = block positions', [b.pos for b in img.export.stream.blocks], img.export.words)
    listed(ctx, img, entries)


def frag_513(ctx):
    want = {f'/f{i:03d}': ctx.random(3000, f'frag{i}') for i in range(513)}
    for p, d in want.items():
        ctx.file('src' + p, d)
    return want


@route('SQUASHFS-META-018', 1)
def frag_two(ctx):
    want = frag_513(ctx)
    img = mks(ctx, '-noF', '-b', '4096')
    ctx.check('fragment entries', 513, img.sb.fragments)
    ctx.check('fragment table blocks: payload', [512 * 16, 16], [len(b.data) for b in img.fragments.stream.blocks])
    ctx.check('index words', 2, len(img.fragments.words))
    reads(ctx, img, want)


@route('SQUASHFS-META-019', 0)
def gap(ctx):
    want = frag_513(ctx)
    base = mks(ctx, '-noF', '-b', '4096')
    sb = base.sb
    ctx.need('fragment index words', 2, len(base.fragments.words))
    ctx.check('inodes', 514, sb.inodes)
    ctx.check('export and id index words', (1, 1), (len(base.export.words), len(base.ids.words)))
    ctx.check('xattr table', NONE64, sb.xattr_id_table_start)
    fts, lts, its, used = sb.fragment_table_start, sb.lookup_table_start, sb.id_table_start, sb.bytes_used
    w0, w1 = base.fragments.words
    export0, id0 = base.export.words[0], base.ids.words[0]
    kept = sb.inode_table_start, sb.directory_table_start, w0
    ctx.note(f'old values: fragment words {w0},{w1} fts {fts} export {export0} lts {lts} id {id0} its {its} used {used}')
    img = ctx.insert(base, 0, w1, b'\0\0')
    img = ctx.edit(img, 1, img.at(fts + 2), w1 + 2)
    img = ctx.edit(img, 2, img.sb, fts + 2)
    img = ctx.edit(img, 3, img.at(lts + 2), export0 + 2)
    img = ctx.edit(img, 4, img.sb, lts + 2)
    img = ctx.edit(img, 5, img.at(its + 2), id0 + 2)
    img = ctx.edit(img, 6, img.sb, its + 2)
    img = ctx.edit(img, 7, img.sb, used + 2)
    pad(ctx, img)
    img = ctx.image()
    ctx.check('parser errors apart from the gap itself', [f'fragment table: {w1}'][:0], [e for e in img.errors])
    ctx.check('the gap lies between block 0 and block 1', (w1, w1 + 2),
              (img.fragments.stream.blocks[0].end, img.fragments.stream.blocks[1].pos))
    ctx.check('what did not move', kept, (img.sb.inode_table_start, img.sb.directory_table_start, img.fragments.words[0]))
    ctx.check('bytes_used is the end of the id index', img.sb.id_table_start + 8, img.sb.bytes_used)
    ctx.check('file size multiple of 4096', 0, img.size % 4096)
    ctx.check('fragment entries', 513, len(img.fragments.entries))
    reads(ctx, img, want)


def pad(ctx, img):
    """Back to the next multiple of 4096 after the last used byte."""
    used = img.sb.bytes_used
    with open(img.path, 'r+b') as f:
        f.seek(used)
        ctx.expect('only padding lies beyond bytes_used', not f.read().strip(b'\0'))
        f.truncate(used)
        f.truncate((used + 4095) // 4096 * 4096)


def many_2500(ctx, img, entries):
    ctx.expect('more inode blocks than the 8 cache entries', len(img.inode_table.blocks) > 8, len(img.inode_table.blocks))
    ctx.check('inode metadata blocks', 10, len(img.inode_table.blocks))
    listed(ctx, img, entries)
    ctx.unchecked('the mount session: eviction and reload')


@route('SQUASHFS-META-020', 0)
def cache_mksquashfs(ctx):
    entries = names('f', 4, 2500)
    files(ctx, entries)
    img = mks(ctx)
    ctx.check('root inode is extended and indexed', (8, True), (img.root.inode_type, bool(img.root.index)))
    many_2500(ctx, img, entries)


@route('SQUASHFS-META-020', 1)
def cache_gensquashfs(ctx):
    entries = names('f', 4, 2500)
    files(ctx, entries)
    ctx.run('gensquashfs', '--pack-dir', 'src', 'out.sqfs')
    many_2500(ctx, ctx.image(), entries)


@route('SQUASHFS-META-020', 2)
def cache_sqfstar(ctx):
    entries = names('f', 4, 2500)
    tar_of(ctx, entries)
    ctx.run('sqfstar', '-force', 'out.sqfs', stdin='in.tar')
    many_2500(ctx, ctx.image(), entries)


# ---- compressed metadata with each compressor

COMPS = ('xz', 'lzo', 'lz4', 'zstd')
ENTRIES = names('f', 3, 200)


def body(n):
    return (f'{n}\n'.encode() * 1000)[:3000]


def compressed_tables(ctx, img, comp):
    ctx.check('compression id', {'xz': 4, 'lzo': 3, 'lz4': 5, 'zstd': 6}[comp], img.sb.compression)
    ctx.check('200 fragment entries', 200, img.sb.fragments)
    ctx.expect('about 400 distinct ids', img.sb.no_ids in (400, 401), img.sb.no_ids)
    mb = meta_blocks(img)
    for t in ('inode', 'directory', 'id', 'fragment'):
        ctx.check(f'{t} blocks with bit 15 set', [], [hex(b.hdr) for b in mb[t] if not b.compressed])
    if comp == 'lz4':
        ctx.check('lz4: flag 0x400', True, img.flag('COMP_OPT'))
    listed(ctx, img, ENTRIES)
    reads(ctx, img, {'/' + n: body(n) for n in ENTRIES})
    bad = [n for i, n in enumerate(ENTRIES) for x in [img.lookup('/' + n)]
           if (img.ids.entries[x.uid].id, img.ids.entries[x.guid].id) != (1000 + i, (i + 1) * 16777216)]
    ctx.check('files with other owners', [], bad[:5])


@route('SQUASHFS-META-021', 0)
def comp_mksquashfs(ctx):
    for c in COMPS:
        with ctx.variant(c):
            ctx.mkdir('src')
            ctx.file('defs.txt', ''.join(f'{n} f 644 {1000 + i} {(i + 1) * 16777216} yes {n} | head -c 3000\n'
                                         for i, n in enumerate(ENTRIES)))
            compressed_tables(ctx, mks(ctx, '-comp', c, '-b', '4096', '-pf', 'defs.txt'), c)


@route('SQUASHFS-META-021', 1)
def comp_sqfstar(ctx):
    for c in COMPS:
        with ctx.variant(c):
            ctx.tar('tree.tar', [ctx.member(n, 'file', body(n), uid=1000 + i, gid=(i + 1) * 16777216)
                                 for i, n in enumerate(ENTRIES)])
            ctx.run('sqfstar', '-comp', c, '-b', '4096', 'out.sqfs', stdin='tree.tar')
            img = ctx.image()
            compressed_tables(ctx, img, c)
            ctx.check('no export table, ALWAYS_FRAGMENTS', (NONE64, True),
                      (img.sb.lookup_table_start, img.flag('ALWAYS_FRAG')))


@route('SQUASHFS-META-021', 2)
def comp_gensquashfs(ctx):
    for c in COMPS:
        with ctx.variant(c):
            for n in ENTRIES:
                ctx.file('src/' + n, body(n))
            ctx.file('list.txt', ''.join(f'file {n} 0644 {1000 + i} {(i + 1) * 16777216}\n' for i, n in enumerate(ENTRIES)))
            ctx.run('gensquashfs', '-F', 'list.txt', '-D', 'src', '-b', '4096', '-c', c, 'out.sqfs')
            compressed_tables(ctx, ctx.image(), c)


# ---- compression options blocks

def options_block(ctx, img, hdr, payload, want):
    ctx.check('flag 0x400', True, img.flag('COMP_OPT'))
    ctx.need('an options block', True, img.comp_opts is not None)
    b = img.comp_opts.block
    ctx.check('at byte 96', 96, b.pos)
    ctx.check('header', hex(hdr), hex(b.hdr))
    ctx.check('payload', payload, b.data.hex())
    end = 98 + len(payload) // 2
    ctx.check('data starts after it', end, min(img.lookup(p).start_block for p in want))
    reads(ctx, img, want)


def one_data_file(ctx):
    data = ctx.text(300000)
    ctx.file('src/big', data)
    return {'/big': data}


def opts_route(ctx, hdr, payload, *opts):
    want = one_data_file(ctx)
    options_block(ctx, mks(ctx, *opts), hdr, payload, want)


@route('SQUASHFS-META-022', 0)
def opts_xz(ctx):
    opts_route(ctx, 0x8008, '0000010000000000', '-comp', 'xz', '-Xdict-size', '65536')


@route('SQUASHFS-META-022', 1)
def opts_gzip(ctx):
    opts_route(ctx, 0x8008, '010000000f000000', '-comp', 'gzip', '-Xcompression-level', '1')


@route('SQUASHFS-META-022', 2)
def opts_zstd(ctx):
    opts_route(ctx, 0x8004, '13000000', '-comp', 'zstd', '-Xcompression-level', '19')


@route('SQUASHFS-META-022', 3)
def opts_lz4(ctx):
    opts_route(ctx, 0x8008, '0100000000000000', '-comp', 'lz4')


@route('SQUASHFS-META-022', 4)
def opts_lzo(ctx):
    opts_route(ctx, 0x8008, '0000000000000000', '-comp', 'lzo', '-Xalgorithm', 'lzo1x_1')
    with ctx.variant('lzo1x_999 level 9 (the aside of the how)'):
        opts_route(ctx, 0x8008, '0400000009000000', '-comp', 'lzo', '-Xalgorithm', 'lzo1x_999', '-Xcompression-level', '9')


@route('SQUASHFS-META-022', 5)
def opts_gensquashfs(ctx):
    want = one_data_file(ctx)
    ctx.run('gensquashfs', '-D', 'src', '-c', 'xz', '-X', 'dictsize=65536', 'out.sqfs')
    options_block(ctx, ctx.image(), 0x8008, '0000010000000000', want)


# ---- absent tables

def empties(ctx):
    for p in ('src/a', 'src/d/b', 'src/d/c'):
        ctx.file(p)


@route('SQUASHFS-META-023', 0)
def absent_gensquashfs(ctx):
    empties(ctx)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    sb = img.sb
    ctx.check('xattr, lookup, fragment starts', [NONE64] * 3,
              [sb.xattr_id_table_start, sb.lookup_table_start, sb.fragment_table_start])
    ctx.check('fragments', 0, sb.fragments)
    ctx.check('the id table is written', True, bool(img.ids.entries))
    listed(ctx, img, ['a', 'd'])


@route('SQUASHFS-META-023', 1)
def absent_mksquashfs(ctx):
    empties(ctx)
    img = mks(ctx, '-no-exports')
    sb = img.sb
    ctx.check('xattr and lookup starts', [NONE64] * 2, [sb.xattr_id_table_start, sb.lookup_table_start])
    ctx.expect('fragment_table_start is a position, not -1', sb.fragment_table_start <= sb.bytes_used, sb.fragment_table_start)
    ctx.check('fragments', 0, sb.fragments)
    listed(ctx, img, ['a', 'd'])


@route('SQUASHFS-META-023', 2)
def absent_sqfstar(ctx):
    ctx.tar('tree.tar', [ctx.member('a'), ctx.member('d', 'dir', mode=0o755), ctx.member('d/b')])
    ctx.run('sqfstar', '-force', 'out.sqfs', stdin='tree.tar')
    img = ctx.image()
    ctx.check('lookup and xattr starts', [NONE64] * 2, [img.sb.lookup_table_start, img.sb.xattr_id_table_start])
    listed(ctx, img, ['a', 'd'])


# ---- every reference non-zero

@route('SQUASHFS-META-024', 0)
def bases(ctx):
    entries = [f'n{i:03d}' + 'x' * 96 for i in range(300)]
    values = [ctx.random(200, f'v{i}') for i in range(300)]
    ctx.mkdir('src')
    for n, v in zip(entries, values):
        ctx.file('src/' + n, xattrs={'user.v': v})
    img = mks(ctx, '-comp', 'gzip', '-Xcompression-level', '1', '-noI', '-noX', '-exports', '-xattrs')
    sb = img.sb
    ctx.check('flags', '0x5c1', hex(sb.flags))
    ctx.check('options block header', '0x8008', hex(img.comp_opts.block.hdr))
    ctx.check('inode_table_start', 106, sb.inode_table_start)
    files_ = [img.lookup('/' + n) for n in entries]
    ctx.check('file inodes: type, size', {(9, 56)}, {(f.inode_type, f.nbytes) for f in files_})
    ctx.check('file inode stream offsets', [56 * i for i in range(300)], [f.soff for f in files_])
    ctx.check('inode block starts', [0, 8194, 16388], [b.start for b in img.inode_table.blocks])
    root = img.root
    ctx.check('root: type, stream offset, reference', (8, 16800, (16388, 416)), (root.inode_type, root.soff, root.ref))
    ctx.check('root_inode', hex(16388 << 16 | 416), hex(sb.root_inode))
    d = listed(ctx, img, entries)
    ctx.check('headers', 6, len(d.headers))
    ctx.check('run lengths', [75, 72, 3, 75, 68, 7], [len(h.entries) for h in d.headers])
    ctx.check('header start_block fields', [0, 0, 8194, 8194, 8194, 16388], [h.start_block for h in d.headers])
    ctx.check('listing bytes, file_size', (32472, 32475), (d.length, root.file_size))
    ctx.check('directory block starts', [0, 8194, 16388, 24582], [b.start for b in img.dir_table.blocks])
    ctx.check('index listing offsets', [8112, 16236, 24348], [x.index for x in root.index])
    ctx.check('index start_block', [0, 8194, 16388], [x.start_block for x in root.index])
    refs = [e.ref for e in img.export.entries]
    ctx.check('export entries', 301, len(refs))
    by_number = {f.inode_number: f.ref[0] << 16 | f.ref[1] for f in files_ + [root]}
    ctx.check('export entries = inode references', [by_number[i] for i in range(1, 302)], refs)
    ctx.check('first file with a non-zero block in its export entry', 147,
              next(i for i, f in enumerate(files_) if refs[f.inode_number - 1] >> 16))
    ctx.check('root export entry', hex(16388 << 16 | 416), hex(refs[root.inode_number - 1]))
    ctx.check('xattr id entries', 300, len(img.xattrs.entries))
    ctx.check('xattr id table: blocks, payload', [4800], [len(b.data) for b in img.xattrs.stream.blocks])
    lists = [img.xattr_list(f) for f in files_]
    ctx.check('each list: count, type, size, vsize', {(1, 0x100, 1, 8)},
              {(len(x), x[0].type, x[0].size, x[0].val.vsize) for x in lists})
    ctx.check('values', values, [x[0].value for x in lists])
    ctx.check('xattr stream bytes', 66300, img.xattr_table.length)
    ctx.check('xattr blocks, all raw', (9, True),
              (len(img.xattr_table.blocks), all(not b.compressed for b in img.xattr_table.blocks)))
    ctx.expect('later references are non-zero', img.xattrs.entries[-1].xattr >> 16 and lists[-1][0].val.ref >> 16)
    ctx.unchecked('readdir, getfattr and stat on a mount')


# ---- out-of-line values in a later stored block

@route('SQUASHFS-META-025', 0)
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

@route('SQUASHFS-META-026', 0)
def short_blocks(ctx):
    entries = names('f', 3, 256)
    files(ctx, entries)
    b = mks(ctx, '-noI', '-noD', '-no-exports')
    sb = b.sb
    d = b.dir(b.root)
    root = b.root
    ctx.need('inode blocks: headers', ['0xa000', '0x8020'], [hex(x.hdr) for x in b.inode_table.blocks])
    ctx.check('root_inode', hex(8194 << 16), hex(sb.root_inode))
    ctx.need('directory block header', ['0x8c0c'], [hex(x.hdr) for x in b.dir_table.blocks])
    ctx.check('one header of 256 entries', [256], [len(h.entries) for h in d.headers])
    ctx.check('directory_table_start', 8324, sb.directory_table_start)
    ctx.check('the other table starts: lookup, xattr', [NONE64] * 2, [sb.lookup_table_start, sb.xattr_id_table_start])
    ctx.check('fragments', 0, sb.fragments)
    fts = sb.fragment_table_start
    ctx.check('fragment_table_start is the end of the directory table', b.dir_table.blocks[0].pos + 2 + 3084, fts)
    ctx.check('the deltas are consecutive', list(range(d.entries[0].inode_number, d.entries[0].inode_number + 256)),
              [e.inode_number for e in d.entries])
    dts, its, used, idp = sb.directory_table_start, sb.id_table_start, sb.bytes_used, b.ids.words[0]
    head, later = d.headers[0], d.entries[128:]
    dir_at = b.dir_table.blocks[0].pos + 2 + 12 + 12 * 128          # header 2 goes here
    ino_at = b.inode_table.blocks[0].pos + 2 + 4096
    ctx.edit(b, 0, b.at(96), 0x9000)
    ctx.edit(b, 2, root, 3099)
    ctx.edit(b, 3, head, 127)
    for j, e in enumerate(later):
        ctx.edit(b, 5, e, j * 32)
        ctx.edit(b, 6, e, e.inode_number - 128)
    ctx.edit(b, 7, b.at(dts), 0x8C18)
    ctx.edit(b, 8, b.sb, 8196 << 16)
    ctx.edit(b, 9, b.sb, used + 14)
    ctx.edit(b, 10, b.sb, its + 14)
    ctx.edit(b, 11, b.sb, dts + 2)
    ctx.edit(b, 12, b.sb, fts + 14)
    ctx.edit(b, 13, b.at(its), idp + 14)
    ctx.insert(b, 4, dir_at, struct.pack('<III', 127, 4098, head.inode_number + 128))
    img = ctx.insert(b, 1, ino_at, b'\x00\x90')
    pad(ctx, img)
    img = ctx.image()
    ctx.check('parser errors', [], img.errors)
    ctx.check('inode blocks: payload, start', [(4096, 0), (4096, 4098), (32, 8196)],
              [(len(x.data), x.start) for x in img.inode_table.blocks])
    d = listed(ctx, img, entries)
    ctx.check('headers: entries', [128, 128], [len(h.entries) for h in d.headers])
    ctx.check('root reference', (8196, 0), img.root.ref)
    ctx.check('f127 and f128 references', [(0, 127 * 32), (4098, 0)], [img.lookup(f'/f{i}').ref for i in (127, 128)])
    ctx.check('entry numbers = inode numbers', [], [e.name for e in d.entries if img.entry_inode(e).inode_number != e.number])
    ctx.unchecked('stat and ls on a mount')


@route('SQUASHFS-META-027', 0)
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


@route('SQUASHFS-META-028', 0)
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
