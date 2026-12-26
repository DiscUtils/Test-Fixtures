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


def empty(ctx, *defs, extra=()):
    ctx.mkdir('src')
    args = [a for d in defs for a in ('-p', d)]
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *extra, *args)
    return ctx.image()


def pack(ctx, lines, *extra):
    ctx.file('list', ''.join(x + '\n' for x in lines))
    ctx.run('gensquashfs', '-F', 'list', *extra, 'out.sqfs')
    return ctx.image()


def pack_dir(ctx, lines):
    ctx.file('src/r', 'r\n')
    ctx.choice('the -D directory holds one file r')
    return pack(ctx, lines, '-D', 'src')


def tar_to(ctx, tool, members, *args):
    ctx.tar('in.tar', members)
    ctx.run(tool, *args, 'out.sqfs', stdin='in.tar')
    return ctx.image()


# ---- one device, one number

def pseudo(ctx, kind, major, minor, word):
    dev(ctx, one_file(ctx, f'dev1 {kind} 644 0 0 {major} {minor}'), '/dev1', kind, major, minor, word)


@route('SQUASHFS-DEV-001', 0)
def block_mksquashfs(ctx):
    pseudo(ctx, 'b', 8, 0, 0x800)


@route('SQUASHFS-DEV-001', 1)
def block_gensquashfs(ctx):
    dev(ctx, pack_dir(ctx, ['nod /dev1 0644 0 0 b 8 0']), '/dev1', 'b', 8, 0, 0x800)


@route('SQUASHFS-DEV-002', 0)
def char_mksquashfs(ctx):
    pseudo(ctx, 'c', 1, 3, 0x103)


@route('SQUASHFS-DEV-002', 1)
def char_gensquashfs(ctx):
    dev(ctx, pack_dir(ctx, ['nod /dev1 0644 0 0 c 1 3']), '/dev1', 'c', 1, 3, 0x103)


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


@route('SQUASHFS-DEV-007', 0)
def old_encoding(ctx):
    pseudo(ctx, 'b', 255, 255, 0xFFFF)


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


# ---- tools-ng

def ng_pair(ctx, img, mode):
    dev(ctx, img, '/sda', 'b', 8, 0, 0x800, mode=mode)
    dev(ctx, img, '/ttyS0', 'c', 4, 64, 0x440, mode=mode)


@route('SQUASHFS-DEV-011', 0)
def ng_gensquashfs(ctx):
    ng_pair(ctx, pack(ctx, ['nod sda 600 0 0 b 8 0', 'nod ttyS0 600 0 0 c 4 64']), 0o600)


@route('SQUASHFS-DEV-011', 1)
def ng_tar2sqfs(ctx):
    img = tar_to(ctx, 'tar2sqfs', [ctx.member('sda', 'block', major=8, minor=0, mode=0o600),
                                   ctx.member('ttyS0', 'char', major=4, minor=64, mode=0o600)])
    ng_pair(ctx, img, 0o600)


# ---- field edits on a -noI base

def c3_base(ctx):
    img = empty(ctx, 'c3 c 600 0 0 1 3', extra=('-noI',))
    ctx.check('inodes: the device and the root', 2, len(img.inodes))
    c3 = img.lookup('/c3')
    ctx.check('the device is at inode stream offset 0', 0, c3.soff)
    ctx.check('its 24 bytes', 24, c3.nbytes)
    ctx.check('the base word', 0x103, c3.rdev)
    return img, c3


def c3_edit(ctx, value, major, minor, word):
    img, c3 = c3_base(ctx)
    img = ctx.edit(img, 0, c3, bytes.fromhex(value))
    dev(ctx, img, '/c3', 'c', major, minor, word, mode=0o600)


@route('SQUASHFS-DEV-012', 0)
def minor_255(ctx):
    dev(ctx, empty(ctx, 'c255 c 600 0 0 1 255'), '/c255', 'c', 1, 255, 0x1FF, mode=0o600)


@route('SQUASHFS-DEV-012', 1)
def minor_255_edit(ctx):
    c3_edit(ctx, 'ff010000', 1, 255, 0x1FF)


@route('SQUASHFS-DEV-013', 0)
def largest(ctx):
    dev(ctx, empty(ctx, 'cmax c 600 0 0 4095 1048575'), '/cmax', 'c', 4095, 1048575, 0xFFFFFFFF, mode=0o600)


@route('SQUASHFS-DEV-013', 1)
def largest_edit(ctx):
    c3_edit(ctx, 'ffffffff', 4095, 1048575, 0xFFFFFFFF)


@route('SQUASHFS-DEV-014', 0)
def truncated_edit(ctx):
    c3_edit(ctx, '05010000', 1, 5, 0x105)


@route('SQUASHFS-DEV-014', 1)
def truncated_tar2sqfs(ctx):
    img = tar_to(ctx, 'tar2sqfs', [ctx.member('c3', 'char', major=4097, minor=1048581, mode=0o600)])
    dev(ctx, img, '/c3', 'c', 1, 5, 0x105, mode=0o600)


# ----

def header_numbers(ctx, tool, *args):
    img = tar_to(ctx, tool, [ctx.member('c', 'char', major=8, minor=300)], *args)
    dev(ctx, img, '/c', 'c', 8, 300, 0x10082C)


@route('SQUASHFS-DEV-015', 0)
def tar_sqfstar(ctx):
    header_numbers(ctx, 'sqfstar', '-force')


@route('SQUASHFS-DEV-015', 1)
def tar_tar2sqfs(ctx):
    header_numbers(ctx, 'tar2sqfs')


@route('SQUASHFS-DEV-016', 0)
def ng_large(ctx):
    img = pack(ctx, ['nod big 600 0 0 c 300 700', 'nod wide 600 0 0 b 256 5'])
    dev(ctx, img, '/big', 'c', 300, 700, 0x00212CBC, mode=0o600)
    dev(ctx, img, '/wide', 'b', 256, 5, 0x00010005, mode=0o600)


@route('SQUASHFS-DEV-017', 0)
def kinds(ctx):
    img = empty(ctx, 'bdev b 660 0 0 8 0', 'cdev c 660 0 0 1 3')
    dev(ctx, img, '/bdev', 'b', 8, 0, 0x800, mode=0o660)
    dev(ctx, img, '/cdev', 'c', 1, 3, 0x103, mode=0o660)
    ctx.check('the mode words', [0x1B0, 0x1B0], [img.lookup(p).mode for p in ('/bdev', '/cdev')])


@route('SQUASHFS-DEV-017', 1)
def kinds_edit(ctx):
    img = empty(ctx, 'bdev b 660 0 0 8 0', 'cdev c 660 0 0 1 3', extra=('-noI',))
    b, c = img.lookup('/bdev'), img.lookup('/cdev')
    ctx.check('bdev: stream offset, type, size', (0, 4, 24), (b.soff, b.inode_type, b.nbytes))
    ctx.check('cdev: stream offset, type', (24, 5), (c.soff, c.inode_type))
    img = ctx.edit(img, 0, c, bytes.fromhex('0400'))
    dev(ctx, img, '/cdev', 'b', 1, 3, 0x103, mode=0o660)
    dev(ctx, img, '/bdev', 'b', 8, 0, 0x800, mode=0o660)
    ctx.note(f'directory entry type of /cdev after the edit: {img.entry("/cdev").type}')


# ----

def pair(ctx, img):
    a = dev(ctx, img, '/bdev', 'b', 8, 0, 0x800, mode=0o660)
    b = dev(ctx, img, '/cdev', 'c', 4, 64, 0x440, mode=0o600)
    t = [e.id for e in img.ids.entries]
    ctx.check('bdev uid, gid', (0, 6), (t[a.uid], t[a.guid]))
    ctx.check('cdev uid, gid', (0, 0), (t[b.uid], t[b.guid]))


DEFS = ('bdev b 660 0 6 8 0', 'cdev c 600 0 0 4 64')


@route('SQUASHFS-DEV-018', 0)
def defs_mksquashfs(ctx):
    pair(ctx, empty(ctx, *DEFS))


@route('SQUASHFS-DEV-018', 1)
def defs_sqfstar(ctx):
    ctx.run('tar', 'cf', 'empty.tar', '-T', '/dev/null')
    ctx.run('sqfstar', '-force', '-p', DEFS[0], '-p', DEFS[1], 'out.sqfs', stdin='empty.tar')
    pair(ctx, ctx.image())
