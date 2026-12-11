import frida, time, json, sys, importlib.util

spec = importlib.util.spec_from_file_location("sd", r"tools\sd_build.py")
sd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sd)

LOGIN = json.dumps({
    "ui": 10000001, "st": 1796713637, "sk": "0123456789abcdef0123456789abcdef",
    "s": "bypassed", "ok": "", "nk": "", "uk": False, "upis": 3600, "rt": "",
    "i": 0, "in": True, "day": 0, "bui": False, "nab": False, "stage": "",
}, separators=(",", ":"))
FRAME = sd.serialize({"i": "V202", "r": 0, "e": LOGIN}).hex()

JS = r"""
var base = null, mods = Process.enumerateModules();
for (var i = 0; i < mods.length; i++) if (mods[i].name === 'libSrc.so') { base = mods[i].base; break; }
var hex = "__HEX__";
var logins = 0;
Interceptor.attach(base.add(0xf93448), {
  onEnter: function (a) { logins++; var e=-1; try { e = a[1].add(4).readS32(); } catch (x) {} send({ t: 'LOGIN', n: logins, erro: e }); }
});
var g = base.add(0x18a2174).readPointer();
var proc = g.add(8).readPointer();
var fn = proc.readPointer().add(12).readPointer();
var n = hex.length / 2, buf = Memory.alloc(n + 8), bytes = [];
for (var i = 0; i < n; i++) bytes.push(parseInt(hex.substr(i * 2, 2), 16));
buf.writeByteArray(bytes);
send({ t: 'inject', nm: g.toString(), proc: proc.toString(), len: n });
new NativeFunction(fn, 'void', ['pointer', 'pointer', 'int'])(proc, buf, n);
setTimeout(function () { send({ t: 'done', logins: logins }); }, 1500);
"""

dev = frida.get_device_manager().add_remote_device("127.0.0.1:27042")
sess = dev.attach("Gadget")
sc = sess.create_script(JS.replace("__HEX__", FRAME))
out = []
sc.on("message", lambda m, d: out.append(m))
sc.load()
time.sleep(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
for m in out:
    if m.get("type") == "send":
        print(json.dumps(m["payload"], ensure_ascii=False))
    else:
        print("ERR", m.get("description", m))
sess.detach()
