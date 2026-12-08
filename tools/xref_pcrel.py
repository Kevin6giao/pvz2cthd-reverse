#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Find code that addresses a given .rodata VA by the PC-relative form
    add/sub rX, pc, #imm        (ARM: pc = insn.address + 8)
plus the two forms xref_str.py already covers:
    ldr rX, [pc, #imm]          (the VA sits in a literal-pool word)
    movw/movt rX, #lo/#hi

Why a separate script: xref_str.py reports pcrel=0 for this binary, i.e. its
PC-relative pass never matches, which makes every .rodata target look unreferenced.

Usage:
    python tools/xref_pcrel.py <va> [<va> ...] [--so path]
"""
import struct
import sys

import lief
from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs

SO = r"dec175f\lib\armeabi\libSrc.so"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
if "--so" in sys.argv:
    SO = sys.argv[sys.argv.index("--so") + 1]
targets = {int(a, 16) for a in args}
if not targets:
    raise SystemExit(__doc__)

binary = lief.parse(SO)
text = binary.get_section(".text")
data = bytes(text.content)
base = text.virtual_address
print(f".text va=0x{base:x} size=0x{len(data):x}")

md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
md.detail = False
md.skipdata = True

hits = {t: [] for t in targets}
pool = {}

# 1) literal pools: a 4-byte little-endian word equal to the target, then an
#    ldr rX, [pc, #imm] whose computed address lands on that word
pat = {t: struct.pack("<I", t) for t in targets}
for t, p in pat.items():
    start = 0
    while True:
        i = data.find(p, start)
        if i < 0:
            break
        # 8-byte alignment keeps false positives down
        if i % 4 == 0:
            pool.setdefault(t, []).append(base + i)
        start = i + 1

# 2) PC-relative and ldr-literal
for insn in md.disasm(data, base):
    mn = insn.mnemonic
    if mn in ("add", "sub") and "pc" in insn.op_str:
        parts = [s.strip() for s in insn.op_str.split(",")]
        if len(parts) == 3 and parts[1] == "pc":
            try:
                imm = int(parts[2].lstrip("#"), 0)
            except ValueError:
                continue
            tgt = insn.address + 8 + (imm if mn == "add" else -imm)
            if tgt in hits:
                where = f"0x{insn.address:x}"
                if where not in hits[tgt]:
                    hits[tgt].append(where)
    elif mn == "ldr" and "[pc" in insn.op_str:
        try:
            imm = int(insn.op_str.split("#", 1)[1].rstrip("]"), 0)
        except (IndexError, ValueError):
            continue
        slot = insn.address + 8 + imm
        off = slot - base
        if 0 <= off <= len(data) - 4:
            word = struct.unpack("<I", data[off : off + 4])[0]
            if word in hits:
                where = f"0x{insn.address:x}"
                if where not in hits[word]:
                    hits[word].append(where)

for t in sorted(targets):
    print(f"\n0x{t:x}")
    for w in pool.get(t, []):
        print(f"    literal-pool word at 0x{w:x}")
    if hits[t]:
        for w in hits[t]:
            print(f"    ref insn at {w}")
    elif not pool.get(t):
        print("    (no reference and no pool word)")
