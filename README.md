# OPPO A5 (2018 CN / PBAM00) 硬件基线与恢复通道实测笔记

中文 | [English](README_EN.md)

> **作者 / Authors**：Rowen & 苏念 (Sunian)  
> **日期 / Date**：2026-12-08  
> **说明**：本文仅记录个人自有设备上的只读基线调查、启动/恢复模式实测结果与防变砖工程复盘。已剔除设备唯一序列号、本机路径等隐私信息，**不包含**任何原厂固件/分区二进制文件、漏洞利用代码或安全校验绕过步骤。

---

## 仓库目录

| 路径 | 说明 |
| :--- | :--- |
| [README.md](README.md) | 中文实测笔记与防变砖复盘 |
| [README_EN.md](README_EN.md) | English version of this baseline & recovery-path report |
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
| 启动校验与安全状态 | `ro.boot.flash.locked=1` · AVB 1.0 · `dm-verity` Enforcing · SELinux `Enforcing` |
| 官方全量包归档 | `PBAM00_11.A.35`（`.ozip`，约 2327.23 MB，仅本地留档，不随仓库分发） |

---

## 2. 启动与恢复模式实测

在未修改任何系统分区的前提下，对国行 `PBAM00_11.A.35` 逐项验证了常见的底层恢复入口：

| 入口方式 | 实测行为 | 是否可用 |
| :--- | :--- | :---: |
| `adb reboot bootloader`（OEM 解锁关/开均测） | 直接重启进入正常 Android 系统，不进入 Fastboot | ❌ 不可用 |
| 关机状态 `电源键 + 音量上` | 直接重启进入正常 Android 系统，不进入 Fastboot | ❌ 不可用 |
| 关机状态 `音量上 + 音量下` + 插入 USB | 进入 `charging` 充电画面，不进入 9008 / EDL | ❌ 不可用 |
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

## 4. 防变砖工程复盘

1. **没有免拆机救砖通道**  
   实测表明，国行 `PBAM00_11.A.35` 同时封禁了 Fastboot 与物理按键进 9008；唯一免拆机进入 9008 的途径依赖正常开机后的 `adb reboot edl`。这意味着**一旦任何分区修改导致无法正常开机（无 ADB），即使手握完整原厂备份也无法免拆机写回**，只能拆机寻找主板 Test Point 短接。
2. **先验退路，再做决定**  
   在确认没有免拆机恢复路径之前，任何改变启动链或系统分区的写入都属于不可逆风险操作，不能因为“有备份”就误判为可回滚。
3. **软件进 Recovery 的 BCB 标记隐患**  
   `adb reboot recovery` 会在 `misc` 分区写入启动控制块（BCB）标记；正常启动到 recovery 后会清除，但若在清标记前卡死，可能引发反复重启尝试进入 recovery 的循环。
4. **9008 模式下 USB 挂死的复位方法**  
   若 9008 阶段 USB OUT 端点超时无响应，仅拔插数据线通常无法复位仍由电池供电的 USB 控制器；需拔线后长按电源键（必要时配合 `电源键 + 音量上`）10–15 秒执行硬件强制复位。
5. **本次实验停机点**  
   在完成官方全量包归档与关键分区只读备份后，主动停在**「已验证、未下注」**状态，保持设备完好无损。对于备用机日常自动化与轻度折腾，优先采用零变砖风险的非 root 路线（`Termux + OpenSSH + ADB / Shizuku`）。

---

## 5. License

- 文档笔记以 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 共享；
- [tools/sahara_info.py](tools/sahara_info.py) 以 MIT License 共享。
