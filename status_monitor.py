"""
状态监控核心模块 —— 轮询 Claude Code hook 写入的状态文件。
"""

import json
import os
from dataclasses import dataclass
from typing import Optional, Callable, Dict
from threading import Thread, Lock, Event

STATUS_FILE_NAME = "cc_traffic_light_status.json"


@dataclass
class ProjectStatus:
    project_path: str
    project_name: str
    status: str
    timestamp: Optional[str] = None

    @classmethod
    def unknown(cls, project_path: str, project_name: str):
        return cls(project_path=project_path, project_name=project_name, status="unknown")


class StatusMonitor:
    def __init__(self, poll_interval: float = 0.5):
        self._poll_interval = poll_interval
        self._projects: Dict[str, ProjectStatus] = {}
        self._callbacks: list[Callable[[ProjectStatus], None]] = []
        self._lock = Lock()
        self._stop_event = Event()
        self._thread: Optional[Thread] = None

    def add_project(self, project_path: str) -> None:
        project_path = os.path.abspath(project_path)
        if project_path in self._projects:
            return
        name = os.path.basename(project_path)
        with self._lock:
            self._projects[project_path] = ProjectStatus.unknown(project_path, name)

    def remove_project(self, project_path: str) -> None:
        project_path = os.path.abspath(project_path)
        with self._lock:
            self._projects.pop(project_path, None)

    def get_projects(self) -> list[ProjectStatus]:
        with self._lock:
            return list(self._projects.values())

    def get_overall_status(self) -> str:
        with self._lock:
            statuses = {p.status for p in self._projects.values()}
        if "yellow" in statuses:
            return "yellow"
        if "green" in statuses:
            return "green"
        if "red" in statuses:
            return "red"
        return "unknown"

    def on_status_change(self, callback: Callable[[ProjectStatus], None]) -> None:
        self._callbacks.append(callback)

    def _read_status_file(self, project_path: str) -> Optional[dict]:
        status_path = os.path.join(project_path, ".claude", STATUS_FILE_NAME)
        if not os.path.exists(status_path):
            return None
        try:
            with open(status_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return None

    def _poll_once(self) -> None:
        with self._lock:
            items = list(self._projects.items())
        for project_path, current in items:
            data = self._read_status_file(project_path)
            if data is None:
                new_status, timestamp = "unknown", None
            else:
                new_status = data.get("status", "unknown")
                timestamp = data.get("timestamp")
            if new_status != current.status or timestamp != current.timestamp:
                updated = ProjectStatus(
                    project_path=project_path,
                    project_name=current.project_name,
                    status=new_status,
                    timestamp=timestamp,
                )
                with self._lock:
                    self._projects[project_path] = updated
                self._notify(updated)

    def _notify(self, status: ProjectStatus) -> None:
        for cb in self._callbacks:
            try:
                cb(status)
            except Exception:
                pass

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self._poll_once()
            self._stop_event.wait(self._poll_interval)

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop_event.clear()
        self._thread = Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
