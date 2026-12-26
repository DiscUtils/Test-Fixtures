ID = 'UDF-INV-VRS-014'; ELEMENT = 0
BASE = 'UDF-VRS-001-r0'; CHECKSUM = 'none'
# the record's fourth edit is one edit repeated for k=3..63: k=4..63 are marked extra
def slot(k, ident, old=bytes(5), **more):
    return dict(at='vrs:%d' % k, offset=1, size=5, value=ident, old=old, **more)
EDITS = ([slot(0, b'CD001', b'BEA01'), slot(1, b'CD001', b'NSR03'), slot(2, b'CD001', b'TEA01'), slot(3, b'CD001')] +
         [slot(k, b'CD001', extra='slot of the fourth edit, k=3..63') for k in range(4, 64)] +
         [slot(64, b'BEA01'), slot(65, b'NSR03'), slot(66, b'TEA01')])
