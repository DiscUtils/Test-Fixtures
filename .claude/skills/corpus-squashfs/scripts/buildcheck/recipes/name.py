"""SQUASHFS-NAME: names of directory entries."""
import os

from buildcheck import route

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


@route('SQUASHFS-VAL-NAME-001', 0)
def one_byte(ctx):
    files(ctx, ['a', 'b'], [b'1', b'2'])
    ctx.choice('a second 1-byte name b')
    img = mk(ctx)
    d = listing(ctx, img, ['a', 'b'])
    ctx.check('size field of a, entry bytes', (0, 9), (d.entries[0].size, d.entries[0].nbytes))
    ctx.check('a holds its 1 byte', b'1', img.content(img.lookup('/a')))
    looks_up(ctx, img, d, ['a', 'b'])


@route('SQUASHFS-VAL-NAME-002', 0)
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


@route('SQUASHFS-VAL-NAME-003', 0)
def pseudo_256(ctx):
    empty_tree(ctx, '-p', f'{NAME256} f 644 0 0 true')
    name_256(ctx, ctx.image())


@route('SQUASHFS-VAL-NAME-003', 1)
def star_256(ctx):
    ctx.tar('in.tar', [ctx.member(NAME256)])
    ctx.choice('a pax tar')
    ctx.run('sqfstar', '-force', 'out.sqfs', stdin='in.tar')
    name_256(ctx, ctx.image())


@route('SQUASHFS-VAL-NAME-003', 2)
def pseudo_257(ctx):
    r = empty_tree(ctx, '-p', f'{NAME256}q f 644 0 0 true')
    ctx.expect('the truncation is reported', b'Filename is greater than 256 characters, truncating!' in r.err, r.tail)
    name_256(ctx, ctx.image())


@route('SQUASHFS-VAL-NAME-003', 3)
def gen_256(ctx):
    ctx.file('input', 'x')
    ctx.file('list', f'file /{NAME256} 0644 0 0 input\n')
    ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs')
    name_256(ctx, ctx.image())


@route('SQUASHFS-VAL-NAME-004', 0)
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


def dots(ctx):
    img, d = edit_base(ctx, ['a', 'bb'])
    ctx.check('entry and name stream offsets', [(12, 20), (21, 29)], [(e.soff, e.soff + 8) for e in d.entries])
    img = ctx.edit(img, 0, d.entries[0], b'.')
    img = ctx.edit(img, 1, img.dir(img.root).entries[1], b'..')
    d = img.dir(img.root)
    ctx.check('stored names', [b'.', b'..'], d.names)
    ctx.check('size fields stay', [0, 1], [e.size for e in d.entries])
    ctx.unchecked('readdir on a mount')


@route('SQUASHFS-VAL-NAME-005', 0)
def prefixes(ctx):
    names = ['p' * 100 + 'a', 'p' * 100 + 'b', 'pppp', 'ppppp', 'pppppp']
    files(ctx, names, [n.encode() for n in names])
    img = mk(ctx)
    d = listing(ctx, img, names)
    by_record(ctx, img, d)
    looks_up(ctx, img, d, names, ['ppp'])
    for n in ('pppp', 'ppppp'):
        ctx.check(f'{n} opens its own file', n.encode(), img.content(img.lookup('/' + n)))


@route('SQUASHFS-VAL-NAME-007', 0)
def byte_order(ctx):
    names = ['A', 'B', 'a', 'b', 'Ab', 'aB', 'abc', 'ab']
    files(ctx, names)
    img = mk(ctx)
    d = listing(ctx, img, ['A', 'Ab', 'B', 'a', 'aB', 'ab', 'abc', 'b'], ordered=False)
    by_record(ctx, img, d)
    looks_up(ctx, img, d, names, ['c'])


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


@route('SQUASHFS-DMG-NAME-008', 0)
def gen_300(ctx):
    ctx.file('list', ''.join(f'pipe /{n} 0644 0 0\n' for n in NAMES300))
    ctx.run('gensquashfs', '--pack-file', 'list', 'out.sqfs')
    stored_300(ctx, ctx.image())


@route('SQUASHFS-DMG-NAME-008', 1)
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


for _c in ('SQUASHFS-VAL-NAME-009', 'SQUASHFS-VAL-NAME-010', 'SQUASHFS-VAL-NAME-011'):
    route(_c, 0)(odd_names)
