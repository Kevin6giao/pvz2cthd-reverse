import struct, zipfile

TAGS = {0:"NULL",1:"NEEDED",2:"PLTRELSZ",3:"PLTGOT",4:"HASH",5:"STRTAB",6:"SYMTAB",7:"RELA",
        8:"RELASZ",9:"RELAENT",10:"STRSZ",11:"SYMENT",12:"INIT",13:"FINI",14:"SONAME",15:"RPATH",
        16:"SYMBOLIC",17:"REL",18:"RELSZ",19:"RELENT",20:"PLTREL",21:"DEBUG",22:"TEXTREL",
        23:"JMPREL",24:"BIND_NOW",25:"INIT_ARRAY",26:"FINI_ARRAY",27:"INIT_ARRAYSZ",
        28:"FINI_ARRAYSZ",30:"FLAGS",32:"PREINIT_ARRAY",33:"PREINIT_ARRAYSZ"}

def dump(path_or_bytes, label, limit=None):
    b = path_or_bytes
    e_shoff = struct.unpack_from("<I", b, 0x20)[0]
    e_shentsize = struct.unpack_from("<H", b, 0x2E)[0]
    e_shnum = struct.unpack_from("<H", b, 0x30)[0]
    e_shstrndx = struct.unpack_from("<H", b, 0x32)[0]
    sh_str = e_shoff + e_shstrndx*e_shentsize
    str_off = struct.unpack_from("<I", b, sh_str+0x10)[0]
    secs = {}
    for i in range(e_shnum):
        o = e_shoff + i*e_shentsize
        name, typ, flags, addr, off, size = struct.unpack_from("<IIIIII", b, o)
        nm = b[str_off+name:b.index(b"\0", str_off+name)].decode("latin1")
        secs[nm] = (addr, off, size)
    a,o,sz = secs[".dynamic"]
    da,do,dsz = secs[".dynstr"]
    print(f"--- {label} ---")
    out=[]
    for k in range(0, sz, 8):
        tag, val = struct.unpack_from("<iI", b, o+k)
        if tag == 0: break
        nm = TAGS.get(tag, str(tag))
        if tag == 1:
            nm += " " + b[do+val:b.index(b"\0", do+val)].decode("latin1")
        out.append(f"{nm}({val:#x})")
    print("  " + " ".join(out))
    missing = [t for t in (5,6,10,11,23,20) if not any(f.startswith(TAGS[t]+"(") for f in out)]
    print("  missing-core:", missing if missing else "none")

z = zipfile.ZipFile(r"..\..\backup\pvz_netnr-GOOD-20261207.apk")
dump(z.read("lib/armeabi/libpvzfast.so"), "orig libpvzfast.so")
dump(open("libpvzhook.so","rb").read(), "our libpvzhook.so")
