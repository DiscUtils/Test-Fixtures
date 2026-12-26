"""SQUASHFS-OWNER: the id table and the two owner indexes of every inode."""
import struct

from buildcheck import route


# ---------------------------------------------------------------- helpers

def mk(ctx, *options, defs=()):
    ctx.mkdir('src')
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *options, *[a for d in defs for a in ('-p', d)], timeout=800)
    return ctx.image()


def mk_pf(ctx, lines, *options):
    ctx.mkdir('src')
    ctx.file('defs.txt', ''.join(x + '\n' for x in lines))
    ctx.run('mksquashfs', 'src', 'out.sqfs', '-noappend', *options, '-pf', 'defs.txt', timeout=800)
    return ctx.image()


def gen(ctx, lines, *options, files=()):
    """gensquashfs from a pack file with a pack dir src holding `files`."""
    ctx.mkdir('src')
    for i, f in enumerate(files):
        ctx.file('src/' + f, f'content of {f}\n' if len(files) < 100 else b'')
    ctx.file('list.txt', ''.join(x + '\n' for x in lines))
    ctx.run('gensquashfs', '--pack-file', 'list.txt', '--pack-dir', 'src', *options, 'out.sqfs', timeout=800)
    return ctx.image()


def ids(img):
    return [e.id for e in img.ids.entries]


def table(ctx, img, want):
    ctx.check('superblock no_ids', len(want), img.sb.no_ids)
    ctx.check('id table', want, ids(img))


def owners(ctx, img, want, label='uid and guid index words'):
    """{path: (uid index, guid index)}."""
    ctx.check(label, want, {p: (img.lookup(p).uid, img.lookup(p).guid) for p in want})
    ctx.check('the index words are at bytes 4-5 and 6-7', [(4, 2), (6, 2)],
              [img.root.layout['uid'], img.root.layout['guid']])
    ctx.unchecked('stat on a mount (the ids are resolved through the parsed table)')


def all_at(ctx, img, pair, count, paths):
    """Every inode of the image holds the index pair."""
    ctx.check('inodes', count, len(img.inodes))
    ctx.check('index pairs of all inodes', {pair}, {(i.uid, i.guid) for i in img.inodes})
    owners(ctx, img, {p: pair for p in paths})


def contents(ctx, img, want):
    ctx.check('contents', want, {p: img.content(img.lookup(p)) for p in want})


F12 = ('/', '/f1', '/f2')
ECHO = {'/f1': b'one\n', '/f2': b'two\n'}


def echo_defs(uid, gid):
    return [f'f1 f 644 {uid} {gid} echo one', f'f2 f 644 {uid} {gid} echo two']


def two_lines(uid, gid):
    return [f'file f1 0644 {uid} {gid}', f'file f2 0644 {uid} {gid}']


# ----------------------------------------------------------------

@route('SQUASHFS-OWNER-001', 0)
def o001_mk(ctx):
    img = mk(ctx, '-root-uid', '0', '-root-gid', '0', defs=echo_defs(0, 0))
    table(ctx, img, [0])
    all_at(ctx, img, (0, 0), 3, F12)
    ctx.check('bytes 4-7 of every base header', {bytes(4)}, {i.raw(4, 4) for i in img.inodes})
    contents(ctx, img, ECHO)


@route('SQUASHFS-OWNER-001', 1)
def o001_gen(ctx):
    img = gen(ctx, two_lines(0, 0), files=('f1', 'f2'))
    table(ctx, img, [0])
    all_at(ctx, img, (0, 0), 3, F12)
    ctx.check('bytes 4-7 of every base header', {bytes(4)}, {i.raw(4, 4) for i in img.inodes})


def one_entry(ctx, img, ident):
    table(ctx, img, [ident])
    all_at(ctx, img, (0, 0), 3, F12)


@route('SQUASHFS-OWNER-002', 0)
def o002_mk(ctx):
    one_entry(ctx, mk(ctx, '-root-uid', '1000', '-root-gid', '1000', defs=echo_defs(1000, 1000)), 1000)


@route('SQUASHFS-OWNER-002', 1)
def o002_gen(ctx):
    one_entry(ctx, gen(ctx, two_lines(1000, 1000), '--defaults', 'uid=1000,gid=1000', files=('f1', 'f2')), 1000)


def two_entries(ctx, img):
    table(ctx, img, [1000, 2000])
    all_at(ctx, img, (0, 1), 3, F12)
    ctx.check('bytes 4-7 of every base header', {b'\0\0\1\0'}, {i.raw(4, 4) for i in img.inodes})


@route('SQUASHFS-OWNER-003', 0)
def o003_mk(ctx):
    two_entries(ctx, mk(ctx, '-root-uid', '1000', '-root-gid', '2000', defs=echo_defs(1000, 2000)))


@route('SQUASHFS-OWNER-003', 1)
def o003_gen(ctx):
    two_entries(ctx, gen(ctx, two_lines(1000, 2000), '--defaults', 'uid=1000,gid=2000', files=('f1', 'f2')))


@route('SQUASHFS-OWNER-003', 2)
def o003_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member(n, data=n, uid=1000, gid=2000) for n in ('f1', 'f2')])
    ctx.run('sqfstar', '-numeric-owner', '-root-uid', '1000', '-root-gid', '2000', 'out.sqfs', stdin='in.tar')
    two_entries(ctx, ctx.image())


def large(ctx, img):
    table(ctx, img, [70000])
    ctx.check('id entry 0 as bytes (u32 0x00011170)', bytes.fromhex('70110100'), img.ids.entries[0].raw())
    all_at(ctx, img, (0, 0), 2, ('/', '/f1'))


@route('SQUASHFS-OWNER-004', 0)
def o004_mk(ctx):
    large(ctx, mk(ctx, '-root-uid', '70000', '-root-gid', '70000', defs=['f1 f 644 70000 70000 echo one']))


@route('SQUASHFS-OWNER-004', 1)
def o004_gen(ctx):
    large(ctx, gen(ctx, ['file f1 0644 70000 70000'], '--defaults', 'uid=70000,gid=70000', files=('f1',)))


# ---------------------------------------------------------------- many ids

def by_name(img):
    """name -> inode of the root's entries."""
    return {e.name.decode(): img.entry_inode(e) for e in img.dir(img.root).entries}


def indexed(ctx, img, entries, count, width):
    """f<k> holds the index pair (k, k), and entry k is 1000 + k; the root holds (0, 0)."""
    ctx.check('files', count, len(entries))
    wrong = [(n, i.uid, i.guid) for n, i in entries.items() if (i.uid, i.guid) != (int(n[1:]), int(n[1:]))]
    ctx.check('files whose index pair is not (k, k)', [], wrong[:5])
    ctx.check('names', [f'f{k:0{width}d}' for k in range(count)], sorted(entries))
    ctx.check('root index pair', (0, 0), (img.root.uid, img.root.guid))


def over_2048(ctx, img):
    ctx.check('superblock no_ids', 2049, img.sb.no_ids)
    ctx.check('ids are 1000 + index', list(range(1000, 3049)), ids(img))
    ctx.check('index words', 2, len(img.ids.words))
    ctx.check('payload of the two id blocks', [8192, 4], [len(b.data) for b in img.ids.stream.blocks])
    indexed(ctx, img, by_name(img), 2049, 4)
    a, b = img.ids.entries[2047], img.ids.entries[2048]
    ctx.check('entry 2047: stream offset (block 0, offset 8188) and id', (8188, 3047), (a.soff, a.id))
    ctx.check('entry 2048: stream offset (block 1, offset 0) and id', (8192, 3048), (b.soff, b.id))
    ctx.unchecked('stat on a mount')


def k_lines(fmt, count, width):
    return [fmt.format(n=f'f{k:0{width}d}', i=1000 + k) for k in range(count)]


@route('SQUASHFS-OWNER-005', 0)
def o005_mk(ctx):
    img = mk_pf(ctx, k_lines('{n} f 644 {i} {i} echo {n}', 2049, 4), '-noId', '-root-uid', '1000', '-root-gid', '1000')
    ctx.check('NOID flag', True, img.flag('NOID'))
    over_2048(ctx, img)


@route('SQUASHFS-OWNER-005', 1)
def o005_gen(ctx):
    img = gen(ctx, k_lines('file {n} 0644 {i} {i}', 2049, 4), '--defaults', 'uid=1000,gid=1000',
              files=[f'f{k:04d}' for k in range(2049)])
    over_2048(ctx, img)


def limit(ctx, img):
    ctx.check('superblock no_ids (65536 stored in 16 bits)', 0, img.sb.no_ids)
    t = img._table('id table', img.sb.id_table_start, 65536, 4)     # the parser takes the count from no_ids
    img._fill(t, 'id entry', 65536, 'I', 'id')
    ctx.check('the id table holds 1000 + index', True, [e.id for e in t.entries] == list(range(1000, 66536)))
    ctx.check('index words', 32, len(t.words))
    entries = by_name(img)
    indexed(ctx, img, entries, 65536, 5)
    ctx.check('index 65535 is used', 65535, max(i.uid for i in entries.values()))
    ctx.unchecked('the mount failing with EINVAL')


@route('SQUASHFS-OWNER-006', 0)
def o006_mk(ctx):
    lines = k_lines('{n} f 644 {i} {i} echo {n}', 65536, 5)
    img = mk_pf(ctx, lines, '-noId', '-root-uid', '1000', '-root-gid', '1000')
    ctx.check('NOID flag', True, img.flag('NOID'))
    limit(ctx, img)
    # symlinks, not 'echo' files: a second 65536 commands would pass the route's time limit
    ctx.file('more.txt', ''.join(f'l{k} s 777 {1000 + k} {1000 + k} /t\n' for k in range(65537)))
    r = ctx.run('mksquashfs', 'src', 'more.sqfs', '-noappend', '-noId', '-root-uid', '1000', '-root-gid', '1000',
                '-pf', 'more.txt', ok=None, timeout=800)
    ctx.expect('a 65537th id stops with Out of uids!', r.rc != 0 and 'Out of uids!' in r.text, r.tail)


@route('SQUASHFS-OWNER-006', 1)
def o006_gen(ctx):
    names = [f'f{k:05d}' for k in range(65536)]
    lines = k_lines('file {n} 0644 {i} {i}', 65536, 5)
    ctx.deviation('the required values uid=1000 and gid=1000 are one argument, uid=1000,gid=1000, as the options say')
    limit(ctx, gen(ctx, lines, '--defaults', 'uid=1000,gid=1000', files=names))
    r = ctx.run('gensquashfs', '--pack-file', 'list.txt', '--pack-dir', 'src', 'no-defaults.sqfs', ok=None, timeout=800)
    ctx.expect('without --defaults the root id 0 is a 65537th and the run fails', r.rc != 0, r.tail)
    ctx.note(f'without --defaults: exit {r.rc}: {r.tail[-160:]}')


# ---------------------------------------------------------------- forced owner

def forced_tree(ctx):
    for p, u, g in (('f1', 1000, 2000), ('f2', 3000, 4000), ('d/f3', 5000, 6000)):
        ctx.file('src/' + p, p + '\n', uid=u, gid=g)
    ctx.attrs('src/d', uid=7000, gid=8000)
    ctx.attrs('src', uid=9000, gid=9001)
    ctx.choice('owners 1000:2000, 3000:4000, 5000:6000 on the files, 7000:8000 on d, 9000:9001 on src')


def forced(ctx, img):
    table(ctx, img, [0])
    all_at(ctx, img, (0, 0), 5, ('/', '/d', '/d/f3', '/f1', '/f2'))


@route('SQUASHFS-OWNER-007', 0)
def o007_all_root(ctx):
    forced_tree(ctx)
    forced(ctx, mk(ctx, '-all-root'))


@route('SQUASHFS-OWNER-007', 1)
def o007_force(ctx):
    forced_tree(ctx)
    forced(ctx, mk(ctx, '-force-uid', '0', '-force-gid', '0'))


@route('SQUASHFS-OWNER-007', 2)
def o007_sqfstar(ctx):
    ctx.tar('in.tar', [ctx.member('d', 'dir', mode=0o755, uid=7000, gid=8000),
                       ctx.member('d/f3', data='3', uid=5000, gid=6000),
                       ctx.member('f1', data='1', uid=1000, gid=2000), ctx.member('f2', data='2', uid=3000, gid=4000)])
    ctx.run('sqfstar', '-all-root', 'out.sqfs', stdin='in.tar')
    forced(ctx, ctx.image())


@route('SQUASHFS-OWNER-007', 3)
def o007_gen(ctx):
    forced_tree(ctx)
    ctx.run('gensquashfs', '--all-root', '-D', 'src', 'out.sqfs')
    forced(ctx, ctx.image())


# ---------------------------------------------------------------- every kind

KINDS = {'/': 1, '/dir1': 1, '/f1': 2, '/ln1': 3, '/blk1': 4, '/chr1': 5, '/fifo1': 6, '/sock1': 7}


def every_kind(ctx, img):
    table(ctx, img, [1000, 2000])
    ctx.check('inode types', KINDS, {p: img.lookup(p).inode_type for p in KINDS})
    all_at(ctx, img, (0, 1), 8, tuple(KINDS))


@route('SQUASHFS-OWNER-008', 0)
def o008_mk(ctx):
    defs = ['dir1 d 755 1000 2000', 'f1 f 644 1000 2000 echo one', 'ln1 s 777 1000 2000 f1',
            'blk1 b 644 1000 2000 8 0', 'chr1 c 644 1000 2000 1 3', 'fifo1 i 644 1000 2000 f',
            'sock1 i 644 1000 2000 s']
    every_kind(ctx, mk(ctx, '-root-uid', '1000', '-root-gid', '2000', defs=defs))


@route('SQUASHFS-OWNER-008', 1)
def o008_gen(ctx):
    every_kind(ctx, gen(ctx, [
        'dir dir1 0755 1000 2000', 'file f1 0644 1000 2000', 'slink ln1 0777 1000 2000 f1',
        'nod blk1 0644 1000 2000 b 8 0', 'nod chr1 0644 1000 2000 c 1 3', 'pipe fifo1 0644 1000 2000',
        'sock sock1 0644 1000 2000'], '--defaults', 'uid=1000,gid=2000', files=('f1',)))


# ---------------------------------------------------------------- values and order

RAWIDS = [65534, 65535, 65536, 4294967295]


def raw_ids(ctx, img):
    table(ctx, img, RAWIDS)
    owners(ctx, img, {'/': (0, 0), '/f1': (0, 0), '/f2': (1, 1), '/f3': (2, 2), '/f4': (3, 3)})
    ctx.choice('one image holds all four variant values')
    ctx.unchecked('the overflow id 65534 shown for 4294967295')


@route('SQUASHFS-OWNER-009', 0)
def o009_mk(ctx):
    words = ('one', 'two', 'three', 'four')
    raw_ids(ctx, mk(ctx, '-root-uid', '65534', '-root-gid', '65534',
                    defs=[f'f{k + 1} f 644 {i} {i} echo {w}' for k, (i, w) in enumerate(zip(RAWIDS, words))]))


@route('SQUASHFS-OWNER-009', 1)
def o009_gen(ctx):
    raw_ids(ctx, gen(ctx, [f'file f{k + 1} 0644 {i} {i}' for k, i in enumerate(RAWIDS)],
                     '--defaults', 'uid=65534,gid=65534', files=('f1', 'f2', 'f3', 'f4')))


def unsorted(ctx, img):
    table(ctx, img, [2000, 1000])
    owners(ctx, img, {'/': (0, 0), '/f1': (0, 0), '/f2': (1, 1)})


@route('SQUASHFS-OWNER-010', 0)
def o010_mk(ctx):
    unsorted(ctx, mk(ctx, '-root-uid', '2000', '-root-gid', '2000',
                     defs=['f1 f 644 2000 2000 echo one', 'f2 f 644 1000 1000 echo two']))


@route('SQUASHFS-OWNER-010', 1)
def o010_gen(ctx):
    unsorted(ctx, gen(ctx, ['file f1 0644 2000 2000', 'file f2 0644 1000 1000'],
                      '--defaults', 'uid=2000,gid=2000', files=('f1', 'f2')))


# ---------------------------------------------------------------- one full block

def full_block(ctx, img):
    ctx.check('superblock no_ids', 2048, img.sb.no_ids)
    ctx.check('the table holds ids 0..2047', list(range(2048)), sorted(ids(img)))
    ctx.check('index words', 1, len(img.ids.words))
    ctx.check('one block of 8192 bytes', [8192], [len(b.data) for b in img.ids.stream.blocks])
    entries = by_name(img)
    ctx.check('symlinks', 2048, len(entries))
    table_ = ids(img)
    wrong = [n for n, i in entries.items() if (table_[i.uid], table_[i.guid], i.symlink) != (int(n[1:]), int(n[1:]), b'/t')]
    ctx.check('links l<i> that are not owned i:i with target /t', [], wrong[:5])
    ctx.check('l0 uid, l2047 uid and gid', (0, 2047, 2047),
              (table_[entries['l0'].uid], table_[entries['l2047'].uid], table_[entries['l2047'].guid]))
    ctx.unchecked('stat and readlink on a mount')


@route('SQUASHFS-OWNER-011', 0)
def o011_mk(ctx):
    full_block(ctx, mk_pf(ctx, [f'l{i} s 777 {i} {i} /t' for i in range(2048)]))


@route('SQUASHFS-OWNER-011', 1)
def o011_gen(ctx):
    ctx.file('list.txt', 'dir / 0755 0 0\n' + ''.join(f'slink /l{i} 0777 {i} {i} /t\n' for i in range(2048)))
    ctx.run('gensquashfs', '--pack-file', 'list.txt', 'out.sqfs')
    full_block(ctx, ctx.image())


# ---------------------------------------------------------------- extended types

@route('SQUASHFS-OWNER-012', 0)
def o012_mk(ctx):
    defs = ['a0 d 755 0 0', 'dir1 d 755 1000 2000', 'f1 f 644 1000 2000 echo one', 'ln1 s 777 1000 2000 f1',
            'blk1 b 644 1000 2000 8 0', 'chr1 c 644 1000 2000 1 3', 'fifo1 i 644 1000 2000 f',
            'sock1 i 644 1000 2000 s']
    img = mk(ctx, '-root-uid', '0', '-root-gid', '0', '-xattrs-add', 'trusted.t=abc', defs=defs)
    table(ctx, img, [0, 1000, 2000])
    types = {'/': 8, '/a0': 8, '/dir1': 8, '/f1': 9, '/ln1': 10, '/blk1': 11, '/chr1': 12, '/fifo1': 13, '/sock1': 14}
    ctx.check('inode types', types, {p: img.lookup(p).inode_type for p in types})
    ctx.check('inodes', 9, len(img.inodes))
    owners(ctx, img, {p: (0, 0) if p in ('/', '/a0') else (1, 2) for p in types})
    ctx.check('every inode carries trusted.t=abc', {p: {b'trusted.t': b'abc'} for p in types},
              {p: {e.full: e.value for e in img.xattr_list(img.lookup(p))} for p in types})
