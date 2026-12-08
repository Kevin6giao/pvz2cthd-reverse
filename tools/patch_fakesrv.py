#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wire the in-APK loopback HTTP server (FakeSrv) into the build.

Two edits, both idempotent:

1. AndroidHttpTransaction.<init> — rewrite every "http://" to
   "http://127.0.0.1:8099/" right before the URL is parsed, so the original host
   becomes the first path segment and one replace covers every endpoint.
       http://cloud.pvz2android.popcap.com.cn/index.php
    -> http://127.0.0.1:8099/cloud.pvz2android.popcap.com.cn/index.php

2. TwApplication.onCreate — call FakeSrv.startServer() once, right after the
   frida-gadget loadLibrary block (same try/catch style).

Why a real socket instead of firing the callbacks directly: the Java-layer shortcut
made the native side conclude the network was unavailable and stop creating
transactions entirely — see fact/x-pvz2-java-interpose-blocks-transactions.md.

Usage:
    python tools/patch_fakesrv.py            # apply
    python tools/patch_fakesrv.py --revert
"""
import pathlib
import re
import sys

TXN = pathlib.Path(r"D:\hermes\zhiwu\dec175f\smali\com\popcap\SexyAppFramework\AndroidHttpTransaction.smali")
APP = pathlib.Path(r"D:\hermes\zhiwu\dec175f\smali\com\talkweb\securitypay\TwApplication.smali")

MARK = "# FAKE_SRV"

# GetResponseHeader / GetResponseLength still carry the old "fake success" short-circuit,
# which makes the native side think every response has zero bytes. Clear both so the real
# HttpURLConnection values are used.
HDR_FAKE = """    # FAKE_SUCCESS
    const/4 v0, 0x0

    return-object v0
"""
LEN_FAKE_METHOD = """.method public GetResponseLength()I
    .locals 1

    .prologue
    .line 178
    # FAKE_SUCCESS
    const/4 v0, 0x0

    return v0
.end method
"""
LEN_REAL_METHOD = """.method public GetResponseLength()I
    .locals 2

    .prologue
    .line 178
    iget-object v0, p0, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->mConnection:Ljava/net/HttpURLConnection;

    invoke-virtual {v0}, Ljava/net/HttpURLConnection;->getContentLength()I

    move-result v0

    return v0
.end method
"""

CTOR_ANCHOR = """    .line 25
    new-instance v1, Ljava/net/URL;
"""
CTOR_NEW = f"""    {MARK} start the loopback server lazily (port busy -> no-op)
    :try_start_fs
    invoke-static {{}}, Lcom/popcap/SexyAppFramework/FakeSrv;->startServer()V
    :try_end_fs
    .catch Ljava/lang/Throwable; {{:try_start_fs .. :try_end_fs}} :catch_fs

    goto :fs_ok

    :catch_fs
    move-exception v6

    :fs_ok
    {MARK} route every request to the in-APK loopback server
    const-string v6, "http://"

    const-string v7, "http://127.0.0.1:8099/"

    invoke-virtual {{p4, v6, v7}}, Ljava/lang/String;->replace(Ljava/lang/CharSequence;Ljava/lang/CharSequence;)Ljava/lang/String;

    move-result-object p4

    .line 25
    new-instance v1, Ljava/net/URL;
"""

APP_ANCHOR = """    # FRIDA_GADGET
"""
APP_NEW = f"""    {MARK} start the loopback server
    :try_start_fakesrv
    invoke-static {{}}, Lcom/popcap/SexyAppFramework/FakeSrv;->startServer()V
    :try_end_fakesrv
    .catch Ljava/lang/Throwable; {{:try_start_fakesrv .. :try_end_fakesrv}} :catch_fakesrv

    goto :fakesrv_ok

    :catch_fakesrv
    move-exception v0

    :fakesrv_ok
    # FRIDA_GADGET
"""


def main():
    revert = "--revert" in sys.argv

    txn = TXN.read_text(encoding="utf-8")
    app = APP.read_text(encoding="utf-8")

    if revert:
        txn = txn.replace(CTOR_NEW, CTOR_ANCHOR, 1)
        app = app.replace(APP_NEW, APP_ANCHOR, 1)
        TXN.write_text(txn, encoding="utf-8")
        APP.write_text(app, encoding="utf-8")
        print("[+] reverted")
        assert MARK not in TXN.read_text(encoding="utf-8")
        assert MARK not in APP.read_text(encoding="utf-8")
        return

    if MARK in txn and MARK in app:
        print("[=] already patched (idempotent)")
        return

    if MARK not in txn:
        assert CTOR_ANCHOR in txn, "ctor anchor not found"
        txn = txn.replace(CTOR_ANCHOR, CTOR_NEW, 1)
        # clear the two response short-circuits so real socket values are used
        txn = txn.replace(HDR_FAKE, "", 1)
        txn = txn.replace(LEN_FAKE_METHOD, LEN_REAL_METHOD, 1)
        TXN.write_text(txn, encoding="utf-8")

    # the Application-level injection made the process exit (EXIT_SELF); keep it disabled
    if APP_NEW in app:
        app = app.replace(APP_NEW, APP_ANCHOR, 1)
        APP.write_text(app, encoding="utf-8")
        print("[+] TwApplication injection removed")

    print("[+] AndroidHttpTransaction.<init>: http:// -> http://127.0.0.1:8099/")
    print("[+] TwApplication.onCreate: FakeSrv.startServer()")
    print("[+] FakeSrv.smali present:", pathlib.Path(
        r"D:\hermes\zhiwu\dec175f\smali\com\popcap\SexyAppFramework\FakeSrv.smali").exists())


if __name__ == "__main__":
    main()
