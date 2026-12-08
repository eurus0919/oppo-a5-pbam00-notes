# OPPO A5 (2018 CN / PBAM00) Hardware Baseline & Recovery-Path Notes

[中文](README.md) | English

> **Authors**: Rowen & 苏念 (Sunian)  
> **Date**: 2026-12-08  
> **Related**: [OPPO A3 (PADM00 / MT6771) Hardware Baseline & USB Boot-Mode Notes](https://github.com/eurus0919/oppo-a3-padm00-notes)  
> **Scope**: Read-only hardware/firmware baseline measurements, boot/recovery-mode verification, boot-chain architecture checks, and brick-prevention notes recorded on a personally owned device. Device-unique serials and local paths have been redacted. This repository contains **no** proprietary firmware/partition binaries, decryption keys, exploit code, or security-bypass instructions.

---

## Repository Contents

| Path | Description |
| :--- | :--- |
| [README.md](README.md) | Chinese baseline report, boot-chain findings & brick-prevention notes |
| [README_EN.md](README_EN.md) | English baseline report, boot-chain findings & brick-prevention notes |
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
| Verified Boot & Security | `ro.boot.verifiedbootstate=green` · `ro.boot.flash.locked=1` · AVB 1.0 · `dm-verity` Enforcing · SELinux `Enforcing` |
| Storage Geometry (eMMC) | User area: `122,142,720` sectors (~58.2 GiB, 64 GPT entries); `boot1`: `8,192` sectors (4 MiB) |
| Official Full Package | `PBAM00_11.A.35` (`.ozip`, ~2327.23 MB; archived locally only, not distributed here) |

---

## 2. Verified Boot & Recovery Entry Paths

Tested on stock CN `PBAM00_11.A.35`:

| Entry Method | Observed Result | Available? |
| :--- | :--- | :---: |
| `adb reboot bootloader` (OEM Unlocking both OFF and ON) | USB drops for ~37.6 s, then returns to normal Android (`22d9:2772` -> `18d1:4ee9`); `fastboot devices` is empty (reboot reason intercepted by `aboot` as normal boot) | ❌ No |
| Powered-off `Power + Volume Up` | Reboots straight back into normal Android; never enters Fastboot | ❌ No |
| Powered-off `Volume Up + Volume Down` + USB cable | Enters `charging` screen; never enters 9008 / EDL | ❌ No |
| `adb reboot -p` while USB is connected | Powers off briefly, then charger detection automatically wakes and reboots the device | ⚠️ Caveat |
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

## 4. Boot Chain & Lock-State Verification (Static + Empirical)

Summary of offline structural inspection and empirical verification on CN `PBAM00_11.A.35` (documented as a reference to prevent wasted effort or bricked devices; no bypass instructions included):

1. **`aboot` Is Fully Covered by Hardware Signature Verification (Static Check)**  
   - `aboot` is a standard Qualcomm signed ELF32 (MBN) signed under the `General OPPO 18301` certificate chain.
   - The SHA-256 digest in the attestation metadata matches the entire executable payload byte-for-byte (`0xad710` bytes starting at file offset `0x8000`), paired with a non-zero fused `OEM_PK_HASH`. Any modification breaks signature verification in SBL1.
2. **Present in Binary != Reachable on Normal Boot (Static + Empirical)**  
   - Although legacy Little Kernel strings/structures (`read_device_info`, `ANDROID-BOOT!`, `oem unlock`) still exist inside `aboot`, full cross-reference (Xref) analysis confirms that `read_device_info` and the Fastboot unlock UI strings have **zero references** in the normal boot path.
   - Empirical testing also confirmed that legacy community assumptions about flipping `devinfo` flags do not affect normal boot on CN A.35 (the device remains `verifiedbootstate=green` and `flash.locked=1`; restored to stock immediately afterward).
3. **Partition Layout Summary (Read-Only)**  
   - The 64-entry GPT includes standard boot/security partitions (`sbl1`, `aboot`, `vbmeta`, `dtbo`, `boot`, `recovery`, `misc`, `devinfo`, `keymaster`, `cmnlib`/`cmnlib64`, etc.) alongside OEM partitions (`opporeserve1/2`, `oppodycnvbk`, `oppostanvbk`); `aboot` also integrates `qseecom_*` (TEE communication) paths.

---

## 5. Brick-Prevention & Engineering Takeaways

1. **No Non-Disassembly Unbrick Path**  
   On CN `PBAM00_11.A.35`, both Fastboot and physical key-combo EDL are unavailable; the only verified non-disassembly way into 9008 is `adb reboot edl` from a booting Android OS. Consequently, **any partition modification that prevents Android from booting leaves no way to re-enter 9008 and restore backups without hardware disassembly / Test Point shorting**.
2. **Verify Recovery Before Any Write**  
   Having local backups does not make a write reversible if the device cannot enter a recovery transport without a working OS. Always test powered-off recovery entry first.
3. **BCB (`misc`) Flag Caveat with `adb reboot recovery`**  
   `adb reboot recovery` writes a Bootloader Control Block (BCB) flag into `misc`. Normally it is cleared once recovery boots, but stalling before that point can trap the device in a recovery boot loop.
4. **Hardware Force-Reset from a Stalled 9008 Session (Verified)**  
   If a 9008 USB session hangs, replugging USB or holding the **Power button alone does not reset the device**. The verified hard-reset sequence is: **unplug the USB cable first, then hold `Power + Volume Up` together for 15–20 seconds** until vibration or the OPPO logo appears.
5. **Two General Tooling Pitfalls on Windows**  
   - **Console encoding crashes**: Windows consoles default to legacy code pages (e.g., GBK), so printing non-ASCII characters in Python scripts can throw `UnicodeEncodeError` mid-session. Write logs to UTF-8 files and keep stdout strictly ASCII (`sys.stdout.reconfigure(encoding='ascii', errors='backslashreplace')`).
   - **Firehose XML `<log>` before `<response>`**: Devices may emit one or more `<log>` packets before the actual `<response>` packet. Clients must keep reading until `<response>` arrives instead of treating `<log>` as a failure and retrying out of sync.
6. **Conclusion & Final State**  
   The device has been restored to unmodified stock state (`verifiedbootstate=green`, `flash.locked=1`, booting normally), concluding this investigation. For spare-phone automation without brick risk, non-root tooling (`Termux + OpenSSH + ADB / Shizuku`) is preferred.

   > - **Static analysis proves what code *can* do, not whether it is *executed*** — reachability and functionality are separate questions.  
   > - **Storage access != bootability** — hardware signature chains, AVB, and fuses sit in between.

---

## 6. License

- Documentation is shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- [tools/sahara_info.py](tools/sahara_info.py) is licensed under the MIT License.
