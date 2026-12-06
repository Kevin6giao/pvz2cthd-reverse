"""Replace one entry inside an APK with a file from disk."""
import sys
import zipfile

SRC, ENTRY, NEWFILE, DST = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
new = open(NEWFILE, 'rb').read()

zin = zipfile.ZipFile(SRC, 'r')
zout = zipfile.ZipFile(DST, 'w', allowZip64=True)
hit = 0
for info in zin.infolist():
    data = zin.read(info.filename)
    zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
    zi.create_system = 3
    if info.filename == ENTRY:
        zi.external_attr = info.external_attr
        zi.compress_type = info.compress_type
        zout.writestr(zi, new)
        hit += 1
        print('replaced', ENTRY, len(new), 'bytes')
    else:
        zi.external_attr = info.external_attr
        zi.compress_type = info.compress_type
        zout.writestr(zi, data)
zout.close()
zin.close()
print('replaced', hit, '->', DST)
