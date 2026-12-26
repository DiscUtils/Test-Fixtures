CASE = 'UDF-NAME-030'; ROUTE = 0
HOST = r'''
truncate -s 4M img.img
$MKUDFFS --u8 --vid="$(printf 'caf\351')" img.img
'''
# 32-byte volIdent: 08 63 61 66 E9, zero fill, length byte 5
CHECKS = [('pvd', 24, 32, b'\x08caf\xe9' + bytes(26) + b'\x05')]
