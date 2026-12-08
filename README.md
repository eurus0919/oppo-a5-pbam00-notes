# OPPO A5 (2018 CN / PBAM00) 硬件基线与恢复通道实测笔记

中文 | [English](README_EN.md)

> **作者 / Authors**：Rowen & 苏念 (Sunian)  
> **日期 / Date**：2026-12-08  
> **相关笔记**：[OPPO A3 (PADM00 / MT6771) 硬件基线与 USB 启动模式实测笔记](https://github.com/eurus0919/oppo-a3-padm00-notes)  
> **说明**：本文仅记录个人自有设备上的只读基线调查、启动/恢复模式实测结果、启动链架构核验与防变砖工程复盘。已剔除设备唯一序列号、本机路径等隐私信息，**不包含**任何原厂固件/分区二进制文件、专有密钥、漏洞利用代码或安全校验绕过步骤。

---

## 仓库目录

| 路径 | 说明 |
| :--- | :--- |
| [README.md](README.md) | 中文实测笔记、启动链复核与防变砖复盘 |
| [README_EN.md](README_EN.md) | English version of this baseline & brick-prevention report |
| [tools/sahara_info.py](tools/sahara_info.py) | Windows 下纯只读 Qualcomm Sahara v2 硬件标识查询脚本（`pyusb` + `libusb-package`） |
| [data/kernel_config_PBAM00_A35.txt](data/kernel_config_PBAM00_A35.txt) | `PBAM00_11.A.35`（`Linux 4.9.82-perf+`）内核构建配置（`/proc/config.gz` 解压文本） |

---

## 1. 目标设备基线（实测）

| 项目 | 实测结果 |
| :--- | :--- |
| 机型 / 代号 | OPPO A5 (2018 国行版) / `PBAM00` |
| SoC / 架构 | Qualcomm Snapdragon 450 (`msm8953`, `aarch64`) |
| 系统与固件版本 | ColorOS 5.2 (Android 8.1) / `PBAM00_11.A.35_0350_202207011434` |
| 内核版本 | `Linux 4.9.82-perf+ #2 SMP PREEMPT Fri Jul 1 15:23:02 CST 2022 aarch64` |
| 安全补丁级别 (SPL) | `2021-03-05` |
| 启动校验与安全状态 | `ro.boot.verifiedbootstate=green` · `ro.boot.flash.locked=1` · AVB 1.0 · `dm-verity` Enforcing · SELinux `Enforcing` |
| 存储几何（eMMC） | 用户区 `122,142,720` 扇区（约 58.2 GiB，GPT 共 64 项）；`boot1` `8,192` 扇区（4 MiB） |
| 官方全量包归档 | `PBAM00_11.A.35`（`.ozip`，约 2327.23 MB，仅本地留档，不随仓库分发） |

---

## 2. 启动与恢复模式实测

在国行 `PBAM00_11.A.35` 上逐项验证了常见的底层启动与恢复入口：

| 入口方式 | 实测行为 | 是否可用 |
| :--- | :--- | :---: |
| `adb reboot bootloader`（OEM 解锁关/开均测） | USB 断开约 37.6 秒后回到普通 Android（`22d9:2772` → `18d1:4ee9`），`fastboot devices` 为空；reboot reason 被 `aboot` 拦截为普通重启 | ❌ 不可用 |
| 关机状态 `电源键 + 音量上` | 直接重启进入正常 Android 系统，不进入 Fastboot | ❌ 不可用 |
| 关机状态 `音量上 + 音量下` + 插入 USB | 进入 `charging` 充电画面，不进入 9008 / EDL | ❌ 不可用 |
| 插 USB 状态执行 `adb reboot -p` | 关机后被充电器唤醒并自动重启，无法稳定停在关机态 | ⚠️ 需留意 |
| 正常开机状态 `adb reboot edl` | 正常进入 Qualcomm HS-USB QDLoader `05C6:9008`（`QUSB__BULK`） | ✅ 可用 |

---

## 3. Sahara v2 公共芯片标识（只读实测，已脱敏）

通过 `adb reboot edl` 进入 `05C6:9008`（Windows 下使用 Zadig 绑定 `WinUSB` 驱动）后，使用 [tools/sahara_info.py](tools/sahara_info.py) 只读读取 Sahara v2 协议返回信息：

```text
SERIAL_NUM  = <REDACTED>
MSM_HW_ID   = 0x0009a0e100000000
OEM_PK_HASH = 2440693284962ae0dc5f8534d2e131c3252c1c42f8e89019b9f1b4188731ca6f
SBL_SW_VER  = 0x00000001
```

- **补充观察（实测）**：部分公开仓库中对应的 `fhprg_peek` 引导文件虽可通过 Sahara 传输阶段（`status=0x0`），但在 Firehose 阶段因 `Validation is enabled` 触发 `secboot_authenticate() returned 0x2`（`NAK`），未发生任何写入。

---

## 4. 启动链与锁状态架构复核（静态 + 实测）

针对国行 `PBAM00_11.A.35` 启动链的离线结构核验与只读对照观察，结论汇总如下（供后续研究者避坑，不含任何绕过步骤）：

1. **`aboot` 受完整硬件签名链保护（静态校验）**  
   - `aboot` 为标准高通签名 ELF32（MBN），证书链归属 `General OPPO 18301` CA。
   - Attestation 记录中的 SHA256 哈希**逐字节覆盖整段可执行代码负载**（文件偏移 `0x8000` 起 `0xad710` 字节），且硬件烧录非零 `OEM_PK_HASH`；任何改动都会在 SBL1 阶段签名校验失败而被拒载。
2. **静态残留代码 ≠ 正常启动可达（静态 + 实测）**  
   - 离线静态分析虽可在 `aboot` 中看到传统 Little Kernel 遗留的 `read_device_info`、`ANDROID-BOOT!` 及 `oem unlock` 相关字符串，但全文件交叉引用（Xref）复核显示：`read_device_info` 与 Fastboot 解锁 UI 字符串均为**零引用**，未接入正常启动验证路径。
   - 实测亦证实，社区老经验中关于修改 `devinfo` 标志位的做法在国行 A.35 正常启动链下不生效（重启后仍保持 `verifiedbootstate=green`、`flash.locked=1`；测试后已完整还原出厂状态）。
3. **分区表结构概览（只读）**  
   - GPT（64 项）除常规引导与安全分区（`sbl1`、`aboot`、`vbmeta`、`dtbo`、`boot`、`recovery`、`misc`、`devinfo`、`keymaster`、`cmnlib`/`cmnlib64` 等）外，还包含 `opporeserve1/2`、`oppodycnvbk`、`oppostanvbk` 等 OEM 分区；`aboot` 同时集成 `qseecom_*`（TEE 通信）逻辑。

---

## 5. 防变砖与工程避坑复盘

1. **没有免拆机救砖通道**  
   国行 `PBAM00_11.A.35` 同时封禁了 Fastboot 与物理按键进 9008；唯一免拆机进入 9008 的途径依赖正常开机后的 `adb reboot edl`。这意味着**一旦任何分区修改导致无法正常开机（无 ADB），即使手握完整原厂备份也无法免拆机写回**，只能拆机寻找主板测试点（Test Point）短接。
2. **先验退路，再做决定**  
   在确认没有免拆机恢复路径之前，任何改变启动链或系统分区的写入都属于不可逆风险操作，不能因为“有本地备份”就误判为可安全回滚。
3. **软件进 Recovery 的 BCB 标记隐患**  
   `adb reboot recovery` 会在 `misc` 分区写入启动控制块（BCB）标记；正常启动到 recovery 后会清除，但若在清标记前卡死，可能引发反复重启尝试进入 recovery 的循环。
4. **9008 模式下卡死的硬件强制重启方法（已实测）**  
   若 9008 阶段 USB 通信超时挂死，仅拔插数据线或**单独长按电源键均无效**；实测有效的硬复位方法为：**先拔掉 USB 数据线，再同时长按「电源键 + 音量上键」15–20 秒**，直至设备震动或亮 Logo。
5. **Windows 下底层通信脚本的两条通用工程坑**  
   - **控制台编码崩脚本**：Windows 控制台默认 GBK 代码页，Python 脚本打印非 ASCII 字符可能直接抛出 `UnicodeEncodeError` 导致通信中断。建议日志统一写 UTF-8 文件，控制台强制 ASCII（例如 `sys.stdout.reconfigure(encoding='ascii', errors='backslashreplace')`）。
   - **Firehose XML 响应解析**：设备端在返回 `<response>` 之前可能先发送一条或多条 `<log>` 块；客户端必须持续读取直到收到 `<response>`，切勿把 `<log>` 误判为失败而盲目重发指令，否则会导致设备端解析器状态错乱。
6. **结项状态与两条核心心得**  
   设备已保持出厂原状（`verifiedbootstate=green`、`flash.locked=1`，正常开机），本次调研到此结项。对于国行老机日常自动化与轻度折腾，优先采用零变砖风险的非 root 方案（`Termux + OpenSSH + ADB / Shizuku`）。

   > - **静态分析只能证明代码“会做什么”，不能证明它“会被执行”**——可执行性与可达性是两件事。  
   > - **能读写存储 ≠ 能启动系统**——中间隔着硬件签名链、AVB 与熔丝。

---

## 6. License

- 文档笔记以 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 共享；
- [tools/sahara_info.py](tools/sahara_info.py) 以 MIT License 共享。
