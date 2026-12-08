"""Make the game see 'no network': Diag_GetNetworkType() returns null and the
ACCESS_NETWORK_STATE permission is stripped from the manifest."""
import re

# 1) Diag_GetNetworkType -> null
p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidGameApp.smali'
s = open(p, encoding='utf-8').read()
if 'NETOFF' not in s:
    old = """.method public Diag_GetNetworkType()Ljava/lang/String;
    .locals 5

    .prologue
    .line 1419
    const-string v2, "UNKNOWN"
"""
    new = """.method public Diag_GetNetworkType()Ljava/lang/String;
    .locals 5

    .prologue
    # NETOFF
    const/4 v2, 0x0

    return-object v2

    .line 1419
    const-string v2, "UNKNOWN"
"""
    assert s.count(old) == 1, s.count(old)
    s = s.replace(old, new)
    open(p, 'w', encoding='utf-8').write(s)
    print('Diag_GetNetworkType -> null')
else:
    print('smali already patched')

# 2) strip ACCESS_NETWORK_STATE
mp = r'dec175f\AndroidManifest.xml'
m = open(mp, encoding='utf-8').read()
tok = '<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE"/>'
n = m.count(tok)
lines = [l for l in m.splitlines(True) if tok not in l]
m2 = ''.join(lines)
print('ACCESS_NETWORK_STATE removed:', n, '-> remaining', m2.count('ACCESS_NETWORK_STATE'))
open(mp, 'w', encoding='utf-8').write(m2)
