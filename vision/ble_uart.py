"""通过 Windows BLE GATT 访问 HC-04 的透明 UART。"""

import asyncio
from concurrent.futures import TimeoutError as FutureTimeout
import re
from threading import Lock, Thread

from bleak import BleakClient, BleakScanner
from bleak.uuids import normalize_uuid_16


UART_SERVICE = normalize_uuid_16(0xFFE0)
UART_DATA = normalize_uuid_16(0xFFE1)
HC04_NAME = re.compile(r"\bHC[\s_-]?04(?:[\s_-]?(?:BLE|LE))?\b|曼波|MAMBO", re.IGNORECASE)


def uart_characteristics(services):
    service = services.get_service(UART_SERVICE)
    if service is None:
        raise OSError("此设备没有 HC-04 的 FFE0 透传服务。请确认选的是机器狗模块。")
    write = [item for item in service.characteristics if {"write", "write-without-response"} & set(item.properties)]
    notify = [item for item in service.characteristics if {"notify", "indicate"} & set(item.properties)]

    def pick(items):
        return next((item for item in items if item.uuid == UART_DATA), items[0] if len(items) == 1 else None)

    tx, rx = pick(write), pick(notify)
    if tx is None or rx is None:
        raise OSError("HC-04 透传特征缺少可写属性或通知属性，请检查模块的 GATT 配置。")
    return tx, rx


class BleUart:
    """满足工作台现有的串口读写接口，数据寿命与 BLE 连接一致。"""

    baudrate = 9600  # HC-04 与 STM32 之间的 UART 速率，BLE 无需配置波特率。

    def __init__(self, radio, client, device, name):
        self.radio = radio
        self.client = client
        self.port = device.address
        self.name = name
        self.closed = False
        self.rx = bytearray()
        self.rx_lock = Lock()
        self.tx = None

    def receive(self, _characteristic, data):
        with self.rx_lock:
            self.rx.extend(data)
            if len(self.rx) > 4096:
                del self.rx[:-4096]

    def check_connected(self):
        if self.closed or not self.client.is_connected:
            raise OSError("BLE 模块已断开")

    @property
    def in_waiting(self):
        self.check_connected()
        with self.rx_lock:
            return len(self.rx)

    def read(self, size):
        with self.rx_lock:
            data = bytes(self.rx[:size])
            del self.rx[:size]
            return data

    def write(self, data):
        self.check_connected()
        # 固件指令都小于默认的 20 B ATT 数据容量，保持单条指令一次发送。
        if len(data) > 20:
            raise OSError("BLE 串口指令超过 20 字节")
        response = "write-without-response" not in self.tx.properties
        self.radio.wait(self.client.write_gatt_char(self.tx, data, response=response), .6)
        return len(data)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.radio.submit(self.radio.disconnect(self.client))


class BleRadio:
    def __init__(self):
        self.loop = None
        self.start_lock = Lock()
        self.scan_lock = Lock()
        self.scan_job = None
        self.devices = {}
        self.connection_lock = asyncio.Lock()

    def submit(self, operation):
        with self.start_lock:
            if self.loop is None:
                self.loop = asyncio.new_event_loop()
                Thread(target=self.loop.run_forever, name="mambo-ble", daemon=True).start()
        return asyncio.run_coroutine_threadsafe(operation, self.loop)

    @staticmethod
    def result(job, timeout):
        try:
            return job.result(timeout)
        except FutureTimeout as exc:
            job.cancel()
            raise OSError("BLE 请求超时，请靠近模块并重试。") from exc
        except Exception as exc:
            raise OSError(str(exc) or type(exc).__name__) from exc

    def wait(self, operation, timeout):
        return self.result(self.submit(operation), timeout)

    def scan(self):
        with self.scan_lock:
            if self.scan_job is None or self.scan_job.done():
                self.scan_job = self.submit(self.scan_devices())
            job = self.scan_job
        return self.result(job, 9)

    async def scan_devices(self):
        found = await BleakScanner.discover(timeout=4.8, return_adv=True)
        devices = {}
        results = []
        for address, (device, adv) in found.items():
            advertised_name = adv.local_name or device.name
            name = advertised_name or "未命名 BLE 设备"
            suggested = bool(HC04_NAME.search(name))
            uart = UART_SERVICE in (adv.service_uuids or [])
            if not suggested and not uart and not advertised_name:
                continue
            devices[address] = (device, name)
            results.append({
                "device": address, "label": name, "kind": "ble", "direction": "outgoing",
                "suggested": suggested, "uart": uart, "rssi": adv.rssi,
            })
        # 保留刚刚扫描到的设备对象，复用 Windows 已解析的 BLE 标识。
        self.devices.update(devices)
        return sorted(results, key=lambda item: (not item["suggested"], not item["uart"], -item["rssi"]))

    def open(self, address):
        return self.wait(self.connect(address), 18)

    async def connect(self, address):
        async with self.connection_lock:
            device_info = self.devices.get(address)
            if device_info is None:
                raise OSError("请先扫描附近的 BLE 设备，再选择 HC-04。")
            device, name = device_info
            client = BleakClient(device, timeout=10, winrt={"use_cached_services": False})
            try:
                await asyncio.wait_for(client.connect(), timeout=12)
                port = BleUart(self, client, device, name)
                port.tx, rx = uart_characteristics(client.services)
                await asyncio.wait_for(client.start_notify(rx, port.receive), timeout=3)
                return port
            except (Exception, asyncio.CancelledError):
                await self.release(client)
                raise

    async def disconnect(self, client):
        async with self.connection_lock:
            await self.release(client)

    @staticmethod
    async def release(client):
        try:
            await asyncio.wait_for(client.disconnect(), timeout=3)
        except Exception:
            pass
