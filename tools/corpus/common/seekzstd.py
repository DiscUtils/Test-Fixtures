#!/usr/bin/env python3
"""Zstd seekable format writer/verifier (spec: facebook/zstd contrib/seekable_format).

Every published fixture file (images, view, tally, dump) is <file>.zst in this format, level 8, 4 MiB frames.

  seekzstd.py compress IN OUT [--level 8] [--frame-size 4194304] [--threads T]
  seekzstd.py release  OUTDIR INDIR...   compress every fixture file of INDIRs to OUTDIR/<name>.zst, skipping done ones
  seekzstd.py verify   IN.zst ORIGINAL [--reads 200]
  seekzstd.py info     IN.zst

Layout: N independent zstd frames (each with content size + zstd content checksum),
then a skippable frame (magic 0x184D2A5E) holding the seek table:
  entries: compressed_size u32 LE, decompressed_size u32 LE  (no per-entry checksum;
  descriptor checksum flag = 0), footer: num_frames u32, descriptor u8 (0), magic 0x8F92EAB1.
Plain `zstd -d` skips the table frame and decodes the data frames.
Constant memory: one batch of frames at a time. Needs only `zstandard`, or Python 3.14's own compression.zstd.
"""
import argparse, os, random, struct, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

SKIP_MAGIC = 0x184D2A5E
SEEK_MAGIC = 0x8F92EAB1


def compress(src, dst, level, frame_size, threads):
    if frame_size < 1024 or frame_size >= 1 << 32:
        sys.exit("frame-size must be 1024..4GiB-1")
    tl = threading.local()

    def comp(chunk):
        c = getattr(tl, "c", None)
        if c is None:
            try:
                import zstandard  # only where frames are compressed or read, so tools that only list or hash need no zstd
                c = zstandard.ZstdCompressor(level=level, write_checksum=True, write_content_size=True).compress
            except ImportError:
                from compression import zstd   # Python 3.14
                how = {zstd.CompressionParameter.compression_level: level, zstd.CompressionParameter.checksum_flag: 1}
                c = lambda data: zstd.compress(data, options=how)  # noqa: E731
            tl.c = c
        return c(chunk)

    entries = []
    with open(src, "rb") as fi, open(dst, "wb") as fo, ThreadPoolExecutor(threads) as ex:
        while True:
            batch = []
            for _ in range(threads * 4):
                b = fi.read(frame_size)
                if not b:
                    break
                batch.append(b)
            if not batch:
                break
            for b, z in zip(batch, ex.map(comp, batch)):
                fo.write(z)
                entries.append((len(z), len(b)))
        body = b"".join(struct.pack("<II", c, d) for c, d in entries)
        fo.write(struct.pack("<II", SKIP_MAGIC, len(body) + 9) + body +
                 struct.pack("<IBI", len(entries), 0, SEEK_MAGIC))
    return entries


def read_table(path):
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        f.seek(size - 9)
        n, desc, magic = struct.unpack("<IBI", f.read(9))
        if magic != SEEK_MAGIC:
            sys.exit("no seekable footer")
        esz = 12 if desc & 0x80 else 8
        start = size - 9 - n * esz - 8
        f.seek(start)
        sm, fs = struct.unpack("<II", f.read(8))
        if sm != SKIP_MAGIC or fs != n * esz + 9:
            sys.exit("bad seek table header")
        raw = f.read(n * esz)
    ents = [struct.unpack_from("<II", raw, i * esz) for i in range(n)]
    return ents, start


def decompressor():
    """A function (frame bytes, content size) -> content, from the `zstandard` package or Python 3.14's own compression.zstd."""
    try:
        import zstandard
        d = zstandard.ZstdDecompressor()
        return lambda data, size: d.decompress(data, max_output_size=size)
    except ImportError:
        try:
            from compression import zstd
        except ImportError:
            raise ValueError("a .zst needs the zstandard package (or Python 3.14)") from None
        return lambda data, size: zstd.decompress(data)


def total(path):
    """The size of the content, from the seek table. ValueError for a file that has none, or not the length that it states."""
    try:
        ents, start = read_table(path)
    except (SystemExit, OSError, struct.error) as e:
        raise ValueError(f"{path}: damaged or cut off: {e}") from None
    if sum(c for c, _ in ents) != start:
        raise ValueError(f"{path}: damaged or cut off: the frames take {start} bytes, the seek table says {sum(c for c, _ in ents)}")
    return sum(d for _, d in ents)


def content(path):
    """The content of a .zst of this format, frame by frame, each checked (its checksum, its size). ValueError when it is damaged."""
    total(path)
    ents, _ = read_table(path)
    unpack = decompressor()
    with open(path, "rb") as f:
        for n, (c, d) in enumerate(ents):
            try:
                data = unpack(f.read(c), d)
            except Exception as e:   # each package has its own error
                raise ValueError(f"{path}: damaged in frame {n}: {e}") from None
            if len(data) != d:
                raise ValueError(f"{path}: damaged in frame {n}: {len(data)} bytes, the seek table says {d}")
            yield data


def info(path):
    ents, start = read_table(path)
    tot_d = sum(d for _, d in ents)
    print(f"frames={len(ents)} compressed={os.path.getsize(path)} decompressed={tot_d} "
          f"ratio={tot_d / max(1, os.path.getsize(path)):.2f} "
          f"frame(dec)={ents[0][1] if ents else 0} max_frame(comp)={max((c for c, _ in ents), default=0)}")


def read_range(f, ents, offs, coffs, dctx, off, ln):
    import bisect
    out = bytearray()
    i = bisect.bisect_right(offs, off) - 1
    end = off + ln
    while off < end and i < len(ents):
        f.seek(coffs[i])
        data = dctx.decompress(f.read(ents[i][0]), max_output_size=ents[i][1])
        a = off - offs[i]
        out += data[a:a + end - off]
        off = offs[i] + len(data)
        i += 1
    return bytes(out)


def verify(zst, orig, reads):
    ents, _ = read_table(zst)
    osz = os.path.getsize(orig)
    # 1. plain zstd -d equals original (streaming compare)
    t = time.time()
    p = subprocess.Popen(["zstd", "-dc", zst], stdout=subprocess.PIPE)
    n = 0
    with open(orig, "rb") as fo:
        while True:
            a = p.stdout.read(1 << 22)
            b = fo.read(len(a) if a else 1)
            if a != b:
                sys.exit(f"FAIL: zstd -d differs near {n}")
            if not a:
                break
            n += len(a)
    if p.wait() != 0 or n != osz:
        sys.exit("FAIL: zstd -d status/size")
    tfull = time.time() - t
    # 2. random reads through the seek table
    offs, coffs, o, c = [], [], 0, 0
    for cs, ds in ents:
        offs.append(o); coffs.append(c); o += ds; c += cs
    if o != osz:
        sys.exit("FAIL: table total != original size")
    rnd = random.Random(1)
    import zstandard
    dctx = zstandard.ZstdDecompressor()
    t = time.time()
    with open(zst, "rb") as fz, open(orig, "rb") as fo:
        for k in range(reads):
            ln = rnd.choice([512, 4096, 65536, 1 << 20])
            off = rnd.randrange(0, max(1, osz - ln))
            got = read_range(fz, ents, offs, coffs, dctx, off, ln)
            fo.seek(off)
            if got != fo.read(ln):
                sys.exit(f"FAIL: random read at {off}+{ln}")
    trand = (time.time() - t) / reads * 1000
    print(f"OK zstd-d={tfull:.1f}s random_read_avg={trand:.2f}ms ({reads} reads)")


LEVEL, FRAME = 8, 4 << 20
PUBLISHED = (".vhdx", ".vhd", ".view.jsonl", ".tally.json", ".dump.txt")


def release(outdir, indirs, threads):
    os.makedirs(outdir, exist_ok=True)
    done = failed = 0
    for d in indirs:
        for name in sorted(os.listdir(d)):
            if not name.endswith(PUBLISHED):
                continue
            out = os.path.join(outdir, name + ".zst")
            if os.path.exists(out):
                continue
            tmp = out + ".part"
            try:
                compress(os.path.join(d, name), tmp, LEVEL, FRAME, threads)
                os.replace(tmp, out)
                done += 1
            except Exception as e:
                failed += 1
                print(f"FAIL {name}: {e}")
    print(f"compressed={done} failed={failed}")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("compress"); a.add_argument("inp"); a.add_argument("out")
    a.add_argument("--level", type=int, default=LEVEL)
    a.add_argument("--frame-size", type=int, default=FRAME)
    a.add_argument("--threads", type=int, default=os.cpu_count())
    rl = sp.add_parser("release"); rl.add_argument("outdir"); rl.add_argument("indirs", nargs="+")
    rl.add_argument("--threads", type=int, default=os.cpu_count())
    v = sp.add_parser("verify"); v.add_argument("zst"); v.add_argument("orig"); v.add_argument("--reads", type=int, default=200)
    i = sp.add_parser("info"); i.add_argument("zst")
    r = ap.parse_args()
    if r.cmd == "compress":
        t = time.time()
        e = compress(r.inp, r.out, r.level, r.frame_size, r.threads)
        print(f"frames={len(e)} in={sum(d for _, d in e)} out={os.path.getsize(r.out)} time={time.time() - t:.1f}s")
    elif r.cmd == "release":
        release(r.outdir, r.indirs, r.threads)
    elif r.cmd == "verify":
        verify(r.zst, r.orig, r.reads)
    else:
        info(r.zst)


if __name__ == "__main__":
    main()
