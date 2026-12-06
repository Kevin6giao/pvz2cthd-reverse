"""Drop a zip entry (default: lib/armeabi/wrap.sh) from an APK."""
import sys
import zipfile

SRC = sys.argv[1]
DST = sys.argv[2]
DROP = sys.argv[3] if len(sys.argv) > 3 else 'lib/armeabi/wrap.sh'

zin = zipfile.ZipFile(SRC, 'r')
zout = zipfile.ZipFile(DST, 'w', allowZip64=True)
dropped = 0
for info in zin.infolist():
    if info.filename == DROP:
        dropped += 1
        print('dropped', info.filename)
        continue
    data = zin.read(info.filename)
    zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
    zi.create_system = 3
    zi.external_attr = info.external_attr
    zi.compress_type = info.compress_type
    zout.writestr(zi, data)
zout.close()
zin.close()
print('dropped', dropped, '->', DST)
