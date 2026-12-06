p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidGameApp.smali'
s = open(p, encoding='utf-8').read()

old = '''.method public Diag_GetNetworkType()Ljava/lang/String;
    .locals 5

    .prologue
    .line 1419
    const-string v2, "UNKNOWN"
'''
new = '''.method public Diag_GetNetworkType()Ljava/lang/String;
    .locals 5

    .prologue
    # NETOFF2
    const-string v2, "NONE"

    return-object v2

    .line 1419
    const-string v2, "UNKNOWN"
'''
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
open(p, 'w', encoding='utf-8').write(s)
print('Diag_GetNetworkType -> NONE')
