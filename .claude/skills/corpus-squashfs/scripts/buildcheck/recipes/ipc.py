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


@route('SQUASHFS-IPC-001', 0)
def fifo_tree(ctx):
    ctx.node('src/f', 'fifo', mode=0o644)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    img = ctx.image()
    ctx.check('the tree holds only f', [b'f'], img.dir(img.root).names)
    ipc(ctx, img, '/f', 'fifo')


@route('SQUASHFS-IPC-001', 1)
def fifo_pseudo(ctx):
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-p', 'f i 644 0 0 f')
    ipc(ctx, ctx.image(), '/f', 'fifo')


@route('SQUASHFS-IPC-001', 2)
def fifo_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member('f', 'fifo')])
    ctx.run('sqfstar', 'out.sqfs', stdin='in.tar')
    ipc(ctx, ctx.image(), '/f', 'fifo')


@route('SQUASHFS-IPC-001', 3)
def fifo_gensquashfs(ctx):
    ctx.file('list', 'pipe /f 0644 0 0\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    ipc(ctx, ctx.image(), '/f', 'fifo')


@route('SQUASHFS-IPC-001', 4)
def fifo_tar2sqfs(ctx):
    ctx.tar('in.tar', [ctx.member('f', 'fifo')])
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    ipc(ctx, ctx.image(), '/f', 'fifo')


@route('SQUASHFS-IPC-002', 0)
def socket_tree(ctx):
    ctx.node('src/s', 'socket', mode=0o644)
    ctx.choice('the socket is made with mknod, mode 0644')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    ipc(ctx, ctx.image(), '/s', 'socket')


@route('SQUASHFS-IPC-002', 1)
def socket_pseudo(ctx):
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-p', 's i 644 0 0 s')
    ipc(ctx, ctx.image(), '/s', 'socket')


@route('SQUASHFS-IPC-002', 2)
def socket_sqfstar(ctx):
    ctx.tar('empty.tar', [])
    ctx.run('sqfstar', '-p', 's i 644 0 0 s', 'out.sqfs', stdin='empty.tar')
    ipc(ctx, ctx.image(), '/s', 'socket')


@route('SQUASHFS-IPC-002', 3)
def socket_gensquashfs(ctx):
    ctx.file('list', 'sock /s 0644 0 0\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    ipc(ctx, ctx.image(), '/s', 'socket')


def linked(ctx, img):
    a, b = ipc(ctx, img, '/f', 'fifo', nlink=2), ipc(ctx, img, '/g', 'fifo', nlink=2)
    ctx.check('both names share one inode', a.ref, b.ref)
    ctx.check('both names have one inode number', a.inode_number, b.inode_number)
    ctx.check('entry inode numbers', [a.inode_number] * 2, [img.entry(p).number for p in ('/f', '/g')])


@route('SQUASHFS-IPC-003', 0)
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


@route('SQUASHFS-IPC-003', 1)
def nlink_sqfstar(ctx):
    nlink_tar(ctx, 'sqfstar')


@route('SQUASHFS-IPC-003', 2)
def nlink_tar2sqfs(ctx):
    nlink_tar(ctx, 'tar2sqfs')


def extended(ctx, kind, *command):
    name = {'fifo': 'f', 'socket': 's'}[kind]
    ctx.node(f'src/{name}', kind, xattrs={} if '-xattrs-add' in command else {'trusted.k': 'v'})
    ctx.run(*command)
    ipc(ctx, ctx.image(), f'/{name}', kind, xattr={'trusted.k': b'v'})


@route('SQUASHFS-IPC-004', 0)
def lfifo_tree(ctx):
    extended(ctx, 'fifo', 'mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs')


@route('SQUASHFS-IPC-004', 1)
def lfifo_added(ctx):
    extended(ctx, 'fifo', 'mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs-add', 'trusted.k=v')


@route('SQUASHFS-IPC-004', 2)
def lfifo_gensquashfs(ctx):
    extended(ctx, 'fifo', 'gensquashfs', '-D', 'src', '--keep-xattr', 'out.sqfs')


@route('SQUASHFS-IPC-005', 0)
def lsocket_tree(ctx):
    extended(ctx, 'socket', 'mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs')


@route('SQUASHFS-IPC-005', 1)
def lsocket_gensquashfs(ctx):
    extended(ctx, 'socket', 'gensquashfs', '-D', 'src', '--keep-xattr', 'out.sqfs')


MODES = (0o600, 0o644, 0o666)


@route('SQUASHFS-IPC-006', 0)
def mode_mksquashfs(ctx):
    for mode in MODES:
        with ctx.variant(f'{mode:04o}'):
            ctx.node('src/f', 'fifo', mode=mode)
            ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
            ino = ipc(ctx, ctx.image(), '/f', 'fifo', mode=mode)
            ctx.check('mode is a u16 at offset 2', (2, 2), ino.layout['mode'])


@route('SQUASHFS-IPC-006', 1)
def mode_gensquashfs(ctx):
    for mode in MODES:
        with ctx.variant(f'{mode:04o}'):
            ctx.file('list', f'pipe /f {mode:04o} 0 0\n')
            ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
            ino = ipc(ctx, ctx.image(), '/f', 'fifo', mode=mode)
            ctx.check('mode is a u16 at offset 2', (2, 2), ino.layout['mode'])


@route('SQUASHFS-IPC-007', 0)
def nlink_zero(ctx):
    ctx.node('src/f', 'fifo', mode=0o644)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI', '-noD', '-noF', '-noX')
    img = ctx.image()
    f = ipc(ctx, img, '/f', 'fifo')
    ctx.check('inode_table_start', 96, img.sb.inode_table_start)
    ctx.check('the fifo is inode 1', 1, f.inode_number)
    ctx.check('the root inode is last', img.inodes[-1].soff, img.root.soff)
    ctx.check('stream offset of the fifo record', 0, f.soff)
    ctx.check('stored byte of nlink', 114, f.byte_pos(16))
    img = ctx.edit(img, 0, f, 0)
    ipc(ctx, img, '/f', 'fifo', nlink=0)
