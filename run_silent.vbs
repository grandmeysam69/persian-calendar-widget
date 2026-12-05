' Persian Calendar Widget - silent launcher (used by autostart)
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = folder
sh.Run "pythonw.exe """ & folder & "\main.py""", 0, False
