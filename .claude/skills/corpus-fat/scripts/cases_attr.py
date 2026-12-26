"""FAT-ATTR and FAT-TIME: the attribute byte, byte 12 and the time fields of an entry (designlib.py)."""
from designlib import Image, SERIAL

g = Image("fat-16-attributes", "16", purpose="Every attribute bit, alone and together, and byte 12 of an entry, on a FAT16 volume that Linux wrote; the values that Linux does not write are edited in.")
for n, val, m in ((1, 0x00, "attr-zero-skipped"), (2, 0x01, "attr-ro-hidden-swapped"), (3, 0x02, "hidden-skipped"), (4, 0x04, "hidden-skipped"), (5, 0x20, "attr-low-5-bits")):
    with g.case(f"ATTR-{n:03}", f"entry.type=file & entry.attr={val}", m):
        g.w("HELLO.TXT", 600 + n)
        g.attr("HELLO.TXT", val)
with g.case("ATTR-006", "entry.attr=0x10 | entry.attr=0x30", "dir-by-equality"):
    for d in ("PLAIN", "ARCHIVE"):
        g.mk(d)
        g.w(f"{d}/IN {d}.TXT", 650)
    g.attr("ARCHIVE", 0x30)
with g.case("ATTR-007", "entry.attr=0x07 | entry.attr=0x27", "hidden-skipped attr-low-5-bits"):
    for v in (0x07, 0x27):
        g.w(f"HELLO{v:02X}.TXT", 700 + v)
        g.attr(f"HELLO{v:02X}.TXT", v)
with g.case("ATTR-008", "entry.attr=0x11 | entry.attr=0x16", "dir-by-equality"):
    for v in (0x11, 0x16):
        g.mk(f"DIR{v:02X}")
        g.w(f"DIR{v:02X}/INSIDE.TXT", 700 + v)
        g.attr(f"DIR{v:02X}", v)
with g.case("ATTR-010", "entry.attr=0x60 | entry.attr=0xA0 | entry.attr=0xE0", "attr-high-bits-dir"):
    for v in (0x60, 0xA0, 0xE0):
        g.w(f"FILE{v:02X}.TXT", 500 + v)
        g.ed("set", f"entry:@/FILE{v:02X}.TXT+attr", hex(v))
with g.case("ATTR-011", "dir.deleted=6 & dir.files=1", "deleted-shown"):
    for k in range(6):
        g.w(f"F{k + 1}.TXT", 300 + k)
    g.w("LIVE.TXT", 400)
    for k in range(6):
        g.ed("delete", f"@/F{k + 1}.TXT")
        g.ed("set", f"dir:@:{k + 2}+attr", hex(1 << k))
with g.case("ATTR-013", "entry.ntres=0x01 & !lfn.valid | entry.ntres=0x80 | entry.ntres=0xC7 | entry.ntres=0x20 & lfn.valid", "ntres-nonzero-lower"):
    for n, v in (("A.TXT", 0x01), ("B.TXT", 0x80), ("C.TXT", 0xC7), ("Long Name Test.txt", 0x20)):
        g.w(n, 300 + v)
        g.ed("set", f"entry:@/{n}+ntres", hex(v))
with g.case("ATTR-015", "lfn.valid & lfn.slots=2 & lfn.sum_right", "long-names-ignored"):
    g.w("Long Name Test.txt", 900)
with g.case("ATTR-016", "dir.labels=1 & entry.type=dir", "label-shown"):
    g.mk("SUBDIR")
    g.w("SUBDIR/BEFORE.TXT", 500)
    g.w("SUBDIR/SUBLABEL", 0)
    g.w("SUBDIR/BEHIND.TXT", 520)
    g.ed("set", "entry:@/SUBDIR/SUBLABEL+attr", "0x08")

for v, bits in ((0x08, "16"), (0x28, "12")):
    im = Image(f"fat-{bits}-label-attribute-{v:02x}", None, ["mkfs.fat", *SERIAL, "-F", bits, *(["-s", "4"] if bits == "16" else []), "-n", "TESTLABEL", "$IMG"], "16M" if bits == "16" else "1440K",
               variant=None if v == 8 else f"{v:02x}", purpose=f"The volume label entry with attribute 0x{v:02X}, before files of the root.")
    im.base = bits
    with im.case("ATTR-009", "label.count=1 & label.attr=0x08 | label.count=1 & label.attr=0x28", "label-shown", root=True, held="the first of the two images has the label as mkfs.fat wrote it, the second the other attribute"):
        im.w("FILE.TXT", 700)
        im.w("A long file name.txt", 800)
        if v == 0x28:
            im.ed("set", "dir:/:0+attr", "0x28")

im = Image("fat-16-entry-volume-bits", "16", purpose="A file's entry with attribute 0x2E: the label bit beside others, a first cluster and a size.")
with im.case("ATTR-012", "label.attr=0x2E & label.start>=2 & label.size>=1 & !label.second", "label-shown", root=True):
    im.w("DATA.TXT", 900)
    im.w("OTHER.TXT", 950)
    im.ed("set", "entry:/DATA.TXT+attr", "0x2E")

im = Image("fat-12-label-dots-byte-12", None, ["mkfs.fat", *SERIAL, "-F", "12", "-n", "TESTVOL", "$IMG"], "1440K", purpose="Byte 12 not 0 on the label entry and on a folder's . and .. entries.")
im.base = "12"
with im.case("ATTR-014", "label.count=1 & label.text=TESTVOL & label.ntres=25", "ntres-nonzero-lower label-case-bits", root=True):
    im.mk("DIR")
    im.w("DIR/INSIDE.TXT", 640)
    for a, v in (("dir:/:0", "0x19"), ("dir:/DIR:0", "0x01"), ("dir:/DIR:1", "0x01")):     # the label with both case bits too
        im.ed("set", f"{a}+ntres", v)

im = Image("fat-12-dots-byte-12-bit-5", "12", purpose="Bit 0x20 of byte 12 in the . and .. entries of a folder, as some mtools versions left it.")
with im.case("ATTR-017", "dir.dot_ntres=32 & dir.dotdot_ntres=32", "-", "nothing a reader shows depends on byte 12 of these two entries; a reader that takes it for more must still list the folder"):
    im.mk("D1", "D1/SUB")
    im.w("D1/SUB/INSIDE.TXT", 640)
    im.ed("set", "dir:@/D1/SUB:0+ntres", "0x20")
    im.ed("set", "dir:@/D1/SUB:1+ntres", "0x20")

# ---- times
t = Image("fat-32-times", "32", defer=True, purpose="The date and time fields of an entry at their ends, past them and unset, on FAT32; read in UTC.")


def times(im, name, size, **fields):
    im.w(name, size)
    for k, v in fields.items():
        im.ed("set", f"entry:@/{name}+{k}", hex(v))


def dated(n, rule, mistakes, files, shows=""):
    with t.case(f"TIME-{n:03}", rule, mistakes, shows):
        for k, (name, fields) in enumerate(files.items()):
            times(t, name, 300 + 10 * n + k, **fields)


dated(1, "entry.date=0x0021 & entry.time=0", "time-min-is-none", {"FIRST.TXT": {"date": 0x21, "time": 0}})
dated(2, "entry.date=0 & entry.time=0", "month-0-is-none", {"UNSET.TXT": {"date": 0, "time": 0}})
dated(3, "entry.date=0xFF9F & entry.time=0xBF7D", "year-6-bits", {"LAST.TXT": {"date": 0xFF9F, "time": 0xBF7D}})
dated(4, "entry.year=120 & entry.month=2 & entry.day=29 | entry.year=119 & entry.month=12 & entry.day=31 | entry.year=120 & entry.month=3", "leap-2100",
      {"Y2099.TXT": {"date": 0xEF9F, "time": 0}, "Y2100JAN.TXT": {"date": 0xF021, "time": 0}, "Y2100FEB.TXT": {"date": 0xF05D, "time": 0}, "Y2100MAR.TXT": {"date": 0xF061, "time": 0},
       "Y2101.TXT": {"date": 0xF221, "time": 0}})
dated(5, "entry.month=2 & entry.day=29 & entry.year=20 | entry.month=2 & entry.day=29 & entry.year=0 | entry.month=2 & entry.day=29 & entry.year=4 | entry.month=2 & entry.day=29 & entry.year=1",
      "leap-2000-none", {f"Y{1980 + y}.TXT": {"date": y << 9 | 0x5D, "time": 0x6000} for y in (20, 4, 0, 1)})
dated(6, "entry.second=29 & entry.ctime_cs=100 & entry.cdate=0x21", "seconds-plain", {"ODD.TXT": {"date": 0x21, "time": 29, "cdate": 0x21, "ctime": 29, "ctime_cs": 100}})
dated(7, "entry.ctime_cs=0 & entry.cdate=0x5821 | entry.ctime_cs=99 & entry.cdate=0x5821 | entry.ctime_cs=100 & entry.cdate=0x5821 | entry.ctime_cs=199 & entry.cdate=0x5821 | entry.ctime_cs=200 & entry.cdate=0x5821 | entry.ctime_cs=255 & entry.cdate=0x5821",
      "tenths-ignored tenths-below-100 tenths-checked tenths-as-tenths", {f"CS{c}.TXT": {"cdate": 0x5821, "ctime": 0x6000, "ctime_cs": c} for c in (0, 99, 100, 199, 200, 255)})
dated(8, "entry.cdate=0 & entry.ctime=0 & entry.ctime_cs=0 & entry.date=0x2821 & entry.adate=0x2821", "created-from-written month-0-is-none",
      {"NOCREATE.TXT": {"cdate": 0, "ctime": 0, "ctime_cs": 0, "date": 0x2821, "time": 0, "adate": 0x2821}})
DATES = "entry.adate=0 & entry.date=0x2821 & entry.cdate>=1 | entry.adate=0x2821 & entry.date=0x2821 & entry.cdate=0x2821 | entry.adate=0x2822 | entry.adate=0x279F"
WRITTEN = {"date": 0x2821, "time": 0, "cdate": 0x2821}


def access_dates(earlier):
    return {"UNSET.TXT": {"adate": 0, **WRITTEN}, "SAME.TXT": {"adate": 0x2821, **WRITTEN}, "LATER.TXT": {"adate": 0x2822, **WRITTEN}, "EARLIER.TXT": {"adate": earlier, **WRITTEN}}


dated(9, DATES, "access-is-written", access_dates(0x2820))     # 0x2820 is 2000-01-00, no date: the one before the others is on fat-32-access-dates
dated(10, "entry.cdate=0 & entry.ctime=0 & entry.ctime_cs=0 & entry.adate=0 & entry.date=0x2821", "created-from-written access-0-is-written",
      {"DOS.TXT": {"cdate": 0, "ctime": 0, "ctime_cs": 0, "adate": 0, "date": 0x2821, "time": 0}})
dated(11, "entry.adate=0xFF9F & entry.date=0x2821", "year-6-bits", {"ACCESS.TXT": {"adate": 0xFF9F, "date": 0x2821, "time": 0}})
dated(12, "entry.date=0x46CF & entry.time=0x645C", "seconds-plain", {"NORMAL.TXT": {"date": 0x46CF, "time": 0x645C}})
dated(13, "entry.day=0 & entry.month=6 | entry.month=0 & entry.day=15", "month-0-is-none", {"DAY0.TXT": {"date": 0x46C0, "time": 0x645C}, "MONTH0.TXT": {"date": 0x460F, "time": 0x645C}})
dated(14, "entry.time=0 & entry.date=0x46CF | entry.time=0xBF7D & entry.date=0x46CF", "time-0-is-none seconds-plain",
      {"MIDNIGHT.TXT": {"date": 0x46CF, "time": 0}, "LAST.TXT": {"date": 0x46CF, "time": 0xBF7D}})
with t.case("TIME-017", "entry.type=dir & dir.dot & !dir.dots_like_entry & dir.dot_date=0x3C21", "dir-time-from-dot"):
    t.mk("SUBDIR")
    t.w("SUBDIR/INSIDE.TXT", 470)
    for a, v in (("0+date", 0x3C21), ("0+time", 0), ("0+adate", 0x3C21), ("1+date", 0x3E43), ("1+time", 0x20A3)):
        t.ed("set", f"dir:@/SUBDIR:{a}", hex(v))
with t.case("TIME-018", "lfn.valid & lfn.slots=2 & lfn.units=21", "long-middle-field-lost"):
    t.w("longfilename-test.txt", 480)
with t.case("TIME-019", "dir.deleted=1 & dir.files=1", "deleted-shown"):
    t.w("GONE.TXT", 490)
    t.w("STAYS.TXT", 491)
    t.vm("sync")
    t.rm("GONE.TXT")
dated(21, "entry.month=13 | entry.month=14 | entry.month=15", "month-clamped", {f"MONTH{m}.TXT": {"date": 0x4601 | m << 5, "time": 0x645C} for m in (13, 14, 15)})
dated(22, "entry.time=0xFFFF | entry.second=30 | entry.minute=60 | entry.hour=24", "time-clamped",
      {"ALL.TXT": {"date": 0x46CF, "time": 0xFFFF}, "SECOND.TXT": {"date": 0x46CF, "time": 0x1E}, "MINUTE.TXT": {"date": 0x46CF, "time": 60 << 5}, "HOUR.TXT": {"date": 0x46CF, "time": 24 << 11}})

d = Image("fat-32-access-dates", "32", defer=True, variant="earlier", purpose="Access dates that are unset, the day of the last write, the day after it and the day before it (1999-12-31), on FAT32.")
with d.case("TIME-009", DATES, "access-is-written"):
    for k, (name, fields) in enumerate(access_dates(0x279F).items()):
        times(d, name, 390 + k, **fields)

with g.case("TIME-015", "entry.starthi=0x5AA5 & entry.cdate=0x4321 & entry.adate=0x4321 & entry.ctime=0x8000 & entry.ctime_cs=100", "start-high-always"):
    times(g, "TIME.TXT", 900, ctime_cs=0x64, ctime=0x8000, cdate=0x4321, adate=0x4321, starthi=0x5AA5)

im = Image("fat-16-times-as-msdos", "16", mtype="msdos", purpose="An entry with an access and a creation date of its own, read by the msdos driver, which shows neither.")
with im.case("TIME-016", "entry.date=0x46CF & entry.time=0x645C & entry.adate=0x4422 & entry.cdate=0x4264", "msdos-access-date"):
    times(im, "TIME.TXT", 700, date=0x46CF, time=0x645C, ctime=0x4000, cdate=0x4264, adate=0x4422, ctime_cs=0)

im = Image("fat-12-label-times", None, ["mkfs.fat", *SERIAL, "-F", "12", "-n", "TIMELBL", "$IMG"], "1440K", purpose="The label entry as mkfs.fat --invariant dates it: one time in all its fields.")
im.base = "12"
with im.case("TIME-020", "label.text=TIMELBL & label.date>=1 & label.cdate>=1 & label.adate>=1", "label-shown", root=True, held="mkfs.fat gives the entry its times"):
    pass
with im.case("LABEL-015", "label.attr=8 & label.start=0 & label.size=0 & label.ctime>=1 & label.cdate>=1 & label.adate>=1 & label.time>=1", "-",
             "a label is no file and no name of one: a reader that lists it, or shows other bytes for it, is wrong", root=True, held="mkfs.fat gives the entry its times"):
    pass
im.w("FILE.TXT", 700)

# ---- times of a volume mounted for a zone of its own
z = Image("fat-16-times-in-a-zone", "16", defer=True, mount=["time_offset=-330"], purpose="Times around the ends of a day, a leap day and the last year, on FAT16 read with time_offset=-330: the stored times are 5 h 30 min behind UTC.")
with z.case("TIME-023", "entry.date=0x46CF & entry.time=0x645C | entry.date=0x305C & entry.time=0xBBC0 | entry.date=0xFF9F & entry.time=0xBF7D", "zone-ignored zone-reversed zone-day-kept zone-not-for-access time-ends-2107",
            "the driver adds the offset of the mount to every time, over the ends of day, month and year"):
    for k, (name, date, time, adate) in enumerate((("NOON.TXT", 0x46CF, 0x645C, 0x46CF), ("ACCESS.TXT", 0x46CF, 0x645C, 0x305C),
                                                   ("LEAPDAY.TXT", 0x305C, 0xBBC0, 0x305C), ("LAST.TXT", 0xFF9F, 0xBF7D, 0xFF9F))):
        times(z, name, 700 + k, date=date, time=time, cdate=date, ctime=time, adate=adate, ctime_cs=0)
