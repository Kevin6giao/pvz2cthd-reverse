import struct, zipfile

def phdrs(b, label):
    e_phoff = struct.unpack_from("<I", b, 0x1C)[0]
    e_phentsize = struct.unpack_from("<H", b, 0x2A)[0]
    e_phnum = struct.unpack_from("<H", b, 0x2C)[0]
    print(f"--- {label} ---")
    for i in range(e_phnum):
        o = e_phoff + i*e_phentsize
        t, off, va, pa, fs, ms, fl, al = struct.unpack_from("<8I", b, o)
        kind = {1:"LOAD",2:"DYNAMIC",6:"PHDR",7:"TLS",0x70000001:"ARM_EXIDX"}.get(t, str(t))
        if kind in ("LOAD","DYNAMIC","ARM_EXIDX"):
            print(f"  {kind:10s} off={off:#08x} va={va:#08x} filesz={fs:#08x} memsz={ms:#08x} flags={fl} align={al:#x}")

z = zipfile.ZipFile(r"..\..\backup\pvz_netnr-GOOD-20261207.apk")
phdrs(z.read("lib/armeabi/libpvzfast.so"), "orig libpvzfast.so")
phdrs(open("libpvzhook.so","rb").read(), "our libpvzhook.so")
