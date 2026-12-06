' Starts the LocAchievs background watcher without a console window.
' Double-click this file to keep the watcher running in the background.
Option Explicit

Dim shell, fso, baseDir, command
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = baseDir

On Error Resume Next
command = "pythonw.exe """ & baseDir & "\watch.py"" --interval 900"
shell.Run command, 0, False
If Err.Number <> 0 Then
    Err.Clear
    command = "python.exe """ & baseDir & "\watch.py"" --interval 900"
    shell.Run command, 0, False
    If Err.Number <> 0 Then
        MsgBox "Could not start Python. Make sure Python is installed and available on PATH.", 16, "LocAchievs Watcher"
    End If
End If
On Error GoTo 0
