Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
root = fso.GetParentFolderName(WScript.ScriptFullName)
venvPy = root & "\dashboard\.venv\Scripts\pythonw.exe"
sysPy = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Python\Python313\pythonw.exe"
If Not fso.FileExists(sysPy) Then sysPy = "pythonw"
sh.CurrentDirectory = root
If fso.FileExists(venvPy) Then
  sh.Run """" & venvPy & """ """ & root & "\dashboard\desktop_app.py""", 0, False
Else
  sh.Run """" & sysPy & """ """ & root & "\dashboard\server.py""", 0, False
End If
