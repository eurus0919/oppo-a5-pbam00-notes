# OPPO A5 (2018 CN / PBAM00) Hardware Baseline & Recovery-Path Notes

[中文](README.md) | English

> **Authors**: Rowen & 苏念 (Sunian)  
> **Date**: 2026-12-08  
> **Scope**: Read-only hardware/firmware baseline measurements, boot/recovery-mode verification, and brick-prevention notes recorded on a personally owned device. Device-unique serials and local paths have been redacted. This repository contains **no** proprietary firmware/partition binaries, exploit code, or security-bypass instructions.

---

## Repository Contents

| Path | Description |
| :--- | :--- |
| [README.md](README.md) | Chinese baseline report & brick-prevention notes |
| [README_EN.md](README_EN.md) | English baseline report & brick-prevention notes |
| [tools/sahara_info.py](tools/sahara_info.py) | Read-only Qualcomm Sahara v2 hardware ID reader for Windows (`pyusb` + `libusb-package`) |
| [data/kernel_config_PBAM00_A35.txt](data/kernel_config_PBAM00_A35.txt) | Extracted `/proc/config.gz` kernel build configuration for `PBAM00_11.A.35` (`Linux 4.9.82-perf+`) |

---

## 1. Verified Device Baseline

| Item | Verified Value |
| :--- | :--- |
| Model / Code | OPPO A5 (2018 CN) / `PBAM00` |
| SoC / Arch | Qualcomm Snapdragon 450 (`msm8953`, `aarch64`) |
| OS / Firmware | ColorOS 5.2 (Android 8.1) / `PBAM00_11.A.35_0350_202207011434` |
| Kernel | `Linux 4.9.82-perf+ #2 SMP PREEMPT Fri Jul 1 15:23:02 CST 2022 aarch64` |
| Security Patch Level (SPL) | `2021-03-05` |
| Verified Boot & Security | `ro.boot.flash.locked=1` · AVB 1.0 · `dm-verity` Enforcing · SELinux `Enforcing` |
| Official Full Package | `PBAM00_11.A.35` (`.ozip`, ~2327.23 MB; archived locally only, not distributed here) |

---

## 2. Verified Boot & Recovery Entry Paths

Tested on unmodified stock `PBAM00_11.A.35`:

| Entry Method | Observed Result | Available? |
| :--- | :--- | :---: |
| `adb reboot bootloader` (OEM Unlocking both OFF and ON) | Reboots straight back into normal Android; never enters Fastboot | ❌ No |
| Powered-off `Power + Volume Up` | Reboots straight back into normal Android; never enters Fastboot | ❌ No |
| Powered-off `Volume Up + Volume Down` + USB cable | Enters `charging` screen; never enters 9008 / EDL | ❌ No |
| Running Android `adb reboot edl` | Enters Qualcomm HS-USB QDLoader `05C6:9008` (`QUSB__BULK`) | ✅ Yes |

---

## 3. Sahara v2 Public Chip Identifiers (Read-Only, Redacted)

Captured in `05C6:9008` mode on Windows (Zadig `WinUSB` driver) using [tools/sahara_info.py](tools/sahara_info.py):

```text
SERIAL_NUM  = <REDACTED>
MSM_HW_ID   = 0x0009a0e100000000
OEM_PK_HASH = 2440693284962ae0dc5f8534d2e131c3252c1c42f8e89019b9f1b4188731ca6f
SBL_SW_VER  = 0x00000001
```

- **Observation**: Some publicly archived `fhprg_peek` loaders pass Sahara upload (`status=0x0`) on this device but are rejected during Firehose VIP verification (`Validation is enabled`, `secboot_authenticate() returned 0x2` -> `NAK`), performing zero writes.

---

## 4. Brick-Prevention Takeaways

1. **No Non-Disassembly Unbrick Path**  
   On CN `PBAM00_11.A.35`, both Fastboot and physical key-combo EDL are unavailable; the only verified non-disassembly way into 9008 is `adb reboot edl` from a booting Android OS. Consequently, **any partition modification that prevents Android from booting leaves no way to re-enter 9008 and restore backups without hardware disassembly / Test Point shorting**.
2. **Verify Recovery Before Any Write**  
   Having local backups does not make a write reversible if the device cannot enter a recovery transport without a working OS. Always test powered-off recovery entry first.
3. **BCB (`misc`) Flag Caveat with `adb reboot recovery`**  
   `adb reboot recovery` writes a Bootloader Control Block (BCB) flag into `misc`. Normally it is cleared once recovery boots, but stalling before that point can trap the device in a recovery boot loop.
4. **Recovering from a Stalled 9008 USB Session**  
   If the 9008 Sahara USB OUT endpoint stops responding (timeout), unplugging/replugging USB alone often will not reset the battery-powered USB controller. Unplug USB and hold `Power` (or `Power + Volume Up`) for 10–15 seconds for a clean hardware reset.
5. **Stopping Point**  
   After archiving the stock firmware and completing read-only partition backups, we intentionally stopped at a **"verified, no irreversible writes"** state. For spare-phone automation without brick risk, non-root tooling (`Termux + OpenSSH + ADB / Shizuku`) is preferred.

---

## 5. License

- Documentation is shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [tools/sahara_info.py](tools/sahara_info.py) is licensed under the MIT License.
