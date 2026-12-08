import sys

p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidHttpTransaction.smali'
s = open(p, encoding='utf-8').read()
old = """    mul-int/lit16 v1, p1, 0x3e8

    div-int/lit8 v1, v1, 0x2
"""
new = """    const/16 v1, 0xbb8
"""
n = s.count(old)
print('occurrences', n)
s = s.replace(old, new)
open(p, 'w', encoding='utf-8').write(s)
print('patched, const/16 count:', s.count('const/16 v1, 0xbb8'))
