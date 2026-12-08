#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pin INetworkMsgProcess::GetRandom() to a constant, so the client-side
GetServerSignature() becomes predictable and a local fake server can compute a
matching m_signature without ever seeing the client's random seed.

Where it came from (all static, no device needed):

    GetServerSignature()  = VA 0xf7cfa0
        inner 0xf7d17c:  ldr r2,[r7] ; ldr r2,[r2,#0x100] ; blx r2   <- virtual GetRandom()
    GetRandom()           = VA 0xf7abd8
        0xf7abe4  mov r4, r0
        0xf7abe8  ldr r0, [r0, #0x1d4]        ; m_random (member offset 0x1D4)
        0xf7abec  cmp r0, #0
        0xf7abf0  bne 0xf7ac2c                ; already cached -> return it
        0xf7abfc  bl  gettimeofday
        0xf7ac1c  mla r0, tv_sec, #1000, tv_usec/1000   ; seed = MILLISECOND timestamp
        0xf7ac20  bl  srand48
        0xf7ac24  bl  lrand48
        0xf7ac28  str r0, [r4, #0x1d4]        ; m_random = lrand48()

Patch (2 instructions, 8 bytes at file offset 0xf7abd8; first LOAD has
p_offset == p_vaddr so VA == file offset):

    mov r0, #0x2A      ; 0xE3A0002A
    bx  lr             ; 0xE12FFF1E

It deliberately does NOT write m_random: every call returns the same constant,
so GetClientSignature()/GetServerSignature() on the client stay consistent with
what the fake server computes, and no other consumer of the cached value is
disturbed.

Usage:
    python tools/patch_getrandom.py            # apply to dec175f tree
    python tools/patch_getrandom.py --revert
    python tools/patch_getrandom.py --so other.so --out patched.so
"""
import pathlib
import struct
import sys

SO = pathlib.Path(r"D:\hermes\zhiwu\dec175f\lib\armeabi\libSrc.so")
OFFSET = 0xF7ABD8
ORIGINAL = struct.pack("<II", 0xE92D4830, 0xE28DB00C)   # push {r4,r5,fp,lr} ; add fp,sp,#0xc
PATCHED = struct.pack("<II", 0xE3A0002A, 0xE12FFF1E)    # mov r0,#0x2A ; bx lr

args = sys.argv[1:]
so = SO
out = None
if "--so" in args:
    so = pathlib.Path(args[args.index("--so") + 1])
if "--out" in args:
    out = pathlib.Path(args[args.index("--out") + 1])

data = bytearray(so.read_bytes())
cur = bytes(data[OFFSET : OFFSET + 8])
revert = "--revert" in args

if revert:
    if cur == ORIGINAL:
        print("[=] already original")
    elif cur == PATCHED:
        data[OFFSET : OFFSET + 8] = ORIGINAL
        so.write_bytes(data)
        print("[+] reverted: GetRandom() uses srand48/lrand48 again")
    else:
        print("[!] neither original nor patched bytes here:", cur.hex())
        raise SystemExit(2)
else:
    if cur == PATCHED:
        print("[=] already patched (idempotent)")
    elif cur != ORIGINAL:
        print("[!] expected the original prologue, found:", cur.hex())
        print("    (did another patch script touch 0xf7abd8?)")
        raise SystemExit(2)
    else:
        data[OFFSET : OFFSET + 8] = PATCHED
        target = out or so
        target.write_bytes(data)
        print(f"[+] GetRandom() pinned to 0x2A at file offset {OFFSET:#x} -> {target}")

# sanity: re-read and decode
chk = (out or so).read_bytes()
w = struct.unpack("<II", chk[OFFSET : OFFSET + 8])
print("[+] bytes now:", " ".join(f"{x:08x}" for x in w))
if w == (0xE3A0002A, 0xE12FFF1E):
    print("[+] decode: mov r0, #0x2a ; bx lr")
elif w == (0xE92D4830, 0xE28DB00C):
    print("[+] decode: push {r4,r5,fp,lr} ; add fp, sp, #0xc  (original)")
