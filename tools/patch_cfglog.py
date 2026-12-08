"""Instrument Config_ConfigReadBoolean/String so we can log every native config key."""
import re

p = r'dec175f\smali\com\popcap\SexyAppFramework\AndroidGameApp.smali'
s = open(p, encoding='utf-8').read()

if 'PVZCFG' in s:
    print('already patched')
    raise SystemExit(0)

LOG = """    const-string v0, "PVZCFG"

    invoke-static {v0, p1}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

"""

targets = [
    (".method private Config_ConfigReadBoolean(Ljava/lang/String;)Z\n    .locals 5\n    .param p1, \"InKeyName\"    # Ljava/lang/String;\n\n    .prologue\n",
     "BOOL"),
    (".method private Config_ConfigReadString(Ljava/lang/String;)Ljava/lang/String;\n    .locals 5\n    .param p1, \"InKeyName\"    # Ljava/lang/String;\n\n    .prologue\n",
     "STR"),
    (".method private Config_ConfigReadInteger(Ljava/lang/String;)I\n",
     "INT"),
]

for old, kind in targets[:2]:
    assert s.count(old) == 1, (kind, s.count(old))
    s = s.replace(old, old + LOG)

open(p, 'w', encoding='utf-8').write(s)
print('instrumented Config_ConfigReadBoolean / Config_ConfigReadString')
