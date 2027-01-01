"""SQUASHFS-ID: the id table and the uid/gid indexes."""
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


def small_tree(ctx, uid=1000, gid=1000):
    ctx.file('src/a', 'a\n', uid=uid, gid=gid)
    ctx.file('src/d/b', 'b\n', uid=uid, gid=gid)
    ctx.attrs('src/d', uid=uid, gid=gid)
    ctx.attrs('src', uid=uid, gid=gid)


SMALL = ('/', '/a', '/d', '/d/b')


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


@route('SQUASHFS-VAL-OWNER-001', 0)
def block_mksquashfs(ctx):
    full_block(ctx, many_mksquashfs(ctx, 2047))


@route('SQUASHFS-VAL-OWNER-001', 1)
def block_gensquashfs(ctx):
    full_block(ctx, many_gensquashfs(ctx, 2047))


def two_blocks(ctx, img):
    ctx.check('ids per block', [2048, 1], [len(b.data) // 4 for b in img.ids.stream.blocks])
    ctx.check('index array length', 16, img.sb.bytes_used - img.sb.id_table_start)


@route('SQUASHFS-VAL-OWNER-002', 0)
def spill_mksquashfs(ctx):
    two_blocks(ctx, many_mksquashfs(ctx, 2048))


@route('SQUASHFS-VAL-OWNER-002', 1)
def spill_gensquashfs(ctx):
    two_blocks(ctx, many_gensquashfs(ctx, 2048))


def most(ctx, img):
    ctx.check('index words', 32, len(img.ids.words))
    ctx.check('index array length', 256, img.sb.bytes_used - img.sb.id_table_start)
    ctx.check('payload of the last block', 8188, len(img.ids.stream.blocks[-1].data))
    ctx.check('highest index used by an inode', 65534, max(max(i.uid, i.guid) for i in img.inodes))
    ctx.check('the block that holds id 65534', 31, ids(img).index(65534) * 4 // 8192)


@route('SQUASHFS-VAL-OWNER-003', 0)
def most_mksquashfs(ctx):
    most(ctx, many_mksquashfs(ctx, 65534))


@route('SQUASHFS-VAL-OWNER-003', 1)
def most_gensquashfs(ctx):
    most(ctx, many_gensquashfs(ctx, 65534))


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


@route('SQUASHFS-VAL-OWNER-004', 0)
def two_mksquashfs(ctx):
    forced(ctx)


@route('SQUASHFS-VAL-OWNER-004', 1)
def two_gensquashfs(ctx):
    small_tree(ctx, 0, 0)
    ctx.run('gensquashfs', '-D', 'src', '--set-uid', '1000', '--set-gid', '2000', 'out.sqfs')
    two(ctx, ctx.image())


# ----

@route('SQUASHFS-VAL-OWNER-005', 0)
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
