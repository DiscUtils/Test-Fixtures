"""SQUASHFS-OWNER: the id table and the two owner indexes of every inode."""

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


def k_lines(fmt, count, width):
    return [fmt.format(n=f'f{k:0{width}d}', i=1000 + k) for k in range(count)]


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


@route('SQUASHFS-VAL-OWNER-006', 0)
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


@route('SQUASHFS-VAL-OWNER-006', 1)
def o006_gen(ctx):
    names = [f'f{k:05d}' for k in range(65536)]
    lines = k_lines('file {n} 0644 {i} {i}', 65536, 5)
    ctx.deviation('the required values uid=1000 and gid=1000 are one argument, uid=1000,gid=1000, as the options say')
    limit(ctx, gen(ctx, lines, '--defaults', 'uid=1000,gid=1000', files=names))
    r = ctx.run('gensquashfs', '--pack-file', 'list.txt', '--pack-dir', 'src', 'no-defaults.sqfs', ok=None, timeout=800)
    ctx.expect('without --defaults the root id 0 is a 65537th and the run fails', r.rc != 0, r.tail)
    ctx.note(f'without --defaults: exit {r.rc}: {r.tail[-160:]}')


# ---------------------------------------------------------------- every kind

KINDS = {'/': 1, '/dir1': 1, '/f1': 2, '/ln1': 3, '/blk1': 4, '/chr1': 5, '/fifo1': 6, '/sock1': 7}


def every_kind(ctx, img):
    table(ctx, img, [1000, 2000])
    ctx.check('inode types', KINDS, {p: img.lookup(p).inode_type for p in KINDS})
    all_at(ctx, img, (0, 1), 8, tuple(KINDS))


@route('SQUASHFS-VAL-OWNER-007', 0)
def o008_mk(ctx):
    defs = ['dir1 d 755 1000 2000', 'f1 f 644 1000 2000 echo one', 'ln1 s 777 1000 2000 f1',
            'blk1 b 644 1000 2000 8 0', 'chr1 c 644 1000 2000 1 3', 'fifo1 i 644 1000 2000 f',
            'sock1 i 644 1000 2000 s']
    every_kind(ctx, mk(ctx, '-root-uid', '1000', '-root-gid', '2000', defs=defs))


@route('SQUASHFS-VAL-OWNER-007', 1)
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


@route('SQUASHFS-VAL-OWNER-008', 0)
def o009_mk(ctx):
    words = ('one', 'two', 'three', 'four')
    raw_ids(ctx, mk(ctx, '-root-uid', '65534', '-root-gid', '65534',
                    defs=[f'f{k + 1} f 644 {i} {i} echo {w}' for k, (i, w) in enumerate(zip(RAWIDS, words))]))


@route('SQUASHFS-VAL-OWNER-008', 1)
def o009_gen(ctx):
    raw_ids(ctx, gen(ctx, [f'file f{k + 1} 0644 {i} {i}' for k, i in enumerate(RAWIDS)],
                     '--defaults', 'uid=65534,gid=65534', files=('f1', 'f2', 'f3', 'f4')))
