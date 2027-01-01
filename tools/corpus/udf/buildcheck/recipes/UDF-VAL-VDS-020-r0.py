CASE = 'UDF-VAL-VDS-020'; ROUTE = 0
# one image per value of the route; 1024 blocks chosen
HOST = '''
$MKUDFFS --fullvsid=short --new-file img.img 1024
$MKUDFFS --fullvsid=zzzzzzzzzzzzzzzzLinuxUDF --new-file b.img 1024
'''
def dstr(s):
    return b'\x08' + s + bytes(126 - len(s)) + bytes([len(s) + 1])
CHECKS = [('pvd', 72, 128, dstr(b'short')), ('b!pvd', 72, 128, dstr(b'zzzzzzzzzzzzzzzzLinuxUDF'))]
