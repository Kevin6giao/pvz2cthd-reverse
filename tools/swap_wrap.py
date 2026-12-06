"""Swap lib/armeabi/wrap.sh inside an already-built APK, keeping the mode 0755."""
import sys
import zipfile

SRC, WRAPSRC, DST = sys.argv[1], sys.argv[2], sys.argv[3]
TARGET = 'lib/armeabi/wrap.sh'
new = open(WRAPSRC, 'rb').read()

zin = zipfile.ZipFile(SRC, 'r')
zout = zipfile.ZipFile(DST, 'w', allowZip64=True)
for info in zin.infolist():
    data = zin.read(info.filename)
    zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
    zi.create_system = 3
    if info.filename == TARGET:
        zi.external_attr = (0o100755 << 16)
        zi.compress_type = zipfile.ZIP_STORED
        zout.writestr(zi, new)
    else:
        zi.external_attr = info.external_attr
        zi.compress_type = info.compress_type
        zout.writestr(zi, data)
zout.close()
zin.close()
print('swapped', TARGET, '->', DST, len(new), 'bytes')
