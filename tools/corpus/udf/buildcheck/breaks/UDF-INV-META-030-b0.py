ID = 'UDF-INV-META-030'; ELEMENT = 0
BASE = 'UDF-META-001-r0'; CHECKSUM = 'recompute'
def past_end(v):        # partition length rounded up to the map's alignment unit (map bytes 56-57)
    unit = v.num('pmap:1', 56, 2)
    return -(-v.num('pd', 192, 4) // unit) * unit
EDITS = [dict(at='ad:$main:0', offset=4, size=4, value=past_end, old=32)]
