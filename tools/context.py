"""Show the code context around one or more VAs in libSrc.so, plus the enclosing
function (nearest STMDB sp!,{…,lr} prologue, since the binary is stripped).

Usage
  python tools/context.py <so> 0xddd150 0xfb28b0 --before 8 --after 10
"""
import argparse
import struct

import lief
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

PUSH_LR_MASK = 0xFFFF4000
PUSH_LR = 0xE92D4000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('so')
    ap.add_argument('addrs', nargs='+')
    ap.add_argument('--before', type=int, default=8)
    ap.add_argument('--after', type=int, default=10)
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

    # prologue index
    prologues = []
    for i in range(toff, toff + text.size - 3, 4):
        w = struct.unpack_from('<I', data, i)[0]
        if w & PUSH_LR_MASK == PUSH_LR:
            prologues.append(text.virtual_address + (i - toff))

    # PLT stub -> import name, so `bl 0x147xxx` prints as the libc call it is
    plt = next((s for s in b.sections if s.name == '.plt'), None)
    stub_name = {}
    if plt is not None:
        order = [r.symbol.name for r in b.pltgot_relocations]
        for i, name in enumerate(order):
            stub_name[plt.virtual_address + 20 + i * 12] = name

    def enclosing(va):
        lo, hi, best = 0, len(prologues) - 1, None
        while lo <= hi:
            mid = (lo + hi) // 2
            if prologues[mid] <= va:
                best = prologues[mid]
                lo = mid + 1
            else:
                hi = mid - 1
        return best

    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)

    for a in args.addrs:
        va = int(a, 0)
        fn = enclosing(va)
        print(f'\n########## 0x{va:x}   enclosing function 0x{fn:x}'
              f'  (+0x{va - fn:x}) ##########')
        start = va - args.before * 4
        for n in range(-args.before, args.after + 1):
            cur = start + n * 4
            o = va2off(cur)
            if o is None:
                continue
            word = data[o:o + 4]
            if len(word) < 4:
                break
            insns = list(md.disasm(word, cur))
            mark = '>>' if cur == va else '  '
            if insns and insns[0].size == 4:
                ins = insns[0]
                target = None
                if ins.mnemonic in ('bl', 'blx') and ins.op_str.startswith('#'):
                    try:
                        target = int(ins.op_str[1:], 16)
                    except ValueError:
                        target = None
                suffix = ''
                if target is not None and target in stub_name:
                    suffix = f'      ; {stub_name[target]}'
                elif target is not None:
                    f2 = enclosing(target)
                    suffix = f'      ; fn 0x{target:x}' + (f' (+0x{target - f2:x})' if f2 else '')
                print(f'{mark}0x{cur:08x}  {ins.mnemonic:<8} {ins.op_str}{suffix}')
            else:
                w = struct.unpack('<I', word)[0]
                print(f'{mark}0x{cur:08x}  .word 0x{w:08x}')


if __name__ == '__main__':
    main()
