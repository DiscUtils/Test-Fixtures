"""ATTR and TIME: the attribute byte, byte 12 and the time fields of an entry (designlib.py)."""
from designlib import SERIAL, Image

g = Image("fat-val-16-attributes", "16", purpose="Every attribute bit, alone and together, and byte 12 of an entry, on a FAT16 volume that Linux wrote; the values that Linux does not write are edited in.")
for n, val, m, cid in ((1, 0x00, "attr-zero-skipped", "FAT-VAL-ATTR-001"), (2, 0x01, "attr-ro-hidden-swapped", "FAT-VAL-ATTR-002"), (3, 0x02, "hidden-skipped", "FAT-VAL-ATTR-003"),
                       (4, 0x04, "", None), (5, 0x20, "attr-low-5-bits", "FAT-VAL-ATTR-004")):
    with g.case(cid, f"entry.type=file & entry.attr={val}", m) if cid else g.left("FAT-ATTR-004"):
        g.w("HELLO.TXT", 600 + n)
        g.attr("HELLO.TXT", val)
with g.case("FAT-VAL-ATTR-005", "entry.attr=0x10 | entry.attr=0x30", "dir-by-equality"):
    for d in ("PLAIN", "ARCHIVE"):
        g.mk(d)
        g.w(f"{d}/IN {d}.TXT", 650)
    g.attr("ARCHIVE", 0x30)
with g.left("FAT-ATTR-007"):
    for v in (0x07, 0x27):
        g.w(f"HELLO{v:02X}.TXT", 700 + v)
        g.attr(f"HELLO{v:02X}.TXT", v)
with g.left("FAT-ATTR-008"):
    for v in (0x11, 0x16):
        g.mk(f"DIR{v:02X}")
        g.w(f"DIR{v:02X}/INSIDE.TXT", 700 + v)
        g.attr(f"DIR{v:02X}", v)
with g.left("FAT-ATTR-010"):
    for v in (0x60, 0xA0, 0xE0):
        g.w(f"FILE{v:02X}.TXT", 500 + v)
        g.ed("set", f"entry:@/FILE{v:02X}.TXT+attr", hex(v))
with g.case("FAT-VAL-ATTR-006", "dir.deleted=6 & dir.files=1", "deleted-shown"):
    for k in range(6):
        g.w(f"F{k + 1}.TXT", 300 + k)
    g.w("LIVE.TXT", 400)
    for k in range(6):
        g.ed("delete", f"@/F{k + 1}.TXT")
        g.ed("set", f"dir:@:{k + 2}+attr", hex(1 << k))
with g.left("FAT-ATTR-013"):
    for n, v in (("A.TXT", 0x01), ("B.TXT", 0x80), ("C.TXT", 0xC7), ("Long Name Test.txt", 0x20)):
        g.w(n, 300 + v)
        g.ed("set", f"entry:@/{n}+ntres", hex(v))
with g.left("FAT-ATTR-015"):
    g.w("Long Name Test.txt", 900)
with g.left("FAT-ATTR-016"):
    g.mk("SUBDIR")
    g.w("SUBDIR/BEFORE.TXT", 500)
    g.w("SUBDIR/SUBLABEL", 0)
    g.w("SUBDIR/BEHIND.TXT", 520)
    g.ed("set", "entry:@/SUBDIR/SUBLABEL+attr", "0x08")




im = Image("fat-val-label-008", None, ["mkfs.fat", *SERIAL, "-F", "12", "-n", "TESTLABEL", "$IMG"], "1440K", variant="28", purpose="The volume label entry with attribute 0x28, before files of the root.")
im.base = "12"
with im.case("FAT-VAL-LABEL-008", " | ".join(f"label.attr=0x{x} & label.count=1" for x in ("08", "09", "0A", "0C", "0E", "28")), "label-shown", root=True,
             held="the format command writes the label with attribute 08; the edit gives it another"):
    im.w("FILE.TXT", 700)
    im.w("A long file name.txt", 800)
    im.ed("set", "dir:/:0+attr", "0x28")


# ---- times
t = Image("fat-val-32-times", "32", defer=True, purpose="The date and time fields of an entry at their ends, past them and unset, on FAT32; read in UTC.")


def times(im, name, size, **fields):
    im.w(name, size)
    for k, v in fields.items():
        im.ed("set", f"entry:@/{name}+{k}", hex(v))


def dated(n, cid, rule, mistakes, files, shows=""):
    """`n`: the number of the folder on the disk. Without a case: files that stay for none."""
    with t.case(cid, rule, mistakes, shows) if cid else t.left(f"FAT-TIME-{n:03}"):
        for k, (name, fields) in enumerate(files.items()):
            times(t, name, 300 + 10 * n + k, **fields)


dated(1, "FAT-VAL-TIME-001", "entry.date=0x0021 & entry.time=0", "time-min-is-none", {"FIRST.TXT": {"date": 0x21, "time": 0}})
dated(2, "FAT-VAL-TIME-002", "entry.date=0 & entry.time=0", "month-0-is-none", {"UNSET.TXT": {"date": 0, "time": 0}})
dated(3, "FAT-VAL-TIME-003", "entry.date=0xFF9F & entry.time=0xBF7D", "year-6-bits", {"LAST.TXT": {"date": 0xFF9F, "time": 0xBF7D}})
dated(4, "FAT-VAL-TIME-004", "entry.year=120 & entry.month=2 & entry.day=29 | entry.year=119 & entry.month=12 & entry.day=31 | entry.year=120 & entry.month=3", "leap-2100",
      {"Y2099.TXT": {"date": 0xEF9F, "time": 0}, "Y2100JAN.TXT": {"date": 0xF021, "time": 0}, "Y2100FEB.TXT": {"date": 0xF05D, "time": 0}, "Y2100MAR.TXT": {"date": 0xF061, "time": 0},
       "Y2101.TXT": {"date": 0xF221, "time": 0}})
dated(5, "FAT-VAL-TIME-005", "entry.month=2 & entry.day=29 & entry.year=20 | entry.month=2 & entry.day=29 & entry.year=0 | entry.month=2 & entry.day=29 & entry.year=4 | entry.month=2 & entry.day=29 & entry.year=1",
      "leap-2000-none", {f"Y{1980 + y}.TXT": {"date": y << 9 | 0x5D, "time": 0x6000} for y in (20, 4, 0, 1)})
dated(6, None, None, "", {"ODD.TXT": {"date": 0x21, "time": 29, "cdate": 0x21, "ctime": 29, "ctime_cs": 100}})
dated(7, "FAT-VAL-TIME-006", "entry.ctime_cs=0 & entry.cdate=0x5821 | entry.ctime_cs=99 & entry.cdate=0x5821 | entry.ctime_cs=100 & entry.cdate=0x5821 | entry.ctime_cs=199 & entry.cdate=0x5821 | entry.ctime_cs=200 & entry.cdate=0x5821 | entry.ctime_cs=255 & entry.cdate=0x5821",
      "tenths-ignored tenths-below-100 tenths-checked tenths-as-tenths", {f"CS{c}.TXT": {"cdate": 0x5821, "ctime": 0x6000, "ctime_cs": c} for c in (0, 99, 100, 199, 200, 255)})
dated(8, None, None, "",
      {"NOCREATE.TXT": {"cdate": 0, "ctime": 0, "ctime_cs": 0, "date": 0x2821, "time": 0, "adate": 0x2821}})
DATES = "entry.adate=0 & entry.date=0x2821 & entry.cdate>=1 | entry.adate=0x2821 & entry.date=0x2821 & entry.cdate=0x2821 | entry.adate=0x2822 | entry.adate=0x279F"
WRITTEN = {"date": 0x2821, "time": 0, "cdate": 0x2821}


def access_dates(earlier):
    return {"UNSET.TXT": {"adate": 0, **WRITTEN}, "SAME.TXT": {"adate": 0x2821, **WRITTEN}, "LATER.TXT": {"adate": 0x2822, **WRITTEN}, "EARLIER.TXT": {"adate": earlier, **WRITTEN}}


dated(9, "FAT-VAL-TIME-007", DATES, "access-is-written", access_dates(0x2820))     # 0x2820 is 2000-01-00, no date: the one before the others is on fat-32-access-dates
dated(10, "FAT-VAL-TIME-008", "entry.cdate=0 & entry.ctime=0 & entry.ctime_cs=0 & entry.adate=0 & entry.date=0x2821", "created-from-written access-0-is-written",
      {"DOS.TXT": {"cdate": 0, "ctime": 0, "ctime_cs": 0, "adate": 0, "date": 0x2821, "time": 0}})
dated(11, None, None, "", {"ACCESS.TXT": {"adate": 0xFF9F, "date": 0x2821, "time": 0}})
dated(12, "FAT-VAL-TIME-009", "entry.date=0x46CF & entry.time=0x645C", "seconds-plain", {"NORMAL.TXT": {"date": 0x46CF, "time": 0x645C}})
dated(13, None, None, "", {"DAY0.TXT": {"date": 0x46C0, "time": 0x645C}, "MONTH0.TXT": {"date": 0x460F, "time": 0x645C}})
dated(14, None, None, "",
      {"MIDNIGHT.TXT": {"date": 0x46CF, "time": 0}, "LAST.TXT": {"date": 0x46CF, "time": 0xBF7D}})
with t.left("FAT-TIME-017"):
    t.mk("SUBDIR")
    t.w("SUBDIR/INSIDE.TXT", 470)
    for a, v in (("0+date", 0x3C21), ("0+time", 0), ("0+adate", 0x3C21), ("1+date", 0x3E43), ("1+time", 0x20A3)):
        t.ed("set", f"dir:@/SUBDIR:{a}", hex(v))
with t.left("FAT-TIME-018"):
    t.w("longfilename-test.txt", 480)
with t.left("FAT-TIME-019"):
    t.w("GONE.TXT", 490)
    t.w("STAYS.TXT", 491)
    t.vm("sync")
    t.rm("GONE.TXT")
dated(21, "FAT-VAL-TIME-010", "entry.month=13 | entry.month=14 | entry.month=15", "month-clamped", {f"MONTH{m}.TXT": {"date": 0x4601 | m << 5, "time": 0x645C} for m in (13, 14, 15)})
dated(22, "FAT-VAL-TIME-011", "entry.time=0xFFFF | entry.second=30 | entry.minute=60 | entry.hour=24", "time-clamped",
      {"ALL.TXT": {"date": 0x46CF, "time": 0xFFFF}, "SECOND.TXT": {"date": 0x46CF, "time": 0x1E}, "MINUTE.TXT": {"date": 0x46CF, "time": 60 << 5}, "HOUR.TXT": {"date": 0x46CF, "time": 24 << 11}})

d = Image("fat-val-time-007", "32", defer=True, variant="earlier", purpose="Access dates that are unset, the day of the last write, the day after it and the day before it (1999-12-31), on FAT32.")
with d.case("FAT-VAL-TIME-007", DATES, "access-is-written"):
    for k, (name, fields) in enumerate(access_dates(0x279F).items()):
        times(d, name, 390 + k, **fields)

with g.left("FAT-TIME-015"):
    times(g, "TIME.TXT", 900, ctime_cs=0x64, ctime=0x8000, cdate=0x4321, adate=0x4321, starthi=0x5AA5)


# ---- times of a volume mounted for a zone of its own
z = Image("fat-val-time-012", "16", defer=True, mount=["time_offset=-330"], purpose="Times around the ends of a day, a leap day and the last year, on FAT16 read with time_offset=-330: the stored times are 5 h 30 min behind UTC.")
with z.case("FAT-VAL-TIME-012", "entry.date=0x46CF & entry.time=0x645C | entry.date=0x305C & entry.time=0xBBC0 | entry.date=0xFF9F & entry.time=0xBF7D", "zone-ignored zone-reversed zone-day-kept zone-not-for-access time-ends-2107",
            "the driver adds the offset of the mount to every time, over the ends of day, month and year"):
    for k, (name, date, time, adate) in enumerate((("NOON.TXT", 0x46CF, 0x645C, 0x46CF), ("ACCESS.TXT", 0x46CF, 0x645C, 0x305C),
                                                   ("LEAPDAY.TXT", 0x305C, 0xBBC0, 0x305C), ("LAST.TXT", 0xFF9F, 0xBF7D, 0xFF9F))):
        times(z, name, 700 + k, date=date, time=time, cdate=date, ctime=time, adate=adate, ctime_cs=0)
