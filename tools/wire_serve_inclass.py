#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Put a loopback HTTP server INSIDE AndroidHttpTransaction itself.

Why inside: referencing any external class from this file makes every method that does
so fail ART verification, and the native side then aborts the process on the first JNI
call (EXIT_SELF, no Java exception, no crash entry). Verified across
TwApplication.onCreate / <init> / run() / Start() and across smali-handwriten,
javac+d8, and baksmali-roundtrip builds — see fact/x-pvz2-inapk-server-exit-self.md.

Shape used here (no new class, no new field):
  * serveLoop() is a *private static method of this same class*.
  * Start() launches a second thread with `new Thread(p0, "FakeSrv")` — p0 is already a
    Runnable (this class), exactly like the original `new Thread(p0)`.
  * run() dispatches on Thread.currentThread().getName(): the thread named "FakeSrv"
    runs serveLoop() and never returns; every other thread takes the original path.

Stage 1 (this file): answer 200 with an empty body, to prove the socket path works at
all before introducing response bodies.

Usage:
    python tools/wire_serve_inclass.py            # apply
    python tools/wire_serve_inclass.py --revert
"""
import pathlib
import re
import sys

SMALI = pathlib.Path(r"D:\hermes\zhiwu\dec_clean\smali\com\popcap\SexyAppFramework\AndroidHttpTransaction.smali")

MARK = "# FAKE_SRV_INCLASS"

SERVE_LOOP = f"""
{MARK} loopback server living in this very class (see the module docstring of
# tools/wire_serve_inclass.py for why it must not be a separate class)
.method private static serveLoop()V
    .locals 4

    :try_start_0
    new-instance v0, Ljava/net/ServerSocket;

    const/16 v1, 0x1fa3

    invoke-direct {{v0, v1}}, Ljava/net/ServerSocket;-><init>(I)V

    :loop
    invoke-virtual {{v0}}, Ljava/net/ServerSocket;->accept()Ljava/net/Socket;

    move-result-object v1

    invoke-virtual {{v1}}, Ljava/net/Socket;->getInputStream()Ljava/io/InputStream;

    move-result-object v2

    const/16 v3, 0x2000

    new-array v3, v3, [B

    invoke-virtual {{v2, v3}}, Ljava/io/InputStream;->read([B)I

    invoke-virtual {{v1}}, Ljava/net/Socket;->getOutputStream()Ljava/io/OutputStream;

    move-result-object v2

    const-string v3, "HTTP/1.1 200 OK\\r\\nContent-Length: 0\\r\\nConnection: close\\r\\n\\r\\n"

    invoke-virtual {{v3}}, Ljava/lang/String;->getBytes()[B

    move-result-object v3

    invoke-virtual {{v2, v3}}, Ljava/io/OutputStream;->write([B)V

    invoke-virtual {{v2}}, Ljava/io/OutputStream;->flush()V

    invoke-virtual {{v1}}, Ljava/net/Socket;->close()V

    goto :loop
    :try_end_0
    .catch Ljava/lang/Throwable; {{:try_start_0 .. :try_end_0}} :catch_0

    :catch_0
    move-exception v0

    return-void
.end method
"""

RUN_HEAD = f"""    {MARK} the "FakeSrv" thread serves HTTP; every other thread behaves as before
    invoke-static {{}}, Ljava/lang/Thread;->currentThread()Ljava/lang/Thread;

    move-result-object v0

    invoke-virtual {{v0}}, Ljava/lang/Thread;->getName()Ljava/lang/String;

    move-result-object v0

    const-string v1, "FakeSrv"

    invoke-virtual {{v0, v1}}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v0

    if-eqz v0, :fake_srv_client

    invoke-static {{}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->serveLoop()V

    return-void

    :fake_srv_client
"""

START_HEAD = f"""    {MARK} spawn the serving thread first (p0 is already a Runnable)
    new-instance v1, Ljava/lang/Thread;

    const-string v2, "FakeSrv"

    invoke-direct {{v1, p0, v2}}, Ljava/lang/Thread;-><init>(Ljava/lang/Runnable;Ljava/lang/String;)V

    invoke-virtual {{v1}}, Ljava/lang/Thread;->start()V

"""


def main():
    revert = "--revert" in sys.argv
    t = SMALI.read_text(encoding="utf-8")

    if revert:
        t = re.sub(r"\n# FAKE_SRV_INCLASS.*?\n\.end method\n", "\n", t, count=1, flags=re.S)
        t = t.replace(RUN_HEAD, "", 1)
        t = t.replace(START_HEAD, "", 1)
        SMALI.write_text(t, encoding="utf-8")
        print("[+] reverted; markers left:", t.count("FAKE_SRV_INCLASS"))
        return

    if MARK in t:
        print("[=] already patched")
        return

    # 1) serveLoop method, appended at the end of the class
    t = t.rstrip("\n") + "\n" + SERVE_LOOP

    # 2) run() dispatch
    anchor_run = """.method public run()V
    .locals 10

    .prologue
    .line 65
"""
    assert anchor_run in t, "run anchor"
    t = t.replace(anchor_run, anchor_run + RUN_HEAD, 1)

    # 3) Start() spawns the servir thread
    anchor_start = """.method public Start()V
    .locals 3

    .prologue
    .line 55
"""
    assert anchor_start in t, "start anchor"
    t = t.replace(anchor_start, anchor_start + START_HEAD, 1)

    SMALI.write_text(t, encoding="utf-8")
    chk = SMALI.read_text(encoding="utf-8")
    for s in ("serveLoop", "FakeSrv", "0x1fa3"):
        assert s in chk, s
    print("[+] serveLoop + run() dispatch + Start() spawn installed")


if __name__ == "__main__":
    main()
