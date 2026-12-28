"""SQUASHFS-DIRIDX: the index of extended directory inodes."""
from buildcheck import not_checkable, route

RAW = ('-noI', '-noD', '-noF', '-noX')


def f(i):
    """The records' 30-byte names."""
    return f'f{i:029d}'


def fifos(ctx, n, where='src'):
    for i in range(n):
        ctx.node(f'{where}/{f(i)}', 'fifo')


def index(d):
    """The index entries of a listing's inode as (index, start_block, size, name)."""
    return [(x.index, x.start_block, x.size, x.name.decode()) for x in d.inode.index]


def lookups(ctx, img, d, names, absent=()):
    """Every name is found, as the kernel looks names up (sqfs.Image.kernel_lookup), and leads to its own inode number."""
    numbers = {e.name: e.number for e in d.entries}
    bad = [(n, r) for n in names for r in [img.kernel_lookup(d.inode, n)]
           if r[2:] != ('found', numbers.get(n.encode() if isinstance(n, str) else n))]
    ctx.check('names the modelled kernel lookup misses', [], bad[:5])
    for n in absent:
        ctx.check(f'modelled lookup of the absent {n}', 'absent', img.kernel_lookup(d.inode, n)[2])
    ctx.unchecked('ls and lookup on a mount (the lookup is modelled from namei.c)')


def listing(ctx, d, count):
    """Read whole, extended, `count` entries in strict name order."""
    ctx.need('the listing parses', None, d.error)
    ctx.need('inode_type is 8 (extended directory)', 8, d.inode.inode_type)
    ctx.check('entries', count, len(d.entries))
    ctx.check('the entries are sorted', sorted(d.names), d.names)
    ctx.check('i_count and the entries read', d.inode.i_count, len(d.inode.index))
    ctx.check('inode size is 40 + sum(12 + name length)', 40 + sum(12 + len(x.name) for x in d.inode.index), d.inode.nbytes)


def one_entry(ctx, img, d, sub=None):
    """A listing of 257 fifos."""
    listing(ctx, d, 257)
    ctx.check('header positions', [0, 8182], [h.lpos for h in d.headers])
    ctx.check('entries of header 0', 215, len(d.headers[0].entries))
    ctx.check('i_count', 1, d.inode.i_count)
    ctx.check('index entries', [(8182, 0, 29, f(215))], index(d))
    ctx.check('listing bytes', 9790, d.length)
    ctx.check('inode size', 82, d.inode.nbytes)


def edited_base(ctx, where=''):
    """The fresh image of the field edits: 257 fifos in the root or in /d, everything uncompressed. Returns image and listing."""
    fifos(ctx, 257, 'src' + where)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *RAW)
    img = ctx.image()
    d = img.dir(img.lookup(where or '/'))
    one_entry(ctx, img, d)
    ctx.check('fifo inodes at stream 0..5139', [20 * i for i in range(257)], [i.soff for i in img.inodes if i.type == 'fifo'])
    ctx.check('stream offset of the directory inode', 5140, d.inode.soff)
    ctx.check('stream offset of index entry 0', 5180, d.inode.index[0].soff)
    root = 5222 if where else 5140
    ctx.check('superblock root_inode (block, offset)', (0, root), (img.sb.root_inode >> 16, img.sb.root_inode & 0xFFFF))
    if where:
        ctx.check('the root inode is a basic directory', 1, img.root.inode_type)
        ctx.check('what the root holds', [b'd'], img.dir(img.root).names)
    return img, d


def still_listed(ctx, img, where=''):
    """After an edit: the listing is untouched."""
    d = img.dir(img.lookup(where or '/'))
    ctx.check('after the edit: entries listed', 257, len(d.entries))
    ctx.check('after the edit: header positions', [0, 8182], [h.lpos for h in d.headers])
    return d


def three_entries(ctx, img, start_blocks=None):
    """The 768-fifo listing as mksquashfs writes it."""
    d = img.dir(img.root)
    listing(ctx, d, 768)
    ctx.check('header positions', [0, 8182, 15604, 16338, 24520], [h.lpos for h in d.headers])
    ctx.check('first entry of the header at 15604', 410, [f(i).encode() for i in range(768)].index(d.headers[2].entries[0].name))
    ctx.check('inode blocks of the headers at 8182 and 15604 differ', True, d.headers[1].start_block != d.headers[2].start_block)
    ctx.check('i_count', 3, d.inode.i_count)
    ctx.check('index fields', [8182, 16338, 24520], [x.index for x in d.inode.index])
    ctx.check('listing bytes', 29244, d.length)
    ctx.check('directory metadata blocks', 4, len(img.dir_table.blocks))
    if start_blocks:
        ctx.check('start_block fields', start_blocks, [x.start_block for x in d.inode.index])
    return d


def positions(ctx, img, d):
    """index and start_block of every entry name the position of a header."""
    heads = {h.lpos: h for h in d.headers}
    ctx.expect('every index field is the listing byte of a header', all(x.index in heads for x in d.inode.index), index(d))
    ctx.check('start_block fields: the metadata blocks that hold those headers',
              [img.dir_table.ref(d.soff + x.index)[0] for x in d.inode.index], [x.start_block for x in d.inode.index])
    ctx.check('index names: first names of those headers',
              [heads[x.index].entries[0].name for x in d.inode.index if x.index in heads], [x.name for x in d.inode.index])


def pseudo(ctx, names):
    ctx.mkdir('src')
    ctx.file('pseudo', ''.join(f'{n} i 644 0 0 f\n' for n in names))
    ctx.choice('every entry is a fifo from a pseudo file')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-pf', 'pseudo')


ONE_BYTE = [f(i) for i in range(214)] + list('ghijklmnopqrstuvwxyz')


def names_index(ctx, names, opener, ends, size):
    """`opener` opens header 1 at the end offset ends[-1]; `ends` are the end offsets of the entries before it."""
    img = ctx.image()
    d = img.dir(img.root)
    listing(ctx, d, len(names))
    ctx.check('names', sorted(n.encode() for n in names), d.names)
    n = len(ends)
    at = names.index(opener)
    ctx.check(f'end offsets of the {n} entries before the opener', ends, [e.lpos + e.nbytes for e in d.entries[at - n:at]])
    ctx.check('position of header 1', ends[-1], d.headers[1].lpos)
    ctx.check('first name of header 1', opener.encode(), d.headers[1].entries[0].name)
    x = next((x for x in d.inode.index if x.index == ends[-1]), None)
    ctx.need('an index entry for header 1', True, x is not None)
    ctx.check('that entry: start_block, size, name', (0, size, opener.encode()), (x.start_block, x.size, x.name))
    ctx.check('stored name bytes are size + 1 and no NUL', (size + 1, False), (x.nbytes - 12, b'\0' in x.name))
    lookups(ctx, img, d, [n for n in d.names if len(n) < 256])
    return img, d


@route('SQUASHFS-DIRIDX-006', 0)
def names_mksquashfs(ctx):
    pseudo(ctx, ONE_BYTE)
    img, d = names_index(ctx, ONE_BYTE, 'l', [8144, 8153, 8162, 8171, 8180, 8189], 0)
    ctx.check('byte_count (the entries without headers)', 8312, sum(e.nbytes for e in d.entries))
    ctx.check('i_count', 1, d.inode.i_count)


@route('SQUASHFS-DIRIDX-006', 1)
def names_gensquashfs(ctx):
    names = ONE_BYTE + [f'zz{i:02d}' for i in range(30)]
    ctx.check('entries planned', 264, len(names))
    ctx.file('list', ''.join(f'pipe /{n} 0644 0 0\n' for n in names))
    ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs')
    img, d = names_index(ctx, names, 'l', [8144, 8153, 8162, 8171, 8180, 8189], 0)
    ctx.check('an index entry for every header', [h.lpos for h in d.headers], [x.index for x in d.inode.index])


@route('SQUASHFS-DIRIDX-007', 0)
def straddle(ctx):
    fifos(ctx, 406, 'src/d')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    img = ctx.image()
    ctx.check('what the root holds', [b'd'], img.dir(img.root).names)
    d = img.dir(img.lookup('/d'))
    listing(ctx, d, 406)
    ctx.check('fifo inodes at stream 0..8119', [20 * i for i in range(406)], [i.soff for i in img.inodes if i.type == 'fifo'])
    ctx.check("d's inode: stream offset, size", (8120, 82), (d.inode.soff, d.inode.nbytes))
    ctx.check('i_count', 1, d.inode.i_count)
    x = d.inode.index[0]
    ctx.check("d's index entry: index, start_block", (8182, 0), (x.index, x.start_block))
    ctx.check('its stream bytes', (8160, 8201), (x.soff, x.soff + x.nbytes - 1))
    ctx.check('payload of inode block 0', 8192, len(img.inode_table.blocks[0].data))
    ctx.check('the root inode: stream offset, type', (8202, 1), (img.root.soff, img.root.inode_type))
    ctx.check('the root reference: block 1, offset', (img.inode_table.blocks[1].start, 10), img.root.ref)
    lookups(ctx, img, d, d.names)


@route('SQUASHFS-DIRIDX-008', 0)
def between(ctx):
    fifos(ctx, 768)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    img = ctx.image()
    d = three_entries(ctx, img)
    ctx.check('index names', [f(215), f(429), f(644)], [x.name.decode() for x in d.inode.index])
    positions(ctx, img, d)
    lookups(ctx, img, d, [v['name'] for v in ctx.record['lookup'] if 'opens' in v] + d.names,
            [v['name'] for v in ctx.record['lookup'] if 'absent' in v])
    ctx.check('listing bytes the scans of names 0, 300, 500, 767 start at', [0, 8182, 16338, 24520],
              [img.kernel_lookup(d.inode, f(i))[0] for i in (0, 300, 500, 767)])


@route('SQUASHFS-DIRIDX-011', 0)
def wrap(ctx):
    ctx.node('src/a/x', 'fifo')
    fifos(ctx, 256)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI')
    img = ctx.image()
    a, d = img.dir(img.lookup('/a')), img.dir(img.root)
    ctx.check("a's listing: stream offset, bytes", (0, 21), (a.soff, a.length))
    listing(ctx, d, 257)
    ctx.check('root: start_block, offset field', (0, 21), (d.inode.start_block, d.inode.offset))
    ctx.check('entry a: listing byte, size', (12, 9), (d.entries[0].lpos, d.entries[0].nbytes))
    ctx.check('entries of header 0', 216, len(d.headers[0].entries))
    ctx.check('index entries (index, start_block)', [(8191, 8194)], [x[:2] for x in index(d)])
    block = img.dir_table.blocks[0]
    ctx.check('first directory block: stored, compressed', (8192, False), (block.stored, block.compressed))
    x = d.inode.index[0]
    ctx.check('next_offset', 20, (x.index + d.inode.offset) % 8192)
    ctx.check('header 1 lies there', (x.start_block, 20), img.dir_table.ref(d.soff + d.headers[1].lpos))
    lookups(ctx, img, d, d.names)


@route('SQUASHFS-DIRIDX-015', 0)
def index_size(ctx):
    img, d = edited_base(ctx)
    img = ctx.edit(img, 0, d.inode.index[0], 256)
    d = still_listed(ctx, img)
    ctx.check('the size field', 256, int.from_bytes(img.inode_table.read(5188, 4), 'little'))
    ctx.check('index entries accepted', [], index(d))
    lookups(ctx, img, d, d.names)
    ctx.check('every scan starts at the first header', {(0, 0)}, {img.kernel_lookup(d.inode, n)[:2] for n in d.names})
