"""Within PayHelper.pay(String), find network / request call sites."""
import re

p = r'dec175f\smali\com\talkweb\securitypay\PayHelper.smali'
lines = open(p, encoding='utf-8', errors='replace').read().splitlines()

start = None
for i, l in enumerate(lines):
    if l.startswith('.method private pay(Ljava/lang/String;)V'):
        start = i
    if start is not None and i > start and l.strip() == '.end method':
        end = i
        break

print(f'pay(String): lines {start+1}..{end+1}')
KEYS = ('HttpURLConnection', 'URL', 'openConnection', 'RequestHelper',
        'HttpClient', 'execute', 'post', 'getInstance', 'sendMessage',
        'ServiceRequest', 'PayService', 'NetUtil', 'AsyncTask')

for i in range(start, end + 1):
    l = lines[i]
    if any(k in l for k in KEYS):
        # show surrounding context of the invoked method
        print(f'{i+1:6d}  {l.strip()[:150]}')
