import asyncio
from datetime import datetime
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk
from tkinter.scrolledtext import ScrolledText

from ble import Lightstick
from protocol import GROUP_COUNT, MAX_SEQ, MODES, build_frame, encode_group

BG = "#F3F5F8"
PANEL = "#FFFFFF"
INK = "#192235"
MUTED = "#4D5D74"
ACCENT = "#254FAD"
MONO = ("Consolas", 11)
NIBBLES = tuple(str(n) for n in range(16))


def hex_text(data):
    return data.hex(" ").upper()


class App:
    def __init__(self, root):
        self.root = root
        self.events = SimpleQueue()
        self.loop = asyncio.new_event_loop()
        self.ble = Lightstick(self.log, lambda: self.events.put(("disconnect", None)))
        self.pending = None
        self.connected = False
        self.closing = False
        self.devices = []
        self.status = tk.StringVar(value="未连接")
        self.filtered = tk.BooleanVar(value=True)
        self.seq = tk.StringVar(value="1")
        self.seed = tk.StringVar(value=str(0x21))
        self.auto_seq = tk.BooleanVar(value=True)
        self.rows = []
        self.frame = None

        root.title("宝宝剑 · 0x40 调试")
        root.geometry("960x840")
        root.minsize(760, 740)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.build_ui()
        Thread(target=self.loop.run_forever, daemon=True).start()
        root.after(40, self.poll)

    def build_ui(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Microsoft YaHei UI", 10), foreground=INK, background=BG)
        style.configure("Panel.TFrame", background=PANEL)
        style.configure("Panel.TLabel", background=PANEL)
        style.configure("Muted.TLabel", background=PANEL, foreground=MUTED)
        style.configure("Mono.TLabel", background=PANEL, font=MONO)
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 20, "bold"))
        style.configure("TButton", padding=(12, 5))
        style.configure("Accent.TButton", background=ACCENT, foreground="white")
        style.map(
            "Accent.TButton",
            background=[("disabled", "#DFE5EF"), ("active", "#1C408F")],
            foreground=[("disabled", MUTED)],
        )
        style.configure("TNotebook", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(18, 6))
        style.map("TNotebook.Tab", background=[("selected", PANEL)])
        style.configure("Treeview", rowheight=31, background=PANEL, fieldbackground=PANEL)

        outer = ttk.Frame(self.root, padding=(20, 12))
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="宝宝剑 · 0x40 调试", style="Title.TLabel").pack(side="left")
        ttk.Label(header, textvariable=self.status, foreground=MUTED).pack(side="right")

        self.tabs = ttk.Notebook(outer)
        self.tabs.pack(fill="x")
        self.device_page = ttk.Frame(self.tabs, padding=16, style="Panel.TFrame")
        self.config_page = ttk.Frame(self.tabs, padding=16, style="Panel.TFrame")
        self.tabs.add(self.device_page, text="设备")
        self.tabs.add(self.config_page, text="0x40 配置")
        self.build_devices()
        self.build_config()
        self.build_log(outer)
        self.refresh_frame()

    def build_devices(self):
        page = self.device_page
        bar = ttk.Frame(page, style="Panel.TFrame")
        bar.pack(fill="x", pady=(0, 12))
        self.scan_button = ttk.Button(bar, text="扫描", command=self.scan)
        self.scan_button.pack(side="left")
        self.filter_toggle = ttk.Checkbutton(bar, text="仅 FFE0", variable=self.filtered)
        self.filter_toggle.pack(side="left", padx=10)
        self.connect_button = ttk.Button(
            bar, text="连接", style="Accent.TButton", command=self.connect, state="disabled"
        )
        self.connect_button.pack(side="right")
        self.disconnect_button = ttk.Button(
            bar, text="断开", command=self.disconnect, state="disabled"
        )
        self.disconnect_button.pack(side="right", padx=8)

        table = ttk.Frame(page, style="Panel.TFrame")
        table.pack(fill="x")
        self.device_list = ttk.Treeview(
            table, columns=("name", "address", "rssi"), show="headings",
            height=8, selectmode="browse",
        )
        for column, title, width in (
            ("name", "设备", 230), ("address", "地址", 330), ("rssi", "RSSI", 85)
        ):
            self.device_list.heading(column, text=title, anchor="w")
            self.device_list.column(column, width=width, stretch=column != "rssi")
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.device_list.yview)
        self.device_list.configure(yscrollcommand=scroll.set)
        self.device_list.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.device_list.bind("<<TreeviewSelect>>", lambda _: self.update_buttons())

    def build_config(self):
        page = self.config_page
        page.columnconfigure(1, weight=1)
        ttk.Label(page, text="帧序号 SEQ", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Entry(page, textvariable=self.seq, width=15).grid(
            row=1, column=0, sticky="w", padx=(0, 24)
        )
        self.seed_label = ttk.Label(page, style="Panel.TLabel")
        self.seed_label.grid(row=0, column=1, sticky="w", columnspan=2)
        tk.Scale(
            page, from_=0, to=255, orient="horizontal", variable=self.seed,
            showvalue=False, bg=PANEL, troughcolor="#E4EAF5", highlightthickness=0,
        ).grid(row=1, column=1, sticky="ew", padx=(0, 16))
        ttk.Spinbox(page, from_=0, to=255, textvariable=self.seed, width=5).grid(
            row=1, column=2, sticky="e"
        )

        presets = ttk.Frame(page, style="Panel.TFrame")
        presets.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(12, 8))
        for preset in ("统一参数", "O 递增", "N 递增", "混合模式"):
            ttk.Button(presets, text=preset, command=lambda p=preset: self.preset(p)).pack(
                side="left", padx=(0, 8)
            )

        groups = ttk.Frame(page, style="Panel.TFrame")
        groups.grid(row=3, column=0, columnspan=3, sticky="ew")
        for col, name in enumerate(("组", "MODE", "O", "N", "HEX")):
            groups.columnconfigure(col, weight=int(col != 0))
            ttk.Label(groups, text=name, style="Muted.TLabel").grid(
                row=0, column=col, sticky="w", pady=(0, 4)
            )
        for index in range(GROUP_COUNT):
            row = index + 1
            ttk.Label(groups, text=f"G{row}", style="Panel.TLabel").grid(
                row=row, column=0, sticky="w", padx=(0, 24)
            )
            variables = tuple(tk.StringVar(value=value) for value in ("81", "0", "0"))
            for col, (var, choices) in enumerate(
                zip(variables, (tuple(f"{mode:02X}" for mode in MODES), NIBBLES, NIBBLES)), 1
            ):
                ttk.Combobox(
                    groups, textvariable=var, state="readonly", values=choices, width=6
                ).grid(row=row, column=col, sticky="ew", padx=(0, 16), pady=2)
                var.trace_add("write", self.refresh_frame)
            preview = tk.StringVar()
            ttk.Label(groups, textvariable=preview, style="Mono.TLabel", width=10).grid(
                row=row, column=4, sticky="w"
            )
            self.rows.append((variables, preview))

        ttk.Separator(page).grid(row=4, column=0, columnspan=3, sticky="ew", pady=10)
        self.frame_label = ttk.Label(page, style="Muted.TLabel")
        self.frame_label.grid(row=5, column=0, columnspan=3, sticky="w")
        self.frame_text = tk.Text(
            page, height=2, width=1, wrap="none", font=MONO, bg="#EDF2FA",
            fg=INK, relief="flat", padx=8, pady=6, state="disabled",
        )
        self.frame_text.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(4, 6))
        actions = ttk.Frame(page, style="Panel.TFrame")
        actions.grid(row=7, column=0, columnspan=3, sticky="ew")
        ttk.Checkbutton(actions, text="发送后 SEQ +1", variable=self.auto_seq).pack(side="left")
        self.send_button = ttk.Button(
            actions, text="发送", style="Accent.TButton", command=self.send, state="disabled"
        )
        self.send_button.pack(side="right")
        self.copy_button = ttk.Button(actions, text="复制帧", command=self.copy_frame)
        self.copy_button.pack(side="right", padx=8)
        self.seq.trace_add("write", self.refresh_frame)
        self.seed.trace_add("write", self.refresh_frame)

    def build_log(self, outer):
        bar = ttk.Frame(outer)
        bar.pack(fill="x", pady=(10, 4))
        ttk.Label(bar, text="收发日志").pack(side="left")
        ttk.Button(bar, text="清空", command=self.clear_log).pack(side="right")
        ttk.Button(bar, text="导出", command=self.export_log).pack(side="right", padx=6)
        self.log_view = ScrolledText(
            outer, height=4, width=1, wrap="word", font=MONO, bg="#182337",
            fg="#E4EAF4", insertbackground="#E4EAF4", relief="flat",
            padx=10, pady=8, state="disabled",
        )
        self.log_view.pack(fill="both", expand=True)
        for kind, color in (("TX", "#9FC4FF"), ("RX", "#A4E6BE"), ("错误", "#FFACAC")):
            self.log_view.tag_configure(kind, foreground=color)

    def refresh_frame(self, *_):
        groups = []
        for (mode, o, n), preview in self.rows:
            group = (int(mode.get(), 16), int(o.get()), int(n.get()))
            groups.append(group)
            preview.set(hex_text(encode_group(*group)))

        self.frame = None
        seed_text = "随机种子 Seed"
        try:
            seed = int(self.seed.get(), 10)
            if not 0 <= seed <= 255:
                raise ValueError("Seed 的范围为 0–255")
            seed_text += f"  ·  0x{seed:02X}"
            seq = int(self.seq.get(), 10)
            self.frame = build_frame(seq, seed, groups)
        except ValueError:
            label = (
                "Seed 请输入 0–255 的整数"
                if seed_text == "随机种子 Seed"
                else "SEQ 请输入 0–4294967295 的整数"
            )
        else:
            crc = int.from_bytes(self.frame[-4:], "little")
            label = f"完整帧 · {len(self.frame)} B · CRC32 {crc:08X}"

        self.seed_label.configure(text=seed_text)
        self.frame_label.configure(text=label)
        self.frame_text.configure(state="normal")
        self.frame_text.delete("1.0", "end")
        if self.frame is not None:
            self.frame_text.insert("1.0", hex_text(self.frame[:16]) + "\n" + hex_text(self.frame[16:]))
        self.frame_text.configure(state="disabled")
        self.update_buttons()

    def preset(self, name):
        first = tuple(var.get() for var in self.rows[0][0])
        for index, ((mode, o, n), _) in enumerate(self.rows):
            if name == "统一参数":
                for var, value in zip((mode, o, n), first):
                    var.set(value)
            elif name == "O 递增":
                o.set(str(index))
            elif name == "N 递增":
                n.set(str(index))
            elif name == "混合模式":
                mode.set(f"{MODES[index % len(MODES)]:02X}")

    def copy_frame(self):
        if self.frame is not None:
            self.root.clipboard_clear()
            self.root.clipboard_append(hex_text(self.frame))

    def update_buttons(self):
        idle = self.pending is None and not self.closing
        self.scan_button.configure(state="normal" if idle and not self.connected else "disabled")
        self.filter_toggle.configure(state=self.scan_button["state"])
        can_connect = idle and not self.connected and self.device_list.selection()
        self.connect_button.configure(state="normal" if can_connect else "disabled")
        self.disconnect_button.configure(state="normal" if idle and self.connected else "disabled")
        can_send = idle and self.connected and self.frame is not None
        self.send_button.configure(state="normal" if can_send else "disabled")
        self.copy_button.configure(state="normal" if self.frame is not None else "disabled")

    def run(self, label, operation, done=None):
        future = asyncio.run_coroutine_threadsafe(operation, self.loop)
        self.pending = (label, future, done)
        self.update_buttons()

    def scan(self):
        self.device_list.delete(*self.device_list.get_children())
        self.devices = []
        self.status.set("扫描中")
        self.run("扫描", self.ble.scan(self.filtered.get()), self.show_devices)

    def show_devices(self, results):
        self.devices = results
        for index, (device, advert) in enumerate(results):
            self.device_list.insert(
                "", "end", iid=str(index),
                values=(advert.local_name or device.name or "未命名", device.address, advert.rssi),
            )
        self.log("BLE", f"扫描完成 · {len(results)} 台设备")

    def connect(self):
        selected = self.device_list.selection()
        if selected:
            device, advert = self.devices[int(selected[0])]
            name = advert.local_name or device.name or device.address
            self.status.set("连接中")
            self.run("连接", self.ble.connect(device), lambda _: self.show_connected(name))

    def show_connected(self, name):
        self.connected = True
        self.status.set(f"已连接 · {name}")
        self.tabs.select(self.config_page)

    def disconnect(self):
        self.run("断开", self.ble.disconnect())

    def send(self):
        if self.frame is not None and self.connected and self.pending is None:
            seq = self.seq.get()
            auto_seq = self.auto_seq.get()

            def sent(_):
                if auto_seq and self.seq.get() == seq:
                    self.seq.set(str((int(seq, 10) + 1) & MAX_SEQ))

            self.run("写入", self.ble.send(self.frame), sent)

    def log(self, kind, text):
        time = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        self.events.put(("log", (kind, f"{time}  {kind:<3}  {text}\n")))

    def clear_log(self):
        self.log_view.configure(state="normal")
        self.log_view.delete("1.0", "end")
        self.log_view.configure(state="disabled")

    def export_log(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".log", filetypes=[("日志", "*.log"), ("所有文件", "*.*")]
        )
        if path:
            try:
                Path(path).write_text(self.log_view.get("1.0", "end-1c"), encoding="utf-8")
            except OSError as error:
                self.log("错误", f"导出失败：{error}")

    def poll(self):
        if self.pending is not None:
            label, future, done = self.pending
            if future.done():
                self.pending = None
                try:
                    result = future.result()
                except Exception as error:
                    self.log("错误", f"{label}失败：{error}")
                else:
                    if done is not None:
                        done(result)
                if not self.connected:
                    self.status.set("未连接")
                self.update_buttons()

        while True:
            try:
                event, payload = self.events.get_nowait()
            except Empty:
                break
            if event == "disconnect":
                self.connected = False
                self.status.set("未连接")
                self.update_buttons()
            else:
                kind, line = payload
                self.log_view.configure(state="normal")
                self.log_view.insert("end", line, kind)
                self.log_view.configure(state="disabled")
                self.log_view.see("end")

        if self.closing and self.pending is None:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.root.destroy()
        else:
            self.root.after(40, self.poll)

    def close(self):
        if self.closing:
            return
        if self.pending is not None:
            self.root.after(100, self.close)
            return
        self.closing = True
        self.run("断开", self.ble.disconnect())


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
