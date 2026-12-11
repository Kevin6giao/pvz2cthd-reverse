import frida, time, json, sys

JS = r"""
var base = null, mods = Process.enumerateModules();
for (var i = 0; i < mods.length; i++) if (mods[i].name === 'libSrc.so') { base = mods[i].base; break; }
var g = base.add(0x18a2174).readPointer();
var proc = g.add(8).readPointer();
send({ t: 'proc', v: proc.toString(), vt: proc.readPointer().sub(base).toString(16) });
var rows = [];
for (var off = 0; off < 0x80; off += 4) {
  var v = proc.add(off).readU32();
  if (v === 0) continue;
  var label = 'val';
  var p = ptr(v);
  var r = null;
  try { r = Process.findRangeByAddress(p); } catch (e) {}
  if (r) {
    if (p.compare(base) >= 0 && p.compare(base.add(0x1900000)) < 0) label = 'libsrc+0x' + p.sub(base).toString(16);
    else label = 'ptr(' + (r.file ? r.file.path.split('/').pop() : 'anon') + ')';
  }
  rows.push(['0x' + off.toString(16), '0x' + v.toString(16), label]);
}
send({ t: 'dump', rows: rows });
"""

dev = frida.get_device_manager().add_remote_device("127.0.0.1:27042")
sess = dev.attach("Gadget")
sc = sess.create_script(JS)
out = []
sc.on("message", lambda m, d: out.append(m))
sc.load()
time.sleep(int(sys.argv[1]) if len(sys.argv) > 1 else 12)
for m in out:
    if m.get("type") == "send":
        p = m["payload"]
        if p.get("t") == "dump":
            for r in p["rows"]:
                print("  ", "  ".join(r))
        else:
            print(json.dumps(p, ensure_ascii=False))
    else:
        print("ERR", m.get("description", m))
sess.detach()
