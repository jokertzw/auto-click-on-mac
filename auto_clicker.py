#!/usr/bin/env python3
"""
macOS Auto Clicker - 命令行版本
基于 MurGaa Auto Mouse Click 功能开发的 Python 连点器

使用前请在 系统设置 → 隐私与安全 → 辅助功能 中授权终端/Python
"""

import json
import os
import random
import sys
import threading
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional

# macOS 原生框架
import Quartz
from Quartz import (
    CGEventCreateMouseEvent,
    CGEventPost,
    CGEventSetFlags,
    CGEventSetIntegerValueField,
    kCGEventLeftMouseDown,
    kCGEventLeftMouseUp,
    kCGEventRightMouseDown,
    kCGEventRightMouseUp,
    kCGEventOtherMouseDown,
    kCGEventOtherMouseUp,
    kCGEventMouseMoved,
    kCGEventLeftMouseDragged,
    kCGHIDEventTap,
    kCGMouseButtonLeft,
    kCGMouseButtonRight,
    kCGMouseButtonCenter,
    kCGEventFlagMaskShift,
    kCGEventFlagMaskControl,
    kCGEventFlagMaskAlternate,
    kCGEventFlagMaskCommand,
    kCGMouseEventClickState,
)
from Quartz import CGEventGetLocation, CGEventCreate

# pynput 用于全局热键
try:
    from pynput import keyboard
    HAS_PYNPUT = True
except ImportError:
    HAS_PYNPUT = False
    print("⚠️  未安装 pynput，全局热键功能不可用。安装: pip install pynput")


# ─────────────────────────────────────────────
# 枚举：动作类型
# ─────────────────────────────────────────────

class ActionType(Enum):
    LEFT_CLICK = "left_click"
    RIGHT_CLICK = "right_click"
    MIDDLE_CLICK = "middle_click"
    DOUBLE_CLICK = "double_click"
    COMMAND_CLICK = "command_click"
    SHIFT_CLICK = "shift_click"
    CTRL_CLICK = "ctrl_click"
    ALT_CLICK = "alt_click"
    MOVE = "move"

    @classmethod
    def display_name(cls, action_type):
        names = {
            cls.LEFT_CLICK: "Left Click",
            cls.RIGHT_CLICK: "Right Click",
            cls.MIDDLE_CLICK: "Middle Click",
            cls.DOUBLE_CLICK: "Double Left",
            cls.COMMAND_CLICK: "Command Click",
            cls.SHIFT_CLICK: "Shift + Left Click",
            cls.CTRL_CLICK: "Control + Left Click",
            cls.ALT_CLICK: "Alt + Left Click",
            cls.MOVE: "Move Mouse",
        }
        return names.get(action_type, action_type.value)

    @classmethod
    def from_index(cls, index: int):
        types = list(cls)
        if 0 <= index < len(types):
            return types[index]
        return None


# ─────────────────────────────────────────────
# 数据类：单个点击动作
# ─────────────────────────────────────────────

@dataclass
class ClickAction:
    x: float
    y: float
    action_type: ActionType = ActionType.LEFT_CLICK
    min_delay: int = 100       # 毫秒
    max_delay: int = 100       # 毫秒
    cursor_back: bool = False
    repeat: int = 1
    comment: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        d["action_type"] = self.action_type.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "ClickAction":
        d = d.copy()
        d["action_type"] = ActionType(d["action_type"])
        return cls(**d)

    def display_str(self, index: int) -> str:
        back = "Yes" if self.cursor_back else "No"
        name = ActionType.display_name(self.action_type)
        comment_str = f"  # {self.comment}" if self.comment else ""
        return (
            f"  {index+1:<4}{name:<18}"
            f"X={self.x:<10.1f}Y={self.y:<10.1f}"
            f"Back={back:<5} "
            f"Delay={self.min_delay}-{self.max_delay}ms  "
            f"Repeat={self.repeat}"
            f"{comment_str}"
        )


# ─────────────────────────────────────────────
# 鼠标操作（Quartz / CoreGraphics）
# ─────────────────────────────────────────────

def get_mouse_position() -> tuple[float, float]:
    """获取当前鼠标位置"""
    event = CGEventCreate(None)
    point = CGEventGetLocation(event)
    return (point.x, point.y)


def _create_mouse_event(event_type, x, y, button=kCGMouseButtonLeft):
    """创建鼠标事件"""
    point = Quartz.CGPointMake(x, y)
    return CGEventCreateMouseEvent(None, event_type, point, button)


def perform_click(x: float, y: float, action_type: ActionType):
    """在指定坐标执行点击操作"""
    point = Quartz.CGPointMake(x, y)

    if action_type == ActionType.LEFT_CLICK:
        _do_click(point, kCGEventLeftMouseDown, kCGEventLeftMouseUp, kCGMouseButtonLeft)

    elif action_type == ActionType.RIGHT_CLICK:
        _do_click(point, kCGEventRightMouseDown, kCGEventRightMouseUp, kCGMouseButtonRight)

    elif action_type == ActionType.MIDDLE_CLICK:
        _do_click(point, kCGEventOtherMouseDown, kCGEventOtherMouseUp, kCGMouseButtonCenter)

    elif action_type == ActionType.DOUBLE_CLICK:
        # 双击：两次 left click，设置 clickState
        _do_click(point, kCGEventLeftMouseDown, kCGEventLeftMouseUp, kCGMouseButtonLeft, click_state=1)
        time.sleep(0.05)
        _do_click(point, kCGEventLeftMouseDown, kCGEventLeftMouseUp, kCGMouseButtonLeft, click_state=2)

    elif action_type == ActionType.COMMAND_CLICK:
        _do_modified_click(point, kCGEventFlagMaskCommand)

    elif action_type == ActionType.SHIFT_CLICK:
        _do_modified_click(point, kCGEventFlagMaskShift)

    elif action_type == ActionType.CTRL_CLICK:
        _do_modified_click(point, kCGEventFlagMaskControl)

    elif action_type == ActionType.ALT_CLICK:
        _do_modified_click(point, kCGEventFlagMaskAlternate)

    elif action_type == ActionType.MOVE:
        event = CGEventCreateMouseEvent(None, kCGEventMouseMoved, point, kCGMouseButtonLeft)
        CGEventPost(kCGHIDEventTap, event)


def _do_click(point, down_type, up_type, button, click_state=1):
    """执行单次鼠标点击"""
    down = CGEventCreateMouseEvent(None, down_type, point, button)
    up = CGEventCreateMouseEvent(None, up_type, point, button)
    CGEventSetIntegerValueField(down, kCGMouseEventClickState, click_state)
    CGEventSetIntegerValueField(up, kCGMouseEventClickState, click_state)
    CGEventPost(kCGHIDEventTap, down)
    time.sleep(0.01)
    CGEventPost(kCGHIDEventTap, up)


def _do_modified_click(point, flag_mask):
    """执行带修饰键的点击"""
    down = CGEventCreateMouseEvent(None, kCGEventLeftMouseDown, point, kCGMouseButtonLeft)
    up = CGEventCreateMouseEvent(None, kCGEventLeftMouseUp, point, kCGMouseButtonLeft)
    CGEventSetFlags(down, flag_mask)
    CGEventSetFlags(up, flag_mask)
    CGEventPost(kCGHIDEventTap, down)
    time.sleep(0.01)
    CGEventPost(kCGHIDEventTap, up)


def move_mouse(x: float, y: float):
    """移动鼠标到指定位置"""
    point = Quartz.CGPointMake(x, y)
    event = CGEventCreateMouseEvent(None, kCGEventMouseMoved, point, kCGMouseButtonLeft)
    CGEventPost(kCGHIDEventTap, event)


# ─────────────────────────────────────────────
# AutoClicker 引擎
# ─────────────────────────────────────────────

class AutoClicker:
    def __init__(self):
        self.actions: list[ClickAction] = []
        self.script_repeat_count: int = 0   # 0 = 无限循环
        self._stop_event = threading.Event()
        self._running = False
        self._thread: Optional[threading.Thread] = None

    @property
    def is_running(self) -> bool:
        return self._running

    # ── 动作管理 ──

    def add_action(self, action: ClickAction):
        self.actions.append(action)

    def remove_action(self, index: int) -> bool:
        if 0 <= index < len(self.actions):
            self.actions.pop(index)
            return True
        return False

    def move_up(self, index: int) -> bool:
        if 1 <= index < len(self.actions):
            self.actions[index], self.actions[index - 1] = (
                self.actions[index - 1], self.actions[index]
            )
            return True
        return False

    def move_down(self, index: int) -> bool:
        if 0 <= index < len(self.actions) - 1:
            self.actions[index], self.actions[index + 1] = (
                self.actions[index + 1], self.actions[index]
            )
            return True
        return False

    def clear_actions(self):
        self.actions.clear()

    # ── 执行控制 ──

    def run(self):
        """在后台线程启动执行"""
        if self._running:
            print("⚠️  已在运行中")
            return
        if not self.actions:
            print("⚠️  动作列表为空，请先添加动作")
            return

        self._stop_event.clear()
        self._running = True
        self._thread = threading.Thread(target=self._execute, daemon=True)
        self._thread.start()
        print(f"▶️  开始执行（循环次数: {'无限' if self.script_repeat_count == 0 else self.script_repeat_count}）")
        print("   按 F6 或输入 stop 停止")

    def stop(self):
        """停止执行"""
        if not self._running:
            return
        self._stop_event.set()
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        print("⏹️  已停止执行")

    def _execute(self):
        """执行循环（在后台线程中运行）"""
        iteration = 0
        try:
            while not self._stop_event.is_set():
                iteration += 1
                if self.script_repeat_count > 0 and iteration > self.script_repeat_count:
                    break

                print(f"\n--- 第 {iteration} 轮 ---")
                for i, action in enumerate(self.actions):
                    if self._stop_event.is_set():
                        break

                    # 执行动作 repeat 次
                    for r in range(action.repeat):
                        if self._stop_event.is_set():
                            break

                        # 记录原始位置（如果需要 cursor_back）
                        original_pos = None
                        if action.cursor_back:
                            original_pos = get_mouse_position()

                        # 执行点击
                        name = ActionType.display_name(action.action_type)
                        repeat_info = f" ({r+1}/{action.repeat})" if action.repeat > 1 else ""
                        print(f"  #{i+1} {name} @ ({action.x:.1f}, {action.y:.1f}){repeat_info}")
                        perform_click(action.x, action.y, action.action_type)

                        # 如果需要回到原位
                        if action.cursor_back and original_pos:
                            time.sleep(0.05)
                            move_mouse(original_pos[0], original_pos[1])

                        # 随机延迟
                        delay_ms = random.randint(action.min_delay, action.max_delay)
                        delay_s = delay_ms / 1000.0

                        # 使用可中断的等待
                        if self._stop_event.wait(timeout=delay_s):
                            break

        except Exception as e:
            print(f"❌ 执行出错: {e}")
        finally:
            self._running = False
            print("\n✅ 执行完毕")

    # ── 保存 / 加载 ──

    def save(self, filepath: str):
        data = {
            "script_repeat_count": self.script_repeat_count,
            "actions": [a.to_dict() for a in self.actions],
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"💾 已保存到 {filepath}")

    def load(self, filepath: str):
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.script_repeat_count = data.get("script_repeat_count", 0)
        self.actions = [ClickAction.from_dict(a) for a in data.get("actions", [])]
        print(f"📂 已加载 {filepath}，共 {len(self.actions)} 个动作")

    # ── 显示 ──

    def list_actions(self):
        if not self.actions:
            print("  （空）")
            return
        print(f"  {'#':<4}{'Action':<18}{'X':<11}{'Y':<11}{'Back':<6}{'Delay':<16}{'Repeat'}")
        print(f"  {'─'*80}")
        for i, action in enumerate(self.actions):
            print(action.display_str(i))
        print(f"\n  脚本循环次数: {'无限' if self.script_repeat_count == 0 else self.script_repeat_count}")


# ─────────────────────────────────────────────
# 全局热键监听
# ─────────────────────────────────────────────

class HotkeyListener:
    def __init__(self, clicker: AutoClicker):
        self.clicker = clicker
        self._listener = None

    def start(self):
        if not HAS_PYNPUT:
            return

        def on_press(key):
            try:
                if key == keyboard.Key.f6:
                    if self.clicker.is_running:
                        self.clicker.stop()
                    else:
                        self.clicker.run()
            except Exception:
                pass

        self._listener = keyboard.Listener(on_press=on_press)
        self._listener.daemon = True
        self._listener.start()

    def stop(self):
        if self._listener:
            self._listener.stop()


# ─────────────────────────────────────────────
# 命令行交互界面
# ─────────────────────────────────────────────

BANNER = """
╔═══════════════════════════════════════════════╗
║       🖱️  macOS Auto Clicker (CLI)  🖱️       ║
╚═══════════════════════════════════════════════╝
"""

HELP_TEXT = """
可用命令:
  add       - 添加一个点击动作
  remove N  - 删除第 N 个动作
  clear     - 清空所有动作
  list      - 显示动作列表
  up N      - 将第 N 个动作上移
  down N    - 将第 N 个动作下移
  repeat N  - 设置脚本循环次数 (0=无限)
  pos       - 获取当前鼠标位置 (3秒后捕获)
  run       - 开始执行
  stop      - 停止执行
  save FILE - 保存脚本到文件
  load FILE - 从文件加载脚本
  help      - 显示此帮助
  quit      - 退出
"""


def print_action_types():
    """显示可选的动作类型列表"""
    print("  可选动作类型:")
    for i, at in enumerate(ActionType):
        print(f"    {i}: {ActionType.display_name(at)}")


def input_action() -> Optional[ClickAction]:
    """交互式输入一个动作"""
    print("\n--- 添加新动作 ---")

    # 选择动作类型
    print_action_types()
    try:
        type_idx = int(input("  动作类型 [0=Left Click]: ").strip() or "0")
        action_type = ActionType.from_index(type_idx)
        if action_type is None:
            print("❌ 无效的动作类型")
            return None
    except ValueError:
        print("❌ 请输入数字")
        return None

    # 坐标输入方式
    print("  输入坐标方式:")
    print("    1: 手动输入 X Y")
    print("    2: 3秒后自动捕获鼠标位置")
    method = input("  选择 [1]: ").strip() or "1"

    if method == "2":
        print("  🎯 请在 3 秒内将鼠标移到目标位置...")
        for i in range(3, 0, -1):
            print(f"     {i}...")
            time.sleep(1)
        x, y = get_mouse_position()
        print(f"  ✅ 捕获坐标: ({x:.1f}, {y:.1f})")
    else:
        try:
            x = float(input("  X 坐标: ").strip())
            y = float(input("  Y 坐标: ").strip())
        except ValueError:
            print("❌ 请输入有效数字")
            return None

    # 延迟
    try:
        min_delay = int(input("  最小延迟 (ms) [100]: ").strip() or "100")
        max_delay = int(input("  最大延迟 (ms) [100]: ").strip() or "100")
        if max_delay < min_delay:
            max_delay = min_delay
    except ValueError:
        min_delay = max_delay = 100

    # Cursor Back
    cb = input("  执行后光标回原位? (y/n) [n]: ").strip().lower()
    cursor_back = cb in ("y", "yes")

    # 重复次数
    try:
        repeat = int(input("  重复次数 [1]: ").strip() or "1")
        repeat = max(1, repeat)
    except ValueError:
        repeat = 1

    # 备注
    comment = input("  备注 (可选): ").strip()

    action = ClickAction(
        x=x, y=y,
        action_type=action_type,
        min_delay=min_delay,
        max_delay=max_delay,
        cursor_back=cursor_back,
        repeat=repeat,
        comment=comment,
    )
    print(f"  ✅ 已添加: {ActionType.display_name(action_type)} @ ({x:.1f}, {y:.1f})")
    return action


def main():
    print(BANNER)

    clicker = AutoClicker()
    
    # 支持命令行加载配置文件
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
        if os.path.exists(config_path):
            try:
                clicker.load(config_path)
            except Exception as e:
                print(f"❌ 自动加载配置文件失败: {e}")
        else:
            print(f"⚠️ 配置文件不存在: {config_path}")

    hotkey = HotkeyListener(clicker)
    hotkey.start()

    if HAS_PYNPUT:
        print("  🎹 全局热键 F6: 开始/停止执行")
    print(HELP_TEXT)

    while True:
        try:
            raw = input("\n🖱️ > ").strip()
            if not raw:
                continue

            parts = raw.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""

            if cmd == "quit" or cmd == "exit" or cmd == "q":
                clicker.stop()
                hotkey.stop()
                print("👋 再见！")
                break

            elif cmd == "help" or cmd == "h":
                print(HELP_TEXT)

            elif cmd == "add" or cmd == "a":
                action = input_action()
                if action:
                    clicker.add_action(action)

            elif cmd == "remove" or cmd == "rm" or cmd == "delete":
                try:
                    idx = int(arg) - 1
                    if clicker.remove_action(idx):
                        print(f"  ✅ 已删除第 {idx+1} 个动作")
                    else:
                        print(f"  ❌ 无效编号: {arg}")
                except ValueError:
                    print("  用法: remove <编号>")

            elif cmd == "clear":
                clicker.clear_actions()
                print("  ✅ 已清空所有动作")

            elif cmd == "list" or cmd == "ls" or cmd == "l":
                print("\n📋 动作列表:")
                clicker.list_actions()

            elif cmd == "up":
                try:
                    idx = int(arg) - 1
                    if clicker.move_up(idx):
                        print(f"  ✅ 已将第 {idx+1} 个动作上移")
                    else:
                        print(f"  ❌ 无法上移: {arg}")
                except ValueError:
                    print("  用法: up <编号>")

            elif cmd == "down":
                try:
                    idx = int(arg) - 1
                    if clicker.move_down(idx):
                        print(f"  ✅ 已将第 {idx+1} 个动作下移")
                    else:
                        print(f"  ❌ 无法下移: {arg}")
                except ValueError:
                    print("  用法: down <编号>")

            elif cmd == "repeat":
                try:
                    count = int(arg)
                    clicker.script_repeat_count = max(0, count)
                    label = "无限" if count == 0 else str(count)
                    print(f"  ✅ 脚本循环次数设为: {label}")
                except ValueError:
                    print("  用法: repeat <次数> (0=无限)")

            elif cmd == "pos" or cmd == "p":
                print("  🎯 请在 3 秒内将鼠标移到目标位置...")
                for i in range(3, 0, -1):
                    print(f"     {i}...")
                    time.sleep(1)
                x, y = get_mouse_position()
                print(f"  ✅ 当前鼠标位置: ({x:.1f}, {y:.1f})")

            elif cmd == "run" or cmd == "start":
                clicker.run()

            elif cmd == "stop":
                clicker.stop()

            elif cmd == "save":
                if not arg:
                    arg = "script.json"
                clicker.save(arg)

            elif cmd == "load":
                if not arg:
                    arg = "script.json"
                try:
                    clicker.load(arg)
                except FileNotFoundError:
                    print(f"  ❌ 文件不存在: {arg}")
                except json.JSONDecodeError:
                    print(f"  ❌ 文件格式错误: {arg}")

            else:
                print(f"  ❌ 未知命令: {cmd}，输入 help 查看帮助")

        except KeyboardInterrupt:
            print("\n")
            clicker.stop()
            hotkey.stop()
            print("👋 再见！")
            break
        except EOFError:
            clicker.stop()
            hotkey.stop()
            break


if __name__ == "__main__":
    main()
