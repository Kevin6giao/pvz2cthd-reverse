"""Walk the call chain upward from a function in a stripped ARM32 binary.

The binary is stripped and the built-in analyser stops at its function cap, so
callers are found by scanning the whole .text for BL instructions whose computed
target matches, and function boundaries come from the nearest preceding
STMDB sp!,{…,lr} prologue.

Usage
  python tools/chain.py <so> --from 0xf6f358 --depth 5
  python tools/chain.py <so> --from 0xf6f358 --up          # print the tree
"""
import argparse
import struct

import lief


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('so')
    ap.add_argument('--from', dest='start', required=True)
    ap.add_argument('--depth', type=int, default=4)
    args = ap.parse_args()

    data = open(args.so, 'rb').read()
    b = lief.parse(args.so)
    segs = [(s.virtual_address, s.virtual_address + s.physical_size, s.file_offset)
            for s in b.segments if s.physical_size]

    def va2off(va):
        for va0, va1, fo in segs:
            if va0 <= va < va1:
                return fo + (va - va0)
        return None

    text = next(s for s in b.sections if s.name == '.text')
    toff = va2off(text.virtual_address)

    bl = {}
    pro = []
    for i in range(toff, toff + text.size - 3, 4):
        w = struct.unpack_from('<I', data, i)[0]
        va = text.virtual_address + (i - toff)
        if w & 0xFFFF4000 == 0xE92D4000:
            pro.append(va)
        if (w >> 25) & 0x07 == 0b101 and (w >> 28) & 0xF != 0xF:
            imm = w & 0xFFFFFF
            if imm & 0x800000:
                imm -= 1 << 24
            bl.setdefault(va + 8 + imm * 4, []).append(va)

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

    start = int(args.start, 0)
    print(f'prologues={len(pro)}  bl-edges={sum(len(v) for v in bl.values())}')

    frontier = {start}
    seen = {start}
    for level in range(args.depth):
        nxt = set()
        print(f'\n--- level {level}: {len(frontier)} function(s) ---')
        for fn in sorted(frontier):
            callers = set()
            for site in bl.get(fn, []):
                f = encl(site)
                if f is not None:
                    callers.add((f, site))
            if not callers:
                print(f'  fn 0x{fn:x}: no caller found (entry point, vtable slot, or called via register)')
                continue
            for f, site in sorted(callers):
                print(f'  fn 0x{fn:x}  <=  bl @ 0x{site:x}  in fn 0x{f:x}')
                if f not in seen:
                    nxt.add(f)
                    seen.add(f)
        if not nxt:
            break
        frontier = nxt


if __name__ == '__main__':
    main()
