# 原始查询台账

非四字段文件。这里只存**每次搜索跑过的查询串与结果数**，供复核「是不是真搜过、有没有漏掉说法」。
结论本身在 `q-/v-/x-*.md`，不要在这里写结论。

## 2026-12-08 · PvZ2 native 网络绕过

判定：找到。外部材料全部来自 3.3.0 / 3.5.7 中国版，1.7.5 专用材料为零。

### repositories

| 查询串 | 结果数 |
|---|---|
| `pvz in:name,description` | 6.2k |
| `pvz2 in:name` | 330 |
| `pvz2 server` | 3 |
| `plants-vs-zombies-2` | 187 |
| `pvz2 in:readme network` | 28 |
| `pvz2 hook` | 7 |
| `SexyAppFramework` | 18 |
| `PvZ2C` | 24 |
| `pvz2 frida` | 1（本项目自身） |
| `植物大战僵尸 网络` | 4 |
| `植物大战僵尸 服务器` | 3 |
| `Plants vs Zombies server private` | 3 |
| `pvz2 network` | 0 |
| `pvz2 protocol` | 0 |
| `pvz2 talkweb` | 0 |
| `pvz2 socket` | 0 |
| `pvz2 lawnsrv` | 0 |
| `pvz2 cheat` | 0 |

### issues

| 查询串 | 结果数 |
|---|---|
| `pvz2 is:issue` | 222 |
| `pvz2 network is:issue` | 14 |
| `pvz2 server is:issue` | 23 |
| `pvz2 cloud save is:issue` | 8 |
| `pvz2 hook is:issue` | 10 |

### code（必须带 repo）

| 查询串 | 结果数 |
|---|---|
| `repo:evilhack28/PvZ2C_Decomp S2C_ICloud` | 35 files |
| `repo:evilhack28/PvZ2C_Decomp NetworkServiceManager` | 23 files |
| `repo:evilhack28/PvZ2C_Decomp GetNetworkStatus` | 7 files |
| `repo:evilhack28/PvZ2C_Decomp AndroidHttp` | 4 files |
| `repo:evilhack28/PvZ2C_Decomp WriteToBuffer` | 5 files |
| `repo:evilhack28/PvZ2C_Decomp PCPEncrypt` | 4 files |
| `repo:evilhack28/PvZ2C_Decomp path:src/SexyAppFramework StructuredData` | 13 files |
| `repo:evilhack28/PvZ2C_Decomp path:src/SexyAppFramework/StructuredData` | 6 files |
| `repo:evilhack28/PvZ2C_Decomp ID_LOCAL_MSG_ID` | 1 file |
| `repo:evilhack28/PvZ2C_Decomp NetworkUdp` | 0 files |
| `repo:map220v/PvZ2CH_Headers Network` | 100 files |
| `repo:map220v/PvZ2CH_Headers ICloud` | 33 files |
| `repo:map220v/PvZ2CH_Headers S2C_ICloud` | 12 files |
| `repo:map220v/PvZ2CH_Headers path:StructuredData` | 2 files |
| `repo:jaykrow/pvz2-experimental Network` | 0 files |

### 读过原文的路径

| 仓库 | 路径 |
|---|---|
| `evilhack28/PvZ2C_Decomp` | `src/SexyAppFramework/StructuredData/StructuredData.cpp`（21446 B） |
| `evilhack28/PvZ2C_Decomp` | `src/PvZ2/Network/HttpRequest.cpp`（2174 B） |
| `evilhack28/PvZ2C_Decomp` | `src/PvZ2/Network/S2C/ICloud/S2C_ICloud_SignReward.cpp`、`S2C_ICloud_LoginResult.cpp` |
| `evilhack28/PvZ2C_Decomp` | `src/SexyAppFramework/StructuredData/Value.cpp`（空壳 288 B） |
| `map220v/PvZ2CH_Headers` | `header/SexyAppFramework/StructuredData.h`（16647 B） |
| 多仓库 | 文件树 / README：`PVZ2ExampleMod`、`SoggyLib`、`libSCT`、`pvz2-lib-valerie`、`pvz2-experimental`、`Lawnstrings-Server`、`pvz2c_recrafted` |
