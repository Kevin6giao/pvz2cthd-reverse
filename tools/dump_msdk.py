import re

files = [
    r'dec175f\smali\com\talkweb\securitypay\yyb\MsdkCallback.smali',
    r'dec175f\smali\com\talkweb\securitypay\yyb\YYBManager.smali',
]
for p in files:
    s = open(p, encoding='utf-8', errors='replace').read()
    print('=' * 25, p)
    for m in re.findall(r'^\.method[^\n]*', s, re.M):
        print(m)
    print('--- const-strings:')
    for m in re.finditer(r'const-string [vp]\d+, "(.*?)"', s):
        t = m.group(1)
        if len(t) < 80:
            print('   ', t)
