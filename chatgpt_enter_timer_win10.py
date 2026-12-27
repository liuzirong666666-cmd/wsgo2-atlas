import ctypes
import time
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

# Windows-only: sends Enter to the foreground window.
# Safety guard: only sends when the foreground window title contains ChatGPT.
user32 = ctypes.windll.user32
VK_RETURN = 0x0D
KEYEVENTF_KEYUP = 0x0002

def foreground_title():
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value

def press_enter():
    user32.keybd_event(VK_RETURN, 0, 0, 0)
    user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)

class EnterTimer:
    def __init__(self, root):
        self.root = root
        self.root.title("ChatGPT 定时回车发送器")
        self.root.geometry("480x410")
        self.root.resizable(False, False)
        self.running = False
        self.paused = False
        self.after_id = None
        self.interval_ms = 60000
        self.deadline = 0

        main = ttk.Frame(root, padding=16)
        main.pack(fill="both", expand=True)
        ttk.Label(main, text="ChatGPT 定时回车发送器",
                  font=("Microsoft YaHei UI", 15, "bold")).pack(anchor="w")
        ttk.Label(main, text="只发送 Enter，不会输入或修改消息内容。",
                  foreground="#555").pack(anchor="w", pady=(3, 14))

        row = ttk.Frame(main)
        row.pack(fill="x")
        ttk.Label(row, text="发送间隔：").pack(side="left")
        self.interval_var = tk.StringVar(value="60")
        ttk.Entry(row, textvariable=self.interval_var, width=10).pack(side="left")
        self.unit_var = tk.StringVar(value="秒")
        ttk.Combobox(row, textvariable=self.unit_var, values=["秒", "分钟", "小时"],
                     state="readonly", width=7).pack(side="left", padx=(6, 0))

        self.confirm_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(main, text="我确认：每次发送时，ChatGPT 输入框都会保持焦点",
                        variable=self.confirm_var).pack(anchor="w", pady=(14, 4))
        warning = ("安全提示：程序仅检查前台窗口标题是否包含“ChatGPT”，"
                   "无法判断光标是否真的在聊天输入框。运行时请勿切换窗口或控件。")
        ttk.Label(main, text=warning, wraplength=440, foreground="#9a4b00").pack(anchor="w", pady=(2, 14))

        buttons = ttk.Frame(main)
        buttons.pack(fill="x")
        self.start_btn = ttk.Button(buttons, text="开始", command=self.start)
        self.start_btn.pack(side="left", padx=(0, 8))
        self.pause_btn = ttk.Button(buttons, text="暂停", command=self.pause, state="disabled")
        self.pause_btn.pack(side="left", padx=8)
        self.stop_btn = ttk.Button(buttons, text="停止", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=8)

        self.status_var = tk.StringVar(value="状态：待机")
        ttk.Label(main, textvariable=self.status_var,
                  font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", pady=(18, 4))
        self.count_var = tk.StringVar(value="下一次发送：—")
        ttk.Label(main, textvariable=self.count_var).pack(anchor="w")
        ttk.Label(main, text="运行记录：").pack(anchor="w", pady=(14, 4))
        self.log = tk.Text(main, height=7, width=56, state="disabled", font=("Consolas", 9))
        self.log.pack(fill="both", expand=True)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def write_log(self, text):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{stamp}] {text}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def get_interval(self):
        try:
            value = float(self.interval_var.get().strip())
            if value <= 0:
                raise ValueError
            factor = {"秒": 1, "分钟": 60, "小时": 3600}[self.unit_var.get()]
            ms = int(value * factor * 1000)
            if ms < 1000:
                raise ValueError
            return ms
        except (ValueError, KeyError):
            messagebox.showerror("间隔无效", "请输入大于或等于 1 秒的有效间隔。")
            return None

    def start(self):
        if not self.confirm_var.get():
            messagebox.showwarning("请确认", "请先勾选输入框焦点确认。")
            return
        ms = self.get_interval()
        if ms is None:
            return
        if "chatgpt" not in foreground_title().lower():
            messagebox.showwarning("未检测到 ChatGPT 窗口",
                                   "请先切换到标题包含 ChatGPT 的窗口，再点击开始。")
            return
        self.interval_ms = ms
        self.running = True
        self.paused = False
        self.start_btn.configure(state="disabled")
        self.pause_btn.configure(state="normal", text="暂停")
        self.stop_btn.configure(state="normal")
        self.status_var.set("状态：运行中")
        self.write_log("已启动；首次发送将在一个完整间隔后进行。")
        self.schedule_next()

    def schedule_next(self):
        if not self.running or self.paused:
            return
        self.deadline = time.monotonic() + self.interval_ms / 1000
        self.tick()

    def tick(self):
        if not self.running or self.paused:
            return
        remaining = max(0, int((self.deadline - time.monotonic()) * 1000))
        if remaining <= 0:
            title = foreground_title()
            if "chatgpt" not in title.lower():
                self.write_log("跳过：当前前台窗口不是 ChatGPT。")
                self.status_var.set("状态：等待切回 ChatGPT")
            else:
                press_enter()
                self.write_log("已发送 Enter。")
                self.status_var.set("状态：运行中")
            self.deadline = time.monotonic() + self.interval_ms / 1000
            remaining = self.interval_ms
        self.count_var.set(f"下一次发送：约 {(remaining + 999) // 1000} 秒")
        self.after_id = self.root.after(250, self.tick)

    def pause(self):
        if not self.running:
            return
        self.paused = not self.paused
        if self.paused:
            if self.after_id:
                self.root.after_cancel(self.after_id)
                self.after_id = None
            self.pause_btn.configure(text="继续")
            self.status_var.set("状态：已暂停")
            self.count_var.set("下一次发送：暂停中")
            self.write_log("已暂停。")
        else:
            self.pause_btn.configure(text="暂停")
            self.status_var.set("状态：运行中")
            self.write_log("已继续；重新开始完整间隔倒计时。")
            self.schedule_next()

    def stop(self):
        self.running = False
        self.paused = False
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.start_btn.configure(state="normal")
        self.pause_btn.configure(state="disabled", text="暂停")
        self.stop_btn.configure(state="disabled")
        self.status_var.set("状态：已停止")
        self.count_var.set("下一次发送：—")
        self.write_log("已停止。")

    def on_close(self):
        self.stop()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    EnterTimer(root)
    root.mainloop()
