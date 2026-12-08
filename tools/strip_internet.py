p = r'dec175f\AndroidManifest.xml'
s = open(p, encoding='utf-8').read()
token = '<uses-permission android:name="android.permission.INTERNET"/>'
n = s.count(token)
print('found', n)
lines = [l for l in s.splitlines(True) if token not in l]
s2 = ''.join(lines)
print('INTERNET remaining:', s2.count('permission.INTERNET'))
open(p, 'w', encoding='utf-8').write(s2)
