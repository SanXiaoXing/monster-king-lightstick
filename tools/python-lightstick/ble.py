from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bleak.backends.device import BLEDevice

SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


class Lightstick:
    def __init__(
        self, log: Callable[[str, str], None], on_disconnect: Callable[[], None]
    ):
        self.log = log
        self.on_disconnect = on_disconnect
        self.client = None
        self.writer = None

    @staticmethod
    async def scan(filtered: bool):
        try:
            from bleak import BleakScanner
        except ModuleNotFoundError as error:
            if error.name != "bleak":
                raise
            raise RuntimeError("请先运行 python -m pip install -r requirements.txt") from error

        options = {"service_uuids": [SERVICE_UUID]} if filtered else {}
        results = await BleakScanner.discover(timeout=5, return_adv=True, **options)
        return sorted(results.values(), key=lambda result: result[1].rssi, reverse=True)

    async def connect(self, device: BLEDevice):
        from bleak import BleakClient

        client = BleakClient(device, disconnected_callback=self._disconnected, timeout=15)
        try:
            await client.connect()
            service = client.services.get_service(SERVICE_UUID)
            if service is None:
                raise RuntimeError("找不到 FFE0 服务")
            writer = service.get_characteristic(WRITE_UUID)
            if writer is None or not {"write", "write-without-response"}.intersection(
                writer.properties
            ):
                raise RuntimeError("找不到可写的 FFE1 特征")

            subscribed = 0
            for char in service.characteristics:
                if {"notify", "indicate"}.intersection(char.properties):
                    try:
                        await client.start_notify(char, self._receive)
                    except Exception as error:
                        self.log("错误", f"订阅 {char.uuid} 失败：{error}")
                    else:
                        subscribed += 1
                        self.log("BLE", f"已订阅 {char.uuid} #{char.handle}")
            if not subscribed:
                self.log("BLE", "当前没有通知订阅")
            if not client.is_connected:
                raise RuntimeError("建立连接时设备已断开")
        except Exception:
            if client.is_connected:
                try:
                    await client.disconnect()
                except Exception as error:
                    self.log("错误", f"清理连接失败：{error}")
            raise
        self.client = client
        self.writer = writer
        self.log("BLE", f"已连接 {device.address} · 写入 FFE1")

    async def disconnect(self):
        client = self.client
        if client is not None:
            await client.disconnect()
            self._disconnected(client)

    def _disconnected(self, client):
        if client is self.client:
            self.client = None
            self.writer = None
            self.log("BLE", f"已断开 {client.address}")
            self.on_disconnect()

    def _receive(self, char, data: bytearray):
        self.log("RX", f"{char.uuid} #{char.handle} · {data.hex(' ').upper()}")

    async def send(self, frame: bytes):
        client, writer = self.client, self.writer
        if client is None or writer is None or not client.is_connected:
            raise RuntimeError("设备已断开")
        if (
            "write-without-response" in writer.properties
            and len(frame) <= writer.max_write_without_response_size
        ):
            response = False
        elif "write" in writer.properties:
            response = True
        else:
            limit = writer.max_write_without_response_size
            raise RuntimeError(f"FFE1 单次写入上限 {limit} B，帧长 {len(frame)} B")

        mode = "有响应" if response else "无响应"
        self.log("TX", f"FFE1 · {mode} · {frame.hex(' ').upper()}")
        await client.write_gatt_char(writer, frame, response=response)
        self.log("BLE", "写入已提交" if not response else "GATT 写入已确认")
