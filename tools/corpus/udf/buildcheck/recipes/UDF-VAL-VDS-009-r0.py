CASE = 'UDF-VAL-VDS-009'; ROUTE = 0
# The check holds the 127-byte maximum (16 hex + 110 characters after the id).
# img: 30-character label and long --vsid; empty: empty label; u16: compression id 16 (two CJK characters; --u16 would store the bytes as given); def: defaults.
HOST = """
$MKUDFFS --vid=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA --vsid=BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB --new-file img.img 4096
$MKUDFFS --vid= --new-file empty.img 4096
$MKUDFFS --utf8 --vid=日本 --new-file u16.img 4096
$MKUDFFS --new-file def.img 4096
"""
def hexid(b):
    return all(c in b'0123456789abcdef' for c in b)
CHECKS = [
    ('pvd', 24, 31, b'\x08' + b'A' * 30), ('pvd', 55, 1, 31),
    ('pvd', 72, 1, 8), ('pvd', 89, 110, b'B' * 110), ('pvd', 199, 1, 127),
    ('empty!pvd', 55, 1, ('mask', 0xFE, 0)),              # empty: at most the id byte
    ('u16!pvd', 24, 5, b'\x10' + '\u65e5\u672c'.encode('utf-16-be')), ('u16!pvd', 55, 1, 5),
    ('def!pvd', 24, 9, b'\x08LinuxUDF'), ('def!pvd', 72, 1, 8),
    ('def!pvd', 72, 1, lambda i: 8 if hexid(i.get('pvd')[73:89]) else 0),   # 16 hex characters
]
