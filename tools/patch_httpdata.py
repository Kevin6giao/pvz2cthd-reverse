"""Also fire an empty ReceivedData before Complete so native's listener sees a
full response sequence (Response -> Data -> Complete) instead of stopping at Complete."""
p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidHttpTransaction.smali'
s = open(p, encoding='utf-8').read()

if 'FAKE_DATA' in s:
    print('already patched')
    raise SystemExit(0)

old = """    # FAKE_SUCCESS
    invoke-direct {p0}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedResponse()V

    invoke-direct {p0}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireTransactionComplete()V
"""
new = """    # FAKE_SUCCESS
    invoke-direct {p0}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedResponse()V

    # FAKE_DATA
    const/4 v0, 0x0

    new-array v1, v0, [B

    invoke-direct {p0, v1, v0}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedData([BI)V

    invoke-direct {p0}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireTransactionComplete()V
"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
open(p, 'w', encoding='utf-8').write(s)
print('FAKE_DATA added')
