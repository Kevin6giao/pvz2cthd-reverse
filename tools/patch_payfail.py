"""Make PayHelper.payInternal fail immediately.

The pay server is gone (and connect is PLT-patched to fail), so the real flow
just spins forever waiting for a callback. Short-circuit into the existing
"paymethod not support" error branch so the UI reports failure at once.
"""
p = r'dec175f\smali\com\talkweb\securitypay\PayHelper.smali'
s = open(p, encoding='utf-8').read()

if 'FAIL_FAST_PAY' in s:
    print('already patched')
    raise SystemExit(0)

old = """.method private payInternal(Lcom/talkweb/securitypay/MobilePayerImpl$PayMethodType;)V
    .locals 13
    .param p1, "type"    # Lcom/talkweb/securitypay/MobilePayerImpl$PayMethodType;

    .prologue
"""
new = """.method private payInternal(Lcom/talkweb/securitypay/MobilePayerImpl$PayMethodType;)V
    .locals 13
    .param p1, "type"    # Lcom/talkweb/securitypay/MobilePayerImpl$PayMethodType;

    .prologue
    # FAIL_FAST_PAY
    iget-object v0, p0, Lcom/talkweb/securitypay/PayHelper;->callback:Landroid/os/Handler;

    iget-object v1, p0, Lcom/talkweb/securitypay/PayHelper;->context:Landroid/app/Activity;

    const-string v2, "tw_err_paymethod_notsupport"

    invoke-static {v1, v2}, Lcom/talkweb/securitypay/common/Resource;->getString(Landroid/content/Context;Ljava/lang/String;)Ljava/lang/String;

    move-result-object v1

    const/16 v3, 0x3e8

    invoke-static {v0, v3, v1}, Lcom/talkweb/securitypay/common/RequestHelper;->sendMessage(Ljava/lang/Object;ILjava/lang/String;)Z

    return-void

"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
open(p, 'w', encoding='utf-8').write(s)
print('payInternal now fails fast')
