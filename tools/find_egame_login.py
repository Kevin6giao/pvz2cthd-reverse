"""Search egame SDK smali for login/callback entry points."""
import os
import re

ROOT = r'dec175f\smali'
KEYS = ('login', 'Login', 'LOGIN', 'init', 'Init', 'callback', 'Callback',
        'onLogin', 'user', 'User', 'account', 'Account')

hits = []
for d, _, fs in os.walk(ROOT):
    if 'egame' not in d.lower():
        continue
    for f in fs:
        if not f.endswith('.smali'):
            continue
        p = os.path.join(d, f)
        s = open(p, encoding='utf-8', errors='replace').read()
        # only public/static methods that look like entry points
        ms = re.findall(r'^\.method (?:public |protected )?static ([^\n(]+)\(([^)]*)\)(\S+)', s, re.M)
        rel = [m for m in ms if any(k in m[0] for k in KEYS)]
        if rel:
            hits.append((p, rel[:6]))

print(f'files with login-ish static methods: {len(hits)}')
for p, ms in hits[:25]:
    print('\n' + p)
    for m in ms:
        print(f'   {m[0]}({m[1]}){m[2]}')
