ID = 'UDF-INV-SPARING-006'; ELEMENT = 1
BASE = 'UDF-SPARING-001-r0'; CHECKSUM = 'recompute'
EDITS = [dict(at='st:0', offset=12, size=4, value=lambda v: v.num('st:0', 12, 4) + 1)]
CONTROL = [dict(at='st:1', offset=12, size=4, value=lambda v: v.num('st:1', 12, 4) + 1)]
# no entry of the base's tables is in use, so a table that is not read changes nothing: move the packet of the file set
# descriptor to a spare one through entry 0 of both tables, and clear the old place
def relocated(v):
    packet = v.lbn('fsd') // 32 * 32
    old, new = (v.pstart(0) + packet) * v.bs, v.num('st:0', 60) * v.bs
    v.copy('bytes:%d:%d' % (old, 32 * v.bs), 'bytes:%d:%d' % (new, 32 * v.bs))
    for t in ('st:0', 'st:1'):
        v.put(t, 56, packet.to_bytes(4, 'little'))
        v.seal(t)
    v.put('bytes:%d:%d' % (old, 32 * v.bs), 0, bytes(32 * v.bs))
ENTRIES = {0: dict(state=relocated)}
