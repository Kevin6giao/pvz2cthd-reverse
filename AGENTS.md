# zhiwu 项目约定

反向/改包项目：植物大战僵尸2 失落之城高清版（`com.popcap.pvz2cthd` 1.7.5）。

## 开工第一件事

1. 读 [`fact/INDEX.md`](fact/INDEX.md) —— 本项目已确认的结论（`v-` 可行 / `x-` 封路 / `q-` 存疑），**先看"已失效 / 别再试"那一节**，别重走死路。
2. 读 [`backup/README.md`](backup/README.md) —— 当前能玩的 APK 在哪、怎么一条命令回滚。
3. 要上 GitHub 找方案时，先读 [`.github/searches/INDEX.md`](.github/searches/INDEX.md) —— 外部检索过的结论（四字段，`v-/q-/x-` 前缀），别重复搜已经判 0 的说法。

## 目录

| 目录 | 放什么 |
|---|---|
| `fact/` | 仍然成立的结论，四字段（[`_TEMPLATE.md`](fact/_TEMPLATE.md)），带 `v-/x-/q-` 前缀 |
| `.github/searches/` | `github-search` 每次检索的落盘（四字段，与 `fact/` 同格式）；外部事实在这里，本项目做法仍在 `fact/` |
| `backup/` | 已验证可用的 APK、原始 `libSrc.so`、打补丁与替换脚本 |
| `tools/` | 一次性/可复用脚本（apktool 封装、PLT patch、MaaFw driver…） |
| `tools/hook/` | native hook 的 C 源码与编译产物（zig 交叉编译 ARM32） |
| `dec175f/` | apktool 解包树（当前工作副本，改这里再 `apktool b`） |
| `apk175/` | 原始未改 APK（只读基线） |
| `shots/`、`work/` | 截图、日志、临时解包产物，一次性材料 |

## 记录规矩

踩坑后**不要直接 `am add`**：写 `fact/<x|q|v>-<英文slug>.md`（四字段，`detail` 必须带"试过但不行"），四条以上同类才合并。

只对本项目成立 → `fact/`；换一个项目还成立（PowerShell、adb 通用用法、DSH 布局）→ 写成 `fact/pending-*.md` 等用户审后入全局库。

## 本机工具链（详见 `fact/pending-zhiwu-android-toolchain.md`）

```powershell
$adb  = "<ADB>"                    # 37.0.3，不在 PATH；别用 scrcpy 自带那份（版本互踢）
$java = "<JDK>\bin\java.exe"                            # 无 apksigner，签名走 uber-apk-signer
$py   = "<PYTHON>"             # capstone / lief / numpy / frida 17.30.2 全在
$serial = "SERIAL_PLACEHOLDER"
```

改一行 smali 的完整验证一轮约 **20 秒**（`apktool b` 10 s + 签名 3 s + 安装 6 s，APK 155 MB；
前提是 `dec175f/lib/armeabi/` 里没有 `libSrc.id0/id1/id2/nam/til`、`libSrc.so.bak` 这些 IDA
垃圾——它们曾把 APK 撑到 217 MB、`apktool b` 拖到 3~4 min）。只换 zip 条目 + 重签更快（约 25 s）。
另：装机后可 `adb forward tcp:27042 tcp:27042` 直连 frida gadget 做运行时观测，见
[`fact/v-pvz2-frida-gadget-works.md`](fact/v-pvz2-frida-gadget-works.md)。

<!-- FACT:BEGIN -->
## 项目记忆 `fact/`（本仓库的事实库）

- **作用域**：只对**本仓库**成立的结论写 `fact/`；换一个项目还成立的经验写全局库（`~/.agents/memory`，见 `AGENT-MEMORY` 块）。犹豫就写本地。
- **格式**：四字段 `summary` / `confidence`（`observed`|`inferred`）/ `detail` / `evidence`，没有正文段落。模板：`fact/_TEMPLATE.md`。
- **命名**：一条一个文件，`<x|q|v>-<英文短横线主题>.md`。前缀是判断，不写进文件：`x-` 封路 / `q-` 存疑 / `v-` 可行；`pending-` 是待审状态，不是判断。
- **`detail`** 一律按「触发条件 → 根因 → 正确做法 → 试过但不行」串成一段。失败路径不写，下一次会原路重走。
- **`evidence`** 要能让别人复核：`$ 命令 → 关键输出`，多条用 `；` 分隔。
- **开工前**先读 `fact/README.md` 和现有条目；**收尾时**若踩了坑、被纠正、定了跨会话的规矩，写一条 `pending-<slug>.md`，把绝对路径报给用户后停手，不要直接 `am add`。
- 结论变了**不要删旧结论**，把推翻过程写进 `detail` 的"试过但不行"，让痕迹留在原地。
<!-- FACT:END -->
