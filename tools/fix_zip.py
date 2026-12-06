"""Ensure lib/armeabi/wrap.sh is STORED and 0755 inside the APK.

Android only runs wrap.sh for debuggable apps when the entry is executable; a
zip written by apktool loses the mode. Rewrites the archive preserving order.
"""
import shutil
import sys
import zipfile

SRC = sys.argv[1]
DST = sys.argv[2]

TARGET = 'lib/armeabi/wrap.sh'
EXEC_MODE = (0o100755 << 16)

zin = zipfile.ZipFile(SRC, 'r')
zout = zipfile.ZipFile(DST, 'w', allowZip64=True)

for info in zin.infolist():
    data = zin.read(info.filename)
    zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
    zi.create_system = 3  # unix
    if info.filename == TARGET:
        zi.external_attr = EXEC_MODE
        zi.compress_type = zipfile.ZIP_STORED
        print(f'fixed  {info.filename}: 0755 STORED ({len(data)} bytes)')
    else:
        zi.external_attr = info.external_attr
        zi.compress_type = info.compress_type
    zout.writestr(zi, data)

zout.close()
zin.close()
print('written', DST)

for info in zipfile.ZipFile(DST).infolist():
    if info.filename == TARGET:
        print('verify mode=0%o compress=%d' % (info.external_attr >> 16, info.compress_type))
