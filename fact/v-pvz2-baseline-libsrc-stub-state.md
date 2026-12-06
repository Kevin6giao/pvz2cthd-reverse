---
summary: 当前基线里的 libSrc.so（dec175f/lib/armeabi，sha256 f86f9df7…）共 patch 了 4 个 PLT stub——usleep / connect / nanosleep 恒返回 0，pthread_cond_timedwait 返回 110(ETIMEDOUT)；backup 里那份 connect-usleep-nanosleep-patched（ce249f3f…）connect 返回 -1，跟线上基线差 1 字节，别再当成"现在用的那份"
confidence: observed
detail: 触发条件是「想知道手机上那份 APK 到底打了哪几个 stub、备份里的 so 还对不对」。做法是把 signed 两个 APK 和 apk175/base.apk 里的 lib/armeabi/libSrc.so 抽出来算 sha256，再与 dec175f/lib/armeabi/libSrc.so、backup 两份 so 逐字节 diff，并按 .plt.va+20+i*12 用 .rel.plt 顺序把 stub 映射到导入名。结果是：base.apk = a35d7a90…（原始）；pvz_settimeout 与 pvz_fast 两个签名包里的 so 都是 f86f9df7…，与 dec175f/lib/armeabi/libSrc.so 完全一致（所以从 dec175f 重建的结果与线上基线自洽，改 so 只需要改这一处）。对原始 so 有 4 处 12 字节改动，全在 .plt：0x147914 = idx35 `usleep` → `mov r0,#0; bx lr`；0x147bb4 = idx91 `connect` → `mov r0,#0; bx lr`（**返回 0 不是 -1**）；0x147f68 = idx170 `pthread_cond_timedwait` → `mov r0,#0x6e`（110 = ETIMEDOUT，立即超时返回）；0x1484f0 = idx288 `nanosleep` → `mov r0,#0; bx lr`。backup/libSrc.so.connect-usleep-nanosleep-patched 只有 0x147bb4 处不同：`mvn r0,#0`（r0=-1）vs 基线的 `mov r0,#0`，即旧 conn 版让 connect 判失败，新基线让它判成功——两者都已装机验证过能出菜单，别混用。试过但不行：不要拿 backup README 里"conn 版里用的那份"当现状，那是 12:42 之前的口径；也不要以为基线只 patch 了 3 个 stub（INDEX 旧描述），实际是 4 个。
evidence: $ 7z e signed\pvz_settimeout-aligned-debugSigned.apk lib/armeabi/libSrc.so → sha256 f86f9df784a558a67b0828ead7ed883f8dd7ba1886a521622d5672aa335b609d，与 dec175f/lib/armeabi/libSrc.so 相同、与 backup 的 ce249f3f… 差 1 字节（0x147bb6 a0/e0）；$ python pltmap.py（.rel.plt 顺序 + .plt.va+20+i*12）→ 0x147914=usleep / 0x147bb4=connect / 0x147f68=pthread_cond_timedwait / 0x1484f0=nanosleep
---

<!--
核对时间 2026-12-04 17:40，来源：打包移植前的基线一致性检查。
-->
