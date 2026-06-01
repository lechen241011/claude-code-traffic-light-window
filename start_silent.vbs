' Claude Code Traffic Light - 静默启动脚本
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
Set ws = CreateObject("WScript.Shell")
ws.Run "pythonw """ & scriptDir & "\traffic_light.py""", 0, False
