"""
Hook 配置管理 —— 自动配置/还原 Claude Code hooks，备份原始 settings.json。
"""

import json
import os
import shutil
from typing import Optional

STATUS_FILE_RELATIVE = ".claude/cc_traffic_light_status.json"

PERMISSION_TOOLS = [
    "Bash", "Edit", "Write", "Read", "Glob", "Grep",
    "bash", "Task", "NotebookEdit", "WebFetch", "WebSearch",
]

HOOK_DEFINITIONS = {
    "SessionStart": "green",       # 会话启动 → 空闲
    "UserPromptSubmit": "red",     # 用户提问 → 工作中
    "Stop": "green",               # 会话结束 → 空闲
}


def _write_status_cmd(status: str, project_path: str) -> str:
    import platform
    python = "python" if platform.system() == "Windows" else "python3"
    abs_status = os.path.join(project_path, STATUS_FILE_RELATIVE).replace("\\", "\\\\")
    proj_name = os.path.basename(project_path).replace("\\", "\\\\")

    return (
        f'{python} -c '
        f'"import json,os,datetime;'
        f'p=r\'{abs_status}\';'
        f'os.makedirs(os.path.dirname(p),exist_ok=True);'
        f'json.dump('
        f'{{\\"status\\":\\"{status}\\",'
        f'\\"project\\":r\\"{proj_name}\\",'
        f'\\"timestamp\\":datetime.datetime.now().isoformat()'
        f'}},open(p,\\"w\\",encoding=\\"utf-8\\"))"'
    )


def _pre_tool_use_cmd(project_path: str) -> str:
    import platform
    python = "python" if platform.system() == "Windows" else "python3"
    tools_json = json.dumps(PERMISSION_TOOLS).replace('"', '\\"')
    abs_status = os.path.join(project_path, STATUS_FILE_RELATIVE).replace("\\", "\\\\")
    proj_name = os.path.basename(project_path).replace("\\", "\\\\")

    return (
        f'{python} -c '
        f'"import json,os,datetime,sys;'
        f'tool=sys.argv[1] if len(sys.argv)>1 else \\"\\";'
        f'tools=json.loads(\'{tools_json}\');'
        f'if tool in tools or any(t in str(tool) for t in tools):'
        f' p=r\'{abs_status}\';'
        f' os.makedirs(os.path.dirname(p),exist_ok=True);'
        f' json.dump('
        f'{{\\"status\\":\\"yellow\\",'
        f'\\"project\\":r\\"{proj_name}\\",'
        f'\\"timestamp\\":datetime.datetime.now().isoformat()'
        f'}},open(p,\\"w\\",encoding=\\"utf-8\\"))"'
    )


def _post_tool_use_cmd(project_path: str) -> str:
    import platform
    python = "python" if platform.system() == "Windows" else "python3"
    tools_json = json.dumps(PERMISSION_TOOLS).replace('"', '\\"')
    abs_status = os.path.join(project_path, STATUS_FILE_RELATIVE).replace("\\", "\\\\")
    proj_name = os.path.basename(project_path).replace("\\", "\\\\")

    return (
        f'{python} -c '
        f'"import json,os,datetime,sys;'
        f'tool=sys.argv[1] if len(sys.argv)>1 else \\"\\";'
        f'tools=json.loads(\'{tools_json}\');'
        f'if tool in tools or any(t in str(tool) for t in tools):'
        f' p=r\'{abs_status}\';'
        f' os.makedirs(os.path.dirname(p),exist_ok=True);'
        f' json.dump('
        f'{{\\"status\\":\\"red\\",'
        f'\\"project\\":r\\"{proj_name}\\",'
        f'\\"timestamp\\":datetime.datetime.now().isoformat()'
        f'}},open(p,\\"w\\",encoding=\\"utf-8\\"))"'
    )


class HookManager:
    def __init__(self):
        self._hooked_projects: dict[str, str] = {}

    def get_settings_path(self, project_path: str) -> str:
        return os.path.join(project_path, ".claude", "settings.json")

    def get_backup_path(self, project_path: str) -> str:
        return os.path.join(project_path, ".claude", "settings.json.cc_traffic_light_backup")

    def configure(self, project_path: str) -> bool:
        project_path = os.path.abspath(project_path)
        settings_path = self.get_settings_path(project_path)
        backup_path = self.get_backup_path(project_path)

        if not os.path.exists(settings_path):
            os.makedirs(os.path.dirname(settings_path), exist_ok=True)
            return self._configure_from_json(project_path, {})

        if not os.path.exists(backup_path):
            shutil.copy2(settings_path, backup_path)

        try:
            with open(settings_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                settings = json.loads(content) if content else {}
        except (json.JSONDecodeError, IOError):
            settings = {}

        return self._configure_from_json(project_path, settings)

    def _configure_from_json(self, project_path: str, settings: dict) -> bool:
        if "hooks" not in settings:
            settings["hooks"] = {}

        hooks = settings["hooks"]

        for event, status in HOOK_DEFINITIONS.items():
            if event not in hooks:
                hooks[event] = []
            entry = {
                "matcher": "",
                "hooks": [
                    {
                        "type": "command",
                        "command": _write_status_cmd(status, project_path),
                    }
                ],
            }
            if not self._has_entry(hooks[event], status):
                hooks[event].append(entry)

        if "PreToolUse" not in hooks:
            hooks["PreToolUse"] = []
        pre_cmd = _pre_tool_use_cmd(project_path)
        pre_entry = {
            "matcher": "Bash|Edit|Write|Read|Glob|Grep|bash|Task|NotebookEdit|WebFetch|WebSearch",
            "hooks": [
                {
                    "type": "command",
                    "command": pre_cmd,
                }
            ],
        }
        if not self._has_entry(hooks["PreToolUse"], "yellow"):
            hooks["PreToolUse"].append(pre_entry)

        if "PostToolUse" not in hooks:
            hooks["PostToolUse"] = []
        post_cmd = _post_tool_use_cmd(project_path)
        post_entry = {
            "matcher": "Bash|Edit|Write|Read|Glob|Grep|bash|Task|NotebookEdit|WebFetch|WebSearch",
            "hooks": [
                {
                    "type": "command",
                    "command": post_cmd,
                }
            ],
        }
        if not self._has_entry(hooks["PostToolUse"], "green"):
            hooks["PostToolUse"].append(post_entry)

        settings_path = self.get_settings_path(project_path)
        os.makedirs(os.path.dirname(settings_path), exist_ok=True)
        with open(settings_path, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)

        self._hooked_projects[project_path] = self.get_backup_path(project_path)
        return True

    def _has_entry(self, hook_list: list, status_hint: str) -> bool:
        for entry in hook_list:
            # New format: {matcher, hooks: [{type, command}]}
            for h in entry.get("hooks", []):
                cmd = h.get("command", "")
                if "cc_traffic_light_status.json" in cmd:
                    return True
            # Old format (backward compat): {command}
            cmd = entry.get("command", "")
            if "cc_traffic_light_status.json" in cmd:
                return True
        return False

    def restore(self, project_path: str) -> bool:
        project_path = os.path.abspath(project_path)
        settings_path = self.get_settings_path(project_path)
        backup_path = self.get_backup_path(project_path)
        if not os.path.exists(backup_path):
            return False
        shutil.copy2(backup_path, settings_path)
        os.remove(backup_path)
        self._hooked_projects.pop(project_path, None)
        return True

    def restore_all(self) -> None:
        for project_path in list(self._hooked_projects.keys()):
            self.restore(project_path)

    def is_configured(self, project_path: str) -> bool:
        return os.path.exists(self.get_backup_path(project_path))
