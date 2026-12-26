"""Where a structure of a UDF image lies, and edits of it: the positions behind breakcheck.py (udfraw.py gives only bytes).

Spot = (runs, owners): runs is the structure's bytes as [(image offset, length), ...]; owners are the tagged descriptors whose
checksum covers them, innermost first, each as runs. A checksum is recomputed from the inside out.

Locators of udfraw.Image.get that name stored bytes work here with the same meaning (avdp, vds, rvds, pvd, pd, lvd, pmap, seq, rseq,
lvid, lvidiu, fsd, st, vatfe, vat, fe, data, fid, ad), and further:
  LOCATOR+N        the same place, N bytes further on (a structure inside another: 'lvid+40')
  block:N          block N of the image           lb:REF:N    logical block N of partition map REF
  bytes:OFF:LEN    bytes of the image             vrs:K       volume structure descriptor K (from byte 32768)
  vds:T:I rvds:T:I the I-th descriptor with tag T (from 0); rpvd, rpd, rlvd, rpmap:N the reserve sequence's
  lvidfree         free space table and size table of the LVID (the LVID's bytes from 80)
  sbd sbd:REF      the whole space bitmap extent (descriptor and bits) that the partition header of map REF names
  use use:REF      the unallocated space entry; fsbd, fuse: the same of the freed space extents
  meta:main meta:mirror meta:bitmap    the metadata partition's file entries; metadata:main ... the data of these files
  ea:PATH          the extended attribute space of a file entry; eahd:PATH the header descriptor in it (its own tag)
  ads:PATH         the allocation descriptor area of a file entry
  aed:N:PATH       the N-th allocation extent descriptor (block) of a file, from 0
  next:PATH        the block behind the file entry (strategy 4096: the indirect entry)
  fid:DIR/         the parent entry (empty name); fidn:N:DIR the N-th entry of a directory, from 0
A PATH may start with $sys (the system stream directory) and hold $s (the stream directory of the file so far):
  fe:$sys  fe:$sys/*UDF Non-Allocatable Space  fe:/f/$s/name  fe:$vat  fe:$main
"""
import re

from udfraw import Image, NotFound, le


def crc16(b):
    c = 0
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ (0x1021 if c & 0x8000 else 0)) & 0xFFFF
    return c


def cut(runs, off, size=None):
    """The part of runs from byte off, size bytes long (None: to the end)."""
    out, total = [], sum(n for _, n in runs)
    size = total - off if size is None else size
    if off < 0 or size < 0 or off + size > total:
        raise NotFound('bytes %d+%d are outside the structure (%d bytes)' % (off, size, total))
    for o, n in runs:
        if off < n and size:
            take = min(n - off, size)
            if out and sum(out[-1]) == o + off:
                out[-1] = (out[-1][0], out[-1][1] + take)
            else:
                out.append((o + off, take))
            size -= take
            off = 0
        else:
            off -= min(off, n)
    return out


class Where(Image):
    def __init__(self, path, session=0):
        super().__init__(path, session)
        self.d = bytearray(self.d)

    # --- bytes
    def raw(self, runs):
        return b''.join(bytes(self.d[o:o + n]) for o, n in runs)

    def get(self, loc):
        if loc.startswith('nfids:') or loc.startswith('nads:') or loc.startswith('fidpos:'):
            return super().get(loc)
        return self.raw(self.spot(loc)[0])

    def num(self, loc, off, size=4):
        return le(self.get(loc), off, size)

    def at(self, loc):
        """Image offset of the structure's first byte."""
        return self.spot(loc)[0][0][0]

    def lbn(self, loc, ref=0):
        """Block number of the structure, counted from the start of the partition of map ref."""
        return self.at(loc) // self.bs - self.pstart(ref)

    # --- partitions
    def descriptors(self, reserve=False):
        a, o, out, hops = self.block(self.anchor), 24 if reserve else 16, [], 0
        length, loc, n = le(a, o, 4), le(a, o + 4, 4), 0
        while n < length // self.bs:
            b = self.block(loc + n)
            if not self.tag_ok(b):
                break
            out.append((loc + n, le(b, 0, 2)))
            if le(b, 0, 2) == 8:
                break
            if le(b, 0, 2) == 3 and hops < 16:
                length, loc, n, hops = le(b, 20, 4), le(b, 24, 4), 0, hops + 1
                continue
            n += 1
        return out

    def pdblock(self, ref):
        m = self.pmap(ref)
        num = le(m, 4 if m[0] == 1 else 38, 2)
        for n, ident in self.descriptors():
            if ident == 5 and le(self.block(n), 22, 2) == num:
                return n
        raise NotFound('no partition descriptor with number %d' % num)

    def pstart(self, ref):
        return le(self.block(self.pdblock(ref)), 188, 4)

    def physref(self, ref):
        """The type 1 or sparable map a metadata or virtual map lies on."""
        num = le(self.pmap(ref), 38, 2)
        for i, m in enumerate(self.pmaps()):
            if m[0] == 1 and le(m, 4, 2) == num or m[0] == 2 and m[5:27] == b'*UDF Sparable Partition'[:22] and le(m, 38, 2) == num:
                return i
        raise NotFound('no map under map %d' % ref)

    def metaref(self):
        for i, m in enumerate(self.pmaps()):
            if m[0] == 2 and m[5:28] == b'*UDF Metadata Partition':
                return i
        raise NotFound('no metadata partition map')

    def metafe(self, which):
        i = self.metaref()
        loc = le(self.pmap(i), {'main': 40, 'mirror': 44, 'bitmap': 48}[which], 4)
        return self.lb(self.physref(i), loc), self.physref(i)

    def phys(self, ref, lbn):
        if self.pmap(ref)[5:28] != b'*UDF Metadata Partition' or self.pmap(ref)[0] == 1:
            return super().phys(ref, lbn)
        runs, base = self.metafe('main')
        if not self.tag_ok(self.raw(runs)) or le(self.raw(runs), 0, 2) not in (261, 266):
            runs, base = self.metafe('mirror')
        for o, n in self.extents(runs, base):
            blocks = -(-n // self.bs)
            if lbn < blocks:
                if o is None:
                    break
                return o // self.bs + lbn
            lbn -= blocks
        raise NotFound('metadata block %d is not in the metadata file' % lbn)

    def lb(self, ref, lbn, count=1):
        return cut([(self.phys(ref, lbn + i) * self.bs, self.bs) for i in range(count)], 0)

    # --- files
    def adlist(self, runs, ref):
        """[(runs of the descriptor, owner, type, length, ref, block)] and the owners of allocation extent descriptors met."""
        fe = self.raw(runs)
        kind = le(fe, 34, 2) & 7
        if kind not in (0, 1, 2):
            return [], []
        size = {0: 8, 1: 16, 2: 20}[kind]
        base, lea, lad = self.lens(fe)
        area, owner, out, aeds, o = cut(runs, base + lea, lad), runs, [], [], 0
        while o + size <= sum(n for _, n in area):
            here = cut(area, o, size)
            raw = self.raw(here)
            o += size
            word = le(raw, 0, 4)
            if word == 0:
                break
            part, block = (ref, le(raw, 4, 4)) if kind == 0 else (le(raw, 8, 2), le(raw, 4, 4)) if kind == 1 else (le(raw, 16, 2), le(raw, 12, 4))
            out.append((here, owner, word >> 30, word & 0x3FFFFFFF, part, block))
            if word >> 30 == 3:
                owner = self.lb(part, block)
                aeds.append(owner)
                if len(aeds) > 1000 or not self.tag_ok(self.raw(owner), 258):
                    raise NotFound('bad allocation extent descriptor')
                area, o, ref = cut(owner, 24, le(self.raw(owner), 20, 4)), 0, part
        return out, aeds

    def extents(self, runs, ref):
        """[(image offset or None, length)] of a file whose data is not in its ICB."""
        out = []
        for _, _, kind, length, part, block in self.adlist(runs, ref)[0]:
            if kind == 3 or not length:
                continue
            if kind:
                out.append((None, length))
            else:
                out += cut(self.lb(part, block, -(-length // self.bs)), 0, length)
        return out

    def dataspot(self, runs, ref):
        """(runs, owners) of a file's data up to its information length; a hole cannot be edited."""
        fe = self.raw(runs)
        size = le(fe, 56, 8)
        if le(fe, 34, 2) & 7 == 3:
            base, lea, lad = self.lens(fe)
            return cut(runs, base + lea, min(size, lad)), [runs]
        out = []
        for o, n in self.extents(runs, ref):
            if o is None:
                raise NotFound('the file has a hole')
            out.append((o, n))
        return cut(out, 0, min(size, sum(n for _, n in out))), []

    def icb(self, raw):
        """(runs, ref) of the file entry a long_ad names."""
        ref, lbn = le(raw, 8, 2), le(raw, 4, 4)
        self.entry(ref, lbn)
        return self.lb(ref, lbn), ref

    def file(self, path):
        parts = [p for p in path.split('/') if p]
        head = parts[0] if parts else ''
        if head == '$sys':
            fe, ref = self.icb(self.get('fsd')[464:480])
            parts = parts[1:]
        elif head == '$vat':
            m = [i for i, m in enumerate(self.pmaps()) if m[5:27] == b'*UDF Virtual Partition']
            return self.spot('vatfe')[0], self.physref(m[0])
        elif head in ('$main', '$mirror', '$bitmap'):
            return self.metafe(head[1:])
        else:
            fe, ref = self.icb(self.get('fsd')[400:416])
        for p in parts:
            if p == '$s':
                raw = self.raw(fe)
                if le(raw, 0, 2) != 266 or not le(raw, 152, 4):
                    raise NotFound('no stream directory at ' + path)
                fe, ref = self.icb(raw[152:168])
            else:
                fe, ref = self.icb(self.raw(self.fidspot(fe, ref, p)[0])[20:36])
        return fe, ref

    def fidlist(self, fe, ref):
        data, owners = self.dataspot(fe, ref)
        d, o, out = self.raw(data), 0, []
        while o + 38 <= len(d):
            if not self.tag_ok(d[o:o + 16], 257):
                raise NotFound('no FID tag at directory offset %d' % o)
            lfi, liu = d[o + 19], le(d, o + 36, 2)
            size = (38 + lfi + liu + 3) & ~3
            n = d[o + 38 + liu:o + 38 + liu + lfi]
            name = '' if not n else n[1:].decode('latin-1' if n[0] == 8 else 'utf-16-be', 'replace')
            runs = cut(data, o, size)
            out.append((name, d[o + 18], runs, [runs] + owners))
            o += size
        return out

    def fidspot(self, fe, ref, name):
        hits = [f for f in self.fidlist(fe, ref) if f[0] == name]
        if not hits:
            raise NotFound('no FID named %r' % name)
        hit = ([h for h in hits if not h[1] & 4] or hits)[0]
        return hit[2], hit[3]

    # --- locators
    def spot(self, loc):
        m = re.fullmatch(r'(.*?)\+(\d+)', loc)
        if m:
            runs, owners = self.spot(m[1])
            return cut(runs, int(m[2])), owners
        k, _, a = loc.partition(':')
        if k.startswith('r') and k[1:] in ('pvd', 'pd', 'lvd', 'pmap'):
            reserve, k = True, k[1:]
        else:
            reserve = k in ('rvds', 'rseq')
        whole = lambda n: ([(n * self.bs, self.bs)], [[(n * self.bs, self.bs)]])      # noqa: E731
        if k == 'avdp':
            n = {'N-256': self.nblocks - 257, 'N': self.nblocks - 1}.get(a or '256')
            self.avdp(a or '256')
            return whole(self.session + int(a or 256) if n is None else n)
        if k == 'block':
            self.block(int(a))
            return whole(int(a))
        if k == 'bytes':
            off, n = a.split(':')
            return cut([(0, len(self.d))], int(off), int(n)), []
        if k == 'vrs':
            return cut([(0, len(self.d))], 32768 + self.session * self.bs + int(a) * max(2048, self.bs), 2048), []
        if k in ('vds', 'rvds', 'pvd', 'pd', 'lvd'):
            t, _, i = a.partition(':') if k in ('vds', 'rvds') else ({'pvd': '1', 'pd': '5', 'lvd': '6'}[k], '', a)
            hits = [n for n, ident in self.descriptors(reserve) if ident == int(t)]
            if int(i or 0) >= len(hits):
                raise NotFound('no descriptor %s with tag %s in the %s sequence' % (i or 0, t, 'reserve' if reserve else 'main'))
            return whole(hits[int(i or 0)])
        if k in ('seq', 'rseq'):
            anchor, o = self.block(self.anchor), 24 if reserve else 16
            if not 0 <= int(a) < le(anchor, o, 4) // self.bs:
                raise NotFound('block %s is outside the sequence extent' % a)
            return whole(le(anchor, o + 4, 4) + int(a))
        if k == 'pmap':
            runs, owners = self.spot('rlvd' if reserve else 'lvd')
            raw, o = self.raw(runs), 440
            for _ in range(int(a)):
                o += raw[o + 1]
            if int(a) >= le(raw, 268, 4):
                raise NotFound('no partition map ' + a)
            return cut(runs, o, raw[o + 1]), owners
        if k in ('lvid', 'lvidiu', 'lvidfree'):
            lvd, last = self.get('lvd'), None
            for n in range(le(lvd, 432, 4) // self.bs):
                if not self.tag_ok(self.block(le(lvd, 436, 4) + n), 9):
                    break
                last = le(lvd, 436, 4) + n
            if last is None:
                raise NotFound('no logical volume integrity descriptor')
            runs, owners = whole(last)
            raw = self.raw(runs)
            table = 8 * le(raw, 72, 4)
            return (runs if k == 'lvid' else cut(runs, 80, table) if k == 'lvidfree' else cut(runs, 80 + table, le(raw, 76, 4))), owners
        if k == 'fsd':
            lvd = self.get('lvd')
            runs = self.lb(le(lvd, 256, 2), le(lvd, 252, 4))
            if not self.tag_ok(self.raw(runs), 256):
                raise NotFound('no file set descriptor')
            return runs, [runs]
        if k == 'st':
            for m in self.pmaps():
                if m[0] == 2 and m[5:28].startswith(b'*UDF Sparable Partition') and int(a) < m[42]:
                    n = -(-le(m, 44, 4) // self.bs)
                    runs = [(le(m, 48 + 4 * int(a), 4) * self.bs, n * self.bs)]
                    return runs, [runs]
            raise NotFound('no sparing table ' + a)
        if k in ('sbd', 'use', 'fsbd', 'fuse'):
            ref = int(a or 0)
            pd, o = self.block(self.pdblock(ref)), {'use': 56, 'sbd': 64, 'fuse': 80, 'fsbd': 88}[k]
            length = le(pd, o, 4) & 0x3FFFFFFF
            if not length:
                raise NotFound('the partition header has no such extent')
            runs = self.lb(ref, le(pd, o + 4, 4), -(-length // self.bs))
            return runs, [runs]
        if k == 'vatfe':
            for n in range(self.nblocks - 1, self.anchor, -1):
                b = self.block(n)
                if le(b, 0, 2) in (261, 266) and self.tag_ok(b) and (
                        b[27] == 248 or b[27] == 0 and self.vatdata(b)[-36:][1:23] == b'*UDF Virtual Alloc Tbl'):
                    return whole(n)
            raise NotFound('no VAT file entry')
        if k == 'vat':
            return self.dataspot(*self.file('$vat'))
        if k == 'meta':
            runs = self.metafe(a)[0]
            return runs, [runs]
        if k == 'metadata':
            runs, ref = self.metafe(a)
            data, owners = self.dataspot(runs, ref)
            return data, [cut(data, 0, self.bs)] + owners if a == 'bitmap' else owners
        if k == 'lb':
            ref, n = a.split(':')
            runs = self.lb(int(ref), int(n))
            return runs, [runs]
        if k in ('fid', 'fidn'):
            if k == 'fid':
                head, _, name = a.rpartition('/')
                return self.fidspot(*self.file(head), name)
            i, _, path = a.partition(':')
            fids = self.fidlist(*self.file(path))
            if int(i) >= len(fids):
                raise NotFound('%s has %d entries' % (path, len(fids)))
            return fids[int(i)][2:]
        if k in ('fe', 'next', 'data', 'ea', 'eahd', 'ads'):
            runs, ref = self.file(a)
            if k == 'fe':
                return runs, [runs]
            if k == 'next':
                return whole(runs[0][0] // self.bs + 1)
            if k == 'data':
                return self.dataspot(runs, ref)
            base, lea, lad = self.lens(self.raw(runs))
            if k == 'ads':
                return cut(runs, base + lea, lad), [runs]
            if k == 'ea':
                return cut(runs, base, lea), [runs]
            head = cut(runs, base, 24)
            return head, [head, runs]
        if k == 'ad':
            path, _, i = a.rpartition(':')
            ads = self.adlist(*self.file(path))[0]
            if int(i) >= len(ads):
                raise NotFound('%s has %d allocation descriptors' % (path, len(ads)))
            return ads[int(i)][0], [ads[int(i)][1]]
        if k == 'aed':
            i, _, path = a.partition(':')
            aeds = self.adlist(*self.file(path))[1]
            if int(i) >= len(aeds):
                raise NotFound('%s has %d allocation extent descriptors' % (path, len(aeds)))
            return aeds[int(i)], [aeds[int(i)]]
        raise ValueError('unknown locator ' + loc)

    # --- changes
    def poke(self, runs, data):
        done = 0
        for o, n in runs:
            self.d[o:o + n] = data[done:done + n]
            done += n
        self.cache = {}

    def put(self, loc, off, data):
        self.poke(cut(self.spot(loc)[0], off, len(data)), data)

    def copy(self, source, target):
        """The bytes of one structure over the first bytes of another."""
        data = self.get(source)
        self.poke(cut(self.spot(target)[0], 0, len(data)), data)

    def tag_state(self, runs):
        """(checksum right, CRC right) of the tag at the start of runs."""
        b = self.raw(runs)
        n = le(b, 10, 2)
        return (sum(b[:16]) - b[4]) & 0xFF == b[4], 16 + n <= len(b) and crc16(b[16:16 + n]) == le(b, 8, 2)

    def seal(self, target, crc=True, checksum=True):
        """Recompute the tag's CRC (over the CRC length it states) and checksum. target: a locator (all its owners) or runs."""
        if isinstance(target, str):
            for runs in self.spot(target)[1]:
                self.seal(runs)
            return
        b = bytearray(self.raw(target))
        n = le(b, 10, 2)
        if crc and 16 + n <= len(b):        # else the CRC the descriptor states cannot be computed: left
            b[8:10] = crc16(b[16:16 + n]).to_bytes(2, 'little')
        if checksum:
            b[4] = (sum(b[:16]) - b[4]) & 0xFF
        self.poke(cut(target, 0, 16), bytes(b[:16]))

    def free(self, count, ref=0):
        """The first count blocks (numbers in partition ref) that its unallocated space bitmap marks free."""
        b = self.get('sbd:%d' % ref)
        out = [n for n in range(le(b, 16, 4)) if b[24 + n // 8] >> n % 8 & 1][:count]
        if len(out) < count:
            raise NotFound('fewer than %d free blocks' % count)
        return out
