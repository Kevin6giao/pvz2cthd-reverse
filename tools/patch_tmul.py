"""Scale Util_GetElapsedRealtime (native's second-resolution clock) so the
30s cloud-login timeout elapses almost immediately."""
p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidGameApp.smali'
s = open(p, encoding='utf-8').read()

if 'TMUL' in s:
    print('already patched')
    raise SystemExit(0)

old = """    .line 432
    .local v0, "elapse":J
    return-wide v0
.end method
"""
new = """    .line 432
    .local v0, "elapse":J
    # TMUL
    const-wide/16 v4, 0x3c

    mul-long/2addr v0, v4

    return-wide v0
.end method
"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
open(p, 'w', encoding='utf-8').write(s)
print('TMUL x60 applied')
