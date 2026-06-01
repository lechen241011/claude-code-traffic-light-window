#!/usr/bin/env python3
"""
构建脚本 —— 使用 PyInstaller 打包为 Windows 单文件 .exe

用法:
    python build.py          # 构建 .exe
    python build.py --clean  # 清理构建文件
"""

import argparse
import os
import shutil
import subprocess
import sys

APP_NAME = "cc-traffic-light"
ENTRY_SCRIPT = "traffic_light.py"
ICON_FILE = None
OUTPUT_DIR = "dist"


def check_dependencies():
    print("[1/4] 检查依赖...")
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("缺少 PyInstaller，正在安装...")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "pyinstaller",
             "--break-system-packages"]
        )
    # 无需 pystray / Pillow，tkinter 是 Python 自带的
    print("   依赖检查完成")


def clean():
    print("[2/4] 清理旧构建...")
    import glob as g
    for pattern in ["build", "*.spec", "__pycache__"]:
        for item in g.glob(pattern):
            if os.path.isfile(item):
                os.remove(item)
            elif os.path.isdir(item):
                shutil.rmtree(item)
    if os.path.isdir("dist"):
        for item in os.listdir("dist"):
            if APP_NAME in item:
                path = os.path.join("dist", item)
                if os.path.isfile(path):
                    os.remove(path)
                elif os.path.isdir(path):
                    shutil.rmtree(path)
    for root, dirs, files in os.walk("."):
        if "__pycache__" in dirs:
            shutil.rmtree(os.path.join(root, "__pycache__"))
    print("   清理完成")


def build():
    print(f"[3/4] 构建 {APP_NAME}.exe ...")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--noconsole",
        "--name", APP_NAME,
        "--hidden-import", "tkinter",
        "--clean",
    ]
    if ICON_FILE and os.path.exists(ICON_FILE):
        cmd.extend(["--icon", ICON_FILE])
    cmd.append(ENTRY_SCRIPT)

    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError as e:
        print(f"\n构建失败: {e}")
        sys.exit(1)
    print("   构建完成")


def verify():
    print("[4/4] 验证构建产物...")
    exe_path = os.path.join(OUTPUT_DIR, f"{APP_NAME}.exe")
    if os.path.exists(exe_path):
        size_mb = os.path.getsize(exe_path) / (1024 * 1024)
        print(f"   {exe_path}  ({size_mb:.1f} MB)")
    else:
        print(f"   未找到 {exe_path}")
        if os.path.isdir(OUTPUT_DIR):
            for f in os.listdir(OUTPUT_DIR):
                if f.endswith(".exe"):
                    path = os.path.join(OUTPUT_DIR, f)
                    size_mb = os.path.getsize(path) / (1024 * 1024)
                    print(f"   找到: {path} ({size_mb:.1f} MB)")


def main():
    parser = argparse.ArgumentParser(description="构建 Windows .exe")
    parser.add_argument("--clean", action="store_true", help="仅清理构建文件")
    args = parser.parse_args()

    if args.clean:
        clean()
        return

    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    check_dependencies()
    clean()
    build()
    verify()

    print(f"\n{'='*50}")
    print(f"构建完成！可执行文件位于 dist/{APP_NAME}.exe")
    print(f"运行: dist/{APP_NAME}.exe")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
