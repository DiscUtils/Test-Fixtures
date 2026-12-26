"""SQUASHFS-XATTR: the xattr id table, the key/value blocks and the inodes' xattr index."""
import base64
import os
import re
import shutil
import tempfile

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


# ---------------------------------------------------------------- one pair per prefix

def one_mk(ctx, prefix, ptype):
    one_file(ctx)
    img = mk(ctx, *add(f'{prefix}.test=value'))
    n_ids(ctx, img, 1)
    for p in ('/a',):
        ctx.check(f'{p}: entries', [(ptype, b'test', b'value')], triples(img, p))
        e = xl(img, p)[0]
        ctx.check('entry size field', 4, e.size)
        ctx.check('vsize', 5, e.val.vsize)
    return img


@route('SQUASHFS-XATTR-001', 0)
def x001_mk(ctx):
    img = one_mk(ctx, 'user', USER)
    ctx.check('root inode type', 8, img.root.inode_type)
    ctx.check('root xattr index', 0, img.root.xattr)
    a = img.lookup('/a')
    ctx.check('/a inode type', 9, a.inode_type)
    ctx.check('/a xattr index', 0, a.xattr)
    ctx.check('lreg xattr (offset, size)', (52, 4), a.layout['xattr'])
    id_entry(ctx, img, 0, ref=0, count=1, size=15)
    ctx.check('superblock flags', '0x00c0', f'{img.sb.flags:#06x}')
    mounted(ctx)


def one_gen(ctx, prefix, ptype):
    one_file(ctx)
    img = gdir(ctx, [('a', [f'{prefix}.test=value'])])
    n_ids(ctx, img, 1)
    ctx.check('/a: entries', [(ptype, b'test', b'value')], triples(img, '/a'))
    return img


@route('SQUASHFS-XATTR-001', 1)
def x001_gen(ctx):
    img = one_gen(ctx, 'user', USER)
    id_entry(ctx, img, 0, ref=0, count=1, size=4 + 4 + 4 + 5)
    h = img.xattrs.header
    ctx.expect('order: kv blocks, id entries, header',
               h.xattr_table_start < img.xattrs.words[0] < img.sb.xattr_id_table_start,
               (h.xattr_table_start, img.xattrs.words, img.sb.xattr_id_table_start))
    mounted(ctx)


def prefix_case(case, prefix, ptype):
    @route(case, 0)
    def a(ctx):
        img = one_mk(ctx, prefix, ptype)
        id_entry(ctx, img, 0, count=1)
        mounted(ctx)

    @route(case, 1)
    def b(ctx):
        img = one_gen(ctx, prefix, ptype)
        id_entry(ctx, img, 0, count=1)
        mounted(ctx)


prefix_case('SQUASHFS-XATTR-002', 'trusted', TRUSTED)
prefix_case('SQUASHFS-XATTR-003', 'security', SECURITY)


# ---------------------------------------------------------------- edits of one entry

def base_one(ctx):
    """The base of SQUASHFS-XATTR-001 with -noX: the layout the how states."""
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


@route('SQUASHFS-XATTR-008', 0)
def x008_edit(ctx):
    img, e = base_one(ctx)
    length = img.xattr_table.length
    img = ctx.edit(img, 0, e, 0)
    img = ctx.edit(img, 1, img.at(e.pos), 9)
    e = xl(img, '/a')[0]
    ctx.check('name', b'', e.name)
    ctx.check('value', bytes.fromhex('05000000') + b'value', e.value)
    ctx.check('stream length unchanged', length, img.xattr_table.length)
    id_entry(ctx, img, 0, count=1)
    mounted(ctx)


@route('SQUASHFS-XATTR-008', 1)
def x008_mk(ctx):
    one_file(ctx)
    img = mk(ctx, *add('user.=value'))
    need_table(ctx, img)
    ctx.check('/a: entries', [(USER, b'', b'value')], triples(img, '/a'))
    mounted(ctx)


# ----------------------------------------------------------------

@route('SQUASHFS-XATTR-007', 0)
def x007_mk(ctx):
    one_file(ctx)
    img = mk(ctx, *add('user.k1=value1', 'trusted.k2=value2', 'security.k3=value3'))
    n_ids(ctx, img, 1)
    want = [(SECURITY, b'k3', b'value3'), (TRUSTED, b'k2', b'value2'), (USER, b'k1', b'value1')]
    for p in ('/', '/a'):
        ctx.check(f'{p}: entries in order', want, triples(img, p))
    id_entry(ctx, img, 0, count=3, size=49)
    mounted(ctx)


@route('SQUASHFS-XATTR-007', 1)
def x007_gen(ctx):
    one_file(ctx)
    img = gdir(ctx, [('a', ['security.k3=value3', 'trusted.k2=value2', 'user.k1=value1'])])
    n_ids(ctx, img, 1)
    ctx.check('entries in order', [(USER, b'k1', b'value1'), (TRUSTED, b'k2', b'value2'), (SECURITY, b'k3', b'value3')],
              triples(img, '/a'))
    id_entry(ctx, img, 0, count=3)
    ctx.check('kv blocks', 1, len(img.xattr_table.blocks))
    mounted(ctx)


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


@route('SQUASHFS-XATTR-010', 0)
def x010_mk(ctx):
    one_file(ctx)
    img = mk(ctx, *add(f'user.{"a" * 300}=value'))
    long_name(ctx, img, 300)
    mounted(ctx)


@route('SQUASHFS-XATTR-010', 1)
def x010_gen(ctx):
    one_file(ctx)
    img = gdir(ctx, [('a', [f'user.{"a" * 300}=value'])])
    long_name(ctx, img, 300)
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

@route('SQUASHFS-XATTR-012', 0)
def x012_mk(ctx):
    one_file(ctx, 'a.txt')
    img = mk(ctx, '-xattrs', *add('user.comment=hello'))
    n_ids(ctx, img, 1)
    ctx.check('a.txt', [(USER, b'comment', b'hello')], triples(img, '/a.txt'))
    ctx.check('root shares the list', 0, idx(img, '/'))
    ctx.check('stream length', 20, img.xattr_table.length)
    mounted(ctx)


@route('SQUASHFS-XATTR-012', 1)
def x012_gen(ctx):
    one_file(ctx, 'a.txt')
    img = gdir(ctx, [('a.txt', ['user.comment=hello'])])
    n_ids(ctx, img, 1)
    ctx.check('a.txt, inline', [(0, b'comment', b'hello')], triples(img, '/a.txt'))
    mounted(ctx)


@route('SQUASHFS-XATTR-013', 0)
def x013_mk(ctx):
    one_file(ctx, 'a.txt')
    opt = ctx.route['options'][-1].split(' ', 1)[1]
    ctx.check('the option value is 128 A', 'A' * 128, opt.split('=', 1)[1])
    img = mk(ctx, '-xattrs', *add(opt))
    need_table(ctx, img)
    ctx.check('a.txt, inline', [(0, b'big', b'A' * 128)], triples(img, '/a.txt'))
    ctx.check('stream length', 139, img.xattr_table.length)
    mounted(ctx)


@route('SQUASHFS-XATTR-013', 1)
def x013_gen(ctx):
    one_file(ctx, 'a.txt')
    img = gdir(ctx, [('a.txt', ['user.big=0x' + '41' * 128])])
    need_table(ctx, img)
    ctx.check('a.txt, inline', [(0, b'big', b'A' * 128)], triples(img, '/a.txt'))
    mounted(ctx)


@route('SQUASHFS-XATTR-014', 0)
def x014(ctx):
    one_file(ctx, 'a.txt')
    opt = ctx.route['options'][-1].split(' ', 1)[1]
    img = mk(ctx, '-noX', '-xattrs', *add(opt))
    n_ids(ctx, img, 1)
    e = xl(img, '/a.txt')[0]
    ctx.check('entry (type, name, value)', (0x100, b'big', b'A' * 129), (e.type, e.name, e.value))
    ctx.check('list starts at stream offset', 133, e.soff)
    ctx.check('(vsize, ref)', (8, 0), (e.val.vsize, e.val.ref))
    ctx.check('entry bytes', 19, e.nbytes + e.val.nbytes)
    ctx.check('OOL record vsize', 129, e.ool_val.vsize)
    ctx.check('OOL record stream offset', 0, e.ool_val.soff)
    id_entry(ctx, img, 0, ref=133, count=1)
    a = img.lookup('/a.txt')
    ctx.check('lreg type, index', (9, 0), (a.inode_type, a.xattr))
    ctx.check('lreg xattr (offset, size)', (52, 4), a.layout['xattr'])
    mounted(ctx)


@route('SQUASHFS-XATTR-015', 0)
def x015_gen(ctx):
    one_file(ctx, 'a.txt')
    one_file(ctx, 'b.txt')
    v = '0x' + '42' * 16
    img = gdir(ctx, [('a.txt', [f'user.a={v}']), ('b.txt', [f'user.b={v}'])])
    n_ids(ctx, img, 2)
    a, b = xl(img, '/a.txt')[0], xl(img, '/b.txt')[0]
    ctx.check('a: inline', (0, b'B' * 16), (a.type, a.value))
    ctx.check('a value struct stream offset', 5, a.val.soff)
    ctx.need('b: type', 0x100, b.type)
    ctx.check('b: (vsize, ref)', (8, 5), (b.val.vsize, b.val.ref))
    ctx.check('b: value', b'B' * 16, b.value)
    mounted(ctx)


@route('SQUASHFS-XATTR-015', 1)
def x015_mk(ctx):
    vals = re.findall(r'-v 0x([0-9a-f]+)', ctx.route['how'])
    ctx.check('the how sets one 200-byte value twice', (2, 1, 200), (len(vals), len(set(vals)), len(vals[0]) // 2))
    v = bytes.fromhex(vals[0])
    one_file(ctx, 'a.txt', xattrs={'user.a': v})
    one_file(ctx, 'b.txt', xattrs={'user.b': v})
    img = mk(ctx, '-noX', '-xattrs')
    n_ids(ctx, img, 2)
    a, b = xl(img, '/a.txt')[0], xl(img, '/b.txt')[0]
    ctx.check('both OOL', (0x100, 0x100), (a.type, b.type))
    ctx.check('same reference', a.val.ref, b.val.ref)
    ctx.check('values', (v, v), (a.value, b.value))
    ctx.check('value stored once: stream length', 204 + 17 + 17, img.xattr_table.length)
    mounted(ctx)


# ----------------------------------------------------------------

@route('SQUASHFS-XATTR-016', 0)
def x016(ctx):
    blocks = []
    vals = {i: ctx.random(4000, f'k{i}') for i in (1, 2, 3)}
    v = b'V' * 20
    for i in range(1, 6):
        one_file(ctx, f'f{i}')
    for i in (1, 2, 3):
        blocks.append((f'f{i}', [f'user.k{i}=0x{vals[i].hex()}']))
    blocks += [('f4', ['user.s=' + v.decode()]), ('f5', ['user.t=' + v.decode()])]
    img = gdir(ctx, blocks)
    n_ids(ctx, img, 5)
    f4, f5 = xl(img, '/f4')[0], xl(img, '/f5')[0]
    ctx.check('f4 entry, name, value struct stream offsets', (12030, 12034, 12035),
              (f4.soff, f4.soff + 4, f4.val.soff))
    ctx.check('block 0 raw, stored size', (False, 8192),
              (img.xattr_table.blocks[0].compressed, img.xattr_table.blocks[0].stored))
    ctx.check('block 1 start', 8194, img.xattr_table.blocks[1].start)
    ctx.need('f5 type', 0x100, f5.type)
    ctx.check('f5 reference', (8194 << 16) | 3843, f5.val.ref)
    ctx.check('f4, f5 values', (v, v), (f4.value, f5.value))
    mounted(ctx)


@route('SQUASHFS-XATTR-017', 0)
def x017_gen(ctx):
    for n in ('f1', 'f2', 'f3'):
        one_file(ctx, n)
    img = gdir(ctx, [('f1', ['user.a=' + 'X' * 20]), ('f2', ['user.s=' + 'V' * 20]), ('f3', ['user.t=' + 'V' * 20])])
    n_ids(ctx, img, 3)
    f1, f2, f3 = (xl(img, p)[0] for p in ('/f1', '/f2', '/f3'))
    ctx.check('f1 entry (offset, bytes)', (0, 29), (f1.soff, f1.nbytes + f1.val.nbytes))
    ctx.check('f2 value struct offset', 34, f2.val.soff)
    ctx.need('f3 type', 0x100, f3.type)
    ctx.check('f3 reference', 34, f3.val.ref)
    ctx.check('f3 value', b'V' * 20, f3.value)
    mounted(ctx)


@route('SQUASHFS-XATTR-017', 1)
def x017_mk(ctx):
    one_file(ctx, 'a', xattrs={'user.a': ctx.random(129, 'a')})
    one_file(ctx, 'b', xattrs={'user.b': ctx.random(129, 'b')})
    img = mk(ctx, '-noX', '-xattrs')
    n_ids(ctx, img, 2)
    a, b = xl(img, '/a')[0], xl(img, '/b')[0]
    ctx.check('both OOL', (0x100, 0x100), (a.type, b.type))
    ctx.check('references', (0, 150), (a.val.ref, b.val.ref))
    ctx.check('values', (ctx.random(129, 'a'), ctx.random(129, 'b')), (a.value, b.value))
    mounted(ctx)


@route('SQUASHFS-XATTR-018', 0)
def x018_mk(ctx):
    v = ctx.random(40000, 'big')
    one_file(ctx, 'a.txt', xattrs={'user.big': v})
    img = mk(ctx, '-noX', '-xattrs')
    need_table(ctx, img)
    e = xl(img, '/a.txt')[0]
    ctx.check('type', 0x100, e.type)
    ctx.check('value', v, e.value)
    ctx.check('value record (offset, bytes)', (0, 40004), (e.ool_val.soff, e.ool_val.nbytes))
    ctx.check('kv blocks', 5, len(img.xattr_table.blocks))
    ctx.check('list stream offset', 40004, e.soff)
    ctx.check('list block offset', 7236, e.soff - img.xattr_table.blocks[4].soff)
    ctx.check('full blocks stored 2+8192', [8192] * 4, [b.stored for b in img.xattr_table.blocks[:4]])
    id_entry(ctx, img, 0, ref=(4 * 8194 << 16) | 7236)
    mounted(ctx)


@route('SQUASHFS-XATTR-018', 1)
def x018_gen(ctx):
    v = ctx.random(40000, 'big')
    one_file(ctx, 'a.txt')
    img = gdir(ctx, [('a.txt', ['user.big=0x' + v.hex()])])
    need_table(ctx, img)
    e = xl(img, '/a.txt')[0]
    ctx.check('inline', (0, v), (e.type, e.value))
    ctx.check('entry header bytes', 7, e.nbytes)
    ctx.check('kv blocks', 5, len(img.xattr_table.blocks))
    mounted(ctx)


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


# ---------------------------------------------------------------- tools-ng inline / out of line

@route('SQUASHFS-XATTR-022', 0)
def x022(ctx):
    v = 'V' * 20
    one_file(ctx, 'a')
    one_file(ctx, 'b')
    img = gdir(ctx, [('a', [f'user.a={v}']), ('b', [f'user.b={v}'])])
    n_ids(ctx, img, 2)
    a, b = xl(img, '/a')[0], xl(img, '/b')[0]
    ctx.check('a inline', (0, v.encode()), (a.type, a.value))
    ctx.need('b type', 0x100, b.type)
    ctx.check('b vsize', 8, b.val.vsize)
    ctx.check('b ref is a value record', img.xattr_table.ref(a.val.soff), (b.val.ref >> 16, b.val.ref & 0xFFFF))
    ctx.check('b value', v.encode(), b.value)
    mounted(ctx)


def all_inline(ctx, img):
    need_table(ctx, img)
    for n, v in (('a', b'one'), ('b', b'two'), ('c', b'three')):
        ctx.check(n, [(0, b'k', v)], triples(img, '/' + n))
    mounted(ctx)


@route('SQUASHFS-XATTR-023', 0)
def x023_gen(ctx):
    for n in 'abc':
        one_file(ctx, n)
    all_inline(ctx, gdir(ctx, [('a', ['user.k=one']), ('b', ['user.k=two']), ('c', ['user.k=three'])]))


@route('SQUASHFS-XATTR-023', 1)
def x023_mk(ctx):
    for n, v in (('a', b'one'), ('b', b'two'), ('c', b'three')):
        one_file(ctx, n, xattrs={'user.k': v})
    all_inline(ctx, mk(ctx, '-xattrs'))


# ---------------------------------------------------------------- the id table's size

def one_id(ctx, img):
    n_ids(ctx, img, 1)
    ctx.check('header xattr_table_start', img.xattr_table.blocks[0].pos, img.xattrs.header.xattr_table_start)
    ctx.check('header unused', 0, img.xattrs.header.unused)
    ctx.check('index words', 1, len(img.xattrs.words))
    ctx.check('id blocks', 1, len(img.xattrs.stream.blocks))
    ctx.check('id block bytes', 16, len(img.xattrs.stream.blocks[0].data))
    ctx.check('bytes_used', img.sb.xattr_id_table_start + 16 + 8, img.sb.bytes_used)
    for p in ('/d/f1', '/d/f2'):
        ctx.check(f'{p}', [(0, b'k', b'v')], triples(img, p))
    mounted(ctx)


@route('SQUASHFS-XATTR-024', 0)
def x024_mk(ctx):
    one_file(ctx, 'd/f1')
    one_file(ctx, 'd/f2')
    img = mk(ctx, '-xattrs', *add('user.k=v'))
    one_id(ctx, img)
    id_entry(ctx, img, 0, ref=0, count=1)
    for p in ('/', '/d'):
        ctx.check(f'{p}: type, index', (8, 0), (img.lookup(p).inode_type, idx(img, p)))


@route('SQUASHFS-XATTR-024', 1)
def x024_gen(ctx):
    one_file(ctx, 'd/f1')
    one_file(ctx, 'd/f2')
    img = gdir(ctx, [('d/f1', ['user.k=v']), ('d/f2', ['user.k=v'])])
    one_id(ctx, img)
    ctx.check('indexes', (0, 0), (idx(img, '/d/f1'), idx(img, '/d/f2')))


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


def x027(writer):
    def f(ctx):
        ctx.choice('5000 files')
        img = many(ctx, 5000, writer, *(['-noX'] if writer == 'mk' else []))
        id_blocks(ctx, img, 5000, 10, 6272)
        if writer == 'mk':
            ctx.check('gaps', [8194] * 9, gaps(img))
            ctx.check('last id block stored bytes', 6274, 2 + img.xattrs.stream.blocks[-1].stored)
        mounted(ctx)
    return f


route('SQUASHFS-XATTR-025', 0)(x025('mk'))
route('SQUASHFS-XATTR-025', 1)(x025('gen'))
route('SQUASHFS-XATTR-026', 0)(x026('mk'))
route('SQUASHFS-XATTR-026', 1)(x026('gen'))
route('SQUASHFS-XATTR-027', 0)(x027('mk'))
route('SQUASHFS-XATTR-027', 1)(x027('gen'))


def first_list(ctx, img, path):
    n_ids(ctx, img, 1)
    id_entry(ctx, img, 0, ref=0, count=1)
    ctx.check('list', [(0, b'k', b'v')], triples(img, path))
    mounted(ctx)


@route('SQUASHFS-XATTR-028', 0)
def x028_mk(ctx):
    one_file(ctx, 'f', xattrs={'user.k': b'v'})
    first_list(ctx, mk(ctx, '-xattrs', '-noX'), '/f')


@route('SQUASHFS-XATTR-028', 1)
def x028_gen(ctx):
    one_file(ctx, 'f')
    first_list(ctx, gdir(ctx, [('f', ['user.k=v'])]), '/f')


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

def size_case(ctx, img, size):
    n_ids(ctx, img, 1)
    x = id_entry(ctx, img, 0, size=size)
    ctx.check('size (offset, size)', (12, 4), x.layout['size'])
    ctx.check('list', [(0, b'a', b'hello')], triples(img, '/f'))
    ctx.unchecked('i_blocks / st_blocks on a mount')


@route('SQUASHFS-XATTR-030', 0)
def x030_mk(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'hello'})
    size_case(ctx, mk(ctx, '-xattrs', '-noX'), 12)


@route('SQUASHFS-XATTR-030', 1)
def x030_gen(ctx):
    one_file(ctx, 'f')
    size_case(ctx, gdir(ctx, [('f', ['user.a=hello'])]), 14)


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


def dedup(ctx, img):
    n_ids(ctx, img, 2)
    ctx.check('indexes a1, a2, a3, b', [0, 0, 0, 1], [idx(img, p) for p in ('/a1', '/a2', '/a3', '/b')])
    for p, v in (('/a1', b'v'), ('/a2', b'v'), ('/a3', b'v'), ('/b', b'w')):
        ctx.check(p, [(0, b'k', v)], triples(img, p))
    ctx.check('lreg xattr (offset, size)', (52, 4), img.lookup('/a1').layout['xattr'])
    mounted(ctx)


@route('SQUASHFS-XATTR-032', 0)
def x032_mk(ctx):
    for n, v in (('a1', b'v'), ('a2', b'v'), ('a3', b'v'), ('b', b'w')):
        one_file(ctx, n, xattrs={'user.k': v})
    dedup(ctx, mk(ctx, '-xattrs', '-noX'))


@route('SQUASHFS-XATTR-032', 1)
def x032_gen(ctx):
    for n in ('a1', 'a2', 'a3', 'b'):
        one_file(ctx, n)
    dedup(ctx, gdir(ctx, [(n, ['user.k=' + v]) for n, v in (('a1', 'v'), ('a2', 'v'), ('a3', 'v'), ('b', 'w'))]))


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


@route('SQUASHFS-XATTR-034', 0)
def x034_mk(ctx):
    a1_tree(ctx, False)
    img = mk(ctx, '-xattrs', *add('user.a=1'), '-noI', '-noD', '-noF', '-noX')
    need_table(ctx, img)
    ctx.check('xattr_table_start is the first value block', img.xattr_table.blocks[0].pos, img.xattrs.header.xattr_table_start)
    ctx.check('header unused', 0, img.xattrs.header.unused)
    layout(ctx, img)
    has_a(ctx, img)
    mounted(ctx)


@route('SQUASHFS-XATTR-034', 1)
def x034_gen(ctx):
    a1_tree(ctx, True)
    img = gkeep(ctx)
    need_table(ctx, img)
    ctx.check('header unused', 0, img.xattrs.header.unused)
    layout(ctx, img)
    has_a(ctx, img)
    mounted(ctx)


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


def mixed(ctx, run):
    va, vb = (b'pattern!' * 750), ctx.random(6000, 'b')
    one_file(ctx, 'a', xattrs={'user.a': va})
    one_file(ctx, 'b', xattrs={'user.b': vb})
    img = run(ctx)
    need_table(ctx, img)
    flags = [b.compressed for b in img.xattr_table.blocks]
    ctx.expect('at least two kv blocks', len(flags) >= 2, flags)
    ctx.expect('one block compressed and one raw', {True, False} <= set(flags), flags)
    ctx.check('flag NOX', False, img.flag('NOX'))
    ctx.check('values', (va, vb), (xl(img, '/a')[0].value, xl(img, '/b')[0].value))
    mounted(ctx)
    return img


@route('SQUASHFS-XATTR-037', 0)
def x037_mk(ctx):
    img = mixed(ctx, lambda c: mk(c, '-xattrs'))
    ctx.check('both values out of line', (0x100, 0x100), (xl(img, '/a')[0].type, xl(img, '/b')[0].type))
    ctx.check('stream length', 12042, img.xattr_table.length)


@route('SQUASHFS-XATTR-037', 1)
def x037_gen(ctx):
    mixed(ctx, gkeep)


# ---------------------------------------------------------------- superblock

@route('SQUASHFS-XATTR-038', 0)
def x038(ctx):
    one_file(ctx, 'a')
    img = mk(ctx)
    ctx.check('xattr_id_table_start', NO64, img.sb.xattr_id_table_start)
    ctx.check('flag NO_XATTRS', False, img.flag('NO_XATTR'))
    ctx.check('superblock flags', '0x00c0', f'{img.sb.flags:#06x}')
    mounted(ctx)


def present(ctx, img):
    need_table(ctx, img)
    ctx.check('xattr_id_table_start is the header', img.sb.xattr_id_table_start, img.xattrs.header.byte_pos(0))
    ctx.check('superblock (offset, size)', (56, 8), img.sb.layout['xattr_id_table_start'])
    ctx.check('flag NO_XATTRS', False, img.flag('NO_XATTR'))
    ctx.check('user.a', [(0, b'a', b'1')], triples(img, '/f'))
    mounted(ctx)


@route('SQUASHFS-XATTR-039', 0)
def x039_mk(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'1'})
    present(ctx, mk(ctx, '-xattrs'))


@route('SQUASHFS-XATTR-039', 1)
def x039_gen(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'1'})
    present(ctx, gkeep(ctx))


@route('SQUASHFS-XATTR-040', 0)
def x040(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'1'})
    img = mk(ctx, '-xattrs')
    ctx.check('base flags', '0x00c0', f'{img.sb.flags:#06x}')
    img = ctx.edit(img, 0, img.sb, 0x02C0)
    ctx.check('flag NO_XATTRS', True, img.flag('NO_XATTR'))
    ctx.check('user.a', [(0, b'a', b'1')], triples(img, '/f'))
    mounted(ctx)


def order(ctx, img):
    need_table(ctx, img)
    h, sb, w = img.xattrs.header, img.sb, img.xattrs.words
    ids_end = img.ids.word_pos + 8 * len(img.ids.words)
    ctx.expect('id table before the xattr value blocks', sb.id_table_start < h.xattr_table_start,
               (sb.id_table_start, h.xattr_table_start))
    ctx.check('id index ends at xattr_table_start', h.xattr_table_start, ids_end)
    ctx.expect('values, id entries, header', h.xattr_table_start < w[0] < sb.xattr_id_table_start,
               (h.xattr_table_start, w, sb.xattr_id_table_start))
    layout(ctx, img)
    mounted(ctx)


@route('SQUASHFS-XATTR-041', 0)
def x041_mk(ctx):
    a1_tree(ctx, False)
    img = mk(ctx, '-xattrs', *add('user.a=1'), '-noI', '-noD', '-noF', '-noX')
    n_ids(ctx, img, 1)
    order(ctx, img)
    sb = img.sb
    starts = [sb.inode_table_start, sb.directory_table_start, img.fragments.stream.blocks[0].pos,
              img.export.stream.blocks[0].pos, img.ids.stream.blocks[0].pos, img.xattr_table.blocks[0].pos]
    ctx.check('inodes, directories, fragment, lookup, id, xattr', sorted(starts), starts)


@route('SQUASHFS-XATTR-041', 1)
def x041_gen(ctx):
    a1_tree(ctx, True)
    order(ctx, gkeep(ctx))


# ---------------------------------------------------------------- extended directories

def ldir(ctx, img, path, index, n=None):
    d = img.lookup(path)
    ctx.need(f'{path}: inode_type', 8, d.inode_type)
    ctx.check(f'{path}: xattr (offset, size)', (36, 4), d.layout['xattr'])
    ctx.check(f'{path}: xattr index', index, d.xattr)
    if n is not None:
        n_ids(ctx, img, n)
    return d


def x042(run, key, value, **extra):
    def f(ctx):
        ctx.mkdir('src')
        ctx.file('src/d/f', b'x\n')
        ctx.attrs('src/d', xattrs={'user.' + key: value})
        img = run(ctx)
        d = ldir(ctx, img, '/d', 0, 1)
        ctx.check('root has no xattrs', NOID, idx(img, '/') if img.root.inode_type == 8 else NOID)
        ctx.check('d lists', [(0, key.encode(), value)], triples(img, '/d'))
        if extra:
            ctx.check('listing bytes', 21, len(img.dir(d).entries) and d.file_size - 3)
            ctx.check('inode file_size', 24, d.file_size)
            ctx.check('i_count', 0, d.i_count)
        mounted(ctx)
    return f


route('SQUASHFS-XATTR-042', 0)(x042(lambda c: mk(c, '-xattrs'), 'a', b'1'))
route('SQUASHFS-XATTR-042', 1)(x042(gkeep, 'a', b'1'))
route('SQUASHFS-XATTR-042', 2)(x042(lambda c: mk(c, '-xattrs'), 'k', b'v', numbers=True))


@route('SQUASHFS-XATTR-042', 3)
def x042_gen2(ctx):
    ctx.file('src/d/f', b'x\n')
    ctx.attrs('src/d', xattrs={'user.k': b'v'})
    ctx.run('gensquashfs', '--pack-dir', 'src', '--keep-xattr', 'out.sqfs')
    img = ctx.image()
    d = img.lookup('/d')
    ctx.check('d type', 8, d.inode_type)
    ctx.expect('xattr index is not 0xFFFFFFFF', d.xattr != NOID, d.xattr)
    ctx.check('d xattr index, xattr_ids', (0, 1), (d.xattr, img.xattrs.header.xattr_ids))
    ctx.check('d lists', [(0, b'k', b'v')], triples(img, '/d'))
    mounted(ctx)


@route('SQUASHFS-XATTR-043', 0)
def x043(ctx):
    ctx.file('src/a', b'x\n', xattrs={'user.b': b'2'})
    ctx.mkdir('src/d', xattrs={'user.a': b'1'})
    img = mk(ctx, '-xattrs')
    ldir(ctx, img, '/d', 1, 2)
    ctx.check('a gets id 0', 0, idx(img, '/a'))
    ctx.check('d lists user.a', [(0, b'a', b'1')], triples(img, '/d'))
    ctx.check('a lists user.b', [(0, b'b', b'2')], triples(img, '/a'))
    mounted(ctx)


@route('SQUASHFS-XATTR-044', 0)
def x044_edit(ctx):
    ctx.file('src/d/f', b'x\n')
    ctx.attrs('src/d', xattrs={'user.a': b'1'})
    img = mk(ctx, '-xattrs', '-noI')
    d = ldir(ctx, img, '/d', 0, 1)
    img = ctx.edit(img, 0, d, NOID)
    ctx.check('d index', NOID, img.lookup('/d').xattr)
    ctx.check('d still lists f', [b'f'], img.dir(img.lookup('/d')).names)
    mounted(ctx)


@route('SQUASHFS-XATTR-044', 1)
def x044_mk(ctx):
    ctx.choice('1200 files')
    for i in range(1200):
        ctx.file(f'src/d/file-{i:015d}', b'')
    img = mk(ctx, '-xattrs')
    d = ldir(ctx, img, '/d', NOID)
    ctx.expect('listing passes 8192 bytes', d.file_size - 3 > 8192, d.file_size)
    ctx.check('entries', 1200, len(img.dir(d).entries))
    mounted(ctx)


# ---------------------------------------------------------------- xattr index of the other types

T0 = 'trusted.corpus=value-0'


def subject(ctx, img, types, index, value=b'value-0', n=1, offset=None):
    s = img.lookup('/subject')
    ctx.check('subject inode_type is an extended type', True, s.inode_type in types)
    ctx.need('subject has an xattr field', True, hasattr(s, 'xattr'))
    ctx.check('subject xattr index', index, s.xattr)
    if offset is not None:
        ctx.check('xattr (offset, size)', (offset, 4), s.layout['xattr'])
    n_ids(ctx, img, n)
    if value is not None:
        ctx.check('subject lists', [(TRUSTED, b'corpus', value)], triples(img, '/subject'))
    return s


def mk_subject(ctx, make, *extra):
    ctx.file('src/plain', b'x\n')
    make(ctx)
    return mk(ctx, '-noI', '-noX', *add(T0), *extra)


def make_reg(ctx):
    ctx.file('src/subject', ctx.text(100, 's'))


@route('SQUASHFS-XATTR-045', 0)
def x045_mk(ctx):
    img = mk_subject(ctx, make_reg)
    subject(ctx, img, (9,), 0, offset=52)
    mounted(ctx)


@route('SQUASHFS-XATTR-045', 1)
def x045_gen(ctx):
    img = gpack(ctx, [content(ctx, 'subject')], [('subject', [T0])])
    subject(ctx, img, (9,), 0)
    mounted(ctx)


def last_id(case, line, types):
    """line: the list line of /subject, or None for a regular file."""
    @route(case, 0)
    def f(ctx):
        lines = [content(ctx, 'aaa'), line or content(ctx, 'subject')]
        img = gpack(ctx, lines, [('aaa', [T0]), ('subject', ['trusted.corpus=value-1'])])
        subject(ctx, img, types, 1, b'value-1', 2)
        ctx.check('aaa index', 0, idx(img, '/aaa'))
        mounted(ctx)


last_id('SQUASHFS-XATTR-046', None, (9,))
last_id('SQUASHFS-XATTR-048', 'slink /subject 0777 0 0 target', (10,))
last_id('SQUASHFS-XATTR-051', 'nod /subject 0644 0 0 c 1 3', (11, 12))
last_id('SQUASHFS-XATTR-054', 'pipe /subject 0644 0 0', (13, 14))


def invalidate(ctx, img, offset, types):
    s = img.lookup('/subject')
    ctx.need('subject is an extended type', True, s.inode_type in types)
    img = ctx.edit(img, 0, s, NOID)
    s = img.lookup('/subject')
    ctx.check('subject xattr index', NOID, s.xattr)
    ctx.check(f'xattr field sits at offset {offset}', offset, s.layout['xattr'][0])
    ctx.check('id table keeps its entry', 1, img.xattrs.header.xattr_ids)
    mounted(ctx)


@route('SQUASHFS-XATTR-047', 0)
def x047_edit(ctx):
    invalidate(ctx, ctx.base('SQUASHFS-XATTR-045', 0), 52, (9,))


@route('SQUASHFS-XATTR-047', 1)
def x047_mk(ctx):
    ctx.sparse('src/f', 1 << 20)
    ctx.file('src/g', b'small\n')
    img = mk(ctx, '-p', 'g x user.k=v1')
    n_ids(ctx, img, 1)
    g, f = img.lookup('/g'), img.lookup('/f')
    ctx.check('g: type, index', (9, 0), (g.inode_type, g.xattr))
    ctx.check('g lists', [(0, b'k', b'v1')], triples(img, '/g'))
    ctx.check('f: type', 9, f.inode_type)
    ctx.check('f: index', NOID, getattr(f, 'xattr', None))
    mounted(ctx)


@route('SQUASHFS-XATTR-049', 0)
def x049(ctx):
    img = ctx.base('SQUASHFS-SYMLINK-010', 2)
    s = subject(ctx, img, (10,), 0)
    ctx.check('xattr (offset, size)', (30, 4), s.layout['xattr'])
    invalidate(ctx, img, 30, (10,))


def make_chr(ctx):
    pass


@route('SQUASHFS-XATTR-050', 0)
def x050_mk(ctx):
    img = mk_subject(ctx, make_chr, '-p', 'subject c 644 0 0 1 3')
    s = subject(ctx, img, (12,), 0, offset=24)
    ctx.check('rdev major 1 minor 3', (1 << 8) | 3, s.rdev)
    mounted(ctx)


@route('SQUASHFS-XATTR-050', 1)
def x050_gen(ctx):
    img = gpack(ctx, ['nod /subject 0644 0 0 c 1 3'], [('subject', [T0])])
    subject(ctx, img, (12,), 0)
    mounted(ctx)


@route('SQUASHFS-XATTR-052', 0)
def x052(ctx):
    invalidate(ctx, ctx.base('SQUASHFS-XATTR-050', 0), 24, (11, 12))


@route('SQUASHFS-XATTR-053', 0)
def x053_mk(ctx):
    ctx.choice('pseudo type i ... f for the fifo')
    img = mk_subject(ctx, make_chr, '-p', 'subject i 644 0 0 f')
    subject(ctx, img, (13,), 0, offset=20)
    mounted(ctx)


@route('SQUASHFS-XATTR-053', 1)
def x053_gen(ctx):
    img = gpack(ctx, ['pipe /subject 0644 0 0'], [('subject', [T0])])
    subject(ctx, img, (13,), 0)
    ctx.file('list2', b'sock /subject 0644 0 0\n')
    ctx.run('gensquashfs', '-F', 'list2', '--xattr-file', 'map', 'sock.sqfs')
    img = ctx.image('sock.sqfs')
    subject(ctx, img, (14,), 0)
    mounted(ctx)


@route('SQUASHFS-XATTR-055', 0)
def x055(ctx):
    invalidate(ctx, ctx.base('SQUASHFS-XATTR-053', 0), 20, (13, 14))


# ---------------------------------------------------------------- mixed and none

def some_have(ctx, img):
    n_ids(ctx, img, 1)
    a, b = img.lookup('/a'), img.lookup('/b')
    ctx.check('a index', 0, getattr(a, 'xattr', None))
    ctx.check('b: type, nlink', (9, 2), (b.inode_type, b.nlink))
    ctx.check('b index', NOID, getattr(b, 'xattr', None))
    ctx.check('c is the same inode', img.lookup('/c').inode_number, b.inode_number)
    ctx.check('a lists', [(0, b'k', b'v1')], triples(img, '/a'))
    ctx.check('flag NO_XATTRS', False, img.flag('NO_XATTR'))
    mounted(ctx)


@route('SQUASHFS-XATTR-056', 0)
def x056_gen(ctx):
    some_have(ctx, gpack(ctx, [content(ctx, 'a'), content(ctx, 'b'), 'link /c 0644 0 0 /b'], [('a', ['user.k=v1'])]))


@route('SQUASHFS-XATTR-056', 1)
def x056_mk(ctx):
    one_file(ctx, 'a', xattrs={'user.k': b'v1'})
    one_file(ctx, 'b')
    ctx.hardlink('src/c', 'src/b')
    some_have(ctx, mk(ctx, '-xattrs'))


def basics(ctx, img):
    ctx.check('inode types (root, file, symlink)', (1, 2, 3),
              tuple(img.lookup(p).inode_type for p in ('/', '/f', '/l')))
    ctx.check('no inode has an xattr field', [], [i.inode_number for i in img.inodes if hasattr(i, 'xattr')])
    ctx.check('xattr_id_table_start', NO64, img.sb.xattr_id_table_start)
    mounted(ctx)


def basic_tree(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'1'})
    ctx.symlink('src/l', 'f')


@route('SQUASHFS-XATTR-057', 0)
def x057_mk(ctx):
    basic_tree(ctx)
    img = mk(ctx, '-no-xattrs')
    basics(ctx, img)
    ctx.check('flag NO_XATTRS', True, img.flag('NO_XATTR'))


@route('SQUASHFS-XATTR-057', 1)
def x057_gen(ctx):
    basic_tree(ctx)
    ctx.run('gensquashfs', '--pack-dir', 'src', 'out.sqfs')
    basics(ctx, ctx.image())


@route('SQUASHFS-XATTR-058', 0)
def x058(ctx):
    img = ctx.base('SQUASHFS-XATTR-056', 1)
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


@route('SQUASHFS-XATTR-059', 0)
def x059(ctx):
    paths = ['d', 'd/f', 'd/s', 'd/c', 'd/b', 'd/p', 'd/k']
    listing = ['dir /d 0755 0 0', content(ctx, 'f').replace('file /f ', 'file /d/f '), 'slink /d/s 0777 0 0 f',
               'nod /d/c 0644 0 0 c 1 3', 'nod /d/b 0644 0 0 b 7 0', 'pipe /d/p 0644 0 0', 'sock /d/k 0644 0 0']
    img = gpack(ctx, listing, [(p, [f'security.n{i}=val{i}']) for i, p in enumerate(paths)])
    n_ids(ctx, img, 7)
    ctx.check('extended types', [8, 9, 10, 12, 11, 13, 14], [img.lookup('/' + p).inode_type for p in paths])
    ctx.check('7 distinct ids', 7, len({idx(img, '/' + p) for p in paths}))
    for i, p in enumerate(paths):
        ctx.check(p, [(SECURITY, b'n%d' % i, b'val%d' % i)], triples(img, '/' + p))
    mounted(ctx)


# ---------------------------------------------------------------- block boundaries and storage

VARIANTS_060 = {'header': (106, 70, 8190), 'name': (2718, 3, 8187), 'value': (100, 73, 8103)}


def vals100(size):
    return [(b'%02d' % i) + b'v' * (size - 2) for i in range(100)]


def straddle(ctx, img, label, size, k, start, gen):
    need_table(ctx, img)
    es = xl(img, '/f')
    ctx.need('entries', 100, len(es))
    id_entry(ctx, img, 0, count=100)
    order_ = range(99, -1, -1) if gen else range(100)
    ctx.check('stored names', [b'k%02d' % i for i in order_], [e.name for e in es])
    ctx.check('values', [vals100(size)[i] for i in order_], [e.value for e in es])
    ctx.check('every entry type inline', {0}, {e.type for e in es})
    e = es[k]
    ctx.check('entry bytes', 11 + size, e.nbytes + e.val.nbytes)
    ctx.check(f'entry {k} starts at', start, e.soff)
    part = {'header': (e.soff, e.soff + 4), 'name': (e.soff + 4, e.soff + 7), 'value': (e.val.soff + 4, e.val.soff + 4 + size)}
    lo, hi = part[label]
    ctx.expect(f'{label} straddles 8192', lo < 8192 < hi, (lo, hi))
    if label == 'value':
        ctx.check('value bytes in block 0 and 1', (78, 22), (8192 - lo, hi - 8192))
        ctx.check('stream length', 11100, img.xattr_table.length)
        ctx.check('kv blocks', 2, len(img.xattr_table.blocks))


def x060(gen):
    def f(ctx):
        for label, (size, k, start) in VARIANTS_060.items():
            if label == 'name' and not gen:
                ctx.note('name variant not built: the record notes it is gensquashfs only (mksquashfs stores >128-byte values out of line)')
                continue
            with ctx.variant(label):
                one_file(ctx, 'f')
                if gen:
                    lines = [f'user.k{i:02d}={v.decode()}' for i, v in enumerate(vals100(size))]
                    img = gpack(ctx, [content(ctx, 'f')], [('f', lines)])
                else:
                    img = mk(ctx, *add(*(f'user.k{i:02d}={v.decode()}' for i, v in enumerate(vals100(size)))))
                straddle(ctx, img, label, size, k, start, gen)
                mounted(ctx)
    return f


route('SQUASHFS-XATTR-060', 0)(x060(True))
route('SQUASHFS-XATTR-060', 1)(x060(False))


def table_shape(ctx, img, kv, idb):
    need_table(ctx, img)
    n = img.xattrs.header.xattr_ids
    layout(ctx, img)
    ctx.check('index words = ceil(ids*16/8192)', -(-n * 16 // 8192), len(img.xattrs.words))
    if kv == 1:
        ctx.check('kv blocks', 1, len(img.xattr_table.blocks))
    elif kv:
        ctx.expect('several kv blocks', len(img.xattr_table.blocks) > 1, len(img.xattr_table.blocks))
    if idb == 1:
        ctx.check('id blocks', 1, len(img.xattrs.stream.blocks))
    elif idb:
        ctx.expect('two or more id blocks', len(img.xattrs.stream.blocks) >= 2, len(img.xattrs.stream.blocks))


def x061(gen):
    def f(ctx):
        with ctx.variant('one small block'):
            if gen:
                img = gpack(ctx, [content(ctx, 'f')], [('f', ['user.k=v'])])
            else:
                one_file(ctx, 'f', xattrs={'user.k': b'v'})
                img = mk(ctx, '-xattrs')
            table_shape(ctx, img, 1, 1)
            ctx.check('kv bytes', 10, img.xattr_table.length)
            ctx.check('xattr_ids, unused', (1, 0), (img.xattrs.header.xattr_ids, img.xattrs.header.unused))
            ctx.check('xattr_table_start', img.xattr_table.blocks[0].pos, img.xattrs.header.xattr_table_start)
        with ctx.variant('several kv blocks'):
            pairs = [f'user.k{i:02d}={v.decode()}' for i, v in enumerate(vals100(100))]
            one_file(ctx, 'f')
            img = gpack(ctx, [content(ctx, 'f')], [('f', pairs)]) if gen else mk(ctx, *add(*pairs))
            table_shape(ctx, img, 2, 1)
        with ctx.variant('one id block (512 sets)'):
            many(ctx, 512, 'gen' if gen else 'mk')
            table_shape(ctx, ctx.image(), 0, 1)
        with ctx.variant('two or more id blocks (513 sets)'):
            many(ctx, 513, 'gen' if gen else 'mk')
            table_shape(ctx, ctx.image(), 0, 2)
        ctx.unchecked('all xattrs read back on a mount')
    return f


route('SQUASHFS-XATTR-061', 0)(x061(True))
route('SQUASHFS-XATTR-061', 1)(x061(False))


@route('SQUASHFS-XATTR-062', 0)
def x062_mk(ctx):
    with ctx.variant('stored uncompressed'):
        one_file(ctx, 'f', xattrs={'user.a': b'1'})
        img = mk(ctx, '-xattrs', '-noX')
        need_table(ctx, img)
        raw_blocks(ctx, img, True)
        ctx.check('user.a', [(0, b'a', b'1')], triples(img, '/f'))
    mounted(ctx)


@route('SQUASHFS-XATTR-062', 1)
def x062_gen(ctx):
    img = gpack(ctx, [content(ctx, 'f')], [('f', ['user.a=' + 'r' * 4000])])
    need_table(ctx, img)
    ctx.check('kv block compressed', [True], [b.compressed for b in img.xattr_table.blocks])
    ctx.check('id-entry block compressed', [False], [b.compressed for b in img.xattrs.stream.blocks])
    ctx.check('value', b'r' * 4000, xl(img, '/f')[0].value)
    mounted(ctx)


@route('SQUASHFS-XATTR-062', 2)
def x062_mk2(ctx):
    ctx.choice('8 files, user.a=1 on each')
    for i in range(8):
        one_file(ctx, f'f{i}', ctx.text(3000, i), xattrs={'user.a': b'1'})
    img = mk(ctx, '-noX')
    need_table(ctx, img)
    raw_blocks(ctx, img, True)
    ctx.check('superblock flags', '0x01c0', f'{img.sb.flags:#06x}')
    ctx.check('inode table compressed', True, all(b.compressed for b in img.inode_table.blocks))
    ctx.check('directory table compressed', True, all(b.compressed for b in img.dir_table.blocks))
    mounted(ctx)


@route('SQUASHFS-XATTR-062', 3)
def x062_star(ctx):
    img = sfs(ctx, [ctx.member(f'f{i}', data=ctx.text(3000, i), xattrs={'user.a': '1'}) for i in range(8)], '-noX')
    need_table(ctx, img)
    raw_blocks(ctx, img, True)
    ctx.check('flag NOX', True, img.flag('NOX'))
    ctx.check('inode table compressed', True, all(b.compressed for b in img.inode_table.blocks))
    ctx.check('user.a', [(0, b'a', b'1')], triples(img, '/f0'))
    mounted(ctx)


@route('SQUASHFS-XATTR-062', 4)
def x062_mk3(ctx):
    for i in range(8):
        one_file(ctx, f'f{i}', xattrs={'user.a': b'value%d' % i})
    with ctx.variant('compressed'):
        ctx.run('mksquashfs', '../src', 'out.sqfs', '-noappend', '-xattrs')
        img = ctx.image()
        n_ids(ctx, img, 8)
        ctx.check('id-entry block compressed', [True], [b.compressed for b in img.xattrs.stream.blocks])
        ctx.check('user.a of f7', [(0, b'a', b'value7')], triples(img, '/f7'))
    mounted(ctx)


# ----------------------------------------------------------------

@route('SQUASHFS-XATTR-063', 0)
def x063_star(ctx):
    img = sfs(ctx, [ctx.member('a', data=b'a\n', pax={'SCHILY.xattr.user.p': '1', 'SCHILY.xattr.user.q': '2'}),
                    ctx.member('b', data=b'b\n', pax={'SCHILY.xattr.user.q': '2', 'SCHILY.xattr.user.p': '1'})], '-xattrs')
    reordered(ctx, img)


def reordered(ctx, img):
    need_table(ctx, img)
    ctx.check('header xattr_ids', 2, img.xattrs.header.xattr_ids)
    ctx.check('a lists p then q', [b'p', b'q'], [e.name for e in xl(img, '/a')])
    ctx.check('b lists q then p', [b'q', b'p'], [e.name for e in xl(img, '/b')])
    mounted(ctx)


@route('SQUASHFS-XATTR-063', 1)
def x063_mk(ctx):
    work = tempfile.mkdtemp(dir='/var/tmp', prefix='xattr-063-')
    try:
        for name, order_ in (('a', 'pq'), ('b', 'qp')):
            with open(f'{work}/{name}', 'w') as f:
                f.write(name)
            for k in order_:
                os.setxattr(f'{work}/{name}', 'user.' + k, b'1' if k == 'p' else b'2')
        ctx.run('mksquashfs', work, 'out.sqfs', '-noappend', '-xattrs')
    finally:
        shutil.rmtree(work)
    reordered(ctx, ctx.image())


def three(ctx, img, size):
    n_ids(ctx, img, 1) if idx(img, '/') in (None, NOID) else need_table(ctx, img)
    ctx.check('pairs in order', [(0, b'a', b'x'), (0, b'bb', b'yy'), (0, b'ccc', b'zzz')], triples(img, '/f'))
    id_entry(ctx, img, idx(img, '/f'), count=3, size=size)
    mounted(ctx)


@route('SQUASHFS-XATTR-064', 0)
def x064_gen(ctx):
    img = gpack(ctx, [content(ctx, 'f')], [('f', ['user.ccc=zzz', 'user.bb=yy', 'user.a=x'])])
    three(ctx, img, 36)


@route('SQUASHFS-XATTR-064', 1)
def x064_mk(ctx):
    one_file(ctx, 'f')
    three(ctx, mk(ctx, *add('user.a=x', 'user.bb=yy', 'user.ccc=zzz')), 30)


def packed(ctx, img):
    n_ids(ctx, img, 2)
    ctx.check('id 0 ref', 0, img.xattrs.entries[0].xattr)
    ctx.check('id 1 ref', 0x000A, img.xattrs.entries[1].xattr)
    ctx.check('a', [(0, b'a', b'x')], triples(img, '/a'))
    ctx.check('b', [(0, b'b', b'y')], triples(img, '/b'))
    mounted(ctx)


@route('SQUASHFS-XATTR-065', 0)
def x065_gen(ctx):
    packed(ctx, gpack(ctx, [content(ctx, 'a'), content(ctx, 'b')], [('a', ['user.a=x']), ('b', ['user.b=y'])]))


@route('SQUASHFS-XATTR-065', 1)
def x065_mk(ctx):
    one_file(ctx, 'a', xattrs={'user.a': b'x'})
    one_file(ctx, 'b', xattrs={'user.b': b'y'})
    packed(ctx, mk(ctx, '-xattrs'))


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


prefixed_ool('SQUASHFS-XATTR-066', 'trusted', TRUSTED, '01 01')
prefixed_ool('SQUASHFS-XATTR-067', 'security', SECURITY, '02 01')


# ---------------------------------------------------------------- OOL seen by list; names

@route('SQUASHFS-XATTR-068', 0)
def x068(ctx):
    one_file(ctx)
    opt = ctx.route['options'][1]
    ctx.check('value is 200 A', A200, opt.split('=', 1)[1])
    img = mk(ctx, '-xattrs-add', opt)
    need_table(ctx, img)
    e = xl(img, '/a')[0]
    ctx.check('type, vsize, value', (OOL, 8, A200.encode()), (e.type, e.val.vsize, e.value))
    mounted(ctx)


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


# ---------------------------------------------------------------- tools-ng sharing rule

def two_files(ctx):
    one_file(ctx, 'a')
    one_file(ctx, 'b')


@route('SQUASHFS-XATTR-070', 0)
def x070(ctx):
    two_files(ctx)
    img = gdir(ctx, [('a', ['user.k1=12345678']), ('b', ['user.k2=12345678'])])
    n_ids(ctx, img, 2)
    ctx.check('a', [(0, b'k1', b'12345678')], triples(img, '/a'))
    ctx.check('b', [(0, b'k2', b'12345678')], triples(img, '/b'))
    mounted(ctx)


def nine(ctx, img):
    n_ids(ctx, img, 2)
    a, b = xl(img, '/a')[0], xl(img, '/b')[0]
    ctx.check('a inline', (0, b'k1', b'123456789'), (a.type, a.name, a.value))
    ctx.check('b', (OOL, b'k2', b'123456789'), (b.type, b.name, b.value))
    ctx.need('b is out of line', OOL, b.type)
    ctx.check('b references a value', img.xattr_table.ref(a.val.soff), (b.val.ref >> 16, b.val.ref & 0xFFFF))
    mounted(ctx)


@route('SQUASHFS-XATTR-071', 0)
def x071_gen(ctx):
    two_files(ctx)
    nine(ctx, gdir(ctx, [('a', ['user.k1=123456789']), ('b', ['user.k2=123456789'])]))


@route('SQUASHFS-XATTR-071', 1)
def x071_mk(ctx):
    two_files(ctx)
    ctx.file('pseudo.txt', b'a x user.k1=123456789\nb x user.k2=123456789\n')
    nine(ctx, mk(ctx, '-pf', 'pseudo.txt'))


@route('SQUASHFS-XATTR-072', 0)
def x072(ctx):
    one_file(ctx)
    img = gdir(ctx, [('a', ['user.big="' + 'A' * 20000 + '"'])])
    need_table(ctx, img)
    ctx.check('inline', [(0, b'big', b'A' * 20000)], triples(img, '/a'))
    ctx.check('stream length', 20011, img.xattr_table.length)
    ctx.check('block payloads', [8192, 8192, 3627], [len(b.data) for b in img.xattr_table.blocks])
    mounted(ctx)


@route('SQUASHFS-XATTR-073', 0)
def x073(ctx):
    one_file(ctx)
    v = '0123456789abcdefghij'
    img = gdir(ctx, [('a', [f'user.k2={v}', f'user.k1={v}'])])
    n_ids(ctx, img, 1)
    es = xl(img, '/a')
    ctx.check('order', [b'k1', b'k2'], [e.name for e in es])
    ctx.check('k1 inline', (0, v.encode()), (es[0].type, es[0].value))
    ctx.need('k2 out of line', OOL, es[1].type)
    ctx.check('k2 references k1 value', img.xattr_table.ref(es[0].val.soff), (es[1].val.ref >> 16, es[1].val.ref & 0xFFFF))
    ctx.check('k2 value', v.encode(), es[1].value)
    mounted(ctx)


@route('SQUASHFS-XATTR-074', 0)
def x074(ctx):
    for n in 'abc':
        one_file(ctx, n)
    big = (b''.join(b'%06d,' % i for i in range(1200)))[:8170]
    v = b'V' * 40
    img = gdir(ctx, [('a', ['user.ka=' + big.decode()]), ('b', ['user.kb=' + v.decode()]), ('c', ['user.kc=' + v.decode()])])
    n_ids(ctx, img, 3)
    a, b, c = xl(img, '/a')[0], xl(img, '/b')[0], xl(img, '/c')[0]
    ctx.check('A entry bytes', 8180, a.nbytes + a.val.nbytes)
    ctx.check('B entry, vsize, value start, value end', (8180, 8186, 8190, 8230),
              (b.soff, b.val.soff, b.val.soff + 4, b.val.soff + 4 + 40))
    ctx.need('C out of line', OOL, c.type)
    ctx.check('C ref (block, offset)', (0, 8186), (c.val.ref >> 16, c.val.ref & 0xFFFF))
    ctx.check('value bytes in block 1', 38, b.val.soff + 44 - 8192)
    ctx.check('C value', v, c.value)
    mounted(ctx)


def cross_prefix(ctx, img):
    n_ids(ctx, img, 2)
    a, b = xl(img, '/a')[0], xl(img, '/b')[0]
    ctx.check('a', (0, b'k1', b'0123456789ab'), (a.type, a.name, a.value))
    ctx.need('b type', 0x0102, b.type)
    ctx.check('b references a value', img.xattr_table.ref(a.val.soff), (b.val.ref >> 16, b.val.ref & 0xFFFF))
    ctx.check('b', (b'k2', b'0123456789ab'), (b.name, b.value))
    mounted(ctx)


@route('SQUASHFS-XATTR-075', 0)
def x075_gen(ctx):
    two_files(ctx)
    cross_prefix(ctx, gdir(ctx, [('a', ['user.k1=0123456789ab']), ('b', ['security.k2=0123456789ab'])]))


@route('SQUASHFS-XATTR-075', 1)
def x075_mk(ctx):
    two_files(ctx)
    ctx.file('pseudo.txt', b'a x user.k1=0123456789ab\nb x security.k2=0123456789ab\n')
    cross_prefix(ctx, mk(ctx, '-pf', 'pseudo.txt'))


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


def hundred_pairs():
    return {f'k{i:03d}': (b'%03d' % i) + b'v' * 97 for i in range(100)}


def big_set(ctx, img, size):
    need_table(ctx, img)
    ctx.check('f is an extended inode with an index', (9, True),
              (img.lookup('/f').inode_type, idx(img, '/f') != NOID))
    es = xl(img, '/f')
    ctx.check('all names and values', hundred_pairs(), {e.name.decode(): e.value for e in es})
    id_entry(ctx, img, idx(img, '/f'), count=100, size=size)
    ctx.check('kv stream', 11200, img.xattr_table.length)
    ctx.check('kv block payloads', [8192, 3008], [len(b.data) for b in img.xattr_table.blocks])
    e = es[73]
    ctx.expect('the 74th entry (index 73) crosses the boundary', e.soff < 8192 < e.soff + 112, e.soff)
    mounted(ctx)


@route('SQUASHFS-XATTR-080', 0)
def x080_mk(ctx):
    one_file(ctx, 'f', xattrs={'user.' + k: v for k, v in hundred_pairs().items()})
    big_set(ctx, mk(ctx, '-xattrs'), 11000)


@route('SQUASHFS-XATTR-080', 1)
def x080_gen(ctx):
    one_file(ctx, 'f')
    img = gdir(ctx, [('f', [f'user.{k}={v.decode()}' for k, v in hundred_pairs().items()])])
    need_table(ctx, img)
    ctx.check('all names and values', hundred_pairs(), {e.name.decode(): e.value for e in xl(img, '/f')})
    ctx.check('count', 100, img.xattrs.entries[idx(img, '/f')].count)
    ctx.check('kv blocks', 2, len(img.xattr_table.blocks))
    ctx.check('every entry inline', {0}, {e.type for e in xl(img, '/f')})
    mounted(ctx)


# ----------------------------------------------------------------

@route('SQUASHFS-XATTR-081', 0)
def x081(ctx):
    ctx.mkdir('src')
    ctx.file('src/f', b'x\n')
    ctx.symlink('src/l', 'f')
    img = mk(ctx, '-xattrs', *add('user.a=1'), '-p', 'chr c 644 0 0 1 3')
    n_ids(ctx, img, 1)
    for p in ('/', '/f'):
        ctx.check(f'{p} carries user.a', [(0, b'a', b'1')], triples(img, p))
        ctx.check(f'{p} index', 0, idx(img, p))
    ctx.check('symlink, chr types', (3, 5), (img.lookup('/l').inode_type, img.lookup('/chr').inode_type))
    ctx.check('no xattr field', (False, False), (hasattr(img.lookup('/l'), 'xattr'), hasattr(img.lookup('/chr'), 'xattr')))
    mounted(ctx)


ACL = bytes.fromhex('02000000' '01000600ffffffff' '02000400e8030000' '04000400ffffffff' '10000400ffffffff' '20000400ffffffff')


def only_user_a(ctx, img):
    n_ids(ctx, img, 1)
    ctx.check('f carries exactly one entry', [(0, b'a', b'1')], triples(img, '/f'))
    ctx.check('prefix ids in the table', [], [e.type for i in range(len(img.xattrs.entries)) for e in img.xattr_list(i)
                                               if e.type & 0xFF > 2])
    mounted(ctx)


@route('SQUASHFS-XATTR-082', 0)
def x082_mk(ctx):
    ctx.file('src/f', b'x\n', xattrs={'user.a': b'1'})
    ctx.run('setfacl', '-m', 'u:1000:r', 'src/f')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', '-xattrs')
    ctx.expect("ERROR 'Unrecognised xattr prefix' is printed", 'Unrecognised xattr prefix' in ctx.runs[-1].text,
               ctx.runs[-1].tail)
    only_user_a(ctx, ctx.image())


@route('SQUASHFS-XATTR-082', 1)
def x082_t2s(ctx):
    img = t2s(ctx, [ctx.member('f', data=b'x\n', xattrs={'user.a': '1', 'system.posix_acl_access': ACL})])
    ctx.expect('the warning is printed', 'does not support xattr prefix' in ctx.runs[-1].text, ctx.runs[-1].tail)
    only_user_a(ctx, img)


def v64():
    return {f'f{i:02d}': b'x' * 98 + b'%02d' % i for i in range(64)}


def comp_checks(ctx, img, comp):
    ctx.check('compressor id', {'gzip': 1, 'lzo': 3, 'xz': 4, 'lz4': 5, 'zstd': 6}[comp], img.sb.compression)
    n_ids(ctx, img, 64)
    raw_blocks(ctx, img, False)
    ctx.check('id-entry bytes, kv bytes', (1024, 6976), (img.xattrs.stream.length, img.xattr_table.length))
    ctx.check('flags NOX, NO_XATTRS', (False, False), (img.flag('NOX'), img.flag('NO_XATTR')))
    ctx.check('files without their own value', [],
              [n for n, v in v64().items() if triples(img, '/' + n) != [(0, b'a', v)]][:5])


def x083(kind):
    def f(ctx):
        for comp in ctx.record['variants'][0]['values']:
            with ctx.variant(comp):
                if kind == 'mk':
                    for n, v in v64().items():
                        ctx.file('src/' + n, b'', xattrs={'user.a': v})
                    img = mk(ctx, '-xattrs', '-comp', comp)
                elif kind == 'star':
                    img = sfs(ctx, [ctx.member(n, xattrs={'user.a': v}) for n, v in v64().items()], '-xattrs', '-comp', comp)
                else:
                    for n in v64():
                        ctx.file('src/' + n, b'')
                    img = gdir(ctx, [(n, ['user.a=' + v.decode()]) for n, v in v64().items()], '--compressor', comp)
                    if comp == 'lz4':
                        ctx.check('lz4 has a compressor options block', True, img.flag('COMP_OPT'))
                comp_checks(ctx, img, comp)
                mounted(ctx)
    return f


route('SQUASHFS-XATTR-083', 0)(x083('mk'))
route('SQUASHFS-XATTR-083', 1)(x083('star'))
route('SQUASHFS-XATTR-083', 2)(x083('gen'))


def v65535(ctx, img, v):
    need_table(ctx, img)
    e = xl(img, '/f')[0]
    ctx.check('entry type, size, name', (0x100, 1, b'a'), (e.type, e.size, e.name))
    ctx.check('inline vsize', 8, e.val.vsize)
    ctx.check('target vsize', 65535, e.ool_val.vsize)
    ctx.check('value', v, e.value)
    ctx.check('target bytes', 65539, e.ool_val.nbytes)
    first = e.ool_val.soff
    ctx.check('full blocks, then a partial ninth', (8, 3), (65539 // 8192, 65539 % 8192))
    ctx.check('target starts the kv stream', 0, first)
    ctx.check('kv blocks', 9, len(img.xattr_table.blocks))
    mounted(ctx)


@route('SQUASHFS-XATTR-084', 0)
def x084_star(ctx):
    v = ctx.random(65535, 'v')
    v65535(ctx, sfs(ctx, [ctx.member('f', data=b'x\n', xattrs={'user.a': v})]), v)


@route('SQUASHFS-XATTR-084', 1)
def x084_mk(ctx):
    v = ctx.random(65535, 'v')
    ctx.file('src/f', b'x\n', xattrs={'user.a': v})
    v65535(ctx, mk(ctx), v)


def name1(ctx, img):
    need_table(ctx, img)
    e = xl(img, '/f')[0]
    ctx.check('type, size, name', (0, 1, b'a'), (e.type, e.size, e.name))
    ctx.check('vsize, value', (1, b'v'), (e.val.vsize, e.value))
    mounted(ctx)


@route('SQUASHFS-XATTR-085', 0)
def x085_mk(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'v'})
    name1(ctx, mk(ctx))


@route('SQUASHFS-XATTR-085', 1)
def x085_star(ctx):
    name1(ctx, sfs(ctx, [ctx.member('f', data=b'x\n', xattrs={'user.a': 'v'})]))


@route('SQUASHFS-XATTR-085', 2)
def x085_gen(ctx):
    one_file(ctx, 'f', xattrs={'user.a': b'v'})
    name1(ctx, gkeep(ctx))


# ----------------------------------------------------------------

def names300():
    return [f'n{i:039d}' for i in range(300)]


@route('SQUASHFS-XATTR-086', 0)
def x086_mk(ctx):
    for n in names300():
        ctx.file('src/d/' + n, b'')
    ctx.attrs('src/d', xattrs={'user.a': b'1'})
    img = mk(ctx, '-xattrs')
    d = ldir(ctx, img, '/d', 0, 1)
    listing = img.dir(d)
    ctx.check('entries', 300, len(listing.entries))
    ctx.check('listing bytes = 300*48 + headers*12', 300 * 48 + 12 * len(listing.headers), d.file_size - 3)
    ctx.expect('listing > 14400', d.file_size - 3 > 14400, d.file_size)
    ctx.check('i_count', 1, d.i_count)
    ctx.check('(i_count, offset) offsets', ((32, 2), (34, 2)), (d.layout['i_count'], d.layout['offset']))
    ctx.check('d lists', [(0, b'a', b'1')], triples(img, '/d'))
    mounted(ctx)


@route('SQUASHFS-XATTR-086', 1)
def x086_gen(ctx):
    lines = ['dir /d 0755 0 0']
    ctx.file('content/empty', b'')
    lines += [f'file /d/{n} 0644 0 0 {ctx.path("content/empty").decode()}' for n in names300()]
    img = gpack(ctx, lines, [('d', ['user.a=1'])])
    d = ldir(ctx, img, '/d', 0, 1)
    listing = img.dir(d)
    ctx.check('entries', 300, len(listing.entries))
    ctx.check('i_count', 4, d.i_count)
    ctx.check('one index entry per header', len(listing.headers), d.i_count)
    split = [len(h.entries) for h in listing.headers]
    ctx.check('entries per header (block edge, then inode-block change)', [170, 1, 85, 44], split)
    ctx.check('d lists', [(0, b'a', b'1')], triples(img, '/d'))
    mounted(ctx)


def ids513(ctx, img, names, value):
    n_ids(ctx, img, 513)
    ctx.check('index words', 2, len(img.xattrs.words))
    by = {idx(img, p): (p, i) for i, p in enumerate(names)}
    ctx.check('513 distinct ids', 513, len(by))
    for n, block, off in ((511, 0, 8176), (512, 1, 0)):
        e = img.xattrs.entries[n]
        b = img.xattrs.stream.blocks[block]
        ctx.check(f'id {n}: (block, offset)', (block, off), (e.soff // 8192, e.soff - b.soff))
        p, i = by[n]
        ctx.check(f'{p} (id {n}) lists its own value', [(0, b'id', value(i))], triples(img, p))
    mounted(ctx)


@route('SQUASHFS-XATTR-087', 0)
def x087_gen(ctx):
    ctx.file('content/empty', b'')
    src = ctx.path('content/empty').decode()
    img = gpack(ctx, ['dir /d 0755 0 0'] + [f'file /d/f{i:03d} 0644 0 0 {src}' for i in range(513)],
                [(f'd/f{i:03d}', [f'user.id={i:04d}']) for i in range(513)])
    ids513(ctx, img, [f'/d/f{i:03d}' for i in range(513)], lambda i: b'%04d' % i)


@route('SQUASHFS-XATTR-087', 1)
def x087_mk(ctx):
    for i in range(513):
        ctx.file(f'src/f{i:03d}', b'', xattrs={'user.id': b'%04d' % i})
    ids513(ctx, mk(ctx, '-xattrs'), [f'/f{i:03d}' for i in range(513)], lambda i: b'%04d' % i)


def x088(gen):
    def f(ctx):
        vals = {f'n{i:04d}': b'val-%04d-' % i + b'p' * 11 for i in range(520)}
        ctx.check('value bytes', 20, len(vals['n0000']))
        for n, v in vals.items():
            ctx.file('src/' + n, ctx.text(40, n), xattrs={'user.k': v})
        img = gkeep(ctx) if gen else mk(ctx, '-xattrs')
        n_ids(ctx, img, 520)
        ctx.check('id blocks, index words', (2, 2), (len(img.xattrs.stream.blocks), len(img.xattrs.words)))
        ctx.check('kv entry bytes, kv total, kv blocks', (29, 15080, 2),
                  (img.xattr_list(0)[0].nbytes + img.xattr_list(0)[0].val.nbytes, img.xattr_table.length,
                   len(img.xattr_table.blocks)))
        ctx.check('id 512 stream offset', 14848, img.xattr_list(512)[0].soff)
        ctx.check('ids 512..519 with a zero block part', [],
                  [i for i in range(512, 520) if not img.xattrs.entries[i].xattr >> 16])
        ctx.check('files without their own value', [],
                  [n for n, v in vals.items() if triples(img, '/' + n) != [(0, b'k', v)]][:5])
        mounted(ctx)
    return f


route('SQUASHFS-XATTR-088', 0)(x088(False))
route('SQUASHFS-XATTR-088', 1)(x088(True))


@route('SQUASHFS-XATTR-089', 0)
def x089(ctx):
    img = ctx.base('SQUASHFS-XATTR-030', 0)
    n_ids(ctx, img, 1)
    ctx.check('id table stored raw', False, img.xattrs.stream.blocks[0].compressed)
    x = img.xattrs.entries[0]
    ctx.check('size was', 12, x.size)
    img = ctx.edit(img, 0, x, 0)
    ctx.check('size', 0, img.xattrs.entries[0].size)
    ctx.check('user.a still listed', [(0, b'a', b'hello')], triples(img, '/f'))
    ctx.unchecked('st_blocks on a mount')


# ----------------------------------------------------------------

@route('SQUASHFS-XATTR-090', 0)
def x090(ctx):
    ctx.choice('the file is named a')
    ctx.file('src/a', b'', xattrs={'user.k': b'v'})
    img = mk(ctx, '-no-exports', '-noI', '-noD', '-noF', '-noX')
    need_table(ctx, img)
    sb, h, w = img.sb, img.xattrs.header, img.xattrs.words
    ctx.check('inode_table_start', 96, sb.inode_table_start)
    ctx.check('directory_table_start', 186, sb.directory_table_start)
    ctx.check('fragment_table_start', 209, sb.fragment_table_start)
    ctx.check('no export table', NO64, sb.lookup_table_start)
    ctx.check('id block, id_table_start', (209, 215), (img.ids.words[0], sb.id_table_start))
    ctx.check('xattr_table_start', 223, h.xattr_table_start)
    ctx.check('id entries block', 235, w[0])
    ctx.check('xattr_id_table_start', 253, sb.xattr_id_table_start)
    ctx.check('bytes_used', 277, sb.bytes_used)
    ctx.check('user.k', [(0, b'k', b'v')], triples(img, '/a'))
    ctx.unchecked('the mount by a kernel without CONFIG_SQUASHFS_XATTR and its log lines')


@route('SQUASHFS-XATTR-091', 0)
def x091(ctx):
    one_file(ctx)
    img = mk(ctx, '-noX', *add('user.aXb=v'))
    need_table(ctx, img)
    e = xl(img, '/a')[0]
    ctx.check('type, size, name', (0, 3, b'aXb'), (e.type, e.size, e.name))
    ctx.check('name, vsize, value offsets', (4, 7, 11), (e.soff + 4, e.val.soff, e.val.soff + 4))
    ctx.check('stream length', 12, img.xattr_table.length)
    ctx.check('stored position', img.xattrs.header.xattr_table_start + 2 + 5, e.byte_pos(5))
    img = ctx.edit(img, 0, img.at(e.pos), 0)
    e = xl(img, '/a')[0]
    ctx.check('name, size', (b'a\0b', 3), (e.name, e.size))
    mounted(ctx)


def ua1(ctx, img, paths, types):
    n_ids(ctx, img, 1)
    ctx.check('types', types, [img.lookup(p).inode_type for p in paths])
    ctx.check('index', [0] * len(paths), [idx(img, p) for p in paths])
    ctx.check('entry', [(0, b'a', b'1')], triples(img, paths[0]))
    mounted(ctx)


@route('SQUASHFS-XATTR-092', 0)
def x092_gen(ctx):
    img = gpack(ctx, ['slink /l 0777 0 0 f', 'nod /c 0644 0 0 c 1 3', 'pipe /p 0644 0 0', 'sock /s 0644 0 0'],
                [(n, ['user.a=1']) for n in 'lcps'])
    ua1(ctx, img, ['/l', '/c', '/p', '/s'], [10, 12, 13, 14])
    id_entry(ctx, img, 0, count=1, size=10)
    ctx.check('stream length', 10, img.xattr_table.length)


@route('SQUASHFS-XATTR-092', 1)
def x092_star(ctx):
    x = {'user.a': '1'}
    img = sfs(ctx, [ctx.member('l', 'symlink', link='f', xattrs=x), ctx.member('c', 'char', major=1, minor=3, xattrs=x),
                    ctx.member('p', 'fifo', xattrs=x)])
    ua1(ctx, img, ['/l', '/c', '/p'], [10, 12, 13])


def eight(ctx, img):
    n_ids(ctx, img, 2)
    a, b = xl(img, '/a')[0], xl(img, '/b')[0]
    ctx.check('a: offset, type, name, vsize at, value at', (0, 0, b'k1', 6, 10),
              (a.soff, a.type, a.name, a.val.soff, a.val.soff + 4))
    ctx.need('b type', OOL, b.type)
    ctx.check('b: offset, vsize at, ref at', (18, 24, 28), (b.soff, b.val.soff, b.val.soff + 4))
    ctx.check('b reference', 6, b.val.ref)
    ctx.check('id entries', [(0, 1, 16), (18, 1, 16)], ids(img))
    ctx.check('values', (b'12345678', b'12345678'), (a.value, b.value))
    mounted(ctx)


@route('SQUASHFS-XATTR-093', 0)
def x093_mk(ctx):
    one_file(ctx, 'a', xattrs={'user.k1': b'12345678'})
    one_file(ctx, 'b', xattrs={'user.k2': b'12345678'})
    eight(ctx, mk(ctx, '-xattrs'))


@route('SQUASHFS-XATTR-093', 1)
def x093_star(ctx):
    eight(ctx, sfs(ctx, [ctx.member('a', data=b'a\n', xattrs={'user.k1': '12345678'}),
                         ctx.member('b', data=b'b\n', xattrs={'user.k2': '12345678'})]))


def names700():
    return [f'k{i:03d}' + 'x' * 96 for i in range(700)]


def many_names(ctx, img):
    need_table(ctx, img)
    es = xl(img, '/f')
    ctx.check('names', [n.encode() for n in names700()], [e.name for e in es])
    ctx.check('name length after user.', {100}, {e.size for e in es})
    ctx.check('all inline, value v', {(0, b'v')}, {(e.type, e.value) for e in es})
    ctx.check('kv stream, blocks', (76300, 10), (img.xattr_table.length, len(img.xattr_table.blocks)))
    id_entry(ctx, img, idx(img, '/f'), count=700, size=74900)
    ctx.check('name list bytes', 74200, sum(len(e.full) + 1 for e in es))
    mounted(ctx)


@route('SQUASHFS-XATTR-094', 0)
def x094_mk(ctx):
    one_file(ctx, 'f')
    many_names(ctx, mk(ctx, *add(*(f'user.{n}=v' for n in names700()))))


@route('SQUASHFS-XATTR-094', 1)
def x094_star(ctx):
    many_names(ctx, sfs(ctx, [ctx.member('f', data=b'x\n', xattrs={'user.' + n: 'v' for n in names700()})]))


not_checkable('SQUASHFS-XATTR-033', 0, 'special tool build',
              'needs squashfs-tools 4.4 (built and run by hand 2026-12-22: the field held three different nonzero values in three runs)')


LONG = 'a' * 65541


def wrapped_name(ctx, img, size, paths):
    n_ids(ctx, img, 1)
    id_entry(ctx, img, 0, ref=0, count=1, size=size)
    blocks = img.xattr_table.blocks
    ctx.check('xattr stream: blocks, bytes', (9, 65550), (len(blocks), sum(len(b.data) for b in blocks)))
    data = b''.join(b.data for b in blocks)
    ctx.check('type, size field', '00000500', data[:4].hex())
    ctx.check('the name bytes', True, data[4:65545] == LONG.encode())
    ctx.check('vsize, value', '0100000076', data[65545:].hex())
    ctx.check('inodes with xattr index 0', paths, [p for p in ('/', '/a') if getattr(img.lookup(p), 'xattr', NOID) == 0])
    mounted(ctx)


@route('SQUASHFS-XATTR-095', 0)
def x095_mk(ctx):
    one_file(ctx)
    wrapped_name(ctx, mk(ctx, *add(f'user.{LONG}=v')), 65548, ['/', '/a'])


@route('SQUASHFS-XATTR-095', 1)
def x095_gen(ctx):
    one_file(ctx)
    wrapped_name(ctx, gdir(ctx, [('a', [f'user.{LONG}=v'])]), 65550, ['/a'])


@route('SQUASHFS-XATTR-096', 0)
def x096(ctx):
    ctx.file('src/b', ctx.text(100, 'b'))
    ctx.file('list', 'file /b 0644 0 0 b\nlink /c 0644 0 0 /b\n')
    name = write_map(ctx, [('c', ['user.k=v'])])
    ctx.run('gensquashfs', '-F', 'list', '-D', 'src', '--xattr-file', name, 'out.sqfs')
    img = ctx.image()
    n_ids(ctx, img, 1)
    ctx.check('NO_XATTRS', False, img.flag('NO_XATTR'))
    id_entry(ctx, img, 0, ref=0, count=1, size=10)
    ctx.check('the stored list', '000001006b0100000076', img.xattr_table.blocks[0].data.hex())
    b, c = img.lookup('/b'), img.lookup('/c')
    ctx.check('b and c are one inode', b.ref, c.ref)
    ctx.check('type, nlink, xattr index of b', (9, 2, NOID), (b.inode_type, b.nlink, b.xattr))
    ctx.check('type and xattr index of the root', NOID, getattr(img.root, 'xattr', NOID))
    mounted(ctx)


@route('SQUASHFS-XATTR-097', 0)
def x097(ctx):
    img = ctx.base('SQUASHFS-XATTR-014')
    e = xl(img, '/a.txt')[0]
    ctx.check('value record: stream offset, vsize, reference', (140, 8, 0), (e.val.soff, e.val.vsize, e.val.ref))
    img = ctx.edit(img, 0, e.val, 0x8C)
    e = xl(img, '/a.txt')[0]
    ctx.check('type, name, reference', (0x100, b'big', 0x8C), (e.type, e.name, e.val.ref))
    ctx.check('the value after one jump', '8c00000000000000', e.value.hex())
    mounted(ctx)
