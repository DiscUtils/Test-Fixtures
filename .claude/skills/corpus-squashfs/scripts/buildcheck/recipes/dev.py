"""SQUASHFS-DEV: block and character device inodes."""
import re
import stat

from buildcheck import route

NUMBER = {'b': 4, 'c': 5}


def decode(word):
    """new_decode_dev: (major, minor) of a stored rdev word."""
    return (word & 0xfff00) >> 8, (word & 0xff) | ((word >> 12) & 0xfff00)


def dev(ctx, img, path, kind, major, minor, word, nlink=1, mode=0o644, xattr=None, lists=True):
    """The device record at `path`: basic, or extended when `xattr` names its {full name: value}."""
    ino = img.lookup(path)
    basic = NUMBER[kind]
    ctx.need(f'{path}: inode type', basic + (7 if xattr else 0), ino.inode_type)
    ctx.check(f'{path}: record size', 28 if xattr else 24, ino.nbytes)
    ctx.check(f'{path}: nlink is a u32 at offset 16', (16, 4), ino.layout['nlink'])
    ctx.check(f'{path}: rdev is a u32 at offset 20', (20, 4), ino.layout['rdev'])
    ctx.check(f'{path}: nlink', nlink, ino.nlink)
    ctx.check(f'{path}: rdev word', hex(word), hex(ino.rdev))
    ctx.check(f'{path}: major:minor the reader decodes', (major, minor), decode(ino.rdev))
    ctx.check(f'{path}: mode word, permission bits only', oct(mode), oct(ino.mode))
    if xattr:
        ctx.check(f'{path}: xattr index is a u32 at offset 24', (24, 4), ino.layout['xattr'])
        ctx.check(f'{path}: xattr index', 0, ino.xattr)
        ctx.need(f'{path}: an xattr table is written', True, img.xattrs is not None)
        ctx.check(f'{path}: superblock NO_XATTRS', False, img.flag('NO_XATTR'))
        ctx.check(f'{path}: xattrs', xattr, {e.full.decode(): e.value for e in img.xattr_list(ino)})
    if lists:
        listed(ctx, path, kind, major, minor, mode)
    ctx.unchecked('what the mounted reader shows (stat)')
    return ino


def listed(ctx, path, kind, major, minor, mode):
    """The type letter and permissions unsquashfs prints; its numbers only where it decodes them as the kernel does (below)."""
    lines = ctx.run('unsquashfs', '-ll', 'out.sqfs').text.splitlines()
    want = kind + stat.filemode(mode)[1:]
    line = next((x for x in lines if x.startswith(want) and x.endswith('squashfs-root' + path)), None)
    ctx.expect(f'{path}: unsquashfs lists it as {want}', line is not None, lines)
    if line is None:
        return
    # unsquashfs.c prints (rdev >> 8), (rdev & 0xff): no record states that output
    if major < 4096 and minor < 256:
        ctx.expect(f'{path}: unsquashfs prints {major},{minor}', re.search(rf'\s{major},\s*{minor}\s', line), line)
    else:
        ctx.note(f'unsquashfs -ll prints {" ".join(line.split()[2:-3])} for {major}:{minor}')


def one_file(ctx, *defs, extra=()):
    ctx.file('src/r', 'r\n')
    args = [a for d in defs for a in ('-p', d)]
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *extra, *args)
    return ctx.image()


def pack(ctx, lines, *extra):
    ctx.file('list', ''.join(x + '\n' for x in lines))
    ctx.run('gensquashfs', '-F', 'list', *extra, 'out.sqfs')
    return ctx.image()


# ---- one device, one number

def pseudo(ctx, kind, major, minor, word):
    dev(ctx, one_file(ctx, f'dev1 {kind} 644 0 0 {major} {minor}'), '/dev1', kind, major, minor, word)


@route('SQUASHFS-DEV-003', 0)
def zero(ctx):
    pseudo(ctx, 'c', 0, 0, 0)


@route('SQUASHFS-DEV-004', 0)
def high_minor(ctx):
    pseudo(ctx, 'b', 8, 300, 0x10082C)


@route('SQUASHFS-DEV-005', 0)
def high_major(ctx):
    pseudo(ctx, 'c', 300, 5, 0x12C05)


@route('SQUASHFS-DEV-006', 0)
def all_ones(ctx):
    pseudo(ctx, 'b', 4095, 1048575, 0xFFFFFFFF)


# ---- nlink 2

def one_link(ctx, img):
    dev(ctx, img, '/dev1', 'b', 8, 0, 0x800)


def two_links(ctx, img):
    a = dev(ctx, img, '/dev1', 'b', 8, 0, 0x800, nlink=2)
    b = dev(ctx, img, '/dev2', 'b', 8, 0, 0x800, nlink=2)
    ctx.check('both names share one inode', a.ref, b.ref)


@route('SQUASHFS-DEV-008', 0)
def links_mksquashfs(ctx):
    with ctx.variant('1'):
        one_link(ctx, one_file(ctx, 'dev1 b 644 0 0 8 0'))
    with ctx.variant('2'):
        two_links(ctx, one_file(ctx, 'dev1 b 644 0 0 8 0', 'dev2 L dev1'))


@route('SQUASHFS-DEV-008', 1)
def links_gensquashfs(ctx):
    with ctx.variant('1'):
        one_link(ctx, pack(ctx, ['nod /dev1 0644 0 0 b 8 0']))
    with ctx.variant('2'):
        two_links(ctx, pack(ctx, ['nod /dev1 0644 0 0 b 8 0', 'link /dev2 0 0 0 /dev1']))


@route('SQUASHFS-DEV-008', 2)
def links_edit(ctx):
    with ctx.variant('2'):      # the only value the edit describes
        img = one_file(ctx, 'dev1 b 644 0 0 8 0', extra=('-noI',))
        img = ctx.edit(img, 0, img.lookup('/dev1'), 2)
        dev(ctx, img, '/dev1', 'b', 8, 0, 0x800, nlink=2)


# ---- extended

XATTR = {'trusted.k': b'v'}


@route('SQUASHFS-DEV-009', 0)
def lblock_mksquashfs(ctx):
    img = one_file(ctx, 'dev1 b 644 0 0 8 0', 'dev1 x trusted.k=v')
    dev(ctx, img, '/dev1', 'b', 8, 0, 0x800, xattr=XATTR)


@route('SQUASHFS-DEV-009', 1)
def lblock_gensquashfs(ctx):
    ctx.file('map', '# file: /dev1\ntrusted.k=v\n')
    img = pack(ctx, ['nod /dev1 0644 0 0 b 8 0'], '-A', 'map')
    dev(ctx, img, '/dev1', 'b', 8, 0, 0x800, xattr=XATTR)


def cdev_source(ctx):
    ctx.node('src/cdev', 'char', 1, 3, mode=0o644, xattrs={'trusted.k': 'v'})


@route('SQUASHFS-DEV-010', 0)
def lchar_mksquashfs(ctx):
    cdev_source(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs')
    dev(ctx, ctx.image(), '/cdev', 'c', 1, 3, 0x103, xattr=XATTR)


@route('SQUASHFS-DEV-010', 1)
def lchar_gensquashfs(ctx):
    cdev_source(ctx)
    ctx.run('gensquashfs', '--pack-dir', 'src', '--keep-xattr', 'out.sqfs')
    dev(ctx, ctx.image(), '/cdev', 'c', 1, 3, 0x103, xattr=XATTR)
