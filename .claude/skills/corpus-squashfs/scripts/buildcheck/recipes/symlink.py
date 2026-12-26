"""SQUASHFS-SYMLINK: basic and extended symlink inodes."""
import os

from buildcheck import route

ABC = 'abcdefghijklmnopqrstuvwxyz'


def az(n):
    """n characters of a repeating a..z pattern."""
    return (ABC * (n // 26 + 1))[:n]


def symlink(ctx, img, path, target, nlink=1, xattr=None, mode=0o777):
    """Check the inode at `path`: basic (3), or extended (10) when `xattr` names its {full name: value}."""
    target = os.fsencode(target)
    ino = img.lookup(path)
    ext = xattr is not None
    ctx.need(f'{path}: inode_type', 10 if ext else 3, ino.inode_type)
    ctx.check(f'{path}: symlink_size (offset, size)', (20, 4), ino.layout['symlink_size'])
    ctx.check(f'{path}: symlink_size', len(target), ino.symlink_size)
    ctx.check(f'{path}: target bytes at 24, no NUL', target, ino.symlink)
    if target:
        ctx.check(f'{path}: target offset', 24, ino.layout['symlink'][0])
    ctx.check(f'{path}: inode record size', 24 + len(target) + (4 if ext else 0), ino.nbytes)
    ctx.check(f'{path}: nlink (offset, size)', (16, 4), ino.layout['nlink'])
    ctx.check(f'{path}: nlink', nlink, ino.nlink)
    ctx.check(f'{path}: mode field', oct(mode), oct(ino.mode))
    ctx.check(f'{path}: directory entry type', 3, img.entry(path).type)
    if ext:
        ctx.check(f'{path}: xattr word at 24 + symlink_size', (24 + len(target), 4), ino.layout['xattr'])
        ctx.need(f'{path}: an xattr id table is written', True, img.xattrs is not None)
        ctx.check(f'{path}: xattrs', xattr, {e.full.decode(): e.value for e in img.xattr_list(ino)})
    ctx.unchecked('readlink and stat on a mount')
    return ino


# ---------------------------------------------------------------- one link, four writers

def mk(ctx, target, name='link'):
    ctx.symlink(f'src/{name}', target)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')


def star(ctx, target, *opts, fmt='pax', mode=0o777, name='link'):
    ctx.tar('in.tar', [ctx.member(name, 'symlink', link=target, mode=mode)], fmt)
    ctx.run('sqfstar', *opts, 'out.sqfs', stdin='in.tar')


def gen(ctx, target, name='link'):
    ctx.file('list', f'slink /{name} 0777 0 0 {target}\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')


def t2s(ctx, target, fmt='pax', name='link'):
    ctx.tar('in.tar', [ctx.member(name, 'symlink', link=target, mode=0o777)], fmt)
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')


def plain(case, target, size, star_force=True, odd=False, extra=None):
    """Routes 0..3 = mksquashfs, sqfstar, gensquashfs, tar2sqfs of one record."""
    def verify(ctx):
        img = ctx.image()
        ctx.check('the record number: target length', size, len(os.fsencode(target)))
        ino = symlink(ctx, img, '/link', target)
        if extra:
            extra(ctx, img, ino)

    @route(case, 0)
    def r0(ctx):
        mk(ctx, target)
        verify(ctx)

    @route(case, 1)
    def r1(ctx):
        # mode 0644 in the tar, to see that sqfstar forces 0777 as the how says
        ctx.choice('tar member mode 0644 for sqfstar, which forces 0777')
        if star_force:
            star(ctx, target, '-force', mode=0o644)
        else:
            star(ctx, target, mode=0o644)
        verify(ctx)

    @route(case, 2)
    def r2(ctx):
        gen(ctx, target)
        verify(ctx)

    @route(case, 3)
    def r3(ctx):
        t2s(ctx, target)
        verify(ctx)


def odd_next(ctx, img, ino):
    nxt = img.inodes[img.inodes.index(ino) + 1]
    ctx.check('the next inode starts right after, at an odd stream offset', (ino.soff + 25, 1),
              (nxt.soff, nxt.soff % 2))


plain('SQUASHFS-SYMLINK-001', 'target', 6)
plain('SQUASHFS-SYMLINK-002', '/usr/lib/target', 15)
plain('SQUASHFS-SYMLINK-003', 'a', 1, extra=odd_next)
plain('SQUASHFS-SYMLINK-005', 'a' * 4095, 4095)
plain('SQUASHFS-SYMLINK-007', '../missing/../x', 15, star_force=False)
plain('SQUASHFS-SYMLINK-008', 'caf\u00e9/\u65e5\u672c', 12)


# ---------------------------------------------------------------- empty target

@route('SQUASHFS-SYMLINK-004', 0)
def empty_sqfstar(ctx):
    star(ctx, '')
    ctx.check('the tar linkname field is all zero', bytes(100), open(ctx.path('in.tar'), 'rb').read()[157:257])
    symlink(ctx, ctx.image(), '/link', '')


@route('SQUASHFS-SYMLINK-004', 1)
def empty_tar2sqfs(ctx):
    t2s(ctx, '')
    symlink(ctx, ctx.image(), '/link', '')


def base_noi(ctx, name, target):
    """Fresh image with one symlink, inode table uncompressed."""
    ctx.symlink(f'src/{name}', target)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI')
    img = ctx.image()
    ino = symlink(ctx, img, f'/{name}', target)
    ctx.check('the symlink is inode 1 at stream offset 0', (1, 0), (ino.inode_number, ino.soff))
    ctx.check('the root inode follows it', 24 + len(target), img.root.soff)
    return img, ino


@route('SQUASHFS-SYMLINK-004', 2)
def empty_edit(ctx):
    img, ino = base_noi(ctx, 'link', 'a')
    img = ctx.edit(img, 0, ino, 0)
    ino = img.lookup('/link')
    ctx.check('symlink_size', 0, ino.symlink_size)
    ctx.check('record size', 24, ino.nbytes)
    ctx.check('the stray byte a stays at stream offset 24', b'a', img.inode_table.read(ino.soff + 24, 1))
    ctx.check('the root inode is still 25 bytes on', ino.soff + 25, img.root.soff)


# ---------------------------------------------------------------- PAGE_SIZE

def page(ctx):
    symlink(ctx, ctx.image(), '/link', 'a' * 4096)


@route('SQUASHFS-SYMLINK-006', 0)
def page_sqfstar(ctx):
    star(ctx, 'a' * 4096, '-force', fmt='gnu')
    page(ctx)


@route('SQUASHFS-SYMLINK-006', 1)
def page_gensquashfs(ctx):
    gen(ctx, 'a' * 4096)
    page(ctx)


@route('SQUASHFS-SYMLINK-006', 2)
def page_tar2sqfs(ctx):
    t2s(ctx, 'a' * 4096, fmt='gnu')
    page(ctx)


@route('SQUASHFS-SYMLINK-006', 3)
def page_mksquashfs(ctx):
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-p', 'link s 777 0 0 ' + 'a' * 4096)
    page(ctx)


# ---------------------------------------------------------------- nlink

def two_names(ctx, img, excluded_type=10):
    a = symlink(ctx, img, '/link', 'target', nlink=2)
    b = img.lookup('/link2')
    ctx.check('both names lead to one inode', a.ref, b.ref)
    ctx.check('entry inode numbers', [a.inode_number] * 2, [img.entry(p).number for p in ('/link', '/link2')])


@route('SQUASHFS-SYMLINK-009', 0)
def nlink_mksquashfs(ctx):
    ctx.symlink('src/link', 'target')
    ctx.hardlink('src/link2', 'src/link')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    two_names(ctx, ctx.image())


@route('SQUASHFS-SYMLINK-009', 1)
def nlink_gensquashfs(ctx):
    ctx.file('list', 'slink /link 0777 0 0 target\nlink /link2 0 0 0 /link\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    two_names(ctx, ctx.image())


@route('SQUASHFS-SYMLINK-009', 2)
def nlink_edit(ctx):
    img, ino = base_noi(ctx, 'link', 'target')
    img = ctx.edit(img, 0, ino, 2)
    symlink(ctx, img, '/link', 'target', nlink=2)


# ---------------------------------------------------------------- extended

@route('SQUASHFS-SYMLINK-010', 0)
def ext_mksquashfs(ctx):
    ctx.symlink('src/l', 'abcdef', xattrs={'trusted.k': 'v'})
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    ext_checked(ctx, '/l', 'abcdef', {'trusted.k': b'v'})


def ext_checked(ctx, path, target, xattr):
    img = ctx.image()
    ino = symlink(ctx, img, path, target, xattr=xattr)
    ctx.check('record size', 34, ino.nbytes)
    ctx.check('xattr index', 0, ino.xattr)
    ctx.check('xattr word offset', 30, ino.layout['xattr'][0])
    ctx.check('xattr ids', 1, len(img.xattrs.entries))


@route('SQUASHFS-SYMLINK-010', 1)
def ext_gensquashfs(ctx):
    ctx.file('list', 'slink /l 0777 0 0 abcdef\n')
    ctx.file('map', '# file: l\ntrusted.k=v\n')
    ctx.run('gensquashfs', '-F', 'list', '-A', 'map', 'out.sqfs')
    ext_checked(ctx, '/l', 'abcdef', {'trusted.k': b'v'})


@route('SQUASHFS-SYMLINK-010', 2)
def ext_added(ctx):
    ctx.symlink('src/subject', 'target')
    ctx.file('src/regular', 'data\n')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI', '-noX', '-xattrs-add', 'trusted.corpus=value-0')
    ext_checked(ctx, '/subject', 'target', {'trusted.corpus': b'value-0'})
    img = ctx.image()
    ctx.check('every inode has id 0', [0] * 3, [getattr(i, 'xattr', None) for i in img.inodes])
    ctx.check('id table entry is 16 bytes', 16, img.xattrs.entries[0].nbytes)


@route('SQUASHFS-SYMLINK-010', 3)
def ext_gensquashfs_subject(ctx):
    ctx.file('list', 'slink subject 0777 0 0 target\n')
    ctx.file('map', '# file: subject\ntrusted.corpus=value-0\n')
    ctx.run('gensquashfs', '-F', 'list', '--xattr-file', 'map', 'out.sqfs')
    ext_checked(ctx, '/subject', 'target', {'trusted.corpus': b'value-0'})


# ---------------------------------------------------------------- metadata block boundary

def fillers():
    return [(f'f{i:03d}', f't{i:07d}') for i in range(255)]


def check_fillers(ctx, img, last):
    ctx.check('filler records at stream offsets 0..8159', [32 * i for i in range(255)],
              [img.lookup('/' + n).soff for n, _ in fillers()])
    ctx.check('filler targets read back', [os.fsencode(t) for _, t in fillers()],
              [img.lookup('/' + n).symlink for n, _ in fillers()])
    ctx.check(f'{last} starts at stream offset 8160', 8160, img.lookup('/' + last).soff)
    ctx.check('first inode block holds 8192 bytes', 8192, len(img.inode_table.blocks[0].data))


def split_word(ctx, img):
    check_fillers(ctx, img, 'z-ext')
    ino = symlink(ctx, img, '/z-ext', 'abcdef', xattr={'trusted.k': b'v'})
    at = ino.soff + ino.layout['xattr'][0]
    ctx.check('xattr word stream offset', 8190, at)
    ctx.check('word bytes in block 0 and block 1', (2, 2), (8192 - at, at + 4 - 8192))


@route('SQUASHFS-SYMLINK-011', 0)
def split_mksquashfs(ctx):
    for n, t in fillers():
        ctx.symlink('src/' + n, t)
    ctx.symlink('src/z-ext', 'abcdef', xattrs={'trusted.k': 'v'})
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    split_word(ctx, ctx.image())


@route('SQUASHFS-SYMLINK-011', 1)
def split_gensquashfs(ctx):
    ctx.file('list', ''.join(f'slink /{n} 0777 0 0 {t}\n' for n, t in fillers()) + 'slink /z-ext 0777 0 0 abcdef\n')
    ctx.file('map', '# file: z-ext\ntrusted.k=v\n')
    ctx.run('gensquashfs', '-F', 'list', '-A', 'map', 'out.sqfs')
    split_word(ctx, ctx.image())


def split_target(ctx, img):
    check_fillers(ctx, img, 'z-long')
    ino = symlink(ctx, img, '/z-long', az(100))
    at = ino.soff + 24
    ctx.check('target starts at stream offset 8184', 8184, at)
    ctx.check('target bytes in block 0 and block 1', (8, 92), (8192 - at, at + 100 - 8192))


@route('SQUASHFS-SYMLINK-012', 0)
def long_split_mksquashfs(ctx):
    for n, t in fillers():
        ctx.symlink('src/' + n, t)
    ctx.symlink('src/z-long', az(100))
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    split_target(ctx, ctx.image())


@route('SQUASHFS-SYMLINK-012', 1)
def long_split_gensquashfs(ctx):
    ctx.file('list', ''.join(f'slink /{n} 0777 0 0 {t}\n' for n, t in fillers()) + f'slink /z-long 0777 0 0 {az(100)}\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    split_target(ctx, ctx.image())


# ---------------------------------------------------------------- field edits

@route('SQUASHFS-SYMLINK-013', 0)
def short_size(ctx):
    img, ino = base_noi(ctx, 'l', 'abcdef')
    img = ctx.edit(img, 0, ino, 3)
    ino = img.lookup('/l')
    ctx.check('symlink_size', 3, ino.symlink_size)
    ctx.check('the reader takes abc', b'abc', ino.symlink)
    ctx.check('def stays stored', b'abcdef', img.inode_table.read(ino.soff + 24, 6))
    ctx.unchecked('readlink abc and stat size 3 on a mount')


@route('SQUASHFS-SYMLINK-014', 0)
def nlink_zero(ctx):
    img, ino = base_noi(ctx, 'l', 'abcdef')
    img = ctx.edit(img, 0, ino, 0)
    symlink(ctx, img, '/l', 'abcdef', nlink=0)


@route('SQUASHFS-SYMLINK-016', 0)
def embedded_nul(ctx):
    img, ino = base_noi(ctx, 'l', 'abcdef')
    img = ctx.edit(img, 0, ino, 0)
    ino = img.lookup('/l')
    ctx.check('symlink_size', 6, ino.symlink_size)
    ctx.check('stored target', bytes.fromhex('616200646566'), ino.symlink)
    ctx.unchecked('readlink ab and stat size 6 on a mount')


# ---------------------------------------------------------------- long tar targets

def long_tar(ctx, tool, fmt):
    ctx.symlink('src/l', az(150))
    ctx.run('tar', '-C', 'src', f'--format={fmt}', '-cf', 'in.tar', 'l')
    raw = open(ctx.path('in.tar'), 'rb').read()
    mark = b'././@LongLink' if fmt == 'gnu' else b'linkpath='
    ctx.expect(f'the tar carries the target in a {mark.decode()} record', mark in raw)
    ctx.run(tool, 'out.sqfs', stdin='in.tar')
    symlink(ctx, ctx.image(), '/l', az(150))


@route('SQUASHFS-SYMLINK-015', 0)
def long_sqfstar(ctx):
    with ctx.variant('GNU long link entry'):
        long_tar(ctx, 'sqfstar', 'gnu')
    with ctx.variant('pax linkpath'):
        long_tar(ctx, 'sqfstar', 'pax')


@route('SQUASHFS-SYMLINK-015', 1)
def long_tar2sqfs(ctx):
    with ctx.variant('pax linkpath'):
        long_tar(ctx, 'tar2sqfs', 'pax')
    with ctx.variant('GNU long link entry'):
        long_tar(ctx, 'tar2sqfs', 'gnu')


# ---------------------------------------------------------------- over PAGE_SIZE

def extract(ctx, size):
    """What unsquashfs does with the link; a note, since the form is in the image whatever it does."""
    r = ctx.run('unsquashfs', '-d', 'x', 'out.sqfs', ok=None)
    p = ctx.path('x/l')
    got = len(os.readlink(p)) if os.path.islink(p) else None
    ctx.note(f'unsquashfs extraction of the {size}-byte target: exit {r.rc}, link length {got}: {r.tail[-250:]}')
    return r, got


@route('SQUASHFS-SYMLINK-017', 0)
def max_pseudo(ctx):
    line = 'l s 777 0 0 ' + 'a' * 65535
    parts = [line[i:i + 16000] for i in range(0, len(line), 16000)]
    ctx.file('file', '\\\n'.join(parts) + '\n')
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-pf', 'file')
    img = ctx.image()
    symlink(ctx, img, '/l', 'a' * 65535)
    ctx.note(f'inode metadata blocks: {len(img.inode_table.blocks)}')
    r, got = extract(ctx, 65535)
    ctx.check('unsquashfs cannot extract it: (exit, link length)', (2, None), (r.rc, got))
    ctx.expect('symlink() fails with ENAMETOOLONG', 'File name too long' in r.text, r.tail)


@route('SQUASHFS-SYMLINK-018', 0)
def over_pseudo(ctx):
    ctx.file('defs', 'l s 777 0 0 ' + 'a' * 4097 + '\n')
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-pf', 'defs')
    ino = symlink(ctx, ctx.image(), '/l', 'a' * 4097)
    ctx.check('record size 4121', 4121, ino.nbytes)
    extract(ctx, 4097)


@route('SQUASHFS-SYMLINK-018', 1)
def over_edit(ctx):
    img, ino = base_noi(ctx, 'l', 't')
    ctx.check('stored byte of symlink_size', img.sb.inode_table_start + 2 + 20, ino.byte_pos(20))
    img = ctx.edit(img, 0, ino, bytes.fromhex('01100000'))
    # the parser cannot read a 4097-byte target past the end of the table: read the field from the stream
    ctx.check('symlink_size', 4097, int.from_bytes(img.inode_table.read(20, 4), 'little'))
    ctx.check('the root inode is intact', 1, img.root.inode_type)
    ctx.unchecked('EINVAL on readlink and stat on a mount')


@route('SQUASHFS-SYMLINK-019', 0)
def not_utf8(ctx):
    target = b'latin-\xe9-\xff'
    mk(ctx, target)
    ctx.check('the record number: target length', 9, len(target))
    symlink(ctx, ctx.image(), '/link', target)
