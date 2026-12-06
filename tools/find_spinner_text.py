"""Locate the Chinese text 服务器通讯中 anywhere in the APK payloads."""
import os
import zipfile

TEXTS = ['服务器通讯中', '通讯中', '服务器通讯']
ENCS = ['utf-8', 'utf-16-le', 'utf-16-be', 'gbk']

APK = r'apk175\base.apk'
print('=== inside base.apk entries ===')
z = zipfile.ZipFile(APK)
for info in z.infolist():
    if info.file_size > 60 * 1024 * 1024:
        continue
    try:
        data = z.read(info.filename)
    except Exception:
        continue
    for t in TEXTS:
        for enc in ENCS:
            try:
                if t.encode(enc) in data:
                    print(f'  {info.filename}  [{t}/{enc}]')
                    break
            except Exception:
                pass

print('\n=== decoded tree (non-assets) ===')
for d, _, fs in os.walk(r'dec175f'):
    if '\\assets' in d:
        continue
    for f in fs:
        p = os.path.join(d, f)
        try:
            if os.path.getsize(p) > 40 * 1024 * 1024:
                continue
            data = open(p, 'rb').read()
        except Exception:
            continue
        for t in TEXTS:
            for enc in ENCS:
                try:
                    if t.encode(enc) in data:
                        print(f'  {p}  [{t}/{enc}]')
                        break
                except Exception:
                    pass
