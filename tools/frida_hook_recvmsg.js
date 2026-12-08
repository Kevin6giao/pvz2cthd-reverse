// Dump Sexy::StructuredData buffers pushed into the game's own packet queue.
//
// Targets located statically from HttpRequest::ServiceRequestFailed (VA 0xf79714):
//     0xf797f0  bl 0x120a674   ; StructuredData::WriteToBuffer(Buffer* r0, StructuredData* r1)
//     0xf79804  bl 0x112d604   ; Buffer::GetDataLen()
//     0xf79810  bl 0xf79ee0    ; NetworkMgr::ReceivedMsgCallback(unsigned char* buf, int len)
//
// ReceivedMsgCallback's first argument is the serialized buffer, so no structure
// walking and no memory scanning is needed. No live server is required: every
// failing request (DNS is dead) goes through
// ServiceRequestFailed -> WriteToBuffer -> ReceivedMsgCallback.
//
// Layout expected (StructuredData::WriteToBuffer):
//     int32 0x50435344 ("DSCP") | int32 version(3) | int32 stringsLen + chars
//     int32 count | count x Value::WriteToBuffer
// The Value layout is what the dump exists to reveal.
//
// NOTE libSrc.so is dlopen()ed late, so the script polls for it instead of
// assuming it is already mapped (frida 17 also has no Process.findModuleByName).

const MAXLEN = 768;
const seen = new Set();
let calls = 0;
let hooked = false;

function hexAt(p, n) {
    try {
        return Array.from(new Uint8Array(p.readByteArray(n)))
            .map(b => b.toString(16).padStart(2, "0")).join("");
    } catch (e) {
        return null;
    }
}

function tryHook(attempt) {
    if (hooked) return;
    const MOD = Process.enumerateModules().find(m => m.name === "libSrc.so");
    if (!MOD) {
        if (attempt % 10 === 0) send({ type: "waiting", attempt });
        if (attempt > 300) { send({ type: "fatal", why: "timeout waiting libSrc" }); return; }
        setTimeout(() => tryHook(attempt + 1), 1000);
        return;
    }
    const RECVMSG = MOD.base.add(0xf79ee0);
    send({ type: "armed", base: MOD.base.toString(), recv: RECVMSG.toString(), waited: attempt });
    Interceptor.attach(RECVMSG, {
        onEnter(args) {
            calls++;
            const buf = args[0];
            const len = args[1].toInt32();
            if (calls <= 3) send({ type: "call", n: calls, len, ptr: buf.toString() });
            if (buf.isNull() || len <= 0) return;
            const data = hexAt(buf, Math.min(len, MAXLEN));
            if (!data) return;
            const key = data.slice(0, 64);
            if (seen.has(key)) return;
            seen.add(key);
            send({ type: "sample", n: calls, len, hex: data });
        }
    });
    hooked = true;
}

tryHook(0);
