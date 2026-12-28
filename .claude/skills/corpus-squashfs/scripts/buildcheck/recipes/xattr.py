"""SQUASHFS-XATTR: the xattr id table, the key/value blocks and the inodes' xattr index."""
import base64
import re

from buildcheck import not_checkable, route

NOID, NO64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
USER, TRUSTED, SECURITY, OOL = 0, 1, 2, 0x100
A200 = 'A' * 200


# ---------------------------------------------------------------- building

def mk(ctx, *args, writer='mksquashfs'):
    ctx.run(writer, 'src', 'out.sqfs', '-noappend', *args)
    return ctx.image()


def add(*pairs):
    """-xattrs-add options."""
    return [a for p in pairs for a in ('-xattrs-add', p)]


def one_file(ctx, name='a', data=None, **attrs):
    ctx.file('src/' + name, ctx.text(100, 'xattr-a') if data is None else data, **attrs)


def map_name(ctx):
    for q in ctx.route.get('requires', []) + ctx.record.get('requires', []):
        v = q.get('value', '')
        if q['option'] == 'gensquashfs:--xattr-file' and re.fullmatch(r'[\w.]+', v):
            return v
    return 'map'


def write_map(ctx, blocks):
    """blocks: [(file, [lines])]."""
    name = map_name(ctx)
    ctx.file(name, ''.join(f'# file: {f}\n' + ''.join(x + '\n' for x in lines) for f, lines in blocks).encode())
    return name


def gdir(ctx, blocks, *extra):
    name = write_map(ctx, blocks)
    ctx.run('gensquashfs', '-D', 'src', '--xattr-file', name, *extra, 'out.sqfs')
    return ctx.image()


def gpack(ctx, listing, blocks):
    ctx.file('list', ''.join(x + '\n' for x in listing).encode())
    name = write_map(ctx, blocks)
    ctx.run('gensquashfs', '-F', 'list', '--xattr-file', name, 'out.sqfs')
    return ctx.image()


def content(ctx, name, data=None):
    """A content file outside the tree; returns the list-file line of /name."""
    ctx.file('content/' + name, ctx.text(100, name) if data is None else data)
    return f'file /{name} 0644 0 0 {ctx.path("content/" + name).decode()}'


def gkeep(ctx):
    ctx.run('gensquashfs', '-D', 'src', '--keep-xattr', 'out.sqfs')
    return ctx.image()


def sfs(ctx, members, *opts):
    ctx.tar('in.tar', members)
    ctx.run('sqfstar', *opts, 'out.sqfs', stdin='in.tar')
    return ctx.image()


def t2s(ctx, members, *opts):
    ctx.tar('in.tar', members)
    ctx.run('tar2sqfs', *opts, 'out.sqfs', stdin='in.tar')
    return ctx.image()


# ---------------------------------------------------------------- reading

def node(img, path):
    """img.lookup with each directory parsed once: thousands of lookups stay linear."""
    cache = img.__dict__.setdefault('_names', {})
    n = img.root
    for part in path.encode().split(b'/'):
        if part:
            if n.soff not in cache:
                cache[n.soff] = {e.name: e for e in reversed(img.dir(n).entries)}
            n = img.entry_inode(cache[n.soff][part])
    return n


def xl(img, path):
    return img.xattr_list(node(img, path) if isinstance(path, str) else path)


def triples(img, path):
    return [(e.type, e.name, e.value) for e in xl(img, path)]


def ids(img):
    return [(x.xattr, x.count, x.size) for x in img.xattrs.entries] if img.xattrs else []


def idx(img, path):
    return getattr(node(img, path), 'xattr', None)


def need_table(ctx, img):
    ctx.need('an xattr id table is written', True, img.xattrs is not None)


def n_ids(ctx, img, n):
    need_table(ctx, img)
    ctx.check('header xattr_ids', n, img.xattrs.header.xattr_ids)


def id_entry(ctx, img, i, ref=None, count=None, size=None):
    x = img.xattrs.entries[i]
    for label, want, got in (('xattr ref', ref, x.xattr), ('count', count, x.count), ('size', size, x.size)):
        if want is not None:
            ctx.check(f'id entry {i}: {label}', want, got)
    return x


def raw_blocks(ctx, img, raw, label='xattr'):
    """Every kv and id-entry block is stored raw (True) or compressed (False)."""
    for name, stream in (('kv', img.xattr_table), ('id-entry', img.xattrs.stream)):
        ctx.check(f'{label} {name} blocks compressed', [not raw] * len(stream.blocks), [b.compressed for b in stream.blocks])


def layout(ctx, img):
    """xattr_table_start below the first id block; index words end the image."""
    h, sb = img.xattrs.header, img.sb
    ctx.expect('xattr_table_start < first id block', h.xattr_table_start < img.xattrs.words[0],
               (h.xattr_table_start, img.xattrs.words))
    end = sb.xattr_id_table_start + 16 + 8 * len(img.xattrs.words)
    ctx.check('header + index end at bytes_used', sb.bytes_used, end)


def mounted(ctx, text='what the mounted reader returns (list, get, errors)'):
    ctx.unchecked(text)


# ---------------------------------------------------------------- edits of one entry

def base_one(ctx):
    """One file with user.test=value, -noX: the layout the how states."""
    one_file(ctx)
    img = mk(ctx, '-noX', *add('user.test=value'))
    n_ids(ctx, img, 1)
    ctx.check('superblock flags', '0x01c0', f'{img.sb.flags:#06x}')
    id_entry(ctx, img, 0, ref=0, count=1)
    e = xl(img, '/a')[0]
    ctx.check('entry 0 stream offset', 0, e.soff)
    ctx.check('entry (type, size, name)', (0, 4, b'test'), (e.type, e.size, e.name))
    ctx.check('name offset', (4, 4), e.layout['name'])
    ctx.check('vsize stream offset, vsize', (8, 5), (e.val.soff, e.val.vsize))
    ctx.check('value', b'value', e.value)
    return img, e


def type_edit(case, value, hexed):
    @route(case, 0)
    def f(ctx):
        img, e = base_one(ctx)
        img = ctx.edit(img, 0, e, value)
        e = xl(img, '/a')[0]
        ctx.check('type bytes', hexed, e.raw(0, 2).hex())
        ctx.check('the rest of the entry', (b'test', b'value'), (e.name, e.value))
        mounted(ctx)


@route('SQUASHFS-XATTR-004', 0)
def unknown_then_known(ctx):
    one_file(ctx)
    img = mk(ctx, '-noX', *add('user.test=value'), *add('user.zz=other'))
    n_ids(ctx, img, 1)
    id_entry(ctx, img, 0, ref=0, count=2)
    e = xl(img, '/a')[0]
    ctx.check('entry 0 (type, name), stream offset', (0, b'test', 0), (e.type, e.name, e.soff))
    img = ctx.edit(img, 0, e, 3)
    e, z = xl(img, '/a')
    ctx.check('type bytes', '0300', e.raw(0, 2).hex())
    ctx.check('the rest of the entry, and the one behind it', (b'test', b'value', 0, b'zz', b'other'), (e.name, e.value, z.type, z.name, z.value))
    mounted(ctx)


type_edit('SQUASHFS-XATTR-005', 255, 'ff00')
type_edit('SQUASHFS-XATTR-006', 512, '0002')


# ----------------------------------------------------------------


def long_name(ctx, img, n):
    need_table(ctx, img)
    e = xl(img, '/a')[0]
    ctx.check('stored name size', n, e.size)
    ctx.check('entry', (USER, b'a' * n, b'value'), (e.type, e.name, e.value))
    return e


@route('SQUASHFS-XATTR-009', 0)
def x009_mk(ctx):
    one_file(ctx)
    img = mk(ctx, *add(f'user.{"a" * 250}=value'))
    need_table(ctx, img)
    e = xl(img, '/a')[0]
    ctx.check('stored name size', 250, e.size)
    ctx.check('entry bytes', 263, e.nbytes + e.val.nbytes)
    ctx.check('value', b'value', e.value)
    ctx.check('kv blocks', 1, len(img.xattr_table.blocks))
    id_entry(ctx, img, 0, size=261)
    mounted(ctx)


@route('SQUASHFS-XATTR-009', 1)
def x009_gen(ctx):
    one_file(ctx)
    img = gdir(ctx, [('a', [f'user.{"a" * 250}=value'])])
    long_name(ctx, img, 250)
    mounted(ctx)


# ---------------------------------------------------------------- empty value

def empty_value(ctx, img, path='/a.txt'):
    need_table(ctx, img)
    ctx.check('entry', [(USER, b'e', b'')], triples(img, path))
    ctx.check('vsize', 0, xl(img, path)[0].val.vsize)
    mounted(ctx)


@route('SQUASHFS-XATTR-011', 0)
def x011_mk(ctx):
    one_file(ctx, 'a.txt', xattrs={'user.e': b''})
    img = mk(ctx, '-xattrs')
    empty_value(ctx, img)
    ctx.check('stream length', 9, img.xattr_table.length)


@route('SQUASHFS-XATTR-011', 1)
def x011_star(ctx):
    empty_value(ctx, sfs(ctx, [ctx.member('a.txt', data=b'x\n', xattrs={'user.e': ''})]))


@route('SQUASHFS-XATTR-011', 2)
def x011_gen(ctx):
    one_file(ctx, 'a.txt')
    empty_value(ctx, gdir(ctx, [('a.txt', ['user.e=""'])]))


@route('SQUASHFS-XATTR-011', 3)
def x011_t2s(ctx):
    empty_value(ctx, t2s(ctx, [ctx.member('a.txt', data=b'x\n', xattrs={'user.e': ''})]))


@route('SQUASHFS-XATTR-011', 4)
def x011_edit(ctx):
    one_file(ctx, 'a.txt')
    img = mk(ctx, '-noX', '-xattrs', *add('user.e=x'))
    n_ids(ctx, img, 1)
    e = xl(img, '/a.txt')[0]
    ctx.check('vsize stream offset', 5, e.val.soff)
    img = ctx.edit(img, 0, e.val, 0)
    empty_value(ctx, img)


# ----------------------------------------------------------------


@route('SQUASHFS-XATTR-019', 0)
def x019_mk(ctx):
    v = ctx.random(65536, 'huge')
    one_file(ctx, 'a.txt')
    b64 = base64.b64encode(v).decode()
    ctx.check('base64 characters', 87384, len(b64))
    img = mk(ctx, '-noX', '-xattrs', *add('user.huge=0s' + b64))
    need_table(ctx, img)
    e = xl(img, '/a.txt')[0]
    ctx.check('type', 0x100, e.type)
    ctx.check('value', v, e.value)
    ctx.check('OOL record bytes', 65540, e.ool_val.nbytes)
    ctx.check('blocks of the OOL record', 9, -(-e.ool_val.nbytes // 8192))
    mounted(ctx)


@route('SQUASHFS-XATTR-019', 1)
def x019_gen(ctx):
    v = ctx.random(65536, 'huge')
    one_file(ctx, 'a.txt')
    img = gdir(ctx, [('a.txt', ['user.huge=0s' + base64.b64encode(v).decode()])])
    need_table(ctx, img)
    e = xl(img, '/a.txt')[0]
    ctx.check('inline', (0, 65536), (e.type, len(e.value)))
    ctx.check('value', v, e.value)
    mounted(ctx)


BIN = bytes.fromhex('00ff0180fe00ab')


def binary(ctx, img):
    need_table(ctx, img)
    ctx.check('entry', [(0, b'bin', BIN)], triples(img, '/a.txt'))
    ctx.check('vsize', 7, xl(img, '/a.txt')[0].val.vsize)
    mounted(ctx)


@route('SQUASHFS-XATTR-020', 0)
def x020_mk(ctx):
    one_file(ctx, 'a.txt')
    binary(ctx, mk(ctx, '-xattrs', *add('user.bin=0x00ff0180fe00ab')))


@route('SQUASHFS-XATTR-020', 1)
def x020_gen(ctx):
    one_file(ctx, 'a.txt')
    binary(ctx, gdir(ctx, [('a.txt', ['user.bin=0x00ff0180fe00ab'])]))


# ---------------------------------------------------------------- the list over 64 KiB

def v500(ctx):
    vals = [ctx.random(128, f'v{i}') for i in range(500)]
    ctx.check('500 distinct values', 500, len(set(vals)))
    return vals


def over_target(ctx, img, vals):
    need_table(ctx, img)
    es = xl(img, '/a.txt')
    ctx.need('entries', 500, len(es))
    ctx.check('every entry type', {0x100}, {e.type for e in es})
    ctx.check('names', [b'k%03d' % i for i in range(500)], [e.name for e in es])
    ctx.check('values', vals, [e.value for e in es])
    ctx.check('OOL record bytes', {132}, {e.ool_val.nbytes for e in es})
    ctx.check('OOL records span', (0, 66000), (min(e.ool_val.soff for e in es), max(e.ool_val.soff for e in es) + 132))
    ctx.check('list stream offset', 66000, es[0].soff)
    ctx.check('list bytes', 10000, es[-1].soff + es[-1].nbytes + es[-1].val.nbytes - es[0].soff)
    ctx.check('block 8 start', 65552, img.xattr_table.blocks[8].start)
    ctx.check('offset in block 8', 464, es[0].soff - img.xattr_table.blocks[8].soff)
    id_entry(ctx, img, 0, ref=(65552 << 16) | 464, count=500, size=69000)
    mounted(ctx)


@route('SQUASHFS-XATTR-021', 0)
def x021_mk(ctx):
    vals = v500(ctx)
    one_file(ctx, 'a.txt')
    b = [base64.b64encode(v).decode() for v in vals]
    ctx.check('base64 characters, padding', (172, 1), (len(b[0]), b[0].count('=')))
    img = mk(ctx, '-noX', '-xattrs', *add(*(f'user.k{i:03d}=0s{x}' for i, x in enumerate(b))))
    over_target(ctx, img, vals)


@route('SQUASHFS-XATTR-021', 1)
def x021_star(ctx):
    vals = v500(ctx)
    img = sfs(ctx, [ctx.member('a.txt', data=b'x\n', xattrs={f'user.k{i:03d}': v for i, v in enumerate(vals)})], '-noX')
    over_target(ctx, img, vals)


# ---------------------------------------------------------------- the id table's size


def many(ctx, n, writer, *opts):
    """n files f0001.. each with user.id=v<n>."""
    names = [f'f{i:04d}' for i in range(1, n + 1)]
    for i, name in enumerate(names, 1):
        if writer == 'mk':
            ctx.file('src/' + name, b'', xattrs={'user.id': b'v%04d' % i})
        else:
            ctx.file('src/' + name, b'')
    if writer == 'mk':
        img = mk(ctx, '-xattrs', *opts)
    else:
        img = gdir(ctx, [(name, [f'user.id=v{i:04d}']) for i, name in enumerate(names, 1)])
    n_ids(ctx, img, n)
    bad = [name for i, name in enumerate(names, 1) if triples(img, '/' + name) != [(0, b'id', b'v%04d' % i)]]
    ctx.check('files without their own user.id', [], bad[:5])
    return img


def id_blocks(ctx, img, n, blocks, last):
    ctx.check('id metadata blocks', blocks, len(img.xattrs.stream.blocks))
    ctx.check('index array bytes', 8 * blocks, 8 * len(img.xattrs.words))
    ctx.check('id block payloads', [8192] * (blocks - 1) + [last], [len(b.data) for b in img.xattrs.stream.blocks])
    ctx.check('bytes_used', img.sb.xattr_id_table_start + 16 + 8 * blocks, img.sb.bytes_used)
    ctx.check('id n-1 is the last entry of the last block', (n - 1) * 16, img.xattrs.entries[n - 1].soff)


def gaps(img):
    w = img.xattrs.words
    return [b - a for a, b in zip(w, w[1:])]


def x025(writer):
    def f(ctx):
        img = many(ctx, 512, writer)
        id_blocks(ctx, img, 512, 1, 8192)
        ctx.check('id 511 offset in block 0', 8176, img.xattrs.entries[511].soff)
        mounted(ctx)
    return f


def x026(writer):
    def f(ctx):
        img = many(ctx, 513, writer, *(['-noX'] if writer == 'mk' else []))
        id_blocks(ctx, img, 513, 2, 16)
        ctx.check('header: xattr_ids at offset 8', (8, 4), img.xattrs.header.layout['xattr_ids'])
        if writer == 'mk':
            ctx.check('table[1]-table[0]', [8194], gaps(img))
        else:
            ctx.expect('0 < table[1]-table[0] <= 8194', 0 < gaps(img)[0] <= 8194, gaps(img))
        mounted(ctx)
    return f


route('SQUASHFS-XATTR-025', 0)(x025('mk'))
route('SQUASHFS-XATTR-025', 1)(x025('gen'))
route('SQUASHFS-XATTR-026', 0)(x026('mk'))
route('SQUASHFS-XATTR-026', 1)(x026('gen'))


def hundred(ctx):
    return {f'f{i:03d}': (b'%03d' % i) + b'v' * 97 for i in range(100)}


def later_blocks(ctx, img, vals):
    n_ids(ctx, img, 100)
    ctx.check('every file lists its value', [], [n for n, v in vals.items() if triples(img, '/' + n) != [(0, b'k', v)]][:5])
    es = [img.xattr_list(i)[0] for i in range(100)]
    ctx.check('one list is 109 bytes', {109}, {e.nbytes + e.val.nbytes for e in es})
    ctx.check('id 76 starts at stream offset', 8284, es[76].soff)
    start = img.xattr_table.blocks[1].start
    ctx.check('id 76 ref', (start << 16) | 92, img.xattrs.entries[76].xattr)
    return start


@route('SQUASHFS-XATTR-029', 0)
def x029_mk(ctx):
    vals = hundred(ctx)
    for n, v in vals.items():
        ctx.file('src/' + n, b'', xattrs={'user.k': v})
    img = mk(ctx, '-xattrs', '-noX')
    ctx.check('block 1 start', 8194, later_blocks(ctx, img, vals))
    mounted(ctx)


@route('SQUASHFS-XATTR-029', 1)
def x029_gen(ctx):
    vals = hundred(ctx)
    for n in vals:
        ctx.file('src/' + n, b'')
    img = gdir(ctx, [(n, ['user.k=' + v.decode()]) for n, v in vals.items()])
    start = later_blocks(ctx, img, vals)
    ctx.check('block part = stored size of block 0 + 2', 2 + img.xattr_table.blocks[0].stored, start)
    ctx.expect('block part is nonzero', start > 0, start)
    mounted(ctx)


# ---------------------------------------------------------------- id entry and header fields


@route('SQUASHFS-XATTR-031', 0)
def x031(ctx):
    one_file(ctx, 'f')
    img = mk(ctx, '-xattrs', *add('security.k=v'), '-noX')
    n_ids(ctx, img, 1)
    ctx.check('id block stored raw', False, img.xattrs.stream.blocks[0].compressed)
    x = img.xattrs.entries[0]
    ctx.check('entry 0 stream offset, count', (0, 1), (x.soff, x.count))
    img = ctx.edit(img, 0, x, 0)
    ctx.check('count', 0, img.xattrs.entries[0].count)
    mounted(ctx)


@route('SQUASHFS-XATTR-033', 1)
def x033(ctx):
    v = b'k' * 200
    one_file(ctx, 'f', xattrs={'user.k': v, 'user.s': b'small'})
    img = mk(ctx, '-xattrs')
    need_table(ctx, img)

    def look(img):
        es = {e.name: e for e in xl(img, '/f')}
        ctx.check('user.k: type, vsize, value', (0x100, 8, v), (es[b'k'].type, es[b'k'].val.vsize, es[b'k'].value))
        ctx.check('user.s', b'small', es[b's'].value)
    look(img)
    h = img.xattrs.header
    ctx.check('header position is superblock offset 56', (56, 8), img.sb.layout['xattr_id_table_start'])
    img = ctx.edit(img, 0, h, bytes.fromhex('efbeadde'))
    ctx.check('unused', 0xDEADBEEF, img.xattrs.header.unused)
    look(img)
    mounted(ctx)


# ---------------------------------------------------------------- table storage

def a1_tree(ctx, host):
    for n in ('f1', 'f2'):
        one_file(ctx, n, xattrs={'user.a': b'1'} if host else None)


def has_a(ctx, img, paths=('/f1', '/f2')):
    for p in paths:
        ctx.check(p, [(0, b'a', b'1')], triples(img, p))


def compressed_big(ctx, run):
    one_file(ctx, 'f', xattrs={'user.big': b'ab' * 500})
    one_file(ctx, 'g', xattrs={'user.a': b'1'})
    img = run(ctx)
    need_table(ctx, img)
    ctx.check('kv blocks compressed', [True], [b.compressed for b in img.xattr_table.blocks])
    ctx.check('flag NOX', False, img.flag('NOX'))
    ctx.check('user.big', b'ab' * 500, {e.name: e.value for e in xl(img, '/f')}.get(b'big'))
    mounted(ctx)


@route('SQUASHFS-XATTR-035', 0)
def x035_mk(ctx):
    compressed_big(ctx, lambda c: mk(c, '-xattrs'))


@route('SQUASHFS-XATTR-035', 1)
def x035_gen(ctx):
    compressed_big(ctx, gkeep)


@route('SQUASHFS-XATTR-036', 0)
def x036(ctx):
    a1_tree(ctx, True)
    img = mk(ctx, '-xattrs', '-noX')
    need_table(ctx, img)
    raw_blocks(ctx, img, True)
    for b in img.xattr_table.blocks + img.xattrs.stream.blocks:
        ctx.check('block header', f'{0x8000 | len(b.data):#06x}', f'{b.hdr:#06x}')
    ctx.check('superblock flags', '0x01c0', f'{img.sb.flags:#06x}')
    has_a(ctx, img)
    mounted(ctx)


# ---------------------------------------------------------------- superblock


@route('SQUASHFS-XATTR-040', 0)
def x040(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'1'})
    img = mk(ctx, '-xattrs')
    ctx.check('base flags', '0x00c0', f'{img.sb.flags:#06x}')
    img = ctx.edit(img, 0, img.sb, 0x02C0)
    ctx.check('flag NO_XATTRS', True, img.flag('NO_XATTR'))
    ctx.check('user.a', [(0, b'a', b'1')], triples(img, '/f'))
    mounted(ctx)


# ---------------------------------------------------------------- mixed and none


@route('SQUASHFS-XATTR-058', 0)
def x058(ctx):
    one_file(ctx, 'a', xattrs={'user.k': b'v1'})
    one_file(ctx, 'b')
    ctx.hardlink('src/c', 'src/b')
    img = mk(ctx, '-xattrs')
    ctx.check('base flags', '0x00c0', f'{img.sb.flags:#06x}')
    h = img.xattrs.header
    start, size = h.xattr_table_start, img.size
    ids_end = img.ids.word_pos + 8 * len(img.ids.words)
    ctx.check('xattr_table_start is the end of the id index', ids_end, start)
    img = ctx.edit(img, 0, img.sb, b'\xff' * 8)
    img = ctx.edit(img, 1, img.sb, bytes.fromhex('c002'))
    img = ctx.edit(img, 2, img.sb, start)
    ctx.check('bytes_used', ids_end, img.sb.bytes_used)
    ctx.check('a keeps index 0', 0, img.lookup('/a').xattr)
    ctx.check('no xattr table is read', True, img.xattrs is None)
    ctx.check('file length unchanged', size, img.size)
    mounted(ctx)


# ----------------------------------------------------------------


def prefixed_ool(case, prefix, ptype, hexed):
    @route(case, 0)
    def gen(ctx):
        v = 'V' * 20
        img = gpack(ctx, [content(ctx, 'a'), content(ctx, 'b')], [('a', [f'{prefix}.a={v}']), ('b', [f'{prefix}.b={v}'])])
        n_ids(ctx, img, 2)
        a, b = xl(img, '/a')[0], xl(img, '/b')[0]
        ctx.check('a type', ptype, a.type)
        ctx.need('b type', ptype | OOL, b.type)
        ctx.check('b type bytes', hexed, f'{b.type & 0xFF:02x} {b.type >> 8:02x}')
        ctx.check('b vsize', 8, b.val.vsize)
        ctx.check('b ref is a value record', img.xattr_table.ref(a.val.soff), (b.val.ref >> 16, b.val.ref & 0xFFFF))
        ctx.check('b value', v.encode(), b.value)
        mounted(ctx)

    @route(case, 1)
    def mks(ctx):
        one_file(ctx, 'a')
        t = 'a' * 200
        img = mk(ctx, *add(f'{prefix}.big={t}'))
        n_ids(ctx, img, 1)
        e = xl(img, '/a')[0]
        ctx.check('type', ptype | OOL, e.type)
        ctx.check('value', t.encode(), e.value)
        ctx.check('root shares the set', idx(img, '/a'), idx(img, '/'))
        mounted(ctx)


prefixed_ool('SQUASHFS-XATTR-067', 'security', SECURITY, '02 01')


# ---------------------------------------------------------------- OOL seen by list; names


def cafe(ctx, img):
    need_table(ctx, img)
    e = xl(img, '/a')[0]
    ctx.check('name bytes, size', (b'caf\xc3\xa9', 5), (e.name, e.size))
    ctx.check('value', b'v', e.value)
    mounted(ctx)


@route('SQUASHFS-XATTR-069', 0)
def x069_mk(ctx):
    one_file(ctx)
    cafe(ctx, mk(ctx, *add(ctx.route['options'][1])))


@route('SQUASHFS-XATTR-069', 1)
def x069_gen(ctx):
    one_file(ctx)
    cafe(ctx, gdir(ctx, [('a', ['user.café=v'])]))


@route('SQUASHFS-XATTR-069', 2)
def x069_edit(ctx):
    one_file(ctx)
    img = mk(ctx, '-noI', '-noD', '-noF', '-noX', *add('user.ab=v'))
    need_table(ctx, img)
    e = xl(img, '/a')[0]
    ctx.check('entry at stream 0, name at 4', (0, 4, b'ab'), (e.soff, e.soff + e.layout['name'][0], e.name))
    pos = img.xattrs.header.xattr_table_start + 2 + 4
    ctx.check('stored name position', pos, e.byte_pos(4))
    img = ctx.edit(img, 0, e, bytes.fromhex('fffe'))
    e = xl(img, '/a')[0]
    ctx.check('name, size, value', (b'\xff\xfe', 2, b'v'), (e.name, e.size, e.value))
    mounted(ctx)


# ----------------------------------------------------------------

@route('SQUASHFS-XATTR-076', 0)
def x076(ctx):
    one_file(ctx)
    img = mk(ctx, '-noI', '-noD', '-noF', '-noX', *add('user.big=' + A200))
    need_table(ctx, img)
    e = xl(img, '/a')[0]
    ctx.check('OOL record offset, bytes', (0, 204), (e.ool_val.soff, e.ool_val.nbytes))
    ctx.check('entry, inline vsize, ref offsets', (204, 211, 215), (e.soff, e.val.soff, e.val.soff + 4))
    img = ctx.edit(img, 0, e.val, 4)
    ctx.check('vsize', 4, xl(img, '/a')[0].val.vsize)
    r = ctx.run('unsquashfs', '-d', 'x', 'out.sqfs', ok=None)
    ctx.expect('unsquashfs refuses the image', r.rc != 0 or 'corrupt' in r.text.lower(), r.tail)
    mounted(ctx)


@route('SQUASHFS-XATTR-077', 0)
def x077(ctx):
    one_file(ctx)
    img = mk(ctx, '-noI', '-noD', '-noF', '-noX', *add('user.aa=v1', 'user.ab=v2'))
    need_table(ctx, img)
    e0, e1 = xl(img, '/a')
    ctx.check('entry 0, entry 1, name 1 offsets', (0, 12, 16), (e0.soff, e1.soff, e1.soff + 4))
    ctx.check('stored position', img.xattrs.header.xattr_table_start + 2 + 17, e1.byte_pos(5))
    img = ctx.edit(img, 0, img.at(e1.pos), 0x61)
    ctx.check('entries', [(0, b'aa', b'v1'), (0, b'aa', b'v2')], triples(img, '/a'))
    id_entry(ctx, img, 0, count=2)
    mounted(ctx)


def ab_abc(ctx, img):
    need_table(ctx, img)
    ctx.check('entries', [(0, b'ab', b'v1'), (0, b'abc', b'v2')], triples(img, '/a'))
    mounted(ctx)


@route('SQUASHFS-XATTR-078', 0)
def x078_mk(ctx):
    one_file(ctx)
    ab_abc(ctx, mk(ctx, *add('user.ab=v1', 'user.abc=v2')))


@route('SQUASHFS-XATTR-078', 1)
def x078_gen(ctx):
    one_file(ctx)
    ab_abc(ctx, gdir(ctx, [('a', ['user.abc=v2', 'user.ab=v1'])]))


XS = [(0, b'x', b'u'), (1, b'x', b't'), (2, b'x', b's')]


@route('SQUASHFS-XATTR-079', 0)
def x079_mk(ctx):
    one_file(ctx, 'f', xattrs={'user.x': b'u', 'trusted.x': b't', 'security.x': b's'})
    img = mk(ctx, '-xattrs')
    need_table(ctx, img)
    ctx.check('one set of three', XS, sorted(triples(img, '/f')))
    ctx.note('stored order ' + repr([t for t, _, _ in triples(img, '/f')]))
    with ctx.variant('-xattrs-add'):
        ctx.file('src/f', b'x\n')
        img = mk(ctx, '-xattrs', *add('user.x=u', 'trusted.x=t', 'security.x=s'))
        ctx.check('stored order security, trusted, user', XS[::-1], triples(img, '/f'))
    mounted(ctx)


@route('SQUASHFS-XATTR-079', 1)
def x079_gen(ctx):
    one_file(ctx, 'f')
    img = gdir(ctx, [('f', ['security.x=s', 'trusted.x=t', 'user.x=u'])])
    need_table(ctx, img)
    ctx.check('stored order user, trusted, security', XS, triples(img, '/f'))
    ctx.check('name sizes', [1, 1, 1], [e.size for e in xl(img, '/f')])
    mounted(ctx)


# ----------------------------------------------------------------


not_checkable('SQUASHFS-XATTR-033', 0, 'special tool build',
              'needs squashfs-tools 4.4 (built and run by hand 2026-12-22: the field held three different nonzero values in three runs)')
