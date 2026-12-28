"""SQUASHFS-SB: the superblock."""

from buildcheck import route, not_checkable

NONE64 = 0xFFFFFFFFFFFFFFFF
BS = 131072
RAW = ('-noI', '-noD', '-noF', '-noX')


# ---------------------------------------------------------------- sources

SMALL = {'a': (100, 1), 'b': (200, 2), 'd/c': (300, 3)}


def small(ctx):
    """"small tree: a directory with a few small files, each with distinct content"."""
    return {p: ctx.text(*v) for p, v in SMALL.items()}


def put(ctx, files, dirs=(), where='src', xattrs=None):
    ctx.mkdir(where)
    for d in dirs:
        ctx.mkdir(f'{where}/{d}')
    for p, data in files.items():
        ctx.file(f'{where}/{p}', data, xattrs=(xattrs or {}).get(p))
    return files


def tar(ctx, files, dirs=(), rel='in.tar', xattrs=None):
    top = sorted({p.rsplit('/', 1)[0] for p in files if '/' in p} | set(dirs))
    members = [ctx.member(d, 'dir', mode=0o755) for d in top]
    members += [ctx.member(p, data=v, xattrs=(xattrs or {}).get(p)) for p, v in files.items()]
    ctx.tar(rel, members)


def build(ctx, tool, files, opts=(), dirs=(), xattrs=None, out='out.sqfs', env=None):
    """Sources (a tree, or in.tar), then `tool` with `opts`; returns the parsed image."""
    if tool in ('sqfstar', 'tar2sqfs'):
        tar(ctx, files, dirs, xattrs=xattrs)
        ctx.run(tool, *opts, out, stdin='in.tar', env=env)
    else:
        put(ctx, files, dirs, xattrs=xattrs)
        if tool == 'gensquashfs':
            ctx.run(tool, '-D', 'src', *opts, out, env=env)
        else:
            ctx.run(tool, 'src', out, *opts, env=env)
    return ctx.image(out)


def mk(ctx, files, *opts, **kw):
    return build(ctx, 'mksquashfs', files, ('-noappend', *opts), **kw)


# ---------------------------------------------------------------- checks

def raw(ctx, img, label, pos, hexes):
    ctx.check(label, hexes.replace(' ', '').lower(), img.raw(pos, len(bytes.fromhex(hexes))).hex())


def flags(ctx, img, want, label='flags'):
    ctx.check(label, f'{want:#06x}', f'{img.sb.flags:#06x}')


def tree(img):
    """{path: content} of the regular files."""
    return {p.decode()[1:]: img.content(i) for p, i in img.walk() if i.inode_type in (2, 9)}


def reads(ctx, img, files):
    ctx.check('the files read back (names)', sorted(files), sorted(tree(img)))
    ctx.check('the files read back (contents differing)', [], [p for p, v in tree(img).items() if files.get(p) != v])


def mount(ctx, img):
    """The sanity checks of squashfs_fill_super (linux v7.3 super.c, id.c, export.c, fragment.c, xattr_id.c)."""
    s, bad = img.sb, []
    size = img.size // 512 * 512
    if s.magic != 0x73717368 or s.s_major != 4 or (s.s_minor != 0 and s.s_minor < 0x8000):
        bad.append('magic or version')
    if s.bytes_used > size:
        bad.append('bytes_used beyond the device')
    if not (4096 <= s.block_size <= 1 << 20 and s.block_log <= 20 and s.block_size == 1 << s.block_log):
        bad.append('block size')
    if s.root_inode & 0xFFFF > 8192:
        bad.append('root offset')
    nxt = s.bytes_used
    if s.xattr_id_table_start != NONE64:
        h = img.xattrs.header
        if (h.xattr_ids * 16 + 8191) // 8192 * 8 != s.bytes_used - (s.xattr_id_table_start + 16):
            bad.append('xattr id index length')
        nxt = h.xattr_table_start
    if not s.no_ids or (s.no_ids * 4 + 8191) // 8192 * 8 != nxt - s.id_table_start:
        bad.append(f'id index length (next table {nxt}, id_table_start {s.id_table_start})')
    nxt = img.ids.words[0]
    if s.lookup_table_start != NONE64:
        if not s.inodes or (s.inodes * 8 + 8191) // 8192 * 8 != nxt - s.lookup_table_start:
            bad.append('export index length')
        nxt = img.export.words[0]
    if s.fragments:
        if s.fragment_table_start + (s.fragments * 16 + 8191) // 8192 * 8 > nxt:
            bad.append('fragment index runs into the next table')
        nxt = img.fragments.words[0]
    if s.directory_table_start > nxt or s.inode_table_start >= s.directory_table_start:
        bad.append('directory or inode table start')
    ctx.check("the kernel's mount-time checks (modelled from super.c) that fail", [], bad)
    ctx.check('parser errors', [], img.errors)


def valid(ctx, img, files):
    mount(ctx, img)
    reads(ctx, img, files)
    ctx.unchecked('the mount itself (its checks are modelled from super.c)')


def xattrs_of(img, path):
    return {e.full.decode(): e.value for e in img.xattr_list(img.lookup(path))}


# ---------------------------------------------------------------- magic, version

def magic(ctx, img):
    raw(ctx, img, 'bytes 0..3', 0, '68 73 71 73')
    ctx.check('le32 magic', 0x73717368, img.sb.magic)


# ---------------------------------------------------------------- block sizes

def block(ctx, tool, value, log, hexes, opts, files=None):
    files = files or small(ctx)
    img = build(ctx, tool, files, (('-noappend',) if tool == 'mksquashfs' else ()) + opts)
    ctx.check('block_size', value, img.sb.block_size)
    ctx.check('block_log', log, img.sb.block_log)
    ctx.check('(offset, size) of block_size, block_log', ((12, 4), (22, 2)),
              (img.sb.layout['block_size'], img.sb.layout['block_log']))
    if hexes:
        raw(ctx, img, 'bytes of block_size', 12, hexes)
    valid(ctx, img, files)


BLOCKS = {'SQUASHFS-SB-005': (1048576, 20, '00 00 10 00')}
ORDER = ('mksquashfs', 'gensquashfs', 'sqfstar', 'tar2sqfs')


def register_block(case, index, tool):
    @route(case, index)
    def f(ctx):
        value, log, hexes = BLOCKS[case]
        option = '-b' if tool in ('mksquashfs', 'sqfstar') else '--block-size'
        block(ctx, tool, value, log, hexes, (option, str(value)))


for i, tool in enumerate(ORDER):
    for case in BLOCKS:
        register_block(case, i, tool)


# ---------------------------------------------------------------- field edits of flags, inodes, mkfs_time

def fresh(ctx, *opts, base_flags=0xC0, files=None):
    """The records' fresh base: mksquashfs -noappend of a small tree."""
    files = small(ctx) if files is None else files
    img = mk(ctx, files, *opts)
    flags(ctx, img, base_flags, 'base flags')
    return img, files


def flag_edit(ctx, img, files, value):
    ctx.expect('base: fragments > 0', img.sb.fragments > 0, img.sb.fragments)
    img = ctx.edit(img, 0, img.sb, value)
    valid(ctx, img, files)
    return img


@route('SQUASHFS-SB-018', 0)
def bit_unknown(ctx):
    img, files = fresh(ctx)
    flags(ctx, flag_edit(ctx, img, files, 0xF0C0), 0xF0C0)


@route('SQUASHFS-SB-020', 0)
def contra_action(ctx):
    files = {'x': ctx.text(1000)}
    img = mk(ctx, files, '-no-fragments', '-action', 'fragments@name(x)')
    ctx.check('fragments', 1, img.sb.fragments)
    flags(ctx, img, 0xD0)
    valid(ctx, img, files)


@route('SQUASHFS-SB-020', 1)
def contra_nofrag(ctx):
    img, files = fresh(ctx)
    img = flag_edit(ctx, img, files, 0xD0)
    flags(ctx, img, 0xD0)


@route('SQUASHFS-SB-020', 2)
def contra_export_set(ctx):
    img, files = fresh(ctx, '-no-exports', base_flags=0x40)
    ctx.check('base lookup_table_start', NONE64, img.sb.lookup_table_start)
    img = ctx.edit(img, 0, img.sb, 0xC0)
    flags(ctx, img, 0xC0)
    valid(ctx, img, files)


@route('SQUASHFS-SB-020', 3)
def contra_export_clear(ctx):
    img, files = fresh(ctx)
    ctx.expect('base: export table present', img.sb.lookup_table_start != NONE64)
    img = ctx.edit(img, 0, img.sb, 0x40)
    flags(ctx, img, 0x40)
    valid(ctx, img, files)


@route('SQUASHFS-SB-023', 0)
def inodes_max(ctx):
    img, files = fresh(ctx, '-no-exports', base_flags=0x40)
    ctx.check('base lookup_table_start', NONE64, img.sb.lookup_table_start)
    img = ctx.edit(img, 0, img.sb, 0xFFFFFFFF)
    ctx.check('inodes', 0xFFFFFFFF, img.sb.inodes)
    reads(ctx, img, files)
    ctx.unchecked('the mount')


# ---------------------------------------------------------------- counts

@route('SQUASHFS-SB-021', 0)
def one_mk(ctx):
    img = mk(ctx, {})
    ctx.check('inodes', 1, img.sb.inodes)
    ctx.check('fragments', 0, img.sb.fragments)
    ctx.check('export payload bytes', 8, sum(len(b.data) for b in img.export.stream.blocks))
    ctx.check('export blocks', 1, len(img.export.stream.blocks))
    b = img.export.stream.blocks[0]
    ctx.check('export block bytes on disk (2+8)', 10, b.end - b.pos)
    ctx.check('8-byte index follows', (b.end, 8), (img.sb.lookup_table_start, 8 * len(img.export.words)))
    ctx.check('root listing', [], img.dir(img.root).names)
    valid(ctx, img, {})


@route('SQUASHFS-SB-021', 1)
@route('SQUASHFS-SB-021', 2)
def one_ng(ctx):
    img = build(ctx, ('gensquashfs', 'tar2sqfs')[ctx.index - 1], {})
    ctx.check('inodes', 1, img.sb.inodes)
    ctx.check('root listing', [], img.dir(img.root).names)
    if ctx.index == 1:
        ctx.check('no export table', NONE64, img.sb.lookup_table_start)
    valid(ctx, img, {})


def empties(n):
    return {f'f{i:05d}': b'' for i in range(n)}


def lookup_blocks(ctx, img, inodes, blocks):
    ctx.check('inodes', inodes, img.sb.inodes)
    ctx.need('an export table', True, img.export is not None)
    ctx.check('export payload bytes', inodes * 8, sum(len(b.data) for b in img.export.stream.blocks))
    ctx.check('export metadata blocks', blocks, len(img.export.stream.blocks))
    ctx.check('next_table - lookup_table_start', blocks * 8, img.ids.words[0] - img.sb.lookup_table_start)
    ctx.check('index words more than 8194 apart', [],
              [(a, b) for a, b in zip(img.export.words, img.export.words[1:]) if b - a > 8194])


@route('SQUASHFS-SB-043', 0)
def many_inodes(ctx):
    files = empties(70000)
    img = mk(ctx, files)
    lookup_blocks(ctx, img, 70001, 69)
    ctx.check('index array bytes', 552, 8 * len(img.export.words))
    mount(ctx, img)
    ctx.check('names in the root', 70000, len(img.dir(img.root).names))
    ctx.unchecked('the mount and stat -f')


@route('SQUASHFS-SB-043', 1)
def inodes_max_edit(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-no-exports')
    ctx.check('base lookup_table_start', NONE64, img.sb.lookup_table_start)
    img = ctx.edit(img, 0, img.sb, 0xFFFFFFFF)
    ctx.check('inodes', 4294967295, img.sb.inodes)
    ctx.check('lookup_table_start', NONE64, img.sb.lookup_table_start)
    reads(ctx, img, files)
    ctx.unchecked('the mount and stat -f')


# ---------------------------------------------------------------- bytes_used and the file length

def exact(ctx, tool, args, src, stdin_tar, unit=4096, size=5000):
    """Build, lengthen the one file by the gap to `unit`, rebuild; repeat while compressed tables still shift bytes_used."""
    for attempt in range(8):
        data = ctx.random(size, 7)
        if stdin_tar:
            tar(ctx, {'f': data})
            ctx.run(tool, *args, 'out.sqfs', stdin='in.tar')
        else:
            put(ctx, {'f': data})
            ctx.run(tool, *src, *args)
        img = ctx.image()
        gap = (unit - img.sb.bytes_used % unit) % unit
        if not gap:
            break
        previous = img.sb.bytes_used
        size += gap
        ctx.need('the file stays below 131072 bytes', True, size < BS)
    ctx.note(f'{attempt + 1} builds, file of {size} bytes')
    if tool == 'mksquashfs':
        ctx.check('the how: one rebuild is enough (bytes_used grows by exactly the added bytes)', 1, attempt)
    ctx.check('bytes_used == file length', img.size, img.sb.bytes_used)
    ctx.check(f'bytes_used % {unit}', 0, img.sb.bytes_used % unit)
    ctx.check('it is a multiple of 4096', unit == 4096, img.sb.bytes_used % 4096 == 0)
    ctx.check('(offset, size) of bytes_used', (40, 8), img.sb.layout['bytes_used'])
    valid(ctx, img, {'f': data})


@route('SQUASHFS-SB-026', 0)
def exact_mk(ctx):
    exact(ctx, 'mksquashfs', (), ('src', 'out.sqfs', '-noappend', '-nopad', '-no-fragments', *RAW, '-noId'), False, 1024, 4000)


@route('SQUASHFS-SB-026', 1)
def exact_sqfstar(ctx):
    exact(ctx, 'sqfstar', ('-force', '-nopad'), (), True)


@route('SQUASHFS-SB-026', 2)
def exact_gen(ctx):
    exact(ctx, 'gensquashfs', (), ('--pack-dir', 'src', '--force', '--no-pad', 'out.sqfs'), False)


@route('SQUASHFS-SB-026', 3)
def exact_tar2sqfs(ctx):
    exact(ctx, 'tar2sqfs', ('--force', '--no-pad'), (), True)


def padded(ctx, img, files):
    bu = img.sb.bytes_used
    ctx.expect('bytes_used is no multiple of 4096', bu % 4096, bu)
    ctx.check('file length = bytes_used padded to 4096', (bu + 4095) // 4096 * 4096, img.size)
    ctx.expect('1..4095 zero bytes follow', 0 < img.size - bu < 4096 and not any(img.raw(bu, img.size - bu)), img.size - bu)
    valid(ctx, img, files)


@route('SQUASHFS-SB-039', 1)
def pad_mk(ctx):
    files = small(ctx)
    padded(ctx, mk(ctx, files), files)


@route('SQUASHFS-SB-039', 0)
def trailing(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-nopad')
    ctx.check('file length before the append = bytes_used', img.sb.bytes_used, img.size)
    bu = img.sb.bytes_used
    with open(img.path, 'ab') as f:
        f.write(b'\xa5' * 4096)
    img = ctx.image()
    ctx.check('file length', bu + 4096, img.size)
    ctx.check('bytes_used untouched', bu, img.sb.bytes_used)
    valid(ctx, img, files)


# ---------------------------------------------------------------- root and table starts

def root260(ctx, img, files):
    ctx.check('inode bytes before the root (260 * 32)', 8320, img.root.soff)
    ctx.check('root offset', 128, img.sb.root_inode & 0xFFFF)
    ctx.expect('root block start is nonzero', img.sb.root_inode >> 16, img.sb.root_inode)
    ctx.check('the root is written last', img.inodes[-1].soff, img.root.soff)
    ctx.check('the files list', 260, len(img.dir(img.root).names))
    valid(ctx, img, files)


@route('SQUASHFS-SB-029', 0)
def root_mk(ctx):
    files = {f'f{i:03d}': b'' for i in range(260)}
    img = mk(ctx, files, *RAW)
    ctx.check('root_inode', 0x20020080, img.sb.root_inode)
    ctx.check('root_inode in decimal', 537002112, img.sb.root_inode)
    ctx.check('block start', 8194, img.sb.root_inode >> 16)
    root260(ctx, img, files)


@route('SQUASHFS-SB-029', 1)
def root_gen(ctx):
    files = put(ctx, {f'f{i:03d}': b'' for i in range(260)})
    ctx.run('gensquashfs', '--pack-dir', 'src', '--force', 'out.sqfs')
    root260(ctx, ctx.image(), files)


K = {'a': {'user.k': 'v'}}


def layout(ctx, img, numbers):
    """numbers: {label: (record, image)} pairs for the worked layout."""
    for label, (want, got) in numbers.items():
        ctx.check(label, want, got)


# ---------------------------------------------------------------- a gap after the fragment index

@route('SQUASHFS-SB-055', 0)
def gap(ctx):
    files = small(ctx)
    img = mk(ctx, files, '-exports', xattrs=K)
    s = img.sb
    ctx.need('base: fragments, export, xattr', (True, True, True),
             (s.fragments > 0, img.export is not None, img.xattrs is not None))
    ctx.check('base: each index has one word', (1, 1, 1, 1), tuple(
        len(t.words) for t in (img.fragments, img.export, img.ids, img.xattrs)))
    old = dict(s.values)
    xs = old['xattr_id_table_start']
    values = (img.word(img.export, 0).word, img.word(img.ids, 0).word, img.xattrs.header.xattr_table_start,
              img.xattrs.words[0])
    export_at, id_at = old['lookup_table_start'], old['id_table_start']
    img = ctx.insert(img, 0, old['fragment_table_start'] + 8, bytes(16))
    for k, field in enumerate(('lookup_table_start', 'id_table_start', 'xattr_id_table_start', 'bytes_used'), 1):
        img = ctx.edit(img, k, img.sb, old[field] + 16)
    for k, (pos, value) in enumerate(zip((export_at, id_at, xs, xs + 16), values), 5):
        img = ctx.edit(img, k, img.at(pos + 16), value + 16)
    ctx.check('the 16 bytes after the fragment index are zero', bytes(16), img.raw(old['fragment_table_start'] + 8, 16))
    ctx.check('slack: fragment index end + 16 = first export block', old['fragment_table_start'] + 24, img.export.words[0])
    ctx.check('file length at least bytes_used', True, img.size >= img.sb.bytes_used)
    ctx.check('user.k', {'user.k': b'v'}, xattrs_of(img, '/a'))
    valid(ctx, img, files)


# ---------------------------------------------------------------- ignored superblock bits


@route('SQUASHFS-SB-058', 0)
def root_high(ctx):
    img, _ = fresh(ctx)
    base = img.raw(0, img.size)
    before, value = tree(img), img.sb.root_inode
    ctx.check('base: bits 48-63 are zero', 0, value >> 48)
    img = ctx.edit(img, 0, img.sb, 1)
    ctx.check('root_inode', value | 0x0001000000000000, img.sb.root_inode)
    ctx.check('the block the kernel takes, (unsigned int)(root_inode >> 16)', value >> 16,
              (img.sb.root_inode >> 16) & 0xFFFFFFFF)
    root = img.inode_ref(img.sb.root_inode & 0xFFFFFFFFFFFF)
    ctx.check('the root listing', sorted(n for n in (b'a', b'b', b'd')), img.dir(root).names)
    ctx.check('contents as the base', sorted(before), sorted(SMALL))
    ctx.check('every other byte as the base', True, img.raw(96, img.size - 96) == base[96:])
    ctx.unchecked('the mount')
