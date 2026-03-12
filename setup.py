"""
py2app 打包配置
用法: python3 setup.py py2app
"""

from setuptools import setup

APP = ["auto_clicker_gui.py"]
DATA_FILES = []

OPTIONS = {
    "argv_emulation": False,
    "iconfile": None,  # 可替换为自定义 .icns 图标
    "includes": [
        "auto_clicker",
        "pynput",
        "pynput.keyboard",
        "pynput.keyboard._darwin",
        "pynput._util",
        "pynput._util.darwin",
    ],
    "frameworks": [],
    "plist": {
        "CFBundleName": "Auto Mouse Click",
        "CFBundleDisplayName": "Auto Mouse Click",
        "CFBundleIdentifier": "com.autoclicker.mac",
        "CFBundleVersion": "1.0.0",
        "CFBundleShortVersionString": "1.0.0",
        "NSHumanReadableCopyright": "Auto Mouse Click for macOS",
        "LSMinimumSystemVersion": "10.15",
        "NSAppleEventsUsageDescription": "Auto Mouse Click needs accessibility access to simulate mouse events.",
    },
}

setup(
    app=APP,
    name="Auto Mouse Click",
    data_files=DATA_FILES,
    options={"py2app": OPTIONS},
)
