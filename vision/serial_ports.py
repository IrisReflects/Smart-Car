"""Windows 串口筛选与经典蓝牙 SPP 设备名称。"""

import re
import sys

from serial.tools import list_ports

if sys.platform == "win32":
    import winreg


SPP = re.compile(r"^BTHENUM\\\{00001101-[^}]+\}[^\\]*\\.+&([0-9A-F]{12})_[0-9A-F]+$", re.IGNORECASE)
ROBOT_NAME = re.compile(r"曼波|机器狗|mambo|smart.?dog|\bhc[- ]?0[56]\b|\bspp[- ]?ca\b|\bjd-y3[01]\b", re.IGNORECASE)


def paired_name(address):
    if sys.platform != "win32":
        return ""
    key = rf"SYSTEM\CurrentControlSet\Enum\BTHENUM\DEV_{address}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as device:
            for index in range(winreg.QueryInfoKey(device)[0]):
                with winreg.OpenKey(device, winreg.EnumKey(device, index)) as instance:
                    try:
                        name, _ = winreg.QueryValueEx(instance, "FriendlyName")
                    except FileNotFoundError:
                        continue
                    if name:
                        return str(name)
    except OSError:
        pass
    return ""


def describe_ports(ports=None, resolve_name=paired_name):
    devices = list_ports.comports() if ports is None else ports
    names = {}
    result = []
    for port in sorted(devices):
        hardware = port.hwid.upper()
        kind, direction, label = "serial", "unknown", port.description
        if hardware.startswith(("BTHENUM\\", "BTHMODEM\\", "BTHLEDEVICE\\")):
            kind = "bluetooth"
            match = SPP.fullmatch(hardware)
            if match:
                address = match[1]
                if address == "000000000000":
                    direction, label = "incoming", "蓝牙传入口"
                else:
                    direction = "outgoing"
                    if address not in names:
                        names[address] = resolve_name(address)
                    label = names[address] or "未命名蓝牙设备"
        elif port.vid is not None or hardware.startswith(("USB", "FTDIBUS\\")):
            kind = "usb"
        result.append({
            "device": port.device, "label": label or port.device,
            "kind": kind, "direction": direction,
            "suggested": kind == "bluetooth" and direction == "outgoing" and bool(ROBOT_NAME.search(label)),
        })
    return result
