#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local fake server, entirely inside the APK (no ServerSocket, no adb reverse, no USB).

FAIL-SAFE RULE: fake_enable exists -> NEVER touch the network.
    * response file present -> fire that body              (SERVED)
    * otherwise             -> fire an empty success        (EMPTYOK)
  fake_enable absent        -> original behaviour (real HTTP).

FireTransactionError is never used: an error makes the business layer re-send on its
own (measured ~35 ms per rebuild) = the retry storm the user saw.

This build is the OBSERVATION build:
  * url  is logged from <init>'s own parameter (p4)      -> "FakeHttp-init: <url>"
  * body is logged from SetRequestBody's own parameter    -> "FakeHttp-body: <...>"
  * fakeServe logs the transaction pointer it received    -> "FakeHttp-nativeptr: <n>"
No new smali fields are declared (a previous static-field attempt silently broke the
whole HttpDriver class), so this cannot regress normal startup.

Files (app private dir, no FUSE games):
    /data/data/com.popcap.pvz2cthd/files/fake_enable
    /data/data/com.popcap.pvz2cthd/files/fake_resp_<hex>.bin

Usage:
    python tools/patch_fakehttp.py            # apply
    python tools/patch_fakehttp.py --revert
"""
import re
import sys
import pathlib

# 仓库根下的解包树，不写死绝对路径
ROOT = pathlib.Path(__file__).resolve().parent.parent
SMALI = ROOT / "dec175f" / "smali" / "com" / "popcap" / "SexyAppFramework" / "AndroidHttpTransaction.smali"

MARK = "# FAKE_HTTP"
BASE = "/data/data/com.popcap.pvz2cthd/files"

OLD_RUN_HEAD = """    .line 65
    # 按 URL 分流，两个矛盾的需求才能同时满足：
    #   · 商店请求（pvz-shop-almost.../shiny/1.1/*）→ 立刻报错。商店拿到错误会走
    #     「没有可用商品」分支，界面照常打开；若给它「成功+空数据」，解析不出商品就卡死在加载画面。
    #   · 其它请求（登录、上报）→ 立刻报「成功」。native 收到 error 会立刻重建事务重发
    #     （实测约 35ms 一次），那正是「重复加载」的来源；报成功则事务正常收尾。
    # 两条路都不真正发网络，所以冷启动速度也保住了。
    :try_start_0
"""

NEW_RUN_HEAD = f"""    .line 65
    {MARK}
    invoke-static {{p0}}, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->fakeServe(Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;)Z

    move-result v0

    if-eqz v0, :fake_http_passthru

    return-void

    :fake_http_passthru
    # 按 URL 分流，两个矛盾的需求才能同时满足：
    #   · 商店请求（pvz-shop-almost.../shiny/1.1/*）→ 立刻报错。商店拿到错误会走
    #     「没有可用商品」分支，界面照常打开；若给它「成功+空数据」，解析不出商品就卡死在加载画面。
    #   · 其它请求（登录、上报）→ 立刻报「成功」。native 收到 error 会立刻重建事务重发
    #     （实测约 35ms 一次），那正是「重复加载」的来源；报成功则事务正常收尾。
    # 两条路都不真正发网络，所以冷启动速度也保住了。
    :try_start_0
"""

CTOR_ANCHOR = """    invoke-virtual {v1, v5}, Ljava/net/HttpURLConnection;->setDoInput(Z)V

    .line 31
    return-void
.end method
"""
CTOR_LOG = f"""    invoke-virtual {{v1, v5}}, Ljava/net/HttpURLConnection;->setDoInput(Z)V

    {MARK} url from the ctor parameter, no fields involved
    const-string v1, "FakeHttp-init"

    invoke-static {{v1, p4}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    .line 31
    return-void
.end method
"""

BODY_ANCHOR = """    .line 42
    return-void
.end method
"""
BODY_LOG = f"""    {MARK} body from the method parameter, no fields involved
    const-string v0, "FakeHttp-body"

    new-instance v1, Ljava/lang/String;

    invoke-direct {{v1, p1}}, Ljava/lang/String;-><init>([B)V

    invoke-static {{v0, v1}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    .line 42
    return-void
.end method
"""

FAKE_SERVE = f"""
{MARK} ---- fail-safe interposer ----
.method private static fakeServe(Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;)Z
    .locals 14

    const-string v1, "{BASE}"

    const-string v0, "/fake_enable"

    invoke-virtual {{v1, v0}}, Ljava/lang/String;->concat(Ljava/lang/String;)Ljava/lang/String;

    move-result-object v3

    new-instance v4, Ljava/io/File;

    invoke-direct {{v4, v3}}, Ljava/io/File;-><init>(Ljava/lang/String;)V

    invoke-virtual {{v4}}, Ljava/io/File;->exists()Z

    move-result v3

    if-eqz v3, :real

    iget-wide v2, p0, Lcom/popcap/SexyAppFramework/AndroidHttpTransaction;->mNativeTransaction:J

    invoke-static {{v2, v3}}, Ljava/lang/String;->valueOf(J)Ljava/lang/String;

    move-result-object v4

    const-string v5, "FakeHttp-nativeptr"

    invoke-static {{v5, v4}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

    const-string v10, "FakeHttp"

    const-string v11, "EMPTYOK"

    invoke-static {{v10, v11}}, Landroid/util/Log;->i(Ljava/lang/String;Ljava/lang/String;)I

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
        OLD_RUN_HEAD,
        text,
        count=1,
    )
    text = text.replace(CTOR_LOG, CTOR_ANCHOR)
    text = text.replace(BODY_LOG, BODY_ANCHOR)
    # legacy leftovers from earlier variants
    text = text.replace("\n.field private mUrl:Ljava/lang/String;\n", "\n", 1)
    text = text.replace("\n.field private static sUrl:Ljava/lang/String;\n\n.field private static sBody:[B\n", "\n", 1)
    text = re.sub(
        r"\n(?:[ \t]*\n)*[ \t]*#[ \t]*FAKE_HTTP url capture\n[ \t]*\w+put-object p4,[^\n]*\n",
        "\n",
        text,
        count=1,
    )
    text = re.sub(
        r"\n(?:[ \t]*\n)*[ \t]*#[ \t]*FAKE_HTTP body capture\n[ \t]*\w+put-object p1,[^\n]*\n",
        "\n",
        text,
        count=1,
    )
    # the orphan iput left behind when the field declaration was already dropped
    text = re.sub(r"\n[ \t]*iput-object p4,[^\n]*mUrl[^\n]*\n", "\n", text, count=1)
    return text, n


def main():
    revert = "--revert" in sys.argv
    text = SMALI.read_text(encoding="utf-8")

    if revert:
        text, n = strip(text)
        SMALI.write_text(text, encoding="utf-8")
        print(f"[+] reverted ({n} interposer block(s) removed)")
        assert "fakeServe" not in text and "FakeHttp" not in text
        print("[+] verify: clean")
        return

    if f"{MARK} ---- fail-safe interposer" in text:
        print("[=] already patched (idempotent)")
        return

    if OLD_RUN_HEAD not in text:
        print("[!] run() head unexpected; run --revert first")
        raise SystemExit(2)
    assert CTOR_ANCHOR in text, "ctor anchor missing"
    assert BODY_ANCHOR in text, "body anchor missing"

    text = text.replace(OLD_RUN_HEAD, NEW_RUN_HEAD, 1)
    text = text.replace(CTOR_ANCHOR, CTOR_LOG, 1)
    text = text.replace(BODY_ANCHOR, BODY_LOG, 1)
    text = text.rstrip("\n") + "\n" + FAKE_SERVE
    SMALI.write_text(text, encoding="utf-8")

    chk = SMALI.read_text(encoding="utf-8")
    for s in ("fakeServe", "FakeHttp-init", "FakeHttp-body", "FakeHttp-nativeptr", "EMPTYOK"):
        assert s in chk, s
    print("[+] applied observation build: url/body logged from parameters, EMPTYOK fail-safe")
    print("[+] no new fields declared:", "mUrl" not in chk and "sUrl" not in chk)


if __name__ == "__main__":
    main()
