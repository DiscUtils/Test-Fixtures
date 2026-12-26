"""The checks of the right reader: Linux 7.3's own (fs/xfs, the read verifiers and what a mount and a lookup test), each under a name.

This text is run in one module with tools/corpus/common/xfs_disk.py and the READ part of wrong-readers.py, never alone. `Right` is a Volume that refuses
what Linux refuses. `skip` holds names of checks it leaves out: the right reader without one check is the wrong reader of a broken form. `fired` keeps the
name of each check that refused, `passed` of each that was reached and did not. `recovery`: read as a mount that reads the log does (the LSN checks), not as `norecovery`.
A name is <structure>.<what>; `catalog/xfs/linux-differs.tsv` lists where this reader and Linux still differ."""


class Refused(Bad):
    def __init__(self, name, what):
        super().__init__(f"[{name}] {what}")
        self.name = name


def howmany(a, b):
    return -(-a // b)


def bits_of(v):
    return max(v, 0).bit_length()


class Right(Volume):
    def __init__(self, *disks, recovery=False, skip=(), mount=True):
        self.skip, self.fired, self.recovery, self.head_lsn, self.checked, self.passed = skip if isinstance(skip, frozenset) else frozenset(skip), [], recovery, None, set(), set()
        self.clusters = set()
        self.superblock(Disk(disks[0]), disks)
        super().__init__(*disks)
        self.geometry()
        if recovery:
            log = Log(self)
            self.head_lsn = (getattr(log, "head_cycle", 1), log.head)
        if mount:
            self.mount()

    def need(self, name, ok, what):
        """One check. A skipped one passes."""
        self.passed.add(name)
        if not ok and name not in self.skip:
            self.fired.append(name)
            self.passed.discard(name)
            raise Refused(name, what)

    # ---- the superblock (xfs_sb_read_verify, xfs_fs_fill_super)
    def superblock(self, disk, disks):
        b = disk.read(0, SIZES["sb"])
        s, need = fields(SB, b), self.need
        need("sb.magic", s["magicnum"] == 0x58465342, f"magic {s['magicnum']:#x}")
        ver, word, two = s["versionnum"] & 15, s["versionnum"], s["features2"]
        v5 = ver == 5
        if v5 or s["crc"]:
            size = s["sectsize"] if 512 <= s["sectsize"] <= 32768 else 512   # xfs_readsb reads a second time by the superblock's own sector size
            need("sb.crc", crc_ok(disk.read(0, size), CRC_AT["sb"]), "the superblock's checksum")
        ro, inc = (s["features_ro_compat"], s["features_incompat"]) if v5 else (0, 0)
        need("sb.incompat", not inc & ~0x7FF, f"unknown incompatible features {inc:#x}")
        need("sb.version", ver in (4, 5), f"version {ver}")
        need("sb.versionnum", not word & ~0xFDFF, f"feature bits {word:#x}")
        if v5 or word & 0x8000:
            need("sb.features2", not two & ~(0x38A if v5 else 0x28A), f"features2 {two:#x}")
        if v5:
            need("sb.v5-bits", word & 0xB4A0 == 0xB4A0 and two & 0x18A == 0x18A, f"feature bits {word:#x} {two:#x} lack what version 5 has")
        else:
            need("sb.dirv2", word & 0x2000, "directories of version 1")
            need("sb.extflg", word & 0x1000, "no unwritten extents")
        bs, sect, ino = s["blocksize"], s["sectsize"], s["inodesize"]
        if v5:
            need("sb.blocksize-v5", bs >= 1024, f"blocks of {bs} bytes in version 5")
            need("sb.qflags", not s["qflags"] & 0x30, f"quota flags {s['qflags']:#x} of version 4")
            if inc & 2:
                need("sb.inoalign-sparse", s["inoalignmt"] == 64 * ino >> min(s["blocklog"], 63), f"inode alignment {s['inoalignmt']}")
                need("sb.spino-align", not s["spino_align"] or s["spino_align"] <= s["inoalignmt"] and s["inoalignmt"] % s["spino_align"] == 0, f"sparse alignment {s['spino_align']}")
            else:
                need("sb.spino-align", not s["spino_align"], f"sparse alignment {s['spino_align']} without sparse inodes")
            if inc & 0x100:
                need("sb.metadir-pad", not any(s["pad"]), "padding that is not zero")
                need("sb.rtgroups", s["rextsize"] and 2 <= s["rgextents"] <= (2 ** 31 - 1) // s["rextsize"] and howmany(s["rextents"], s["rgextents"]) == s["rgcount"] and inc & 0x40
                     and s["rgblklog"] == bits_of(s["rgextents"] * s["rextsize"] - 1), f"realtime groups: {s['rgcount']} of {s['rgextents']} extents, shift {s['rgblklog']}")
            if inc & 0x200:
                need("sb.zoned", not s["frextents"] and not (s["rtstart"] and s["rtstart"] < s["dblocks"]) and not (s["rtreserved"] and s["rtreserved"] >= s["rblocks"]), "the zoned section")
        else:
            need("sb.qflags", not s["qflags"] & 0x780, f"quota flags {s['qflags']:#x} of version 5")
        need("sb.logstart", bool(s["logstart"]) != bool(disks[1] if len(disks) > 1 else None), "an internal log and an external one do not go together")
        agb, agc = s["agblocks"], s["agcount"]
        need("sb.agcount", agc and agb and howmany(s["dblocks"], agb) == agc, f"{agc} groups of {agb} blocks for {s['dblocks']}")
        need("sb.sectsize", 9 <= s["sectlog"] <= 15 and sect == 1 << s["sectlog"], f"sector {sect}, shift {s['sectlog']}")
        need("sb.blocksize", 9 <= s["blocklog"] <= 16 and bs == 1 << s["blocklog"], f"block {bs}, shift {s['blocklog']}")
        need("sb.dirblklog", s["dirblklog"] + s["blocklog"] <= 16, f"folder block shift {s['dirblklog']}")
        need("sb.inodesize", 8 <= s["inodelog"] <= 11 and ino == 1 << s["inodelog"], f"inode {ino}, shift {s['inodelog']}")
        need("sb.inopblock", ino and s["inopblock"] == howmany(bs, ino) and s["blocklog"] - s["inodelog"] == s["inopblog"], f"{s['inopblock']} inodes in a block, shift {s['inopblog']}")
        need("sb.agblocks", 1 << 24 <= agb * bs <= 1 << 40, f"groups of {agb} blocks")
        need("sb.agblklog", s["agblklog"] == bits_of(agb - 1), f"group shift {s['agblklog']}")
        need("sb.rextsize", 4096 <= s["rextsize"] * bs <= 1 << 30, f"realtime extents of {s['rextsize']} blocks")
        need("sb.imax-pct", s["imax_pct"] <= 100, f"{s['imax_pct']} percent for inodes")
        need("sb.dblocks", s["dblocks"] and (agc - 1) * agb + 64 <= s["dblocks"] <= agc * agb, f"{s['dblocks']} blocks in {agc} groups")
        need("sb.shared-vn", not s["shared_vn"], f"shared_vn {s['shared_vn']}")
        need("sb.logblocks", s["logblocks"] <= 1 << 20 and s["logblocks"] * bs <= (2 << 30) - (10 << 20), f"a log of {s['logblocks']} blocks")
        if word & 0x800:
            need("sb.logsectsize", s["logsectlog"] < 32 and s["logsectsize"] == 1 << s["logsectlog"], f"log sector {s['logsectsize']}, shift {s['logsectlog']}")
        else:
            need("sb.logsectsize", not s["logsectsize"] and not s["logsectlog"], f"log sector {s['logsectsize']} without its feature bit")
        need("sb.logsunit", s["logsunit"] <= 1 or s["logsunit"] % bs == 0 and s["logsunit"] <= 256 << 10, f"log stripe {s['logsunit']}")
        self.rt_geometry(s, inc)
        sunit, swidth = s["unit"], s["width"]
        need("sb.dalign", bool(sunit) == bool(word & 0x100), f"stripe unit {sunit} against its feature bit")
        need("sb.stripe", swidth * bs < 1 << 31 and sunit <= swidth and bool(sunit) == bool(swidth) and (not sunit or swidth % sunit == 0), f"stripe {sunit} in {swidth}")
        # what the mount tests after it
        need("sb.needsrepair", not inc & 16 or not self.recovery, "the volume needs a repair")
        need("sb.inprogress", not s["inprogress"], "a file system operation in progress")
        need("sb.blocksize-v4", v5 or bs <= 4096, f"blocks of {bs} bytes in version 4 on a machine with pages of 4096")
        need("sb.metadir-zoned", not inc & 0x200 or inc & 0x100, "zones without the metadata folder")
        need("sb.reflink-zoned", not (ro & 4 and inc & 0x200), "zones and shared blocks")
        need("sb.logblocks-zero", s["logblocks"], "no log")

    def rt_geometry(self, s, inc):
        """xfs_validate_rt_geometry."""
        rx, zoned = s["rextents"], bool(inc & 0x200)
        if not s["rblocks"]:
            self.need("sb.rt-geometry", not (rx or s["rbmblocks"] or s["rextslog"] or s["frextents"]), "realtime counts without a realtime section")
            return
        per = s["rgextents"] if inc & 0x100 else rx
        room = s["blocksize"] - (48 if inc & 0x100 else 0)
        self.need("sb.rt-geometry", rx and s["rextsize"] and rx == s["rblocks"] // s["rextsize"] and s["rextslog"] == bits_of(rx) - 1
                  and s["rbmblocks"] == (0 if zoned else howmany(per, 8 * room)) and (not zoned or s["rextsize"] == 1 and rx % s["rgextents"] == 0), "the realtime section's counts")

    # ---- numbers that the later checks need
    def geometry(self):
        s = self.sb
        bs, sh, ptr = self.bs, 56 if self.v5 else 16, 4
        self.cluster = 8192 * (self.isize // 256) if self.v5 and s["inoalignmt"] >= 8192 * (self.isize // 256) >> s["blocklog"] else 8192
        per = max(1, self.cluster >> s["blocklog"])
        self.align = s["inoalignmt"] if (self.v5 or s["versionnum"] & 0x80) and s["inoalignmt"] >= per else 1
        self.agfl_block, self.agfl_size = 3 * self.ss >> s["blocklog"], (self.ss - (36 if self.v5 else 0)) // 4

        def levels(records, leaf, node):
            n, h = howmany(records, leaf), 1
            while n > 1:
                n, h = howmany(n, node), h + 1
            return h
        half = lambda rec: max(1, (bs - sh) // rec // 2)  # noqa: E731
        ag = s["agblocks"]
        self.most = {"alloc": levels((ag + 1) // 2, half(8), half(12)), "inobt": levels(1 << (s["inopblog"] + s["agblklog"] - 6), half(16), half(8)),
                     "refcount": levels(ag, half(12), half(8)), "rmap": levels(ag, half(24), half(44))}
        if "reflink" in self.ro:   # xfs_btree_space_to_height
            node, left, h = 2, ag - 1, 1
            while node < left:
                left, node, h = left - node, node * half(44), h + 1
            self.most["rmap"] = h
        long_, big = 72 if self.v5 else 24, "nrext64" in self.incompat
        self.bmap_room, m = (bs - long_) // 16, []
        for most, root in ((2 ** 48 - 1 if big else 2 ** 31 - 1, 3), (2 ** 32 - 1 if big else 2 ** 15 - 1, 2)):
            n, h = howmany(most, self.bmap_room // 2), 1
            while n > 1:
                n, h = 1 if n <= root else howmany(n, self.bmap_room // 2), h + 1
            m.append(h)
        self.most["bmap"] = max(m)

    def ag_size(self, ag):
        s = self.sb
        return s["agblocks"] if ag < s["agcount"] - 1 else s["dblocks"] - ag * s["agblocks"]

    def good_agbno(self, ag, bno):
        return ag < self.sb["agcount"] and self.agfl_block < bno < self.ag_size(ag)

    def good_fsb(self, fsb):
        shift = self.sb["agblklog"]
        return self.good_agbno(fsb >> shift, fsb & (1 << shift) - 1)

    def good_ino(self, ino):
        s = self.sb
        shift = s["agblklog"] + s["inopblog"]
        ag, agino = ino >> shift, ino & (1 << shift) - 1
        if ag >= s["agcount"]:
            return False
        first = howmany(self.agfl_block + 1, self.align) * self.align << s["inopblog"]
        return first <= agino < self.ag_size(ag) // self.align * self.align << s["inopblog"]

    def good_dir_ino(self, ino):
        s = self.sb
        quota = [s[k] for k in ("uquotino", "gquotino", "pquotino") if s[k]] if s["versionnum"] & 0x40 and not self.metadir else []
        own = [] if self.metadir else [s["rbmino"], s["rsumino"]]   # xfs_sb_from_disk drops the two on a volume with a metadata directory
        return ino not in (*own, *quota) and self.good_ino(ino)

    def good_lsn(self, lsn):
        return not self.head_lsn or lsn == NULL64 or (lsn >> 32, lsn & NULL32) <= self.head_lsn

    def daddr(self, pos):
        return pos // BB

    def head(self, kind, buf, pos, owner=None):
        """The checksum and the identity of a version 5 block: its own checksum, UUID, place, LSN, and owner."""
        if not self.v5:
            return
        self.need(f"{kind}.crc", crc_ok(buf, CRC_AT[TABLE_OF[kind]]), f"checksum of the {kind} block at {pos}")
        t = TABLES[TABLE_OF[kind]]
        self.need(f"{kind}.uuid", get(t, buf, "uuid") == self.meta_uuid, f"UUID of the {kind} block at {pos}")
        if "blkno" in t:
            self.need(f"{kind}.blkno", get(t, buf, "blkno") == self.daddr(pos), f"place of the {kind} block at {pos}: {get(t, buf, 'blkno')}")
        if "lsn" in t and TABLE_OF[kind] not in ("rmt", "sblock", "lblock"):
            self.need(f"{kind}.lsn", self.good_lsn(get(t, buf, "lsn")), f"LSN of the {kind} block at {pos} lies ahead of the log")
        if owner is not None:
            self.need(f"{kind}.owner", get(t, buf, "owner") == owner, f"owner of the {kind} block at {pos}: {get(t, buf, 'owner')}, not {owner}")

    # ---- the group headers
    def ag_length(self, kind, ag, d):
        size = self.sb["agblocks"]
        self.need(f"{kind}.seqno", d["seqno"] == ag, f"{kind} {ag} says it is of group {d['seqno']}")
        self.need(f"{kind}.length", d["length"] == size or ag == self.sb["agcount"] - 1 and 64 <= d["length"] < size, f"{kind} {ag}: {d['length']} blocks")

    def agf(self, ag):
        if ("agf", ag) in self.checked:
            return
        pos, need, size = self.ag_base(ag) + self.ss, self.need, self.agfl_size
        buf = self.disk.read(pos, self.ss)
        self.head("agf", buf, pos)
        d = fields(AGF, buf)
        need("agf.magic", d["magicnum"] == 0x58414746, f"AGF {ag}: magic {d['magicnum']:#x}")
        need("agf.version", d["versionnum"] == 1, f"AGF {ag}: version {d['versionnum']}")
        self.ag_length("agf", ag, d)
        n = d["length"]
        need("agf.freelist", d["flfirst"] < size and d["fllast"] < size and d["flcount"] <= size, f"AGF {ag}: free list {d['flfirst']}..{d['fllast']}, {d['flcount']}")
        need("agf.freeblks", d["longest"] <= d["freeblks"] <= n, f"AGF {ag}: {d['freeblks']} free, longest {d['longest']}")
        need("agf.level", 1 <= d["bno_level"] <= self.most["alloc"] and 1 <= d["cnt_level"] <= self.most["alloc"], f"AGF {ag}: levels {d['bno_level']}, {d['cnt_level']}")
        if self.v5 or "lazysbcount" in self.features2:
            need("agf.btreeblks", d["btreeblks"] <= n, f"AGF {ag}: {d['btreeblks']} tree blocks")
        if "rmapbt" in self.ro:
            need("agf.rmap", d["rmap_blocks"] <= n and 1 <= d["rmap_level"] <= self.most["rmap"], f"AGF {ag}: reverse map of {d['rmap_blocks']} blocks, {d['rmap_level']} levels")
        if "reflink" in self.ro:
            need("agf.refcount", d["refcount_blocks"] <= n and 1 <= d["refcount_level"] <= self.most["refcount"], f"AGF {ag}: refcount tree of {d['refcount_blocks']} blocks, {d['refcount_level']} levels")
        self.checked.add(("agf", ag))

    def agi(self, ag):
        pos, need, finobt = self.ag_base(ag) + 2 * self.ss, self.need, "finobt" in self.ro
        buf = self.disk.read(pos, self.ss)
        d = fields(AGI, buf)
        if ("agi", ag) in self.checked:
            return d
        self.head("agi", buf, pos)
        need("agi.magic", d["magicnum"] == 0x58414749, f"AGI {ag}: magic {d['magicnum']:#x}")
        need("agi.version", d["versionnum"] == 1, f"AGI {ag}: version {d['versionnum']}")
        self.ag_length("agi", ag, d)
        need("agi.level", 1 <= d["level"] <= self.most["inobt"], f"AGI {ag}: {d['level']} levels")
        need("agi.free-level", not finobt or 1 <= d["free_level"] <= self.most["inobt"], f"AGI {ag}: {d['free_level']} levels of free inodes")
        for n in struct.unpack(">64I", d["unlinked"]):
            need("agi.unlinked", n == NULL32 or self.good_ino(n), f"AGI {ag}: unlinked inode {n}")
        self.checked.add(("agi", ag))
        return d

    def tree_block(self, kind, ag, bno, level):
        """A block of an AG tree, as xfs_btree_lookup_get_block takes it."""
        self.need(f"{kind}.pointer", self.good_agbno(ag, bno), f"{kind} of group {ag}: block {bno} is outside")
        pos = self.ag_base(ag) + bno * self.bs
        buf, need = self.disk.read(pos, self.bs), self.need
        self.head(kind, buf, pos, ag)
        need(f"{kind}.magic", be(buf, 0, 4) == MAGIC_OF[kind][self.v5], f"{kind} of group {ag}: block {bno} has magic {be(buf, 0, 4):#x}")
        n = be(buf, 6, 2)
        need(f"{kind}.level", be(buf, 4, 2) == level, f"{kind} of group {ag}: block {bno} is of level {be(buf, 4, 2)}")
        need(f"{kind}.numrecs", (n or not level) and n <= (self.bs - (56 if self.v5 else 16)) // (8 if level else 16), f"{kind} of group {ag}: block {bno} counts {n}")
        for k in (8, 12):
            x = be(buf, k, 4)
            need(f"{kind}.sibling", x == NULL32 or x != bno and self.good_agbno(ag, x), f"{kind} of group {ag}: block {bno} has a neighbour {x}")
        return buf

    def allocated(self, ino):
        """The inode is one that the inode tree has in use (xfs_imap_lookup with XFS_IGET_UNTRUSTED)."""
        s = self.sb
        shift = s["agblklog"] + s["inopblog"]
        ag, want = ino >> shift, ino & (1 << shift) - 1
        d = self.agi(ag)
        bno, head = d["root"], 56 if self.v5 else 16
        for level in range(d["level"] - 1, -1, -1):
            buf = self.tree_block("inobt", ag, bno, level)
            n, k = be(buf, 6, 2), 4 if level else 16
            at = max((i for i in range(n) if be(buf, head + k * i, 4) <= want), default=0)
            if level:
                bno = be(buf, head + 4 * ((self.bs - head) // 8) + 4 * at, 4)
        self.need("inobt.missing", n and be(buf, head + 16 * at, 4) <= want, f"inode {ino} has no chunk")
        start, holes, count, spare, free = self.chunk(buf[head + 16 * at:head + 16 * at + 16])
        have = [i for i in range(64) if not holes >> i // 4 & 1]
        self.need("inobt.record", 4 <= count <= 64 and spare == sum(free >> i & 1 for i in have) and self.good_ino((ag << shift) + start), f"the chunk of inode {ino}: {count} inodes, {spare} free")
        self.need("inobt.free", start <= want < start + 64 and not free >> want - start & 1, f"inode {ino} is free in the inode tree")

    # ---- the mount
    def rt_super(self):
        s, need = self.sb, self.need
        if self.metadir and s["rblocks"] and "zoned" not in self.incompat:
            b = self.read_rt(0, self.bs)
            need("rtsb.crc", crc_ok(b, CRC_AT["rtsb"]), "checksum of the realtime superblock")
            d = fields(RTSB, b)
            need("rtsb.magic", d["magicnum"] == 0x46726F67 and not any(b[SIZES["rtsb"]:]) and not d["pad"], f"realtime superblock: magic {d['magicnum']:#x}")
            need("rtsb.identity", d["fname"] == s["fname"] and d["uuid"] == s["uuid"] and d["meta_uuid"] == self.meta_uuid, "realtime superblock: label or UUID")

    def mount(self):
        s, need = self.sb, self.need
        need("sb.uuid-null", s["uuid"].strip("0-"), "the UUID is null")
        if "spinodes" in self.incompat:
            need("sb.spino-cluster", s["spino_align"] == self.cluster >> s["blocklog"], f"sparse alignment {s['spino_align']} against a cluster of {self.cluster} bytes")
        need("sb.size", s["dblocks"] * self.bs <= self.disk.size, "the volume is longer than its disk")
        need("sb.log-size", not s["logstart"] or (s["logstart"] >> s["agblklog"]) < s["agcount"], "the log is outside the volume")
        if not s["logstart"] and self.logdisk:
            need("sb.log-device", s["logblocks"] * self.bs <= self.logdisk.size, "the log is longer than its device")
        if s["versionnum"] & 0x800:
            need("sb.logsectlog", 9 <= s["logsectlog"] <= s["sectlog"], f"a log sector shift of {s['logsectlog']} against sectors of {self.ss}")
            need("sb.log-v2", s["logsectlog"] == 9 or not s["logstart"] or self.v5 or s["versionnum"] & 0x400, f"log sectors of {1 << s['logsectlog']} bytes in a version 1 log")
        if s["rblocks"]:
            need("sb.rt-device", self.rtdisk or s["rtstart"], "a realtime section without its device")
            need("sb.rt-size", self.rt_size() <= (self.rtdisk or self.disk).size, "the realtime section is longer than its device")
        self.rt_super()
        if self.metadir:
            self.metafile(s["metadirino"], "dir")
        need("sb.rootino", self.good_ino(s["rootino"]), f"root inode {s['rootino']}")
        self.allocated(s["rootino"])
        need("inode.root", self.inode(s["rootino"]).type == "dir", "the root is no folder")
        if not self.metadir:
            for k in ("rbmino", "rsumino"):
                self.metafile(s[k], "file")
        elif s["rgcount"]:
            self.group_files()
        lazy, sick = self.v5 or "lazysbcount" in self.features2, s["fdblocks"] > s["dblocks"] or s["ifree"] > s["icount"]
        clean = self.recovery and self.log_clean()
        for ag in range(s["agcount"]):
            every = lazy and not clean or clean and sick
            if every or {"reflink", "rmapbt"} & set(self.ro):
                self.agf(ag)
            if every or "finobt" in self.ro:
                d = self.agi(ag)
                if "finobt" in self.ro and "inobtcnt" not in self.ro:   # its blocks are counted
                    todo = [(d["free_root"], d["free_level"] - 1)]
                    while todo:
                        bno, level = todo.pop()
                        buf = self.tree_block("finobt", ag, bno, level)
                        todo += [(be(buf, (56 if self.v5 else 16) + 4 * ((self.bs - (56 if self.v5 else 16)) // 8) + 4 * i, 4), level - 1) for i in range(be(buf, 6, 2))] if level else []

    def rt_size(self):
        s = self.sb
        last = s["rblocks"] - 1
        if self.metadir and s["rgcount"]:
            size = s["rgextents"] * s["rextsize"]
            last = last // size * self.rt_stride() + last % size
        return (s["rtstart"] + last + 1) * self.bs

    def log_clean(self):
        return Log(self).state in ("clean", "zeroed")

    def metafile(self, ino, kind, number=None):
        """xfs_trans_metafile_iget."""
        self.need("sb.metafile", self.good_ino(ino), f"metadata inode {ino}")
        i = self.inode(ino)
        self.need("inode.metafile", i.type == kind and i.nlink and (not self.metadir or i.metadata and i.f["metatype"] == (number or 1)), f"metadata inode {ino} is a {i.type}")
        return i

    def group_files(self):
        """xfs_rtginode_load for every realtime group: by path, of the right type and form, and with the group as project."""
        top = self.inode(self.sb["metadirino"])
        home = self.lookup(top, b"rtgroups")
        self.need("metadir.rtgroups", home, "no folder of the realtime groups")
        home = self.metafile(home, "dir")
        for g in range(self.sb["rgcount"]):
            for name, number, on in (("bitmap", 5, "zoned" not in self.incompat), ("summary", 6, "zoned" not in self.incompat), ("rmap", 7, "rmapbt" in self.ro), ("refcount", 8, "reflink" in self.ro)):
                if not on:
                    continue
                ino = self.lookup(home, f"{g}.{name}".encode())
                self.need("metadir.group-file", ino, f"no file {g}.{name}")
                i = self.metafile(ino, "file", number)
                self.need("metadir.group-form", i.f["format"] in ((2, 3) if number < 7 else (5,)) and i.f["projid_lo"] | i.f["projid_hi"] << 16 == g, f"{g}.{name}: format {i.f['format']}, of another group or form")

    # ---- inodes (xfs_dinode_verify, xfs_iformat_*)
    def inode(self, ino):
        if ino in self.inodes:
            return self.inodes[ino]
        self.need("inode.number", self.good_ino(ino), f"inode number {ino}")
        self.inode_cluster(ino)
        i = super().inode(ino)
        try:
            self.verify_inode(i)
            self.forks(i)
            if i.type in ("fifo", "chardev", "blockdev", "socket"):   # xfs_iformat_data_fork
                i.f["size"] = 0
        except Bad:
            del self.inodes[ino]
            raise
        return i

    def inode_cluster(self, ino):
        """xfs_inode_buf_verify: inodes are read a cluster at a time, and one bad neighbour spoils all of them."""
        s = self.sb
        per, block = max(1, self.cluster >> s["blocklog"]), (ino & (1 << s["agblklog"] + s["inopblog"]) - 1) >> s["inopblog"]
        ag = ino >> s["agblklog"] + s["inopblog"]
        if self.align > 1:
            block -= block % self.align % per
        else:
            per = 1
        if (ag, block) in self.clusters:
            return
        buf = self.disk.read((ag * s["agblocks"] + block) * self.bs, per * self.bs)
        first = ag << s["agblklog"] + s["inopblog"]
        for at in range(0, len(buf), self.isize):
            nxt = be(buf, at + 96, 4)
            self.need("inode.cluster", buf[at:at + 2] == b"IN" and (buf[at + 4] == 3 if self.v5 else buf[at + 4] in (1, 2)) and (nxt == NULL32 or self.good_ino(first + nxt)),
                      f"inode {ino}: number {at // self.isize} of its cluster at block {block} of group {ag}: magic {buf[at:at + 2].hex()}, version {buf[at + 4]}, next unlinked {nxt}")
        self.clusters.add((ag, block))

    def verify_inode(self, i):
        s, f, need, n = self.sb, i.f, self.need, i.ino
        say = lambda what: f"inode {n}: {what}"  # noqa: E731
        v3, big = i.v3, i.v3 and bool(f["flags2"] & 16)
        kind = i.type if i.mode & 0o170000 else None
        if v3:
            need("inode.version", self.v5, say("version 3 on version 4"))
            need("inode.crc", i.crc_ok, say("checksum"))
            need("inode.ino", f["ino"] == n, say(f"says it is {f['ino']}"))
            need("inode.uuid", f["uuid"] == self.meta_uuid, say("UUID"))
        if f["version"] == 2 or v3 and not i.metadata:
            need("inode.metatype", not f["metatype"], say(f"metatype {f['metatype']}"))
        need("inode.size", not f["size"] >> 63, say("size"))
        need("inode.mode", not i.mode or i.type != "other", say(f"mode {i.mode:o}"))
        if kind in ("dir", "symlink") and not f["size"]:
            need("inode.empty", not i.nlink, say("no size but links"))
        if big:
            need("inode.nrext64", "nrext64" in self.incompat, say("large counts on a volume without them"))
            need("inode.pad", not f["nrext64_pad"], say("padding"))
        elif v3:
            need("inode.pad", not f["big_nextents"], say("padding"))
        ext, aext, blocks = i.nextents, i.anextents, f["nblocks"]
        need("inode.nblocks", not i.mode or ext + aext <= blocks, say(f"{ext} and {aext} extents in {blocks} blocks"))
        need("inode.dir-extents", kind != "dir" or ext <= 3 << (35 - s["blocklog"]), say(f"{ext} extents"))
        need("inode.realtime", not (i.mode and f["flags"] & 1) or self.rtdisk or s["rtstart"], say("realtime without a device"))
        lit = self.isize - i.core
        if f["forkoff"]:
            need("inode.forkoff", f["format"] == 0 and f["forkoff"] == 1 or f["format"] in (1, 2, 3, 5) and f["forkoff"] < lit >> 3, say(f"attribute fork at {f['forkoff']}"))
        if kind in ("fifo", "chardev", "blockdev", "socket"):
            need("inode.format", f["format"] == 0, say(f"format {f['format']}"))
        elif kind:
            self.verify_fork(i, say, kind, f["format"], i.dsize, ext, big, True)
        if f["forkoff"]:
            self.verify_fork(i, say, kind, f["aformat"], i.asize, aext, big, False)
        else:
            need("inode.aformat", f["aformat"] in (0, 2) and not aext, say(f"attribute format {f['aformat']}, {aext} extents, and no fork"))
        self.hints(i, say, kind)
        if not v3:
            return
        shared = f["flags2"]
        need("inode.reflink", not shared & 6 or "reflink" in self.ro, say("shared blocks on a volume without them"))
        need("inode.reflink-type", not shared & 2 or kind == "file", say("shared blocks of no file"))
        need("inode.reflink-realtime", not (shared & 2 and f["flags"] & 1) or self.metadir and "reflink" in self.ro, say("shared realtime blocks"))
        need("inode.bigtime", not shared & 8 or "bigtime" in self.incompat, say("large times on a volume without them"))
        if i.metadata:
            want = 0x20E8 | (0x400 if kind == "dir" else 0)   # XFS_METAFILE_DIFLAGS, XFS_METADIR_DIFLAGS
            need("inode.metadir", self.metadir and f["metatype"] <= 8 and kind in ("dir", "file") and not i.mode & 0o777 and not (f["uid"] or f["gid"] or f["dmevmask"] or f["dmstate"])
                 and f["flags"] & want == want and not shared & 1, say("a metadata file with what none has"))
        if f["format"] != 5:
            need("inode.blocks-none", ext + aext or not blocks, say(f"{blocks} blocks and no extent"))

    def verify_fork(self, i, say, kind, form, room, n, big, data):
        """xfs_dinode_verify_fork."""
        need, size, w = self.need, i.f["size"], "" if data else "a"
        if data:
            need("inode.dir-local", kind != "dir" or not (0 < size <= room) or form == 1, say(f"a small folder in format {form}"))
            need("inode.link-local", kind != "symlink" or size > room or form in (1, 2), say(f"a small link in format {form}"))
            need("inode.local-size", form != 1 or size <= room, say(f"{size} bytes in a fork of {room}"))
        need(f"inode.{w}format", form in (1, 2, 3) or form == 5 and data and i.metadata and i.f["metatype"] in (7, 8), say(f"format {form}"))
        need("inode.file-local", form != 1 or not data or kind != "file", say("a file in the inode"))
        need(f"inode.{w}local-extents", form != 1 or not n, say(f"{n} extents in a local fork"))
        need(f"inode.{w}extents-room", form != 2 or n <= room // 16, say(f"{n} extents in a fork of {room} bytes"))
        top = (2 ** 48 - 1 if data else 2 ** 32 - 1) if big else (2 ** 31 - 1 if data else 2 ** 15 - 1)
        need(f"inode.{w}extents-most", form != 3 or n <= top, say(f"{n} extents"))

    def hints(self, i, say, kind):
        """xfs_inode_validate_extsize, xfs_inode_validate_cowextsize."""
        f, s = i.f, self.sb
        unit = s["rextsize"] if f["flags"] & 1 else 1

        def one(name, size, hint, inherit):
            self.need(name, not ((hint or inherit) and kind not in ("dir", "file") or hint and kind != "file" or inherit and kind != "dir" or (hint or inherit) and not size
                                 or i.mode and not (hint or inherit) and size or size % unit or size > 0x1FFFFF or not f["flags"] & 1 and size > s["agblocks"] // 2), say(f"{name.split('.')[1]} {size}"))
        one("inode.extsize", f["extsize"], bool(f["flags"] & 0x800), bool(f["flags"] & 0x1000))
        if i.v3 and not (f["metatype"] == 7 and "zoned" in self.incompat):
            on = bool(f["flags2"] & 4)
            one("inode.cowextsize", f["cowextsize"], on and kind == "file", on and kind == "dir")

    def forks(self, i):
        """What xfs_iformat_* tests when an inode is read; extents in a tree are read later."""
        for attr in (False, True):
            form = i.f["aformat" if attr else "format"]
            if attr and not i.f["forkoff"] or not i.mode or not attr and i.type not in ("file", "dir", "symlink"):
                continue
            room = i.asize if attr else i.dsize
            off = i.core + (i.dsize if attr else 0)
            raw = i.buf[off:off + room]
            if form == 1 and attr:
                self.short_attributes(i, raw)
            elif form == 1 and i.type == "dir":
                self.short_folder(i, raw)
            elif form == 1:
                size = i.f["size"]
                self.need("symlink.short", 0 < size <= 1024 and b"\0" not in raw[:size - 1], f"inode {i.ino}: a link of {size} bytes")
            elif form == 2:
                for k in range(i.anextents if attr else i.nextents):
                    self.extent(i, attr, bmbt_rec(raw, 16 * k))
            elif form == 3:
                level, n = be(raw, 0, 2), be(raw, 2, 2)
                count = i.anextents if attr else i.nextents
                self.need("bmap.root", count > room // 16 and n and 4 + 16 * n <= room and count <= i.f["nblocks"] and 0 < level <= self.most["bmap"], f"inode {i.ino}: tree of {count} extents, level {level}, {n} in the root")

    def extent(self, i, attr, rec):
        """xfs_bmap_validate_extent."""
        off, start, n, unwritten = rec
        say = f"inode {i.ino}: extent {off} {start} {n}"
        self.need("extent.offset", n and off + n - 1 <= (1 << 54) - 1 + (1 << 21) - 1, say)
        if i.f["flags"] & 1 and not attr:
            s = self.sb
            shift = s["rgblklog"] if self.metadir and s["rgcount"] else 63
            grp = lambda b: (b >> shift, (b & (1 << shift) - 1) // s["rextsize"])  # noqa: E731
            (g, a), (h, b) = grp(start), grp(start + n - 1)
            most = min(s["rgextents"], s["rextents"] - g * s["rgextents"]) if shift != 63 else s["rextents"]
            self.need("extent.realtime", g == h and g < max(1, s["rgcount"] if shift != 63 else 1) and max(a, b) < most, say)
        else:
            shift = self.sb["agblklog"]
            self.need("extent.place", self.good_fsb(start) and self.good_fsb(start + n - 1) and start >> shift == start + n - 1 >> shift, say)
        self.need("extent.state", not (attr and unwritten), say + " unwritten attributes")

    def walk_bmbt(self, i, fk):
        raw, attr = fk.raw, fk.count == i.anextents and fk.raw is not None and fk.size == i.asize and i.asize and i.buf[i.core + i.dsize:i.core + i.dsize + i.asize] == fk.raw
        level, n, room, need = be(raw, 0, 2), be(raw, 2, 2), (len(raw) - 4) // 16, self.need
        fk.levels, fk.root_recs, seen = level + 1, n, set()
        if not level or n > room:
            raise Bad(f"inode {i.ino}: tree root of level {level} with {n} records")
        head = 72 if self.v5 else 24
        todo = [(be(raw, 4 + room * 8, 8), level - 1)]
        while todo:
            fsb, lev = todo.pop(0)
            need("bmap.pointer", self.good_fsb(fsb), f"inode {i.ino}: tree block {fsb}")
            if fsb in seen:
                raise Bad(f"inode {i.ino}: tree block {fsb} is reached twice")
            seen.add(fsb)
            pos = self.fsb(fsb)
            buf = self.disk.read(pos, self.bs)
            self.head("bmap", buf, pos, i.ino)
            need("bmap.magic", be(buf, 0, 4) == (0x424D4133 if self.v5 else 0x424D4150), f"inode {i.ino}: tree block {fsb} has magic {be(buf, 0, 4):#x}")
            need("bmap.level", be(buf, 4, 2) == lev, f"inode {i.ino}: tree block {fsb} is of level {be(buf, 4, 2)}, not {lev}")
            cnt = be(buf, 6, 2)
            need("bmap.numrecs", cnt <= self.bmap_room and (cnt or not lev), f"inode {i.ino}: tree block {fsb} counts {cnt}")
            for k in (8, 16):   # xfs_btree_visit_blocks: down the first pointers, then along the leaves
                x = be(buf, k, 8)
                need("bmap.sibling", x == NULL64 or x != fsb and self.good_fsb(x), f"inode {i.ino}: tree block {fsb} has a neighbour {x}")
            fk.btree_blocks.append(fsb)
            if lev:
                todo.append((be(buf, head + self.bmap_room * 8, 8), lev - 1))
                continue
            if be(buf, 16, 8) != NULL64:
                todo.append((be(buf, 16, 8), lev))
            fk.leaf_recs.append(cnt)
            need("bmap.count", len(fk.extents) + cnt <= fk.count, f"inode {i.ino}: more extents than its {fk.count}")
            for k in range(cnt):
                rec = bmbt_rec(buf, head + 16 * k)
                self.extent(i, attr, rec)
                fk.extents.append(rec)
        need("bmap.count", len(fk.extents) == fk.count, f"inode {i.ino}: {len(fk.extents)} extents, not {fk.count}")

    # ---- folders
    def short_folder(self, i, raw):
        """xfs_dir2_sf_verify."""
        size, need, v = i.f["size"], self.need, i.ino
        say = lambda what: f"folder {v}: {what}"  # noqa: E731
        need("dir.short", size > 2 and size >= 2 + (8 if raw[1] else 4), say(f"{size} bytes"))
        count, wide = raw[0], raw[1]
        w, pos = 8 if wide else 4, 2 + (8 if wide else 4)
        parent = be(raw, 2, w) & INO56
        need("dir.short-parent", self.good_dir_ino(parent), say(f"parent {parent}"))
        big, off = int(parent > NULL32), (64 if self.v5 else 16) + self.entsize(1) + self.entsize(2)
        for _ in range(count):
            need("dir.short-bounds", pos + 3 < size, say("an entry past the end"))
            n = raw[pos]
            need("dir.namelen", n, say("an empty name"))
            end = pos + 3 + n + bool(self.ftype) + w
            need("dir.short-bounds", end <= size, say("an entry past the end"))
            at, ino = be(raw, pos + 1, 2), be(raw, end - w, w) & INO56
            need("dir.short-offset", at >= off, say(f"offset {at} before {off}"))
            big += ino > NULL32
            need("dir.inumber", self.good_dir_ino(ino), say(f"entry for inode {ino}"))
            off, pos = at + self.entsize(n), end
        need("dir.short-i8count", big == wide, say(f"{wide} wide numbers, not {big}"))
        need("dir.short-size", pos == size, say(f"entries end at {pos}, the folder at {size}"))
        need("dir.short-offset", off + (count + 2) * 8 + 8 <= self.dirblk, say("offsets past a folder block"))

    def folder_block(self, i, fk, dablk, kinds):
        """One block of a folder with its checksum and identity: (kind, bytes, disk position), None in a hole."""
        key = (i.ino, dablk)
        if key in self.blocks_seen:
            return self.blocks_seen[key]
        buf = self.fork_block(fk, dablk, 1 << self.sb["dirblklog"])
        if buf is None:
            return None
        pos = next(self.fsb(b + dablk - o) for o, b, c, _ in fk.extents if o <= dablk < o + c)
        m4, m2 = be(buf, 0, 4), be(buf, 8, 2)
        kind = {0x58444233: "block", 0x58443242: "block", 0x58444433: "data", 0x58443244: "data", 0x58444633: "free", 0x58443246: "free"}.get(m4) or \
            {0x3DF1: "leaf1", 0xD2F1: "leaf1", 0x3DFF: "leafn", 0xD2FF: "leafn", 0x3EBE: "node", 0xFEBE: "node"}.get(m2)
        new = m4 in (0x58444233, 0x58444433, 0x58444633) or m2 in (0x3DF1, 0x3DFF, 0x3EBE)
        self.need("dir.magic", kind in kinds and new == self.v5, f"folder {i.ino}: block {dablk} has magic {m4:#x} {m2:#x}")
        name = {"block": "dir", "data": "dir", "free": "dirfree", "leaf1": "dirleaf", "leafn": "dirleaf", "node": "danode"}.get(kind)
        if name:
            self.head(name, buf, pos, i.ino)
        if kind in ("block", "data"):
            self.folder_data(i, buf, kind, dablk)
        elif kind in ("leaf1", "leafn"):
            self.folder_leaf(i, buf, kind)
        elif kind == "node":
            self.node(i, buf, self.dirblk)
        self.blocks_seen[key] = (kind, buf)
        return self.blocks_seen[key]

    def folder_data(self, i, buf, kind, dablk):
        """__xfs_dir3_data_check."""
        need, size, v5 = self.need, len(buf), self.v5
        say = lambda what: f"folder {i.ino}, block {dablk}: {what}"  # noqa: E731
        start, at = (64, 48) if v5 else (16, 4)
        end, leaf, count, stale = size, [], 0, 0
        if kind == "block":
            count, stale = be(buf, size - 8, 4), be(buf, size - 4, 4)
            need("dir.block-count", count < (size - 8 - start) // 8, say(f"{count} leaf entries"))
            end = size - 8 - 8 * count
            leaf = [(be(buf, end + 8 * k, 4), be(buf, end + 8 * k + 4, 4)) for k in range(count)]
        best = [(be(buf, at + 4 * k, 2), be(buf, at + 4 * k + 2, 2)) for k in range(3)]
        need("dir.bestfree", all(n or not o for o, n in best) and best[0][1] >= best[1][1] >= best[2][1], say(f"best free {best}"))
        seen, pos, last, live, known = {k for k in range(3) if not best[k][1]}, start, False, 0, {(b, a) for a, b in leaf}
        while pos < end:
            need("dir.entry-bounds", pos <= end - 8, say(f"an entry at {pos}"))
            if be(buf, pos, 2) == 0xFFFF:
                n = be(buf, pos + 2, 2)
                need("dir.unused-twice", not last, say(f"two unused regions in a row at {pos}"))
                need("dir.unused-length", n and n % 8 == 0 and pos + n <= end, say(f"an unused region of {n} bytes at {pos}"))
                if not n:
                    raise Bad(say("no way on"))
                need("dir.unused-tag", be(buf, pos + n - 2, 2) == pos, say(f"tag of the unused region at {pos}"))
                k = next((k for k in range(3) if best[k][0] == pos), None)
                need("dir.bestfree", (best[k][1] == n and k not in seen) if k is not None else n <= best[2][1], say(f"the unused region at {pos} against best free {best}"))
                seen.add(k)
                pos, last = pos + n, True
                continue
            n = buf[pos + 8]
            need("dir.namelen", n, say(f"an empty name at {pos}"))
            size_ = self.entsize(n)
            need("dir.entry-bounds", pos + size_ <= end, say(f"an entry of {size_} bytes at {pos}"))
            ino = be(buf, pos, 8)
            need("dir.inumber", self.good_dir_ino(ino), say(f"an entry for inode {ino}"))
            need("dir.entry-tag", be(buf, pos + size_ - 2, 2) == pos, say(f"tag of the entry at {pos}"))
            if kind == "block":
                need("dir.block-leaf", (pos // 8, self.hash(bytes(buf[pos + 9:pos + 9 + n]))) in known, say(f"no leaf entry for the name at {pos}"))
            live, last, pos = live + 1, False, pos + size_
        need("dir.bestfree", {0, 1, 2} <= seen, say(f"best free {best} names what is not unused"))
        if kind == "block":
            hashes = [a for a, _ in leaf]
            need("dir.hash-order", hashes == sorted(hashes), say("the hashes are not in order"))
            gone = sum(not b for _, b in leaf)
            need("dir.block-count", live == count - stale and gone == stale, say(f"{live} names, {count} leaf entries, {stale} stale"))

    def folder_leaf(self, i, buf, kind):
        """xfs_dir3_leaf_check_int."""
        need, at, head = self.need, *((56, 64) if self.v5 else (12, 16))
        n, stale = be(buf, at, 2), be(buf, at + 2, 2)
        say = lambda what: f"folder {i.ino}, leaf: {what}"  # noqa: E731
        bests = be(buf, len(buf) - 4, 4) if kind == "leaf1" else 0
        need("dirleaf.count", n <= (len(buf) - head) // 8 and head + 8 * n <= len(buf) - (4 + 2 * bests if kind == "leaf1" else 0), say(f"{n} entries, {bests} blocks"))
        ents = [(be(buf, head + 8 * k, 4), be(buf, head + 8 * k + 4, 4)) for k in range(n)]
        need("dir.hash-order", all(a[0] <= b[0] for a, b in zip(ents, ents[1:])), say("the hashes are not in order"))
        need("dirleaf.address", kind != "leaf1" or all(b * 8 // len(buf) < bests for _, b in ents), say("an entry past the last block"))
        need("dirleaf.stale", sum(not b for _, b in ents) == stale, say(f"{stale} stale entries"))

    def node(self, i, buf, size):
        """xfs_da3_node_verify."""
        at, head = (56, 64) if self.v5 else (12, 16)
        n, level = be(buf, at, 2), be(buf, at + 2, 2)
        self.need("danode.level", 1 <= level <= 5, f"inode {i.ino}: node of level {level}")
        self.need("danode.count", 1 <= n <= (self.dirblk - head) // 8, f"inode {i.ino}: node of {n} entries")
        return n, level

    def hash(self, name):
        if not self.sb["versionnum"] & 0x4000:
            return da_hash(name)
        h = 0
        for c in name:
            if 0x41 <= c <= 0x5A or 0xC0 <= c <= 0xD6 or 0xD8 <= c <= 0xDE:
                c += 32
            h = c ^ ((h << 7) | (h >> 25)) & NULL32
        return h

    @staticmethod
    def probe(n, at, h):
        """The first entry of a table with that hash, or the next above: the driver's own search, whose answer in a table out of order is its own."""
        p = span = n // 2
        while span > 4:
            span //= 2
            if at(p) == h:
                break
            p += span if at(p) < h else -span
        while p > 0 and at(p) >= h:
            p -= 1
        while p < n and at(p) < h:
            p += 1
        return p

    def descend(self, i, h, first, read, leaves):
        """xfs_da3_node_lookup_int: the leaf blocks that can hold a hash. The caller asks for the next one only when this one's last hash is the one
        it looks for; that next one is found by the nodes above (xfs_da3_path_shift)."""
        path, blk, want = [], first, None
        at, head = (56, 64) if self.v5 else (12, 16)

        def block(b):
            got = read(b)
            if got is None:
                raise Bad(f"inode {i.ino}: hash block {b} is a hole")
            self.need("danode.magic", got[0] == "node" or got[0] in leaves, f"inode {i.ino}: hash block {b} is a {got[0]}")
            return got
        for _ in range(6):
            kind, buf = block(blk)
            if kind in leaves:
                break
            n, level = be(buf, at, 2), be(buf, at + 2, 2)
            self.need("danode.level", level < 5 and want in (None, level), f"inode {i.ino}: node {blk} is of level {level}")
            want = level - 1
            k = min(self.probe(n, lambda x: be(buf, head + 8 * x, 4), h), n - 1)
            path.append([buf, k, n])
            blk = be(buf, head + 8 * k + 4, 4)
            self.need("danode.child", blk != first, f"inode {i.ino}: a node leads back to the root")
        self.need("danode.level", want in (None, 0), f"inode {i.ino}: the leaf comes at level {want}")
        depth = len(path)
        while True:
            yield kind, buf
            while path and path[-1][1] >= path[-1][2] - 1:
                path.pop()
            if not path:
                return
            path[-1][1] += 1
            blk = be(path[-1][0], head + 8 * path[-1][1] + 4, 4)
            while True:
                kind, buf = block(blk)
                if len(path) == depth or kind in leaves:
                    break
                path.append([buf, 0, be(buf, at, 2)])
                blk = be(buf, head + 4, 4)

    def form(self, i, fk):
        """xfs_dir2_format."""
        if fk.format == "local":
            return "short"
        eof, per = max((o + c for o, _, c, _ in fk.extents), default=0), 1 << self.sb["dirblklog"]
        if eof == per:
            self.need("dir.block-size", i.f["size"] == self.dirblk, f"folder {i.ino}: one block and {i.f['size']} bytes")
            return "block"
        return "leaf" if eof == ((1 << 35) >> self.sb["blocklog"]) + per else "node"

    def directory(self, i):
        out = self.listed(i)
        for e in out["entries"]:   # xfs_dir2_namecheck
            self.need("dir.name", b"/" not in e[0] and b"\0" not in e[0], f"folder {i.ino}: the name {e[0]!r}")
        return out

    def listed(self, i):
        fk = i.fork()
        form = self.form(i, fk)
        if form == "short":
            return super().directory(i)
        out, per, leaf_at = {"form": form, "entries": [], "parent": None}, 1 << self.sb["dirblklog"], (1 << 35) >> self.sb["blocklog"]
        for db in sorted({(o + k) // per * per for o, _, c, _ in fk.extents for k in range(0, c) if o + k < leaf_at}):
            got = self.folder_block(i, fk, db, ("block",) if form == "block" else ("data",))
            if got is None:
                raise Bad(f"folder {i.ino}: a hole inside block {db}")
            kind, buf = got
            pos, end = 64 if self.v5 else 16, len(buf) - (8 + 8 * be(buf, len(buf) - 8, 4) if kind == "block" else 0)
            self.dir_data(i, buf, pos, end, db * self.bs, out)
        return out

    def dir_data(self, i, buf, pos, end, base, d):
        d.setdefault("unused", 0)
        super().dir_data(i, buf, pos, end, base, d)

    def lookup(self, i, name):
        """The inode number a lookup of the name gives, None when it finds none (xfs_dir_lookup)."""
        fk = i.fork()
        form = self.form(i, fk)
        if form == "short":
            return next((n for x, n, *_ in super().directory(i)["entries"] if x == name), None)
        h, per, leaf_at = self.hash(name), 1 << self.sb["dirblklog"], (1 << 35) >> self.sb["blocklog"]
        if form == "block":
            kind, buf = self.folder_block(i, fk, 0, ("block",))
            count = be(buf, len(buf) - 8, 4)
            tables = [(buf, len(buf) - 8 - 8 * count, count)]
        else:
            kinds = ("leaf1",) if form == "leaf" else ("node", "leafn")
            read = lambda b: self.folder_block(i, fk, b, kinds)  # noqa: E731
            tables = ((b, 64 if self.v5 else 16, be(b, 56 if self.v5 else 12, 2)) for _, b in self.descend(i, h, leaf_at, read, kinds[-1:]))
        for buf, at, count in tables:
            words = struct.unpack_from(f">{2 * count}I", buf, at)
            lo, hi = 0, count
            while lo < hi:
                mid = (lo + hi) // 2
                lo, hi = (mid + 1, hi) if words[2 * mid] < h else (lo, mid)
            while lo < count and words[2 * lo] == h:
                where = words[2 * lo + 1] * 8
                lo += 1
                if not where:
                    continue
                got = self.folder_block(i, fk, where // self.dirblk * per, ("block", "data"))
                if got is None:
                    raise Bad(f"folder {i.ino}: a leaf entry leads into a hole")
                b, p = got[1], where % self.dirblk
                if b[p + 9:p + 9 + b[p + 8]] == name:
                    return be(b, p, 8)
            if not count or words[2 * count - 2] != h:
                break
        return None

    # ---- attributes
    def short_attributes(self, i, raw):
        """xfs_attr_shortform_verify."""
        need = self.need
        say = lambda what: f"inode {i.ino}, attributes: {what}"  # noqa: E731
        size, pos = be(raw, 0, 2), 4
        need("attr.short-size", 4 <= size <= len(raw), say(f"{size} bytes in a fork of {len(raw)}"))
        for _ in range(raw[2]):
            need("attr.short-bounds", pos + 3 < size, say("an entry past the end"))
            n, v, fl = raw[pos], raw[pos + 1], raw[pos + 2]
            need("attr.namelen", n, say("an empty name"))
            need("attr.short-bounds", pos + 3 + n + v <= size, say("an entry past the end"))
            need("attr.short-flags", not fl & ~0xE and bin(fl & 0xE).count("1") < 2, say(f"flags {fl:#x}"))
            pos += 3 + n + v
        need("attr.short-size", pos == size, say(f"entries end at {pos}, the list at {size}"))

    def attribute_block(self, i, fk, dablk, kinds=("leaf", "node")):
        key = (i.ino, "a", dablk)
        if key in self.blocks_seen:
            return self.blocks_seen[key]
        buf = self.fork_block(fk, dablk, 1)
        if buf is None:
            self.need("attr.hole", False, f"inode {i.ino}: attribute block {dablk} is a hole")
            return "leaf", bytes(self.bs)   # a hole taken for zeros: no attributes
        pos = next(self.fsb(b + dablk - o) for o, b, c, _ in fk.extents if o <= dablk < o + c)
        m = be(buf, 8, 2)
        kind = {0x3BEE: "leaf", 0xFBEE: "leaf", 0x3EBE: "node", 0xFEBE: "node"}.get(m)
        self.need("attr.magic", kind in kinds and (m in (0x3BEE, 0x3EBE)) == self.v5, f"inode {i.ino}: attribute block {dablk} has magic {m:#x}")
        self.head("attr" if kind == "leaf" else "danode", buf, pos, i.ino)
        if kind == "leaf":
            self.attribute_leaf(i, buf)
        elif kind:
            self.node(i, buf, self.bs)
        self.blocks_seen[key] = (kind, buf)
        return self.blocks_seen[key]

    def attribute_leaf(self, i, buf):
        """xfs_attr3_leaf_verify."""
        need, bs, at, head = self.need, self.bs, *((56, 80) if self.v5 else (12, 32))
        say = lambda what: f"inode {i.ino}, attribute leaf: {what}"  # noqa: E731
        n, first, last = be(buf, at, 2), be(buf, at + 4, 2) or bs, 0
        need("attr.firstused", head <= first <= bs and head + 8 * n <= first, say(f"{n} entries, names from {first}"))
        for k in range(n):
            h, idx, fl = be(buf, head + 8 * k, 4), be(buf, head + 8 * k + 4, 2), buf[head + 8 * k + 6]
            need("attr.hash-order", h >= last, say("the hashes are not in order"))
            last = h
            need("attr.nameidx", first <= idx < bs, say(f"a name at {idx}"))
            fixed = 3 if fl & 1 else 9
            need("attr.name-bounds", idx + fixed <= bs, say(f"a name at {idx}"))
            size = buf[idx + fixed - 1]
            need("attr.name-bounds", idx + (fixed + size + (be(buf, idx, 2) if fl & 1 else 0) + 3 & ~3) <= bs, say(f"a name at {idx} runs past the block"))
            need("attr.namelen", size, say("an empty name"))
            need("attr.valueblk", fl & 1 or fl & 0x80 or be(buf, idx, 4), say("a remote value without a place"))
        maps = [(be(buf, at + 8 + 4 * k, 2), be(buf, at + 10 + 4 * k, 2)) for k in range(3)]
        need("attr.freemap", all(not (a | c) & 3 and a + c <= bs and (not c or a >= head + 8 * n) for a, c in maps)
             and not any(a[1] and b[1] and a[0] < b[0] + b[1] and b[0] < a[0] + a[1] for k, a in enumerate(maps) for b in maps[k + 1:]), say(f"free regions {maps}"))

    def attributes(self, i):
        """As Volume.attributes, by the forward pointers of the leaves, with each value read as Linux does; `failed` on an entry whose value cannot be read."""
        fk = i.fork(attr=True)
        if fk is None:
            return None
        if fk.format == "local":
            a = super().attributes(i)
        else:
            a = {"form": "leaf", "entries": [], "fork": fk}
            if not fk.extents:
                return a
            blk, seen, want = 0, set(), None
            if fk.format == "extents" and len(fk.extents) == 1 and fk.extents[0][0] == 0 and fk.extents[0][2] == 1:
                self.attribute_block(i, fk, 0, ("leaf",))
            while True:   # down the first children
                kind, buf = self.attribute_block(i, fk, blk)
                if kind != "node":
                    break
                n, level = self.node(i, buf, self.bs)
                self.need("danode.level", level < 5 and want in (None, level), f"inode {i.ino}: node of level {level}")
                want, blk = level - 1, be(buf, (64 if self.v5 else 16) + 4, 4)
                self.need("danode.child", blk, f"inode {i.ino}: a node leads back to the root")
            self.need("danode.level", want in (None, 0), f"inode {i.ino}: the leaf comes at level {want}")
            while True:   # without the check a chain that comes back to itself has no end
                self.need("attr.chain", blk not in seen, f"inode {i.ino}: the chain of attribute leaves comes back to block {blk}")
                seen.add(blk)
                at, head = (56, 80) if self.v5 else (12, 32)
                for k in range(be(buf, at, 2)):
                    e = head + 8 * k
                    self.attr_leaf_entry(i, fk, buf, be(buf, e + 4, 2), buf[e + 6], a)
                blk = be(buf, 0, 4)
                if not blk:
                    break
                buf = self.attribute_block(i, fk, blk, ("leaf",))[1]
        for e in a["entries"]:
            if e["incomplete"]:
                continue
            fl = e["flags"]
            self.need("attr.name", bin(fl & 0xE).count("1") < 2 and (b"\0" not in e["name"]) and not (fl & 8 and b"/" in e["name"]), f"inode {i.ino}: an attribute with a name that is none, flags {fl:#x}")
        for e in a["entries"]:
            if fk.format != "local" and not e["incomplete"] and not e["flags"] & 8 and "way.hash" not in self.skip and not self.find_attribute(i, fk, e):
                e["failed"] = "not found by its hash"
        return a

    def find_attribute(self, i, fk, e):
        h, at, head = da_hash(e["name"]), *((56, 80) if self.v5 else (12, 32))
        for _, buf in self.descend(i, h, 0, lambda b: self.attribute_block(i, fk, b), ("leaf",)):
            n = be(buf, at, 2)
            for k in range(self.probe(n, lambda x: be(buf, head + 8 * x, 4), h), n):
                p = head + 8 * k
                if be(buf, p, 4) != h:
                    break
                idx, fl = be(buf, p + 4, 2), buf[p + 6]
                off, size = (idx + 3, buf[idx + 2]) if fl & 1 else (idx + 9, buf[idx + 8])
                if fl & 0x8E == e["flags"] & 0x8E and buf[off:off + size] == e["name"]:
                    return True
            if not n or be(buf, head + 8 * n - 8, 4) != h:
                break
        return False

    def attr_leaf_entry(self, i, fk, buf, at, fl, a):
        if fl & 1 or fl & 0x80:
            super().attr_leaf_entry(i, fk, buf, at, fl, a)
            return
        try:
            self.remote_value(i, fk, be(buf, at, 4), be(buf, at + 4, 4))
            super().attr_leaf_entry(i, fk, buf, at, fl, a)
        except Bad as e:
            n, size = buf[at + 8], be(buf, at + 4, 4)
            if "attr.value-hole" in self.skip and "is a hole" in str(e):   # taken for zeros
                a["entries"].append(self.attr(buf[at + 9:at + 9 + n], fl, size, bytes(size), False))
            else:
                a["entries"].append(self.attr(buf[at + 9:at + 9 + n], fl, size, None, False, failed=str(e)))

    def remote_value(self, i, fk, blk, size):
        """xfs_attr3_rmt_read_verify, xfs_attr3_rmt_hdr_ok."""
        self.need("attrrmt.size", size <= 65536, f"inode {i.ino}: a value of {size} bytes")
        if not self.v5:
            return
        done, room = 0, self.bs - 56
        while done < size:
            buf = self.fork_block(fk, blk, 1)
            if buf is None:
                self.need("attr.value-hole", False, f"inode {i.ino}: attribute value block {blk} is a hole")
                return
            pos = next(self.fsb(b + blk - o) for o, b, c, _ in fk.extents if o <= blk < o + c)
            self.need("attrrmt.magic", be(buf, 0, 4) == 0x5841524D, f"inode {i.ino}: value block {blk} has magic {be(buf, 0, 4):#x}")
            self.head("attrrmt", buf, pos, i.ino)
            n = min(size - done, room)
            self.need("attrrmt.place", be(buf, 4, 4) == done and be(buf, 8, 4) == n, f"inode {i.ino}: value block {blk} holds {be(buf, 8, 4)} bytes from {be(buf, 4, 4)}")
            done, blk = done + n, blk + 1

    # ---- links
    def symlink(self, i):
        size, fk = i.f["size"], i.fork()
        self.need("symlink.size", 0 < size <= 1024, f"link {i.ino} of {size} bytes")
        if fk.format == "local":   # a size above the fork, for a reader without that check: the bytes that follow in the inode
            if size <= len(fk.raw):
                return super().symlink(i)
            if i.core + size > len(i.buf):
                raise IndexError("index out of range")
            return bytes(i.buf[i.core:i.core + size]), "local", 0, 0
        out, left = b"", size
        for _, start, n, _ in fk.extents:
            if left <= 0:
                break
            pos, room = self.fsb(start), n * self.bs - (56 if self.v5 else 0)
            buf = self.disk.read(pos, n * self.bs)
            if self.v5:
                self.need("symlink.magic", be(buf, 0, 4) == 0x58534C4D, f"link {i.ino}: magic {be(buf, 0, 4):#x}")
                self.head("symlink", buf, pos, i.ino)
                self.need("symlink.place", be(buf, 4, 4) == len(out) and be(buf, 8, 4) == min(left, room), f"link {i.ino}: {be(buf, 8, 4)} bytes from {be(buf, 4, 4)}")
            held = be(buf, 8, 4) if self.v5 and "way.link" in self.skip else min(left, room)   # another way: as many bytes as the block says
            out += buf[-room:][:held] if self.v5 else buf[:held]
            left = size - len(out)
        self.need("symlink.mapped", left <= 0, f"link {i.ino}: {left} bytes of its target are not mapped")
        return out, "remote", 0, len(fk.extents)


Right.blocks_seen = property(lambda self: self.__dict__.setdefault("_blocks", {}))
# the field table whose identity fields a named structure has
TABLE_OF = {"agf": "agf", "agi": "agi", "inobt": "sblock", "finobt": "sblock", "bmap": "lblock", "dir": "dir3", "dirfree": "dir3", "dirleaf": "da3", "danode": "da3", "attr": "da3",
            "attrrmt": "rmt", "symlink": "symlink"}
MAGIC_OF = {"inobt": (0x49414254, 0x49414233), "finobt": (0x46494254, 0x46494233)}


def acl_of(v, e):
    """The POSIX ACL in an SGI_ACL_* attribute as the driver gives it (xfs_acl_from_disk, posix_acl_to_xattr)."""
    b = e["value"] or b""
    n = be(b, 0, 4) if len(b) >= 4 else -1
    v.need("acl.count", n >= 0 and len(b) == 4 + 12 * n and n <= ((65536 - 4) // 12 if v.v5 else 25), f"an ACL of {len(b)} bytes that counts {n}")
    out = struct.pack("<I", 2)
    for k in range(n):
        tag, who, perm = be(b, 4 + 12 * k, 4), be(b, 8 + 12 * k, 4), be(b, 12 + 12 * k, 2)
        v.need("acl.tag", tag in (1, 2, 4, 8, 16, 32), f"an ACL entry with tag {tag}")
        out += struct.pack("<HHI", tag, perm, who if tag in (2, 8) else NULL32)
    return out


# ---- a mount that reads the log (xfs_log_recover.c and the *_item_recover.c files)
KIND_OF = {0x41423342: "sblock", 0x41423343: "sblock", 0x49414233: "sblock", 0x46494233: "sblock", 0x524D4233: "sblock", 0x52334643: "sblock", 0x424D4133: "lblock", 0x4D415052: "lblock",
           0x52434E54: "lblock", 0x58414746: "agf", 0x5841464C: "agfl", 0x58414749: "agi", 0x58534C4D: "symlink", 0x58444233: "dir3", 0x58444433: "dir3", 0x58444633: "dir3", 0x58465342: "sb"}
DA_KINDS = (0x3DF1, 0x3DFF, 0x3BEE, 0x3EBE)


def swapped(core, lsn):
    """A logged inode core (little-endian) as the disk has it, without di_next_unlinked and the checksum (xfs_log_dinode_to_disk)."""
    out, v3 = bytearray(core), core[4] >= 3
    flags2 = int.from_bytes(core[120:128], "little") if v3 else 0
    for name, (off, size, kind) in INODE.items():
        if kind != "b" or "@" in name or off + size > len(core) or name in ("big_nextents", "nextents", "anextents"):
            continue
        parts = 2 if name in ("atime", "mtime", "ctime", "crtime") and not flags2 & 8 else 1
        for k in range(parts):
            n = size // parts
            out[off + n * k:off + n * (k + 1)] = core[off + n * k:off + n * (k + 1)][::-1]
    for off, size in ((24, 8), (76, 4), (80, 2)) if flags2 & 16 else ((76, 4), (80, 2)):
        out[off:off + size] = core[off:off + size][::-1]
    if v3:
        if not flags2 & 16:
            out[24:32] = bytes(8)
        out[112:120], out[132:144] = lsn.to_bytes(8, "big"), bytes(12)
    else:
        out[24:32] = bytes(6) + core[30:32][::-1]
    return bytes(out)


class Replay:
    """The log's transactions written to the disks: `writes` {disk position: bytes} in order of writing. `pending`: intents without their done item."""

    def __init__(self, v):
        self.v, self.log, self.buffers, self.lsn = v, Log(v), {}, None
        log, need = self.log, v.need
        need("log.head", log.state != "no-record", "no record of the log holds")
        if log.state != "dirty":
            self.pending = []
            return
        need("log.incompat", not v.sb["features_log_incompat"] & ~1, f"unknown features of the log {v.sb['features_log_incompat']:#x}")
        need("log.record", any(r["bno"] == log.tail for r in log.active), f"no record at the tail {log.tail}")
        if not log.active:   # without the check: nothing lies between tail and head
            self.pending = []
            return
        end, (cycle, block) = log.active[-1], divmod(log.active[-1]["tail_lsn"], 1 << 32)
        head, now = log.head, end["cycle"] + (end["bno"] > log.head)
        if log.cycles[-1] == 0:   # a whole record behind it whose cycle is another than its LSN's: Linux takes the cycle from it
            for r in log.records:
                if log.head <= r["bno"] < log.cycle_head and log.record_crc(r) in ("ok", "other"):
                    head, now = r["bno"] + r["hblks"] + r["dblks"], r["cycle"]
                    cycle, block = divmod(r["tail_lsn"], 1 << 32)
        need("log.cycle", now == cycle and head >= block or now == cycle + 1 and head < block, f"head {now}:{head}, tail {cycle}:{block}")   # xlog_clear_stale_blocks
        # an old record that the log was about to overwrite: the tail is the next one (xlog_verify_tail)
        while len(log.active) > 1 and log.active[0]["crc_kind"] == "bad" and (log.active[0]["bno"] - log.head) % log.blocks <= 8 * log.active[-1]["size"] // BB:
            log.active.pop(0)
        for r in log.active:
            say = f"record at {r['bno']}"
            need("log.crc", r["crc_kind"] in ("ok", "other") or r["crc_kind"] == "zero" and not v.v5, f"{say}: checksum")
            need("log.version", r["version"] == (2 if log.v2 else 1), f"{say}: version {r['version']}")
            need("log.length", 0 < r["len"] <= (r["size"] if log.v2 else 32768), f"{say}: {r['len']} bytes in {r['size']}")
            need("log.uuid", r["fmt"] == 1 and r["fs_uuid"] == v.sb["uuid"], f"{say}: UUID or format {r['fmt']}")
        need("log.ops", not any("past the record" in x for x in log.problems), "; ".join(log.problems[:2]))   # a count above the operations that lie there is no error
        open_, started = set(), set()
        for r in log.active:   # xlog_recover_process_ophdr
            for o in log.ops(r)[0]:
                fl, tid = o["flags"], o["tid"]
                need("log.clientid", o["clientid"] in (0x69, 0xAA), f"record at {r['bno']}: an operation of client {o['clientid']:#x}")
                if tid in open_:
                    word = fl & ~0x10 & (~4 if fl & 8 else 0xFF)
                    need("log.opflags", word in (0, 2, 4, 8, 0x20), f"record at {r['bno']}: an operation with flags {fl:#x}")
                    if word in (2, 0x20):
                        open_.discard(tid)
                elif fl & 1:
                    open_.add(tid)
                    if o["len"]:   # Linux leaves out the data of a START
                        started.add(tid)
        cancel = {}
        for t in log.transactions:
            need("log.transaction", not t["regions"] or t.get("magic") == 0x5452414E, f"transaction {t['tid']:#x}: header {t.get('magic', 0):#x}")
            told = sum(len(it["regions"]) for it in t["items"]) + 1
            need("log.item-type", not t["regions"] or told == len(t["regions"]), f"transaction {t['tid']:#x}: no item has the type of region {told}")
            need("log.item-regions", t["items"] or len(t["regions"]) <= (t["tid"] in started), f"transaction {t['tid']:#x}: an item without a region")
            for it in t["items"]:
                need("log.item-type", it["type"] != "iunlink", f"transaction {t['tid']:#x}: an item of type 0x1238, which no driver reads")
                self.intent(it)
                need("log.item", not it.get("short") and it["count"] == len(it["regions"]), f"transaction {t['tid']:#x}: a {it['type']} item of {len(it['regions'])} regions, not {it['count']}")
                if it.get("short") and it["type"] in INTENTS:   # without the check: it reads extents that are not there
                    raise IndexError(f"index out of range: a {it['type']} item of {len(it['regions'][0])} bytes")
                if it.pop("short", None):   # a done item without its number: its intent stays open
                    it["regions"][0] = bytes(it["regions"][0]) + bytes(256)
                    Log.item(it)
                if it["type"] == "buf" and "cancel" in it["flags"]:
                    cancel[it["blkno"], it["len"]] = cancel.get((it["blkno"], it["len"]), 0) + 1
        for t in log.transactions:
            if t["lsn"] != self.lsn:
                self.flush()
                self.lsn = t["lsn"]
            buf = lambda it, f: it["type"] == "buf" and f in it["flags"]  # noqa: E731
            first = [it for it in t["items"] if it["type"] in ("buf", "icreate") and not buf(it, "cancel") and not buf(it, "inode_buf")]
            last = [it for it in reversed(t["items"]) if buf(it, "inode_buf") and not buf(it, "cancel")]
            for it in first + [it for it in t["items"] if it["type"] not in ("buf", "icreate")] + last:
                if it["type"] == "buf" and (it["blkno"], it["len"]) not in cancel:
                    self.buffer(it)
                elif it["type"] == "inode" and (it["blkno"], it["len"]) not in cancel:
                    self.inode(it)
                elif it["type"] == "icreate":
                    self.create(it, cancel)
            for it in t["items"]:
                if buf(it, "cancel") and (it["blkno"], it["len"]) in cancel:
                    cancel[it["blkno"], it["len"]] -= 1
                    if not cancel[it["blkno"], it["len"]]:
                        del cancel[it["blkno"], it["len"]]
        self.flush()
        done = {(it["type"], it["id"]) for t in log.transactions for it in t["items"] if it["type"] in INTENTS.values()}
        self.pending = [it for t in log.transactions for it in t["items"] if it["type"] in INTENTS and (INTENTS[it["type"]], it["id"]) not in done]

    def intent(self, it):
        """The form of an intent (the xlog_recover_*_commit_pass2 functions)."""
        need, b, kind = self.v.need, it["regions"][0], it["type"]
        if kind not in INTENTS:
            return
        say = f"a {kind} item of {len(b)} bytes"
        n = int.from_bytes(b[4:8], "little")
        if kind[:3] == "efi":
            need("log.efi", len(b) in (16 + 16 * n, 16 + 12 * n), f"{say} for {n} extents")
        elif kind[:3] in ("rui", "cui", "bui"):
            need("log." + kind[:3], len(b) == 16 + (16 if kind[0] == "c" else 32) * n and (n == 1 or kind[0] != "b"), f"{say} for {n} extents")
        elif kind == "xmi":
            need("log.xmi", len(b) == 88 and not any(b[4:8]), say)
        elif kind == "attri":
            need("log.attri", len(b) == 40, say)
            _, size, _, _, ino, op, names, length, ns = struct.unpack("<HHIQQIIII", b)
            pptr, old, new = op in (4, 5, 6), names & 0xFFFF if op == 6 else names, names >> 16 if op == 6 else 0
            need("log.attri", op in (1, 2, 3, 4, 5, 6) and ("parent" in self.v.incompat if pptr else self.v.sb["features_log_incompat"] & 1), f"{say}: operation {op:#x}")
            need("log.attri", not ns & ~0x8E and bin(ns & 0xE).count("1") < 2 and bool(ns & 8) >= pptr and self.v.good_ino(ino), f"{say}: filter {ns:#x}, inode {ino}")
            need("log.attri", 0 < old <= 255 and (op != 6 or 0 < new <= 255) and (length == 12 if pptr else length <= (0 if op == 2 else 65536)), f"{say}: lengths {names:#x}, {length}")
            want = [40, *(-(-x // 4) * 4 for x in ((old, new, length, length) if op == 6 else (old, length)) if x)]
            need("log.attri", [len(x) for x in it["regions"]] == want and size == len(want), f"{say}: regions {[len(x) for x in it['regions']]}, not {want}")
            it["names"] = [it["regions"][1][:old], it["regions"][2][:new] if new else None]
            it["values"] = [x[:length] for x in it["regions"][3 if new else 2:]]
            need("log.attri-name", not any(b"\0" in x or ns & 8 and b"/" in x for x in it["names"] if x), f"{say}: the name {it['names']}")
            need("log.attri-value", not ns & 8 or all(len(x) == 12 and self.v.good_dir_ino(be(x, 0, 8)) for x in it["values"]), f"{say}: the parent {it['values']}")

    def finish(self, v):
        """What the driver does with the intents left open, in order (xlog_recover_process_intents), as far as a user sees it: the maps and the attributes."""
        good = lambda ino, start, off, n: v.good_ino(ino) and n and off + n - 1 <= (1 << 54) - 1 and v.good_fsb(start) and v.good_fsb(start + n - 1) and start >> v.sb["agblklog"] == start + n - 1 >> v.sb["agblklog"]  # noqa: E731
        for it in self.pending:
            b, kind = it["regions"][0], it["type"]
            if kind[:3] == "efi":
                n = it["n"]
                step = (len(b) - 16) // n if n else 16
                for k in range(n):
                    start, count = struct.unpack_from("<QI", b, 16 + step * k)
                    v.need("log.efi-extent", kind != "efi" or good(v.sb["rootino"], start, 0, count), f"a free of {count} blocks at {start}")
            elif kind in ("rui", "bui"):
                for k in range(it["n"]):
                    owner, start, off, count, fl = struct.unpack_from("<QQQII", b, 16 + 32 * k)
                    say = f"a {kind} of {count} blocks at {start}, owner {owner}, flags {fl:#x}"
                    if kind == "rui":
                        v.need("log.rui-extent", "rmapbt" in v.ro and good(v.sb["rootino"] if owner >> 63 else owner, start, off, count) and not fl & ~0xE00000FF and 0 < fl & 0xFF < 9, say)
                        continue
                    v.need("log.bui-extent", (good(owner, start, off, count) if not fl & 1 << 29 else v.good_ino(owner)) and not fl & ~0xE00000FF and fl & 0xFF in (1, 2), say)
                    i = v.inode(owner)
                    v.need("log.bui-inode", i.mode and bool(fl & 1 << 29) == (i.f["flags"] & 1 and not fl >> 31), say)
                    v.maps.setdefault(owner, []).append((bool(fl >> 31), fl & 0xFF == 1, (off, start, count, bool(fl & 1 << 30))))
            elif kind == "cui":
                for k in range(it["n"]):
                    start, count, fl = struct.unpack_from("<QII", b, 16 + 16 * k)
                    v.need("log.cui-extent", "reflink" in v.ro and good(v.sb["rootino"], start, 0, count) and not fl & ~0xFF and 0 < fl < 5, f"a cui of {count} blocks at {start}, flags {fl:#x}")
            elif kind == "attri":
                _, _, gen, _, ino, op, _, _, ns = struct.unpack("<HHIQQIIII", b)
                i = v.inode(ino)
                v.need("log.attri-inode", i.mode and (op < 4 or i.f["gen"] == gen), f"an attribute of inode {ino}, which is free or another")
                name, new = it["names"]
                value = (it["values"] or [b""])[-1]
                v.sets.setdefault(ino, []).append((ns & 0xE, name, None if op in (2, 5) else (new or name, value)))
            elif kind == "xmi":
                ino1, ino2, gen1, gen2, off1, off2, count, fl, size1, size2 = struct.unpack_from("<QQIIQQQQQQ", b, 16)
                say = f"an exchange of inodes {ino1} and {ino2}, {count} blocks, flags {fl:#x}"
                v.need("log.xmi-extent", "exchrange" in v.incompat and not fl & ~0x1F and v.good_ino(ino1) and v.good_ino(ino2) and count and max(off1, off2) + count - 1 <= (1 << 54) - 1 and not (fl & 2 and (size1 | size2) >> 63), say)
                a, c = v.inode(ino1), v.inode(ino2)
                v.need("log.xmi-inode", a.mode and c.mode and (a.f["gen"], c.f["gen"]) == (gen1, gen2), say)
                part = []
                for ino, off in ((ino1, off1), (ino2, off2)):
                    v.inodes.pop(ino, None)
                    fk = v.inode(ino).fork(bool(fl & 1))
                    part.append([(max(o, off) - off, s + max(o, off) - o, min(o + c, off + count) - max(o, off), u) for o, s, c, u in fk.extents if o < off + count and o + c > off])
                for ino, off, new in ((ino1, off1, part[1]), (ino2, off2, part[0])):
                    v.maps.setdefault(ino, []).append((bool(fl & 1), False, (off, 0, count, False)))
                    v.maps[ino] += [(bool(fl & 1), True, (off + o, s, c, u)) for o, s, c, u in new]
                if fl & 2:
                    v.sizes.update({ino1: size1, ino2: size2})

    def get(self, blkno, blocks):
        """The buffer of these blocks, with what lies in buffers of another size put back first."""
        key = (blkno, blocks)
        if key not in self.buffers:
            if any(a < blkno + blocks and blkno < a + n for a, n in self.buffers):
                self.flush()
            self.v.need("log.place", 0 <= blkno and blkno * BB + blocks * BB <= self.v.disk.size, f"a logged buffer at {blkno}")
            self.buffers[key] = [bytearray(self.v.disk.read(blkno * BB, blocks * BB)), False]
        return self.buffers[key]

    def flush(self):
        """Write the buffers: the LSN and the checksum of each version 5 block are set as the driver's write verifiers do."""
        for (blkno, _), (b, stamp) in self.buffers.items():
            if stamp and self.v.v5:
                kind = KIND_OF.get(be(b, 0, 4)) or ("da3" if be(b, 8, 2) in DA_KINDS else None)
                if kind:
                    at = 240 if kind == "sb" else LSN_AT[kind]
                    b[at:at + 8] = self.lsn.to_bytes(8, "big")
                    b[CRC_AT[kind]:CRC_AT[kind] + 4] = checksum(b, CRC_AT[kind]).to_bytes(4, "little")
                elif be(b, 0, 4) == 0x5841524D:   # values: a header in each block
                    for k in range(0, len(b), self.v.bs):
                        part = b[k:k + self.v.bs]
                        part[12:16] = checksum(part, 12).to_bytes(4, "little")
                        b[k:k + self.v.bs] = part
            self.v.disk.f.seek(blkno * BB)
            self.v.disk.f.write(b)
        self.v.disk.f.flush()
        self.buffers = {}

    def newer(self, b):
        """The buffer on disk is as new as the transaction (xlog_recover_get_buf_lsn)."""
        v = self.v
        if not v.v5:
            return False
        kind = KIND_OF.get(be(b, 0, 4)) or ("da3" if be(b, 8, 2) in DA_KINDS else None)
        if not kind:
            return False
        lsn = be(b, 240 if kind == "sb" else LSN_AT[kind], 8)
        uuid = get(SB, b, "meta_uuid" if "meta_uuid" in v.incompat else "uuid") if kind == "sb" else get(TABLES[kind], b, "uuid")
        return lsn not in (0, NULL64) and uuid == v.meta_uuid and lsn >= self.lsn

    def buffer(self, it):
        if set(it["flags"]) & {"udquot_buf", "pdquot_buf", "gdquot_buf"}:
            return   # without quota these are left out, and no reader of files sees them
        cell = self.get(it["blkno"], it["len"])
        b = cell[0]
        if self.newer(b):
            return
        runs, i = [], 1
        for x in it["bits"]:
            if runs and runs[-1][0] + runs[-1][1] == x:
                runs[-1][1] += 1
            else:
                runs.append([x, 1])
        if len(runs) + 1 < it["count"]:   # an older driver logs a run in one region for each page
            whole, runs, sizes = runs, [], [len(x) // 128 for x in it["regions"][1:]]
            for x, n in whole:
                while n and sizes:
                    k = min(n, sizes.pop(0))
                    runs.append([x, k])
                    x, n = x + k, n - k
        self.v.need("log.bitmap", len(runs) + 1 == it["count"] and all((x + n) * 128 <= len(b) for x, n in runs), f"a buffer item at {it['blkno']}: {len(runs)} runs in {it['count']} regions")
        for (x, n), data in zip(runs, it["regions"][1:]):
            if "inode_buf" in it["flags"]:
                for at in range(96, len(b), self.v.isize):
                    if x * 128 <= at < (x + n) * 128:
                        word = data[at - x * 128:at - x * 128 + 4]
                        self.v.need("log.next-unlinked", any(word), "a logged unlinked pointer of zero")
                        b[at:at + 4] = word
                        self.seal(b, at - 96)
            else:
                data = data[:n * 128]
                b[x * 128:x * 128 + len(data)] = data
            i += 1
        cell[1] = "inode_buf" not in it["flags"]
        if it["blkno"] == 0:   # the driver takes the superblock at once, as the size of the volume may grow
            old, self.v.sb = self.v.sb, fields(SB, bytes(b))
            self.v.need("log.shrunk", self.v.sb["agcount"] and self.v.sb["agcount"] >= old["agcount"] and self.v.sb["rgcount"] >= old["rgcount"],
                        f"the logged superblock has {self.v.sb['agcount']} groups for {old['agcount']}")

    def seal(self, b, at):
        """The checksum of one inode in a buffer."""
        if b[at + 4] >= 3:
            one = b[at:at + self.v.isize]
            b[at + 100:at + 104] = checksum(one, 100).to_bytes(4, "little")

    def inode(self, it):
        v, need, say = self.v, self.v.need, f"logged inode {it.get('ino')}"
        need("log.inode-form", len(it["regions"][0]) in (52, 56), f"{say}: a head of {len(it['regions'][0])} bytes")
        b = self.get(it["blkno"], it["len"])[0]
        at, core = it["boffset"], it["regions"][1]
        need("log.inode-magic", b[at:at + 2] == b"IN" and core[:2] == b"NI", say + ": magic")
        lsn = be(b, at + 112, 8) if b[at + 4] >= 3 else 0
        if lsn not in (0, NULL64) and lsn > self.lsn:
            return
        if not v.v5:
            mine, old = int.from_bytes(core[30:32], "little"), be(b, at + 30, 2)
            if mine < old and not (old == 0xFFFF and mine < 0x7FFF):
                return
            core = core[:30] + bytes(2) + core[32:]
        disk = swapped(core[:176 if v.v5 else 96], self.lsn)
        d = fields(INODE, disk + bytes(v.isize - len(disk)))
        kind, big = d["mode"] >> 12, v.v5 and d["flags2"] & 16
        n = (d["big_nextents"] + d["big_anextents"]) if big else d["nextents"] + d["anextents"]
        need("log.inode-format", kind not in (8, 4) or d["format"] in ((2, 3, 5) if kind == 8 else (1, 2, 3)), f"{say}: format {d['format']}")
        need("log.inode-size", len(core) <= (176 if v.v5 else 96), f"{say}: {len(core)} bytes")
        need("log.inode-extents", n <= d["nblocks"] and (not big or "nrext64" in v.incompat), f"{say}: {n} extents in {d['nblocks']} blocks")
        b[at:at + 96] = disk[:96]
        if v.v5:
            b[at + 104:at + 176] = disk[104:176]
        start = at + (176 if d["version"] >= 3 else 100)
        room = v.isize - (start - at)
        split = d["forkoff"] * 8 or room
        rest, f = list(it["regions"][2:]), it["fields"]
        if "dev" in f:
            b[start:start + 4] = it["rdev"].to_bytes(4, "big")
        for names, where, size in ((("ddata", "dext", "dbroot"), start, split), (("adata", "aext", "abroot"), start + split, room - split)):
            on = [x for x in names if x in f]
            if not on or not rest:
                continue
            data = rest.pop(0)
            if on[0].endswith("broot"):
                data = self.root(data, size)
            need("log.fork", len(data) <= size, f"{say}: {len(data)} bytes for a fork of {size}")
            b[where:where + len(data)] = data
        if {"adata", "aext", "abroot"} & set(f):
            need("log.inode-fields", len({"adata", "aext", "abroot"} & set(f)) == 1, f"{say}: more than one form of the attribute fork is logged")
        self.seal(b, at)
        after = Inode(v, it["ino"], bytes(b[at:at + v.isize]))
        after.crc_ok = True
        v.verify_inode(after)
        need("log.owner-change", not {"downer", "aowner"} & set(f), f"{say}: a change of the owner, which this reader does not make")

    def root(self, data, size):
        """A logged tree root (the form in memory) as the inode has it (xfs_bmbt_to_bmdr)."""
        head, n = 72 if self.v.v5 else 24, be(data, 6, 2)
        a, c = (len(data) - head) // 16, (size - 4) // 16
        out = bytearray(4 + 16 * c)
        out[:4] = data[4:8]
        out[4:4 + 8 * n] = data[head:head + 8 * n]
        out[4 + 8 * c:4 + 8 * c + 8 * n] = data[head + 8 * a:head + 8 * a + 8 * n]
        return bytes(out)

    def create(self, it, cancel):
        v, s = self.v, self.v.sb
        ag = be(it["regions"][0], 4, 4)
        bno, count, size, length = it["agbno"], it["icount"], it["isize"], it["length"]
        v.need("log.icreate", ag < s["agcount"] and 0 < bno < s["agblocks"] and size == v.isize and count and 0 < length < s["agblocks"] and count >> s["inopblog"] == length, f"new inodes at {ag}/{bno}: {count} of {size} bytes in {length} blocks")
        per = max(1, v.cluster >> s["blocklog"])
        places = [((ag * s["agblocks"] + bno + k) * v.bs // BB, per * v.bs // BB) for k in range(0, length, per)]
        if any(p in cancel for p in places):
            return
        ino = (ag << s["agblklog"] + s["inopblog"]) + (bno << s["inopblog"])
        for p in places:
            b = self.get(*p)[0]
            for at in range(0, len(b), size):
                one = bytearray(size)
                one[:2], one[4], one[92:96], one[96:100] = b"IN", 3 if v.v5 else 2, it["gen"].to_bytes(4, "big"), b"\xff" * 4
                if v.v5:
                    one[152:160], one[160:176] = ino.to_bytes(8, "big"), bytes.fromhex(v.meta_uuid.replace("-", ""))
                b[at:at + size] = one
                self.seal(b, at)
                ino += 1


class Recovered(Right):
    """The volume after the driver has read its log."""

    def __init__(self, *disks, skip=()):
        self.maps, self.sets, self.sizes = {}, {}, {}
        super().__init__(*disks, recovery=True, skip=skip)

    def rt_super(self):
        """The driver compares it before it reads the log, and writes it anew when the log holds the superblock (xfs_update_rtsb)."""

    def inode(self, ino):
        new = ino not in self.inodes
        i = super().inode(ino)
        i.f["size"] = self.sizes.get(ino, i.f["size"])
        if new and ino in self.maps:
            plain = i.fork

            def fork(attr=False):
                fk = plain(attr)
                for of_attr, add, (off, start, n, unwritten) in self.maps[ino]:
                    if fk is None or of_attr != attr:
                        continue
                    out = []
                    for o, s, c, u in fk.extents:   # what lies outside the range stays
                        if o < off:
                            out.append((o, s, min(c, off - o), u))
                        if o + c > off + n:
                            k = max(0, off + n - o)
                            out.append((o + k, s + k, c - k, u))
                    fk.extents = sorted(out + [(off, start, n, unwritten)] if add else out)
                return fk
            i.fork = fork
        return i

    def attributes(self, i):
        a = super().attributes(i)
        for ns, name, new in self.sets.get(i.ino, ()):
            a = a or {"form": "short", "entries": []}
            a["entries"] = [e for e in a["entries"] if (e["flags"] & 0xE, e["name"]) != (ns, name)]
            if new:
                a["entries"].append(self.attr(new[0], ns, len(new[1]), new[1], True))
        return a


def recovered(*disks, skip=()):
    """The volume as a mount that reads the log has it. The data disk is written: give a copy."""
    v = Right(*disks, recovery=True, skip=skip, mount=False)
    v.disk.f.close()
    v.disk.f = open(disks[0], "r+b")
    v.rt_super()
    r = Replay(v)
    v.disk.f.close()
    out = Recovered(*disks, skip=skip)
    r.finish(out)
    out.inodes = {}
    out.passed |= v.passed
    return out
