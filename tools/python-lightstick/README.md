# 宝宝剑 0x40 调试

Windows 下双击 `launch.pyw` 打开窗口。也可以在本目录运行 `python app.py`。

首次使用蓝牙前安装依赖：

```powershell
python -m pip install -r requirements.txt
```

1. 扫描并选择设备，点击「连接」。如果列表里没有目标设备，取消「仅 FFE0」再扫一次。
2. 连接后自动进入配置页。填十进制 SEQ，设置 Seed 和 G1–G7 的 MODE、O、N。右侧显示每组 HEX，表格下方显示完整帧。也可以先打开配置页离线预览。
3. 点击「发送」写入一帧。勾选「发送后 SEQ +1」时，写入成功后更新序号，到上限后回到 0。

「统一参数」把 G1 复制到全部组。「O 递增」「N 递增」分别把对应列设为 0–6。「混合模式」在各组轮用 41、81、C1。

写入走 FFE0 / FFE1，优先使用无响应写入。无响应写入长度不足时，只有特征支持有响应写入才切换方式。32 字节帧整包写入。日志中的 TX 是发送尝试，RX 是设备发来的通知或指示。GATT 写入确认只表示写入事务完成。需要留存时点「导出」。

帧布局 `SEQ(4B, LE) | 40 Seed FF | 7 × [255−16×N, MODE, (O<<4)|N] | CRC32(4B, LE)`。CRC32 覆盖前 28 字节。协议参考 [commands.rs](https://github.com/SanXiaoXing/monster-king-lightstick/blob/main/wan_protocol/src/commands.rs) 和 [PROTOCOL.md](https://github.com/SanXiaoXing/monster-king-lightstick/blob/main/docs/protocol/PROTOCOL.md)。

默认配置（SEQ 1、Seed 0x21、7 组 FF 81 00）的完整帧：

```text
01 00 00 00 40 21 FF FF 81 00 FF 81 00 FF 81 00
FF 81 00 FF 81 00 FF 81 00 FF 81 00 CD AB B0 12
```
