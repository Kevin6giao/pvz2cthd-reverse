import frida, time, json, sys

LOCK = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0xebb89728

JS = r"""
var lockaddr = ptr(__LOCK__);
var out = [];
try { out.push({ dump: lockaddr.sub(0x40).readByteArray(0x80) }); } catch (e) { out.push({ dumperr: e.message }); }
try {
  var v = lockaddr.readU32();
  out.push({ lockval: '0x' + v.toString(16) });
} catch (e) {}
try {
  var head = lockaddr.sub(0x40).readPointer();
  var r = Process.findRangeByAddress(head);
  out.push({ pre: head.toString(), in: r ? (r.file ? r.file.path.split('/').pop() : 'anon') : 'unmapped' });
  var w0 = head.readPointer();
  var m = Process.findModuleByAddress(w0);
  out.push({ w0: w0.toString(), mod: m ? m.name : '?' , off: m ? '0x' + w0.sub(m.base).toString(16) : '' });
} catch (e) { out.push({ hdrs: e.message }); }
send({ t: 'lock', list: out.map(function (o) {
  if (o.dump) return { dump: Array.from(new Uint8Array(o.dump)).map(function (b) { return b.toString(16).padStart(2, '0'); }).join(' ') };
  return o;
}) });

var ths = Process.enumerateThreads();
send({ t: 'threads', n: ths.length });
ths.forEach(function (t) {
  var rec = { tid: t.id, name: t.name };
  try {
    rec.bt = Thread.backtrace(t.context, Backtracer.FUZZY).slice(0, 8).map(function (a) {
      var m = Process.findModuleByAddress(a);
      return m ? (m.name + '+0x' + a.sub(m.base).toString(16)) : a.toString();
    });
  } catch (e) { rec.err = e.message; }
  try { rec.state = t.state; } catch (e) {}
  send({ t: 'th', rec: rec });
});
"""

js = JS.replace("__LOCK__", str(LOCK))
dev = frida.get_device_manager().add_remote_device("127.0.0.1:27042")
sess = dev.attach("Gadget")
sc = sess.create_script(js)
out = []
sc.on("message", lambda m, d: out.append(m))
sc.load()
time.sleep(int(sys.argv[1]) if len(sys.argv) > 1 else 12)
for m in out:
    if m.get("type") == "send":
        p = m["payload"]
        if p.get("t") == "th":
            r = p["rec"]
            print("TID %-8s %-24s %s" % (r.get("tid"), (r.get("name") or "")[:24], r.get("bt") or r.get("err")))
        else:
            print(json.dumps(p, ensure_ascii=False))
    else:
        print("ERR", m.get("description", m))
sess.detach()
