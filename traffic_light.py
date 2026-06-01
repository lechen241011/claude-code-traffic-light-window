#!/usr/bin/env python3
"""
Claude Code Traffic Light — Windows 版
系统托盘红绿灯状态监控工具

红灯常亮 = 会话进行中（Claude 正在工作）
黄灯闪烁 = 等待确认（需要用户权限）
绿灯常亮 = 会话结束 / 空闲
"""

import argparse
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.messagebox as tkmb
from pathlib import Path
from typing import Optional

from status_monitor import StatusMonitor, ProjectStatus
from hook_manager import HookManager

# ── 配置 ──────────────────────────────────────────────

APP_NAME = "Claude Code Traffic Light"
APP_ID = "cc-traffic-light"
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_ID)
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")


# ── 桌面悬浮窗 ──────────────────────────────────────────

class FloatingLight:
    """桌面悬浮红绿灯窗口（基于 tkinter）—— 三灯路口样式"""

    # ── 配色 ────────────────────────────────────────
    RED = "#ef4444"
    YELLOW = "#eab308"
    GREEN = "#22c55e"
    DIM_RED = "#3d1111"
    DIM_YELLOW = "#3b2d00"
    DIM_GREEN = "#083118"
    YELLOW_DIM = "#644605"       # 黄灯闪烁熄灭时的中间亮度
    BODY_COLOR = "#2d2d2d"

    BLINK_INTERVAL = 500
    TRANSPARENT_COLOR = "#010101"
    WINDOW_W = 56
    WINDOW_H = 148

    # 三灯圆心 Y 坐标
    LIGHT_Y = {"red": 28, "yellow": 74, "green": 120}
    LIGHT_R = 18  # 灯光半径

    def __init__(self, config: dict, callbacks: dict):
        self._config = config
        self._callbacks = callbacks
        self._root: Optional[tk.Tk] = None
        self._canvas: Optional[tk.Canvas] = None
        self._ids: dict[str, int] = {}        # "red"|"yellow"|"green" → canvas oval id
        self._blink_after_id: Optional[str] = None
        self._blink_on = True
        self._current_status = "unknown"
        self._destroyed = False
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._create_window()

    def _create_window(self) -> None:
        self._root = tk.Tk()
        self._root.withdraw()

        self._root.overrideredirect(True)
        self._root.attributes("-topmost", True)
        self._root.attributes("-transparentcolor", self.TRANSPARENT_COLOR)
        self._root.configure(bg=self.TRANSPARENT_COLOR)

        self._canvas = tk.Canvas(
            self._root,
            width=self.WINDOW_W,
            height=self.WINDOW_H,
            bg=self.TRANSPARENT_COLOR,
            highlightthickness=0,
        )
        self._canvas.pack()

        # ── 灯体背景（圆角矩形） ────────────────────
        self._canvas.create_rectangle(
            4, 4, self.WINDOW_W - 4, self.WINDOW_H - 4,
            fill=self.BODY_COLOR,
            outline="#1a1a1a",
            width=1,
        )

        # ── 三盏灯（纯色，无高光）─────────────────
        r = self.LIGHT_R
        for name in ("red", "yellow", "green"):
            cy = self.LIGHT_Y[name]
            oid = self._canvas.create_oval(
                28 - r, cy - r, 28 + r, cy + r,
                fill=self.DIM_RED if name == "red" else
                     self.DIM_YELLOW if name == "yellow" else self.DIM_GREEN,
                outline="#222222",
                width=0,
            )
            self._ids[name] = oid

        # ── 事件绑定 ───────────────────────────────
        self._canvas.bind("<Button-1>", self._on_drag_start)
        self._canvas.bind("<B1-Motion>", self._on_drag_move)
        self._canvas.bind("<ButtonRelease-1>", self._on_drag_end)
        self._canvas.bind("<Button-3>", self._on_right_click)

        # ── 初始位置 ───────────────────────────────
        wx = self._config.get("window_x")
        wy = self._config.get("window_y")
        if wx is not None and wy is not None:
            wx = max(0, min(wx, self._root.winfo_screenwidth() - self.WINDOW_W))
            wy = max(0, min(wy, self._root.winfo_screenheight() - self.WINDOW_H))
        else:
            wx = self._root.winfo_screenwidth() - self.WINDOW_W - 24
            wy = 40
        self._root.geometry(f"{self.WINDOW_W}x{self.WINDOW_H}+{wx}+{wy}")

        self._update_lights()
        self._root.deiconify()

    # ── 拖拽 ────────────────────────────────────────

    def _on_drag_start(self, event: tk.Event) -> None:
        self._drag_start_x = event.x
        self._drag_start_y = event.y

    def _on_drag_move(self, event: tk.Event) -> None:
        x = self._root.winfo_x() + event.x - self._drag_start_x
        y = self._root.winfo_y() + event.y - self._drag_start_y
        self._root.geometry(f"+{x}+{y}")

    def _on_drag_end(self, event: tk.Event) -> None:
        self._config["window_x"] = self._root.winfo_x()
        self._config["window_y"] = self._root.winfo_y()
        if self._callbacks.get("save_config"):
            self._callbacks["save_config"]()

    # ── 右键菜单 ────────────────────────────────────

    def _on_right_click(self, event: tk.Event) -> None:
        label_map = {
            "green": "🟢 空闲",
            "yellow": "🟡 等待确认",
            "red": "🔴 工作中",
            "unknown": "⚫ 未连接",
        }
        label = label_map.get(self._current_status, "未知")

        menu = tk.Menu(self._root, tearoff=0)
        menu.add_command(label=f"当前状态: {label}", state="disabled")
        menu.add_separator()

        projects = self._callbacks.get("get_projects", lambda: [])()
        if projects:
            for ps in projects:
                s_label = label_map.get(ps.status, "⚫ 未知")
                menu.add_command(
                    label=f"  {s_label}  {ps.project_name}",
                    state="disabled",
                )
        else:
            menu.add_command(label="  (未添加任何项目)", state="disabled")

        menu.add_separator()
        menu.add_command(
            label="添加监控项目...",
            command=self._callbacks.get("add_project", lambda: None),
        )

        hooks_menu = tk.Menu(menu, tearoff=0)
        hooks_menu.add_command(
            label="配置当前项目 Hooks",
            command=self._callbacks.get("configure_hooks", lambda: None),
        )
        hooks_menu.add_command(
            label="还原当前项目 Hooks",
            command=self._callbacks.get("restore_hooks", lambda: None),
        )
        menu.add_cascade(label="Hooks 管理", menu=hooks_menu)

        menu.add_separator()
        menu.add_command(
            label="关于",
            command=self._callbacks.get("about", lambda: None),
        )
        menu.add_command(
            label="退出",
            command=self._callbacks.get("exit_app", lambda: None),
        )

        menu.tk_popup(event.x_root, event.y_root)

    # ── 状态更新 ────────────────────────────────────

    def set_status(self, status: str) -> None:
        """设置灯色（仅限主线程调用）"""
        if self._destroyed:
            return
        self._current_status = status
        self._stop_blink()
        if status == "yellow":
            self._blink_on = True
        self._update_lights()
        if status == "yellow":
            self._start_blink()

    def schedule_update(self, status: str) -> None:
        """线程安全：从任意线程调度 UI 更新"""
        if self._destroyed or self._root is None:
            return
        try:
            self._root.after(0, self.set_status, status)
        except Exception:
            pass

    def _update_lights(self) -> None:
        """根据当前状态更新三盏灯的明暗"""
        if self._destroyed or not self._canvas:
            return
        status = self._current_status

        red_c = self.RED if status == "red" else self.DIM_RED
        green_c = self.GREEN if status == "green" else self.DIM_GREEN

        if status == "yellow":
            yellow_c = self.YELLOW if self._blink_on else self.YELLOW_DIM
        else:
            yellow_c = self.DIM_YELLOW

        try:
            self._canvas.itemconfig(self._ids["red"], fill=red_c)
            self._canvas.itemconfig(self._ids["yellow"], fill=yellow_c)
            self._canvas.itemconfig(self._ids["green"], fill=green_c)
        except Exception:
            pass

    # ── 闪烁动画 ────────────────────────────────────

    def _start_blink(self) -> None:
        def _tick() -> None:
            if self._destroyed:
                return
            self._blink_on = not self._blink_on
            self._update_lights()
            if self._current_status == "yellow":
                self._blink_after_id = self._root.after(self.BLINK_INTERVAL, _tick)

        self._blink_after_id = self._root.after(self.BLINK_INTERVAL, _tick)

    def _stop_blink(self) -> None:
        if self._blink_after_id is not None:
            try:
                self._root.after_cancel(self._blink_after_id)
            except Exception:
                pass
            self._blink_after_id = None

    # ── 生命周期 ────────────────────────────────────

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        self._stop_blink()
        if self._root:
            try:
                self._root.destroy()
            except Exception:
                pass
            self._root = None

    def run(self) -> None:
        """进入 tkinter 主循环（阻塞）"""
        if self._root:
            self._root.mainloop()


STATUS_LABELS = {
    "green": "🟢 空闲",
    "yellow": "🟡 等待确认",
    "red": "🔴 工作中",
    "unknown": "⚫ 未连接",
}


# ── 配置持久化 ────────────────────────────────────────

def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"projects": [], "auto_configure": True}


def save_config(config: dict) -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


# ── 文件夹选择器（PowerShell 版）────────────────────────

def pick_folder() -> Optional[str]:
    ps_script = (
        'Add-Type -AssemblyName System.Windows.Forms; '
        '$dialog = New-Object System.Windows.Forms.FolderBrowserDialog; '
        '$dialog.Description = "选择 Claude Code 项目目录"; '
        '$dialog.ShowNewFolderButton = $false; '
        'if ($dialog.ShowDialog() -eq "OK") { $dialog.SelectedPath } '
        'else { "" }'
    )
    try:
        creationflags = 0x08000000 if sys.platform == "win32" else 0
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=creationflags,
        )
        folder = result.stdout.strip()
        if folder and os.path.isdir(folder):
            return folder
        return None
    except Exception as e:
        print(f"[WARN] 文件夹选择失败: {e}")
        return None


# ── 主应用类 ───────────────────────────────────────────

class TrafficLightApp:
    """Windows 系统托盘红绿灯应用"""

    def __init__(self):
        self.monitor = StatusMonitor(poll_interval=0.5)
        self.hook_manager = HookManager()
        self.config = load_config()
        self._exiting = False
        self._floating_light: Optional[FloatingLight] = None
        self.monitor.on_status_change(self._on_status_changed)

    def _on_status_changed(self, status: ProjectStatus) -> None:
        if self._exiting:
            return
        if self._floating_light:
            overall = self.monitor.get_overall_status()
            self._floating_light.schedule_update(overall)

    def _menu_add_project(self):
        def do_pick():
            folder = pick_folder()
            if folder:
                self._add_project(folder)

        t = threading.Thread(target=do_pick, daemon=True)
        t.start()

    def _add_project(self, project_path: str) -> None:
        project_path = os.path.abspath(project_path)

        claude_dir = os.path.join(project_path, ".claude")
        if not os.path.isdir(claude_dir):
            os.makedirs(claude_dir, exist_ok=True)

        self.monitor.add_project(project_path)
        if project_path not in self.config["projects"]:
            self.config["projects"].append(project_path)
            save_config(self.config)

        if self.config.get("auto_configure", True):
            try:
                self.hook_manager.configure(project_path)
            except Exception as e:
                print(f"[WARN] Hooks 配置失败: {e}")

        if self._floating_light:
            overall = self.monitor.get_overall_status()
            self._floating_light.schedule_update(overall)
        print(f"[INFO] 已添加项目: {os.path.basename(project_path)}")

    def _menu_configure_hooks(self):
        projects = self.monitor.get_projects()
        if not projects:
            print("[INFO] 请先添加监控项目")
            return
        for ps in projects:
            try:
                self.hook_manager.configure(ps.project_path)
            except Exception as e:
                print(f"[WARN] hooks 配置失败 ({ps.project_name}): {e}")
        print("[INFO] Hooks 已配置")

    def _menu_restore_hooks(self):
        projects = self.monitor.get_projects()
        if not projects:
            print("[INFO] 请先添加监控项目")
            return
        for ps in projects:
            try:
                self.hook_manager.restore(ps.project_path)
            except Exception as e:
                print(f"[WARN] hooks 还原失败 ({ps.project_name}): {e}")
        print("[INFO] Hooks 已还原")

    def _menu_about(self):
        tkmb.showinfo(
            APP_NAME,
            f"{APP_NAME}\n"
            f"版本 1.1.0\n\n"
            f"基于 DemoJj/claude-code-traffic-light (Mac)\n"
            f"复刻的 Windows 桌面悬浮窗版本\n\n"
            f"红灯 = 会话进行中\n"
            f"黄灯闪烁 = 等待确认\n"
            f"绿灯 = 空闲/结束"
        )

    def _menu_exit(self):
        self._exiting = True
        self.monitor.stop()
        if self._floating_light:
            self._floating_light.destroy()

    def run(self) -> None:
        for project_path in self.config.get("projects", []):
            if os.path.isdir(project_path):
                self.monitor.add_project(project_path)
                if self.config.get("auto_configure", True):
                    try:
                        self.hook_manager.configure(project_path)
                    except Exception as e:
                        print(f"[WARN] hooks 配置失败 ({project_path}): {e}")
        self.monitor.start()

        # ── 创建桌面悬浮窗 ──────────────────────────
        self._floating_light = FloatingLight(
            config=self.config,
            callbacks={
                "save_config": lambda: save_config(self.config),
                "get_projects": lambda: self.monitor.get_projects(),
                "add_project": self._menu_add_project,
                "configure_hooks": self._menu_configure_hooks,
                "restore_hooks": self._menu_restore_hooks,
                "about": self._menu_about,
                "exit_app": self._menu_exit,
            },
        )
        self._floating_light.set_status(self.monitor.get_overall_status())

        print(f"[INFO] {APP_NAME} 已启动（桌面悬浮窗）")
        print(f"[INFO] 监控 {len(self.monitor.get_projects())} 个项目")

        self._floating_light.run()


# ── CLI 入口 ────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Claude Code Traffic Light — Windows 系统托盘红绿灯")
    parser.add_argument("--add-project", metavar="PATH", help="添加要监控的项目目录")
    parser.add_argument("--remove-project", metavar="PATH", help="移除监控的项目目录")
    parser.add_argument("--configure-hooks", metavar="PATH", help="为指定项目配置 Claude Code hooks")
    parser.add_argument("--restore-hooks", metavar="PATH", help="还原指定项目的原始 hooks 配置")
    parser.add_argument("--no-auto-configure", action="store_true", help="不自动配置 hooks")
    parser.add_argument("--list", action="store_true", help="列出当前监控的项目及状态")

    args = parser.parse_args()
    app = TrafficLightApp()

    if args.no_auto_configure:
        app.config["auto_configure"] = False
        save_config(app.config)

    if args.configure_hooks:
        path = os.path.abspath(args.configure_hooks)
        if os.path.isdir(path):
            app.hook_manager.configure(path)
            print(f"已为 {path} 配置 hooks")
        else:
            print(f"路径不存在: {path}")
        return

    if args.restore_hooks:
        path = os.path.abspath(args.restore_hooks)
        if os.path.isdir(path):
            app.hook_manager.restore(path)
            print(f"已还原 {path} 的 hooks")
        else:
            print(f"路径不存在: {path}")
        return

    if args.add_project:
        app._add_project(args.add_project)

    if args.remove_project:
        path = os.path.abspath(args.remove_project)
        app.monitor.remove_project(path)
        app.config["projects"] = [p for p in app.config.get("projects", []) if p != path]
        save_config(app.config)
        print(f"已移除项目: {path}")
        return

    if args.list:
        projects = app.monitor.get_projects()
        if not projects:
            print("未添加任何项目。")
        else:
            for ps in projects:
                print(f"  {STATUS_LABELS.get(ps.status, '?')}  {ps.project_name}  ({ps.project_path})")
        return

    try:
        app.run()
    except KeyboardInterrupt:
        app._exiting = True
        app.monitor.stop()
        print("\n[INFO] 已退出")


if __name__ == "__main__":
    main()
