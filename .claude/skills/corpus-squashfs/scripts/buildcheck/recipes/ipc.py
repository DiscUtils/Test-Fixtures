"""SQUASHFS-IPC: fifo and socket inodes."""
import stat

from buildcheck import route


def ipc(ctx, img, path, kind, nlink=1, mode=0o644, xattr=None):
    """Check the record at `path`: kind 'fifo' or 'socket'; basic, or extended when `xattr` names its {full name: value}."""
    ino = img.lookup(path)
    basic = {'fifo': 6, 'socket': 7}[kind]
    ctx.need(f'{path}: inode_type', basic + (7 if xattr else 0), ino.inode_type)
    ctx.check(f'{path}: record size', 24 if xattr else 20, ino.nbytes)
    ctx.check(f'{path}: nlink is a u32 at offset 16', (16, 4), ino.layout['nlink'])
    ctx.check(f'{path}: nlink', nlink, ino.nlink)
    ctx.check(f'{path}: mode field, permission bits only', oct(mode), oct(ino.mode))
    ctx.check(f'{path}: the record has an rdev', False, hasattr(ino, 'rdev'))
    ctx.check(f'{path}: directory entry type', basic, img.entry(path).type)
    if xattr:
        ctx.check(f'{path}: xattr index is a u32 at offset 20', (20, 4), ino.layout['xattr'])
        ctx.expect(f'{path}: an xattr table is written', img.xattrs is not None)
        ctx.check(f'{path}: xattrs', xattr, {e.full.decode(): e.value for e in img.xattr_list(ino)})
    else:
        ctx.check(f'{path}: the record has an xattr index', False, hasattr(ino, 'xattr'))
    letter = {'fifo': 'p', 'socket': 's'}[kind]
    listing = ctx.run('unsquashfs', '-ll', 'out.sqfs').text.splitlines()
    want = letter + stat.filemode(mode)[1:]
    ctx.expect(f'{path}: unsquashfs lists it as {want}',
               any(x.startswith(want) and x.endswith('squashfs-root' + path) for x in listing), listing)
    ctx.unchecked('what the mounted reader shows (stat, rdev 0)')
    return ino


def linked(ctx, img):
    a, b = ipc(ctx, img, '/f', 'fifo', nlink=2), ipc(ctx, img, '/g', 'fifo', nlink=2)
    ctx.check('both names share one inode', a.ref, b.ref)
    ctx.check('both names have one inode number', a.inode_number, b.inode_number)
    ctx.check('entry inode numbers', [a.inode_number] * 2, [img.entry(p).number for p in ('/f', '/g')])


@route('SQUASHFS-VAL-SPECIAL-006', 0)
def nlink_mksquashfs(ctx):
    with ctx.variant('1'):
        ctx.node('src/f', 'fifo')
        ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
        ipc(ctx, ctx.image(), '/f', 'fifo', nlink=1)
    with ctx.variant('2'):
        ctx.node('src/f', 'fifo')
        ctx.hardlink('src/g', 'src/f')
        ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
        linked(ctx, ctx.image())


def nlink_tar(ctx, tool):
    with ctx.variant('2'):          # the only value these routes describe
        ctx.tar('in.tar', [ctx.member('f', 'fifo'), ctx.member('g', 'hardlink', link='f')])
        ctx.run(tool, 'out.sqfs', stdin='in.tar')
        linked(ctx, ctx.image())


@route('SQUASHFS-VAL-SPECIAL-006', 1)
def nlink_sqfstar(ctx):
    nlink_tar(ctx, 'sqfstar')


@route('SQUASHFS-VAL-SPECIAL-006', 2)
def nlink_tar2sqfs(ctx):
    nlink_tar(ctx, 'tar2sqfs')


def extended(ctx, kind, *command):
    name = {'fifo': 'f', 'socket': 's'}[kind]
    ctx.node(f'src/{name}', kind, xattrs={} if '-xattrs-add' in command else {'trusted.k': 'v'})
    ctx.run(*command)
    ipc(ctx, ctx.image(), f'/{name}', kind, xattr={'trusted.k': b'v'})


@route('SQUASHFS-VAL-SPECIAL-007', 0)
def lfifo_tree(ctx):
    extended(ctx, 'fifo', 'mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs')


@route('SQUASHFS-VAL-SPECIAL-007', 1)
def lfifo_added(ctx):
    extended(ctx, 'fifo', 'mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs-add', 'trusted.k=v')


@route('SQUASHFS-VAL-SPECIAL-007', 2)
def lfifo_gensquashfs(ctx):
    extended(ctx, 'fifo', 'gensquashfs', '-D', 'src', '--keep-xattr', 'out.sqfs')


@route('SQUASHFS-VAL-SPECIAL-008', 0)
def lsocket_tree(ctx):
    extended(ctx, 'socket', 'mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs')


@route('SQUASHFS-VAL-SPECIAL-008', 1)
def lsocket_gensquashfs(ctx):
    extended(ctx, 'socket', 'gensquashfs', '-D', 'src', '--keep-xattr', 'out.sqfs')
