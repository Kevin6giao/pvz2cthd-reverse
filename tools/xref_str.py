"""Locate the code that references chosen strings in libSrc.so (ARM32, PIE).

Why this exists: craft-anything's built-in engine reports 0 cross-references for
.rodata addresses, and a plain literal-pool scan finds nothing either — this
build reaches string addresses three different ways, so all three are collected:

  1. `ldr rX, [pc, #imm]`  -> the address sits in a literal pool word in .text
  2. `movw rX, #lo` + `movt rX, #hi`  -> the address is materialised in two halves
  3. `add rX, pc, #imm` / `adr`        -> the address is computed PC-relative

A `.text` that is 21.6 MB of stripped ARM C++ also stops a plain disasm() after a
few hundred instructions on the first undecodable word, so skipdata is on.

Usage: python tools/xref_str.py [path-to-so]
"""
import struct
import sys

import lief
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

SO = sys.argv[1] if len(sys.argv) > 1 else r'dec175f\lib\armeabi\libSrc.so'

TARGETS = {
    0x1737180: 'RequestPay',
    0x17371a8: 'FirePaymentComplete',
    0x1737920: 'RequestPay( %s )',
    0x1737938: 'RequestPayCode( %s )',
    0x1737a40: 'PaymentHook( %d )',
    0x1737c18: 'AlipayPurchases',
    0x1737ea0: 'JavaPrePay( %d )',
    0x170f710: 'CardPlayUI::onPaySucess(index)',
    0x170f748: 'CardPlayUI::onPaySucess(item)',
    0x16f72b8: 'chargepay',
    0x17421e8: 'S2C_ICloud_LoginResult',
    0x1742210: 'S2C_ICloud_GetProfile',
    0x1742238: 'S2C_ICloud_GetProfileMD5',
    0x1742280: 'S2C_ICloud_DailySignInfo',
    0x17422e0: 'S2C_ICloud_SignReward',
    0x1742498: 'S2C_ICloud_GetGachaInfo',
    0x17425a8: 'S2C_ICloud_GetStatusThirdPart',
}

data = open(SO, 'rb').read()
b = lief.parse(SO)

segs = []
for s in b.segments:
    if s.physical_size:
        segs.append((s.virtual_address, s.virtual_address + s.physical_size, s.file_offset))


def off2va(off):
    for va0, va1, fo in segs:
        if fo <= off < fo + (va1 - va0):
            return va0 + (off - fo)
    return None


def parse_imm(op_str):
    """'r0, #0x1234' -> 0x1234 ; 'r0, [pc, #0x18]' -> 0x18"""
    if '#' not in op_str:
        return None
    raw = op_str.split('#')[-1].strip().rstrip(']!')
    try:
        return int(raw, 0)
    except Exception:
        return None


# ---- 1. literal words holding a target address --------------------------------
slots = {}
for t in TARGETS:
    pat = struct.pack('<I', t)
    start = 0
    while True:
        i = data.find(pat, start)
        if i < 0:
            break
        va = off2va(i)
        if va is not None and va % 4 == 0:
            slots.setdefault(t, []).append(va)
        start = i + 1

# ---- 2. walk .text once, collecting the three addressing forms ----------------
text = next((s for s in b.sections if s.name == '.text'), None)
if text is None:
    sys.exit('no .text section')
code = data[text.file_offset:text.file_offset + text.size]
base = text.virtual_address
print(f'.text va=0x{base:x} size=0x{text.size:x}')

md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.detail = False
md.skipdata = True

pool = {}        # loaded va   -> [insn va]           (form 1)
halves = {}      # built va    -> [insn va]           (form 2)
pcrel = {}       # computed va -> [insn va]           (form 3)

movw_reg = {}    # reg -> (imm, insn va)
count = 0
for ins in md.disasm(code, base):
    count += 1
    m = ins.mnemonic
    ops = ins.op_str

    if m == 'ldr' and '[pc' in ops:
        imm = parse_imm(ops)
        if imm is not None:
            pool.setdefault(ins.address + 8 + imm, []).append(ins.address)
        continue

    if m in ('movw', 'mov') and ops.startswith('r'):
        reg = ops.split(',')[0].strip()
        imm = parse_imm(ops)
        if imm is not None and imm <= 0xFFFF:
            movw_reg[reg] = (imm, ins.address)
        continue

    if m == 'movt':
        reg = ops.split(',')[0].strip()
        hi = parse_imm(ops)
        lo = movw_reg.get(reg)
        if hi is not None and lo is not None and ins.address - lo[1] <= 40:
            halves.setdefault(((hi & 0xFFFF) << 16) | lo[0], []).append(lo[1])
        continue

    if m == 'add' and ', pc,' in ops:
        imm = parse_imm(ops)
        if imm is not None:
            pcrel.setdefault(ins.address + 8 + imm, []).append(ins.address)
        continue

print(f'instructions={count}  pool_targets={len(pool)}  movw/movt={len(halves)}  pcrel={len(pcrel)}')

# ---- 3. join ------------------------------------------------------------------
found = 0
print()
for t, label in TARGETS.items():
    print(f'0x{t:x}  {label}')
    hit = False

    for slot in slots.get(t, []):
        refs = pool.get(slot, [])
        if refs:
            hit = True
            print(f'    literal  slot 0x{slot:x}  <- {len(refs)} ldr')
            for va in refs[:12]:
                print(f'        ldr  @ 0x{va:x}')
        else:
            print(f'    literal  slot 0x{slot:x}  (no ldr loads it: pointer table / vtable)')

    for va in halves.get(t, [])[:12]:
        hit = True
        print(f'    movw/movt @ 0x{va:x}')

    for va in pcrel.get(t, [])[:12]:
        hit = True
        print(f'    add pc    @ 0x{va:x}')

    if not hit:
        print('    (no reference found by any of the three forms)')
    else:
        found += 1

print(f'\n{found}/{len(TARGETS)} targets have a code reference')
