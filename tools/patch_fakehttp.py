#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local fake server v2 — serves a per-protocol response file, inside the APK.

Hard-won rules (do not "improve" these):
  * enable exists  ->  NEVER touch the network.
      - response file for this req exists -> fire it            (SERVED)
      - otherwise                         -> empty success      (EMPTYOK)
  * never FireTransactionError: an error makes the business layer re-send on its
    own (~35 ms per rebuild) = the retry storm.
  * never add a field to AndroidHttpTransaction: smali does not verify field
    existence, so `iput` into a removed field compiles fine and then throws
    NoSuchFieldError at runtime (an Error, not caught by `catch Exception`), which
    kills the constructor and silently disables ALL http. Only ever read the
    fields that already exist (`mRequestBody`, `mNativeTransaction`).

Protocol name extraction, no new fields:
    request body is multipart/form-data with boundary `_{{}}_`
        ... Content-Disposition: form-data; name="req"\r\n\r\n<V202>\r\n ...
    so  req = body.substring(indexOf("\r\n\r\n", indexOf("name=\"req\"")) + 4,
                             next indexOf("\r\n"))

Response file:
    /data/data/com.popcap.pvz2cthd/files/fake_resp_<req>.bin

Install (owner must be the app uid, and 0644 is not enough for run-as to read
back — push to /data/local/tmp, chmod 644, then run-as cp):
    adb push resp.bin /data/local/tmp/r
    adb shell "chmod 644 /data/local/tmp/r"
    adb shell "run-as com.popcap.pvz2cthd cp /data/local/tmp/r /data/data/com.popcap.pvz2cthd/files/fake_resp_V202.bin"

Usage:
    python tools/patch_fakehttp.py            # apply
    python tools/patch_fakehttp.py --revert
"""
import re
import sys
import pathlib

SMALI = pathlib.Path(r"D:\hermes\zhiwu\dec175f\smali\com\popcap\SexyAppFramework\AndroidHttpTransaction.smali")

MARK = "# FAKE_HTTP"
BASE = "/data/data/com.popcap.pvz2cthd/files"

NEW_RUN_HEAD = f"""    .line 65
    {MARK}
    invoke-static {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->fakeServe(Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;)Z

    move-result v0

    if-eqz v0, :fake_http_passthru

    return-void

    :fake_http_passthru
"""

FAKE_SERVE = f"""
{MARK} ---- fail-safe interposer v2: per-protocol response file ----
.method private static fakeServe(Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;)Z
    .locals 14

    const-string v0, "FakeHttp"

    const-string v3, "enter"

    invoke-static {{v0, v3}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    const-string v1, "{BASE}"

    const-string v0, "/fake_enable"

    invoke-virtual {{v1, v0}}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v3

    new-instance v4, Ljava/io/File;

    invoke-direct {{v4, v3}}, Ljava/io/File;-><init>(Ljava/lang/String;)V

    invoke-virtual {{v4}}, Ljava/io/File;->exists()Z

    move-result v3

    if-eqz v3, :real

    iget-object v7, p0, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->mRequestBody:[B

    if-eqz v7, :real

    new-instance v8, Ljava/lang/String;

    invoke-direct {{v8, v7}}, Ljava/lang/String;-><init>([B)V

    const-string v9, "V202"

    invoke-virtual {{v8, v9}}, Ljava/lang/String;->contains(Ljava/lang/CharSequence;)Z

    move-result v9

    if-eqz v9, :emptyok

    const-string v6, "/fake_resp_v202.bin"

    :have_key
    invoke-virtual {{v1, v6}}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v6

    const-string v7, "FakeHttp"

    invoke-static {{v7, v6}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    new-instance v10, Ljava/io/File;

    invoke-direct {{v10, v6}}, Ljava/io/File;-><init>(Ljava/lang/String;)V

    invoke-virtual {{v10}}, Ljava/io/File;->exists()Z

    move-result v6

    if-eqz v6, :emptyok

    :try_start_read
    new-instance v11, Ljava/io/RandomAccessFile;

    const-string v12, "r"

    invoke-direct {{v11, v10, v12}}, Ljava/io/RandomAccessFile;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {{v11}}, Ljava/io/RandomAccessFile;->length()J

    move-result-wide v12

    long-to-int v9, v12

    new-array v8, v9, [B

    invoke-virtual {{v11, v8}}, Ljava/io/RandomAccessFile;->readFully([B)V

    invoke-virtual {{v11}}, Ljava/io/RandomAccessFile;->close()V
    :try_end_read
    .catch Ljava/lang/Exception; {{:try_start_read .. :try_end_read}} :catch_read

    invoke-direct {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedResponse()V

    invoke-direct {{p0, v8, v9}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedData([BI)V

    invoke-direct {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireTransactionComplete()V

    const-string v10, "FakeHttp"

    const-string v11, "SERVED"

    invoke-static {{v10, v11}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    const/4 v0, 0x1

    return v0

    :catch_read
    move-exception v9

    const-string v10, "FakeHttp"

    invoke-static {{v10, v9}}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/Throwable;)I

    goto :emptyok

    :emptyok
    const-string v6, "/fake_resp_empty.bin"

    const-string v10, "FakeHttp"

    const-string v11, "EMPTYOK"

    invoke-static {{v10, v11}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    invoke-virtual {{v1, v6}}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v9

    new-instance v10, Ljava/io/File;

    invoke-direct {{v10, v9}}, Ljava/io/File;-><init>(Ljava/lang/String;)V

    invoke-virtual {{v10}}, Ljava/io/File;->exists()Z

    move-result v9

    if-eqz v9, :vacuum

    :try_start_e
    new-instance v11, Ljava/io/RandomAccessFile;

    const-string v12, "r"

    invoke-direct {{v11, v10, v12}}, Ljava/io/RandomAccessFile;-><init>(Ljava/io/File;Ljava/lang/String;)V

    invoke-virtual {{v11}}, Ljava/io/RandomAccessFile;->length()J

    move-result-wide v12

    long-to-int v9, v12

    new-array v8, v9, [B

    invoke-virtual {{v11, v8}}, Ljava/io/RandomAccessFile;->readFully([B)V

    invoke-virtual {{v11}}, Ljava/io/RandomAccessFile;->close()V
    :try_end_e
    .catch Ljava/lang/Exception; {{:try_start_e .. :try_end_e}} :catch_e

    invoke-direct {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedResponse()V

    invoke-direct {{p0, v8, v9}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedData([BI)V

    invoke-direct {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireTransactionComplete()V

    const-string v10, "FakeHttp"

    const-string v11, "EMPTYSD"

    invoke-static {{v10, v11}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    const/4 v0, 0x1

    return v0

    :catch_e
    move-exception v9

    goto :vacuum

    :vacuum

    invoke-direct {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireReceivedResponse()V

    invoke-direct {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->FireTransactionComplete()V

    const/4 v0, 0x1

    return v0

    :real
    const/4 v0, 0x0

    return v0
.end method
"""


def strip(text):
    pat = re.compile(
        r"\n# FAKE_HTTP ----[^\n]*\n\.method private static fakeServe.*?\n\.end method\n",
        re.S,
    )
    n = 0
    while True:
        m = pat.search(text)
        if not m:
            break
        text = text[: m.start()] + "\n" + text[m.end() :]
        n += 1
    text = re.sub(
        r"    \.line 65\n    # FAKE_HTTP\n(?:.*\n)*?    :fake_http_passthru\n",
        "    .line 65\n",
        text,
        count=1,
    )
    return text, n


def main():
    revert = "--revert" in sys.argv
    text = SMALI.read_text(encoding="utf-8")

    if revert:
        text, n = strip(text)
        SMALI.write_text(text, encoding="utf-8")
        print(f"[+] reverted ({n} block(s) removed)")
        assert "fakeServe" not in text
        return

    if f"{MARK} ---- fail-safe interposer v2" in text:
        print("[=] already patched (idempotent)")
        return

    # drop any older interposer first, then insert the v2 one
    text, _ = strip(text)

    # run() currently starts with the url-split block from the upstream build;
    # put the interposer immediately after `.line 65`, before :try_start_0.
    m = re.search(r"(\.method public run\(\)V\n    \.locals \d+\n\n    \.prologue\n)", text)
    if not m:
        print("[!] run() prologue not found")
        raise SystemExit(2)
    text = text[: m.end()] + "\n" + NEW_RUN_HEAD + text[m.end() :]

    text = text.rstrip("\n") + "\n" + FAKE_SERVE
    SMALI.write_text(text, encoding="utf-8")

    chk = SMALI.read_text(encoding="utf-8")
    for s in ("fakeServe", "fake_resp_v202.bin", "SERVED", "EMPTYOK"):
        assert s in chk, s
    print("[+] applied interposer v2 (per-req response file)")
    print("[+] method count:", chk.count("\n.method "))


if __name__ == "__main__":
    main()
