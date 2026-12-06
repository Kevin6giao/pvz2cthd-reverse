#!/usr/bin/env python3
"""Dump AXML string pool entries and scan dex files for class names."""
import struct, sys, zipfile, re


def str_pool(data, off):
    typ, hsz, size = struct.unpack_from('<HHI', data, off)
    cnt, style_cnt, flags, str_start, style_start = struct.unpack_from('<IIIII', data, off + 8)
    utf8 = bool(flags & 0x100)
    offs = struct.unpack_from('<%dI' % cnt, data, off + 28)
    base = off + str_start
    out = []
    for o in offs:
        p = base + o
        try:
            if utf8:
                def vlen(p):
                    n = data[p]; p += 1
                    if n & 0x80:
                        n = ((n & 0x7f) << 8) | data[p]; p += 1
                    return n, p
                _, p = vlen(p)
                n2, p = vlen(p)
                out.append(data[p:p + n2].decode('utf-8', 'replace'))
            else:
                n = struct.unpack_from('<H', data, p)[0]
                p += 2
                if n & 0x8000:
                    n2 = struct.unpack_from('<H', data, p)[0]; p += 2
                    n = ((n & 0x7fff) << 16) | n2
                out.append(data[p:p + n * 2].decode('utf-16-le', 'replace'))
        except Exception:
            out.append('')
    return out


def dump_manifest_strings(xmlpath, pat=None):
    data = open(xmlpath, 'rb').read()
    typ, hsz, size = struct.unpack_from('<HHI', data, 0)
    off = hsz
    while off < len(data) - 8:
        ctyp, chsz, csize = struct.unpack_from('<HHI', data, off)
        if csize <= 0:
            break
        if ctyp == 0x0001:
            for i, s in enumerate(str_pool(data, off)):
                if pat is None or re.search(pat, s):
                    print('[%d] %s' % (i, s))
            return
        off += csize


def dex_classes(apk, pat='cloudinject|^Lcd/|popcap|Sexy|Application'):
    z = zipfile.ZipFile(apk)
    rx = re.compile(pat)
    for n in z.namelist():
        if not n.endswith('.dex'):
            continue
        d = z.read(n)
        # header: string_ids_size at 0x38, off at 0x3C
        sid_sz, sid_off = struct.unpack_from('<II', d, 0x38)
        ids = struct.unpack_from('<%dI' % sid_sz, d, sid_off)
        found = set()
        for o in ids:
            p = o
            # uleb128 utf16 len
            while d[p] & 0x80:
                p += 1
            p += 1
            e = d.index(b'\x00', p)
            s = d[p:e].decode('utf-8', 'replace')
            if rx.search(s):
                found.add(s)
        for s in sorted(found):
            print('%s :: %s' % (n, s))


if __name__ == '__main__':
    if sys.argv[1] == 'manifest':
        dump_manifest_strings(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        dex_classes(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else 'cloudinject|^Lcd/|popcap|Sexy|Application')
