"""Read-only Qualcomm Sahara v2 hardware identifier query tool (05C6:9008).

Authors: Rowen & Sunian
License: MIT

Queries public Sahara v2 command-mode fields (SERIAL_NUM, MSM_HW_ID,
OEM_PK_HASH, SBL_SW_VER) over WinUSB/libusb without writing to device storage.

Dependencies:
    pip install pyusb libusb-package

Usage:
    python sahara_info.py
    python sahara_info.py --redact-serial
"""

import argparse
import struct
import sys

import libusb_package
import usb.core
import usb.util

VID = 0x05C6
PID = 0x9008


def main():
    parser = argparse.ArgumentParser(
        description="Read-only Qualcomm Sahara v2 hardware identifier query tool."
    )
    parser.add_argument(
        "--redact-serial",
        action="store_true",
        help="Hide device-unique SERIAL_NUM in printed output.",
    )
    args = parser.parse_args()

    backend = libusb_package.get_libusb1_backend()
    dev = usb.core.find(idVendor=VID, idProduct=PID, backend=backend)
    if dev is None:
        print("ERROR: 05C6:9008 device not found via libusb")
        sys.exit(1)

    print(f"Found device: VID={dev.idVendor:04x} PID={dev.idProduct:04x}")
    dev.set_configuration()
    cfg = dev.get_active_configuration()
    intf = cfg[(0, 0)]
    ep_out = usb.util.find_descriptor(
        intf,
        custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress)
        == usb.util.ENDPOINT_OUT,
    )
    ep_in = usb.util.find_descriptor(
        intf,
        custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress)
        == usb.util.ENDPOINT_IN,
    )
    print(
        f"Endpoints: OUT=0x{ep_out.bEndpointAddress:02x} IN=0x{ep_in.bEndpointAddress:02x}"
    )

    def read_pkt(size=4096, timeout=3000):
        return bytes(ep_in.read(size, timeout=timeout))

    def write_pkt(data, timeout=3000):
        return ep_out.write(data, timeout=timeout)

    # 1. Read HELLO
    hello = read_pkt(48, timeout=5000)
    cmd, length, ver, ver_min, max_cmd, mode = struct.unpack("<6I", hello[:24])
    print(
        f"HELLO_REQ: cmd={cmd} len={length} ver={ver} ver_min={ver_min} max_cmd={max_cmd} mode={mode}"
    )
    if cmd != 1:
        print(f"Unexpected packet (not HELLO): {hello.hex()}")
        sys.exit(2)

    # 2. Send HELLO_RSP with mode=3 (SAHARA_MODE_COMMAND)
    rsp = struct.pack("<12I", 2, 48, ver, ver_min, 0, 3, 0, 0, 0, 0, 0, 0)
    write_pkt(rsp)

    # 3. Read CMD_READY (cmd=0x0B)
    ready = read_pkt(64, timeout=3000)
    rcmd, rlen = struct.unpack("<2I", ready[:8])
    print(f"CMD_READY: cmd=0x{rcmd:02x} len={rlen}")
    if rcmd != 0x0B:
        print(f"Unexpected ready pkt: {ready.hex()}")
        sys.exit(3)

    def exec_cmd(client_cmd, name, redact=False):
        req = struct.pack("<3I", 0x0D, 12, client_cmd)
        write_pkt(req)
        rsp_hdr = read_pkt(64, timeout=3000)
        c, l, cc, dlen = struct.unpack("<4I", rsp_hdr[:16])
        if c != 0x0E:
            print(f"{name}: unexpected rsp cmd=0x{c:02x} raw={rsp_hdr.hex()}")
            return None
        write_pkt(struct.pack("<3I", 0x0F, 12, client_cmd))
        data = b""
        while len(data) < dlen:
            chunk = read_pkt(max(dlen - len(data), 512), timeout=3000)
            data += chunk
        display = "<REDACTED>" if redact else data.hex()
        print(f"{name} (len={dlen}): {display}")
        return data

    serial = exec_cmd(0x01, "SERIAL_NUM", redact=args.redact_serial)
    hwid = exec_cmd(0x02, "MSM_HW_ID")
    pkhash = exec_cmd(0x03, "OEM_PK_HASH")
    sblver = exec_cmd(0x07, "SBL_SW_VER")

    if hwid and len(hwid) >= 8:
        hw_val = struct.unpack("<Q", hwid[:8])[0]
        msm_id = (hw_val >> 32) & 0xFFFFFFFF
        oem_id = (hw_val >> 16) & 0xFFFF
        model_id = hw_val & 0xFFFF
        print(
            f"Parsed HWID: 0x{hw_val:016x} (MSM_ID=0x{msm_id:08x}, OEM_ID=0x{oem_id:04x}, MODEL_ID=0x{model_id:04x})"
        )
    if serial and len(serial) >= 4:
        if args.redact_serial:
            print("Parsed Serial: <REDACTED>")
        else:
            s_val = struct.unpack("<I", serial[:4])[0]
            print(f"Parsed Serial: 0x{s_val:08x}")
    if pkhash:
        print(f"PK_HASH (first 16 hex): {pkhash[:8].hex()}")
        print(f"PK_HASH (full): {pkhash.hex()}")
    if sblver and len(sblver) >= 4:
        sv = struct.unpack("<I", sblver[:4])[0]
        print(f"Parsed SBL_SW_VER: 0x{sv:08x}")

    # Switch back to IMAGE_TX_PENDING (mode=0) so the device stays ready without rebooting
    write_pkt(struct.pack("<3I", 0x0C, 12, 0))
    print("Switched back to mode 0 (IMAGE_TX_PENDING).")


if __name__ == "__main__":
    main()
