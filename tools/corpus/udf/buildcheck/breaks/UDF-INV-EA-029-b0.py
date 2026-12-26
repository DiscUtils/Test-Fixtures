ID = 'UDF-INV-EA-029'; ELEMENT = 0
BASE = 'UDF-EA-012-r0'; CHECKSUM = 'recompute'
EDITS = [
    dict(at='ea:/dev0+56', offset=0, size=4, value=lambda v: bytes(2) + v.get('fe:/dev0')[232:234], extra=True, why='the device specification moves 2 bytes up'),
    dict(at='fe:/dev0', offset=232 + 4, size=56, value=lambda v: v.get('fe:/dev0')[234:288] + bytes(2), extra=True, why='its rest and 2 zero bytes'),
    dict(at='ea:/dev0+24', offset=8, size=4, value=34, old=32),
    dict(at='fe:/dev0', offset=168, size=4, value=116, old=112, extra=True, why='L_EA'),
    dict(at='fe:/dev0', offset=10, size=2, value=276, old=272, extra=True, why='descCRCLength'),
    dict(at='eahd:/dev0', offset=16, size=4, value=116, old=112, extra=True, why='impAttrLocation'),
    dict(at='eahd:/dev0', offset=20, size=4, value=116, old=112, extra=True, why='appAttrLocation'),
]
SUBJECT = '/dev0'
