# The first fragment of a compressed block says 4096 bytes more than it has, so the later ones begin in the next block. There, at each of
# those places, stands a fragment of the same length of another block. The recipe's size of 4061 leads past the end of the block, to nothing.
def longer(b, size):
    """The LZ4 block `b` in exactly `size` bytes, or None: its last match ends earlier, and what it held stands behind it as literals."""
    text, at, seqs = ld.lz4_block(b, 4096), 0, []
    def ext(n):
        nonlocal at
        while n >= 15:
            at += 1
            n += b[at - 1]
            if b[at - 1] < 255:
                break
        return n
    while at < len(b):
        start, token = at, b[at]
        at += 1
        n = ext(token >> 4)
        lit, at = b[at:at + n], at + n
        if at < len(b):
            off, at = b[at:at + 2], at + 2
            seqs.append((start, lit, off, ext(token & 15) + 4))
        else:
            tail = len(lit)
    num = lambda n: b'' if n < 15 else bytes([255] * ((n - 15) // 255) + [(n - 15) % 255])
    start, lit, off, match = seqs[-1]
    for k in range(match - 3):
        m, n = match - k - 4, tail + k
        x = b[:start] + bytes([min(len(lit), 15) << 4 | min(m, 15)]) + num(len(lit)) + lit + off + num(m) + bytes([min(n, 15) << 4]) + num(n) + text[-n:]
        if len(x) == size:
            assert ld.lz4_block(x, 4096) == text
            return x


v = ld.Vdo(lv('vg/vpool0_vdata'))
assert v.formatted and v.geometry['bio_offset'] == 0
pages, entries = v.pages()
used = {pbn for _, pbn, _ in entries}
packed = sorted({pbn for _, pbn, state in entries if state > 1})
raw = {n: v.dev.read(n * 4096, 4096) for n in packed}
sizes = {n: struct.unpack_from('<14H', raw[n], 8) for n in packed}
parts = [(n, raw[n][36 + sum(sizes[n][:k]):][:sizes[n][k]]) for n in packed for k in range(14) if sizes[n][k]]
best = (0, None, None)
for a in packed:      # how the blocks are packed differs from build to build: the one with the most places filled
    if a + 1 in used or not sizes[a][1]:
        continue
    own, left, other, at, filled = {b for n, b in parts if n == a}, list(parts), bytearray(4096), 36 + sizes[a][0], 0
    for n in sizes[a][1:]:
        k, b = next(((k, x) for k, (m, b) in enumerate(left) if m != a and b not in own and 0 <= n - len(b) for x in [longer(b, n)] if x), (None, None))
        if n and b:
            del left[k]
            other[at:at + n] = b
            filled += 1
        at += n
    if filled > best[0]:
        best = (filled, a, other)
filled, a, other = best
assert filled, 'no place that a fragment of another block fits'
edit('lv:vg/vpool0_vdata:+%d=hex:%s' % ((a + 1) * 4096, other.hex()))
edit('lv:vg/vpool0_vdata:+%d=le16:%d' % (a * 4096 + 8, sizes[a][0] + 4096))
