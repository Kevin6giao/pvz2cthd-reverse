import frida, time, json, sys, importlib.util

spec = importlib.util.spec_from_file_location("sd", r"tools\sd_build.py")
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)

LOGIN = json.dumps({
    "ui": 10000001, "st": 1796713637, "sk": "0123456789abcdef0123456789abcdef",
    "s": "bypassed", "ok": "", "nk": "", "uk": False, "upis": 3600, "rt": "",
    "i": 0, "in": True, "day": 0, "bui": False, "nab": False, "stage": "",
}, separators=(",", ":"))
PAYLOADS = {"V202": LOGIN}
STATS = r"work\resp_stats.json"

JS = r"""
var base = null, mods = Process.enumerateModules();
for (var i = 0; i < mods.length; i++) if (mods[i].name === 'libSrc.so') { base = mods[i].base; break; }
if (!base) { send({ t: 'fatal' }); } else {
  var payloads = __PAYLOADS__;
  var logins = 0, seen = {}, fedCount = {};
  Interceptor.attach(base.add(0xf93448), { onEnter: function () { logins++; } });

  function p32(a, v) { a.push(v & 0xff, (v >>> 8) & 0xff, (v >>> 16) & 0xff, (v >>> 24) & 0xff); }
  function buildFrame(name, payload) {
    var pool = [0], vals = [];
    function add(s) { var o = pool.length; for (var i = 0; i < s.length; i++) pool.push(s.charCodeAt(i) & 0xff); pool.push(0); return o; }
    var off_i = add('i'), off_name = add(name), off_r = add('r');
    var withE = !!payload, off_e = withE ? add('e') : -1, off_pl = withE ? add(payload) : -1;
    var count = withE ? 4 : 3;
    p32(vals, 0); vals.push(5); p32(vals, count - 1); p32(vals, count);
    p32(vals, off_i); vals.push(1); p32(vals, off_name);
    p32(vals, off_r); vals.push(3); p32(vals, 0); p32(vals, 0);
    if (withE) { p32(vals, off_e); vals.push(1); p32(vals, off_pl); }
    var out = [];
    p32(out, 0x50435344); p32(out, 3); p32(out, pool.length);
    out = out.concat(pool); p32(out, count);
    return out.concat(vals);
  }
  function getProc() {
    try {
      var g = base.add(0x18a2174).readPointer();
      if (g.isNull()) return null;
      var p = g.add(8).readPointer();
      return p.isNull() ? null : p;
    } catch (e) { return null; }
  }
  function feed(name) {
    var proc = getProc();
    if (!proc) return false;
    var fn = proc.readPointer().add(12).readPointer();
    var bytes = buildFrame(name, payloads[name] || null);
    var buf = Memory.alloc(bytes.length + 8);
    buf.writeByteArray(bytes);
    try {
      new NativeFunction(fn, 'void', ['pointer', 'pointer', 'int'])(proc, buf, bytes.length);
      fedCount[name] = (fedCount[name] || 0) + 1;
      return true;
    } catch (e) { return false; }
  }

  Interceptor.attach(base.add(0xf798ec), {
    onEnter: function (a) {
      var req = null;
      try { req = a[1].readPointer().readCString(); } catch (e) {}
      if (!req || !req.length) return;
      seen[req] = (seen[req] || 0) + 1;
      setTimeout(function () { feed(req); }, 5);
    }
  });

  setInterval(function () {
    send({ t: 'stat', logins: logins, reqs: seen, fed: fedCount, tids: Process.enumerateThreads().length });
  }, 5000);
}
"""

js = JS.replace("__PAYLOADS__", json.dumps(PAYLOADS))


def write_stats(payload):
    try:
        old = {}
        try:
            old = json.load(open(STATS, encoding="utf-8"))
        except Exception:
            pass
        old.update(payload)
        json.dump(old, open(STATS, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:
        pass


secs = int(sys.argv[1]) if len(sys.argv) > 1 else 180
try:
    json.dump({}, open(STATS, "w", encoding="utf-8"))
except Exception:
    pass

dev = frida.get_device_manager().add_remote_device("127.0.0.1:27042")
sess = dev.attach("Gadget")


def on_message(m, d):
    if m.get("type") == "send":
        p = m["payload"]
        if p.get("t") == "stat":
            write_stats(p)


sc = sess.create_script(js)
sc.on("message", on_message)
sc.load()
time.sleep(secs)
sess.detach()
