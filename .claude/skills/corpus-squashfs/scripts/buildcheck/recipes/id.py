"""SQUASHFS-ID: the id table and the uid/gid indexes."""
import os
import random

from buildcheck import route

NONE64 = 0xFFFFFFFFFFFFFFFF
NOID = 0x800
U32 = 0xFFFFFFFF


def ids(img):
    return [e.id for e in img.ids.entries]


def nodes(img):
    """{path: inode} of every name."""
    return {p.decode(): i for p, i in img.walk()}


def owners(ctx, img, want):
    """{path: (uid, gid)} as the image's indexes resolve them."""
    t, got = ids(img), {}
    all_ = nodes(img)
    for p in want:
        i = all_.get(p)
        got[p] = None if i is None or max(i.uid, i.guid) >= len(t) else (t[i.uid], t[i.guid])
    bad = [(p, want[p], got[p]) for p in want if got[p] != want[p]]
    ctx.check(f'owners (path, expected, actual) of {len(want)} objects that differ', [], bad[:5])
    return all_


def table(ctx, img, n):
    """The id table's shape for n ids: entry count, metadata blocks, index words."""
    words = (n * 4 + 8191) // 8192
    ctx.need('no_ids (le16)', n, img.sb.no_ids)
    ctx.check('entries read', n, len(img.ids.entries))
    ctx.check('index words', words, len(img.ids.words))
    ctx.check('payload bytes per id metadata block', [8192] * (words - 1) + [n * 4 - 8192 * (words - 1)],
              [len(b.data) for b in img.ids.stream.blocks])
    ctx.check('index words are the block positions', [b.pos for b in img.ids.stream.blocks], img.ids.words)
    ctx.check('id_table_start is the index array, after the last block', img.ids.stream.blocks[-1].end, img.sb.id_table_start)


def ends_image(ctx, img):
    ctx.check('no xattr table', NONE64, img.sb.xattr_id_table_start)
    ctx.check('bytes_used = id_table_start + 8*words', img.sb.id_table_start + 8 * len(img.ids.words), img.sb.bytes_used)


def headers(img):
    return [b.hdr for b in img.ids.stream.blocks]


def small_tree(ctx, uid=1000, gid=1000):
    ctx.file('src/a', 'a\n', uid=uid, gid=gid)
    ctx.file('src/d/b', 'b\n', uid=uid, gid=gid)
    ctx.attrs('src/d', uid=uid, gid=gid)
    ctx.attrs('src', uid=uid, gid=gid)


SMALL = ('/', '/a', '/d', '/d/b')


def small_tar(ctx, uid, gid):
    ctx.tar('in.tar', [ctx.member('a', data='a\n', uid=uid, gid=gid), ctx.member('d', 'dir', mode=0o755, uid=uid, gid=gid),
                       ctx.member('d/b', data='b\n', uid=uid, gid=gid)])


# ----

def root_only(ctx, img):
    table(ctx, img, 1)
    ctx.check('the one id', [0], ids(img))
    ctx.check('uid and guid index of every inode', {(0, 0)}, {(i.uid, i.guid) for i in img.inodes})
    ctx.check('id block header', 0x8004, headers(img)[0])
    ctx.check('stored bytes of the block with header', 6, img.ids.stream.blocks[0].end - img.ids.stream.blocks[0].pos)
    ends_image(ctx, img)
    owners(ctx, img, {p: (0, 0) for p in SMALL})
    ctx.unchecked('mount')


@route('SQUASHFS-ID-001', 0)
def one_mksquashfs(ctx):
    small_tree(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-all-root')
    root_only(ctx, ctx.image())
    ctx.run('mksquashfs', 'src', 'noid.sqfs', '-noappend', '-all-root', '-noId')
    ctx.check('with -noId: NOID set', NOID, ctx.image('noid.sqfs').sb.flags & NOID)


@route('SQUASHFS-ID-001', 1)
def one_sqfstar(ctx):
    small_tar(ctx, 1000, 1000)
    ctx.run('sqfstar', '-force', '-all-root', 'out.sqfs', stdin='in.tar')
    root_only(ctx, ctx.image())


@route('SQUASHFS-ID-001', 2)
def one_gensquashfs(ctx):
    small_tree(ctx)
    ctx.run('gensquashfs', '-D', 'src', '--all-root', 'out.sqfs')
    root_only(ctx, ctx.image())


@route('SQUASHFS-ID-001', 3)
def one_tar2sqfs(ctx):
    small_tree(ctx, 1000, 1000)
    ctx.run('tar', '--owner=0', '--group=0', '-C', 'src', '-cf', 'in.tar', 'a', 'd')
    ctx.deviation('requires names uid=0 and gid=0 one by one; the tool takes them in one comma list, as the how writes it')
    ctx.run('tar2sqfs', '--defaults', 'uid=0,gid=0', 'out.sqfs', stdin='in.tar')
    root_only(ctx, ctx.image())


# ----

def three_ids(ctx, img):
    table(ctx, img, 3)
    ctx.check('ids in first-use order (a, b, root last)', [1000, 2000, 0], ids(img))
    ctx.check('payload bytes', 12, len(img.ids.stream.blocks[0].data))
    ends_image(ctx, img)
    owners(ctx, img, {'/': (0, 0), '/a': (1000, 1000), '/b': (2000, 2000)})
    ctx.unchecked('mount')


@route('SQUASHFS-ID-002', 0)
def three_mksquashfs(ctx):
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-root-uid', '0', '-root-gid', '0',
            '-p', 'a f 644 1000 1000 echo a', '-p', 'b f 644 2000 2000 echo b')
    three_ids(ctx, ctx.image())


@route('SQUASHFS-ID-002', 1)
def three_gensquashfs(ctx):
    ctx.file('data', 'x\n')
    ctx.file('list', 'file /a 0644 1000 1000 data\nfile /b 0644 2000 2000 data\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    three_ids(ctx, ctx.image())


# ---- many ids

def name(i):
    return f'f{i:05d}'


def many_tree(ctx, n):
    """n files, file i owned i:i, distinct contents; the root 0:0."""
    ctx.mkdir('src')
    for i in range(1, n + 1):
        ctx.file(f'src/{name(i)}', f'file {i}\n', uid=i, gid=i)


def many_list(ctx, n):
    ctx.file('data', 'x\n')
    ctx.file('list', ''.join(f'file /{name(i)} 0644 {i} {i} data\n' for i in range(1, n + 1)))


def many(ctx, img, n):
    """n files plus the root: n + 1 ids."""
    table(ctx, img, n + 1)
    ctx.check('the ids are 0 and 1..n, each once', list(range(n + 1)), sorted(ids(img)))
    ctx.check("the root's id comes last", 0, ids(img)[-1])
    owners(ctx, img, {'/': (0, 0), **{'/' + name(i): (i, i) for i in range(1, n + 1)}})
    ends_image(ctx, img)
    ctx.unchecked('mount')


def many_mksquashfs(ctx, n, *extra):
    many_tree(ctx, n)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *extra, '-root-uid', '0', '-root-gid', '0', timeout=600)
    img = ctx.image()
    many(ctx, img, n)
    return img


def many_gensquashfs(ctx, n):
    many_list(ctx, n)
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs', timeout=600)
    img = ctx.image()
    many(ctx, img, n)
    return img


def full_block(ctx, img):
    ctx.check('payload bytes', 8192, sum(len(b.data) for b in img.ids.stream.blocks))


@route('SQUASHFS-ID-003', 0)
def block_mksquashfs(ctx):
    full_block(ctx, many_mksquashfs(ctx, 2047))


@route('SQUASHFS-ID-003', 1)
def block_gensquashfs(ctx):
    full_block(ctx, many_gensquashfs(ctx, 2047))


def two_blocks(ctx, img):
    ctx.check('ids per block', [2048, 1], [len(b.data) // 4 for b in img.ids.stream.blocks])
    ctx.check('index array length', 16, img.sb.bytes_used - img.sb.id_table_start)


@route('SQUASHFS-ID-004', 0)
def spill_mksquashfs(ctx):
    two_blocks(ctx, many_mksquashfs(ctx, 2048))


@route('SQUASHFS-ID-004', 1)
def spill_gensquashfs(ctx):
    two_blocks(ctx, many_gensquashfs(ctx, 2048))


def most(ctx, img):
    ctx.check('index words', 32, len(img.ids.words))
    ctx.check('index array length', 256, img.sb.bytes_used - img.sb.id_table_start)
    ctx.check('payload of the last block', 8188, len(img.ids.stream.blocks[-1].data))
    ctx.check('highest index used by an inode', 65534, max(max(i.uid, i.guid) for i in img.inodes))
    ctx.check('the block that holds id 65534', 31, ids(img).index(65534) * 4 // 8192)


@route('SQUASHFS-ID-005', 0)
def most_mksquashfs(ctx):
    most(ctx, many_mksquashfs(ctx, 65534))


@route('SQUASHFS-ID-005', 1)
def most_gensquashfs(ctx):
    most(ctx, many_gensquashfs(ctx, 65534))


# ----

def compressed_table(ctx, img):
    table(ctx, img, 512)
    ctx.check('payload bytes', 2048, len(img.ids.stream.blocks[0].data))
    ctx.check('header bit 15 of the id block', 0, headers(img)[0] & 0x8000)
    ctx.check('header is the compressed size', img.ids.stream.blocks[0].end - img.ids.stream.blocks[0].pos - 2, headers(img)[0])
    ctx.expect('compressed smaller than the payload', headers(img)[0] < 2048, headers(img)[0])
    ctx.check('superblock bit 11 (NOID)', 0, img.sb.flags & NOID)
    ctx.unchecked('mount')


@route('SQUASHFS-ID-006', 0)
def comp_mksquashfs(ctx):
    ctx.mkdir('src')
    for i in range(1, 512):
        ctx.file(f'src/{name(i)}', f'file {i}\n', uid=1000 + i, gid=1000 + i)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-root-uid', '0', '-root-gid', '0')
    img = ctx.image()
    compressed_table(ctx, img)
    owners(ctx, img, {'/': (0, 0), **{'/' + name(i): (1000 + i, 1000 + i) for i in range(1, 512)}})


@route('SQUASHFS-ID-006', 1)
def comp_gensquashfs(ctx):
    ctx.file('data', 'x\n')
    ctx.file('list', ''.join(f'file /{name(i)} 0644 {1000 + i} {1000 + i} data\n' for i in range(1, 512)))
    ctx.choice('511 files with uid=gid=1000+i, root 0')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    img = ctx.image()
    compressed_table(ctx, img)
    owners(ctx, img, {'/': (0, 0), **{'/' + name(i): (1000 + i, 1000 + i) for i in range(1, 512)}})


# ----

def raw_table(ctx, img, base_flags):
    table(ctx, img, 1)
    ctx.check('id block header', 0x8004, headers(img)[0])
    ctx.check('header bytes', '0480', img.raw(img.ids.stream.blocks[0].pos, 2).hex())
    ctx.check('superblock flags: 0x0800 | base flags', hex(NOID | base_flags), hex(img.sb.flags))
    ctx.check('the one id', [0], ids(img))
    owners(ctx, img, {p: (0, 0) for p in SMALL})
    ctx.unchecked('mount')


@route('SQUASHFS-ID-007', 0)
def raw_mksquashfs(ctx):
    small_tree(ctx)
    ctx.run('mksquashfs', 'src', 'base.sqfs', '-noappend', '-all-root')
    base = ctx.image('base.sqfs').sb.flags
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noId', '-all-root')
    raw_table(ctx, ctx.image(), base)
    ctx.run('mksquashfs', 'src', 'noi.sqfs', '-noappend', '-noI', '-all-root')
    noi = ctx.image('noi.sqfs')
    ctx.check('-noI alone: ids raw, bit 11 clear', (0x8004, 0), (headers(noi)[0], noi.sb.flags & NOID))


@route('SQUASHFS-ID-007', 1)
def raw_sqfstar(ctx):
    small_tar(ctx, 0, 0)
    ctx.choice('every tar member is owned 0:0, so there is one id')
    ctx.run('sqfstar', '-force', 'base.sqfs', stdin='in.tar')
    base = ctx.image('base.sqfs').sb.flags
    ctx.run('sqfstar', '-force', '-noId', 'out.sqfs', stdin='in.tar')
    raw_table(ctx, ctx.image(), base)


# ----

def array_ends(ctx, img, order):
    table(ctx, img, len(img.ids.entries))
    ends_image(ctx, img)
    sb = img.sb
    at = {'inodes': sb.inode_table_start, 'directories': sb.directory_table_start, 'fragments': sb.fragment_table_start,
          'export': sb.lookup_table_start, 'ids': sb.id_table_start}
    have = [k for k in at if at[k] != NONE64]
    ctx.check('tables present, in file order', order, sorted(have, key=at.get))
    ctx.check('file size: bytes_used padded to 4096', (sb.bytes_used + 4095) // 4096 * 4096, img.size)
    ctx.unchecked('mount')


FULL = ['inodes', 'directories', 'fragments', 'export', 'ids']


def plain_tree(ctx):
    ctx.file('src/a', 'a\n')
    ctx.file('src/b', ctx.random(5000))


@route('SQUASHFS-ID-008', 0)
def end_mksquashfs(ctx):
    plain_tree(ctx)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-no-xattrs')
    array_ends(ctx, ctx.image(), FULL)


@route('SQUASHFS-ID-008', 1)
def end_gensquashfs(ctx):
    plain_tree(ctx)
    ctx.run('gensquashfs', '-D', 'src', 'out.sqfs')
    img = ctx.image()
    ctx.note('gensquashfs writes no export table without -e')
    array_ends(ctx, img, [k for k in FULL if k != 'export' or img.sb.lookup_table_start != NONE64])


@route('SQUASHFS-ID-008', 2)
def end_tar2sqfs(ctx):
    plain_tree(ctx)
    ctx.run('tar', '-C', 'src', '-cf', 'in.tar', 'a', 'b')
    ctx.run('tar2sqfs', 'out.sqfs', stdin='in.tar')
    img = ctx.image()
    array_ends(ctx, img, [k for k in FULL if k != 'export' or img.sb.lookup_table_start != NONE64])


@route('SQUASHFS-ID-008', 3)
def end_sqfstar(ctx):
    plain_tree(ctx)
    ctx.run('tar', '-C', 'src', '-cf', 'in.tar', 'a', 'b')
    ctx.run('sqfstar', '-force', '-no-xattrs', 'out.sqfs', stdin='in.tar')
    array_ends(ctx, ctx.image(), [k for k in FULL if k != 'export'])


# ----

def words_checked(ctx, img):
    w, last = img.ids.words, img.sb.id_table_start
    ctx.check('index words', 3, len(w))
    steps = [b - a for a, b in zip(w, w[1:])]
    ctx.expect('strictly increasing, steps at most 8194', all(0 < s <= 8194 for s in steps), steps)
    ctx.expect('last word below id_table_start within 8194', 0 < last - w[-1] <= 8194, last - w[-1])


@route('SQUASHFS-ID-009', 0)
def words_mksquashfs(ctx):
    img = many_mksquashfs(ctx, 4096, '-noId')
    words_checked(ctx, img)
    s = img.ids.words[0]
    ctx.check('words S, S+8194, S+16388', [s, s + 8194, s + 16388], img.ids.words)
    ctx.check('id_table_start', s + 16394, img.sb.id_table_start)
    ctx.check('payload bytes per block', [8192, 8192, 4], [len(b.data) for b in img.ids.stream.blocks])


@route('SQUASHFS-ID-009', 1)
def words_gensquashfs(ctx):
    words_checked(ctx, many_gensquashfs(ctx, 4096))


# ----

def extremes(ctx, img):
    table(ctx, img, 3)
    ctx.check('entries, in first-use order', [1000, U32, 0], ids(img))
    ctx.check('the table bytes as le32', 'e8030000ffffffff00000000', b''.join(b.data for b in img.ids.stream.blocks).hex())
    owners(ctx, img, {'/': (0, 0), '/a': (1000, 1000), '/b': (U32, U32)})
    ctx.unchecked('mount; how stat shows 4294967295')


@route('SQUASHFS-ID-010', 0)
def max_gensquashfs(ctx):
    ctx.file('data', 'x\n')
    ctx.file('list', f'file /a 0644 1000 1000 data\nfile /b 0644 {U32} {U32} data\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    extremes(ctx, ctx.image())


@route('SQUASHFS-ID-010', 1)
def max_mksquashfs(ctx):
    ctx.file('src/a', 'a\n', uid=1000, gid=1000)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-root-uid', '0', '-root-gid', '0',
            '-p', f'b f 644 {U32} {U32} echo b')
    extremes(ctx, ctx.image())


# ----

def forced(ctx, *extra):
    small_tree(ctx, 0, 0)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *extra, '-force-uid', '1000', '-force-gid', '2000',
            '-root-uid', '1000', '-root-gid', '2000')
    img = ctx.image()
    two(ctx, img)
    return img


def two(ctx, img):
    table(ctx, img, 2)
    ctx.check('id table', [1000, 2000], ids(img))
    ctx.check('uid_idx, gid_idx of every inode', {(0, 1)}, {(i.uid, i.guid) for i in img.inodes})
    owners(ctx, img, {p: (1000, 2000) for p in SMALL})
    ctx.unchecked('mount')


@route('SQUASHFS-ID-011', 0)
def same_number(ctx):
    img = forced(ctx, '-noId')
    ctx.check('id block header', 0x8008, headers(img)[0])
    ctx.check('header bytes', '0880', img.raw(img.ids.stream.blocks[0].pos, 2).hex())
    ctx.check('entry 1 stored at table[0]+2+4', img.ids.words[0] + 6, img.ids.entries[1].pos)
    img = ctx.edit(img, 0, img.ids.entries[1], bytes.fromhex('e8030000'))
    ctx.check('no_ids after the edit', 2, img.sb.no_ids)
    ctx.check('both entries', [1000, 1000], ids(img))
    owners(ctx, img, {p: (1000, 1000) for p in SMALL})


@route('SQUASHFS-ID-012', 0)
def two_mksquashfs(ctx):
    forced(ctx)


@route('SQUASHFS-ID-012', 1)
def two_gensquashfs(ctx):
    small_tree(ctx, 0, 0)
    ctx.run('gensquashfs', '-D', 'src', '--set-uid', '1000', '--set-gid', '2000', 'out.sqfs')
    two(ctx, ctx.image())


# ----

def shared(ctx, img):
    table(ctx, img, 3)
    ctx.check('id table', [1000, 2000, 0], ids(img))
    all_ = owners(ctx, img, {'/': (0, 0), '/a': (1000, 2000), '/b': (2000, 1000)})
    ctx.check('(uid_idx, gid_idx) of a, b, root', [(0, 1), (1, 0), (2, 2)], [(all_[p].uid, all_[p].guid) for p in ('/a', '/b', '/')])
    ctx.unchecked('mount')


@route('SQUASHFS-ID-013', 0)
def shared_mksquashfs(ctx):
    ctx.file('src/a', 'a\n', uid=1000, gid=2000)
    ctx.file('src/b', 'b\n', uid=2000, gid=1000)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-root-uid', '0', '-root-gid', '0')
    shared(ctx, ctx.image())


@route('SQUASHFS-ID-013', 1)
def shared_gensquashfs(ctx):
    ctx.file('data', 'x\n')
    ctx.file('list', 'file /a 0644 1000 2000 data\nfile /b 0644 2000 1000 data\n')
    ctx.run('gensquashfs', '-F', 'list', 'out.sqfs')
    shared(ctx, ctx.image())


# ----

def last_index(ctx, img, table_, root, files):
    table(ctx, img, len(table_))
    ctx.check('id table', table_, ids(img))
    ctx.check("root's uid and guid index = no_ids - 1", (img.sb.no_ids - 1,) * 2, (img.root.uid, img.root.guid))
    owners(ctx, img, {'/': (root, root), **{p: (v, v) for p, v in files.items()}})
    ctx.unchecked('mount')


THREE = {'/f1': 1000, '/f2': 2000, '/f3': 3000}


@route('SQUASHFS-ID-014', 0)
def last_mksquashfs(ctx):
    small_tree(ctx, 1000, 1000)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-root-uid', '4242', '-root-gid', '4242')
    last_index(ctx, ctx.image(), [1000, 4242], 4242, {p: 1000 for p in SMALL[1:]})


def defaults(ctx):
    ctx.deviation('requires names uid and gid of --defaults one by one; the tool takes them in one comma list, as the how writes it')


@route('SQUASHFS-ID-014', 1)
def last_gensquashfs(ctx):
    ctx.file('data', 'x\n')
    ctx.file('list', 'file /a 0644 1000 1000 data\nfile /b 0644 1000 1000 data\n')
    defaults(ctx)
    ctx.run('gensquashfs', '-F', 'list', '--defaults', 'uid=4242,gid=4242', 'out.sqfs')
    last_index(ctx, ctx.image(), [1000, 4242], 4242, {'/a': 1000, '/b': 1000})


@route('SQUASHFS-ID-014', 2)
def last_three_mksquashfs(ctx):
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-root-uid', '4000', '-root-gid', '4000',
            '-p', 'f1 f 644 1000 1000 echo one', '-p', 'f2 f 644 2000 2000 echo two', '-p', 'f3 f 644 3000 3000 echo three')
    last_index(ctx, ctx.image(), [1000, 2000, 3000, 4000], 4000, THREE)


@route('SQUASHFS-ID-014', 3)
def last_three_gensquashfs(ctx):
    for i in (1, 2, 3):
        ctx.file(f'src/f{i}', f'{i}\n')
    ctx.file('list', ''.join(f'file f{i} 0644 {i}000 {i}000\n' for i in (1, 2, 3)))
    defaults(ctx)
    ctx.run('gensquashfs', '--pack-file', 'list', '--pack-dir', 'src', '--defaults', 'uid=4000,gid=4000', 'out.sqfs')
    last_index(ctx, ctx.image(), [1000, 2000, 3000, 4000], 4000, THREE)


# ----

def before_xattrs(ctx, img):
    ctx.need('an xattr table is written', True, img.xattrs is not None)
    n = img.sb.no_ids
    table(ctx, img, n)
    h = img.xattrs.header
    ctx.check('the id index array ends at xattr_table_start', h.xattr_table_start, img.sb.id_table_start + 8 * len(img.ids.words))
    ctx.expect('order: id table, kv blocks, id blocks, header, index array',
               img.sb.id_table_start < h.xattr_table_start < img.xattrs.words[0] < img.sb.xattr_id_table_start
               < img.sb.bytes_used,
               (img.sb.id_table_start, h.xattr_table_start, img.xattrs.words, img.sb.xattr_id_table_start, img.sb.bytes_used))
    ctx.check('the index array follows the 16-byte header and ends the image',
              img.sb.xattr_id_table_start + 16 + 8 * len(img.xattrs.words), img.sb.bytes_used)
    ctx.check('the file xattr', {'user.k': b'v'}, {e.full.decode(): e.value for e in img.xattr_list(img.lookup('/f'))})
    ctx.unchecked('getfattr on a mount')


@route('SQUASHFS-ID-015', 0)
def xattr_mksquashfs(ctx):
    ctx.file('src/f', 'f\n', xattrs={'user.k': 'v'})
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    before_xattrs(ctx, ctx.image())


@route('SQUASHFS-ID-015', 1)
def xattr_gensquashfs(ctx):
    ctx.file('src/f', 'f\n', xattrs={'user.k': 'v'})
    ctx.run('gensquashfs', '-D', 'src', '--keep-xattr', 'out.sqfs')
    before_xattrs(ctx, ctx.image())


# ----

@route('SQUASHFS-ID-016', 0)
def two_full(ctx):
    many_tree(ctx, 4095)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    img = ctx.image()
    many(ctx, img, 4095)
    ctx.check('no_ids at superblock offset 26, 2 bytes', (26, 2), img.sb.layout['no_ids'])
    ctx.check('payload bytes per block', [8192, 8192], [len(b.data) for b in img.ids.stream.blocks])
    ctx.check('index length = next table - id_table_start', 16, img.sb.bytes_used - img.sb.id_table_start)
    ctx.check('entry 2047: block 0 offset 8188', (img.ids.words[0] - 0, 8188), img.ids.stream.ref(2047 * 4))
    ctx.check('entry 2048: block 1 offset 0', (img.ids.words[1], 0), img.ids.stream.ref(2048 * 4))
    ctx.run('mksquashfs', 'src', 'noid.sqfs', '-noappend', '-noId')
    w = ctx.image('noid.sqfs').ids.words
    ctx.check('with -noId: word1 = word0 + 8194', w[0] + 8194, w[1])


# ----

@route('SQUASHFS-ID-017', 0)
def mixed(ctx):
    rng = random.Random('id-017')
    values = set()
    while len(values) < 2048:
        values.add(rng.randrange(1 << 24, U32))
    values = list(values)
    rng.shuffle(values)
    ctx.choice('the b ids come from a seeded python generator')
    ctx.mkdir('src')
    want = {'/': (100000, 100000)}
    for k in range(2048):
        for prefix, v in (('a', 100000 + k), ('b', values[k])):
            n = f'{prefix}{k:04d}'
            ctx.file(f'src/{n}', f'{n}\n', uid=v, gid=v)
            want['/' + n] = v, v
    ctx.attrs('src', uid=100000, gid=100000)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend')
    img = ctx.image()
    table(ctx, img, 4096)
    b = img.ids.stream.blocks
    ctx.check('block 0 header bit 15', 0, b[0].hdr & 0x8000)
    ctx.expect('block 0 compressed size below 8192', b[0].hdr < 8192, b[0].hdr)
    ctx.check('block 1 header', hex(0xA000), hex(b[1].hdr))
    ctx.check('block 0 holds the a ids', [100000 + k for k in range(2048)], ids(img)[:2048])
    ctx.check('superblock bit 11', 0, img.sb.flags & NOID)
    owners(ctx, img, want)
    ctx.unchecked('mount')


# ----

@route('SQUASHFS-ID-018', 0)
def noi(ctx):
    ctx.file('src/a', 'a\n', uid=1000, gid=1000)
    ctx.file('src/b', 'b\n', uid=2000, gid=2000)
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-noI')
    img = ctx.image()
    table(ctx, img, 3)
    ctx.check('id block header 0x8000|len', hex(0x8000 | 12), hex(headers(img)[0]))
    ctx.check('superblock flags', hex(0x00C1), hex(img.sb.flags))
    owners(ctx, img, {'/': (0, 0), '/a': (1000, 1000), '/b': (2000, 2000)})
    ctx.run('mksquashfs', 'src', 'nx.sqfs', '-noappend', '-noI', '-no-xattrs')
    ctx.check('flags with -no-xattrs', hex(0x02C1), hex(ctx.image('nx.sqfs').sb.flags))
    ctx.unchecked('mount')


# ----

@route('SQUASHFS-ID-019', 0)
def leftover_ids(ctx):
    ctx.mkdir('empty')
    ctx.run('mksquashfs', 'empty', 'out.sqfs', '-root-uid', '1', '-root-gid', '2')
    first = ctx.image()
    ctx.check('step 1: ids', [1, 2], ids(first))
    ctx.check('step 1: inodes', 1, first.sb.inodes)
    ctx.run('mksquashfs', 'empty', 'out.sqfs', '-no-recovery', '-root-uid', '3', '-root-gid', '4')
    img = ctx.image()
    table(ctx, img, 4)
    ctx.need('ids', [1, 2, 3, 4], ids(img))
    ctx.need('inodes', 1, img.sb.inodes)
    ctx.check('uid and guid index of the one inode', [(2, 3)], [(i.uid, i.guid) for i in img.inodes])
    ctx.check('id block header', 0x8010, headers(img)[0])
    ends_image(ctx, img)
    owners(ctx, img, {'/': (3, 4)})
    ctx.unchecked('mount')
