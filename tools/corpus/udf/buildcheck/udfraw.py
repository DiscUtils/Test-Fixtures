"""Raw reader of a UDF image for buildcheck.py: finds structures from the bytes alone (no kernel driver, no udfinfo).

Needs Python 3. Self-check: buildcheck.py's SELFTEST recipe (a wrong value must be reported).
"""


class NotFound(Exception):
    """The structure the locator names is not in the image (the reader itself is fine)."""


def le(b, o, n):
    if o + n > len(b) or o < 0:
        raise NotFound('field %d+%d is outside the structure (%d bytes)' % (o, n, len(b)))
    return int.from_bytes(b[o:o + n], 'little')


class Image:
    def __init__(self, path, session=0):
        """session: first block of the session to read (ECMA-167 2/8.4.2.1 counts the anchor's blocks from there)."""
        with open(path, 'rb') as f:
            self.d = f.read()
        self.session = session
        self.sibling = None     # function: image name -> Image, set by buildcheck.py
        # block 256 of the session; when no block size has an anchor there, the other places of ECMA-167 3/8.4.2.1
        # (N-256, N) and block 512 (OSTA UDF 6.11.1.1, a bridge or not closed disc). The tag must give its own block.
        for places in ((lambda n: (session + 256,)), (lambda n: (session + 512, n - 1, n - 257))):
            for bs in (512, 1024, 2048, 4096):
                for n in places(len(self.d) // bs):
                    b = self.d[n * bs:(n + 1) * bs] if n >= 0 else b''
                    if self.tag_ok(b, 2) and le(b, 12, 4) == n:
                        self.bs, self.anchor, self.nblocks = bs, n, len(self.d) // bs
                        self.cache = {}
                        return
        raise NotFound('no anchor at block 256, 512, N-256 or N for any block size')

    @staticmethod
    def tag_ok(b, ident=None):
        if len(b) < 16 or (sum(b[:16]) - b[4]) & 0xFF != b[4] or le(b, 0, 2) == 0:
            return False
        return ident is None or le(b, 0, 2) == ident

    def block(self, n, count=1):
        b = self.d[n * self.bs:(n + count) * self.bs]
        if len(b) != count * self.bs:
            raise NotFound('block %d is past the end of the image' % n)
        return b

    # --- volume structures ---
    def avdp(self, where='256'):
        n = {'N-256': self.nblocks - 257, 'N': self.nblocks - 1}.get(where)
        n = self.session + int(where) if n is None else n
        b = self.block(n)
        if not self.tag_ok(b, 2):
            raise NotFound('no anchor at block %d' % n)
        return b

    def vds(self, ident, reserve=False):
        a = self.block(self.anchor)
        o = 24 if reserve else 16
        length, loc = le(a, o, 4), le(a, o + 4, 4)
        n = hops = 0
        while n < length // self.bs:
            b = self.block(loc + n)
            if not self.tag_ok(b) or le(b, 0, 2) == 8:
                break
            if le(b, 0, 2) == ident:
                return b
            if le(b, 0, 2) == 3 and hops < 16:        # volume descriptor pointer
                length, loc, n, hops = le(b, 20, 4), le(b, 24, 4), 0, hops + 1
                continue
            n += 1
        raise NotFound('no descriptor with tag %d in the %s sequence' % (ident, 'reserve' if reserve else 'main'))

    def pmaps(self):
        lvd = self.vds(6)
        o, out = 440, []
        for _ in range(le(lvd, 268, 4)):
            n = le(lvd, o + 1, 1)
            out.append(lvd[o:o + n])
            o += n
        return out

    def pmap(self, i):
        m = self.pmaps()
        if i >= len(m):
            raise NotFound('no partition map %d' % i)
        return m[i]

    def lvid(self):
        lvd = self.vds(6)
        length, loc, last = le(lvd, 432, 4), le(lvd, 436, 4), None
        for n in range(length // self.bs):
            b = self.block(loc + n)
            if not self.tag_ok(b, 9):
                break
            last = b
        if last is None:
            raise NotFound('no logical volume integrity descriptor')
        return last

    def lvidiu(self):
        b = self.lvid()
        return b[80 + 8 * le(b, 72, 4):][:le(b, 76, 4)]

    def sparing_table(self, i):
        for m in self.pmaps():
            if m[0] == 2 and b'*UDF Sparable Partition' in m[4:36]:
                if i >= m[42]:
                    raise NotFound('no sparing table %d' % i)
                size, loc = le(m, 44, 4), le(m, 48 + 4 * i, 4)
                return self.block(loc, -(-size // self.bs))
        raise NotFound('no sparable partition map')

    def sparing(self, ref):
        """(packet length, {first logical block of a packet: physical block}) of sparable map ref: OSTA UDF 2.2.9 and
        2.2.11; of the intact tables the one with the highest sequence number."""
        if ('st', ref) not in self.cache:
            m, best = self.pmap(ref), None
            for i in range(m[42]):
                b = self.block(le(m, 48 + 4 * i, 4), -(-le(m, 44, 4) // self.bs))
                if (sum(b[:16]) - b[4]) & 0xFF != b[4] or le(b, 0, 2) != 0 or b[17:35] != b'*UDF Sparing Table':
                    continue
                if best is None or le(b, 52, 4) > le(best, 52, 4):
                    best = b
            if best is None:
                raise NotFound('no intact sparing table')
            ents = [(le(best, 56 + 8 * n, 4), le(best, 60 + 8 * n, 4)) for n in range(le(best, 48, 2))]
            # 0xFFFFFFFF available, 0xFFFFFFF0 defective, the values between reserved: no original packet
            self.cache['st', ref] = le(m, 40, 2), {o: p for o, p in ents if o < 0xFFFFFFF0}
        return self.cache['st', ref]

    # --- partition mapping ---
    def pstart(self, ref):
        m = self.pmap(ref)
        num = le(m, 4 if m[0] == 1 else 38, 2)
        p = self.vds(5)
        if le(p, 22, 2) != num:
            raise NotFound('partition %d has no partition descriptor (the reader reads one)' % num)
        return le(p, 188, 4)

    def phys(self, ref, lbn):
        m = self.pmap(ref)
        if m[0] == 1:
            return self.pstart(ref) + lbn
        ident = m[5:28]       # the identifier of the map's regid, after its flags byte (OSTA UDF 2.2.8, 2.2.9)
        if ident.startswith(b'*UDF Sparable Partition'):
            plen, spared = self.sparing(ref)
            if lbn - lbn % plen in spared:        # the mapped location is a block of the volume, not of the partition
                return spared[lbn - lbn % plen] + lbn % plen
            return self.pstart(ref) + lbn
        if ident.startswith(b'*UDF Virtual Partition'):
            if 'vat' not in self.cache:
                self.cache['vat'] = self.vatentries()
            ent = self.cache['vat']
            if 4 * lbn + 4 > len(ent):
                raise NotFound('virtual block %d is not in the VAT' % lbn)
            if le(ent, 4 * lbn, 4) == 0xFFFFFFFF:
                raise NotFound('virtual block %d is unused in the VAT' % lbn)
            return self.pstart(ref) + le(ent, 4 * lbn, 4)     # a block of the type 1 partition of the same number
        raise NotImplementedError('mapping of partition map %r' % ident)

    def pblock(self, ref, lbn, count=1):
        return b''.join(self.block(self.phys(ref, lbn + i)) for i in range(count))

    # --- VAT ---
    def vatfe(self):
        """The last file entry of the image that is a VAT: file type 248 (UDF 2.00 on), or 0 and the 1.50 trailer."""
        for n in range(self.nblocks - 1, self.anchor, -1):
            b = self.block(n)
            if le(b, 0, 2) in (261, 266) and self.tag_ok(b) and (
                    b[27] == 248 or b[27] == 0 and self.vatdata(b)[-36:][1:23] == b'*UDF Virtual Alloc Tbl'):
                return b
        raise NotFound('no VAT file entry')

    def vatdata(self, fe=None):
        fe = fe or self.vatfe()
        if le(fe, 34, 2) & 7 == 3:
            return self.incdata(fe)
        maps = self.pmaps()       # the VAT's own extents are in the type 1 partition the virtual one lies on
        num = next((m[38:40] for m in maps if m[0] == 2 and m[5:27] == b'*UDF Virtual Partition'), None)
        refs = [i for i, m in enumerate(maps) if m[0] == 1 and m[4:6] == num]
        if not refs:
            raise NotFound('no virtual partition map over a type 1 map')
        return self.filedata(fe, refs[0])

    def vatentries(self):
        """2.00: after the header (its length is the first field); 1.50: from byte 0, before the 36-byte trailer."""
        fe = self.vatfe()
        d = self.vatdata(fe)
        return d[le(d, 0, 2):] if fe[27] == 248 else d[:-36]

    # --- file entries, allocation descriptors, directories ---
    @staticmethod
    def lens(fe):
        base = 216 if le(fe, 0, 2) == 266 else 176
        return base, le(fe, base - 8, 4), le(fe, base - 4, 4)     # header size, L_EA, L_AD

    def incdata(self, fe):
        base, lea, lad = self.lens(fe)
        return fe[base + lea:base + lea + lad]

    def ads(self, fe, ref):
        """(raw descriptor, extent type, byte length, partition ref, block); a type 3 descriptor is followed."""
        kind = le(fe, 34, 2) & 7
        if kind not in (0, 1):
            return []
        size = 8 if kind == 0 else 16
        base, lea, lad = self.lens(fe)
        area, out, hops, o = fe[base + lea:base + lea + lad], [], 0, 0
        while o + size <= len(area):
            raw = area[o:o + size]
            o += size
            word = le(raw, 0, 4)
            if word == 0:
                break
            part = ref if kind == 0 else le(raw, 8, 2)
            out.append((raw, word >> 30, word & 0x3FFFFFFF, part, le(raw, 4, 4)))
            if word >> 30 == 3:
                hops += 1
                aed = self.pblock(part, out[-1][4])
                if hops > 1000 or not self.tag_ok(aed, 258):
                    raise NotFound('bad allocation extent descriptor')
                area, o, ref = aed[24:24 + le(aed, 20, 4)], 0, part
        return out

    def filedata(self, fe, ref):
        if le(fe, 34, 2) & 7 == 3:
            return self.incdata(fe)
        out = []
        for _, etype, length, part, lbn in self.ads(fe, ref):
            if etype == 3:
                continue
            n = -(-length // self.bs)
            out.append((self.pblock(part, lbn, n) if etype == 0 else bytes(n * self.bs))[:length])
        return b''.join(out)[:le(fe, 56, 8)]

    def fsd(self):
        lvd = self.vds(6)
        b = self.pblock(le(lvd, 256, 2), le(lvd, 252, 4))
        if not self.tag_ok(b, 256):
            raise NotFound('no file set descriptor')
        return b

    def entry(self, ref, lbn):
        b = self.pblock(ref, lbn)
        if not (self.tag_ok(b, 261) or self.tag_ok(b, 266)):
            raise NotFound('no file entry at partition %d block %d' % (ref, lbn))
        return b

    def fids(self, fe, ref):
        """(offset in the directory data, name, raw FID)"""
        d, o = self.filedata(fe, ref), 0
        while o + 38 <= len(d):
            if not self.tag_ok(d[o:o + 16], 257):
                raise NotFound('no FID tag at directory offset %d' % o)
            lfi, liu = d[o + 19], le(d, o + 36, 2)
            size = (38 + lfi + liu + 3) & ~3
            n = d[o + 38 + liu:o + 38 + liu + lfi]
            name = '' if not n else n[1:].decode('latin-1' if n[0] == 8 else 'utf-16-be', 'replace')
            yield o, name, d[o:o + size]
            o += size

    def lookup(self, path):
        """(file entry, partition ref) of a path."""
        f = self.fsd()
        ref = le(f, 408, 2)
        fe = self.entry(ref, le(f, 404, 4))
        for part in [p for p in path.split('/') if p]:
            fid = self.fid_in(fe, ref, part)[1]
            ref = le(fid, 28, 2)
            fe = self.entry(ref, le(fid, 24, 4))
        return fe, ref

    def fid_in(self, fe, ref, name):
        hits = [(o, raw) for o, n, raw in self.fids(fe, ref) if n == name]
        if not hits:
            raise NotFound('no FID named %r' % name)
        live = [h for h in hits if not h[1][18] & 4]
        return (live or hits)[0]

    def fid(self, path):
        head, _, name = path.rpartition('/')
        fe, ref = self.lookup(head)
        return self.fid_in(fe, ref, name)

    def get(self, loc):
        """Bytes of the structure a locator names (the list is in buildcheck.py). image!name: in that image of the recipe,
        whichever image this one is; without image! in this one."""
        other, bang, name = loc.rpartition('!')
        if bang:
            if self.sibling is None:
                raise ValueError('no other images to read: ' + loc)
            return self.sibling(other).get(name)
        k, _, a = loc.partition(':')
        if k == 'avdp':
            return self.avdp(a or '256')
        if k in ('vds', 'rvds'):
            return self.vds(int(a), k == 'rvds')
        if k in ('pvd', 'pd', 'lvd'):
            return self.vds({'pvd': 1, 'pd': 5, 'lvd': 6}[k])
        if k in ('pmap', 'st'):
            return (self.pmap if k == 'pmap' else self.sparing_table)(int(a))
        if k in ('lvid', 'lvidiu', 'fsd', 'vatfe'):
            return getattr(self, k)()
        if k == 'vat':
            return self.vatdata()
        if k == 'sbd':
            p = self.vds(5)
            if not le(p, 64, 4):
                raise NotFound('the partition header has no unallocated space bitmap')
            return self.block(le(p, 188, 4) + le(p, 68, 4))
        if k in ('seq', 'rseq'):        # ECMA-167 3/8.4.2: the extents the anchor records (3/10.2), at 16 and 24
            anchor, o = self.block(self.anchor), 24 if k == 'rseq' else 16
            if not 0 <= int(a) < le(anchor, o, 4) // self.bs:
                raise NotFound('block %s is outside the sequence extent' % a)
            return self.block(le(anchor, o + 4, 4) + int(a))
        if k == 'nfids':
            return len(list(self.fids(*self.lookup(a)))).to_bytes(4, 'little')
        if k == 'fe':
            return self.lookup(a)[0]
        if k == 'data':
            return self.filedata(*self.lookup(a))
        if k == 'fid':
            return self.fid(a)[1]
        if k == 'fidpos':
            return self.fid(a)[0].to_bytes(8, 'little')
        if k == 'nads':
            return len(self.ads(*self.lookup(a))).to_bytes(4, 'little')
        if k == 'ad':
            path, _, i = a.rpartition(':')
            ads = self.ads(*self.lookup(path))
            if int(i) >= len(ads):
                raise NotFound('%s has %d allocation descriptors' % (path, len(ads)))
            return ads[int(i)][0]
        raise ValueError('unknown locator ' + loc)
