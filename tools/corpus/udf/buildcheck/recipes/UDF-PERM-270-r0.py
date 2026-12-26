CASE = 'UDF-PERM-270'; ROUTE = 0
WRITER = ('udftools@1.3',)
# image 8 MiB chosen
HOST = '''
truncate -s 8M img.img
$MKUDFFS img.img
'''
CHECKS = [('fe:/', 44, 4, 0x7CA5)]
