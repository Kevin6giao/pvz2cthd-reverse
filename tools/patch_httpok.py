"""Force AndroidHttpTransaction to report success without touching the network.

The PVZ2 cloud backend is dead; native retries forever on the error callback,
which is the "服务器通讯中" spinner. Reporting a clean, empty success stops it.
"""
import re

p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidHttpTransaction.smali'
s = open(p, encoding='utf-8').read()

if 'FAKE_SUCCESS' in s:
    print('already patched')
    raise SystemExit(0)

# 1) run(): short-circuit to a synthetic success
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

# 2) GetResponseLength -> 0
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
assert s.count(old_len) == 1, ('len', s.count(old_len))
s = s.replace(old_len, new_len)

# 3) GetResponseHeader -> null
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
assert s.count(old_hdr) == 1, ('hdr', s.count(old_hdr))
s = s.replace(old_hdr, new_hdr)

# 4) GetStatusCode -> 200
old_code = """.method public GetStatusCode()I
    .locals 8

    .prologue
    const/4 v2, 0x0

    .line 152
"""
new_code = """.method public GetStatusCode()I
    .locals 8

    .prologue
    # FAKE_SUCCESS
    const/16 v0, 0xc8

    return v0

    const/4 v2, 0x0

    .line 152
"""
assert s.count(old_code) == 1, ('code', s.count(old_code))
s = s.replace(old_code, new_code)

# 5) GetStatusLine -> "OK"
old_line = """.method public GetStatusLine()Ljava/lang/String;
    .locals 6

    .prologue
    .line 166
"""
new_line = """.method public GetStatusLine()Ljava/lang/String;
    .locals 6

    .prologue
    .line 166
    # FAKE_SUCCESS
    const-string v0, "OK"

    return-object v0

"""
assert s.count(old_line) == 1, ('line', s.count(old_line))
s = s.replace(old_line, new_line)

open(p, 'w', encoding='utf-8').write(s)
print('FAKE_SUCCESS applied to 5 sites')
