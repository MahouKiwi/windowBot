import tkinter as tk
import threading
import time
from bailian import BaiLian, ImageNamer


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("控制面板")
        self.root.geometry("320x800")
        self.stopped = threading.Event()
        self.stopped.set()
        self.bot = BaiLian(self.stopped)

        self.thread = None

        # ===== 状态文本 =====
        self.status_var = tk.StringVar()
        self.status_var.set("当前状态：空闲中")

        self.status_label = tk.Label(
            self.root,
            textvariable=self.status_var,
            font=("微软雅黑", 11),
            fg="blue"
        )
        self.status_label.pack(pady=10)

        # ===== 任务按钮1-4 =====
        self.tasks = self.bot.tasks
        self.task_buttons: list[tk.Button] = []
        for task in self.tasks:
            btn = tk.Button(
                self.root,
                text=task,
                width=18,
                height=2,
                command=lambda t=task: self.start_task(t)
            )
            btn.pack(pady=5)
            self.task_buttons.append(btn)

        # ===== 停止按钮（按钮5）=====
        self.stop_button = tk.Button(
            self.root,
            text="停止",
            width=18,
            height=2,
            bg="red",
            fg="white",
            command=self.stop_task
        )
        self.stop_button.config(state='disabled')
        self.stop_button.pack(pady=12)

    def start(self):
        self.root.mainloop()

    # 禁用任务按钮1-5
    def disable_task_buttons(self):
        for btn in self.task_buttons[:5]:
            btn.config(state="disabled")

    # 启用任务按钮1-5
    def enable_task_buttons(self):
        for btn in self.task_buttons[:5]:
            btn.config(state="normal")

    # 更新状态文本（线程安全）
    def set_status(self, text):
        self.root.after(0, lambda: self.status_var.set(text))

    def start_task(self, task):

        if task in self.bot.tasks[5:]:  # 如果是除了前5个任务以外的其他任务
            text = self.bot.do_task(task)  # 直接执行，不启动线程
            if text:
                self.task_buttons[self.bot.tasks.index(task)].config(text=text)  # 更新按钮文本
            return
        
        if not self.stopped.is_set():
            return
        self.stopped.clear()
        self.disable_task_buttons()

        # 更新状态显示
        self.set_status(f"当前状态：正在执行 {task}")

        self.thread = threading.Thread(
            target=self.task_loop,
            args=(task,),
            daemon=True
        )
        self.thread.start()
        self.stop_button.config(state='normal')

    def stop_task(self):
        if  self.stopped.is_set():
            return

        self.stopped.set()
        self.stop_button.config(state='disabled')
        self.set_status("当前状态：正在停止...")

        # 等待线程真正结束（不要阻塞主线程）
        self.root.after(10, self._check_thread_stopped)

    def _check_thread_stopped(self):
        # 如果线程已经结束
        if self.thread is None or not self.thread.is_alive():
            self.enable_task_buttons()
            self.set_status("当前状态：已停止")
            self.thread = None
        else:
            # 还没结束，继续检查
            self.root.after(10, self._check_thread_stopped)

    # 模拟任务循环（这里替换成你的实际任务）
    def task_loop(self, task):
        try:
            self.bot.do_task(task)
        finally:
            # 确保异常或自然结束也恢复UI
            self.stopped.set()
            self.root.after(0, self.enable_task_buttons)
            self.root.after(0, lambda: self.status_var.set("当前状态：空闲中"))


