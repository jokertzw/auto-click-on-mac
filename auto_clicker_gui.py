#!/usr/bin/env python3
"""
macOS Auto Clicker - GUI 版本
基于 tkinter/ttk 的图形界面，复用 auto_clicker.py 核心逻辑

使用前请在 系统设置 → 隐私与安全 → 辅助功能 中授权
"""

import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from dataclasses import dataclass

# 导入核心逻辑
from auto_clicker import (
    AutoClicker,
    ClickAction,
    ActionType,
    get_mouse_position,
    move_mouse,
    HAS_PYNPUT,
)

if HAS_PYNPUT:
    from pynput import keyboard


# ─────────────────────────────────────────────
# 颜色与样式常量
# ─────────────────────────────────────────────

COLORS = {
    "bg": "#f0f0f0",
    "frame_bg": "#ffffff",
    "accent": "#007AFF",
    "accent_hover": "#005ECB",
    "danger": "#FF3B30",
    "danger_hover": "#CC2F26",
    "success": "#34C759",
    "success_hover": "#2AA147",
    "warning": "#FF9500",
    "text": "#1d1d1f",
    "text_secondary": "#6e6e73",
    "border": "#d2d2d7",
    "table_stripe": "#f5f5f7",
    "running_bg": "#e8f5e9",
    "stopped_bg": "#ffffff",
}

FONT_FAMILY = "SF Pro Text"
FONTS = {
    "title": (FONT_FAMILY, 14, "bold"),
    "heading": (FONT_FAMILY, 12, "bold"),
    "body": (FONT_FAMILY, 12),
    "small": (FONT_FAMILY, 11),
    "mono": ("SF Mono", 11),
}


# ─────────────────────────────────────────────
# 主窗口
# ─────────────────────────────────────────────

class AutoClickerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.clicker = AutoClicker()
        self._hotkey_listener = None
        self._pick_timer_id = None
        self._editing_index: int = -1  # -1 = 新增模式

        self._setup_window()
        self._setup_styles()
        self._build_ui()
        self._setup_hotkey()
        self._update_status_bar()

    # ── 窗口设置 ──

    def _setup_window(self):
        self.root.title("Auto Mouse Click")
        self.root.geometry("780x680")
        self.root.minsize(700, 600)
        self.root.configure(bg=COLORS["bg"])

        # macOS 特有设置
        try:
            self.root.tk.call("tk::unsupported::MacWindowStyle", "style",
                              self.root._w, "document", "closeBox collapseBox")
        except Exception:
            pass

        self.root.protocol("WM_DELETE_WINDOW", self._on_quit)

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("aqua")

        style.configure("Title.TLabel", font=FONTS["title"], foreground=COLORS["text"])
        style.configure("Heading.TLabel", font=FONTS["heading"], foreground=COLORS["text"])
        style.configure("Body.TLabel", font=FONTS["body"], foreground=COLORS["text"])
        style.configure("Small.TLabel", font=FONTS["small"], foreground=COLORS["text_secondary"])
        style.configure("Status.TLabel", font=FONTS["body"], padding=5)

        # Treeview style
        style.configure("Actions.Treeview",
                         font=FONTS["small"],
                         rowheight=26,
                         borderwidth=1,
                         relief="solid")
        style.configure("Actions.Treeview.Heading",
                         font=(FONT_FAMILY, 11, "bold"))

    # ── 构建 UI ──

    def _build_ui(self):
        # 主容器
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill=tk.BOTH, expand=True)

        self._build_edit_section(main)
        self._build_action_list(main)
        self._build_bottom_section(main)
        self._build_status_bar()

    # ── 编辑区域 ──

    def _build_edit_section(self, parent):
        frame = ttk.LabelFrame(parent, text="  Add / Edit Action  ", padding=10)
        frame.pack(fill=tk.X, pady=(0, 8))

        # 第一行：坐标 + Pick & Add
        row1 = ttk.Frame(frame)
        row1.pack(fill=tk.X, pady=2)

        ttk.Label(row1, text="X:", style="Body.TLabel").pack(side=tk.LEFT)
        self.entry_x = ttk.Entry(row1, width=12, font=FONTS["mono"])
        self.entry_x.pack(side=tk.LEFT, padx=(2, 10))
        self.entry_x.insert(0, "0.0")

        ttk.Label(row1, text="Y:", style="Body.TLabel").pack(side=tk.LEFT)
        self.entry_y = ttk.Entry(row1, width=12, font=FONTS["mono"])
        self.entry_y.pack(side=tk.LEFT, padx=(2, 15))
        self.entry_y.insert(0, "0.0")

        self.btn_pick = tk.Button(row1, text="🎯 Pick & Add",
                                   font=FONTS["body"],
                                   bg=COLORS["accent"], fg="white",
                                   activebackground=COLORS["accent_hover"],
                                   activeforeground="white",
                                   relief="flat", padx=12, pady=3,
                                   command=self._on_pick_and_add)
        self.btn_pick.pack(side=tk.LEFT, padx=5)

        self.btn_show = tk.Button(row1, text="Show", font=FONTS["small"],
                                   relief="flat", padx=8, pady=2,
                                   command=self._on_show_position)
        self.btn_show.pack(side=tk.LEFT, padx=2)

        # 第二行：动作类型
        row2 = ttk.Frame(frame)
        row2.pack(fill=tk.X, pady=2)

        ttk.Label(row2, text="Action:", style="Body.TLabel").pack(side=tk.LEFT)
        self.action_type_var = tk.StringVar(value="Left Click")
        action_names = [ActionType.display_name(at) for at in ActionType]
        self.combo_action = ttk.Combobox(row2, textvariable=self.action_type_var,
                                          values=action_names, state="readonly",
                                          width=20, font=FONTS["body"])
        self.combo_action.pack(side=tk.LEFT, padx=(5, 15))
        self.combo_action.current(0)

        ttk.Label(row2, text="Repeat:", style="Body.TLabel").pack(side=tk.LEFT)
        self.entry_repeat = ttk.Entry(row2, width=5, font=FONTS["mono"])
        self.entry_repeat.pack(side=tk.LEFT, padx=(2, 15))
        self.entry_repeat.insert(0, "1")

        self.cursor_back_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row2, text="Cursor Back",
                         variable=self.cursor_back_var).pack(side=tk.LEFT)

        # 第三行：延迟
        row3 = ttk.Frame(frame)
        row3.pack(fill=tk.X, pady=2)

        ttk.Label(row3, text="Min Delay:", style="Body.TLabel").pack(side=tk.LEFT)
        self.entry_min_delay = ttk.Entry(row3, width=8, font=FONTS["mono"])
        self.entry_min_delay.pack(side=tk.LEFT, padx=(2, 10))
        self.entry_min_delay.insert(0, "100")

        ttk.Label(row3, text="Max Delay:", style="Body.TLabel").pack(side=tk.LEFT)
        self.entry_max_delay = ttk.Entry(row3, width=8, font=FONTS["mono"])
        self.entry_max_delay.pack(side=tk.LEFT, padx=(2, 5))
        self.entry_max_delay.insert(0, "100")

        ttk.Label(row3, text="ms", style="Small.TLabel").pack(side=tk.LEFT, padx=(0, 15))

        ttk.Label(row3, text="Comment:", style="Body.TLabel").pack(side=tk.LEFT)
        self.entry_comment = ttk.Entry(row3, width=20, font=FONTS["body"])
        self.entry_comment.pack(side=tk.LEFT, padx=(2, 0), fill=tk.X, expand=True)

        # 第四行：按钮
        row4 = ttk.Frame(frame)
        row4.pack(fill=tk.X, pady=(6, 0))

        self.btn_add = tk.Button(row4, text="➕ Add",
                                  font=FONTS["body"],
                                  bg=COLORS["success"], fg="white",
                                  activebackground=COLORS["success_hover"],
                                  activeforeground="white",
                                  relief="flat", padx=15, pady=3,
                                  command=self._on_add)
        self.btn_add.pack(side=tk.LEFT, padx=3)

        self.btn_update = tk.Button(row4, text="✏️ Update",
                                     font=FONTS["body"],
                                     bg=COLORS["warning"], fg="white",
                                     activebackground="#CC7700",
                                     activeforeground="white",
                                     relief="flat", padx=15, pady=3,
                                     state=tk.DISABLED,
                                     command=self._on_update)
        self.btn_update.pack(side=tk.LEFT, padx=3)

        # 右侧 Save / Load
        self.btn_load = tk.Button(row4, text="📂 Load",
                                   font=FONTS["body"],
                                   relief="flat", padx=10, pady=3,
                                   command=self._on_load)
        self.btn_load.pack(side=tk.RIGHT, padx=3)

        self.btn_save = tk.Button(row4, text="💾 Save",
                                   font=FONTS["body"],
                                   relief="flat", padx=10, pady=3,
                                   command=self._on_save)
        self.btn_save.pack(side=tk.RIGHT, padx=3)

    # ── 动作列表 ──

    def _build_action_list(self, parent):
        frame = ttk.LabelFrame(parent, text="  List of Actions to be Executed in Sequence  ", padding=8)
        frame.pack(fill=tk.BOTH, expand=True, pady=4)

        # 左侧：表格
        left = ttk.Frame(frame)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        columns = ("sr", "action", "x", "y", "back", "min", "max", "repeat", "comment")
        self.tree = ttk.Treeview(left, columns=columns, show="headings",
                                  style="Actions.Treeview", selectmode="browse")

        col_widths = {
            "sr": 35, "action": 130, "x": 75, "y": 75,
            "back": 45, "min": 55, "max": 55, "repeat": 50, "comment": 100
        }
        col_labels = {
            "sr": "#", "action": "Action", "x": "X", "y": "Y",
            "back": "Back", "min": "Min", "max": "Max", "repeat": "Rpt", "comment": "Comment"
        }

        for col in columns:
            self.tree.heading(col, text=col_labels[col])
            anchor = tk.CENTER if col in ("sr", "back", "min", "max", "repeat") else tk.W
            self.tree.column(col, width=col_widths[col], minwidth=30, anchor=anchor)

        # 滚动条
        scrollbar = ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 选中事件
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>", self._on_tree_double_click)

        # 右侧：按钮
        right = ttk.Frame(frame)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))

        self.btn_start = tk.Button(right, text="▶️ Start",
                                    font=FONTS["heading"],
                                    bg=COLORS["success"], fg="white",
                                    activebackground=COLORS["success_hover"],
                                    activeforeground="white",
                                    relief="flat", padx=15, pady=6,
                                    width=10,
                                    command=self._on_start_stop)
        self.btn_start.pack(pady=5, fill=tk.X)

        ttk.Separator(right, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)

        btn_style = {"font": FONTS["body"], "relief": "flat", "padx": 10, "pady": 4, "width": 10}

        tk.Button(right, text="⬆️ Move Up", command=self._on_move_up, **btn_style).pack(pady=2, fill=tk.X)
        tk.Button(right, text="⬇️ Move Down", command=self._on_move_down, **btn_style).pack(pady=2, fill=tk.X)

        ttk.Separator(right, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=8)

        tk.Button(right, text="🗑️ Delete",
                   font=FONTS["body"],
                   bg=COLORS["danger"], fg="white",
                   activebackground=COLORS["danger_hover"],
                   activeforeground="white",
                   relief="flat", padx=10, pady=4,
                   width=10,
                   command=self._on_delete).pack(pady=2, fill=tk.X)

        tk.Button(right, text="🗑️ Delete All",
                   font=FONTS["small"],
                   relief="flat", padx=10, pady=3,
                   width=10,
                   command=self._on_delete_all).pack(pady=2, fill=tk.X)

    # ── 底部区域 ──

    def _build_bottom_section(self, parent):
        frame = ttk.Frame(parent, padding=(5, 5))
        frame.pack(fill=tk.X, pady=(4, 0))

        # 左：Script Repeat
        left = ttk.Frame(frame)
        left.pack(side=tk.LEFT)

        ttk.Label(left, text="Script Repeat Count:", style="Body.TLabel").pack(side=tk.LEFT)
        self.entry_script_repeat = ttk.Entry(left, width=6, font=FONTS["mono"])
        self.entry_script_repeat.pack(side=tk.LEFT, padx=5)
        self.entry_script_repeat.insert(0, "0")
        ttk.Label(left, text="(0 = infinite)", style="Small.TLabel").pack(side=tk.LEFT)

        # 右：快捷键提示
        right = ttk.Frame(frame)
        right.pack(side=tk.RIGHT)

        hotkey_text = "🎹 F6: Start / Stop" if HAS_PYNPUT else "⚠️ pynput not installed"
        ttk.Label(right, text=hotkey_text, style="Small.TLabel").pack(side=tk.RIGHT)

    # ── 状态栏 ──

    def _build_status_bar(self):
        self.status_frame = tk.Frame(self.root, bg=COLORS["border"], height=30)
        self.status_frame.pack(fill=tk.X, side=tk.BOTTOM)

        self.status_label = tk.Label(self.status_frame,
                                      text="Ready",
                                      font=FONTS["small"],
                                      bg=COLORS["frame_bg"],
                                      fg=COLORS["text_secondary"],
                                      anchor=tk.W,
                                      padx=10, pady=3)
        self.status_label.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

    def _update_status_bar(self):
        if self.clicker.is_running:
            self.status_label.configure(text="🟢 Running...", bg=COLORS["running_bg"],
                                         fg=COLORS["success"])
            self.btn_start.configure(text="⏹️ Stop", bg=COLORS["danger"],
                                      activebackground=COLORS["danger_hover"])
        else:
            count = len(self.clicker.actions)
            self.status_label.configure(text=f"⚪ Stopped  |  {count} action(s)",
                                         bg=COLORS["stopped_bg"],
                                         fg=COLORS["text_secondary"])
            self.btn_start.configure(text="▶️ Start", bg=COLORS["success"],
                                      activebackground=COLORS["success_hover"])

        # 定时刷新
        self.root.after(500, self._update_status_bar)

    # ── 辅助：读取编辑区 ──

    def _get_action_type_from_name(self, name: str) -> ActionType:
        for at in ActionType:
            if ActionType.display_name(at) == name:
                return at
        return ActionType.LEFT_CLICK

    def _read_form(self) -> ClickAction | None:
        try:
            x = float(self.entry_x.get())
            y = float(self.entry_y.get())
        except ValueError:
            messagebox.showerror("Error", "请输入有效的 X/Y 坐标（数字）")
            return None

        try:
            min_delay = int(self.entry_min_delay.get())
            max_delay = int(self.entry_max_delay.get())
            if max_delay < min_delay:
                max_delay = min_delay
        except ValueError:
            min_delay = max_delay = 100

        try:
            repeat = max(1, int(self.entry_repeat.get()))
        except ValueError:
            repeat = 1

        action_type = self._get_action_type_from_name(self.action_type_var.get())

        return ClickAction(
            x=x, y=y,
            action_type=action_type,
            min_delay=min_delay,
            max_delay=max_delay,
            cursor_back=self.cursor_back_var.get(),
            repeat=repeat,
            comment=self.entry_comment.get().strip(),
        )

    def _fill_form(self, action: ClickAction):
        """将动作数据填入编辑区"""
        self.entry_x.delete(0, tk.END)
        self.entry_x.insert(0, f"{action.x:.1f}")
        self.entry_y.delete(0, tk.END)
        self.entry_y.insert(0, f"{action.y:.1f}")
        self.action_type_var.set(ActionType.display_name(action.action_type))
        self.entry_min_delay.delete(0, tk.END)
        self.entry_min_delay.insert(0, str(action.min_delay))
        self.entry_max_delay.delete(0, tk.END)
        self.entry_max_delay.insert(0, str(action.max_delay))
        self.cursor_back_var.set(action.cursor_back)
        self.entry_repeat.delete(0, tk.END)
        self.entry_repeat.insert(0, str(action.repeat))
        self.entry_comment.delete(0, tk.END)
        self.entry_comment.insert(0, action.comment)

    def _clear_form(self):
        self.entry_x.delete(0, tk.END)
        self.entry_x.insert(0, "0.0")
        self.entry_y.delete(0, tk.END)
        self.entry_y.insert(0, "0.0")
        self.combo_action.current(0)
        self.entry_min_delay.delete(0, tk.END)
        self.entry_min_delay.insert(0, "100")
        self.entry_max_delay.delete(0, tk.END)
        self.entry_max_delay.insert(0, "100")
        self.cursor_back_var.set(False)
        self.entry_repeat.delete(0, tk.END)
        self.entry_repeat.insert(0, "1")
        self.entry_comment.delete(0, tk.END)
        self._editing_index = -1
        self.btn_update.configure(state=tk.DISABLED)

    # ── 刷新表格 ──

    def _refresh_tree(self):
        self.tree.delete(*self.tree.get_children())
        for i, action in enumerate(self.clicker.actions):
            name = ActionType.display_name(action.action_type)
            back = "Yes" if action.cursor_back else "No"
            values = (
                i + 1, name,
                f"{action.x:.1f}", f"{action.y:.1f}",
                back,
                action.min_delay, action.max_delay,
                action.repeat, action.comment
            )
            tag = "stripe" if i % 2 == 1 else ""
            self.tree.insert("", tk.END, values=values, tags=(tag,))

        self.tree.tag_configure("stripe", background=COLORS["table_stripe"])

    # ── 事件处理 ──

    def _on_add(self):
        action = self._read_form()
        if action:
            self.clicker.add_action(action)
            self._refresh_tree()
            self._clear_form()

    def _on_update(self):
        if self._editing_index < 0:
            return
        action = self._read_form()
        if action and 0 <= self._editing_index < len(self.clicker.actions):
            self.clicker.actions[self._editing_index] = action
            self._refresh_tree()
            self._clear_form()

    def _on_delete(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        self.clicker.remove_action(idx)
        self._refresh_tree()
        self._clear_form()

    def _on_delete_all(self):
        if not self.clicker.actions:
            return
        if messagebox.askyesno("Confirm", "确定要删除所有动作吗？"):
            self.clicker.clear_actions()
            self._refresh_tree()
            self._clear_form()

    def _on_move_up(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        if self.clicker.move_up(idx):
            self._refresh_tree()
            # 重新选中
            children = self.tree.get_children()
            if idx - 1 < len(children):
                self.tree.selection_set(children[idx - 1])

    def _on_move_down(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        if self.clicker.move_down(idx):
            self._refresh_tree()
            children = self.tree.get_children()
            if idx + 1 < len(children):
                self.tree.selection_set(children[idx + 1])

    def _on_tree_select(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        if 0 <= idx < len(self.clicker.actions):
            self._editing_index = idx
            self._fill_form(self.clicker.actions[idx])
            self.btn_update.configure(state=tk.NORMAL)

    def _on_tree_double_click(self, event=None):
        """双击进入编辑模式"""
        self._on_tree_select(event)

    def _on_pick_and_add(self):
        """Pick & Add: 倒计时 3 秒后捕获鼠标位置并添加"""
        self.btn_pick.configure(state=tk.DISABLED)
        self._pick_countdown(3)

    def _pick_countdown(self, remaining):
        if remaining > 0:
            self.btn_pick.configure(text=f"🎯 {remaining}...")
            self.status_label.configure(text=f"🎯 请将鼠标移到目标位置... {remaining}s",
                                         bg="#FFF3E0", fg=COLORS["warning"])
            self._pick_timer_id = self.root.after(1000, self._pick_countdown, remaining - 1)
        else:
            # 捕获坐标
            x, y = get_mouse_position()
            self.entry_x.delete(0, tk.END)
            self.entry_x.insert(0, f"{x:.1f}")
            self.entry_y.delete(0, tk.END)
            self.entry_y.insert(0, f"{y:.1f}")

            # 自动添加
            action = self._read_form()
            if action:
                self.clicker.add_action(action)
                self._refresh_tree()

            self.btn_pick.configure(text="🎯 Pick & Add", state=tk.NORMAL)
            self.status_label.configure(text=f"✅ 已捕获坐标: ({x:.1f}, {y:.1f})",
                                         bg=COLORS["stopped_bg"],
                                         fg=COLORS["success"])

    def _on_show_position(self):
        """Show: 将鼠标移到输入的坐标位置"""
        try:
            x = float(self.entry_x.get())
            y = float(self.entry_y.get())
            move_mouse(x, y)
            self.status_label.configure(text=f"👆 Mouse moved to ({x:.1f}, {y:.1f})")
        except ValueError:
            messagebox.showerror("Error", "请输入有效坐标")

    def _on_start_stop(self):
        if self.clicker.is_running:
            self.clicker.stop()
        else:
            # 读取 script repeat count
            try:
                count = int(self.entry_script_repeat.get())
                self.clicker.script_repeat_count = max(0, count)
            except ValueError:
                self.clicker.script_repeat_count = 0

            self.clicker.run()

    def _on_save(self):
        filepath = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialfile="script.json",
        )
        if filepath:
            try:
                # 同步 script repeat count
                try:
                    self.clicker.script_repeat_count = max(0, int(self.entry_script_repeat.get()))
                except ValueError:
                    pass
                self.clicker.save(filepath)
                self.status_label.configure(text=f"💾 Saved to {os.path.basename(filepath)}")
            except Exception as e:
                messagebox.showerror("Save Error", str(e))

    def _on_load(self):
        filepath = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if filepath:
            try:
                self.clicker.load(filepath)
                self._refresh_tree()
                # 更新 script repeat
                self.entry_script_repeat.delete(0, tk.END)
                self.entry_script_repeat.insert(0, str(self.clicker.script_repeat_count))
                self._clear_form()
                self.status_label.configure(
                    text=f"📂 Loaded {os.path.basename(filepath)} ({len(self.clicker.actions)} actions)")
            except Exception as e:
                messagebox.showerror("Load Error", str(e))

    # ── 全局热键 ──

    def _setup_hotkey(self):
        if not HAS_PYNPUT:
            return

        def on_press(key):
            try:
                if key == keyboard.Key.f6:
                    # 在主线程中执行
                    self.root.after(0, self._on_start_stop)
            except Exception:
                pass

        self._hotkey_listener = keyboard.Listener(on_press=on_press)
        self._hotkey_listener.daemon = True
        self._hotkey_listener.start()

    # ── 退出 ──

    def _on_quit(self):
        self.clicker.stop()
        if self._hotkey_listener:
            self._hotkey_listener.stop()
        if self._pick_timer_id:
            self.root.after_cancel(self._pick_timer_id)
        self.root.destroy()


# ─────────────────────────────────────────────
# 入口
# ─────────────────────────────────────────────

def main():
    root = tk.Tk()
    app = AutoClickerApp(root)
    
    # 支持命令行加载配置文件
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
        if os.path.exists(config_path):
            try:
                app.clicker.load(config_path)
                app._refresh_tree()
                # 更新 script repeat
                app.entry_script_repeat.delete(0, tk.END)
                app.entry_script_repeat.insert(0, str(app.clicker.script_repeat_count))
                app.status_label.configure(
                    text=f"📂 Auto-loaded {os.path.basename(config_path)}")
            except Exception as e:
                messagebox.showerror("Load Error", f"自动加载配置文件失败: {e}")
        else:
            print(f"⚠️ 配置文件不存在: {config_path}")
            
    root.mainloop()


if __name__ == "__main__":
    main()
