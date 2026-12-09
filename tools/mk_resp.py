#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a `{i, r, e}` response frame for a protocol req from the reflection field table.

  python tools/mk_resp.py --req V202 --cls S2C_ICloud_LoginResult --out work/fake/resp.bin
  python tools/mk_resp.py --req V202 --cls S2C_ICloud_LoginResult --set ui=10000001 --set sk=abc --out x.bin
  python tools/mk_resp.py --req V202 --cls S2C_ICloud_LoginResult --erro 45014 --out x.bin

Field defaults come from work/s2c_fields.json (extracted by work/extract_s2c.py):
int -> 0, bool -> false, string -> "", vector -> [], nested class -> {}.
"""
import argparse
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
FIELDS = HERE.parent / "work" / "s2c_fields.json"

_spec = importlib.util.spec_from_file_location("sd_build", HERE / "sd_build.py")
sdb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sdb)

INT_T = ("int", "int32", "int64", "uint", "uint32", "uint64", "long", "short",
         "unsigned", "size_t", "pvztime_t", "float", "double")


def default_for(type_str, table):
    t = type_str.strip()
    if t == "bool":
        return False
    if t.startswith("std::vector"):
        return []
    if t.startswith("std::string") or t.startswith("std::wstring"):
        return ""
    if any(t.startswith(k) for k in INT_T):
        return 0
    return {}


def build_json(cls, table):
    if cls not in table:
        return None
    obj = {}
    for f in table[cls]["fields"]:
        obj[f["short"]] = default_for(f["type"], table)
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--req", required=True)
    ap.add_argument("--cls")
    ap.add_argument("--erro", type=int, default=0)
    ap.add_argument("--set", action="append", default=[], metavar="K=V")
    ap.add_argument("--json", help="file with the e payload (object)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()

    table = json.loads(FIELDS.read_text(encoding="utf-8")) if FIELDS.exists() else {}

    if a.json:
        payload = json.loads(pathlib.Path(a.json).read_text(encoding="utf-8"))
    elif a.cls:
        payload = build_json(a.cls, table)
        if payload is None:
            print(f"[!] class {a.cls} not in {FIELDS}", file=sys.stderr)
            sys.exit(2)
    else:
        payload = {}

    for kv in a.set:
        k, _, v = kv.partition("=")
        try:
            payload[k] = int(v)
        except ValueError:
            if v in ("true", "false"):
                payload[k] = v == "true"
            else:
                payload[k] = v

    e = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    frame = {"i": a.req, "r": a.erro, "e": e}
    blob = sdb.serialize(frame)
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_bytes(blob)
    print(f"[+] {a.out}  {len(blob)} B  req={a.req} erro={a.erro} e={e[:120]}")
    if a.show:
        print("[hex]", blob.hex())


if __name__ == "__main__":
    main()
