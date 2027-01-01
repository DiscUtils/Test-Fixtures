"""SQUASHFS-DUP: shared data blocks and fragments, deduplication on and off, overlapping ranges."""

from buildcheck import route


def pack(ctx, tool, files, *opts, **kw):
    """Make `files` (name -> bytes, in this order) in src, or a tar of them, and pack with a writer."""
    if tool in ('mksquashfs', 'gensquashfs'):
        for name, data in files.items():
            ctx.file('src/' + name, data, **({'xattrs': kw['xattrs'][name]} if name in kw.get('xattrs', {}) else {}))
    else:
        ctx.tar('in.tar', [ctx.member(n, data=d) for n, d in files.items()])
    if tool == 'mksquashfs':
        ctx.run(tool, 'src', 'out.sqfs', '-noappend', *opts)
    elif tool == 'gensquashfs':
        ctx.run(tool, '-D', 'src', *opts, 'out.sqfs')
    else:
        ctx.run(tool, *opts, 'out.sqfs', stdin='in.tar')
    return ctx.image()


def inodes(img, *names):
    return [img.lookup('/' + n) for n in names]


def readback(ctx, img, files):
    ctx.check('files that do not read back (decoded by sqfs.py)', [],
              [n for n, d in files.items() if img.content(img.lookup('/' + n)) != d])
    ctx.unchecked('mount')


def stored(words):
    return sum(w & 0xFFFFFF for w in words)


def shared(ctx, nodes, start=96, words=None):
    ctx.check('start_block of each', [start] * len(nodes), [i.start_block for i in nodes])
    ctx.check('block lists are the same', [nodes[0].block_list] * len(nodes), [i.block_list for i in nodes])
    if words is not None:
        ctx.check('block words', words, len(nodes[0].block_list))


def area(ctx, img, size):
    """Nothing but `size` bytes of data between byte 96 and the inode table."""
    ctx.check('end of the data area (inode_table_start)', 96 + size, img.sb.inode_table_start)


def pair(data, names=('a.bin', 'b.bin')):
    return {n: data for n in names}


@route('SQUASHFS-VAL-FILE-001', 0)
def two(ctx):
    files = pair(ctx.text(12288))
    img = pack(ctx, 'mksquashfs', files, '-b', '4096', '-comp', 'gzip')
    a, b = inodes(img, *files)
    shared(ctx, [a, b], 96, 3)
    area(ctx, img, stored(a.block_list))
    ctx.check('no fragments', 0, img.sb.fragments)
    ctx.check('flag DUPLICATE', True, img.flag('DUPLICATE'))
    ctx.check('no options block', False, img.flag('COMP_OPT'))
    readback(ctx, img, files)


def two_blocks(ctx, tool):
    files = pair(ctx.text(262144), ('a', 'b'))
    img = pack(ctx, tool, files, '--compressor', 'gzip')
    a, b = inodes(img, 'a', 'b')
    ctx.check('inode types', (2, 2), (a.inode_type, b.inode_type))
    shared(ctx, [a, b], 96, 2)
    ctx.check('(offset, size) of block_list[0]', (32, 4), a.layout['block_list[0]'])
    area(ctx, img, stored(a.block_list))
    none = 0xFFFFFFFFFFFFFFFF
    ctx.check('fragments; fragment, export and xattr table starts', (0, none, none, none),
              (img.sb.fragments, img.sb.fragment_table_start, img.sb.lookup_table_start, img.sb.xattr_id_table_start))
    ctx.check('fragment of a and b', (0xFFFFFFFF, 0xFFFFFFFF), (a.fragment, b.fragment))
    readback(ctx, img, files)


route('SQUASHFS-VAL-FILE-002', 0)(lambda ctx: two_blocks(ctx, 'gensquashfs'))
route('SQUASHFS-VAL-FILE-002', 1)(lambda ctx: two_blocks(ctx, 'tar2sqfs'))
