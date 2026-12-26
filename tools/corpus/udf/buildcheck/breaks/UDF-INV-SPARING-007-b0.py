ID = 'UDF-INV-SPARING-007'; ELEMENT = 0
BASE = 'UDF-SPARING-001-r0'; CHECKSUM = 'leave-stale'
EDITS = [dict(at='st:0', offset=8, size=2, value=lambda v: v.num('st:0', 8, 2) ^ 1),
         dict(at='st:0', offset=4, size=1, value=lambda v: v.num('st:0', 4, 1) - (v.num('st:0', 8, 2) & 0xFF) + ((v.num('st:0', 8, 2) ^ 1) & 0xFF) & 0xFF)]
CONTROL = [dict(at='st:1', offset=8, size=2, value=lambda v: v.num('st:1', 8, 2) ^ 1, tag='leave-stale'),
           dict(at='st:1', offset=4, size=1, value=lambda v: v.num('st:1', 4, 1) - (v.num('st:1', 8, 2) & 0xFF) + ((v.num('st:1', 8, 2) ^ 1) & 0xFF) & 0xFF, tag='leave-stale')]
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
