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
    """The 257-fifo listing of SQUASHFS-DIRIDX-001."""
    listing(ctx, d, 257)
    ctx.check('header positions', [0, 8182], [h.lpos for h in d.headers])
    ctx.check('entries of header 0', 215, len(d.headers[0].entries))
    ctx.check('i_count', 1, d.inode.i_count)
    ctx.check('index entries', [(8182, 0, 29, f(215))], index(d))
    ctx.check('listing bytes', 9790, d.length)
    ctx.check('inode size', 82, d.inode.nbytes)


@route('SQUASHFS-DIRIDX-001', 0)
def one_mksquashfs(ctx):
    fifos(ctx, 257)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    one_checked(ctx)


@route('SQUASHFS-DIRIDX-001', 1)
def one_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member(f(i), 'fifo') for i in range(257)])
    ctx.run('sqfstar', 'out.sqfs', stdin='in.tar')
    one_checked(ctx)


def one_checked(ctx):
    img = ctx.image()
    d = img.dir(img.root)
    one_entry(ctx, img, d)
    ctx.check('fifo inode size', {20}, {i.nbytes for i in img.inodes if i.type == 'fifo'})
    ctx.check('directories', 1, len([i for i in img.inodes if i.inode_type in (1, 8)]))
    lookups(ctx, img, d, d.names)
    ctx.check('scan starts for names below and from the index name', {(0, 0), (8182, 0)},
              {img.kernel_lookup(d.inode, f(i))[:2] for i in range(257)})
    ctx.check('names >= f<215> start at listing byte 8182', {(8182, 0)},
              {img.kernel_lookup(d.inode, f(i))[:2] for i in range(215, 257)})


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


@route('SQUASHFS-DIRIDX-002', 0)
def absent_index(ctx):
    img, d = edited_base(ctx)
    before = d.inode.raw(40)
    img = ctx.edit(img, 0, d.inode, 0)
    d = still_listed(ctx, img)
    ctx.check('i_count', 0, d.inode.i_count)
    ctx.check('the index bytes stay in the stream', before, img.inode_table.read(5180, 42))
    lookups(ctx, img, d, d.names)
    ctx.check('every scan starts at the first header', {(0, 0)}, {img.kernel_lookup(d.inode, n)[:2] for n in d.names})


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


@route('SQUASHFS-DIRIDX-003', 0)
def long_mksquashfs(ctx):
    fifos(ctx, 768)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI')
    img = ctx.image()
    d = three_entries(ctx, img, [0, 8194, 16388])
    ctx.check('stored size and bit 15 of the first directory blocks', [(8192, False)] * 3,
              [(b.stored, b.compressed) for b in img.dir_table.blocks[:3]])
    rising(ctx, img, d)
    lookups(ctx, img, d, d.names)
    resume(ctx, img, d)


def rising(ctx, img, d):
    x = [(e.index, e.start_block) for e in d.inode.index]
    ctx.expect('the listing spans three or more metadata blocks', len({img.dir_table.ref(d.soff + e.lpos)[0] for e in d.entries}) >= 3)
    ctx.expect('scenario: index increases', all(a[0] < b[0] for a, b in zip(x, x[1:])), x)
    ctx.expect('scenario: start_block increases (one entry per metadata block)', all(a[1] < b[1] for a, b in zip(x, x[1:])), x)


def resume(ctx, img, d):
    """readdir resumed at f_pos, against the rule the record states."""
    bad = []
    for f_pos in [0, 3, 4] + [e.lpos + 3 for e in d.entries]:
        want = 0, d.inode.start_block
        for x in d.inode.index:
            if f_pos <= 3 or x.index > f_pos - 3:
                break
            want = x.index, x.start_block
        if img.kernel_resume(d.inode, f_pos) != want:
            bad.append(f_pos)
    ctx.check('f_pos values whose modelled readdir resume departs from the rule', [], bad)


def long_tools_ng(ctx):
    fifos(ctx, 768)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    d = img.dir(img.root)
    listing(ctx, d, 768)
    return img, d


def positions(ctx, img, d):
    """index and start_block of every entry name the position of a header."""
    heads = {h.lpos: h for h in d.headers}
    ctx.expect('every index field is the listing byte of a header', all(x.index in heads for x in d.inode.index), index(d))
    ctx.check('start_block fields: the metadata blocks that hold those headers',
              [img.dir_table.ref(d.soff + x.index)[0] for x in d.inode.index], [x.start_block for x in d.inode.index])
    ctx.check('index names: first names of those headers',
              [heads[x.index].entries[0].name for x in d.inode.index if x.index in heads], [x.name for x in d.inode.index])


@route('SQUASHFS-DIRIDX-004', 0)
def index_gensquashfs(ctx):
    img, d = long_tools_ng(ctx)
    ctx.check('index fields: every header, in order', [h.lpos for h in d.headers], [x.index for x in d.inode.index])
    ctx.check('scenario: first index field', 0, d.inode.index[0].index)
    ctx.expect('from the third header on, above 8192', all(x.index > 8192 for x in d.inode.index[2:]) and len(d.inode.index) > 2, index(d))
    positions(ctx, img, d)
    lookups(ctx, img, d, d.names)
    resume(ctx, img, d)


@route('SQUASHFS-DIRIDX-005', 0)
def block_gensquashfs(ctx):
    img, d = long_tools_ng(ctx)
    ctx.check('the root listing starts the directory table', 0, d.soff)
    starts = [x.start_block for x in d.inode.index]
    ctx.check('first start_block', (0, d.inode.start_block), (starts[0], starts[0]))
    ctx.check('start_block never decreases', sorted(starts), starts)
    ctx.expect('scenario: later ones are larger', starts[-1] > starts[0], starts)
    blocks = img.dir_table.blocks
    ctx.check('start_block values: stored sizes + 2 summed', [sum(b.stored + 2 for b in blocks[:i]) for i in range(len(blocks))],
              sorted(set(starts)))
    positions(ctx, img, d)
    lookups(ctx, img, d, d.names)


@route('SQUASHFS-DIRIDX-005', 1)
def block_mksquashfs(ctx):
    fifos(ctx, 768)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI')
    img = ctx.image()
    d = three_entries(ctx, img, [0, 8194, 16388])
    ctx.check('scenario: first start_block equals the inode start_block', d.inode.start_block, d.inode.index[0].start_block)
    positions(ctx, img, d)
    lookups(ctx, img, d, d.names)


def pseudo(ctx, names):
    ctx.mkdir('src')
    ctx.file('pseudo', ''.join(f'{n} i 644 0 0 f\n' for n in names))
    ctx.choice('every entry is a fifo from a pseudo file')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-pf', 'pseudo')


ONE_BYTE = [f(i) for i in range(214)] + list('ghijklmnopqrstuvwxyz')
LONGEST = [f(i) for i in range(208)] + ['g', 'h', 'z' * 256, 'z' * 255 + '~']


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
    with ctx.variant('0 (1-byte name)'):
        pseudo(ctx, ONE_BYTE)
        img, d = names_index(ctx, ONE_BYTE, 'l', [8144, 8153, 8162, 8171, 8180, 8189], 0)
        ctx.check('byte_count (the entries without headers)', 8312, sum(e.nbytes for e in d.entries))
        ctx.check('i_count', 1, d.inode.i_count)
    with ctx.variant('255 (256-byte name)'):
        pseudo(ctx, LONGEST)
        names_index(ctx, LONGEST, 'z' * 256, [7916, 7925, 7934], 255)


@route('SQUASHFS-DIRIDX-006', 1)
def names_gensquashfs(ctx):
    for value, names, more, total, opener, ends, size in (
            ('0 (1-byte name)', ONE_BYTE, [f'zz{i:02d}' for i in range(30)], 264, 'l', [8144, 8153, 8162, 8171, 8180, 8189], 0),
            ('255 (256-byte name)', LONGEST, [f'{{{i:02d}' for i in range(50)], 262, 'z' * 256, [7916, 7925, 7934], 255)):
        with ctx.variant(value):
            ctx.check('entries planned', total, len(names + more))
            ctx.file('list', ''.join(f'pipe /{n} 0644 0 0\n' for n in names + more))
            ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs')
            img, d = names_index(ctx, names + more, opener, ends, size)
            ctx.check('an index entry for every header', [h.lpos for h in d.headers], [x.index for x in d.inode.index])
            if size:
                ctx.expect("z*255~ opens a further header", (b'z' * 255 + b'~') in [h.entries[0].name for h in d.headers],
                           [h.entries[0].name[-3:] for h in d.headers])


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


def per_header(ctx):
    img = ctx.image()
    d = img.dir(img.root)
    listing(ctx, d, 300)
    ctx.check('inode blocks the headers name', 1, len({h.start_block for h in d.headers}))
    ctx.check('header positions', [0, 8182], [h.lpos for h in d.headers])
    ctx.check('inodex_count', 2, d.inode.i_count)
    ctx.check('index entries', [(0, 0, 29, f(0)), (8182, 0, 29, f(215))], index(d))
    lookups(ctx, img, d, d.names)


@route('SQUASHFS-DIRIDX-009', 0)
def per_header_gensquashfs(ctx):
    fifos(ctx, 300)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs')
    per_header(ctx)


@route('SQUASHFS-DIRIDX-009', 1)
def per_header_tar2sqfs(ctx):
    ctx.tar('in.tar', [ctx.member(f(i), 'fifo') for i in range(300)])
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    per_header(ctx)


def count_too_high(ctx, count):
    img, d = edited_base(ctx, '/d')
    ctx.expect('the root mtime is above 255', img.root.mtime > 255, img.root.mtime)
    img = ctx.edit(img, 0, d.inode, count)
    d = still_listed(ctx, img, '/d')
    ctx.check('i_count', count, d.inode.i_count)
    ctx.check('index entries accepted', [(8182, 0, 29, f(215))], index(d))
    ctx.check('the pseudo-entry that stops the loop', f'index entry 1 has size field {img.root.mtime}', d.inode.index_error)
    lookups(ctx, img, d, d.names)
    ctx.check('readdir resumed at the last entry starts at', (8182, 0), img.kernel_resume(d.inode, d.entries[-1].lpos + 3))
    return img, d


@route('SQUASHFS-DIRIDX-010', 0)
def count_limit(ctx):
    ctx.file('empty', b'')
    lines = [f'file /a 0644 0 0 {ctx.path("empty").decode()}'] + [f'pipe /b{i:03d} 0644 0 0' for i in range(500)]
    lines += [f'file /c 0644 0 0 {ctx.path("empty").decode()}', 'dir /d 0755 0 0']
    lines += [f'link /d/{i:05d} 0 0 0 {"/c" if i % 2 else "/a"}' for i in range(65535)]
    d = one_header_each(ctx, lines, 65535, 65535, 25, 17)
    img = d.inode.img
    ctx.check('i_count', 65535, d.inode.i_count)
    ctx.check('link counts of a, c', (32769, 32768), (img.lookup('/a').nlink, img.lookup('/c').nlink))
    ctx.check('stream offsets of a, c', (0, 10056), (img.lookup('/a').soff, img.lookup('/c').soff))


def one_header_each(ctx, lines, links, stored, run, entry):
    """A directory /d of hard links that alternate between two inode blocks: one header and one index entry for each."""
    ctx.file('list', '\n'.join(lines) + '\n')
    ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs', timeout=1500)
    img = ctx.image()
    d = img.dir(img.lookup('/d'))
    ctx.check('listing error', None, d.error)
    ctx.check('entries, headers', (links, links), (len(d.entries), len(d.headers)))
    ctx.check('entries per header', {1}, {len(h.entries) for h in d.headers})
    ctx.check('file_size', links * run + 3, d.inode.file_size)
    ctx.check('i_count', stored, d.inode.i_count)
    # the index bytes really stored: what lies between /d and the next inode
    after = min(i.soff for _, i in img.walk() if i.soff > d.inode.soff)
    ctx.check('bytes of index entries', links * entry, after - d.inode.soff - 40)
    few = [d.names[k] for k in (0, 1, links // 2, links - 1)]
    lookups(ctx, img, d, few, ['zzz'])
    return d


@route('SQUASHFS-DIRIDX-017', 0)
def count_wraps(ctx):
    lines = ['dir /p 0755 0 0'] + [f'pipe /p/{i:03d} 0644 0 0' for i in range(411)] + ['dir /d 0755 0 0']
    lines += [f'link /d/l{i:05d} 0 0 0 /p/{"410" if i % 2 else "000"}' for i in range(65539)]
    d = one_header_each(ctx, lines, 65539, 3, 26, 18)
    ctx.check('nlink, stream offset of d', (65541, 8220), (d.inode.nlink, d.inode.soff))


not_checkable('SQUASHFS-DIRIDX-017', 1, 'huge size', 'needs a pseudo file of 550 MB and a listing of 535 MB')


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


@route('SQUASHFS-DIRIDX-012', 0)
def no_index(ctx):
    for i in range(257):
        ctx.node(f'src/n{i:03d}', 'fifo')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    img = ctx.image()
    d = img.dir(img.root)
    listing(ctx, d, 257)
    ctx.check('i_count', 0, d.inode.i_count)
    ctx.check('entries per header', [256, 1], [len(h.entries) for h in d.headers])
    ctx.check('listing bytes', 3108, d.length)
    lookups(ctx, img, d, d.names)

    ctx.mkdir('src2/d', xattrs={'user.k': 'v'})
    ctx.run('mksquashfs', 'src2', 'out2.sqfs', '-noappend')
    small = ctx.image('out2.sqfs').lookup('/d')
    ctx.check('a small directory with an xattr: type, i_count', (8, 0), (small.inode_type, getattr(small, 'i_count', None)))


@route('SQUASHFS-DIRIDX-013', 0)
def count_one_more(ctx):
    img, d = count_too_high(ctx, 2)
    pseudo_index = int.from_bytes(img.root.raw(0, 4), 'little')
    ctx.expect("the pseudo-entry's index (the root's type and mode) exceeds every f_pos", pseudo_index > d.length, pseudo_index)


@route('SQUASHFS-DIRIDX-014', 0)
def wrong_index(ctx):
    img, d = edited_base(ctx)
    img = ctx.edit(img, 0, d.inode.index[0], 8600)
    d = still_listed(ctx, img)
    ctx.check('index entries', [(8600, 0, 29, f(215))], index(d))
    ctx.check('next_offset', 408, (8600 + d.inode.offset) % 8192)
    starts = {e.lpos for e in d.entries} | {h.lpos for h in d.headers}
    ctx.expect('listing byte 408 is in the middle of an entry', 408 not in starts)
    below = {img.kernel_lookup(d.inode, f(i))[2] for i in range(215)}
    ctx.check('modelled lookups of names below the index name', {'found'}, below)
    above = {img.kernel_lookup(d.inode, f(i))[2] for i in range(215, 257)}
    ctx.expect('modelled lookups of names from the index name on give ENOENT or EIO', above <= {'absent', 'EIO'}, above)
    ctx.note(f'the model gives {above} for them')
    ctx.unchecked('errno on a mount')


@route('SQUASHFS-DIRIDX-015', 0)
def index_size(ctx):
    img, d = edited_base(ctx)
    img = ctx.edit(img, 0, d.inode.index[0], 256)
    d = still_listed(ctx, img)
    ctx.check('the size field', 256, int.from_bytes(img.inode_table.read(5188, 4), 'little'))
    ctx.check('index entries accepted', [], index(d))
    lookups(ctx, img, d, d.names)
    ctx.check('every scan starts at the first header', {(0, 0)}, {img.kernel_lookup(d.inode, n)[:2] for n in d.names})


@route('SQUASHFS-DIRIDX-016', 0)
def index_size_wraps(ctx):
    img, d = edited_base(ctx)
    ctx.check('header 0 holds entries 0..214', [f(i).encode() for i in range(215)], [e.name for e in d.headers[0].entries])
    img = ctx.edit(img, 0, d.inode.index[0], 0xFFFFFFFF)
    d = still_listed(ctx, img)
    ctx.check('i_count', 1, d.inode.i_count)
    ctx.check('index entry 0: index, start_block, size, name read', [(8182, 0, 0xFFFFFFFF, '')], index(d))
    ctx.check('the name bytes stay in the inode', f(215).encode(), img.inode_table.read(5192, 30))
    ctx.check('scan starts of all modelled lookups', {(8182, 0)}, {img.kernel_lookup(d.inode, n)[:2] for n in d.names})
    ctx.check('modelled lookups of names 0..214', {'absent'}, {img.kernel_lookup(d.inode, f(i))[2] for i in range(215)})
    ctx.check('modelled lookups of names 215..256', {'found'}, {img.kernel_lookup(d.inode, f(i))[2] for i in range(215, 257)})
    ctx.check('readdir resumed at the last entry starts at', (8182, 0), img.kernel_resume(d.inode, d.entries[-1].lpos + 3))
    ctx.unchecked('mount, ls and lookup on a mount (lookup and resume are modelled from namei.c and dir.c)')
