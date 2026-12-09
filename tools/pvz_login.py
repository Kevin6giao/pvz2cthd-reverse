#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-shot: launch the patched build, inject the V202 success frame, tap Start.

Requires backup/pvz_netmsgfix-20261209.apk installed (NetWorkMsg.msg patch +
signature bypass). The frame's signature field is irrelevant because the build
skips the comparison.
"""
import importlib.util
import json
import subprocess
import threading
import time

import frida

ADB = r"D:\tools\scrcpy\scrcpy-win64-v5.0.1\adb.exe"
PKG = "com.popcap.pvz2cthd"
ACT = "com.popcap.pvz2cmhd.SexyAppActivity"
JS = r"D:\hermes\zhiwu\work\frida_feed.js"
BOOT_WAIT = 45
TAP = ("1832", "1114")

_spec = importlib.util.spec_from_file_location("sd", r"D:\hermes\zhiwu\tools\sd_build.py")
sd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sd)

LOGIN = json.dumps({
    "ui": 10000001, "st": 1796713637, "sk": "0123456789abcdef0123456789abcdef",
    "s": "bypassed", "ok": "", "nk": "", "uk": False, "upis": 3600, "rt": "",
    "i": 0, "in": True, "day": 0, "bui": False, "nab": False, "stage": "",
}, separators=(",", ":"))


def adb(*args, timeout=120):
    return subprocess.run([ADB, *args], capture_output=True, timeout=timeout).stdout.decode("utf-8", "replace")


def main():
    print("[1] restart game")
    adb("shell", f"run-as {PKG} rm -f /data/data/{PKG}/filesNo_Backup/networkcache.dat")
    adb("shell", "am", "force-stop", PKG)
    time.sleep(2)
    adb("shell", "am", "start", "-n", f"{PKG}/{ACT}")
    adb("forward", "tcp:27042", "tcp:27042")
    print(f"[2] wait {BOOT_WAIT}s for boot")
    time.sleep(BOOT_WAIT)

    print("[3] inject V202 success frame")
    res = {}

    def run():
        try:
            dev = frida.get_device_manager().add_remote_device("127.0.0.1:27042")
            session = dev.attach("Gadget")
            s = session.create_script(open(JS, encoding="utf-8").read())
            s.on("message", lambda m, d: None)
            s.load()
            frame = sd.serialize({"i": "V202", "r": 0, "e": LOGIN}).hex()
            deadline = time.time() + 10
            while time.time() < deadline:
                r = s.exports_sync.feed(frame)
                if r and r.startswith("fed"):
                    res["feed"] = r
                    break
                time.sleep(0.5)
            time.sleep(1.5)
            session.detach()
        except Exception as e:
            res["error"] = repr(e)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(40)
    print("    ", res)

    print("[4] tap Start")
    adb("shell", "input", "tap", *TAP)
    time.sleep(10)
    out = adb("logcat", "-d", timeout=120)
    tx = [l.split(": ", 1)[-1] for l in out.splitlines() if "CreateHttpTransaction" in l]
    print(f"[5] requests since start: {len(tx)}")
    for l in tx[:8]:
        print("     ", l)
    subprocess.run(f'cmd /c ""{ADB}" exec-out screencap -p > "work\\nt\\cli_login.png""', shell=True, timeout=120)
    print("[6] screenshot: work/nt/cli_login.png")


if __name__ == "__main__":
    main()
