"""The mistakes of careless readers for wrongreaders.py. Each is a function that changes a fresh copy `x` of the module exfatread.py; its docstring is the mistake.
OF says which mistake each case has, for all its images or for one (`<image> <case>`); an entry `judged: why` stands where no reader of this kind can be named."""
import struct
import unicodedata

ALL = {}


class Endless(Exception):
    """The reader never ends."""


def mistake(f):
    ALL[f.__name__.replace("_", "-")] = f
    return f


# ---- how to change the module

def after(x, cls, name, change):
    """change(self, result, *arguments) gives the result of the method."""
    old = getattr(getattr(x, cls), name)
    setattr(getattr(x, cls), name, lambda self, *a, **k: change(self, old(self, *a, **k), *a, **k))


def before(x, cls, name, change):
    """change(self, *arguments) gives the arguments."""
    old = getattr(getattr(x, cls), name)
    setattr(getattr(x, cls), name, lambda self, *a, **k: old(self, *change(self, *a), **k))


def made(x, cls, change):
    """change(object) after it was made."""
    old = getattr(x, cls).__init__

    def init(self, *a, **k):
        old(self, *a, **k)
        change(self)
    getattr(x, cls).__init__ = init


def region(x, change):
    """change(region) sets fields after the boot sector was judged."""
    made(x, "Region", change)


def refuse(x, when):
    """when(vol) is the reader's own reason to refuse the volume."""
    after(x, "Reader", "refuses", lambda r, why: why or ("the reader's own test" if when(r.v) else None))


def unchecked(x, rule):
    """A reader without the test of one boot field."""
    after(x, "Region", "fields", lambda r, out: [f for f in out if f[0] != rule])


def admit(x, *words):
    """A reader that does not refuse for these reasons."""
    after(x, "Reader", "refuses", lambda r, why: None if why and any(w in why for w in words) else why)


def sets(x, change):
    """change(set) after it was read."""
    made(x, "Set", change)


def entries(x, change):
    """change(folder) after its entries were read and before they are taken for sets."""
    made(x, "Folder", change)


def dropped(s):
    s.fault = "dropped"


def fails(x, when):
    """The whole directory fails when one of its sets is like this."""
    def children(r, out, folder):
        if any(when(s) for s in folder.sets):
            raise x.Fault("EIO")
        return out
    after(x, "Reader", "children", children)


def system(x, change):
    """What the reader takes the root's system entries from: change(root) says how many entries it looks at. The first pass over the root is the one for them."""
    old = x.Folder.live

    def live(f):
        first, f.passes = not getattr(f, "passes", 0), getattr(f, "passes", 0) + 1
        return range(min(len(old(f)), change(f))) if first and f.up is None else old(f)
    x.Folder.live = live


def fat_entries(v):
    b = v.at(v.fat_place(2), 4 * v.boot.count)
    return struct.unpack(f"<{len(b) // 4}I", b)


def retype(f, k, t):
    f.entries[k] = bytes([t]) + f.entries[k][1:]


# ---- the boot region

def skips(rule):
    def f(x):
        unchecked(x, rule)
    f.__doc__ = f"does not test the field of {rule}"
    ALL["no-test-of-" + rule.lower()] = f


BOOT = ("BOOT-001", "BOOT-002", "BOOT-003", "BOOT-004", "BOOT-005", "BOOT-006", "BOOT-007", "BOOT-008", "BOOT-010", "BOOT-011", "BOOT-012", "BOOT-014")
for _r in BOOT:
    skips(_r)


@mistake
def root_outside_the_heap(x):
    """computes a place from any root cluster"""
    unchecked(x, "BOOT-009")
    after(x, "Vol", "inside", lambda v, ok, c: ok or c == v.boot.root)
    made(x, "Vol", lambda v: None if v.folders else v.open())


@mistake
def sector_512(x):
    """takes every sector as 512 bytes, and tests nothing"""
    def f(r):
        r.bss, r.sum_ok, r.forbidden = 9, True, []
    region(x, f)


@mistake
def cluster_64k(x):
    """refuses clusters above 64 KiB"""
    refuse(x, lambda v: v.cluster > 65536)


@mistake
def partition_offset_added(x):
    """adds PartitionOffset to the volume's places"""
    region(x, lambda r: setattr(r, "heap", r.heap + r.partition))


@mistake
def place_32_bits(x):
    """keeps a byte's place in 32 bits"""
    after(x, "Vol", "place", lambda v, o, c: o & 0xFFFFFFFF)


@mistake
def sector_32_bits(x):
    """keeps a sector's number in 32 bits"""
    after(x, "Vol", "place", lambda v, o, c: (o >> v.boot.bss & 0xFFFFFFFF) << v.boot.bss)


@mistake
def count_from_fat_length(x):
    """takes the number of clusters from FatLength"""
    region(x, lambda r: setattr(r, "count", (r.fat_length << r.bss) // 4 - 2))


@mistake
def fat_at_24(x):
    """takes the FAT at sector 24"""
    region(x, lambda r: setattr(r, "fat_offset", 24))


@mistake
def heap_after_fat(x):
    """takes the cluster heap right behind the FATs"""
    region(x, lambda r: setattr(r, "heap", r.fat_offset + r.fat_length * r.fats))


@mistake
def root_at_5(x):
    """takes the root right behind the up-case table"""
    region(x, lambda r: setattr(r, "root", 5))


@mistake
def serial_swapped(x):
    """reads the serial number in the other byte order"""
    region(x, lambda r: setattr(r, "serial", int.from_bytes(r.serial.to_bytes(4, "little"), "big")))


@mistake
def partition_table_seen(x):
    """takes a boot sector with a partition table in its boot code for a partitioned disk"""
    refuse(x, lambda v: v.main.sector[446] in (0, 0x80) and v.main.sector[450])


@mistake
def small_refused(x):
    """refuses a volume of 1 MiB"""
    refuse(x, lambda v: v.boot.length << v.boot.bss <= 1 << 20)


@mistake
def heap_rounded(x):
    """rounds the heap's place down to a whole cluster"""
    region(x, lambda r: setattr(r, "heap", r.heap >> r.spcs << r.spcs))


@mistake
def revision_whole(x):
    """wants revision 1.00"""
    refuse(x, lambda v: v.boot.revision != 0x100)


@mistake
def two_fats_refused(x):
    """refuses two FATs"""
    refuse(x, lambda v: v.boot.fats != 1)


@mistake
def first_fat_always(x):
    """never looks at ActiveFat"""
    region(x, lambda r: setattr(r, "flags", r.flags & ~1))


@mistake
def active_fat_with_one(x):
    """takes the second FAT where there is one FAT"""
    after(x, "Vol", "fat_place", lambda v, o, c, fat=None: o + ((v.main.flags & 1) * v.boot.fat_length << v.boot.bss) if v.boot.fats == 1 else o)


@mistake
def dirty_refused(x):
    """refuses a dirty volume"""
    refuse(x, lambda v: v.main.flags & 2)


@mistake
def media_failure_refused(x):
    """refuses a volume with MediaFailure"""
    refuse(x, lambda v: v.main.flags & 4)


@mistake
def flags_whole(x):
    """compares the whole flag word with zero"""
    refuse(x, lambda v: v.main.flags)


@mistake
def percent_in_checksum(x):
    """takes PercentInUse into the boot checksum"""
    refuse(x, lambda v: x.sum32(v.main.raw[:11 * v.main.ss], 0, (106, 107)) != v.main.words[0])


@mistake
def regions_compared_whole(x):
    """compares the two boot sectors byte for byte"""
    refuse(x, lambda v: v.main.sector != v.backup.sector)


@mistake
def oem_not_in_checksum(x):
    """leaves the OEM and the reserved sector out of the boot checksum"""
    def f(v):
        s, n = v.main.raw, v.main.ss
        return x.sum32(s[:9 * n] + bytes(2 * n), 0, (106, 107, 112)) != v.main.words[0]
    refuse(x, f)


@mistake
def no_boot_checksum(x):
    """never tests the boot checksum"""
    region(x, lambda r: setattr(r, "sum_ok", True))


@mistake
def first_checksum_word(x):
    """compares the first word of the checksum sector only"""
    region(x, lambda r: setattr(r, "sum_ok", r.words[0] == r.sum))


@mistake
def no_backup_region(x):
    """never looks for the backup boot region"""
    refuse(x, lambda v: not v.main.sound)


@mistake
def extended_signature_wanted(x):
    """refuses for a wrong ExtendedBootSignature"""
    refuse(x, lambda v: v.main.extended)


@mistake
def both_regions_wanted(x):
    """wants both boot regions sound"""
    refuse(x, lambda v: not (v.main.sound and v.backup.sound))


# ---- the FAT and the clusters

def file_flags(x, change):
    """change(flags) gives the flags by which the allocation of files and directories is followed."""
    before(x, "Vol", "space", lambda v, first, flags, size: (first, change(flags), size))


@mistake
def always_in_one_piece(x):
    """reads every file as one run"""
    file_flags(x, lambda flags: flags | 2)


@mistake
def always_by_fat(x):
    """follows the FAT though NoFatChain is set"""
    file_flags(x, lambda flags: flags & ~2)


@mistake
def ascending_chains(x):
    """ends a chain with an error where it goes back"""
    def f(v, out, *a):
        runs = out[0]
        k = next((k for k in range(1, len(runs)) if runs[k][0] < runs[k - 1][0]), None)
        return (runs[:k], "value") if k else out
    after(x, "Vol", "chain", f)


@mistake
def last_clusters_outside(x):
    """takes a cluster number at ClusterCount or above as outside"""
    old = x.Reader.pieces

    def pieces(r, s):
        if any(a + n - 1 >= r.v.boot.count for a, n in s.runs):
            raise x.Fault("EIO")
        return old(r, s)
    x.Reader.pieces = pieces


@mistake
def cluster_28_bits(x):
    """keeps 28 bits of a cluster number, as of FAT32"""
    after(x, "Vol", "fat", lambda v, n, *a: n if n >= x.BAD else n & 0x0FFFFFFF)
    before(x, "Vol", "space", lambda v, first, flags, size: (first & 0x0FFFFFFF, flags, size))


@mistake
def bad_cluster_refused(x):
    """refuses a FAT that marks a cluster as bad"""
    refuse(x, lambda v: v.boot.count < 1 << 20 and x.BAD in fat_entries(v))


@mistake
def one_fat_sector(x):
    """keeps to the FAT sector of a chain's first cluster"""
    old = x.Vol.chain

    def chain(v, first, most=None):
        n, keep = 1 << v.boot.bss - 2, x.Vol.fat
        x.Vol.fat = lambda v, c, fat=None: keep(v, first // n * n + c % n)
        try:
            return old(v, first, most)
        finally:
            x.Vol.fat = keep
    x.Vol.chain = chain


@mistake
def size_from_chain(x):
    """takes a file's size from the length of its chain"""
    def f(s):
        if s.stream is not None and not s.is_dir and not s.flags & 2 and s.vol.inside(s.first):
            n = sum(k for _, k in s.vol.chain(s.first)[0]) * s.vol.cluster
            s.size, s.valid = n, n if s.valid == s.size else s.valid
    sets(x, f)


@mistake
def fat_media_byte(x):
    """tests the media byte of FatEntry[0]"""
    refuse(x, lambda v: v.at(v.fat_place(0), 1) != b"\xf8")


@mistake
def fat_entries_tested(x):
    """tests FatEntry[0] and FatEntry[1]"""
    refuse(x, lambda v: v.fat(0) != 0xFFFFFFF8 or v.fat(1) != x.EOC)


@mistake
def fat_place_32_bits(x):
    """keeps the place of a FAT entry within the FAT in 32 bits"""
    after(x, "Vol", "fat_place", lambda v, o, c, fat=None: o - 4 * c + (4 * c & 0xFFFFFFFF))


@mistake
def end_mark_only(x):
    """takes FFFFFFFFh alone as the end of a chain"""
    after(x, "Vol", "chain", lambda v, out, *a: (out[0], "value") if out[1] == "mark" else out)


@mistake
def chain_end_is_enough(x):
    """ends a file where its chain ends, with no error"""
    old = x.Reader.pieces

    def f(r, s):
        try:
            return old(r, s)
        except x.Fault:
            out, left = [], min(s.valid, s.size)
            for a, n in s.runs:
                if left > 0:
                    out.append((r.v.place(a), min(left, n * r.v.cluster)))
                left -= n * r.v.cluster
            return out
    x.Reader.pieces = f


@mistake
def loops_followed(x):
    """follows a chain to its end mark with no bound"""
    def f(v, out, *a):
        if out[1] == "loop":
            raise Endless
        return out
    after(x, "Vol", "chain", f)


@mistake
def links_past_the_heap(x):
    """rejects 0, 1 and FFFFFFF7h and above only"""
    after(x, "Vol", "inside", lambda v, ok, c: 2 <= c < x.BAD)


@mistake
def bad_link_ends_root(x):
    """takes an invalid link as the end of the root"""
    after(x, "Vol", "open", lambda v, _: setattr(v, "root_why", None))


@mistake
def bad_is_an_end(x):
    """takes every value from FFFFFFF7h up as the end of a chain"""
    chain_end_is_enough(x)
    after(x, "Vol", "chain", lambda v, out, *a: (out[0], "end") if out[1] == "bad" else out)


@mistake
def first_cluster_untested(x):
    """computes a place from any FirstCluster"""
    old = x.Vol.space
    x.Vol.space = lambda v, first, flags, size: ([(first, v.clusters(size))], "run") if size and not v.inside(first) else old(v, first, flags, size)


@mistake
def run_past_the_heap(x):
    """reads a run past the end of the cluster heap"""
    old = x.Vol.space
    x.Vol.space = lambda v, first, flags, size: ([(first, v.clusters(size))], "run") if flags & 2 and size else old(v, first, flags, size)


@mistake
def clusters_once(x):
    """keeps one set of visited clusters for the volume, and fails the second user"""
    old = x.Vol.scan

    def scan(v, *a):
        old(v, *a)
        seen = set()
        for s in v.sets():
            if s.stream is None or s.fault:
                continue
            mine = {c for a, n in s.runs for c in range(a, a + min(n, 1 << 16))}
            if mine & seen:
                s.how, s.runs, s.have = "value", [], 0
                if s.is_dir:
                    s.failed = True
            seen |= mine
    x.Vol.scan = scan
    folder_of = x.Reader.folder_of

    def f(r, s):
        if getattr(s, "failed", False):
            raise x.Fault("EIO")
        return folder_of(r, s)
    x.Reader.folder_of = f


# ---- the bitmap

def free(x, count):
    """count(vol, right) gives the free clusters."""
    made(x, "Reader", lambda r: setattr(r, "free", count(r.v, r.free)) if not r.why else None)


@mistake
def free_from_percent(x):
    """takes the free space from PercentInUse"""
    def f(v, right):
        n = v.boot.count
        return right if v.boot.percent > 100 or v.boot.percent == (n - right) * 100 // n else n - n * v.boot.percent // 100
    free(x, f)


@mistake
def percent_255_counted(x):
    """takes a PercentInUse of FFh as a percentage"""
    free(x, lambda v, right: right if v.boot.percent <= 100 else v.boot.count - v.boot.count * v.boot.percent // 100)


@mistake
def free_from_fat(x):
    """counts the zero entries of the FAT as free"""
    free(x, lambda v, n: fat_entries(v).count(0) if v.boot.count < 1 << 20 else n)


@mistake
def whole_bitmap_bytes(x):
    """counts the unused bits of the bitmap's last byte"""
    free(x, lambda v, n: n - (v.bit_bytes(v.boot.count // 8, 1)[0] >> v.boot.count % 8).bit_count() if v.boot.count % 8 else n)


@mistake
def exact_bitmap_size(x):
    """wants DataLength of the bitmap exact"""
    refuse(x, lambda v: v.bitmap and v.bit_size != v.bit_need)


def bitmap_runs(x, change):
    after(x, "Vol", "open", lambda v, _: setattr(v, "bit_runs", change(v)) if v.bitmap and v.bit_runs else None)


@mistake
def first_bitmap_cluster(x):
    """reads the first cluster of the bitmap only"""
    bitmap_runs(x, lambda v: v.cut(v.bit_runs, 1))


@mistake
def bitmap_in_one_piece(x):
    """reads the bitmap as one run"""
    bitmap_runs(x, lambda v: [(v.bit_first, v.clusters(v.bit_size))])


@mistake
def bitmap_at_2(x):
    """takes the bitmap at cluster 2"""
    bitmap_runs(x, lambda v: [(2, v.clusters(v.bit_size))])


@mistake
def bitmap_flags_whole(x):
    """compares the whole flags byte of the bitmap entry with zero"""
    refuse(x, lambda v: v.bitmap and v.bitmap[1][1] & 0xFE)


@mistake
def bitmap_unchecked(x):
    """opens the volume whatever its bitmap is"""
    admit(x, "no allocation bitmap")
    old = x.Vol.used

    def used(v):
        if v.bitmap and not v.bit_runs:
            v.bit_runs = [(v.bit_first, v.clusters(v.bit_size))]
        return old(v) if v.bitmap else 0
    x.Vol.used = used


@mistake
def clear_bit_is_free(x):
    """fails a file with a cluster whose bit is clear"""
    old = x.Reader.pieces

    def pieces(r, s):
        if any(r.v.marked(a, n) is not None for a, n in s.runs):
            raise x.Fault("EIO")
        return old(r, s)
    x.Reader.pieces = pieces


@mistake
def root_bit_tested(x):
    """refuses the volume when the bit of the root's cluster is clear"""
    refuse(x, lambda v: v.marked(v.boot.root, 1) is not None)


@mistake
def bitmap_by_chain(x):
    """refuses a bitmap whose chain ends before its length"""
    refuse(x, lambda v: v.bit_how == "short")


# ---- directories

def no_end_test(x):
    """A directory without an end marker is as good as one with it."""
    x.Reader.children = lambda r, folder: [s for s in folder.sets if not s.fault and s.listed]


def folder_runs(x, change):
    """change(vol, runs, folder above) gives the runs that are read."""
    old = x.Folder.__init__

    def init(f, vol, path, runs, limit, spot=None, up=None):
        old(f, vol, path, change(vol, runs, up), limit + 8, spot, up)
    x.Folder.__init__ = init
    no_end_test(x)


@mistake
def past_the_length(x):
    """reads a directory on past DataLength to a 00h entry"""
    folder_runs(x, lambda v, runs, up: [*runs[:-1], (runs[-1][0], runs[-1][1] + 8)] if up is not None and runs else runs)


@mistake
def first_directory_cluster(x):
    """reads the first cluster of a directory below the root only"""
    folder_runs(x, lambda v, runs, up: v.cut(runs, 1) if up is not None else runs)


@mistake
def first_root_cluster(x):
    """reads the first cluster of the root only"""
    folder_runs(x, lambda v, runs, up: v.cut(runs, 1) if up is None else runs)


@mistake
def two_dot_entries(x):
    """skips the first two sets of a directory below the root"""
    after(x, "Reader", "children", lambda r, out, f: out[2:] if f.up is not None else out)


@mistake
def empty_directory_fails(x):
    """fails a directory of DataLength 0"""
    def f(r, out, s):
        if s.is_dir and not s.size:
            raise x.Fault("EIO")
        return out
    after(x, "Reader", "folder_of", f)


@mistake
def directories_by_fat(x):
    """follows the FAT for a directory with NoFatChain"""
    no_end_test(x)

    def f(s):
        if s.stream is not None and s.is_dir:
            s.flags &= ~2
    sets(x, f)


@mistake
def path_260(x):
    """leaves out what has a path of more than 260 characters"""
    old = x.Reader.walk
    x.Reader.walk = lambda r: ((p, s, e) for p, s, e in old(r) if len(p) <= 260)


@mistake
def entries_65536(x):
    """stops at 65536 directory entries"""
    old = x.Folder.live
    x.Folder.live = lambda f: old(f)[:65536]


@mistake
def directory_256m_refused(x):
    """takes a directory of 256 MiB as too long"""
    def f(r, out, folder):
        s = getattr(folder, "set", None)
        if s is not None and s.size >= x.MAX_DIR:
            raise x.Fault("EIO")
        return out
    after(x, "Reader", "children", f)


KNOWN = {0x81, 0x82, 0x83, 0x85, 0xA0, 0xC0, 0xC1, 0xE0, 0xE1}


@mistake
def stops_at_unknown(x):
    """ends a directory at a type that it does not know"""
    def f(f):
        k = next((k for k in f.live() if f.entries[k][0] & 0x80 and f.entries[k][0] not in KNOWN), None)
        if k is not None:
            f.end = k
    entries(x, f)
    no_end_test(x)


@mistake
def label_from_any_directory(x):
    """takes a label entry of any directory"""
    old = x.Vol.scan

    def scan(v, *a):
        old(v, *a)
        more = [(k, f.entries[k]) for f in v.folders.values() if f.up is not None for k in f.live() if f.entries[k][0] == 0x83]
        v.labels = more[-1:] or v.labels
    x.Vol.scan = scan


@mistake
def loops_walked(x):
    """walks a directory that leads back to one above it"""
    def f(r, s):
        if s.loops:
            raise Endless
        return s.folder_of
    x.Reader.folder_of = f
    old = x.Reader.walk

    def walk(r):
        if any(getattr(s, "loops", False) for s in r.v.sets()):
            raise Endless
        return old(r)
    x.Reader.walk = walk


def kept(x, when):
    """The sets of a directory that has a length for which when(set, stream of the directory, vol) holds."""
    no_end_test(x)
    old = x.Vol.scan

    def scan(v, *a):
        old(v, *a)
        for d in v.folders.values():
            s = getattr(d, "set", None)
            if s is not None:
                d.sets = [q for q in d.sets if when(q, s, v)]
    x.Vol.scan = scan


@mistake
def length_rounded_down(x):
    """reads only the whole clusters of a directory's length"""
    kept(x, lambda q, s, v: q.at * 32 < s.size // v.cluster * v.cluster)


@mistake
def directory_as_file(x):
    """reads a directory up to ValidDataLength and takes zeros behind it"""
    kept(x, lambda q, s, v: (q.at + 1 + q.count) * 32 <= s.valid)


@mistake
def directory_without_length(x):
    """reads a directory from FirstCluster and never looks at DataLength"""
    no_end_test(x)

    def f(s):
        if s.stream is not None and s.is_dir and not s.size and s.vol.inside(s.first):
            s.size = s.vol.cluster
    sets(x, f)


@mistake
def no_directory_bound(x):
    """reads a directory of any length"""
    no_end_test(x)


@mistake
def past_the_end_marker(x):
    """reads on behind the end marker of a directory"""
    def f(f):
        if f.end is not None and any(e[0] for e in f.entries[f.end + 1:]):
            f.end = None
    entries(x, f)
    no_end_test(x)


@mistake
def by_position(x):
    """stops looking for the root's system entries at the first file"""
    system(x, lambda f: next((k for k, e in enumerate(f.entries) if e[0] == 0x85), len(f.entries)))


@mistake
def system_entries_in_first_cluster(x):
    """looks for the root's system entries in its first cluster only"""
    system(x, lambda f: f.vol.cluster // 32)


# ---- entry sets

@mistake
def hidden_left_out(x):
    """leaves out what is Hidden or System"""
    sets(x, lambda s: dropped(s) if s.attr & 6 else None)


@mistake
def bit_3_is_a_label(x):
    """takes attribute bit 3 as a FAT volume label"""
    sets(x, lambda s: dropped(s) if s.attr & 8 else None)


@mistake
def deleted_shown(x):
    """ignores InUse and lists deleted sets"""
    def f(f):
        for k in f.live():
            if f.entries[k][0] in (0x05, 0x40, 0x41) and f.up is not None:
                retype(f, k, f.entries[k][0] | 0x80)
    entries(x, f)


@mistake
def checksum_with_itself(x):
    """takes the SetChecksum field into the checksum"""
    sets(x, lambda s: dropped(s) if x.sum16(s.raw, ()) != s.sum else None)


@mistake
def wrong_checksum_dropped(x):
    """drops a set with a wrong SetChecksum"""
    sets(x, lambda s: dropped(s) if s.sum != s.sum_right else None)


@mistake
def last_allocation(x):
    """takes FirstCluster and DataLength from the last secondary that has them"""
    def f(s):
        v = [e for e in s.found[1:] if e[0] == 0xE1]
        if v and s.stream is not None:
            s.first, s.size = struct.unpack_from("<IQ", v[-1], 20)
            s.flags, s.valid = v[-1][1], s.size
    sets(x, f)


@mistake
def set_of_19(x):
    """takes a set of more than 19 entries as damaged"""
    sets(x, lambda s: dropped(s) if s.count > 18 else None)


@mistake
def reserved_must_be_zero(x):
    """drops a set with a reserved field that is not zero"""
    sets(x, lambda s: dropped(s) if s.res1 or any(s.res2) or s.stream is not None and any(s.stream_reserved) else None)


@mistake
def flags_01_or_run(x):
    """takes a file as one run unless its flags byte is 01h"""
    file_flags(x, lambda flags: 1 if flags == 1 else flags | 2)


@mistake
def flags_03_or_chain(x):
    """follows the FAT unless the flags byte is 03h"""
    file_flags(x, lambda flags: 3 if flags == 3 else flags & ~2)
    no_end_test(x)


@mistake
def unknown_secondary_fails(x):
    """drops a set with a benign secondary that it does not know"""
    sets(x, lambda s: dropped(s) if any(t & 0x20 and t not in (0xE0, 0xE1) for t in s.types) else None)


@mistake
def critical_secondary_fails(x):
    """fails the whole directory for a critical secondary that it does not know"""
    fails(x, lambda s: s.fault == "critical")


@mistake
def possible_bit_honoured(x):
    """takes a stream whose AllocationPossible is clear as empty"""
    def f(s):
        if s.stream is not None and not s.flags & 1:
            s.size = s.valid = s.first = 0
    sets(x, f)


@mistake
def short_set_read_on(x):
    """reads the entries behind a File entry whatever its SecondaryCount is"""
    def f(f):
        for k in f.live():
            e = f.entries[k]
            if e[0] == 0x85 and e[1] < 2:
                f.entries[k] = e[:1] + b"\2" + e[2:]
    entries(x, f)


@mistake
def count_skipped_blindly(x):
    """skips SecondaryCount entries whatever they are"""
    def f(f):
        k = 0
        while k < len(f.live()):
            n = f.entries[k][1] if f.entries[k][0] == 0x85 else 0
            for j in range(k + 1, min(k + 1 + n, len(f.entries))):
                if f.entries[j][0] == 0x85:
                    retype(f, j, 0x05)
            k += 1 + n
    entries(x, f)


@mistake
def slice_past_the_end(x):
    """takes a set as a slice of the directory, and fails the directory when it is short"""
    fails(x, lambda s: len(s.found) < 1 + s.count)


@mistake
def second_entry_is_the_stream(x):
    """takes the second entry of a set as its stream, whatever its type is"""
    def f(f):
        for k in f.live():
            if f.entries[k][0] == 0x85 and k + 1 < len(f.entries) and f.entries[k + 1][0] & 0x80:
                retype(f, k + 1, 0xC0)
    entries(x, f)


@mistake
def secondaries_in_use(x):
    """ignores the InUse bit of a set's secondaries"""
    def f(f):
        for k in f.live():
            for j in range(k + 1, min(k + 1 + f.entries[k][1], len(f.entries))) if f.entries[k][0] == 0x85 else ():
                if f.entries[j][0] in (0x40, 0x41):
                    retype(f, j, f.entries[j][0] | 0x80)
    entries(x, f)


@mistake
def stops_at_an_orphan(x):
    """ends a directory at a secondary without a primary"""
    def f(f):
        k = 0
        while k < len(f.live()):
            t = f.entries[k][0]
            if t & 0xC0 == 0xC0:
                f.end = k
                break
            k += 1 + (f.entries[k][1] if t == 0x85 or t & 0xA0 == 0xA0 else 0)
    entries(x, f)
    no_end_test(x)


@mistake
def end_at_80(x):
    """takes 80h as the end marker too"""
    entries(x, lambda f: setattr(f, "end", next((k for k in f.live() if f.entries[k][0] == 0x80), f.end)))
    no_end_test(x)


@mistake
def names_by_position(x):
    """takes the entries from the third on as name entries by position"""
    def f(f):
        for k in f.live():
            if f.entries[k][0] == 0x85 and k + 1 < len(f.entries):
                for j in range(k + 2, min(k + 2 + -(-f.entries[k + 1][3] // 15), len(f.entries))):
                    if f.entries[j][0] & 0x80:
                        retype(f, j, 0xC1)
    entries(x, f)


@mistake
def vendor_allocation_wanted(x):
    """drops a file whose vendor entry names an invalid cluster"""
    sets(x, lambda s: dropped(s) if any(e[0] == 0xE1 and any(e[24:32]) and not s.vol.inside(struct.unpack_from("<I", e, 20)[0]) for e in s.found[1:]) else None)


@mistake
def unknown_primary_fails(x):
    """fails the root for a critical primary that it does not know"""
    refuse(x, lambda v: any(v.root.entries[k][0] & 0xE0 == 0x80 and v.root.entries[k][0] not in (0x80, *KNOWN) for k in v.root.live()))


# ---- names

def units_of(s):
    b = s.encode("utf-16-le", "surrogatepass")
    return list(struct.unpack(f"<{len(b) // 2}H", b))


def listed(x, change):
    """change(set) gives the units that the reader shows for the name, or None for the right ones."""
    def f(s):
        if s.stream is not None and not s.fault and (u := change(s)) is not None:
            s.listed = u
    sets(x, f)


def looked_up(x, find):
    """find(reader, sets of the folder that open, name) is the look-up."""
    x.Reader.lookup = lambda r, folder, name: next(iter(find(r, [s for s in r.children(folder) if s.opens], name)), None)


def same(r, s, name):
    up = r.v.up
    return [up[u] for u in s.units] == [up[u] for u in units_of(name)]


@mistake
def name_255_bytes(x):
    """leaves out a name of more than 255 bytes"""
    sets(x, lambda s: dropped(s) if s.stream is not None and not s.fault and len(x.text(s.listed).encode("utf-8", "replace")) > 255 else None)


@mistake
def name_entries_decoded_alone(x):
    """decodes each File Name entry by itself"""
    def f(s):
        parts = [s.units[k:k + 15] for k in range(0, len(s.units), 15)]
        return [u for p in parts for u in units_of(struct.pack(f"<{len(p)}H", *p).decode("utf-16-le", "replace"))]
    listed(x, f)


@mistake
def strict_names(x):
    """fails the directory for a name that is no valid UTF-16"""
    fails(x, lambda s: s.stream is not None and any(0xD800 <= ord(c) < 0xE000 for c in x.text(s.listed)))


@mistake
def periods_stripped(x):
    """strips periods from the end of the name that it looks up"""
    looked_up(x, lambda r, ss, name: (s for s in ss if same(r, s, name.rstrip("."))))


@mistake
def full_unicode_case(x):
    """folds case by the rules of Unicode and not by the volume's table"""
    looked_up(x, lambda r, ss, name: (s for s in ss if x.text(s.units).upper() == name.upper()))


@mistake
def names_normalised(x):
    """normalises names to NFC"""
    listed(x, lambda s: units_of(unicodedata.normalize("NFC", x.text(s.units))))


@mistake
def hash_is_enough(x):
    """takes the first set with the right hash and length"""
    looked_up(x, lambda r, ss, name: (s for s in ss if s.length_of_name == len(units_of(name)) and s.hash == x.name_hash(units_of(name), r.v.up)))


@mistake
def prefix_is_enough(x):
    """compares only as many characters as the looked-up name has"""
    def f(r, ss, name):
        u = [r.v.up[c] for c in units_of(name)]
        return (s for s in ss if [r.v.up[c] for c in s.units[:len(u)]] == u)
    looked_up(x, f)


@mistake
def name_to_nul(x):
    """reads a name to a NUL and not to NameLength"""
    listed(x, lambda s: s.stored[:s.stored.index(0)] if 0 in s.stored else s.stored)


@mistake
def del_forbidden(x):
    """opens no name with U+007F"""
    looked_up(x, lambda r, ss, name: (s for s in ss if "\x7f" not in name and same(r, s, name)))


@mistake
def hash_ignored(x):
    """opens a file whatever its NameHash is"""
    sets(x, lambda s: setattr(s, "opens", s.stream is not None and bool(s.units)))


@mistake
def empty_name_listed(x):
    """lists an entry with an empty name"""
    sets(x, lambda s: setattr(s, "opens", True) if s.stream is not None and not s.units else None)
    x.Reader.children = lambda r, folder: [s for s in folder.sets if not s.fault]


@mistake
def name_past_its_set(x):
    """reads NameLength characters whatever entries they lie in"""
    def f(s):
        n = s.length_of_name
        if n <= len(s.stored):
            return None
        raw = b"".join(e[2:] for e in s.folder.entries[s.at + 2:s.at + 2 + -(-n // 15)])
        return list(struct.unpack(f"<{len(raw) // 2}H", raw))[:n]
    listed(x, f)


@mistake
def nul_in_name(x):
    """shows a name with the NUL in it"""
    listed(x, lambda s: s.units if 0 in s.units else None)


def separators(x, sign):
    old = x.Reader.walk

    def walk(r):
        for p, s, e in old(r):
            yield p, s, x.Fault("ENOENT") if ord(sign) in s.listed else e
    x.Reader.walk = walk


@mistake
def backslash_separates(x):
    """takes a backslash in a name as a separator, and does not find the file"""
    separators(x, "\\")


@mistake
def dots_lead_up(x):
    """walks a path by its text, so that .. is the folder above"""
    old = x.Reader.folder_of

    def f(r, s):
        if x.text(s.listed) in (".", ".."):
            raise Endless
        return old(r, s)
    x.Reader.folder_of = f


@mistake
def one_per_name(x):
    """keeps one file for a name"""
    after(x, "Reader", "children", lambda r, out, folder: list({tuple(r.v.up[u] for u in s.listed): s for s in out}.values()))


# ---- files and times

@mistake
def valid_length_ignored(x):
    """reads a file past ValidDataLength"""
    sets(x, lambda s: setattr(s, "valid", s.size) if s.stream is not None else None)


@mistake
def valid_length_0_ignored(x):
    """takes a ValidDataLength of 0 as not filled in"""
    sets(x, lambda s: setattr(s, "valid", s.size) if s.stream is not None and not s.valid else None)


@mistake
def length_32_bits(x):
    """keeps a file's length in 32 bits"""
    def f(s):
        if s.stream is not None:
            s.size &= 0xFFFFFFFF
            s.valid = min(s.valid, s.size)
    sets(x, f)


@mistake
def empty_file_fails(x):
    """follows FirstCluster 0 of an empty file"""
    def f(r, out, s):
        if not s.size and not s.first:
            raise x.Fault("EIO")
        return out
    after(x, "Reader", "pieces", f)


@mistake
def size_is_valid_length(x):
    """takes ValidDataLength as the length of the file"""
    def f(s):
        if s.stream is not None and not s.is_dir and s.size < s.valid < 1 << 32:
            s.size = s.valid
    sets(x, f)
    chain_end_is_enough(x)


@mistake
def lengths_signed(x):
    """compares the two lengths as signed numbers, so that nothing is valid under a negative one"""
    sets(x, lambda s: setattr(s, "valid", 0) if s.stream is not None and s.valid >> 63 else None)


@mistake
def length_untested(x):
    """fails the listing on a length that no volume has"""
    refuse(x, lambda v: any(s.stream is not None and not s.fault and s.size > v.boot.count * v.cluster for s in v.sets()))


@mistake
def run_of_no_length(x):
    """reads the cluster that an empty file with NoFatChain names"""
    def f(s):
        if s.stream is not None and not s.size and s.flags & 2 and s.vol.inside(s.first):
            s.size = s.valid = s.vol.cluster
    sets(x, f)


def times(x, change):
    after(x, "Reader", "times", lambda r, out, s: change(s, out))


@mistake
def one_offset_for_all(x):
    """applies the offset of the creation time to all three times"""
    sets(x, lambda s: setattr(s, "zones", s.zones[:1] * 3))


@mistake
def seconds_32_bits(x):
    """keeps seconds in 32 bits with a sign"""
    times(x, lambda s, t: {k: ((n // 10 ** 9 + (1 << 31)) % (1 << 32) - (1 << 31)) * 10 ** 9 + n % 10 ** 9 for k, n in t.items()})


@mistake
def times_clamped(x):
    """clamps a time to the years 1980 to 2107 of UTC"""
    times(x, lambda s, t: {k: min(max(n, 315532800 * 10 ** 9), 4354819199 * 10 ** 9) for k, n in t.items()})


@mistake
def hundredths_only(x):
    """takes a 10ms increment above 99 as invalid"""
    times(x, lambda s, t: {**t, "btime": t["btime"] - (s.cs[0] * 10 ** 7 if s.cs[0] > 99 else 0), "mtime": t["mtime"] - (s.cs[1] * 10 ** 7 if s.cs[1] > 99 else 0)})


@mistake
def offset_14_hours(x):
    """fails on an offset beyond 14 hours"""
    sets(x, lambda s: dropped(s) if any(z & 0x80 and abs((z & 0x7F) - 128 * (z >> 6 & 1)) > 56 for z in s.zones) else None)


@mistake
def offset_without_valid(x):
    """applies an offset whose valid bit is clear"""
    sets(x, lambda s: setattr(s, "zones", tuple(z | 0x80 if z else z for z in s.zones)))


@mistake
def increment_checked(x):
    """fails on a 10ms increment above 199"""
    sets(x, lambda s: dropped(s) if max(s.cs) > 199 else None)


@mistake
def strict_dates(x):
    """fails on a date that does not exist"""
    sets(x, lambda s: dropped(s) if not all(map(x.real_date, (s.created, s.modified, s.accessed))) else None)


# ---- the label and the GUID

def label(x, change):
    """change(units of the field and what lies behind it, CharacterCount) gives the label."""
    old = x.Reader.volume_label

    def f(r):
        if not r.v.labels:
            return old(r)
        e = r.v.labels[0][1]
        return change(list(struct.unpack("<15H", e[2:32])), e[1])
    x.Reader.volume_label = f


@mistake
def label_of_10(x):
    """cuts a label at ten characters"""
    label(x, lambda u, n: x.text(u[:min(n, 10)]) or None)


@mistake
def label_low_bytes(x):
    """reads the label as bytes"""
    label(x, lambda u, n: "".join(chr(c & 255) for c in u[:n]) or None)


@mistake
def label_all_units(x):
    """reads all the units of the label up to a NUL"""
    label(x, lambda u, n: x.text(u[:11]).split("\0")[0] or None)


@mistake
def label_of_nuls(x):
    """returns eleven NUL characters for a label of no characters"""
    label(x, lambda u, n: x.text(u[:n]) if n else "\0" * 11)


@mistake
def label_with_nul(x):
    """shows the units behind a NUL in the label"""
    label(x, lambda u, n: x.text(u[:min(n, 11)]) or None)


@mistake
def label_of_15(x):
    """takes CharacterCount as it is"""
    label(x, lambda u, n: x.text(u[:n]) or None)


@mistake
def label_trimmed(x):
    """trims spaces from the label"""
    label(x, lambda u, n: x.text(u[:n]).strip() or None)


@mistake
def label_strict(x):
    """fails the open for a label that is no valid UTF-16"""
    label(x, lambda u, n: struct.pack(f"<{n}H", *u[:n]).decode("utf-16-le") or None)


@mistake
def label_wanted(x):
    """refuses a root without a label entry"""
    refuse(x, lambda v: not v.labels)


@mistake
def deleted_label(x):
    """takes a deleted label entry"""
    after(x, "Vol", "open", lambda v, _: setattr(v, "labels", [(k, v.root.entries[k]) for k in v.root.live() if v.root.entries[k][0] & 0x7F == 3]))


@mistake
def last_label(x):
    """takes the last label entry"""
    after(x, "Vol", "open", lambda v, _: setattr(v, "labels", v.labels[-1:]))


@mistake
def guid_in_order(x):
    """shows the GUID's bytes in the order of the disk"""
    after(x, "Reader", "volume_guid", lambda r, out: r.v.guids[0][1][6:22].hex() if r.v.guids else out)


@mistake
def guid_unchecked(x):
    """shows the GUID whatever its checksum and value are"""
    after(x, "Reader", "volume_guid", lambda r, out: out or (r.v.guids[0][1][6:22].hex() if r.v.guids else None))


@mistake
def last_guid(x):
    """takes the last GUID entry"""
    after(x, "Vol", "open", lambda v, _: setattr(v, "guids", v.guids[-1:]))


@mistake
def guid_reserved_tested(x):
    """refuses a GUID entry whose flags or reserved bytes are not zero"""
    refuse(x, lambda v: any(any(e[4:6]) or any(e[22:]) for _, e in v.guids))


@mistake
def guid_checksum_refuses(x):
    """refuses the volume for a wrong checksum of the GUID entry"""
    refuse(x, lambda v: any(x.sum16(b"".join(v.root.entries[k:k + 1 + e[1]])) != struct.unpack_from("<H", e, 2)[0] for k, e in v.guids))


@mistake
def guid_allocation(x):
    """takes the GUID entry's bytes for an allocation"""
    refuse(x, lambda v: any(e[4] & 1 and not v.inside(struct.unpack_from("<I", e, 20)[0]) for _, e in v.guids))


def skipped_behind(x, kind):
    """The root's reader skips as many entries behind one of this type as its second byte says."""
    def f(f):
        for k in f.live() if f.up is None else ():
            for j in range(k + 1, min(k + 1 + f.entries[k][1], len(f.entries))) if f.entries[k][0] == kind else ():
                if f.entries[j][0]:
                    retype(f, j, 0x01)
    entries(x, f)


@mistake
def guid_count_skipped(x):
    """skips SecondaryCount entries behind the GUID entry"""
    skipped_behind(x, 0xA0)


@mistake
def reserved_as_count(x):
    """takes byte 1 of the up-case entry as SecondaryCount"""
    skipped_behind(x, 0x82)


# ---- the up-case table

def words(v):
    return list(struct.unpack(f"<{len(v.table) // 2}H", v.table[:len(v.table) // 2 * 2]))


def table(x, change):
    """change(vol, words of the table) gives the mappings; what is missing maps to itself."""
    def f(v, _):
        if v.table and v.why_default is None:
            up = change(v, words(v))[:65536]
            v.up = up + list(range(len(up), 65536))
    after(x, "Vol", "read_table", f)


def expanded(w, zero=0, broken=0):
    """The mappings of a stored table; `zero`: what a run of 0 counts as; `broken`: forget a marker that is the last word of so many."""
    up, k = [], 0
    while k < len(w) and len(up) < 65536:
        if w[k] == 0xFFFF and k + 1 < len(w) and len(up) < 0xFFFF:
            if broken and k % broken == broken - 1:
                k += 1
                continue
            up += range(len(up), min(65536, len(up) + (w[k + 1] or zero)))
            k += 2
        else:
            up.append(w[k])
            k += 1
    return up


def default(x, when):
    """The built-in table in place of the volume's, when."""
    after(x, "Vol", "read_table", lambda v, _: setattr(v, "up", v.default) if when(v) else None)


@mistake
def flat_table(x):
    """reads the up-case table without expanding its runs"""
    table(x, lambda v, w: w)


@mistake
def ascii_only(x):
    """turns the letters of ASCII only"""
    looked_up(x, lambda r, ss, name: (s for s in ss if low(x.text(s.units)) == low(name)))


def low(s):
    return "".join(c.lower() if c < "\x80" else c for c in s)


@mistake
def short_tables_only(x):
    """takes a table of more than 64 KiB as too long"""
    refuse(x, lambda v: v.table_size > 65536)


@mistake
def recommended_only(x):
    """takes its built-in table for any that is not the recommended one"""
    default(x, lambda v: v.table_sum != x.RECOMMENDED)


@mistake
def checksum_to_the_last_mapping(x):
    """ends the table's checksum at the 65536th mapping, and refuses the volume when it is wrong"""
    def f(v):
        w, i, k = words(v), 0, 0
        while k < len(w) and i < 65536:
            run = w[k] == 0xFFFF and i < 0xFFFF and k + 1 < len(w)
            i, k = (i + w[k + 1], k + 2) if run else (i + 1, k + 1)
        return x.sum32(v.table[:2 * k]) != v.table_sum
    refuse(x, f)


@mistake
def table_in_one_piece(x):
    """reads the up-case table as one run, and takes what it gets"""
    old = x.Vol.read_table

    def f(v):
        chain = x.Vol.chain
        first, size = struct.unpack_from("<IQ", v.upcase[1], 20)
        x.Vol.chain = lambda v, c, most=None: ([(first, max(1, v.clusters(size)))], "end") if c == first else chain(v, c, most)
        try:
            old(v)
        finally:
            x.Vol.chain = chain
        v.up = x.expand(v.table)[0]
    x.Vol.read_table = f


@mistake
def run_of_0_wraps(x):
    """counts a run down, so that one of 0 runs to the end of the table"""
    table(x, lambda v, w: expanded(w, 65536))


@mistake
def ascii_from_the_bytes(x):
    """takes the first 128 words as the mappings of ASCII"""
    table(x, lambda v, w: w[:128] + v.up[128:])


@mistake
def marker_lost_at_sector(x):
    """forgets a run's marker at the end of a sector"""
    table(x, lambda v, w: expanded(w, 0, (1 << v.boot.bss) // 2))


@mistake
def table_unverified(x):
    """takes the table whatever its checksum and its length are"""
    after(x, "Vol", "read_table", lambda v, _: setattr(v, "up", x.expand(v.table)[0]) if v.table else None)


@mistake
def table_wanted(x):
    """refuses the volume for a table that it cannot take"""
    refuse(x, lambda v: v.why_default in ("UPCASE-001", "UPCASE-002", "UPCASE-005", "UPCASE-007"))


@mistake
def run_past_refuses(x):
    """fails where a run passes the last mapping"""
    refuse(x, lambda v: "run-past" in v.table_faults)


@mistake
def built_in_table(x):
    """never reads the volume's table"""
    default(x, lambda v: True)


@mistake
def any_table_entry(x):
    """takes its built-in table and opens the volume where the table cannot be read"""
    admit(x, "up-case table")


@mistake
def last_table(x):
    """takes the last up-case entry"""
    before(x, "Vol", "read_table", lambda v: setattr(v, "upcase", v.upcases[-1]) or ())


# ---- which mistake each case has

CRASH = ["judged: a reader that computes with the value unchecked crashes or finds nothing, and the right one refuses: no volume either way"]
ZONE = ["judged: the mistake needs a reader that runs in another time zone than UTC"]
OF = {
    "ATTR-001": "hidden-left-out", "ATTR-002": "bit-3-is-a-label",
    "BITMAP-001": "free-from-fat", "BITMAP-002": "whole-bitmap-bytes", "BITMAP-003": "exact-bitmap-size", "BITMAP-004": "first-bitmap-cluster",
    "BITMAP-005": "bitmap-in-one-piece", "BITMAP-006": "bitmap-at-2", "BITMAP-007": "bitmap-flags-whole",
    "BOOT-001": "sector-512", "BOOT-002": "cluster-64k", "BOOT-003": "partition-offset-added", "large-bytes BOOT-004": "place-32-bits",
    "large-sectors BOOT-004": "sector-32-bits", "BOOT-005": "count-from-fat-length", "BOOT-006": "fat-at-24", "BOOT-007": "heap-after-fat", "BOOT-008": "root-at-5",
    "BOOT-009": "serial-swapped", "BOOT-010": "partition-table-seen", "BOOT-011": "small-refused", "BOOT-012": "heap-rounded", "BOOT-013": "revision-whole",
    "BOOT-014": "two-fats-refused", "BOOT-015": "first-fat-always",
    "CHAIN-001": "always-in-one-piece", "CHAIN-002": "ascending-chains", "CHAIN-003": "always-by-fat", "CHAIN-004": "last-clusters-outside", "CHAIN-005": "cluster-28-bits",
    "CHAIN-006": "bad-cluster-refused", "CHAIN-007": "one-fat-sector", "CHAIN-008": "size-from-chain",
    "DIR-001": "past-the-length", "DIR-002": "two-dot-entries", "DIR-003": "empty-directory-fails", "DIR-004": "first-directory-cluster", "DIR-005": "directories-by-fat",
    "DIR-006": "path-260", "DIR-007": "entries-65536", "DIR-008": "first-root-cluster", "DIR-009": "directory-256m-refused", "DIR-010": "stops-at-unknown",
    "FAT-001": "fat-media-byte", "FAT-002": "fat-place-32-bits",
    "FILE-001": "valid-length-ignored", "FILE-002": "valid-length-0-ignored", "FILE-003": "length-32-bits", "FILE-004": "empty-file-fails", "FILE-005": "size-from-chain",
    "GUID-001": "guid-in-order", "GUID-002": "guid-reserved-tested",
    "LABEL-001": "label-of-10", "LABEL-002": "label-low-bytes", "LABEL-003": "label-all-units", "LABEL-004": "label-of-nuls", "LABEL-005": "label-wanted",
    "LABEL-006": "deleted-label", "LABEL-007": "label-trimmed", "LABEL-008": "label-strict",
    "NAME-001": "name-255-bytes", "NAME-002": "name-entries-decoded-alone", "NAME-003": "strict-names", "NAME-004": "periods-stripped", "NAME-005": "ascii-only",
    "NAME-006": "full-unicode-case names-normalised", "NAME-007": "hash-is-enough", "NAME-008": "prefix-is-enough", "NAME-009": "name-to-nul", "NAME-010": "del-forbidden",
    "REGION-001": "percent-in-checksum", "REGION-002": "regions-compared-whole", "REGION-003": "oem-not-in-checksum",
    "ROOT-001": "by-position", "ROOT-002": "system-entries-in-first-cluster", "ROOT-003": "stops-at-unknown",
    "SET-001": "checksum-with-itself", "SET-002": "deleted-shown", "SET-003": "last-allocation", "SET-004": "set-of-19", "SET-005": "reserved-must-be-zero",
    "SET-006": "flags-01-or-run", "SET-007": "unknown-secondary-fails", "SET-008": "flags-03-or-chain", "SET-009": "critical-secondary-fails",
    "STATE-001": "dirty-refused", "STATE-002": "media-failure-refused", "STATE-003": "flags-whole", "STATE-004": "free-from-percent", "STATE-005": "percent-255-counted",
    "TIME-001": "one-offset-for-all", "TIME-002": "seconds-32-bits", "TIME-003": "times-clamped", "TIME-004": "hundredths-only", "TIME-005": ZONE,
    "TIME-006": "offset-14-hours", "TIME-007": ZONE,
    "UPCASE-001": "flat-table", "UPCASE-002": "short-tables-only", "UPCASE-003": "recommended-only", "UPCASE-004": "checksum-to-the-last-mapping",
    "UPCASE-005": "table-in-one-piece", "UPCASE-006": "run-of-0-wraps", "UPCASE-007": "ascii-from-the-bytes", "UPCASE-008": "marker-lost-at-sector",
    "UPCASE-009": "reserved-as-count",
    "INV-BITMAP-001": "bitmap-unchecked", "INV-BITMAP-002": "bitmap-unchecked", "INV-BITMAP-003": "bitmap-unchecked", "INV-BITMAP-004-b0": "clear-bit-is-free",
    "INV-BITMAP-004-b1": "root-bit-tested", "INV-BITMAP-005": "bitmap-by-chain",
    **{f"INV-{r}": "no-test-of-" + r.lower() for r in BOOT},
    "INV-BOOT-004": CRASH, "INV-BOOT-005": CRASH, "INV-BOOT-009": "root-outside-the-heap", "INV-BOOT-013": "active-fat-with-one",
    "INV-CHAIN-001": "end-mark-only", "INV-CHAIN-002": "chain-end-is-enough", "INV-CHAIN-003": "loops-followed", "INV-CHAIN-004": "loops-followed",
    "INV-CHAIN-005-b0": "links-past-the-heap", "INV-CHAIN-005-b1": "bad-link-ends-root", "INV-CHAIN-006": "bad-is-an-end", "INV-CHAIN-007": "first-cluster-untested",
    "INV-CHAIN-008": "run-past-the-heap", "INV-CHAIN-009": "clusters-once",
    "INV-DIR-001": "label-from-any-directory", "INV-DIR-002": "loops-walked", "INV-DIR-003-b0": "length-rounded-down", "INV-DIR-003-b1": "directory-without-length",
    "INV-DIR-004": "no-directory-bound", "INV-DIR-005": "directory-as-file", "INV-DIR-006": "past-the-end-marker", "INV-DIR-007": "first-cluster-untested",
    "INV-FAT-001": "fat-entries-tested", "INV-FILE-001-b0": "size-is-valid-length", "INV-FILE-001-b1": "lengths-signed", "INV-FILE-002": "length-untested",
    "INV-FILE-003": "run-of-no-length",
    "INV-GUID-001": "guid-unchecked", "INV-GUID-002": "guid-unchecked guid-checksum-refuses", "INV-GUID-003": "guid-count-skipped", "INV-GUID-004": "last-guid",
    "INV-GUID-005": "guid-allocation",
    "INV-LABEL-001": "label-with-nul", "INV-LABEL-002": "last-label", "INV-LABEL-003": "label-of-15",
    "INV-NAME-001": "hash-ignored", "INV-NAME-002": "empty-name-listed", "INV-NAME-003": "name-past-its-set", "INV-NAME-004": "nul-in-name",
    "INV-NAME-005-b0": ["judged: Linux itself ends the listing with an error at this name, and that is the answer taken"], "INV-NAME-005-b1": "backslash-separates", "INV-NAME-006": "dots-lead-up", "INV-NAME-007": "one-per-name",
    "INV-REGION-001-b0": "no-boot-checksum", "INV-REGION-001-b1": "no-backup-region", "INV-REGION-002": "first-checksum-word",
    "INV-REGION-003": "extended-signature-wanted", "INV-REGION-004": "both-regions-wanted", "INV-ROOT-001": "unknown-primary-fails",
    "INV-SET-001": "wrong-checksum-dropped", "INV-SET-002": "short-set-read-on", "INV-SET-003-b0": "count-skipped-blindly", "INV-SET-003-b1": "slice-past-the-end",
    "INV-SET-004": "second-entry-is-the-stream", "INV-SET-005": "secondaries-in-use", "INV-SET-006": "stops-at-an-orphan", "INV-SET-007": "end-at-80",
    "INV-SET-008": "names-by-position", "INV-SET-009": "possible-bit-honoured", "INV-SET-010": "vendor-allocation-wanted",
    "INV-TIME-001": "increment-checked", "INV-TIME-002": "strict-dates", "INV-TIME-003": "offset-without-valid",
    "INV-UPCASE-001": "table-unverified table-wanted", "INV-UPCASE-002": "table-unverified table-wanted", "INV-UPCASE-003": "run-past-refuses",
    "INV-UPCASE-004": "built-in-table", "INV-UPCASE-005": "table-wanted", "INV-UPCASE-006": "any-table-entry", "INV-UPCASE-007": "table-wanted",
    "INV-UPCASE-008": "last-table", "INV-UPCASE-009": "any-table-entry"}

# where the plain volume has the case's form itself: a valid image that has the structure without it
SIBLING = {"always-in-one-piece": "exfat-cluster-32m", "fat-at-24": "exfat-smallest-volume", "heap-after-fat": "exfat-heap-unaligned", "percent-255-counted": "exfat-boot-percent-stale"}


def of(slug, case):
    """The mistakes of a case in an image: names of ALL, or `judged: why`."""
    c, s = case.replace("EXFAT-", "", 1), slug.replace("exfat-", "", 1)
    k = OF.get(f"{s} {c}") or "-INV-" in case and OF.get(c + s[s.rfind("-b"):]) or OF.get(c) or []
    return k.split() if isinstance(k, str) else k
