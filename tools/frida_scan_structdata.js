// High-frequency scan for a serialized Sexy::StructuredData buffer.
//
// Same magic as before ("DSCP" / 0x50435344 little-endian), but:
//   * only heap-like ranges are scanned (anonymous rw-, no file backing), which is
//     where Buffer/vector allocations live and where the scan is cheap
//   * the interval is 50 ms instead of 2 s, because ServiceRequestFailed()'s buffer
//     is pushed onto the packet queue and popped again within a few milliseconds
//   * scanning stops early once a few distinct samples are collected

const MAGIC = "44 53 43 50";
const SAMPLE = 400;

function hexAt(addr, n) {
    try {
        return Array.from(new Uint8Array(addr.readByteArray(n)))
            .map(b => b.toString(16).padStart(2, "0")).join("");
    } catch (e) {
        return null;
    }
}

function heapRanges() {
    return Process.enumerateRanges("rw-").filter(r => {
        if (r.file && r.file.path) return false;      // skip mapped files
        const sz = r.size;
        return sz >= 64 * 1024 && sz <= 48 * 1024 * 1024;
    });
}

let rounds = 0;
const seen = new Set();

const timer = setInterval(() => {
    rounds++;
    let hits = [];
    for (const r of heapRanges()) {
        try {
            hits = Memory.scanSync(r.base, r.size, MAGIC);
        } catch (e) { continue; }
        if (hits.length) break;
    }
    for (const h of hits) {
        const hex = hexAt(h.address, SAMPLE);
        if (!hex) continue;
        const key = hex.slice(0, 96);
        if (seen.has(key)) continue;
        seen.add(key);
        send({ type: "sample", at: h.address.toString(), round: rounds, hex });
    }
    if (seen.size >= 4 || rounds >= 1800) {           // 1800 * 50ms = 90 s
        clearInterval(timer);
        send({ type: "done", rounds, uniq: seen.size });
    }
}, 50);

send({ type: "armed" });
