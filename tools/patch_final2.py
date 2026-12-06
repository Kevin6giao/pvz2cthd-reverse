"""Wire up native-side fast-forward: FAKE_SUCCESS (so the dead HTTP endpoint is
hit once instead of retried forever) + LD_PRELOAD hook via wrap.sh."""
import os
import re
import shutil

DEC = r'dec175f'
P = os.path.join(DEC, r'smali\com\popcap\SexyAppFramework\AndroidHttpTransaction.smali')

s = open(P, encoding='utf-8').read()
if 'FAKE_SUCCESS' not in s:
    old_run = """.method public run()V
    .locals 10

    .prologue
    .line 65
    :try_start_0
"""
    new_run = """.method public run()V
    .locals 10

    .prologue
    .line 65
    # FAKE_SUCCESS
    invoke-direct {p0}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedResponse()V

    invoke-direct {p0}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireTransactionComplete()V

    return-void

    :try_start_0
"""
    assert s.count(old_run) == 1, s.count(old_run)
    s = s.replace(old_run, new_run)

    old_len = """.method public GetResponseLength()I
    .locals 1

    .prologue
    .line 178
    iget-object v0, p0, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->mConnection:Ljava/net/HttpURLConnection;

    invoke-virtual {v0}, Ljava/net/HttpURLConnection;->getContentLength()I

    move-result v0

    return v0
"""
    new_len = """.method public GetResponseLength()I
    .locals 1

    .prologue
    .line 178
    # FAKE_SUCCESS
    const/4 v0, 0x0

    return v0
"""
    assert s.count(old_len) == 1
    s = s.replace(old_len, new_len)

    old_hdr = """.method public GetResponseHeader(Ljava/lang/String;)Ljava/lang/String;
    .locals 5
    .param p1, "key"    # Ljava/lang/String;

    .prologue
    .line 183
"""
    new_hdr = """.method public GetResponseHeader(Ljava/lang/String;)Ljava/lang/String;
    .locals 5
    .param p1, "key"    # Ljava/lang/String;

    .prologue
    .line 183
    # FAKE_SUCCESS
    const/4 v0, 0x0

    return-object v0
"""
    assert s.count(old_hdr) == 1
    s = s.replace(old_hdr, new_hdr)

    open(P, 'w', encoding='utf-8').write(s)
    print('[1] FAKE_SUCCESS applied')
else:
    print('[1] FAKE_SUCCESS already present')

# hook lib + wrap.sh
lib_dir = os.path.join(DEC, r'lib\armeabi')
os.makedirs(lib_dir, exist_ok=True)
shutil.copy2(r'tools\hook\libpvzfast.so', os.path.join(lib_dir, 'libpvzfast.so'))
print('[2] libpvzfast.so ->', os.path.join(lib_dir, 'libpvzfast.so'))

wrap = os.path.join(lib_dir, 'wrap.sh')
with open(wrap, 'w', encoding='utf-8', newline='\n') as f:
    f.write('#!/system/bin/sh\n')
    f.write('# route native sleeps through the fast-forward hook during startup\n')
    f.write('log -t PVZWRAP "wrap.sh active"\n')
    f.write('LIBDIR="${0%/*}"\n')
    f.write('if [ -f "$LIBDIR/libpvzfast.so" ]; then\n')
    f.write('  export LD_PRELOAD="$LIBDIR/libpvzfast.so${LD_PRELOAD:+:$LD_PRELOAD}"\n')
    f.write('fi\n')
    f.write('exec "$@"\n')
print('[3] wrap.sh written')
