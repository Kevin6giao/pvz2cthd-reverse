"""Load libpvzfast.so from the Application before the game's native lib, so the
linker can resolve the game's usleep/nanosleep/poll imports to our hooks."""
p = r'dec175f\smali\com\talkweb\securitypay\TwApplication.smali'
s = open(p, encoding='utf-8').read()

if 'PRELOAD_SYM' in s:
    print('already patched')
    raise SystemExit(0)

old = """.method public onCreate()V
    .locals 5

    .prologue
    .line 22
    invoke-super {p0}, Landroid/app/Application;->onCreate()V
"""
new = """.method public onCreate()V
    .locals 5

    .prologue
    # PRELOAD_SYM
    :try_start_sym
    const-string v0, "pvzfast"

    invoke-static {v0}, Ljava/lang/System;->loadLibrary(Ljava/lang/String;)V
    :try_end_sym
    .catch Ljava/lang/Throwable; {:try_start_sym .. :try_end_sym} :catch_sym

    goto :after_sym

    :catch_sym
    move-exception v0

    :after_sym
    .line 22
    invoke-super {p0}, Landroid/app/Application;->onCreate()V
"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
open(p, 'w', encoding='utf-8').write(s)
print('PRELOAD_SYM inserted into TwApplication.onCreate')
