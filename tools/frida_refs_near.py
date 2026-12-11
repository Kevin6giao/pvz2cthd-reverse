"""Read the three suspected table regions inside m_pNetWorkMsgProc and look for the pointer
to the heap copy of "V600" (0xd09d19bc); the node's second field should be the handler."""
import frida, time, json, sys

TARGET = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0xd09d19bc

JS = r"""
var base = null, mods = Process.enumerateModules();
for (var i = 0; i < mods.length; i++) if (mods[i].name === 'libSrc.so') { base = mods[i].base; break; }
var target = __TARGET__;
var g = base.add(0x18a2174).readPointer();
var proc = g.add(8).readPointer();
var textLo = base, textHi = base.add(0x1600000);

var fields = [];
for (var off = 0; off < 0x80; off += 4) {
  try { fields.push(proc.add(off).readU32()); } catch (e) { fields.push(0); }
}
var regions = [];
[[0x20, 0x2c], [0x40, 0x4c], [0x58, 0x64]].forEach(function (pair) {
  var p = fields[pair[0] / 4] ? ptr(fields[pair[0] / 4]) : null;
  var cnt = fields[pair[1] / 4];
  if (p) regions.push({ at: p.toString(), count: cnt });
});
send({ t: 'regions', list: regions });

var hits = [];
regions.forEach(function (r) {
  var start = ptr(r.at);
  for (var k = 0; k < 400; k++) {
    var a = start.add(k * 4);
    var v;
    try { v = a.readU32(); } catch (e) { break; }
    if (v === target) {
      var ctx = [];
      for (var d = -8; d <= 16; d += 4) {
        var cv = 0;
        try { cv = a.add(d).readU32(); } catch (e) {}
        var label = '';
        if (cv > textLo.toUInt32() && cv < textHi.toUInt32()) label = 'CODE+0x' + (cv - textLo.toUInt32()).toString(16);
        ctx.push({ d: d, v: '0x' + cv.toString(16), label: label });
      }
      hits.push({ at: a.toString(), region: r.at, ctx: ctx });
    }
  }
});
send({ t: 'hits', n: hits.length, list: hits.slice(0, 10) });
"""

js = JS.replace("__TARGET__", str(TARGET))
dev = frida.get_device_manager().add_remote_device("127.0.0.1:27042")
sess = dev.attach("Gadget")
sc = sess.create_script(js)
out = []
sc.on("message", lambda m, d: out.append(m))
sc.load()
time.sleep(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
for m in out:
    if m.get("type") == "send":
        p = m["payload"]
        if p.get("t") == "hits":
            print("hits:", p["n"])
            for h in p["list"]:
                print("  ref at", h["at"])
                for c in h["ctx"]:
                    print("     ", c["d"], c["v"], c["label"])
        else:
            print(json.dumps(p, ensure_ascii=False))
    else:
        print("ERR", m.get("description", m))
sess.detach()
