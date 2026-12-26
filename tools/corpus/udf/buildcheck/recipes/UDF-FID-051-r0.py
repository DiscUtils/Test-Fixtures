CASE = 'UDF-FID-051'; ROUTE = 0
BY = 'genisoimage'
HOST = '''
mkdir -p tree/sub
echo one >tree/a.txt; echo two >tree/LongMixedCaseName.dat; echo three >tree/sub/inner.txt
$GENISOIMAGE -quiet -udf -o img.img tree
'''
# every FID of the two directories: version 1 (offset 16), characteristics (18: 2 directory, 0x0A parent, so no HIDDEN
# or DELETED), ICB extLength (20), no implementation use (36); names in compression ID 8 (38)
CHECKS = [('nfids:/', 0, 4, 4), ('nfids:/sub', 0, 4, 2)]
for name, chars in (('', 0x0A), ('a.txt', 0), ('LongMixedCaseName.dat', 0), ('sub', 2), ('sub/', 0x0A), ('sub/inner.txt', 0)):
    f = 'fid:/' + name
    CHECKS += [(f, 16, 2, 1), (f, 18, 1, chars), (f, 20, 4, 2048), (f, 36, 2, 0)]
    if chars != 0x0A:
        CHECKS += [(f, 38, 1, 8), (f, 19, 1, 1 + len(name.rpartition('/')[2]))]
    else:
        CHECKS += [(f, 19, 1, 0)]
# UDF 1.02 bridge: NSR02 between BEA01 and TEA01, after the ISO 9660 descriptors; LVID revisions 0x0102
CHECKS += [('lvidiu', 40, 2, 0x102), ('lvidiu', 42, 2, 0x102)]
