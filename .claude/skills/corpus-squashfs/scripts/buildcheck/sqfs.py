"""Raw SquashFS 4.0 parser, independent of the SquashFS tools (python3 stdlib, and ctypes for lz4, lzo and zstd).

    img = Image('out.sqfs', offset=0)
    img.sb.flags, img.errors                       superblock fields (kernel names); what could not be parsed
    img.inodes                                     every inode, in inode table order
    img.lookup('/d/x'), img.entry('/d/x')          inode / directory entry of a path (NotFound when absent)
    img.dir(inode).headers[0].entries[0].name      a listing: headers, entries, lpos (byte position in the listing)
    img.inode_table.blocks, img.dir_table.blocks   metadata blocks: pos, hdr, stored, compressed, start, data, soff
    img.fragments, .ids, .export, .xattrs          tables: words (raw u64 index), entries, stream (its blocks)
    img.blocks(inode), img.content(inode)          block list with positions; file bytes
    img.xattr_list(inode)                          [entry...] with type, size, name, value, full
    img.raw(pos, n), img.at(pos)                   raw bytes; a Rec at a raw position (for edits)

Positions (`pos`) count from the superblock, as the format's own do; `offset` (where the image starts in the file) is added when
reading. A structure in metadata has `soff`, its offset in the table's stream (block contents without their 2-byte headers).
"""
import ctypes
import lzma
import os
import struct
import zlib

NONE32, NONE64 = 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF
META = 8192
COMPRESSORS = {1: 'gzip', 2: 'lzma', 3: 'lzo', 4: 'xz', 5: 'lz4', 6: 'zstd'}
FLAGS = {'NOI': 0x1, 'NOD': 0x2, 'CHECK': 0x4, 'NOF': 0x8, 'NO_FRAG': 0x10, 'ALWAYS_FRAG': 0x20, 'DUPLICATE': 0x40,
         'EXPORT': 0x80, 'NOX': 0x100, 'NO_XATTR': 0x200, 'COMP_OPT': 0x400, 'NOID': 0x800}
TYPES = {1: 'dir', 2: 'reg', 3: 'symlink', 4: 'blkdev', 5: 'chrdev', 6: 'fifo', 7: 'socket',
         8: 'ldir', 9: 'lreg', 10: 'lsymlink', 11: 'lblkdev', 12: 'lchrdev', 13: 'lfifo', 14: 'lsocket'}
XATTR_PREFIX = {0: b'user.', 1: b'trusted.', 2: b'security.'}


class SqfsError(Exception):
    """The image cannot be parsed at the place asked for."""


class NotFound(SqfsError):
    """The path is not in the image."""


# ---------------------------------------------------------------- decompressors

_libs = {}


def _lib(name):
    if name not in _libs:
        _libs[name] = ctypes.CDLL(name)
    return _libs[name]


def decompress(comp, data, limit):
    """`data` decompressed with compressor id `comp`; SqfsError when it is damaged or gives more than `limit` bytes."""
    try:
        if comp == 1:
            d = zlib.decompressobj()
            out = d.decompress(data, limit + 1)
            if not d.eof:
                raise SqfsError('gzip stream does not end' if len(out) <= limit else f'more than {limit} bytes')
        elif comp in (2, 4):
            d = lzma.LZMADecompressor(lzma.FORMAT_ALONE if comp == 2 else lzma.FORMAT_XZ)
            out = d.decompress(data, limit + 1)
            if comp == 4 and not d.eof:
                raise SqfsError('xz stream does not end')
        elif comp in (3, 5, 6):
            buf = ctypes.create_string_buffer(limit)
            if comp == 3:
                n = ctypes.c_size_t(limit)
                rc = _lib('liblzo2.so.2').lzo1x_decompress_safe(data, ctypes.c_size_t(len(data)), buf, ctypes.byref(n), None)
                if rc != 0:
                    raise SqfsError(f'lzo error {rc}')
                n = n.value
            elif comp == 5:
                n = _lib('liblz4.so.1').LZ4_decompress_safe(data, buf, len(data), limit)
                if n < 0:
                    raise SqfsError(f'lz4 error {n}')
            else:
                z = _lib('libzstd.so.1')
                z.ZSTD_decompress.restype = ctypes.c_size_t
                n = z.ZSTD_decompress(buf, ctypes.c_size_t(limit), data, ctypes.c_size_t(len(data)))
                if z.ZSTD_isError(ctypes.c_size_t(n)):
                    raise SqfsError(f'zstd error {n - 2 ** 64}')
            out = buf.raw[:n]
        else:
            raise SqfsError(f'unknown compressor id {comp}')
    except (zlib.error, lzma.LZMAError, EOFError) as e:
        raise SqfsError(f'{COMPRESSORS[comp]}: {e}') from None
    if len(out) > limit:
        raise SqfsError(f'more than {limit} bytes')
    return out


# ---------------------------------------------------------------- records and streams

class Rec:
    """One on-disk structure: its fields are attributes; `layout` maps a field to (offset, size) inside the structure.

    `nbytes` is its whole length on disk. `soff` is its stream offset (None outside metadata), `pos` the image position of its
    first byte (SqfsError when it lies in a compressed block, where no byte of the image is that field).
    """

    def __init__(self, img, stream, off, what='structure'):
        self.img, self.stream, self.what, self.layout, self.nbytes = img, stream, what, {}, 0
        self.soff = off if stream else None
        self._off = off

    def _read(self, n):
        return self.stream.read(self._off + self.nbytes, n) if self.stream else self.img.raw(self._off + self.nbytes, n)

    def _get(self, fmt, *names):
        """Read consecutive little-endian fields."""
        size = struct.calcsize('<' + fmt)
        vals = struct.unpack('<' + fmt, self._read(size))
        at = self.nbytes
        for f, name, v in zip(fmt, names, vals):
            setattr(self, name, v)
            self.layout[name] = (at, struct.calcsize('<' + f))
            at += struct.calcsize('<' + f)
        self.nbytes = at
        return self

    def _bytes(self, name, n):
        setattr(self, name, self._read(n))
        self.layout[name] = (self.nbytes, n)
        self.nbytes += n
        return self

    def byte_pos(self, rel):
        """Image position of the byte `rel` bytes after the start of the structure."""
        return self.stream.pos(self._off + rel) if self.stream else self._off + rel

    @property
    def pos(self):
        return self.byte_pos(0)

    def raw(self, rel=0, n=None):
        """Decoded bytes of the structure (from the stream, or from the image)."""
        n = self.nbytes - rel if n is None else n
        return self.stream.read(self._off + rel, n) if self.stream else self.img.raw(self._off + rel, n)

    @property
    def values(self):
        return {k: getattr(self, k) for k in self.layout}

    def __repr__(self):
        return f'<{self.what} @{self._off} {self.values}>'


class MetaBlock:
    """pos: image position of the 2-byte header; hdr: the header word; stored: payload bytes on disk; compressed: bit 15 clear;
    start: position relative to the table start (what references hold); soff: stream offset of its first byte; data: payload."""

    def __init__(self, img, pos, base, soff):
        self.pos, self.start, self.soff = pos, pos - base, soff
        self.hdr = struct.unpack('<H', img.raw(pos, 2))[0]
        self.compressed = not self.hdr & 0x8000
        self.stored = self.hdr & 0x7FFF or 0x8000
        self.end = pos + 2 + self.stored
        self.error = None
        try:
            data = img.raw(pos + 2, self.stored)
            if self.compressed:
                data = decompress(img.sb.compression, data, META)
            elif self.stored > META:
                raise SqfsError(f'stored size {self.stored} is above {META}')
            self.data = data
        except SqfsError as e:
            self.error, self.data = str(e), bytes(META)

    def __repr__(self):
        return (f'<metadata block pos={self.pos} start={self.start} soff={self.soff} hdr={self.hdr:#06x} stored={self.stored} '
                f'compressed={self.compressed} payload={len(self.data)}{" ERROR " + self.error if self.error else ""}>')


class Stream:
    """The contents of consecutive (or listed) metadata blocks. A damaged block counts as 8192 zero bytes; see img.errors."""

    def __init__(self, img, name, base):
        self.img, self.name, self.base, self.blocks, self.length = img, name, base, [], 0

    def add(self, pos):
        b = MetaBlock(self.img, pos, self.base, self.length)
        if b.error:
            self.img.error(f'{self.name} block at {pos}', b.error)
        self.blocks.append(b)
        self.length += len(b.data)
        return b

    def fill(self, pos, end):
        """Add blocks from `pos` until `end`."""
        try:
            while pos < end:
                pos = self.add(pos).end
            if pos != end:
                self.img.error(self.name, f'its last block ends at {pos}, not at {end}')
        except SqfsError as e:
            self.img.error(f'{self.name} at {pos}', str(e))
        return self

    def _block(self, off):
        lo, hi = 0, len(self.blocks)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.blocks[mid].soff + len(self.blocks[mid].data) <= off:
                lo = mid + 1
            else:
                hi = mid
        if lo == len(self.blocks) or off < 0:
            raise SqfsError(f'{self.name}: stream offset {off} is outside its {self.length} bytes')
        return self.blocks[lo]

    def read(self, off, n):
        out = b''
        while n > 0:
            b = self._block(off)
            part = b.data[off - b.soff:off - b.soff + n]
            out, off, n = out + part, off + len(part), n - len(part)
        return out

    def pos(self, off):
        """Image position of the byte at stream offset `off`; only for a block stored uncompressed."""
        b = self._block(off)
        if b.compressed:
            raise SqfsError(f'{self.name}: stream offset {off} lies in a compressed block (at {b.pos})')
        return b.pos + 2 + off - b.soff

    def ref(self, off):
        """(block start, offset): how a reference spells the stream offset."""
        b = self._block(off)
        return b.start, off - b.soff

    def at(self, start, offset):
        """Stream offset of the reference (block start, offset)."""
        for b in self.blocks:
            if b.start == start:
                return b.soff + offset
        raise SqfsError(f'{self.name}: no metadata block starts at {start}')


class Table:
    """An indexed table: `start`, `words` (raw u64 block pointers), `word_pos`, `stream` (its blocks), `entries`."""

    def __init__(self, start):
        self.start, self.word_pos, self.words, self.stream, self.entries = start, start, [], None, []


class Dir:
    """A listing. `headers` (each with entries and lpos), `entries` (all), `length` (file_size - 3), `soff` (in dir_table)."""

    def __init__(self, inode, soff):
        self.inode, self.soff, self.length, self.headers, self.entries, self.error = inode, soff, inode.file_size - 3, [], [], None

    @property
    def names(self):
        return [e.name for e in self.entries]


# ---------------------------------------------------------------- the image

class Image:
    def __init__(self, path, offset=0):
        self.path, self.offset = str(path), offset
        self._fd = os.open(self.path, os.O_RDONLY)
        self.size = os.fstat(self._fd).st_size - offset
        self.errors = []
        self.comp_opts = self.inode_table = self.dir_table = self.fragments = self.ids = self.export = self.xattrs = None
        self.xattr_table = None
        self.inodes, self._cache = [], {}
        self.sb = self._superblock()          # SqfsError when there are no 96 bytes
        for part in (self._comp_opts, self._tables, self._inodes):
            try:
                part()
            except SqfsError as e:
                self.error(part.__name__.strip('_'), str(e))

    def __del__(self):
        try:
            os.close(self._fd)
        except (OSError, AttributeError):
            pass

    def error(self, part, message):
        self.errors.append(f'{part}: {message}')

    # -- raw access

    def raw(self, pos, n):
        if pos < 0 or n < 0 or pos + n > self.size:
            raise SqfsError(f'bytes {pos}+{n} are outside the image ({self.size} bytes)')
        return os.pread(self._fd, n, self.offset + pos)

    def at(self, pos, what='bytes'):
        """A Rec at a raw image position, for edits of index words, block headers and compressed bytes."""
        return Rec(self, None, pos, what)

    # -- superblock and options

    def _superblock(self):
        r = Rec(self, None, 0, 'superblock')
        r._get('IIIIIHHHHHHQQQQQQQQ', 'magic', 'inodes', 'mkfs_time', 'block_size', 'fragments', 'compression', 'block_log',
               'flags', 'no_ids', 's_major', 's_minor', 'root_inode', 'bytes_used', 'id_table_start', 'xattr_id_table_start',
               'inode_table_start', 'directory_table_start', 'fragment_table_start', 'lookup_table_start')
        if r.magic != 0x73717368:
            self.error('superblock', f'magic is {r.magic:#x}')
        if (r.s_major, r.s_minor) != (4, 0):
            self.error('superblock', f'version is {r.s_major}.{r.s_minor}')
        return r

    def flag(self, name):
        """True when the superblock flag is set; names in FLAGS."""
        return bool(self.sb.flags & FLAGS[name])

    def _comp_opts(self):
        if not self.flag('COMP_OPT'):
            return
        s = Stream(self, 'compressor options', 96)
        b = s.add(96)
        names = {1: ('IHH', 'compression_level', 'window_size', 'strategy'), 3: ('II', 'algorithm', 'compression_level'),
                 4: ('II', 'dictionary_size', 'flags'), 5: ('II', 'version', 'flags'), 6: ('I', 'compression_level')}
        self.comp_opts = Rec(self, s, 0, 'compressor options')
        self.comp_opts.block = b
        if self.sb.compression in names:
            self.comp_opts._get(*names[self.sb.compression])
        if len(b.data) != self.comp_opts.nbytes:
            self.error('compressor options', f'block holds {len(b.data)} bytes, the fields take {self.comp_opts.nbytes}')

    @property
    def data_start(self):
        """Where data blocks start: after the superblock and the compressor options block."""
        return self.comp_opts.block.end if self.comp_opts else 96

    # -- tables

    def _table(self, name, start, count, entry_size, base=0, word_pos=None):
        """The indexed table at `start` with `count` entries. Its blocks' `start` is relative to `base` (0: image position)."""
        t = Table(start)
        t.word_pos = start if word_pos is None else word_pos
        t.stream = Stream(self, name, base)
        nwords = (count * entry_size + META - 1) // META
        try:
            t.words = list(struct.unpack(f'<{nwords}Q', self.raw(t.word_pos, nwords * 8)))
            for w in t.words:
                t.stream.add(w)
        except SqfsError as e:
            self.error(name, str(e))
        return t

    def word(self, table, i):
        """Index word i of a table, as a Rec (for edits)."""
        r = Rec(self, None, table.word_pos + 8 * i, 'index word')
        return r._get('Q', 'word')

    def _fill(self, table, name, count, fmt, *fields):
        for i in range(count):
            r = Rec(self, table.stream, i * struct.calcsize('<' + fmt), f'{name} {i}')
            try:
                table.entries.append(r._get(fmt, *fields))
            except SqfsError as e:
                self.error(name, str(e))
                break

    def _tables(self):
        sb = self.sb
        if sb.fragments and sb.fragments != NONE32 and sb.fragment_table_start != NONE64:
            self.fragments = self._table('fragment table', sb.fragment_table_start, sb.fragments, 16)
            self._fill(self.fragments, 'fragment entry', sb.fragments, 'QII', 'start_block', 'size', 'unused')
        self.ids = self._table('id table', sb.id_table_start, sb.no_ids, 4)
        self._fill(self.ids, 'id entry', sb.no_ids, 'I', 'id')
        if sb.lookup_table_start != NONE64:
            self.export = self._table('export table', sb.lookup_table_start, sb.inodes, 8)
            self._fill(self.export, 'export entry', sb.inodes, 'Q', 'ref')
        if sb.xattr_id_table_start != NONE64:
            try:
                h = Rec(self, None, sb.xattr_id_table_start, 'xattr id table header')
                h._get('QII', 'xattr_table_start', 'xattr_ids', 'unused')
                self.xattrs = self._table('xattr id table', h._off, h.xattr_ids, 16, word_pos=h._off + 16)
                self.xattrs.header = h
                self._fill(self.xattrs, 'xattr id entry', h.xattr_ids, 'QII', 'xattr', 'count', 'size')
                end = self.xattrs.words[0] if self.xattrs.words else h._off
                self.xattr_table = Stream(self, 'xattr table', h.xattr_table_start).fill(h.xattr_table_start, end)
            except SqfsError as e:
                self.error('xattr id table', str(e))
        # The directory table ends where the next thing on disk starts.
        later = [sb.bytes_used]
        for t, start in ((self.fragments, sb.fragment_table_start), (self.ids, sb.id_table_start),
                         (self.export, sb.lookup_table_start)):
            later += [start] + (t.words[:1] if t else [])
        if self.xattrs:
            later += [self.xattrs.header.xattr_table_start, sb.xattr_id_table_start]
        self.dir_end = min([p for p in later if sb.directory_table_start <= p <= self.size], default=self.size)
        self.inode_table = Stream(self, 'inode table', sb.inode_table_start).fill(sb.inode_table_start, sb.directory_table_start)
        self.dir_table = Stream(self, 'directory table', sb.directory_table_start).fill(sb.directory_table_start, self.dir_end)

    # -- inodes

    def _inode(self, soff):
        if soff in self._cache:
            return self._cache[soff]
        r = Rec(self, self.inode_table, soff, 'inode')
        r._get('HHHHII', 'inode_type', 'mode', 'uid', 'guid', 'mtime', 'inode_number')
        r.type = TYPES.get(r.inode_type)
        r.block_list, r.index = [], []
        t = r.inode_type
        if t == 1:
            r._get('IIHHI', 'start_block', 'nlink', 'file_size', 'offset', 'parent_inode')
        elif t == 8:
            r._get('IIIIHHI', 'nlink', 'file_size', 'start_block', 'parent_inode', 'i_count', 'offset', 'xattr')
            for i in range(r.i_count):
                x = Rec(self, self.inode_table, soff + r.nbytes, f'index entry {i}')
                x._get('III', 'index', 'start_block', 'size')
                length = (x.size + 1) & NONE32          # a u32 in the kernel: 0xFFFFFFFF is an empty name, not an error
                if length > 256:
                    r.index_error = f'index entry {i} has size field {x.size}'
                    self.error(f'inode {r.inode_number}', r.index_error)
                    break
                x._bytes('name', length)
                r.index.append(x)
                r.nbytes += x.nbytes
        elif t in (2, 9):
            if t == 2:
                r._get('IIII', 'start_block', 'fragment', 'offset', 'file_size')
            else:
                r._get('QQQIIII', 'start_block', 'file_size', 'sparse', 'nlink', 'fragment', 'offset', 'xattr')
            bs = self.sb.block_size
            if not bs:
                raise SqfsError('block_size is 0')
            n = r.file_size // bs if r.fragment != NONE32 else (r.file_size + bs - 1) // bs
            r.list_off = r.nbytes
            r.block_list = list(struct.unpack(f'<{n}I', r._read(n * 4))) if n * 4 <= self.inode_table.length else None
            if r.block_list is None:
                raise SqfsError(f'inode {r.inode_number}: {n} block list words do not fit the inode table')
            for i in range(min(n, 4096)):
                r.layout[f'block_list[{i}]'] = (r.nbytes + 4 * i, 4)
                setattr(r, f'block_list[{i}]', r.block_list[i])
            r.nbytes += n * 4
        elif t in (3, 10):
            r._get('II', 'nlink', 'symlink_size')
            r._bytes('symlink', r.symlink_size)
            if t == 10:
                r._get('I', 'xattr')
        elif t in (4, 5, 11, 12):
            r._get('II', 'nlink', 'rdev')
            if t > 7:
                r._get('I', 'xattr')
        elif t in (6, 7, 13, 14):
            r._get('I', 'nlink')
            if t > 7:
                r._get('I', 'xattr')
        else:
            raise SqfsError(f'inode at stream offset {soff}: unknown type {t}')
        self._cache[soff] = r
        r.ref = self.inode_table.ref(soff)     # (block start, offset)
        return r

    def _inodes(self):
        off = 0
        while off < self.inode_table.length:
            try:
                r = self._inode(off)
            except SqfsError as e:
                self.error(f'inode table at stream offset {off}', str(e))
                break
            self.inodes.append(r)
            off += r.nbytes
        if len(self.inodes) != self.sb.inodes:
            self.error('inode table', f'the walk finds {len(self.inodes)} inodes, the superblock says {self.sb.inodes}')

    def inode_ref(self, ref):
        """The inode of a 64-bit reference (block start << 16 | offset)."""
        return self._inode(self.inode_table.at(ref >> 16, ref & 0xFFFF))

    @property
    def root(self):
        return self.inode_ref(self.sb.root_inode)

    # -- directories

    def dir(self, inode):
        """The listing of a directory inode. A listing that breaks off keeps what was read and says so in `error`."""
        if inode.inode_type not in (1, 8):
            raise SqfsError(f'inode {inode.inode_number} is a {inode.type}, not a directory')
        if inode.file_size <= 3:
            return Dir(inode, None)
        d = Dir(inode, self.dir_table.at(inode.start_block, inode.offset))
        p = 0
        try:
            while p < d.length:
                h = Rec(self, self.dir_table, d.soff + p, f'directory header {len(d.headers)}')
                h._get('III', 'count', 'start_block', 'inode_number')
                h.lpos, h.entries = p, []
                if h.count == 0xFFFFFFFF:                       # the driver's count + 1 wraps to 0: a run of no entries (linux:dir.c)
                    p += 12
                    d.headers.append(h)
                    continue
                if h.count > 255:
                    raise SqfsError(f'directory header at listing byte {p} has count field {h.count}')
                p += 12
                d.headers.append(h)
                for _ in range(h.count + 1):
                    e = Rec(self, self.dir_table, d.soff + p, f'directory entry {len(d.entries)}')
                    e._get('HhHH', 'offset', 'inode_number', 'type', 'size')._bytes('name', e.size + 1)
                    e.lpos, e.header = p, h
                    e.number = h.inode_number + e.inode_number       # the inode number it stands for
                    h.entries.append(e)
                    d.entries.append(e)
                    p += e.nbytes
            if p != d.length:
                raise SqfsError(f'the listing ends at {p}, file_size - 3 is {d.length}')
        except SqfsError as e:
            d.error = str(e)
        return d

    def entry_inode(self, entry):
        """The inode a directory entry points at."""
        return self._inode(self.inode_table.at(entry.header.start_block, entry.offset))

    def entry(self, path):
        """The directory entry of a path (bytes or str); the first one of that name in listing order."""
        parts = [x for x in os.fsencode(path).split(b'/') if x]
        if not parts:
            raise NotFound('/ has no directory entry')
        node = self.root
        for i, part in enumerate(parts):
            d = self.dir(node)
            e = next((e for e in d.entries if e.name == part), None)
            if e is None:
                raise NotFound(f'{path!r}: no {part[:40]!r}' + (f' ({d.error})' if d.error else ''))
            if i < len(parts) - 1:
                node = self.entry_inode(e)
        return e

    def lookup(self, path):
        """The inode of a path."""
        return self.entry_inode(self.entry(path)) if os.fsencode(path).strip(b'/') else self.root

    def find(self, path):
        """The inode of a path, or None."""
        try:
            return self.lookup(path)
        except NotFound:
            return None

    def walk(self):
        """(path bytes, inode) of every name, the root first as b'/'."""
        seen = set()

        def go(path, inode):
            yield path or b'/', inode
            if inode.inode_type in (1, 8) and inode.soff not in seen:
                seen.add(inode.soff)
                for e in self.dir(inode).entries:
                    yield from go(path + b'/' + e.name, self.entry_inode(e))
        yield from go(b'', self.root)

    # -- file data

    def blocks(self, inode):
        """The data blocks: Recs with pos, word (raw list word), stored, compressed, hole, length (decoded bytes)."""
        out, pos, left = [], inode.start_block, inode.file_size
        for w in inode.block_list:
            b = Rec(self, None, pos, 'data block')
            b.word, b.stored, b.compressed, b.hole = w, w & 0xFFFFFF, not w & 0x1000000, w == 0
            b.nbytes, b.length = b.stored, min(left, self.sb.block_size)
            left -= b.length
            pos += b.stored
            out.append(b)
        return out

    def block_data(self, b):
        """Decoded bytes of a block of blocks()."""
        if b.hole:
            return bytes(b.length)
        data = self.raw(b.pos, b.stored)
        return decompress(self.sb.compression, data, self.sb.block_size) if b.compressed else data

    def fragment_data(self, n):
        """Decoded bytes of fragment block n."""
        if not self.fragments or n >= len(self.fragments.entries):
            raise SqfsError(f'no fragment {n}')
        f = self.fragments.entries[n]
        data = self.raw(f.start_block, f.size & 0xFFFFFF)
        return data if f.size & 0x1000000 else decompress(self.sb.compression, data, self.sb.block_size)

    def content(self, inode):
        """The whole file. Not for huge sparse files."""
        out = b''.join(self.block_data(b) for b in self.blocks(inode))
        if inode.fragment != NONE32:
            tail = inode.file_size % self.sb.block_size
            out += self.fragment_data(inode.fragment)[inode.offset:inode.offset + tail]
        if len(out) != inode.file_size:
            raise SqfsError(f'inode {inode.inode_number}: {len(out)} bytes of data, file_size {inode.file_size}')
        return out

    # -- xattrs

    def xattr_list(self, inode_or_id):
        """The xattrs of an inode (or of an xattr id): entry Recs with type, size, name, full (with prefix), value, ool,
        and val, the Rec of the value header (vsize, then the inline value or the 8-byte reference)."""
        n = inode_or_id if isinstance(inode_or_id, int) else getattr(inode_or_id, 'xattr', NONE32)
        if n == NONE32:
            return []
        if not self.xattrs or n >= len(self.xattrs.entries):
            raise SqfsError(f'no xattr id {n}')
        x = self.xattrs.entries[n]
        off, out = self.xattr_table.at(x.xattr >> 16, x.xattr & 0xFFFF), []
        for i in range(x.count):
            e = Rec(self, self.xattr_table, off, f'xattr entry {i}')
            e._get('HH', 'type', 'size')._bytes('name', e.size)
            e.full, e.ool = XATTR_PREFIX.get(e.type & 0xFF, b'?.') + e.name, bool(e.type & 0x100)
            v = e.val = Rec(self, self.xattr_table, off + e.nbytes, f'xattr value {i}')
            v._get('I', 'vsize')
            if e.ool:
                v._get('Q', 'ref')
                o = e.ool_val = Rec(self, self.xattr_table, self.xattr_table.at(v.ref >> 16, v.ref & 0xFFFF), 'xattr value')
                o._get('I', 'vsize')._bytes('value', o.vsize)
                e.value = o.value
            else:
                v._bytes('value', v.vsize)
                e.value = v.value
            off += e.nbytes + v.nbytes
            out.append(e)
        return out

    # -- the kernel's use of the directory index (linux v7.3 fs/squashfs/namei.c, dir.c)

    def _index_loop(self, inode, stop):
        """Where the index sends the reader: (listing byte, start_block). `stop(entry)` is the caller's early exit."""
        data = b''.join(b.data for s in (self.inode_table, self.dir_table) for b in s.blocks)   # reads run on past the table
        p, length, start = inode.soff + 40, 0, inode.start_block
        for _ in range(getattr(inode, 'i_count', 0)):
            if p + 12 > len(data):
                break
            index, block, size = struct.unpack_from('<III', data, p)
            size = (size + 1) & NONE32
            if size > 256 or stop(index, data[p + 12:p + 12 + size]):
                break
            length, start, p = index, block, p + 12 + size
        return length, start

    def kernel_resume(self, inode, f_pos):
        """readdir from f_pos: (listing byte the scan starts at, start_block)."""
        if f_pos <= 3:
            return 0, inode.start_block
        return self._index_loop(inode, lambda index, name: index > f_pos - 3)

    def kernel_lookup(self, inode, name):
        """squashfs_lookup modelled: (listing byte the scan starts at, start_block, 'found' | 'absent' | 'EIO', entry number)."""
        name = os.fsencode(name)
        length, start = self._index_loop(inode, lambda index, n: n.split(b'\0')[0] > name)
        first = (length, start)
        try:
            off = self.dir_table.at(start, (length + inode.offset) % META)
            length += 3
            while length < inode.file_size:
                count, _, ino = struct.unpack('<III', self.dir_table.read(off, 12))
                off, length = off + 12, length + 12
                if count + 1 > 256:
                    return *first, 'EIO', None
                for _ in range(count + 1):
                    _, delta, _, size = struct.unpack('<HhHH', self.dir_table.read(off, 8))
                    if size + 1 > 256:
                        return *first, 'EIO', None
                    n = self.dir_table.read(off + 8, size + 1)
                    off, length = off + 9 + size, length + 9 + size
                    if name[0] < n[0]:
                        return *first, 'absent', None
                    if n == name:
                        return *first, 'found', ino + delta
        except SqfsError:
            return *first, 'EIO', None
        return *first, 'absent', None


if __name__ == '__main__':
    import sys
    i = Image(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
    print(i.sb)
    for t in ('inode_table', 'dir_table'):
        for b in getattr(i, t).blocks if getattr(i, t) else []:
            print(t, b)
    for r in i.inodes:
        print(r.type, r)
    for e in i.errors:
        print('ERROR', e)
