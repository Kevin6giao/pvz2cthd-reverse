"""ARM32 cross-reference finder for libSrc.so — the pattern every other tool missed.

The problem
-----------
21.6 MB of stripped ARM C++ in one .text. Every tool tried failed to answer
"who uses this string / who calls read":

  * craft-anything's built-in engine reports 0 references for .rodata addresses.
  * capstone's disasm() stops after ~200 instructions on the first undecodable
    word; skipdata desyncs 4-byte alignment and every later hit is garbage.
  * rizin times out and skips .text over its 10 MB string-region cap.
  * Ghidra takes 20+ minutes and still has not finished on this file.

The actual referencing pattern
------------------------------
This is a PIE built with -fPIC, and it reaches .rodata **PC-relatively through a
literal pool**, not through a GOT slot and not through an absolute pointer:

    ldr  rX, [pc, #imm]      ; rX = target_va - (addr(add) + 8)
    add  rX, pc, rX          ; rX = target_va

So the pool word is a *signed offset*, not an address. Searching for the string's
VA as a 4-byte word finds nothing — which is exactly what happened.

This script scans 4-byte words against the ARM encodings directly, so it cannot
desync, and it handles all four forms:

  A  ldr rX,[pc,#imm] where the pool word == target        (absolute pointer)
  B  ldr rX,[pc,#imm] + add rX,pc,rX  where word+pc == target   (PIE relative)
  C  add rX, pc, #imm                                       (adr, small offsets)
  D  movw/movt                                              (materialised constant)

Usage
  python tools/xref_arm.py <so> --strings 0x1737180 0x1742210 ...
  python tools/xref_arm.py <so> --calls 0x147bb4 ...
"""
import argparse
import struct
import sys

import lief

# --- ARM encodings (see the module docstring) ---------------------------------
LDR_LITERAL_MASK = 0x0FFF          # applied to w>>16
LDR_LITERAL_VAL = 0x059F           # P=1 U=1 B=0 W=0 L=1 Rn=1111
ADD_PC_IMM_MASK = 0x0FFF
ADD_PC_IMM_VAL = 0x028F            # ADD Rd, pc, #imm
ADD_PC_REG_OPC = 0x04              # bits 27:21 for ADD reg (I=0)
ADD_PC_REG_RN = 0xF                # Rn = pc
MOVW_TOP = 0x03000000
MOVT_TOP = 0x03400000
BL_OPC = 0b101


def load(path):
    data = open(path, 'rb').read()
    b = lief.parse(path)
    segs = [(s.virtual_address, s.virtual_address + s.physical_size, s.file_offset)
            for s in b.segments if s.physical_size]
    return data, b, segs


def va2off(segs, va):
    for va0, va1, fo in segs:
        if va0 <= va < va1:
            return fo + (va - va0)
    return None


def off2va(segs, off):
    for va0, va1, fo in segs:
        if fo <= off < fo + (va1 - va0):
            return va0 + (off - fo)
    return None


def section_of(b, va):
    for s in b.sections:
        if s.size and s.virtual_address <= va < s.virtual_address + s.size:
            return s.name
    return None


def word_at(data, segs, va):
    off = va2off(segs, va)
    if off is None or off + 4 > len(data):
        return None
    return struct.unpack_from('<I', data, off)[0]


def cstr(data, segs, va, maxlen=140):
    off = va2off(segs, va)
    if off is None:
        return None
    end = data.find(b'\0', off, off + maxlen)
    if end < 0:
        end = off + maxlen
    return data[off:end].decode('utf-8', 'replace')


def scan(data, b, segs):
    text = next((s for s in b.sections if s.name == '.text'), None)
    if text is None:
        sys.exit('no .text section')
    off = va2off(segs, text.virtual_address)
    end = off + text.size

    bl = {}          # target -> [call va]
    ldr = {}         # (insn va, Rd) -> slot va
    addpc_reg = {}   # (insn va, Rd, Rm)
    addpc_imm = {}   # target -> [insn va]
    movw = {}
    movt = {}

    for i in range(off, end - 3, 4):
        w = struct.unpack_from('<I', data, i)[0]
        va = text.virtual_address + (i - off)

        # BL / BLX (immediate)
        if (w >> 25) & 0x07 == BL_OPC and (w >> 28) & 0xF != 0xF:
            imm = w & 0xFFFFFF
            if imm & 0x800000:
                imm -= 1 << 24
            bl.setdefault(va + 8 + imm * 4, []).append(va)
            continue

        hi = (w >> 16) & LDR_LITERAL_MASK

        if hi == LDR_LITERAL_VAL:                      # ldr Rd, [pc, #imm]
            rd = (w >> 12) & 0xF
            ldr[(va, rd)] = va + 8 + (w & 0xFFF)
            continue

        if hi == ADD_PC_IMM_VAL:                       # add Rd, pc, #imm
            addpc_imm.setdefault(va + 8 + (w & 0xFFF), []).append(va)
            continue

        if (w >> 21) & 0x7F == ADD_PC_REG_OPC and (w >> 16) & 0xF == ADD_PC_REG_RN:
            rd = (w >> 12) & 0xF                       # add Rd, pc, Rm
            rm = w & 0xF
            addpc_reg[(va, rd, rm)] = True
            continue

        top = w & 0x0FF00000
        if top in (MOVW_TOP, MOVT_TOP):
            rd = (w >> 12) & 0xF
            value = (((w >> 16) & 0xF) << 12) | (w & 0xFFF)
            (movw if top == MOVW_TOP else movt)[(rd, va)] = value

    # --- form B: pair ldr with the add that follows it ------------------------
    relative = {}     # resolved target -> [ldr va]
    for (va_ldr, rd), slot in ldr.items():
        w = word_at(data, segs, slot)
        if w is None:
            continue
        for n in range(1, 9):                          # add must be within 8 words
            va_add = va_ldr + n * 4
            if (va_add, rd, rd) in addpc_reg:
                target = (va_add + 8) + w
                relative.setdefault(target, []).append(va_ldr)
                break

    # --- form A: pool word used directly as an address -----------------------
    absolute = {}     # resolved target -> [ldr va]
    for (va_ldr, rd), slot in ldr.items():
        w = word_at(data, segs, slot)
        if w is not None and section_of(b, w) is not None:
            absolute.setdefault(w, []).append(va_ldr)

    # --- form D: movw/movt pairs --------------------------------------------
    movwt = {}
    for (rd, va_w), lo in movw.items():
        for (rd2, va_t), hi in movt.items():
            if rd2 == rd and 0 < va_t - va_w <= 64:
                movwt.setdefault((hi << 16) | lo, []).append(va_w)
                break

    return text, bl, absolute, relative, addpc_imm, movwt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('so')
    ap.add_argument('--strings', nargs='*', default=[])
    ap.add_argument('--calls', nargs='*', default=[])
    args = ap.parse_args()

    data, b, segs = load(args.so)
    text, bl, absolute, relative, addpc_imm, movwt = scan(data, b, segs)

    print(f'file    {args.so}')
    print(f'.text   va=0x{text.virtual_address:x}  size=0x{text.size:x}  words={text.size // 4}')
    print(f'index   bl={len(bl)}  absolute-ptr={len(absolute)}  pc-relative={len(relative)}'
          f'  adr={len(addpc_imm)}  movw/movt={len(movwt)}')

    for spec in args.calls:
        name, _, vas = spec.partition('=')
        stub = int(vas, 0)
        sites = bl.get(stub, [])
        print(f'\n=== bl -> {name} (0x{stub:x}) : {len(sites)} site(s) ===')
        for va in sites[:40]:
            print(f'  0x{va:x}  [{section_of(b, va)}]')

    for spec in args.strings:
        label, _, vas = spec.partition('=')
        va = int(vas, 0)
        print(f'\n=== 0x{va:x}  {label} ===')
        print(f'  {section_of(b, va)}   {cstr(data, segs, va)!r}')

        refs = []
        for site in relative.get(va, []):
            refs.append(('pc-relative', site))
        for site in absolute.get(va, []):
            refs.append(('absolute', site))
        for site in addpc_imm.get(va, []):
            refs.append(('adr', site))
        for site in movwt.get(va, []):
            refs.append(('movw/movt', site))

        if not refs:
            print('  no reference found by any form')
            continue
        print(f'  {len(refs)} reference(s):')
        for kind, site in refs[:24]:
            print(f'    {kind:12s} @ 0x{site:x}')
        if len(refs) > 24:
            print(f'    … {len(refs) - 24} more')


if __name__ == '__main__':
    main()
