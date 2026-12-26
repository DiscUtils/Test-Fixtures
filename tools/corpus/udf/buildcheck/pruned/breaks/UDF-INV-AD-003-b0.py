ID = 'UDF-INV-AD-003'; ELEMENT = 0
BASE = 'UDF-AD-009-r0'; CHECKSUM = 'recompute'
kept = {}
def chain(v):
    blocks = v.free(16)                                   # B2..B17
    original = v.get('aed:0:/a')
    for k, block in enumerate(blocks):
        d = bytearray(original)
        if k < 15:                                        # B2..B16: the edited AED 1, naming the next block
            d[20:24] = (8).to_bytes(4, 'little')
            d[24:28] = (0xC0000000 | v.bs).to_bytes(4, 'little')
            d[28:32] = blocks[k + 1].to_bytes(4, 'little')
        d[12:16] = block.to_bytes(4, 'little')
        place = [((v.pstart(0) + block) * v.bs, v.bs)]
        v.poke(place, bytes(d))
        v.seal(place)
    for block in blocks:
        at = 24 + block // 8
        v.put('sbd', at, bytes([v.get('sbd')[at] & ~(1 << block % 8) & 0xFF]))
    v.seal('sbd')
    v.put('lvidfree', 0, (v.num('lvidfree', 0) - 16).to_bytes(4, 'little'))
    v.seal('lvid')
    kept['b2'] = blocks[0]
PREP = chain
EDITS = [dict(at='aed:0:/a', offset=20, size=4, value=8, old=16),
         dict(at='aed:0:/a+24', offset=0, size=4, value=lambda v: 0xC0000000 | v.bs),
         dict(at='aed:0:/a+24', offset=4, size=4, value=lambda v: kept['b2'])]
SUBJECT = '/a'
