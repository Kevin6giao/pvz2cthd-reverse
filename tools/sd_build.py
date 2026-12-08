#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Serialize a Sexy::StructuredData buffer — the binary the game's own packet queue
expects. Reconstructed from a 61-byte sample captured off `NetworkMgr::ReceivedMsgCallback`
(see fact/v-pvz2-structdata-sample.md), and validated by walking that sample with the
same layout: `consumed 35 of 35` with no leftover bytes.

Layout (all little-endian):

    int32  magic        0x50435344  ("DSCP")
    int32  version      3
    int32  stringsLen
    bytes  stringPool   compact C strings, '\0' separated, first byte '\0' = ""
    int32  count        number of values (flat array, containers reference by index)
    count x Value:
        int32 nameOffset    offset into stringPool
        u8    type          1=string(poolOffset:i32) 3=int64(i64) 5=container(lo:i32,hi:i32)
        ...  data per type

Container data is the pair observed in the sample: for a container holding N members
the pair was (N-1, N). Values are a flat array; a container simply encloses the
immediately following members.

Usage (build a response, then install it as a fake response file):

    python tools/sd_build.py --out work/fake/resp_V202.bin --json payload.json
    # or inline:
    python tools/sd_build.py --out x.bin --set erro=0 --set msg='{"ui":1}'

Reading a captured sample back:

    python tools/sd_build.py --dump work/recvmsg_samples.txt
"""
import argparse
import json
import struct
import sys

MAGIC = 0x50435344
VERSION = 3
TYPE_STRING = 1
TYPE_INT64 = 3
TYPE_CONTAINER = 5


class Pool:
    def __init__(self):
        self.blob = bytearray(b"\x00")      # offset 0 is the empty string
        self.index = {"": 0}

    def offset(self, s: str) -> int:
        if s in self.index:
            return self.index[s]
        off = len(self.blob)
        self.blob += s.encode("utf-8") + b"\x00"
        self.index[s] = off
        return off


def value(name_off, vtype, data: bytes) -> bytes:
    return struct.pack("<i", name_off) + bytes([vtype]) + data


def serialize(root: dict) -> bytes:
    """root = ordered dict of name -> str|int|dict (a dict becomes a container)."""
    pool = Pool()
    values = bytearray()
    count = 0

    def emit(name, val):
        nonlocal count
        noff = pool.offset(name)
        if isinstance(val, bool):
            values.extend(value(noff, TYPE_INT64, struct.pack("<q", int(val))))
        elif isinstance(val, int):
            values.extend(value(noff, TYPE_INT64, struct.pack("<q", val)))
        elif isinstance(val, str):
            values.extend(value(noff, TYPE_STRING, struct.pack("<i", pool.offset(val))))
        elif isinstance(val, dict):
            my_index = count
            values.extend(value(noff, TYPE_CONTAINER, b"\x00\x00\x00\x00" * 2))
            count += 1
            n = len(val)
            start = count
            for k, v in val.items():
                emit(k, v)
            # patch the container placeholder with (lastChildIndex, totalCount)
            struct.pack_into("<ii", values, my_index * 9 + 5, start + n - 1, count)
            return
        else:
            raise TypeError(f"unsupported value type for {name!r}: {type(val)}")
        count += 1

    # the sample's root is a nameless container holding the members
    emit("", root)

    out = bytearray()
    out += struct.pack("<II", MAGIC, VERSION)
    out += struct.pack("<i", len(pool.blob)) + pool.blob
    out += struct.pack("<i", count) + values
    return bytes(out)


def dump(path):
    raw = open(path, encoding="utf-8").readline()
    if raw.strip().startswith("{"):
        hexstr = json.loads(raw)["hex"]
    else:
        hexstr = raw.strip()
    b = bytes.fromhex(hexstr)
    magic, ver = struct.unpack_from("<II", b, 0)
    slen = struct.unpack_from("<i", b, 8)[0]
    pool = b[12 : 12 + slen]
    strs = pool.split(b"\x00")
    offs, acc = {}, 0
    for s in strs:
        offs[acc] = s.decode("utf-8", "replace")
        acc += len(s) + 1
    o = 12 + slen
    cnt = struct.unpack_from("<i", b, o)[0]
    print(f"magic={magic:#x} version={ver} stringsLen={slen} count={cnt} total={len(b)}")
    print("pool:", {k: v for k, v in offs.items() if v or k == 0})
    i = o + 4
    for n in range(cnt):
        noff = struct.unpack_from("<i", b, i)[0]
        t = b[i + 4]
        i += 5
        name = offs.get(noff, f"?{noff}")
        if t == TYPE_STRING:
            off = struct.unpack_from("<i", b, i)[0]
            i += 4
            print(f"  #{n} name={name!r} type=string -> {offs.get(off, off)!r}")
        elif t == TYPE_INT64:
            v = struct.unpack_from("<q", b, i)[0]
            i += 8
            print(f"  #{n} name={name!r} type=int64 -> {v}")
        elif t == TYPE_CONTAINER:
            lo, hi = struct.unpack_from("<ii", b, i)
            i += 8
            print(f"  #{n} name={name!r} type=container -> ({lo},{hi})")
        else:
            print(f"  #{n} name={name!r} type={t} UNKNOWN, stopping")
            break
    print("consumed", i, "of", len(b), "->", "OK" if i == len(b) else "MISMATCH")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump")
    ap.add_argument("--out")
    ap.add_argument("--json", help="file with a flat JSON object of name -> value")
    ap.add_argument("--set", action="append", default=[], metavar="K=V")
    a = ap.parse_args()

    if a.dump:
        dump(a.dump)
        return

    payload = {}
    if a.json:
        payload = json.load(open(a.json, encoding="utf-8"))
    for kv in a.set:
        k, _, v = kv.partition("=")
        try:
            payload[k] = int(v)
        except ValueError:
            payload[k] = v

    if not payload:
        ap.error("nothing to serialize: pass --json and/or --set")
    blob = serialize(payload)
    open(a.out, "wb").write(blob)
    print(f"[+] wrote {len(blob)} bytes -> {a.out}")
    dump_bytes = blob.hex()
    print("[+] hex:", dump_bytes)


if __name__ == "__main__":
    main()
