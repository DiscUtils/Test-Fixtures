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


@route('SQUASHFS-INODE-008', 0)
def d008(ctx):
    nlink_edit(ctx, NONE)


# ---------------------------------------------------------------- inode numbers and entry types


def two_files(ctx):
    ctx.file('src/a', data('a'))
    ctx.file('src/b', data('b'))
    img = edit_base(ctx)
    ctx.check('superblock inodes', 3, img.sb.inodes)
    return img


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


# ---------------------------------------------------------------- modes

def mode_is(ctx, img, path, mode, content=None):
    f = img.lookup(path)
    ctx.check(f'{path}: stored mode', oct(mode), oct(f.mode))
    ctx.check(f'{path}: inode_type', 2, f.inode_type)
    if content is not None:
        ctx.check(f'{path}: size and content', content, img.content(f))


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
