#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Patch AndroidHttpProxy.GetNetworkStatus() -> const NET_NOT_REACHABLE (0).

Why: libSrc.so calls this Java method over JNI
    strings 0x1751b20 "com/popcap/SexyAppFramework/AndroidHttpProxy"
            0x1751ac8 "GetNetworkStatus"  + "AndroidHttpDriver"
so this method IS the online/offline state machine input for the native side
(mHttpDriver->GetNetworkStatus(), cf. PvZ2C_Decomp Connectivity::IsConnected).
Returning 0 == NET_NOT_REACHABLE makes native take the offline branch:
  * startup cloud request is not sent at all  -> no 35ms retry storm
  * shop uses the local fallback product list -> shop opens without airplane mode
while the Java short-circuit (FAKE_SUCCESS in AndroidHttpTransaction) stays as is.

Usage:
    python tools/patch_netnotreach.py            # apply
    python tools/patch_netnotreach.py --revert   # restore original body
"""
import re
import sys
import pathlib

# 仓库根下的解包树，不写死绝对路径
ROOT = pathlib.Path(__file__).resolve().parent.parent
SMALI = ROOT / "dec175f" / "smali" / "com" / "popcap" / "SexyAppFramework" / "AndroidHttpProxy.smali"

MARK = "# PATCH_NETNOT_REACHABLE"

NEW_BODY = f"""    .locals 1

    .prologue
    {MARK}
    const/4 v0, 0x0

    return v0

"""

# the original body, verbatim from the untouched apktool tree (lines 68..168)
ORIG_BODY = """    .locals 8

    .prologue
    const/4 v7, 0x6

    const/4 v4, 0x0

    const/4 v5, 0x1

    .line 64
    invoke-static {v5}, Landroid/net/ConnectivityManager;->isNetworkTypeValid(I)Z

    move-result v3

    .line 65
    .local v3, "bHasWifi":Z
    invoke-static {v4}, Landroid/net/ConnectivityManager;->isNetworkTypeValid(I)Z

    move-result v1

    .line 66
    .local v1, "bHasMobile":Z
    invoke-static {v7}, Landroid/net/ConnectivityManager;->isNetworkTypeValid(I)Z

    move-result v2

    .line 68
    .local v2, "bHasWiMax":Z
    if-nez v3, :cond_1

    if-nez v1, :cond_1

    if-nez v2, :cond_1

    .line 92
    :cond_0
    :goto_0
    return v4

    .line 73
    :cond_1
    iget-object v6, p0, Lcom/popcap/SexyAppFramework/AndroidHttpProxy;->mConnectivityManager:Landroid/net/ConnectivityManager;

    invoke-virtual {v6}, Landroid/net/ConnectivityManager;->getActiveNetworkInfo()Landroid/net/NetworkInfo;

    move-result-object v0

    .line 75
    .local v0, "activeInfo":Landroid/net/NetworkInfo;
    if-eqz v0, :cond_0

    .line 77
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->isConnected()Z

    move-result v4

    if-eqz v4, :cond_4

    .line 79
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getType()I

    move-result v4

    if-nez v4, :cond_2

    move v4, v5

    .line 80
    goto :goto_0

    .line 82
    :cond_2
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getType()I

    move-result v4

    if-ne v4, v7, :cond_3

    move v4, v5

    .line 83
    goto :goto_0

    .line 85
    :cond_3
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getType()I

    move-result v4

    if-ne v4, v5, :cond_4

    .line 86
    const/4 v4, 0x2

    goto :goto_0

    .line 89
    :cond_4
    const/4 v4, 0x3

    goto :goto_0
"""


def split_method(text, sig):
    """return (start_idx, body_start, body_end, end_idx) for a .method block"""
    m = re.search(r"^\.method public " + re.escape(sig) + r"\n", text, re.M)
    if not m:
        raise SystemExit(f"[!] method not found: {sig}")
    start = m.start()
    end_m = re.search(r"^\.end method\n", text[m.end():], re.M)
    if not end_m:
        raise SystemExit(f"[!] .end method not found for {sig}")
    body_start = m.end()
    body_end = m.end() + end_m.start()
    end = m.end() + end_m.end()
    return start, body_start, body_end, end


def main():
    revert = "--revert" in sys.argv
    if not SMALI.exists():
        raise SystemExit(f"[!] missing {SMALI}")
    text = SMALI.read_text(encoding="utf-8")
    start, body_start, body_end, end = split_method(text, "GetNetworkStatus()I")
    body = text[body_start:body_end]

    if revert:
        if MARK not in body:
            print("[=] already original")
            return
        new = text[:body_start] + ORIG_BODY + text[body_end:]
        SMALI.write_text(new, encoding="utf-8")
        print("[+] reverted GetNetworkStatus() to ConnectivityManager logic")
        return

    if MARK in body:
        print("[=] already patched (idempotent)")
        return
    if body.strip() != ORIG_BODY.strip():
        print("[!] current body differs from the pristine original; refusing to overwrite")
        print("---- current body ----")
        print(body)
        raise SystemExit(2)

    new = text[:body_start] + NEW_BODY + text[body_end:]
    SMALI.write_text(new, encoding="utf-8")
    print("[+] GetNetworkStatus() -> NET_NOT_REACHABLE (0)")
    # sanity
    chk = SMALI.read_text(encoding="utf-8")
    assert chk.count(MARK) == 1, "marker count wrong"
    _, bs, be, _ = split_method(chk, "GetNetworkStatus()I")
    print("[+] body now:", chk[bs:be].strip())
    print("[+] other proxy methods intact:",
          all(s in chk for s in ("LogNetworkInfo()V", "Startup()Z", "Shutdown()V")))


if __name__ == "__main__":
    main()
