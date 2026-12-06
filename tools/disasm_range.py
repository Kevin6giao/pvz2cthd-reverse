"""Disassemble a VA range of libSrc.so reliably, and find BL callers of a given VA.

capstone's plain disasm() gives up early on this binary, so this walks the range
one 4-byte word at a time and falls back to `.word` when a word does not decode.
That keeps 4-byte alignment no matter what bytes are in the way.

Usage
  python tools/disasm_range.py <so> --at 0xf6f358 --count 40
  python tools/disasm_range.py <so> --callers-of 0xf6f358
  python tools/disasm_range.py <so> --at 0xf6f358 --count 30 --callers-of 0xf6f358
"""
import argparse
import struct

import lief
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('so')
    ap.add_argument('--at', default=None, help='VA to start disassembling at (0x-hex)')
    ap.add_argument('--count', type=int, default=40)
    ap.add_argument('--callers-of', default=None, help='VA whose BL callers to list')
    ap.add_argument('--stop-at-lr', action='store_true',
                    help='stop the listing at bx lr / pop {…pc}')
    args = ap.parse_args()

    data = open(args.so, 'rb').read()
    b = lief.parse(args.so)
    segs = []
    for s in b.segments:
        if s.physical_size:
            segs.append((s.virtual_address, s.virtual_address + s.physical_size, s.file_offset))

    def va2off(va):
        for va0, va1, fo in segs:
            if va0 <= va < va1:
                return fo + (va - va0)
        return None

    text = next(s for s in b.sections if s.name == '.text')

    if args.at:
        start = int(args.at, 0)
        off = va2off(start)
        if off is None:
            raise SystemExit(f'0x{start:x} is not in a loaded segment')
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        print(f'--- disassembly from 0x{start:x} ---')
        for n in range(args.count):
            o = off + n * 4
            word = data[o:o + 4]
            if len(word) < 4:
                break
            va = start + n * 4
            insns = list(md.disasm(word, va))
            if insns:
                ins = insns[0]
                if ins.size != 4:
                    # thumb halfword in an ARM stream: fall back to a raw word
                    print(f'0x{va:08x}  .word 0x{struct.unpack("<I", word)[0]:08x}')
                    continue
                print(f'0x{va:08x}  {ins.mnemonic:<8} {ins.op_str}')
                if args.stop_at_lr and (ins.mnemonic in ('bx', 'pop') and 'lr' in ins.op_str or
                                        ins.mnemonic == 'pop' and 'pc' in ins.op_str):
                    break
            else:
                print(f'0x{va:08x}  .word 0x{struct.unpack("<I", word)[0]:08x}')

    if args.callers_of:
        target = int(args.callers_of, 0)
        off = va2off(text.virtual_address)
        end = off + text.size
        sites = []
        for i in range(off, end - 3, 4):
            w = struct.unpack_from('<I', data, i)[0]
            if (w >> 25) & 0x07 == 0b101 and (w >> 28) & 0xF != 0xF:
                imm = w & 0xFFFFFF
                if imm & 0x800000:
                    imm -= 1 << 24
                va = text.virtual_address + (i - off)
                if va + 8 + imm * 4 == target:
                    sites.append(va)
        print(f'\n--- bl -> 0x{target:x}: {len(sites)} call site(s) ---')
        for va in sites:
            print(f'  0x{va:x}')
        if not sites:
            print('  (none: reached indirectly through a register, or unused)')


if __name__ == '__main__':
    main()
