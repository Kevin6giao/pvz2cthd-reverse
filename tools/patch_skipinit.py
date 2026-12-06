"""Skip TwApplication.onCreateInit entirely: no talkweb SDK init.

Hypothesis: native blocks waiting for the talkweb/egame init callback; without
the SDK init, the callback path short-circuits and the spinner disappears.
"""
p = r'dec175f\smali\com\talkweb\securitypay\TwApplication.smali'
s = open(p, encoding='utf-8').read()

if 'SKIP_SDK_INIT' in s:
    print('already patched')
    raise SystemExit(0)

old = """.method public onCreateInit(Landroid/app/Application;)V
    .locals 8
    .param p1, "context"    # Landroid/app/Application;

    .prologue
    .line 48
"""
new = """.method public onCreateInit(Landroid/app/Application;)V
    .locals 8
    .param p1, "context"    # Landroid/app/Application;

    .prologue
    # SKIP_SDK_INIT
    return-void

    .line 48
"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
open(p, 'w', encoding='utf-8').write(s)
print('onCreateInit short-circuited')
