"""SQUASHFS-TIME: inode mtimes and the superblock's mkfs_time."""
import os
import struct
import time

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


def current(ctx, img):
    ctx.expect('superblock mkfs_time is the current time', abs(img.sb.mkfs_time - time.time()) < 3600, img.sb.mkfs_time)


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


@route('SQUASHFS-TIME-001', 0)
def zero_mksquashfs(ctx):
    from_tree(ctx, 0)
    ctx.file('src2/f.txt', 'f\n', mtime=-86400)
    r = ctx.run('mksquashfs', 'src2', 'old.sqfs', '-noappend')
    mtime(ctx, ctx.image('old.sqfs'), '/f.txt', 0)
    ctx.expect('a warning about the time before 1970', '1970' in r.text, r.tail)


@route('SQUASHFS-TIME-001', 1)
def zero_gensquashfs(ctx):
    tree_file(ctx, CLOCK)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    every(ctx, img, 0, ['/', '/f.txt'])
    mtime(ctx, img, '/f.txt', 0)
    mounted(ctx)


@route('SQUASHFS-TIME-001', 2)
def zero_tar2sqfs(ctx):
    ctx.tar('in.tar', [ctx.member('f.txt', data='f\n', mtime=0), ctx.member('old.txt', data='o\n', mtime=-86400)])
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    mtime(ctx, img, '/f.txt', 0)
    mtime(ctx, img, '/old.txt', 0)
    mounted(ctx)


@route('SQUASHFS-TIME-001', 3)
def zero_sqfstar(ctx):
    r = from_tar(ctx, 'sqfstar', -86400, 0)
    ctx.check('the warning is given once', 1, r.text.count('File has timestamp before the epoch'))


@route('SQUASHFS-TIME-001', 4)
def zero_edit(ctx):
    by_edit(ctx, 0)


@route('SQUASHFS-TIME-002', 0)
def typical_mksquashfs(ctx):
    from_tree(ctx, CLOCK)


@route('SQUASHFS-TIME-002', 1)
def typical_gensquashfs(ctx):
    tree_file(ctx, CLOCK)
    ctx.run('gensquashfs', '-D', 'src', '--keep-time', 'out.sqfs')
    mtime(ctx, ctx.image(), '/f.txt', CLOCK)
    mounted(ctx)


@route('SQUASHFS-TIME-002', 2)
def typical_tar2sqfs(ctx):
    from_tar(ctx, 'tar2sqfs', CLOCK)


@route('SQUASHFS-TIME-002', 3)
def typical_sqfstar(ctx):
    from_tar(ctx, 'sqfstar', CLOCK)


@route('SQUASHFS-TIME-002', 4)
def typical_edit(ctx):
    by_edit(ctx, CLOCK)


@route('SQUASHFS-TIME-003', 0)
def s32max_mksquashfs(ctx):
    from_tree(ctx, 0x7FFFFFFF)


@route('SQUASHFS-TIME-003', 1)
def s32max_tar2sqfs(ctx):
    from_tar(ctx, 'tar2sqfs', 0x7FFFFFFF)


@route('SQUASHFS-TIME-003', 2)
def s32max_sqfstar(ctx):
    from_tar(ctx, 'sqfstar', 0x7FFFFFFF)


@route('SQUASHFS-TIME-003', 3)
def s32max_edit(ctx):
    by_edit(ctx, 0x7FFFFFFF)


@route('SQUASHFS-TIME-004', 0)
def over_mksquashfs(ctx):
    from_tree(ctx, 0x80000000)


@route('SQUASHFS-TIME-004', 1)
def over_tar2sqfs(ctx):
    from_tar(ctx, 'tar2sqfs', 0x80000000)


@route('SQUASHFS-TIME-004', 2)
def over_sqfstar(ctx):
    from_tar(ctx, 'sqfstar', 0x80000000)


@route('SQUASHFS-TIME-004', 3)
def over_edit(ctx):
    by_edit(ctx, 0x80000000)


@route('SQUASHFS-TIME-005', 0)
def u32max_mksquashfs(ctx):
    from_tree(ctx, 0xFFFFFFFF)


@route('SQUASHFS-TIME-005', 1)
def u32max_tar2sqfs(ctx):
    from_tar(ctx, 'tar2sqfs', 4294967296, 0xFFFFFFFF)


@route('SQUASHFS-TIME-005', 2)
def u32max_edit(ctx):
    by_edit(ctx, 0xFFFFFFFF)


# ---- each inode kind

@route('SQUASHFS-TIME-006', 0)
def kinds(ctx):
    ctx.file('src/file', 'x\n', mtime=CLOCK + 1)
    ctx.mkdir('src/dir', mtime=CLOCK + 2)
    ctx.symlink('src/link', 'file', mtime=CLOCK + 3)
    ctx.node('src/fifo', 'fifo', mtime=CLOCK + 4)
    ctx.choice('socket s (time 1700000005) and char device dev 1:3 (time 1700000006) as pseudo I and C definitions')
    img = mksquashfs(ctx, '-p', f'sock I {CLOCK + 5} 644 0 0 s', '-p', f'dev C {CLOCK + 6} 644 0 0 1 3')
    want = {'/file': (2, CLOCK + 1), '/dir': (1, CLOCK + 2), '/link': (3, CLOCK + 3), '/fifo': (6, CLOCK + 4),
            '/sock': (7, CLOCK + 5), '/dev': (5, CLOCK + 6)}
    for p, (kind, t) in want.items():
        ino = mtime(ctx, img, p, t)
        ctx.check(f'{p}: inode type', kind, ino.inode_type)
    ctx.check('six distinct values', 6, len({img.lookup(p).mtime for p in want}))
    mounted(ctx)


# ---- one forced mtime

def several(ctx):
    ctx.file('src/f.txt', 'f\n', mtime=1500000001)
    ctx.file('src/d/g.txt', 'g\n', mtime=1500000002)
    ctx.attrs('src/d', mtime=1500000003)
    ctx.attrs('src', mtime=1500000004)


def several_tar(ctx):
    ctx.tar('in.tar', [ctx.member('f.txt', data='f\n', mtime=1500000001), ctx.member('d', 'dir', mode=0o755, mtime=1500000003),
                       ctx.member('d/g.txt', data='g\n', mtime=1500000002)])


SEVERAL = ['/', '/d', '/d/g.txt', '/f.txt']


@route('SQUASHFS-TIME-007', 0)
def forced_inode_time(ctx):
    several(ctx)
    img = mksquashfs(ctx, '-inode-time', str(CLOCK))
    every(ctx, img, CLOCK, SEVERAL)
    current(ctx, img)
    mounted(ctx)


@route('SQUASHFS-TIME-007', 1)
def forced_all_time(ctx):
    several(ctx)
    img = mksquashfs(ctx, '-all-time', str(CLOCK))
    every(ctx, img, CLOCK, SEVERAL)
    ctx.note(f'-all-time: superblock mkfs_time is {img.sb.mkfs_time}')
    mounted(ctx)


@route('SQUASHFS-TIME-007', 2)
def forced_sqfstar(ctx):
    several_tar(ctx)
    ctx.run('sqfstar', '-force', '-all-time', str(CLOCK), 'out.sqfs', stdin='in.tar')
    every(ctx, ctx.image(), CLOCK, SEVERAL)
    mounted(ctx)


@route('SQUASHFS-TIME-007', 3)
def forced_gensquashfs(ctx):
    several(ctx)
    ctx.run('gensquashfs', '-D', 'src', '--defaults', f'mtime={CLOCK}', 'out.sqfs')
    img = ctx.image()
    every(ctx, img, CLOCK, SEVERAL)
    ctx.check('superblock modification_time', CLOCK, img.sb.mkfs_time)
    mounted(ctx)


@route('SQUASHFS-TIME-007', 4)
def forced_tar2sqfs(ctx):
    several_tar(ctx)
    ctx.run('tar2sqfs', '--no-keep-time', '--defaults', f'mtime={CLOCK}', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    every(ctx, img, CLOCK, SEVERAL)
    ctx.note(f'tar2sqfs: superblock modification_time is {img.sb.mkfs_time}')
    mounted(ctx)


@route('SQUASHFS-TIME-007', 5)
def forced_edit(ctx):
    several(ctx)
    img = mksquashfs(ctx, '-noI')
    for k, path in enumerate(['/f.txt', '/d/g.txt', '/d', '/']):
        img = ctx.edit(img, k, img.lookup(path), CLOCK)
    every(ctx, img, CLOCK, SEVERAL)
    mounted(ctx)


# ---- ceiling from SOURCE_DATE_EPOCH

EPOCH = {'SOURCE_DATE_EPOCH': str(CLOCK)}


def ceiling(ctx, img):
    mtime(ctx, img, '/a.txt', 1600000000)
    mtime(ctx, img, '/b.txt', CLOCK)
    ctx.check("a.txt's bytes", '00105e5f', img.lookup('/a.txt').raw(8, 4).hex())
    ctx.check('superblock mkfs_time', CLOCK, img.sb.mkfs_time)
    mounted(ctx)


@route('SQUASHFS-TIME-008', 0)
def ceiling_mksquashfs(ctx):
    ctx.file('src/a.txt', 'a\n', mtime=1600000000)
    ctx.file('src/b.txt', 'b\n', mtime=1800000000)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', env=EPOCH)
    ceiling(ctx, ctx.image())


@route('SQUASHFS-TIME-008', 1)
def ceiling_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member('a.txt', data='a\n', mtime=1600000000), ctx.member('b.txt', data='b\n', mtime=1800000000)])
    ctx.run('sqfstar', '-force', 'out.sqfs', stdin='in.tar', env=EPOCH)
    ceiling(ctx, ctx.image())


@route('SQUASHFS-TIME-008', 2)
def ceiling_repro(ctx):
    ctx.file('src/a.txt', 'a\n', mtime=1600000000)
    ctx.file('src/b.txt', 'b\n', mtime=1800000000)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-repro-time', CLOCK)
    ceiling(ctx, ctx.image())


@route('SQUASHFS-TIME-008', 3)
def ceiling_repro_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member('a.txt', data='a\n', mtime=1600000000), ctx.member('b.txt', data='b\n', mtime=1800000000)])
    ctx.run('sqfstar', '-repro-time', CLOCK, 'out.sqfs', stdin='in.tar')
    ceiling(ctx, ctx.image())


# ---- only mtime is stored

@route('SQUASHFS-TIME-009', 0)
def only_mtime(ctx):
    tree_file(ctx, CLOCK)
    os.utime(ctx.path('src/f.txt'), (1500000000, CLOCK))
    img = mksquashfs(ctx)
    ino = mtime(ctx, img, '/f.txt', CLOCK)
    ctx.check('the common base: field offsets', [(0, 2), (2, 2), (4, 2), (6, 2), (8, 4), (12, 4)],
              [ino.layout[k] for k in ('inode_type', 'mode', 'uid', 'guid', 'mtime', 'inode_number')])
    table = b''.join(b.data for b in img.inode_table.blocks)
    ctx.expect('the atime 1500000000 is nowhere in the inode table', struct.pack('<I', 1500000000) not in table)
    ctx.unchecked('stat on a mount shows 1700000000 for Access, Modify and Change')


# ---- mkfs_time apart from the inode mtimes

def apart(ctx, img, root=None):
    ctx.check('superblock mkfs_time, 4 bytes at offset 8', (8, 4), img.sb.layout['mkfs_time'])
    ctx.check('superblock mkfs_time', 1000000000, img.sb.mkfs_time)
    ctx.check('mkfs_time bytes', '00ca9a3b', img.raw(8, 4).hex())
    mtime(ctx, img, '/f.txt', CLOCK)
    if root:
        mtime(ctx, img, '/', root)
    mounted(ctx)


@route('SQUASHFS-TIME-010', 0)
def apart_mksquashfs(ctx):
    tree_file(ctx, 1500000000)
    apart(ctx, mksquashfs(ctx, '-mkfs-time', '1000000000', '-inode-time', str(CLOCK)), CLOCK)


@route('SQUASHFS-TIME-010', 1)
def apart_gensquashfs(ctx):
    tree_file(ctx, CLOCK)
    ctx.run('gensquashfs', '-D', 'src', '--keep-time', '--defaults', 'mtime=1000000000', 'out.sqfs')
    apart(ctx, ctx.image(), 1000000000)


@route('SQUASHFS-TIME-010', 2)
def apart_edit(ctx):
    tree_file(ctx, CLOCK)
    img = mksquashfs(ctx)
    img = ctx.edit(img, 0, img.sb, 1000000000)
    apart(ctx, img)


# ---- mtime 1

@route('SQUASHFS-TIME-011', 0)
def one_mksquashfs(ctx):
    several(ctx)
    img = mksquashfs(ctx, '-all-time', '1')
    every(ctx, img, 1, SEVERAL)
    current(ctx, img)
    mounted(ctx)


@route('SQUASHFS-TIME-011', 1)
def one_gensquashfs(ctx):
    several(ctx)
    ctx.run('gensquashfs', '--defaults', 'mtime=1', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    every(ctx, img, 1, SEVERAL)
    ctx.check('superblock time', 1, img.sb.mkfs_time)
    mounted(ctx)


@route('SQUASHFS-TIME-011', 2)
def one_edit(ctx):
    ctx.file('src/f')
    img = mksquashfs(ctx, '-noI')
    f = img.lookup('/f')
    ctx.check('f is inode 1', 1, f.inode_number)
    ctx.check('its reference: block 0 offset 0', (0, 0), f.ref)
    ctx.check('the root inode is last', img.inodes[-1].soff, img.root.soff)
    ctx.check('stored byte = inode_table_start + 2 + 8', img.sb.inode_table_start + 10, f.byte_pos(8))
    ctx.check('inode_number at 12', (12, 4), f.layout['inode_number'])
    img = ctx.edit(img, 0, f, bytes.fromhex('01000000'))
    mtime(ctx, img, '/f', 1)
    mounted(ctx)
