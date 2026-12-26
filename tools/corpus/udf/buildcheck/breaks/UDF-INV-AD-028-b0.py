ID = 'UDF-INV-AD-028'; ELEMENT = 0
BASE = 'UDF-AD-009-r0'; CHECKSUM = 'none'
def data(v):
    text = lambda n: (b'Plain text of a file, not a descriptor. ' * 13)[:n]
    b = v.lbn('data:/b')
    ads = b''.join(x.to_bytes(4, 'little') for x in (16, v.bs, b, v.bs, b + 1))
    return text(20) + ads + text(v.bs - 40)
EDITS = [dict(at='aed:0:/a', offset=0, size=512, value=data)]
SUBJECT = '/a'
