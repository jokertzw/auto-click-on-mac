# macOS Auto Mouse Click

[中文](#中文) | [English](#english)

---

## 中文

由于发现 macOS 平台上缺乏好用、完全免费且简单的连点器工具，因此开发了这个项目。它是一个轻量级、基于 Python 的 macOS 原生自动点击工具，支持图形界面 (GUI) 和命令行 (CLI) 操作。

### ✨ 功能特性

- **多点击类型**：支持左、右、中键点击，双击以及组合修饰键（Cmd/Shift/Ctrl/Alt）。
- **坐标捕获**：提供 Pick & Add 模式，3秒倒计时自动获取当前鼠标坐标。
- **预览功能**：支持 Show 按钮，点击即可让鼠标模拟移动到坐标位置进行预览。
- **自定义设置**：支持随机延迟（Min/Max Delay）、光标执行后回位、单动作重复以及脚本全局循环。
- **全局热键**：按 **F6** 键可一键开始或停止执行。
- **脚本保存**：支持将动作序列保存为 JSON 文件，方便二次加载。

### 🚀 快速启动

1. **环境准备**：
   ```bash
   pip install pyobjc-framework-Quartz pynput
   ```
2. **运行应用**：
   ```bash
   python3 auto_clicker_gui.py
   ```

### 📦 打包应用
若想将其打包成 macOS 原生 `.app` 程序：
```bash
pip install pyinstaller
pyinstaller --windowed --name "Auto Mouse Click" --onedir --noconfirm --add-data "auto_clicker.py:." --hidden-import pynput --hidden-import pynput.keyboard --hidden-import pynput.keyboard._darwin --hidden-import pynput._util.darwin --osx-bundle-identifier com.autoclicker.mac auto_clicker_gui.py
```

### ⚠️ 重要提醒
模拟鼠标操作需要“辅助功能”权限。请在 **系统设置 -> 隐私与安全 -> 辅助功能** 中授予你的终端（如 Terminal/iTerm2）或打包好的应用相应权限。

---

## English

This project was created after finding a lack of convenient, completely free, and simple auto-clicker tools for macOS. It is a lightweight, Python-based native automation tool for macOS that supports both GUI and CLI interfaces.

### ✨ Features

- **Multiple Click Types**: Supports left, right, middle clicks, double clicks, and modifier keys (Cmd/Shift/Ctrl/Alt).
- **Coordinate Capture**: "Pick & Add" mode with a 3-second countdown to automatically capture mouse coordinates.
- **Position Preview**: "Show" button to instantly move the mouse to the target position for verification.
- **Customizable**: Random delay (Min/Max), cursor-back after execution, per-action repeats, and global script loops.
- **Global Hotkey**: Press **F6** to start or stop the execution instantly.
- **Script Management**: Save/Load your action sequences in JSON format.

### 🚀 Quick Start

1. **Install Dependencies**:
   ```bash
   pip install pyobjc-framework-Quartz pynput
   ```
2. **Run Application**:
   ```bash
   python3 auto_clicker_gui.py
   ```

### 📦 Packaging
To bundle it as a standalone macOS `.app`:
```bash
pip install pyinstaller
pyinstaller --windowed --name "Auto Mouse Click" --onedir --noconfirm --add-data "auto_clicker.py:." --hidden-import pynput --hidden-import pynput.keyboard --hidden-import pynput.keyboard._darwin --hidden-import pynput._util.darwin --osx-bundle-identifier com.autoclicker.mac auto_clicker_gui.py
```

### ⚠️ Accessibility Permissions
Simulating mouse events requires "Accessibility" permissions. Please grant permission to your terminal (e.g., Terminal, iTerm2) or the built app in **System Settings -> Privacy & Security -> Accessibility**.

---

## 📄 License
[MIT License](LICENSE)
