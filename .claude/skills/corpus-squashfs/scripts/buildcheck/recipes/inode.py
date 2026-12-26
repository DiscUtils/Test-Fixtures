"""SQUASHFS-INODE: inode records, their types, numbers, modes, nlink and placement."""
import buildcheck
from buildcheck import not_checkable

RAW = ('-noI', '-noD', '-noF', '-noX')
NONE = 0xFFFFFFFF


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


# ---------------------------------------------------------------- helpers

def mk(ctx, *options, out='out.sqfs', src='src'):
    ctx.run('mksquashfs', src, out, '-noappend', *options)
    return ctx.image(out)


def gen_list(ctx, lines, *options):
    """gensquashfs from a pack file; the source files it names lie beside it."""
    ctx.file('list', ''.join(x + '\n' for x in lines))
    ctx.run('gensquashfs', '-F', 'list', *options, 'out.sqfs')
    return ctx.image()


def gen_dir(ctx, *options):
    ctx.run('gensquashfs', '-D', 'src', *options, 'out.sqfs')
    return ctx.image()


def tar(ctx, tool, members, *options):
    ctx.tar('in.tar', members)
    ctx.run(tool, *options, 'out.sqfs', stdin='in.tar')
    return ctx.image()


def data(ident, n=10):
    return ctx_text(n, ident)


def ctx_text(n, ident):
    from buildcheck import Ctx
    return Ctx.text(n, ident)


def xattrs(img, ino):
    return {e.full.decode(): e.value for e in img.xattr_list(ino)}


def names(img, path='/'):
    return [e.name.decode() for e in img.dir(img.lookup(path)).entries]


def numbers(ctx, img, want):
    """{path: inode number}: the inode's own field, and the number its directory entry stands for."""
    ctx.check('inode numbers', want, {p: img.lookup(p).inode_number for p in want})
    ctx.check('directory entry numbers', {p: n for p, n in want.items() if p != '/'},
              {p: img.entry(p).number for p in want if p != '/'})


# ---------------------------------------------------------------- file inodes

def basic_file(ctx, img):
    f = img.lookup('/f')
    ctx.need('inode_type', 2, f.inode_type)
    ctx.check('record size', 32, f.nbytes)
    ctx.check('(offset, size) of start_block, fragment, offset, file_size', [(16, 4), (20, 4), (24, 4), (28, 4)],
              [f.layout[k] for k in ('start_block', 'fragment', 'offset', 'file_size')])
    ctx.check('file_size', 100, f.file_size)
    ctx.check('block list', [], f.block_list)
    ctx.expect('the data is a fragment tail', f.fragment != NONE, f.fragment)
    ctx.check('no nlink field', False, hasattr(f, 'nlink'))
    ctx.check('content', data('f1', 100), img.content(f))
    ctx.check('one name', ['f'], names(img))
    ctx.unchecked('st_nlink 1 on a mount')


@route('SQUASHFS-INODE-001', 0)
def f001_mk(ctx):
    ctx.file('src/f', data('f1', 100))
    basic_file(ctx, mk(ctx))


@route('SQUASHFS-INODE-001', 1)
def f001_gen(ctx):
    ctx.file('src/f', data('f1', 100))
    basic_file(ctx, gen_dir(ctx))


@route('SQUASHFS-INODE-001', 2)
def f001_tar(ctx):
    basic_file(ctx, tar(ctx, 'tar2sqfs', [ctx.member('f', data=data('f1', 100))]))


def sparse_file(ctx, img, content):
    s = img.lookup('/s')
    ctx.need('inode_type', 9, s.inode_type)
    ctx.check('nlink', 1, s.nlink)
    ctx.check('file_size', 262144, s.file_size)
    ctx.check('sparse bytes (st_blocks 256)', 256, (s.file_size - s.sparse + 511) >> 9)
    ctx.check('block list words', 2, len(s.block_list))
    ctx.check('the first block is a hole', 0, s.block_list[0])
    ctx.check('xattr', NONE, s.xattr)
    ctx.check('content: zeros then the s2 bytes', True, img.content(s) == bytes(131072) + content)
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-INODE-002', 0)
def s002_mk(ctx):
    content = data('s2', 131072)
    ctx.sparse('src/s', 262144, [(131072, content)])
    sparse_file(ctx, mk(ctx), content)
    # the how's counter-claim: written zeros (no hole) leave a type-2 inode
    ctx.file('zeros/s', bytes(131072) + content)
    img = mk(ctx, out='zeros.sqfs', src='zeros')
    ctx.check('with written zeros instead of a hole: inode_type', 2, img.lookup('/s').inode_type)


@route('SQUASHFS-INODE-002', 1)
def s002_gen(ctx):
    content = data('s2', 131072)
    ctx.file('src/s', bytes(131072) + content)
    sparse_file(ctx, gen_dir(ctx), content)


@route('SQUASHFS-INODE-002', 2)
def x002_mk(ctx):
    ctx.file('src/x', data('x1', 100), xattrs={'user.k': 'v'})
    img = mk(ctx)
    x = img.lookup('/x')
    ctx.need('inode_type', 9, x.inode_type)
    ctx.check('nlink', 1, x.nlink)
    ctx.check('file_size', 100, x.file_size)
    ctx.check('xattrs', {'user.k': b'v'}, xattrs(img, x))
    size = img.xattrs.entries[x.xattr].size
    ctx.check('st_blocks by inode.c', 2, ((100 - x.sparse + 511) >> 9) + ((size - 1) >> 9) + 1)
    ctx.check('content', data('x1', 100), img.content(x))
    ctx.unchecked('stat and getxattr on a mount')


def linked_files(ctx, img, a='/a', b='/b'):
    x, y = img.lookup(a), img.lookup(b)
    ctx.need(f'{a}: inode_type', 9, x.inode_type)
    ctx.check('both names share one inode', x.ref, y.ref)
    ctx.check('nlink', 2, x.nlink)
    ctx.check('one inode number', x.inode_number, y.inode_number)
    ctx.check('entry numbers', [x.inode_number] * 2, [img.entry(p).number for p in (a, b)])
    ctx.check('content identical', img.content(x), img.content(y))
    ctx.unchecked('stat on a mount')
    return x


@route('SQUASHFS-INODE-003', 0)
def h003_mk(ctx):
    ctx.file('src/a', data('h1', 100))
    ctx.hardlink('src/b', 'src/a')
    img = mk(ctx)
    linked_files(ctx, img)
    ctx.check('nothing else', ['a', 'b'], names(img))


def h003_members(ctx):
    return [ctx.member('a', data=data('h1', 100)), ctx.member('b', 'hardlink', link='a')]


@route('SQUASHFS-INODE-003', 1)
def h003_tar(ctx):
    linked_files(ctx, tar(ctx, 'tar2sqfs', h003_members(ctx)))


@route('SQUASHFS-INODE-003', 2)
def h003_sqfstar(ctx):
    linked_files(ctx, tar(ctx, 'sqfstar', h003_members(ctx), '-force'))


def edit_base(ctx, *options):
    """The field edits' base image, made of what is in src."""
    ctx.run('mksquashfs', 'src', 'base.sqfs', '-noappend', *(options or ('-noI',)))
    return ctx.image('base.sqfs')


@route('SQUASHFS-INODE-004', 0)
def e004(ctx):
    ctx.file('src/a', data('h1', 100))
    ctx.hardlink('src/b', 'src/a')
    img = edit_base(ctx)
    a = linked_files(ctx, img)
    ctx.check('NOI flag', True, img.flag('NOI'))
    img = ctx.edit(img, 0, a, 0)
    a = img.lookup('/a')
    ctx.check('nlink after the edit', 0, a.nlink)
    ctx.check('content after the edit', data('h1', 100), img.content(a))


# ---------------------------------------------------------------- directory nlink

def dirs005(ctx, img, root_nlink):
    r = img.root
    ctx.check('root inode_type', 1, r.inode_type)
    ctx.check('root nlink', root_nlink, r.nlink)
    ctx.check('root entries', ['d1', 'd2', 'f'], names(img))
    for p in ('/d1', '/d2'):
        d = img.lookup(p)
        ctx.check(f'{p}: inode_type', 1, d.inode_type)
        ctx.check(f'{p}: nlink', 2, d.nlink)
    ctx.unchecked('stat and readdir on a mount')


def tree005(ctx):
    ctx.file('src/f', data('f1'))
    ctx.mkdir('src/d1')
    ctx.mkdir('src/d2')


@route('SQUASHFS-INODE-005', 0)
def d005_mk(ctx):
    tree005(ctx)
    dirs005(ctx, mk(ctx), 4)


@route('SQUASHFS-INODE-005', 1)
def d005_gen(ctx):
    tree005(ctx)
    dirs005(ctx, gen_dir(ctx), 5)


@route('SQUASHFS-INODE-005', 2)
def d005_tar(ctx):
    dirs005(ctx, tar(ctx, 'tar2sqfs', [ctx.member('d1', 'dir', mode=0o755), ctx.member('d2', 'dir', mode=0o755),
                                       ctx.member('f', data=data('f1'))]), 5)


@route('SQUASHFS-INODE-006', 0)
def d006_mk(ctx):
    for i in range(300):
        ctx.file(f'src/d/f{i:03d}')
    img = mk(ctx)
    d = img.lookup('/d')
    ctx.need('inode_type', 8, d.inode_type)
    ctx.check('nlink', 2, d.nlink)
    ctx.check('entries', [f'f{i:03d}' for i in range(300)], names(img, '/d'))
    ctx.unchecked('stat and readdir on a mount')


@route('SQUASHFS-INODE-006', 1)
def d006_gen(ctx):
    ctx.file('src/d/a')
    ctx.file('src/d/b')
    ctx.file('map', '# file: d\nuser.k=v\n')
    ctx.choice('/d holds two empty files and gets user.k=v; the how leaves its content and the xattr free')
    img = gen_dir(ctx, '--xattr-file', 'map')
    d = img.lookup('/d')
    ctx.need('inode_type', 8, d.inode_type)
    ctx.check('xattrs of /d', {'user.k': b'v'}, xattrs(img, d))
    ctx.check('entries', ['a', 'b'], names(img, '/d'))
    ctx.check('nlink (2 + entries)', 4, d.nlink)
    ctx.unchecked('stat and readdir on a mount')


def nlink_edit(ctx, value):
    ctx.mkdir('src/d1')
    ctx.file('src/f', data('f'))
    img = edit_base(ctx)
    d = img.lookup('/d1')
    ctx.need('/d1: basic directory', 1, d.inode_type)
    img = ctx.edit(img, 0, d, value)
    d = img.lookup('/d1')
    ctx.check('nlink after the edit', value, d.nlink)
    ctx.check('the listing of /d1 reads', [], names(img, '/d1'))
    ctx.check('the root lists', ['d1', 'f'], names(img))
    ctx.unchecked('stat, readdir and lookup on a mount')


@route('SQUASHFS-INODE-007', 0)
def d007(ctx):
    with ctx.variant('1'):
        nlink_edit(ctx, 1)
    ctx.deviation('variant 0 writes 00000000, as the how says')
    with ctx.variant('0'):
        nlink_edit(ctx, 0)


@route('SQUASHFS-INODE-008', 0)
def d008(ctx):
    nlink_edit(ctx, NONE)


# ---------------------------------------------------------------- inode numbers and entry types

def one_inode(ctx, img):
    ctx.check('superblock inodes', 1, img.sb.inodes)
    ctx.check('root inode_number', 1, img.root.inode_number)
    ctx.check('root lists', [], names(img))
    ctx.unchecked('mount and ls')


@route('SQUASHFS-INODE-009', 0)
def n009_mk(ctx):
    ctx.mkdir('src')
    one_inode(ctx, mk(ctx))


@route('SQUASHFS-INODE-009', 1)
def n009_gen(ctx):
    ctx.mkdir('src')
    one_inode(ctx, gen_dir(ctx))


@route('SQUASHFS-INODE-010', 0)
def n010(ctx):
    for n in 'abc':
        ctx.file(f'src/{n}', data(n))
    ctx.mkdir('src/d')
    img = mk(ctx)
    ctx.check('superblock inodes', 5, img.sb.inodes)
    numbers(ctx, img, {'/a': 1, '/b': 2, '/c': 3, '/d': 4, '/': 5})
    ctx.check('inodes in table order', [1, 2, 3, 4, 5], [i.inode_number for i in img.inodes])


N011 = {'/d/b': 1, '/d/c': 2, '/a': 3, '/d': 4, '/': 5}


@route('SQUASHFS-INODE-011', 0)
def n011_gen(ctx):
    for n in ('a', 'd/b', 'd/c'):
        ctx.file(f'src/{n}', data(n))
    img = gen_dir(ctx)
    ctx.check('superblock inodes', 5, img.sb.inodes)
    numbers(ctx, img, N011)


@route('SQUASHFS-INODE-011', 1)
def n011_tar(ctx):
    img = tar(ctx, 'tar2sqfs', [ctx.member('a', data=data('a')), ctx.member('d', 'dir', mode=0o755),
                                ctx.member('d/b', data=data('d/b')), ctx.member('d/c', data=data('d/c'))])
    ctx.check('superblock inodes', 5, img.sb.inodes)
    numbers(ctx, img, N011)


@route('SQUASHFS-INODE-012', 0)
def n012_append(ctx):
    for n in ('dirA/a', 'dirA/b', 'dirB/c'):
        ctx.file(n, data(n))
    ctx.run('gensquashfs', '-D', 'dirA', 'img.sqfs')
    img = ctx.image('img.sqfs')
    ctx.check('step 1: inodes', 3, img.sb.inodes)
    ctx.check('step 1: root parent_inode', 0, img.root.parent_inode)
    ctx.check('step 1: no export table', None, img.export)
    ctx.run('mksquashfs', 'dirB', 'img.sqfs', '-root-becomes', 'old', '-no-recovery')
    img = ctx.image('img.sqfs')
    ctx.check('superblock inodes', 5, img.sb.inodes)
    ctx.check('root inode_number', 6, img.root.inode_number)
    ctx.check('c inode_number', 5, img.lookup('/c').inode_number)
    ctx.check('all inode numbers (4 unused)', [1, 2, 3, 5, 6], sorted(i.inode_number for i in img.inodes))
    for p, n in (('/old/a', 'dirA/a'), ('/old/b', 'dirA/b'), ('/c', 'dirB/c')):
        ctx.check(f'{p} reads', data(n), img.content(img.lookup(p)))
    ctx.unchecked('stat / on a mount')


def two_files(ctx):
    ctx.file('src/a', data('a'))
    ctx.file('src/b', data('b'))
    img = edit_base(ctx)
    ctx.check('superblock inodes', 3, img.sb.inodes)
    return img


@route('SQUASHFS-INODE-012', 1)
def n012_edit(ctx):
    img = two_files(ctx)
    img = ctx.edit(img, 0, img.lookup('/a'), 1000)
    ctx.check('/a inode_number', 1000, img.lookup('/a').inode_number)
    ctx.check('/a reads', data('a'), img.content(img.lookup('/a')))
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-INODE-013', 0)
def n013(ctx):
    img = two_files(ctx)
    a, b = img.lookup('/a'), img.lookup('/b')
    before = [img.entry(p).number for p in ('/a', '/b')]
    img = ctx.edit(img, 0, b, a.raw(12, 4))
    ctx.check('one inode number', img.lookup('/a').inode_number, img.lookup('/b').inode_number)
    ctx.expect('two inodes, not one', img.lookup('/a').ref != img.lookup('/b').ref, img.lookup('/a').ref)
    ctx.check('entries keep the original numbers', before, [img.entry(p).number for p in ('/a', '/b')])
    for n in 'ab':
        ctx.check(f'/{n} reads', data(n), img.content(img.lookup('/' + n)))
    ctx.unchecked('stat on a mount')


def f12(ctx):
    ctx.file('src/f1.txt', data('f1'))
    ctx.file('src/f2.txt', data('f2'))
    img = edit_base(ctx, *RAW)
    f = img.lookup('/f1.txt')
    ctx.check('the writer numbers f1.txt 1', 1, f.inode_number)
    ctx.check('base header is 16 bytes, inode_number at 12', (12, 4), f.layout['inode_number'])
    return img


def renumber(ctx, value):
    img = f12(ctx)
    img = ctx.edit(img, 0, img.lookup('/f1.txt'), value)
    ctx.check('inode_number', value, img.lookup('/f1.txt').inode_number)
    ctx.check('the directory entry still gives', 1, img.entry('/f1.txt').number)
    ctx.check('content reads', data('f1'), img.content(img.lookup('/f1.txt')))
    ctx.unchecked('stat and readdir on a mount')


@route('SQUASHFS-INODE-014', 0)
def n014(ctx):
    renumber(ctx, NONE)


@route('SQUASHFS-INODE-015', 0)
def n015(ctx):
    renumber(ctx, 99)


@route('SQUASHFS-INODE-016', 0)
def n016(ctx):
    img = f12(ctx)
    e = img.entry('/f1.txt')
    ctx.check('entry type before', 2, e.type)
    img = ctx.edit(img, 0, e, 1)
    ctx.check('entry type', 1, img.entry('/f1.txt').type)
    ctx.check('inode_type keeps 2', 2, img.lookup('/f1.txt').inode_type)
    ctx.check('content reads', data('f1'), img.content(img.lookup('/f1.txt')))
    ctx.unchecked('d_type and stat on a mount')


# ---------------------------------------------------------------- types

def types017(ctx, img):
    ctx.check('superblock inodes', 7, img.sb.inodes)
    ctx.check('one inode of each of types 1..7', list(range(1, 8)), sorted(i.inode_type for i in img.inodes))
    want = {'/': 1, '/f1.txt': 2, '/lnk': 3, '/bd': 4, '/cd': 5, '/ff': 6, '/ss': 7}
    ctx.check('type per path', want, {p: img.lookup(p).inode_type for p in want})
    ctx.check('rdev of bd (8:0), cd (1:3)', [0x800, 0x103], [img.lookup(p).rdev for p in ('/bd', '/cd')])
    ctx.check('lnk target', b'f1.txt', img.lookup('/lnk').symlink)
    ctx.check('f1.txt', data('f1'), img.content(img.lookup('/f1.txt')))
    ctx.unchecked('ls -la on a mount')


@route('SQUASHFS-INODE-017', 0)
def t017_mk(ctx):
    ctx.file('src/f1.txt', data('f1'))
    defs = ['bd b 644 0 0 8 0', 'cd c 644 0 0 1 3', 'ff i 644 0 0 f', 'ss i 644 0 0 s', 'lnk s 777 0 0 f1.txt']
    types017(ctx, mk(ctx, '-no-xattrs', *[a for d in defs for a in ('-p', d)]))


@route('SQUASHFS-INODE-017', 1)
def t017_gen(ctx):
    ctx.file('f1.txt', data('f1'))
    types017(ctx, gen_list(ctx, [
        'dir / 755 0 0', 'file f1.txt 644 0 0', 'slink lnk 777 0 0 f1.txt', 'nod bd 644 0 0 b 8 0',
        'nod cd 644 0 0 c 1 3', 'pipe ff 644 0 0', 'sock ss 644 0 0']))


T018 = {'d': ('user.k', 8), 'f1.txt': ('user.k', 9), 'lnk': ('security.k', 10), 'bd': ('security.k', 11),
        'cd': ('security.k', 12), 'ff': ('security.k', 13), 'ss': ('security.k', 14)}


def types018(ctx, img):
    ctx.check('superblock inodes', 8, img.sb.inodes)
    ctx.check('the root stays basic', 1, img.root.inode_type)
    ctx.check('type per name', {n: t for n, (_, t) in T018.items()}, {n: img.lookup('/' + n).inode_type for n in T018})
    ctx.check('xattrs per name', {n: {k: b'v'} for n, (k, _) in T018.items()},
              {n: xattrs(img, img.lookup('/' + n)) for n in T018})
    ctx.unchecked('ls and getfattr on a mount')


@route('SQUASHFS-INODE-018', 0)
def t018_mk(ctx):
    ctx.mkdir('src/d')
    ctx.file('src/f1.txt', data('f1'))
    ctx.symlink('src/lnk', 'f1.txt')
    defs = ['bd b 644 0 0 8 0', 'cd c 644 0 0 1 3', 'ff i 644 0 0 f', 'ss i 644 0 0 s']
    defs += [f'{n} x {k}=v' for n, (k, _) in T018.items()]
    types018(ctx, mk(ctx, *[a for d in defs for a in ('-p', d)]))


@route('SQUASHFS-INODE-018', 1)
def t018_gen(ctx):
    ctx.file('f1.txt', data('f1'))
    ctx.file('map', ''.join(f'# file: {n}\n{k}=v\n\n' for n, (k, _) in T018.items()))
    types018(ctx, gen_list(ctx, [
        'dir d 755 0 0', 'file f1.txt 644 0 0', 'slink lnk 777 0 0 f1.txt', 'nod bd 644 0 0 b 8 0',
        'nod cd 644 0 0 c 1 3', 'pipe ff 644 0 0', 'sock ss 644 0 0'], '--xattr-file', 'map'))


def mixed019(ctx, img):
    plain, tagged = img.lookup('/plain.txt'), img.lookup('/tagged.txt')
    ctx.check('plain.txt: inode_type', 2, plain.inode_type)
    ctx.check('tagged.txt: inode_type', 9, tagged.inode_type)
    ctx.check('tagged.txt: xattr index', 0, getattr(tagged, 'xattr', None))
    ctx.check('tagged.txt: xattrs', {'user.k': b'v'}, xattrs(img, tagged))
    h = linked_files(ctx, img, '/h1.txt', '/h2.txt')
    ctx.check('h1/h2: xattr index', NONE, h.xattr)
    ctx.check('file inodes', [2, 9, 9], sorted(i.inode_type for i in img.inodes if i.inode_type in (2, 9)))
    ctx.check('xattr_ids', 1, img.xattrs.header.xattr_ids if img.xattrs else 0)
    ctx.check('superblock inodes', 4, img.sb.inodes)
    for p, n in (('/plain.txt', 'plain'), ('/tagged.txt', 'tagged'), ('/h1.txt', 'h1')):
        ctx.check(f'{p} reads', data(n), img.content(img.lookup(p)))


def files019(ctx):
    for n in ('plain', 'tagged', 'h1'):
        ctx.file(f'src/{n}.txt', data(n))


@route('SQUASHFS-INODE-019', 0)
def t019_mk(ctx):
    files019(ctx)
    ctx.attrs('src/tagged.txt', xattrs={'user.k': 'v'})
    ctx.hardlink('src/h2.txt', 'src/h1.txt')
    mixed019(ctx, mk(ctx))


@route('SQUASHFS-INODE-019', 1)
def t019_gen(ctx):
    files019(ctx)
    ctx.file('list', 'file plain.txt 0644 0 0\nfile tagged.txt 0644 0 0\nfile h1.txt 0644 0 0\nlink h2.txt 0 0 0 h1.txt\n')
    ctx.file('map', '# file: tagged.txt\nuser.k=v\n')
    ctx.run('gensquashfs', '-F', 'list', '-A', 'map', '--pack-dir', 'src', 'out.sqfs')
    mixed019(ctx, ctx.image())


# ---------------------------------------------------------------- placement in the inode table

def target(i, n):
    return f't{i:03d}' + '-' * (n - 4)


def links_mk(ctx, count, length, *options):
    for i in range(count):
        ctx.symlink(f'src/l{i:03d}', target(i, length))
    return mk(ctx, *options)


def links_gen(ctx, count, length):
    return gen_list(ctx, [f'slink l{i:03d} 777 0 0 {target(i, length)}' for i in range(count)])


def links(ctx, img, count, length):
    """The symlinks l000.. at stream offsets (24 + length) * k, and the root after them."""
    k = 24 + length
    ctx.check('superblock inodes', count + 1, img.sb.inodes)
    inodes = [img.lookup(f'/l{i:03d}') for i in range(count)]
    ctx.check('symlink record sizes', {k}, {i.nbytes for i in inodes})
    ctx.check('symlink stream offsets', [k * i for i in range(count)], [i.soff for i in inodes])
    ctx.check('targets', [target(i, length).encode() for i in range(count)], [i.symlink for i in inodes])
    ctx.check('root stream offset', k * count, img.root.soff)
    ctx.check('root is a basic directory', 1, img.root.inode_type)
    ctx.check('entries listed', count, len(img.dir(img.root).entries))
    return inodes


def root_ref(ctx, img, offset, writer_compresses):
    """The root lies at `offset` of the second metadata block."""
    start = img.inode_table.blocks[1].start
    ctx.check('root reference (block, offset)', (start, offset), (img.sb.root_inode >> 16, img.sb.root_inode & 0xFFFF))
    ctx.check('payload of inode block 0', 8192, len(img.inode_table.blocks[0].data))
    if writer_compresses:
        ctx.note('gensquashfs compresses the inode table: the stored block start is not the number of the -noI route')
    else:
        ctx.check('block start of the second inode block', 8194, start)
        ctx.check('header of inode block 0', 0xA000, img.inode_table.blocks[0].hdr)


def straddle020(ctx, img, gen):
    n = links(ctx, img, 150, 50)
    ctx.check('record size 74', 74, n[0].nbytes)
    ctx.check('starts of l109, l110, l111', [8066, 8140, 8214], [n[i].soff for i in (109, 110, 111)])
    ctx.check('l110 fixed fields end', 8164, n[110].soff + n[110].layout['symlink'][0])
    ctx.check('l110 target end', 8214, n[110].soff + n[110].nbytes)
    ctx.check('l110 target bytes in block 0 and 1', (28, 22), (8192 - 8164, 8214 - 8192))
    ctx.check('the 150 symlinks end at', 11100, img.root.soff)
    ctx.check('root inode size', 32, img.root.nbytes)
    d = img.dir(img.root)
    ctx.check('directory headers', [111, 39], [len(h.entries) for h in d.headers])
    ctx.check('entry sizes', {12}, {e.nbytes for e in d.entries})
    ctx.check('listing bytes', 1824, d.length)
    root_ref(ctx, img, 2908, gen)
    if not gen:
        ctx.check('root_inode', 0x20020B5C, img.sb.root_inode)
    ctx.unchecked('readlink on a mount')


@route('SQUASHFS-INODE-020', 0)
def p020_mk(ctx):
    straddle020(ctx, links_mk(ctx, 150, 50, '-noI'), False)


@route('SQUASHFS-INODE-020', 1)
def p020_gen(ctx):
    straddle020(ctx, links_gen(ctx, 150, 50), True)


def header021(ctx, img, gen):
    n = links(ctx, img, 130, 41)
    ctx.check('record size 65', 65, n[0].nbytes)
    ctx.check('l126 starts at', 8190, n[126].soff)
    ctx.check('only k = 126 has its base header split', [126], [i for i, x in enumerate(n) if x.soff % 8192 > 8176])
    ctx.check('the symlinks end (root offset)', 8450, img.root.soff)
    ctx.check('the stream ends at', 8482, img.inode_table.length)
    root_ref(ctx, img, 258, gen)
    if not gen:
        ctx.check('root_inode', 0x20020102, img.sb.root_inode)
    ctx.unchecked('readlink on a mount')


@route('SQUASHFS-INODE-021', 0)
def p021_mk(ctx):
    header021(ctx, links_mk(ctx, 130, 41, '-noI'), False)


@route('SQUASHFS-INODE-021', 1)
def p021_gen(ctx):
    header021(ctx, links_gen(ctx, 130, 41), True)


def offset022(ctx, img, gen):
    n = links(ctx, img, 128, 40)
    ctx.check('record size 64', 64, n[0].nbytes)
    ctx.check('the root starts at stream position', 8192, img.root.soff)
    root_ref(ctx, img, 0, gen)
    if not gen:
        ctx.check('root_inode', 0x20020000, img.sb.root_inode)
        ctx.check('root_inode is at superblock offset 32, 8 bytes', (32, 8), img.sb.layout['root_inode'])
    ctx.unchecked('ls on a mount')


@route('SQUASHFS-INODE-022', 0)
def p022_mk(ctx):
    offset022(ctx, links_mk(ctx, 128, 40, '-noI'), False)


@route('SQUASHFS-INODE-022', 1)
def p022_gen(ctx):
    offset022(ctx, links_gen(ctx, 128, 40), True)


# ----------------------------------------------------------------

def three(ctx, img):
    a = linked_files(ctx, img, '/a.txt', '/b.txt')
    c = img.lookup('/c.txt')
    ctx.check('c.txt: basic file', 2, c.inode_type)
    ctx.check('a.txt reads', data('a'), img.content(a))
    ctx.check('c.txt reads', data('c'), img.content(c))
    return a, c


def files023(ctx):
    ctx.file('src/a.txt', data('a'))
    ctx.hardlink('src/b.txt', 'src/a.txt')
    ctx.file('src/c.txt', data('c'))


def members023(ctx):
    return [ctx.member('a.txt', data=data('a')), ctx.member('b.txt', 'hardlink', link='a.txt'),
            ctx.member('c.txt', data=data('c'))]


def numbered023(ctx, img):
    three(ctx, img)
    ctx.check('superblock inodes', 3, img.sb.inodes)
    numbers(ctx, img, {'/a.txt': 1, '/b.txt': 1, '/c.txt': 2, '/': 3})


@route('SQUASHFS-INODE-023', 0)
def h023_mk(ctx):
    files023(ctx)
    numbered023(ctx, mk(ctx))


@route('SQUASHFS-INODE-023', 1)
def h023_sqfstar(ctx):
    img = tar(ctx, 'sqfstar', members023(ctx))
    three(ctx, img)


def ng024(ctx, img):
    a, _ = three(ctx, img)
    ctx.check('a/b: xattr index', NONE, a.xattr)


@route('SQUASHFS-INODE-024', 0)
def h024_tar(ctx):
    ng024(ctx, tar(ctx, 'tar2sqfs', members023(ctx)))


@route('SQUASHFS-INODE-024', 1)
def h024_gen(ctx):
    ctx.file('a.txt', data('a'))
    ctx.file('c.txt', data('c'))
    ng024(ctx, gen_list(ctx, ['file a.txt 644 0 0', 'link b.txt 0 0 0 a.txt', 'file c.txt 644 0 0']))


def nlink025(ctx, img):
    ctx.check('root nlink', 5, img.root.nlink)
    ctx.check('/d nlink', 2, img.lookup('/d').nlink)
    ctx.check('root entries', ['d', 'f1.txt', 'f2.txt'], names(img))
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-INODE-025', 0)
def d025_gen(ctx):
    ctx.mkdir('src/d')
    ctx.file('src/f1.txt', data('f1'))
    ctx.file('src/f2.txt', data('f2'))
    nlink025(ctx, gen_dir(ctx))


@route('SQUASHFS-INODE-025', 1)
def d025_tar(ctx):
    nlink025(ctx, tar(ctx, 'tar2sqfs', [ctx.member('d', 'dir', mode=0o755), ctx.member('f1.txt', data=data('f1')),
                                        ctx.member('f2.txt', data=data('f2'))]))


def lnk026(ctx, img):
    s = img.lookup('/lnk')
    ctx.check('inode_type', 3, s.inode_type)
    ctx.check('nlink', 1, s.nlink)
    ctx.check('target', b'f1.txt', s.symlink)
    ctx.unchecked('readlink and stat on a mount')


@route('SQUASHFS-INODE-026', 0)
def l026_gen(ctx):
    ctx.file('f1.txt', data('f1'))
    lnk026(ctx, gen_list(ctx, ['file f1.txt 644 0 0', 'slink lnk 777 0 0 f1.txt']))


@route('SQUASHFS-INODE-026', 1)
def l026_tar(ctx):
    lnk026(ctx, tar(ctx, 'tar2sqfs', [ctx.member('f1.txt', data=data('f1')),
                                      ctx.member('lnk', 'symlink', link='f1.txt', mode=0o777)]))


# ---------------------------------------------------------------- modes

def mode_is(ctx, img, path, mode, content=None):
    f = img.lookup(path)
    ctx.check(f'{path}: stored mode', oct(mode), oct(f.mode))
    ctx.check(f'{path}: inode_type', 2, f.inode_type)
    if content is not None:
        ctx.check(f'{path}: size and content', content, img.content(f))


def mode027(ctx, writer):
    ctx.file('src/f', data('f'), mode=0o644)
    mode_is(ctx, writer(ctx), '/f', 0x01A4, data('f'))
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-INODE-027', 0)
def m027_mk(ctx):
    mode027(ctx, mk)


@route('SQUASHFS-INODE-027', 1)
def m027_gen(ctx):
    mode027(ctx, gen_dir)


@route('SQUASHFS-INODE-028', 0)
def m028_mk(ctx):
    ctx.file('src/f', data('f'), mode=0)
    mode_is(ctx, mk(ctx), '/f', 0, data('f'))
    ctx.unchecked('EACCES for an ordinary user on a mount')


def mode_edit(ctx, path, mode, expect):
    ctx.file('src' + path, data('f'))
    img = edit_base(ctx, *RAW)
    img = ctx.edit(img, 0, img.lookup(path), mode)
    mode_is(ctx, img, path, expect, data('f'))
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-INODE-028', 1)
def m028_edit(ctx):
    mode_edit(ctx, '/f', 0, 0)


@route('SQUASHFS-INODE-029', 0)
def m029_mk(ctx):
    ctx.file('src/f', data('f'), mode=0o7777)
    mode_is(ctx, mk(ctx), '/f', 0x0FFF, data('f'))
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-INODE-029', 1)
def m029_edit(ctx):
    mode_edit(ctx, '/f', 0x0FFF, 0o7777)


SPECIAL = (('04000 setuid', 'suid', 0o4000), ('02000 setgid', 'sgid', 0o2000), ('01000 sticky', 'sticky', 0o1000))


@route('SQUASHFS-INODE-030', 0)
def m030_mk(ctx):
    for _, n, mode in SPECIAL:
        ctx.file('src/' + n, data(n), mode=mode)
    img = mk(ctx)
    for _, n, mode in SPECIAL:
        mode_is(ctx, img, '/' + n, mode, data(n))
    ctx.choice('one image holds all three variant values')
    ctx.unchecked('stat on a mount')


@route('SQUASHFS-INODE-030', 1)
def m030_edit(ctx):
    for value, _, mode in SPECIAL:
        if mode != 0o4000:
            ctx.deviation(f'variant {value} writes mode {mode:#06x}, as the how says')
        with ctx.variant(value):
            mode_edit(ctx, '/suid', mode, mode)


def modes031(ctx, img):
    want = {'/f': (2, 0o644), '/d': (1, 0o755), '/l': (3, 0o777), '/p': (6, 0o644)}
    ctx.check('type and mode per object', want,
              {p: (img.lookup(p).inode_type, img.lookup(p).mode) for p in want})
    ctx.check('inodes with a mode of 010000 or more', [], [i.mode for i in img.inodes if i.mode >= 0o10000])
    ctx.unchecked('mount')


@route('SQUASHFS-INODE-031', 0)
def m031_gen(ctx):
    ctx.file('src/f', data('f'))
    ctx.mkdir('src/d')
    ctx.symlink('src/l', 'f')
    ctx.node('src/p', 'fifo')
    modes031(ctx, gen_dir(ctx))


@route('SQUASHFS-INODE-031', 1)
def m031_tar(ctx):
    modes031(ctx, tar(ctx, 'tar2sqfs', [ctx.member('f', data=data('f')), ctx.member('d', 'dir', mode=0o755),
                                        ctx.member('l', 'symlink', link='f', mode=0o777), ctx.member('p', 'fifo')]))


def link033(ctx, img):
    s = img.lookup('/l')
    ctx.check('inode_type', 3, s.inode_type)
    ctx.check('stored mode', 0x01FF, s.mode)
    ctx.check('target', b'target', s.symlink)
    ctx.unchecked('stat and readlink on a mount')


@route('SQUASHFS-INODE-032', 0)
def m033_mk(ctx):
    ctx.symlink('src/l', 'target')
    link033(ctx, mk(ctx))


@route('SQUASHFS-INODE-032', 1)
def m033_sqfstar(ctx):
    ctx.choice('the tar header gives the symlink mode 0644')
    link033(ctx, tar(ctx, 'sqfstar', [ctx.member('l', 'symlink', link='target', mode=0o644)]))


@route('SQUASHFS-INODE-032', 2)
def m033_gen(ctx):
    link033(ctx, gen_list(ctx, ['slink /l 0777 0 0 target']))


# ----------------------------------------------------------------

@route('SQUASHFS-INODE-033', 0)
def r034(ctx):
    for n in ('dirA/a', 'dirA/b', 'dirB/c'):
        ctx.file(n, data(n))
    ctx.run('mksquashfs', 'dirA', 'img.sqfs', '-noappend')
    img = ctx.image('img.sqfs')
    ctx.check('step 1: a, b, root', [1, 2, 3], [img.lookup(p).inode_number for p in ('/a', '/b', '/')])
    ctx.run('mksquashfs', 'dirB', 'img.sqfs', '-no-recovery')
    img = ctx.image('img.sqfs')
    ctx.check('superblock inodes', 4, img.sb.inodes)
    numbers(ctx, img, {'/a': 1, '/b': 2, '/c': 4, '/': 3})
    ctx.need('an export table', True, img.export is not None)
    ctx.check('export entries', 4, len(img.export.entries))
    ctx.check('export entry of number 3 names the root', img.sb.root_inode, img.export.entries[2].ref)
    for p, n in (('/a', 'dirA/a'), ('/b', 'dirA/b'), ('/c', 'dirB/c')):
        ctx.check(f'{p} reads', data(n), img.content(img.lookup(p)))


@route('SQUASHFS-INODE-034', 0)
def r035_mk(ctx):
    ctx.file('src/f', data('f'))
    img = mk(ctx)
    ctx.check('root parent_inode is the next free number', img.sb.inodes + 1, img.root.parent_inode)


@route('SQUASHFS-INODE-034', 1)
def r035_gen(ctx):
    ctx.file('src/f', data('f'))
    ctx.check('root parent_inode', 0, gen_dir(ctx).root.parent_inode)


@route('SQUASHFS-INODE-034', 2)
def r035_edit(ctx):
    ctx.file('src/f', data('f'))
    img = edit_base(ctx, *RAW)
    img = ctx.edit(img, 0, img.root, 0)
    ctx.check('root parent_inode', 0, img.root.parent_inode)
    ctx.check('the root lists', ['f'], names(img))
    ctx.check('f reads', data('f'), img.content(img.lookup('/f')))


@route('SQUASHFS-INODE-035', 0)
def r036(ctx):
    ctx.node('src/p', 'fifo')
    img = edit_base(ctx, *RAW)
    p = img.lookup('/p')
    ctx.check('inode_type', 6, p.inode_type)
    ctx.check('record size', 20, p.nbytes)
    img = ctx.edit(img, 0, p, NONE)
    ctx.check('nlink', NONE, img.lookup('/p').nlink)
    ctx.unchecked('stat on a mount')


def packed037(ctx, img):
    want = {'a': (3, 0), 'b': (4, 25), 'c': (5, 49), 'd': (6, 73), 'e': (7, 93)}
    ctx.check('root entries', list(want), names(img))
    ctx.check('type and stream offset per name', want,
              {n: (img.lookup('/' + n).inode_type, img.lookup('/' + n).soff) for n in want})
    ctx.check('record sizes', [25, 24, 24, 20, 20], [img.lookup('/' + n).nbytes for n in want])
    ctx.check('root stream offset', 113, img.root.soff)
    ctx.check('rdev of b (1:1), c (1:2)', [0x101, 0x102], [img.lookup(p).rdev for p in ('/b', '/c')])
    ctx.check('target of a', b't', img.lookup('/a').symlink)
    ctx.unchecked('stat and readlink on a mount')


@route('SQUASHFS-INODE-036', 0)
def p037_mk(ctx):
    ctx.symlink('src/a', 't')
    defs = ['b b 644 0 0 1 1', 'c c 644 0 0 1 2', 'd i 644 0 0 f', 'e i 644 0 0 s']
    packed037(ctx, mk(ctx, *[a for d in defs for a in ('-p', d)]))


@route('SQUASHFS-INODE-036', 1)
def p037_gen(ctx):
    packed037(ctx, gen_list(ctx, ['slink a 777 0 0 t', 'nod b 644 0 0 b 1 1', 'nod c 644 0 0 c 1 2',
                                  'pipe d 644 0 0', 'sock e 644 0 0']))


def syms(ctx):
    for i in range(400):
        ctx.symlink(f'src/sym{i:03d}', 't')


def split038(ctx, img):
    n = [img.lookup(f'/sym{i:03d}') for i in range(400)]
    ctx.check('record sizes', {25}, {x.nbytes for x in n})
    ctx.check('stream offsets', [25 * i for i in range(400)], [x.soff for x in n])
    ctx.check('sym327 starts at', 8175, n[327].soff)
    ctx.check('bytes of sym327 in block 0 and 1', (17, 8), (8192 - n[327].soff, n[327].soff + n[327].nbytes - 8192))
    ctx.check('sym328 starts at 8 in block 1', 8200, n[328].soff)
    ctx.check('target of sym327', b't', n[327].symlink)
    ctx.check('root follows the symlinks', 10000, img.root.soff)
    d = img.dir(img.root)
    ctx.check('entries', 400, len(d.entries))
    ctx.check('extended directory inode', 8, img.root.inode_type)
    ctx.expect('the listing is about 5.6 KB, under 8192', 5500 < d.length < 8192, d.length)
    ctx.unchecked('readlink on a mount')
    return d


@route('SQUASHFS-INODE-037', 0)
def p038_mk(ctx):
    syms(ctx)
    img = mk(ctx)
    split038(ctx, img)
    ctx.check('i_count', 0, getattr(img.root, 'i_count', None))


@route('SQUASHFS-INODE-037', 1)
def p038_gen(ctx):
    syms(ctx)
    img = gen_dir(ctx)
    d = split038(ctx, img)
    ctx.check('one index entry per directory header', len(d.headers), getattr(img.root, 'i_count', None))


@route('SQUASHFS-INODE-038', 0)
def x039(ctx):
    ctx.file('src/f', data('inode049'))
    ctx.hardlink('src/f2', 'src/f')
    img = mk(ctx)
    f = linked_files(ctx, img, '/f', '/f2')
    ctx.check('xattr word', NONE, f.xattr)
    ctx.check('no xattrs', [], img.xattr_list(f))
    ctx.check('content', data('inode049'), img.content(f))


@route('SQUASHFS-INODE-039', 0)
def x040(ctx):
    for n in 'abc':
        ctx.file('src/' + n, data(n), xattrs={'user.k': 'value-' + n})
    img = mk(ctx)
    f = {n: img.lookup('/' + n) for n in 'abc'}
    ctx.need('all extended files', [9, 9, 9], [f[n].inode_type for n in 'abc'])
    ctx.check('xattr_ids', 3, img.xattrs.header.xattr_ids)
    ctx.check('indexes in use, 0 and xattr_ids - 1 among them', [0, 1, 2], sorted(x.xattr for x in f.values()))
    for n in 'abc':
        ctx.check(f'{n}: its own value', {'user.k': ('value-' + n).encode()}, xattrs(img, f[n]))
    ctx.unchecked('getfattr on a mount')


not_checkable('SQUASHFS-INODE-040', 0, 'special tool build',
              'gensquashfs 0.6.1 is not installed; only squashfs-tools-ng 1.3.2 is, and 0.6.1 would have to be built')
