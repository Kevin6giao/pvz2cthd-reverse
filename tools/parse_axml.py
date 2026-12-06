#!/usr/bin/env python3
"""Minimal Android binary XML (AXML) parser -> prints manifest elements/attrs."""
import struct, sys


def parse_string_pool(data, off):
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
        except Exception as e:
            out.append('<ERR %s>' % e)
    return out


def parse(path):
    data = open(path, 'rb').read()
    typ, hsz, size = struct.unpack_from('<HHI', data, 0)
    off = hsz
    strings = []
    while off < len(data) - 8:
        ctyp, chsz, csize = struct.unpack_from('<HHI', data, off)
        if csize <= 0 or off + csize > len(data):
            break
        if ctyp == 0x0001:
            strings = parse_string_pool(data, off)
        elif ctyp == 0x0102:
            ext = off + chsz
            ns_i, name_i, attr_start, attr_size, attr_cnt = struct.unpack_from('<IIHHH', data, ext)
            name = strings[name_i] if name_i < len(strings) else '?'
            attrs = []
            for i in range(attr_cnt):
                a = ext + attr_start + i * attr_size
                ans, aname, araw, asize, ares0, atype, adata = struct.unpack_from('<IIIHBBI', data, a)
                an = strings[aname] if aname < len(strings) else '?'
                if atype == 0x03:
                    v = adata if adata < 0x80000000 else adata - 0x100000000
                    val = str(v)
                elif atype in (0x10, 0x12):
                    val = 'true' if adata else 'false'
                else:
                    val = strings[adata] if adata < len(strings) else '0x%x' % adata
                if an in ('name', 'value'):
                    pass
                attrs.append('%s=%s' % (an, val))
            if attrs or name in ('application', 'manifest'):
                print('<%s %s>' % (name, ' '.join(attrs)))
        elif ctyp == 0x0183:  # END_ELEMENT
            pass
        off += csize


if __name__ == '__main__':
    parse(sys.argv[1])
