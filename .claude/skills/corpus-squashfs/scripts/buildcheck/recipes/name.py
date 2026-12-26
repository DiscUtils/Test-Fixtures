"""SQUASHFS-NAME: names of directory entries."""
import os

from buildcheck import route

NONE = 0xFFFFFFFF
ALL_RAW = ('-noI', '-noD', '-noF', '-noX')


def B(x):
    return os.fsencode(x)


def files(ctx, names, data=None):
    ctx.mkdir('src')
    for k, n in enumerate(names):
        ctx.file(os.path.join(B('src'), B(n)), data[k] if data else b'')


def mk(ctx, *options):
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *options)
    return ctx.image()


def listing(ctx, img, names, ordered=True):
    """The root listing holds exactly `names`, in byte order; every size field is length - 1."""
    d = img.dir(img.root)
    ctx.need('the listing parses', None, d.error)
    want = sorted(B(n) for n in names) if ordered else [B(n) for n in names]
    ctx.check('names, in stored order', want, d.names)
    ctx.check('size fields are len - 1', [len(n) - 1 for n in d.names], [e.size for e in d.entries])
    ctx.check('stored entry bytes are 8 + name', [8 + len(n) for n in d.names], [e.nbytes for e in d.entries])
    return d


def looks_up(ctx, img, d, present, absent=()):
    """As the kernel looks names up (modelled from namei.c): each present name leads to its own entry."""
    numbers = {}
    for e in d.entries:
        numbers.setdefault(e.name, e.number)
    for n in present:
        ctx.check(f'modelled lookup of {B(n)[:20]!r}', ('found', numbers.get(B(n))), img.kernel_lookup(d.inode, B(n))[2:])
    for n in absent:
        ctx.check(f'modelled lookup of the absent {B(n)[:20]!r}', 'absent', img.kernel_lookup(d.inode, B(n))[2])
    ctx.unchecked('readdir and lookup on a mount (lookup is modelled from namei.c)')


def by_record(ctx, img, d):
    """The record's `lookup` list."""
    looks_up(ctx, img, d, [v['name'] for v in ctx.record['lookup'] if 'opens' in v],
             [v['name'] for v in ctx.record['lookup'] if 'absent' in v])


@route('SQUASHFS-NAME-001', 0)
def one_byte(ctx):
    files(ctx, ['a', 'b'], [b'1', b'2'])
    ctx.choice('a second 1-byte name b')
    img = mk(ctx)
    d = listing(ctx, img, ['a', 'b'])
    ctx.check('size field of a, entry bytes', (0, 9), (d.entries[0].size, d.entries[0].nbytes))
    ctx.check('a holds its 1 byte', b'1', img.content(img.lookup('/a')))
    looks_up(ctx, img, d, ['a', 'b'])


@route('SQUASHFS-NAME-002', 0)
def typical(ctx):
    names = ['readme01', 'readme-file-0016', 'readme-file-of-thirty-bytes-30']
    ctx.check('name lengths of the variants', [8, 16, 30], [len(n) for n in names])
    ctx.choice(f'the 30-byte name is {names[2]}')
    for v in ('8', '16', '30'):
        with ctx.variant(v):
            files(ctx, names)
            img = mk(ctx)
            d = listing(ctx, img, names)
            ctx.check('size field', int(v) - 1, next(e.size for e in d.entries if len(e.name) == int(v)))
            looks_up(ctx, img, d, names)


@route('SQUASHFS-NAME-003', 0)
def longest_linux(ctx):
    n = 'a' * 255
    files(ctx, [n])
    img = mk(ctx)
    d = listing(ctx, img, [n])
    ctx.check('size field, entry bytes', (254, 263), (d.entries[0].size, d.entries[0].nbytes))
    looks_up(ctx, img, d, [n])


NAME256 = 'n' * 255 + 'z'


def name_256(ctx, img, name=NAME256):
    d = listing(ctx, img, [name])
    ctx.check('size field, name bytes', (255, 256), (d.entries[0].size, len(d.entries[0].name)))
    ctx.unchecked('readdir and ls -la on a mount')


def empty_tree(ctx, *options):
    ctx.mkdir('src')
    return ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *options)


@route('SQUASHFS-NAME-004', 0)
def pseudo_256(ctx):
    empty_tree(ctx, '-p', f'{NAME256} f 644 0 0 true')
    name_256(ctx, ctx.image())


@route('SQUASHFS-NAME-004', 1)
def star_256(ctx):
    ctx.tar('in.tar', [ctx.member(NAME256)])
    ctx.choice('a pax tar')
    ctx.run('sqfstar', '-force', 'out.sqfs', stdin='in.tar')
    name_256(ctx, ctx.image())


@route('SQUASHFS-NAME-004', 2)
def pseudo_257(ctx):
    r = empty_tree(ctx, '-p', f'{NAME256}q f 644 0 0 true')
    ctx.expect('the truncation is reported', b'Filename is greater than 256 characters, truncating!' in r.err, r.tail)
    name_256(ctx, ctx.image())


@route('SQUASHFS-NAME-004', 3)
def gen_256(ctx):
    ctx.file('input', 'x')
    ctx.file('list', f'file /{NAME256} 0644 0 0 input\n')
    ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs')
    name_256(ctx, ctx.image())


@route('SQUASHFS-NAME-005', 0)
def non_ascii(ctx):
    values = {'valid UTF-8 multibyte': [b'caf\xc3\xa9', b'\xe2\x82\xac'], 'invalid UTF-8': [b'bad\xff\xfe', b'\x80']}
    for v, names in values.items():
        with ctx.variant(v):
            files(ctx, names)
            img = mk(ctx)
            looks_up(ctx, img, listing(ctx, img, names), names)


def edit_base(ctx, names, data=None):
    files(ctx, names, data)
    img = mk(ctx, *ALL_RAW)
    d = listing(ctx, img, names)
    ctx.check('directory metadata header is 0x8000 | len', 0x8000 | d.length, img.dir_table.blocks[0].hdr)
    ctx.check('the listing starts the directory table', 0, d.soff)
    return img, d


@route('SQUASHFS-NAME-006', 0)
def dots(ctx):
    img, d = edit_base(ctx, ['a', 'bb'])
    ctx.check('entry and name stream offsets', [(12, 20), (21, 29)], [(e.soff, e.soff + 8) for e in d.entries])
    img = ctx.edit(img, 0, d.entries[0], b'.')
    img = ctx.edit(img, 1, img.dir(img.root).entries[1], b'..')
    d = img.dir(img.root)
    ctx.check('stored names', [b'.', b'..'], d.names)
    ctx.check('size fields stay', [0, 1], [e.size for e in d.entries])
    ctx.unchecked('readdir on a mount')


def poke(ctx, img, d, k, value):
    """Edit 0, whose offset counts from the start of entry k of the root listing."""
    return ctx.edit(img, 0, img.at(d.entries[k].pos), value)


@route('SQUASHFS-NAME-007', 0)
def nul(ctx):
    img, d = edit_base(ctx, ['ab'])
    ctx.check('entry and name stream offsets', (12, 20), (d.entries[0].soff, d.entries[0].soff + 8))
    img = poke(ctx, img, d, 0, b'\0')
    d = img.dir(img.root)
    ctx.check('stored name', [b'a\0'], d.names)
    ctx.check('size field (2 bytes)', 1, d.entries[0].size)
    ctx.check('modelled lookup of a', 'absent', img.kernel_lookup(d.inode, b'a')[2])
    ctx.unchecked('getdents64 on a mount')


@route('SQUASHFS-NAME-010', 0)
def duplicate_written(ctx):
    ctx.file('dir/one.txt', b'one\n')
    ctx.file('dir/sub/aa', b'sub\n')
    ctx.file('list', 'file /aa 0644 0 0 one.txt\nglob / 0644 0 0 -type f sub\n')
    ctx.run('gensquashfs', '--pack-file', 'list', '--pack-dir', 'dir', 'out.sqfs')
    img = ctx.image()
    d = img.dir(img.root)
    ctx.check('stored names', [b'aa', b'aa'], d.names)
    ctx.check('inode numbers of the entries, of the root', [1, 2, 3], [e.number for e in d.entries] + [img.root.inode_number])
    ctx.check('directory file_size', 35, img.root.file_size)
    ctx.check('contents in stored order', [b'sub\n', b'one\n'], [img.content(img.entry_inode(e)) for e in d.entries])
    ctx.check('modelled lookup of aa finds the first entry', ('found', 1), img.kernel_lookup(d.inode, b'aa')[2:])
    ctx.unchecked('readdir and reading on a mount')


@route('SQUASHFS-NAME-010', 1)
def duplicate(ctx):
    img, d = edit_base(ctx, ['aa', 'ab'], [b'first\n', b'second\n'])
    ctx.check('entry stream offsets, size of entry 0', [12, 22, 10], [e.soff for e in d.entries] + [d.entries[0].nbytes])
    img = poke(ctx, img, d, 1, b'a')
    d = img.dir(img.root)
    ctx.check('stored names', [b'aa', b'aa'], d.names)
    found = img.kernel_lookup(d.inode, b'aa')
    ctx.check('modelled lookup of aa finds the first entry', ('found', d.entries[0].number), found[2:])
    ctx.check('content of the first entry', b'first\n', img.content(img.entry_inode(d.entries[0])))
    ctx.unchecked('readdir and reading on a mount')


@route('SQUASHFS-NAME-008', 0)
def prefixes(ctx):
    names = ['p' * 100 + 'a', 'p' * 100 + 'b', 'pppp', 'ppppp', 'pppppp']
    files(ctx, names, [n.encode() for n in names])
    img = mk(ctx)
    d = listing(ctx, img, names)
    by_record(ctx, img, d)
    looks_up(ctx, img, d, names, ['ppp'])
    for n in ('pppp', 'ppppp'):
        ctx.check(f'{n} opens its own file', n.encode(), img.content(img.lookup('/' + n)))


@route('SQUASHFS-NAME-009', 0)
def high_bytes(ctx):
    names = [b'a', b'm', b'\xc3\xa9', b'\xff']
    files(ctx, names)
    img = mk(ctx)
    d = listing(ctx, img, names, ordered=False)
    looks_up(ctx, img, d, names)


@route('SQUASHFS-NAME-011', 0)
def index_names(ctx):
    bs = [f'b{i:02d}'.ljust(255, 'x') for i in range(31)]
    zz = [f'zz{i:02d}'.ljust(255, 'x') for i in range(32)]
    names = bs + ['c'.ljust(12, 'x'), 'z'] + zz
    ctx.check('files', 65, len(names))
    files(ctx, names)
    img = mk(ctx)
    d = listing(ctx, img, names)
    ctx.check('end of the 31st entry, of the filler', [8165, 8185],
              [d.entries[30].lpos + d.entries[30].nbytes, d.entries[31].lpos + d.entries[31].nbytes])
    ctx.check('header positions', [0, 8185, 16359], [h.lpos for h in d.headers])
    ctx.check('first names of headers 1 and 2', [b'z', zz[31].encode()], [h.entries[0].name for h in d.headers[1:]])
    ctx.check('first run name length', 255, len(d.headers[0].entries[0].name))
    ctx.check('byte_count (entries without headers)', 16598, sum(e.nbytes for e in d.entries))
    ctx.need('inode_type (extended directory)', 8, d.inode.inode_type)
    ctx.check('i_count', 2, d.inode.i_count)
    ctx.check('index entries (index, size field, name)', [(8185, 0, b'z'), (16359, 254, zz[31].encode())],
              [(x.index, x.size, x.name) for x in d.inode.index])
    looks_up(ctx, img, d, names)


@route('SQUASHFS-NAME-012', 0)
def exact_block(ctx):
    names = [f'b{i:02d}'.ljust(255, 'x') for i in range(31)] + ['c'.ljust(19, 'x')]
    files(ctx, names)
    img = mk(ctx)
    d = listing(ctx, img, names)
    ctx.check('listing bytes', 8192, d.length)
    ctx.check('headers', 1, len(d.headers))
    ctx.check('byte_count', 8180, sum(e.nbytes for e in d.entries))
    ctx.check('basic directory inode, file_size', (1, 8195), (d.inode.inode_type, d.inode.file_size))
    ctx.check('the listing starts and ends a directory block', (0, 8192),
              (d.soff, len(img.dir_table.blocks[0].data)))
    ctx.check('directory metadata blocks', 1, len(img.dir_table.blocks))
    looks_up(ctx, img, d, names)


@route('SQUASHFS-NAME-013', 0)
def byte_order(ctx):
    names = ['A', 'B', 'a', 'b', 'Ab', 'aB', 'abc', 'ab']
    files(ctx, names)
    img = mk(ctx)
    d = listing(ctx, img, ['A', 'Ab', 'B', 'a', 'aB', 'ab', 'abc', 'b'], ordered=False)
    by_record(ctx, img, d)
    looks_up(ctx, img, d, names, ['c'])


@route('SQUASHFS-NAME-014', 0)
def early_exit(ctx):
    names = ['b', 'cc', 'ddd', 'eeee']
    files(ctx, names)
    img = mk(ctx)
    d = listing(ctx, img, names)
    ctx.check('headers', 1, len(d.headers))
    by_record(ctx, img, d)
    looks_up(ctx, img, d, names)


FORTY = [f'n{i:02d}'.ljust(256, 'x') for i in range(40)]


def forty(ctx, img):
    d = listing(ctx, img, FORTY)
    ctx.check('entry bytes', {264}, {e.nbytes for e in d.entries})
    ctx.check('entries per header', [30, 10], [len(h.entries) for h in d.headers])
    ctx.check('header 0 ends at', 7932, d.headers[1].lpos)
    ctx.check('byte_count', 10560, sum(e.nbytes for e in d.entries))
    ctx.need('inode_type (extended directory)', 8, d.inode.inode_type)
    ctx.check('index entries (index, size field)', [(7932, 255)], [(x.index, x.size) for x in d.inode.index])
    ctx.unchecked('readdir and ls -la on a mount')


@route('SQUASHFS-NAME-015', 0)
def forty_pseudo(ctx):
    empty_tree(ctx, *[a for n in FORTY for a in ('-p', f'{n} f 644 0 0 true')])
    forty(ctx, ctx.image())


@route('SQUASHFS-NAME-015', 1)
def forty_star(ctx):
    ctx.tar('in.tar', [ctx.member(n) for n in FORTY])
    ctx.run('sqfstar', '-force', 'out.sqfs', stdin='in.tar')
    forty(ctx, ctx.image())


NAMES300 = ['a', 'b' * 300, 'c']


def stored_300(ctx, img):
    d = listing(ctx, img, NAMES300)
    ctx.check('listing bytes', 338, d.length)
    ctx.check('entry bytes', [9, 308, 9], [e.nbytes for e in d.entries])
    ctx.check('basic directory inode, file_size', (1, 341), (d.inode.inode_type, d.inode.file_size))
    ctx.check('size field bytes of the long entry', '2b01', d.entries[1].raw(6, 2).hex())
    ctx.check('modelled lookup of a', 'found', img.kernel_lookup(d.inode, b'a')[2])
    ctx.check('modelled lookup of c', 'EIO', img.kernel_lookup(d.inode, b'c')[2])
    ctx.unchecked('readdir, stat and lookup on a mount')


@route('SQUASHFS-NAME-016', 0)
def gen_300(ctx):
    ctx.file('list', ''.join(f'pipe /{n} 0644 0 0\n' for n in NAMES300))
    ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs')
    stored_300(ctx, ctx.image())


@route('SQUASHFS-NAME-016', 1)
def tar_300(ctx):
    ctx.tar('in.tar', [ctx.member(n, 'fifo') for n in NAMES300])
    ctx.choice('fifos in a pax tar, the long name in a pax path record')
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    stored_300(ctx, ctx.image())


ODD = {b'a\\b': 14, b'.a': 15, b'..a': 16, b'...': 18, b'c d\n': 19}


def odd_names(ctx):
    """Names that mean something elsewhere: a backslash beside the folder it would lead into, dots, a line feed at the end"""
    ctx.file('src/a/b', ctx.random(17, 'odd a/b'))
    for n, size in ODD.items():
        ctx.file(os.path.join(B('src'), n), ctx.random(size, f'odd {n!r}'))
    img = mk(ctx)
    names = [b'a', *ODD]
    d = listing(ctx, img, names)
    looks_up(ctx, img, d, names, ['b', 'c d'])
    ctx.check('sizes', list(ODD.values()), [img.lookup(b'/' + n).file_size for n in ODD])
    ctx.check('size of a/b', 17, img.lookup('/a/b').file_size)


for _c in ('SQUASHFS-NAME-017', 'SQUASHFS-NAME-018', 'SQUASHFS-NAME-019'):
    route(_c, 0)(odd_names)
