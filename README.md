# Claude Code Traffic Light — Windows 桌面悬浮窗

基于 [DemoJj/claude-code-traffic-light](https://github.com/DemoJj/claude-code-traffic-light) 复刻的 Windows 桌面红绿灯状态监控工具。

以桌面悬浮窗的方式，直观显示 Claude Code 会话的实时状态。

## 状态指示

```
┌──────────┐
│  🔴 红灯  │  ← 工作中（Claude 正在处理）
│  🟡 黄灯  │  ← 等待确认（需要用户审批）
│  🟢 绿灯  │  ← 空闲 / 会话结束
└──────────┘
```

| 灯色 | 含义 |
|------|------|
| 红灯常亮 | 会话进行中 |
| 黄灯闪烁 | 等待确认 |
| 绿灯常亮 | 空闲 |

## 工作原理

```
Claude Code (hooks) ──写入──> 状态文件 (.json) ──轮询读取──> 桌面悬浮窗
```

## 安装 & 使用

### 零依赖，开箱即用

**无需 pip 安装任何依赖**，Python 3 自带 tkinter。

```bash
# 1. 克隆或下载本项目
# 2. 双击 install.bat（自动创建桌面快捷方式 + 开机自启）
# 3. 或者直接双击 start_silent.vbs 启动
```

### 手动使用

```bash
pythonw traffic_light.py                     # 后台启动（无黑框）
python traffic_light.py --add-project "D:\my-project"   # 添加项目
python traffic_light.py --list               # 列出监控项目
python traffic_light.py --configure-hooks "D:\my-project"  # 配置 hooks
python traffic_light.py --restore-hooks "D:\my-project"    # 还原 hooks
python traffic_light.py --remove-project "D:\my-project"   # 移除项目
```

### 右键菜单

右键点击桌面悬浮窗 → 添加监控项目 / 管理 Hooks / 退出

## 打包为独立 .exe

```bash
pip install pyinstaller
python build.py
# 产物在 dist/cc-traffic-light.exe
```

## Hook 事件对应

| Hook 事件 | 状态 |
|-----------|------|
| SessionStart | 绿灯（空闲） |
| UserPromptSubmit | 红灯（工作中） |
| PreToolUse | 黄灯（等待确认） |
| PostToolUse | 红灯（工作中） |
| Stop | 绿灯（空闲） |

## 分享给他人

1. 将整个项目文件夹复制给对方
2. 对方双击 `install.bat` 即可
3. 前提：对方已安装 Python 3.10+（勾选 "Add to PATH"）

## 许可证

MIT License
