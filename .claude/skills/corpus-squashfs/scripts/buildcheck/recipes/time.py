"""SQUASHFS-TIME: inode mtimes and the superblock's mkfs_time."""
import struct

from buildcheck import route

CLOCK = 1700000000


def nodes(img):
    return {p.decode(): i for p, i in img.walk()}


def mtime(ctx, img, path, value):
    """The record at `path` holds `value`, a u32 at offset 8."""
    ino = img.lookup(path)
    ctx.check(f'{path}: mtime is 4 bytes at offset 8', (8, 4), ino.layout['mtime'])
    ctx.check(f'{path}: mtime', value, ino.mtime)
    ctx.check(f'{path}: mtime bytes', struct.pack('<I', value).hex(), ino.raw(8, 4).hex())
    return ino


def every(ctx, img, value, paths=None):
    all_ = nodes(img)
    if paths:
        ctx.check('the objects of the tree', sorted(paths), sorted(all_))
    bad = [(p, i.mtime) for p, i in all_.items() if i.mtime != value]
    ctx.check(f'objects whose mtime is not {value}', [], bad)


def mounted(ctx):
    ctx.unchecked('what the mounted reader reports (atime = ctime = mtime)')


def tree_file(ctx, value, **kw):
    ctx.file('src/f.txt', 'f\n', mtime=value, **kw)


def tar_file(ctx, value, **kw):
    ctx.tar('in.tar', [ctx.member('f.txt', data='f\n', mtime=value, **kw)])


def mksquashfs(ctx, *extra):
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *extra)
    return ctx.image()


# ---- one value in f.txt

def from_tree(ctx, value):
    tree_file(ctx, value)
    img = mksquashfs(ctx)
    mtime(ctx, img, '/f.txt', value)
    mounted(ctx)


def from_tar(ctx, tool, value, stored=None):
    tar_file(ctx, value)
    args = ('-force',) if tool == 'sqfstar' else ()
    r = ctx.run(tool, *args, 'out.sqfs', stdin='in.tar')
    mtime(ctx, ctx.image(), '/f.txt', value if stored is None else stored)
    mounted(ctx)
    return r


def by_edit(ctx, value):
    tree_file(ctx, 1000000000)
    img = mksquashfs(ctx, '-noI')
    img = ctx.edit(img, 0, img.lookup('/f.txt'), value)
    mtime(ctx, img, '/f.txt', value)
    mounted(ctx)


@route('SQUASHFS-VAL-INODE-012', 0)
def zero_mksquashfs(ctx):
    from_tree(ctx, 0)
    ctx.file('src2/f.txt', 'f\n', mtime=-86400)
    r = ctx.run('mksquashfs', 'src2', 'old.sqfs', '-noappend')
    mtime(ctx, ctx.image('old.sqfs'), '/f.txt', 0)
    ctx.expect('a warning about the time before 1970', '1970' in r.text, r.tail)


@route('SQUASHFS-VAL-INODE-012', 1)
def zero_gensquashfs(ctx):
    tree_file(ctx, CLOCK)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    every(ctx, img, 0, ['/', '/f.txt'])
    mtime(ctx, img, '/f.txt', 0)
    mounted(ctx)


@route('SQUASHFS-VAL-INODE-012', 2)
def zero_tar2sqfs(ctx):
    ctx.tar('in.tar', [ctx.member('f.txt', data='f\n', mtime=0), ctx.member('old.txt', data='o\n', mtime=-86400)])
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    mtime(ctx, img, '/f.txt', 0)
    mtime(ctx, img, '/old.txt', 0)
    mounted(ctx)


@route('SQUASHFS-VAL-INODE-012', 3)
def zero_sqfstar(ctx):
    r = from_tar(ctx, 'sqfstar', -86400, 0)
    ctx.check('the warning is given once', 1, r.text.count('File has timestamp before the epoch'))


@route('SQUASHFS-VAL-INODE-012', 4)
def zero_edit(ctx):
    by_edit(ctx, 0)


@route('SQUASHFS-VAL-INODE-013', 0)
def typical_mksquashfs(ctx):
    from_tree(ctx, CLOCK)


@route('SQUASHFS-VAL-INODE-013', 1)
def typical_gensquashfs(ctx):
    tree_file(ctx, CLOCK)
    ctx.run('gensquashfs', '-D', 'src', '--keep-time', 'out.sqfs')
    mtime(ctx, ctx.image(), '/f.txt', CLOCK)
    mounted(ctx)


@route('SQUASHFS-VAL-INODE-013', 2)
def typical_tar2sqfs(ctx):
    from_tar(ctx, 'tar2sqfs', CLOCK)


@route('SQUASHFS-VAL-INODE-013', 3)
def typical_sqfstar(ctx):
    from_tar(ctx, 'sqfstar', CLOCK)


@route('SQUASHFS-VAL-INODE-013', 4)
def typical_edit(ctx):
    by_edit(ctx, CLOCK)


@route('SQUASHFS-VAL-INODE-014', 0)
def u32max_mksquashfs(ctx):
    from_tree(ctx, 0xFFFFFFFF)


@route('SQUASHFS-VAL-INODE-014', 1)
def u32max_tar2sqfs(ctx):
    from_tar(ctx, 'tar2sqfs', 4294967296, 0xFFFFFFFF)


@route('SQUASHFS-VAL-INODE-014', 2)
def u32max_edit(ctx):
    by_edit(ctx, 0xFFFFFFFF)
