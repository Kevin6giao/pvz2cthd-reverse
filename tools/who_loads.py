"""Find which instruction loads a given literal-pool word, and its enclosing function.

On ARM32 a numeric constant lives in a literal pool inside .text and is reached by
`ldr rX, [pc, #imm]`; the pool word's address is what we know, so reverse the lookup:
for every ldr, compute slot = insn_va + 8 + imm12, and match.

Usage
  python tools/who_loads.py <so> 0x1759b44 0x1759ca0 ...
  python tools/who_loads.py <so> --value 5000        # resolve the value first
"""
import argparse
import struct
import sys

import lief


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('so')
    ap.add_argument('addrs', nargs='*')
    ap.add_argument('--value', type=int, default=None, help='找这个整数的所有池位并反查加载者')
    args = ap.parse_args()

    data = open(args.so, 'rb').read()
    b = lief.parse(args.so)
    segs = [(s.virtual_address, s.virtual_address + s.physical_size, s.file_offset)
            for s in b.segments if s.physical_size]

    def va2off(va):
        for a, z, fo in segs:
            if a <= va < z:
                return fo + (va - a)
        return None

    text = next(s for s in b.sections if s.name == '.text')
    toff = va2off(text.virtual_address)
    tend = toff + text.size

    # 1) 需要反查的池位
    want = [int(a, 0) for a in args.addrs]
    if args.value is not None:
        pat = struct.pack('<i', args.value)
        st = 0
        while True:
            i = data.find(pat, st)
            if i < 0:
                break
            for a, z, fo in segs:
                if fo <= i < fo + (z - a):
                    va = a + (i - fo)
                    if va % 4 == 0:
                        want.append(va)
            st = i + 1
        print(f'值 {args.value} 的池位 {len(want)} 个: ' +
              ', '.join(f'0x{v:x}' for v in want))

    # 2) 函数头索引
    pro = []
    for i in range(toff, tend - 3, 4):
        w = struct.unpack_from('<I', data, i)[0]
        if w & 0xFFFF4000 == 0xE92D4000:
            pro.append(text.virtual_address + (i - toff))

    def encl(va):
        lo, hi, best = 0, len(pro) - 1, None
        while lo <= hi:
            m = (lo + hi) // 2
            if pro[m] <= va:
                best = pro[m]
                lo = m + 1
            else:
                hi = m - 1
        return best

    # 3) 扫所有 ldr Rd,[pc,#imm]
    found = {v: [] for v in want}
    for i in range(toff, tend - 3, 4):
        w = struct.unpack_from('<I', data, i)[0]
        if (w >> 16) & 0x0FFF != 0x059F:
            continue
        va = text.virtual_address + (i - toff)
        slot = va + 8 + (w & 0xFFF)
        if slot in found:
            found[slot].append((va, (w >> 12) & 0xF))

    print()
    for v in want:
        hits = found.get(v, [])
        print(f'池位 0x{v:x}  <- {len(hits)} 个 ldr')
        for va, rd in hits:
            f = encl(va)
            print(f'    ldr r{rd}, [pc] @ 0x{va:x}   所属函数 0x{f:x} (+0x{va - f:x})')


if __name__ == '__main__':
    main()
