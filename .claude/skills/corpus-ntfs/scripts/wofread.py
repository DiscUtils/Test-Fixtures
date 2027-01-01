"""The two codecs of files compressed by the Windows Overlay Filter, for ntfsread.py: XPRESS with Huffman codes (MS-XCA 2.2) and LZX as WIM files hold it.
One call decodes one chunk. A stream that no codec can produce raises ValueError or IndexError. Checked against the content that Server 2025 lists."""
import struct

U = struct.unpack_from


def decoder(lengths):
    """{(length, code): symbol} of a canonical Huffman code, and the share of the code space that it fills (2^16 is all)."""
    table, code, last, filled = {}, 0, 0, 0
    for n, s in sorted((n, s) for s, n in enumerate(lengths) if n):
        code <<= n - last
        last = n
        table[n, code] = s
        code += 1
        filled += 1 << 16 - n
    return table, filled


def xpress(data, size, check_table=True):
    out, p = bytearray(), 0
    while len(out) < size:
        if p + 260 > len(data):
            raise ValueError("XPRESS block cut")
        lengths = [data[p + i // 2] >> 4 * (i & 1) & 15 for i in range(512)]
        table, filled = decoder(lengths)
        if check_table and filled != 1 << 16:
            raise ValueError("XPRESS code table")
        p += 256
        bits = U("<H", data, p)[0] << 16 | U("<H", data, p + 2)[0]
        extra, p = 16, p + 4

        def drop(n):
            nonlocal bits, extra, p
            bits = bits << n & 0xFFFFFFFF
            extra -= n
            if extra < 0:
                word = U("<H", data, p)[0] if p + 2 <= len(data) else 0
                bits |= word << -extra
                extra += 16
                p += 2

        end = min(size, len(out) + 65536)
        while len(out) < end:
            for n in range(1, 16):
                s = table.get((n, bits >> 32 - n))
                if s is not None:
                    break
            else:
                raise ValueError("XPRESS code")
            drop(n)
            if s < 256:
                out.append(s)
                continue
            s -= 256
            length, width = s & 15, s >> 4
            if length == 15:
                length = data[p]
                p += 1
                if length == 255:
                    length = U("<H", data, p)[0]
                    p += 2
                    if length < 15:
                        raise ValueError("XPRESS length")
                    length -= 15
                length += 15
            length += 3
            back = (1 << width) + (bits >> 32 - width if width else 0)
            drop(width)
            if back > len(out):
                raise ValueError("XPRESS back reference")
            for _ in range(length):
                out.append(out[-back])
    return bytes(out[:size])


def lzx(data, size, translate=True):
    out, p, bits, have = bytearray(), 0, 0, 0

    def take(n):
        nonlocal p, bits, have
        while have < n:
            word = U("<H", data, p)[0] if p + 2 <= len(data) else 0
            bits, have, p = bits << 16 | word, have + 16, p + 2
        have -= n
        v = bits >> have
        bits &= (1 << have) - 1
        return v

    def symbol(table):
        code = 0
        for n in range(1, 17):
            code = code << 1 | take(1)
            if (n, code) in table:
                return table[n, code]
        raise ValueError("LZX code")

    def read_lengths(lengths, lo, hi):
        pre = decoder([take(4) for _ in range(20)])[0]
        i = lo
        while i < hi:
            z = symbol(pre)
            if z == 17 or z == 18:
                for _ in range(take(4) + 4 if z == 17 else take(5) + 20):
                    lengths[i] = 0
                    i += 1
            elif z == 19:
                n = take(1) + 4
                v = (lengths[i] - symbol(pre)) % 17
                for _ in range(n):
                    lengths[i] = v
                    i += 1
            else:
                lengths[i] = (lengths[i] - z) % 17
                i += 1

    main, length_lengths, r = [0] * 496, [0] * 249, [1, 1, 1]
    while len(out) < size:
        kind = take(3)
        block = 32768 if take(1) else take(16)
        if not block:
            raise ValueError("LZX block size")
        if kind == 3:
            take(have % 16 or 16)
            p -= have // 8          # words read ahead are given back
            bits = have = 0
            r = list(U("<3I", data, p))
            p += 12
            piece = data[p:p + block]
            if len(piece) != block:
                raise ValueError("LZX block cut")
            out += piece
            p += block + (block & 1)
            continue
        if kind not in (1, 2):
            raise ValueError("LZX block type")
        aligned = decoder([take(3) for _ in range(8)])[0] if kind == 2 else None
        read_lengths(main, 0, 256)
        read_lengths(main, 256, 496)
        main_table = decoder(main)[0]
        read_lengths(length_lengths, 0, 249)
        length_table = decoder(length_lengths)[0]
        end = len(out) + block
        while len(out) < end:
            s = symbol(main_table)
            if s < 256:
                out.append(s)
                continue
            slot, length = s - 256 >> 3, s - 256 & 7
            if length == 7:
                length += symbol(length_table)
            length += 2
            if slot == 0:
                back = r[0]
            elif slot < 3:
                back = r[slot]
                r[slot] = r[0]
                r[0] = back
            else:
                width = slot // 2 - 1 if slot >= 4 else 0
                base = (2 + (slot & 1)) << width if slot >= 4 else slot
                if aligned and width >= 3:
                    value = base + (take(width - 3) << 3) + symbol(aligned)
                else:
                    value = base + take(width)
                back = value - 2
                r = [back, r[0], r[1]]
            if back > len(out) or back <= 0:
                raise ValueError("LZX back reference")
            for _ in range(length):
                out.append(out[-back])
    del out[size:]
    if translate:
        i = 0
        while i < len(out) - 10:
            if out[i] != 0xE8:
                i += 1
                continue
            v = int.from_bytes(out[i + 1:i + 5], "little", signed=True)
            if -i <= v < 12000000:
                out[i + 1:i + 5] = ((v - i if v >= 0 else v + 12000000) & 0xFFFFFFFF).to_bytes(4, "little")
            i += 5
    return bytes(out)
